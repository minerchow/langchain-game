"""陪玩助手 MCP 服务：FastMCP Streamable HTTP。

在 backend/ 下执行：python -m mcp_server
工具均为只读查询；用户身份来自请求透传的 JWT Authorization 头，
模型参数不能指定查询对象，防止越权。
"""
import logging
import time
from typing import Annotated, Optional

from fastapi import HTTPException
from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_headers
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import AsyncSessionLocal
from models.companion import Companion
from models.companionGame import CompanionGame
from models.gameCategory import GameCategory
from services import rag_service
from utils.auth import decode_token, check_token_valid

logger = logging.getLogger(__name__)

mcp = FastMCP("companion-agent")

# token -> (user_id, 缓存到期时间戳)。验签含 Redis 黑名单 IO，同一轮对话
# 模型可能连续调用多个工具，这里用进程内短 TTL 缓存避免重复验签。
# TTL 上限 60s：被撤销的 token 最多滞后 60s 失效，属于可接受窗口。
_token_cache: dict[str, tuple[int, float]] = {}
_TOKEN_CACHE_TTL = 60.0
_TOKEN_CACHE_MAX = 512


class _AuthError(Exception):
    """鉴权类失败（未登录 / token 失效 / 鉴权服务不可用），区别于查询服务异常。"""


async def _resolve_user(token: str) -> int:
    """校验 JWT 并返回 user_id，命中短 TTL 缓存时跳过重复验签。"""
    now = time.time()
    cached = _token_cache.get(token)
    if cached is not None:
        user_id, expire_at = cached
        if expire_at > now:
            return user_id
        _token_cache.pop(token, None)

    payload = await decode_token(token)
    user_id = int(payload["sub"])
    await check_token_valid(user_id, payload)

    exp = float(payload.get("exp") or 0)
    expire_at = now + max(1.0, min(exp - now, _TOKEN_CACHE_TTL)) if exp > now else now + _TOKEN_CACHE_TTL
    if len(_token_cache) >= _TOKEN_CACHE_MAX:
        # 简单防膨胀：清掉已过期项，仍超限则整体清空
        for k in [k for k, v in _token_cache.items() if v[1] <= now]:
            _token_cache.pop(k, None)
        if len(_token_cache) >= _TOKEN_CACHE_MAX:
            _token_cache.clear()
    _token_cache[token] = (user_id, expire_at)
    return user_id


async def _current_user_id() -> int:
    """从当前 HTTP 请求头解析 JWT，返回 user_id。

    鉴权类失败抛 _AuthError（token 缺失/过期/无效/被撤销，或校验依赖的
    Redis 等服务不可用）；工具层据此区分"请重新登录"与"服务暂时不可用"。
    """
    headers = get_http_headers(include_all=True) or {}
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    parts = auth.split(" ")
    token = parts[1] if len(parts) > 1 else parts[0]
    if not token:
        raise _AuthError("未登录或登录已失效，请重新登录")
    try:
        return await _resolve_user(token)
    except HTTPException as exc:
        # decode_token / check_token_valid 对 token 问题统一抛 401
        if exc.status_code == 401:
            raise _AuthError("未登录或登录已失效，请重新登录") from exc
        logger.exception("鉴权校验返回非预期状态码: %s", exc.status_code)
        raise _AuthError("登录状态校验服务暂时不可用，请稍后重试") from exc
    except Exception:
        # check_token_valid 依赖的 Redis 等服务故障，不是用户需要重新登录
        logger.exception("登录状态校验服务异常")
        raise _AuthError("登录状态校验服务暂时不可用，请稍后重试") from None


def _companion_brief(c: Companion) -> dict:
    return {
        "companion_id": c.companion_id,
        "nick_name": c.nick_name,
        "gender": "女" if c.gender == 1 else "男",
        "city": c.city,
        "price_per_hour": c.price,
        "tags": c.tags,
        "main_game": c.main_game_name,
        "main_rank": c.main_rank,
        "certified": bool(c.certified),
    }


