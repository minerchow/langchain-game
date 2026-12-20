import logging

from fastapi import HTTPException, Request, status

logger = logging.getLogger(__name__)


def rate_limit(limit: int, window: int = 60, prefix: str = "default"):
    """固定窗口计数限流依赖：同一客户端 IP 在 window 秒内超过 limit 次返回 429。

    shortcut: 固定窗口在边界处允许约 2x 突发，且计数在单实例 Redis 上，
    需要平滑限流或多实例原子性时再换滑动窗口 / 令牌桶。
    """

    async def dependency(request: Request) -> None:
        from config.cache_config import redis_client

        client_ip = request.client.host if request.client else "unknown"
        key = f"rate_limit:{prefix}:{client_ip}"
        try:
            count = await redis_client.incr(key)
            if count == 1:
                await redis_client.expire(key, window)
        except Exception:
            # 限流器不可用时放行，避免 Redis 抖动导致接口整体不可用
            logger.exception("限流计数失败 key=%s", key)
            return
        if count > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="请求过于频繁，请稍后重试",
            )

    return dependency