async def _locate_companions(
    db: AsyncSession, companion_id: Optional[int], name: Optional[str]
):
    """按 ID 或昵称定位陪玩师。

    返回 list[Companion] 表示定位成功（0 或多个）；返回 dict 表示
    无法唯一定位（参数缺失 / 不存在 / 昵称重名），直接作为工具响应。
    昵称重名时给出 candidates，由模型引导用户用 companion_id 指定。
    """
    if companion_id is not None:
        c = await db.scalar(
            select(Companion)
            .options(selectinload(Companion.main_game))
            .where(Companion.companion_id == companion_id, Companion.status == 0)
        )
        if c is None:
            return {"message": f"没有找到 ID 为 {companion_id} 的启用陪玩师"}
        return [c]
    if not name:
        return {"message": "请提供陪玩师的昵称或 companion_id"}
    rows = (
        await db.execute(
            select(Companion)
            .options(selectinload(Companion.main_game))
            .where(Companion.nick_name == name, Companion.status == 0)
        )
    ).scalars().all()
    if not rows:
        return {"message": f"没有找到昵称为「{name}」的启用陪玩师"}
    if len(rows) > 1:
        return {
            "candidates": [_companion_brief(c) for c in rows],
            "message": (
                f"存在 {len(rows)} 位昵称为「{name}」的陪玩师，"
                "请结合 candidates 中的 companion_id 让用户确认后重新查询"
            ),
        }
    return rows


async def _get_companion_games_impl(companion_id: Optional[int], name: Optional[str]) -> dict:
    try:
        await _current_user_id()
    except _AuthError as exc:
        return {"error": str(exc), "items": []}

    try:
        async with AsyncSessionLocal() as db:
            located = await _locate_companions(db, companion_id, name)
            if isinstance(located, dict):
                located.setdefault("items", [])
                return located
            c = located[0]
            games = (
                await db.execute(
                    select(GameCategory.game_name, CompanionGame.game_rank)
                    .join(CompanionGame, CompanionGame.game_id == GameCategory.game_id)
                    .where(CompanionGame.companion_id == c.companion_id)
                )
            ).all()
            items = [{"game_name": g, "game_rank": r} for g, r in games]
            if not items:
                return {
                    "companion": _companion_brief(c),
                    "items": [],
                    "message": f"陪玩师「{c.nick_name}」暂未登记任何游戏",
                }
            return {"companion": _companion_brief(c), "items": items, "count": len(items)}
    except Exception:
        logger.exception("MCP 查询陪玩师游戏失败, name=%s, companion_id=%s", name, companion_id)
        return {"error": "查询陪玩师游戏服务异常，请查看后端日志", "items": []}


@mcp.tool()
async def get_companion_games(
    name: Annotated[Optional[str], Field(description="陪玩师昵称，例如：大司马")] = None,
    companion_id: Annotated[Optional[int], Field(description="陪玩师 ID；昵称重名时用它精确指定")] = None,
) -> dict:
    """按昵称或 ID 查询启用状态的陪玩师及其会玩的游戏列表（含各游戏段位）。

    返回 companion（陪玩师基本信息）和 items（游戏列表，每条含 game_name、game_rank）。
    昵称存在重名时返回 candidates 列表，需让用户确认后携带 companion_id 重新查询。
    查询失败返回 error；陪玩师不存在或未登记游戏时 items 为空并带 message 说明。
    """
    return await _get_companion_games_impl(companion_id, name)


async def _search_companions_impl(game: Optional[str], limit: int) -> dict:
    try:
        await _current_user_id()
    except _AuthError as exc:
        return {"error": str(exc), "items": []}

    try:
        async with AsyncSessionLocal() as db:
            stmt = (
                select(Companion)
                .options(selectinload(Companion.main_game))
                .where(Companion.status == 0)
                .order_by(Companion.companion_id.desc())
                .limit(min(max(limit, 1), 20))
            )
            if game:
                # 按游戏名筛选：陪玩师在 companion_game 中登记过该游戏，或主游戏匹配
                stmt = (
                    select(Companion)
                    .options(selectinload(Companion.main_game))
                    .join(CompanionGame, CompanionGame.companion_id == Companion.companion_id)
                    .join(GameCategory, GameCategory.game_id == CompanionGame.game_id)
                    .where(Companion.status == 0, GameCategory.game_name.contains(game))
                    .distinct()
                    .limit(min(max(limit, 1), 20))
                )
            companions = (await db.execute(stmt)).scalars().all()
            items = []
            for c in companions:
                brief = _companion_brief(c)
                brief["intro"] = c.intro
                items.append(brief)
            return {"items": items, "count": len(items)}
    except Exception:
        logger.exception("MCP 检索陪玩师失败, game=%s", game)
        return {"error": "检索陪玩师服务异常，请查看后端日志", "items": []}


@mcp.tool()
async def search_companions(
    game: Annotated[Optional[str], Field(description="游戏名称（支持模糊匹配），不传则返回陪玩师列表")] = None,
    limit: Annotated[int, Field(description="返回数量上限，默认 10，最大 20")] = 10,
) -> dict:
    """检索陪玩师列表，可按游戏名称筛选。

    返回 items 数组，每条包含昵称、性别、城市、价格、标签、主游戏、简介。
    查询失败返回 error，不能解释为没有陪玩师。
    """
    return await _search_companions_impl(game, limit)


async def _get_companion_detail_impl(companion_id: Optional[int], name: Optional[str]) -> dict:
    try:
        await _current_user_id()
    except _AuthError as exc:
        return {"error": str(exc)}

    try:
        async with AsyncSessionLocal() as db:
            located = await _locate_companions(db, companion_id, name)
            if isinstance(located, dict):
                return located
            c = located[0]
            games = (
                await db.execute(
                    select(GameCategory.game_name, CompanionGame.game_rank)
                    .join(CompanionGame, CompanionGame.game_id == GameCategory.game_id)
                    .where(CompanionGame.companion_id == c.companion_id)
                )
            ).all()
            detail = _companion_brief(c)
            detail.update(
                {
                    "age": c.age,
                    "voice": c.voice,
                    "intro": c.intro,
                    "games": [
                        {"game_name": g, "game_rank": r} for g, r in games
                    ],
                }
            )
            return {"items": [detail]}
    except Exception:
        logger.exception("MCP 查询陪玩师详情失败, name=%s, companion_id=%s", name, companion_id)
        return {"error": "查询陪玩师详情服务异常，请查看后端日志"}


@mcp.tool()
async def get_companion_detail(
    name: Annotated[Optional[str], Field(description="陪玩师昵称")] = None,
    companion_id: Annotated[Optional[int], Field(description="陪玩师 ID；昵称重名时用它精确指定")] = None,
) -> dict:
    """按昵称或 ID 查询陪玩师完整详情：基本信息、简介、价格、会玩的游戏与段位。

    昵称存在重名时返回 candidates 列表，需让用户确认后携带 companion_id 重新查询。
    查询失败返回 error；不存在时 message 说明。
    """
    return await _get_companion_detail_impl(companion_id, name)


@mcp.tool()
async def search_companion_docs(
    query: Annotated[str, Field(description="要语义检索的问题或关键词，如：擅长 MOBA 且声音甜美的陪玩师")],
) -> dict:
    """语义检索陪玩师简介与游戏资料（向量库），适合模糊描述类问题。

    结构化的"按昵称查游戏""按游戏筛选"请用其他工具，不要用本工具。
    返回 items 数组，每条含 text（片段内容）与 source（来源标识）。
    检索失败返回 error，应如实告知用户，不能编造内容。
    """
    try:
        await _current_user_id()
    except _AuthError as exc:
        return {"error": str(exc), "items": []}

    result = await rag_service.search_docs(query)
    if not result["ok"]:
        return {
            "error": result["error"],
            "items": [],
            "message": "陪玩师资料检索当前不可用，请如实告知用户，不要编造资料内容。",
        }
    if not result["items"]:
        return {"items": [], "message": "没有检索到相关资料片段"}
    return {"items": result["items"]}


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=8003,  # 8000=主服务，8002=chroma，MCP 用 8003
        path="/mcp",
        uvicorn_config={"ws": "websockets"},
    )
