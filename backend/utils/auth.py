import json
import uuid
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any

import anyio
import jwt
from fastapi import Header, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from config.jwt_config import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    ACCESS_TOKEN_EXPIRE,
    REFRESH_TOKEN_EXPIRE
)

logger = logging.getLogger(__name__)


# ── JWT 编解码（PyJWT 为纯同步实现，统一丢到线程池，避免阻塞事件循环） ──

def _jwt_encode_sync(payload: dict) -> str:
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def _jwt_decode_sync(token: str) -> Dict[str, Any]:
    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])


async def encode_jwt(payload: dict) -> str:
    return await anyio.to_thread.run_sync(_jwt_encode_sync, payload)


async def decode_jwt(token: str) -> Dict[str, Any]:
    return await anyio.to_thread.run_sync(_jwt_decode_sync, token)


# ── Token 生成（每个 token 带唯一 jti） ──────────────────────────────

async def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    to_encode["type"] = "access"
    to_encode["jti"] = str(uuid.uuid4())
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + ACCESS_TOKEN_EXPIRE
    to_encode["exp"] = int(expire.timestamp())
    return await encode_jwt(to_encode)


async def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    to_encode["type"] = "refresh"
    to_encode["jti"] = str(uuid.uuid4())
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + REFRESH_TOKEN_EXPIRE
    to_encode["exp"] = int(expire.timestamp())
    return await encode_jwt(to_encode)


async def create_tokens(user_id: int) -> Dict[str, Any]:
    token_data = {"sub": str(user_id)}
    access_token = await create_access_token(token_data)
    refresh_token = await create_refresh_token(token_data)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": int(ACCESS_TOKEN_EXPIRE.total_seconds())
    }


# ── Redis 黑名单 / 会话管理 ──────────────────────────────────────────
#
# Key 设计：
#   token:blacklist:{user_id}            -> 已撤销的 jti（Redis SET，SISMEMBER O(1) 查询）
#   token:active_access:{user_id}        -> 当前有效 access jti（单个字符串）
#   token:active_refresh:{user_id}       -> 当前有效 refresh jti（单个字符串）
#   user:snapshot:{user_id}              -> 用户+角色+权限码快照（JSON，TTL 随 access token）
#
# 刷新时：旧 refresh jti + 旧 access jti 全部写入 blacklist，再写入新的 active 值。

TOKEN_BLACKLIST_PREFIX = "token:blacklist"
TOKEN_ACTIVE_ACCESS_PREFIX = "token:active_access"
TOKEN_ACTIVE_REFRESH_PREFIX = "token:active_refresh"
TOKEN_USER_SNAPSHOT_PREFIX = "user:snapshot"


async def _add_to_blacklist(user_id: int, *jti_list: Optional[str]) -> None:
    """把若干 jti 追加到黑名单（Redis SET）。Redis 故障时抛 503（fail-closed）。"""
    from config.cache_config import redis_client
    jti_list = [j for j in jti_list if j]
    if not jti_list:
        return
    key = f"{TOKEN_BLACKLIST_PREFIX}:{user_id}"
    ttl = int(REFRESH_TOKEN_EXPIRE.total_seconds())
    try:
        await redis_client.sadd(key, *jti_list)
        await redis_client.expire(key, ttl)
    except Exception as e:
        # 兼容旧版逗号串格式（STRING 类型）：WRONGTYPE 时删旧 key 重写
        if "WRONGTYPE" in str(e):
            try:
                await redis_client.delete(key)
                await redis_client.sadd(key, *jti_list)
                await redis_client.expire(key, ttl)
                return
            except Exception:
                logger.exception("黑名单写入失败（迁移重试后仍失败）user_id=%s", user_id)
                raise HTTPException(status_code=503, detail="认证服务暂时不可用，请稍后重试")
        logger.exception("黑名单写入失败 user_id=%s", user_id)
        raise HTTPException(status_code=503, detail="认证服务暂时不可用，请稍后重试")


async def _in_blacklist(user_id: int, jti: Optional[str]) -> bool:
    if not jti:
        return False
    from config.cache_config import redis_client
    key = f"{TOKEN_BLACKLIST_PREFIX}:{user_id}"
    try:
        return bool(await redis_client.sismember(key, jti))
    except Exception as e:
        # 旧版逗号串（STRING 类型）：删除后视为未拉黑，等下次写入重建为 SET
        if "WRONGTYPE" in str(e):
            try:
                await redis_client.delete(key)
            except Exception:
                logger.exception("黑名单旧格式 key 清理失败 user_id=%s", user_id)
            return False
        logger.exception("黑名单查询失败 user_id=%s", user_id)
        raise HTTPException(status_code=503, detail="认证服务暂时不可用，请稍后重试")


# ── 用户快照缓存（省去每请求的 DB 查询） ─────────────────────────────

def _snapshot_from_user(user) -> Dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "nickname": user.nickname,
        "avatar": user.avatar,
        "is_companion": bool(getattr(user, "is_companion", False)),
        "roles": [
            {
                "id": r.id,
                "name": r.name,
                "permissions": [p.code for p in r.permissions],
            }
            for r in user.roles
        ],
    }


def _user_from_snapshot(snap: Dict[str, Any]):
    """从快照重建脱离会话的 User ORM 对象，保证 has_permission/序列化等下游用法不变。"""
    from models.user import User
    from models.role import Role
    from models.permission import Permission

    user = User(
        id=snap["id"],
        username=snap["username"],
        nickname=snap["nickname"],
        avatar=snap["avatar"],
        password="",  # 快照不落密码哈希
        is_deleted=False,
    )
    user.is_companion = snap.get("is_companion", False)
    user.roles = [
        Role(id=r["id"], name=r["name"],
             permissions=[Permission(code=c) for c in r["permissions"]])
        for r in snap["roles"]
    ]
    return user


async def _set_user_snapshot(user) -> None:
    from config.cache_config import redis_client
    try:
        await redis_client.setex(
            f"{TOKEN_USER_SNAPSHOT_PREFIX}:{user.id}",
            int(ACCESS_TOKEN_EXPIRE.total_seconds()),
            json.dumps(_snapshot_from_user(user)),
        )
    except Exception:
        # 快照写失败不阻断认证，退化为走 DB 查询
        logger.exception("用户快照写入失败 user_id=%s", user.id)


async def get_user_snapshot(user_id: int) -> Optional[Dict[str, Any]]:
    from config.cache_config import redis_client
    try:
        raw = await redis_client.get(f"{TOKEN_USER_SNAPSHOT_PREFIX}:{user_id}")
        return json.loads(raw) if raw else None
    except Exception:
        logger.exception("用户快照读取失败 user_id=%s", user_id)
        return None


async def invalidate_user_snapshot(user_id: int) -> None:
    """角色变更/用户删除等场景清除快照，下次认证时重建。"""
    from config.cache_config import redis_client
    try:
        await redis_client.delete(f"{TOKEN_USER_SNAPSHOT_PREFIX}:{user_id}")
    except Exception:
        logger.exception("用户快照清除失败 user_id=%s", user_id)


async def _set_active(user_id: int, token_type: str, jti: str) -> None:
    from config.cache_config import redis_client
    key = f"{TOKEN_ACTIVE_ACCESS_PREFIX if token_type == 'access' else TOKEN_ACTIVE_REFRESH_PREFIX}:{user_id}"
    try:
        await redis_client.setex(key, int(REFRESH_TOKEN_EXPIRE.total_seconds()), jti)
    except Exception:
        logger.exception("active token 写入失败 user_id=%s type=%s", user_id, token_type)
        raise HTTPException(status_code=503, detail="认证服务暂时不可用，请稍后重试")


async def _get_active(user_id: int, token_type: str) -> Optional[str]:
    from config.cache_config import redis_client
    key = f"{TOKEN_ACTIVE_ACCESS_PREFIX if token_type == 'access' else TOKEN_ACTIVE_REFRESH_PREFIX}:{user_id}"
    try:
        return await redis_client.get(key)
    except Exception:
        logger.exception("active token 读取失败 user_id=%s type=%s", user_id, token_type)
        raise HTTPException(status_code=503, detail="认证服务暂时不可用，请稍后重试")


# ── 登录 / 刷新 ──────────────────────────────────────────────────────

async def create_login_tokens(user_id: int) -> Dict[str, Any]:
    """登录：生成新 token 并登记 active jti（覆盖旧会话）"""
    tokens = await create_tokens(user_id)
    access_jti = (await decode_jwt(tokens["access_token"]))["jti"]
    refresh_jti = (await decode_jwt(tokens["refresh_token"]))["jti"]
    await _set_active(user_id, "access", access_jti)
    await _set_active(user_id, "refresh", refresh_jti)
    return tokens


async def rotate_tokens(user_id: int, old_refresh_token: str) -> Dict[str, Any]:
    """刷新：作废旧 access + 旧 refresh，签发新的一对（单会话策略）"""
    old_payload = await decode_jwt(old_refresh_token)
    old_refresh_jti = old_payload.get("jti")

    old_access_jti = await _get_active(user_id, "access")

    # 作废旧的一对
    await _add_to_blacklist(user_id, old_access_jti, old_refresh_jti)

    # 签发新的一对并登记
    tokens = await create_tokens(user_id)
    access_jti = (await decode_jwt(tokens["access_token"]))["jti"]
    refresh_jti = (await decode_jwt(tokens["refresh_token"]))["jti"]
    await _set_active(user_id, "access", access_jti)
    await _set_active(user_id, "refresh", refresh_jti)
    return tokens


# ── 撤销（改密码 / 删除用户） ────────────────────────────────────────

async def revoke_user_tokens(user_id: int) -> None:
    """撤销该用户当前所有 access + refresh token。

    Redis 故障时不抛出：调用方（如删除用户）已完成软删除，
    此后 get_current_user 查不到用户同样会 401，token 自然失效。
    """
    from config.cache_config import redis_client
    try:
        old_access_jti = await _get_active(user_id, "access")
        old_refresh_jti = await _get_active(user_id, "refresh")
        await _add_to_blacklist(user_id, old_access_jti, old_refresh_jti)
        await redis_client.delete(
            f"{TOKEN_ACTIVE_ACCESS_PREFIX}:{user_id}",
            f"{TOKEN_ACTIVE_REFRESH_PREFIX}:{user_id}",
            f"{TOKEN_USER_SNAPSHOT_PREFIX}:{user_id}",
        )
    except HTTPException:
        logger.exception("撤销用户 token 失败（Redis 不可用）user_id=%s", user_id)
    except Exception:
        logger.exception("撤销用户 token 失败 user_id=%s", user_id)


# ── 校验 ──────────────────────────────────────────────────────────────

async def decode_token(token: str) -> Dict[str, Any]:
    try:
        return await decode_jwt(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


def _resolve_user_id(payload: Dict[str, Any]) -> int:
    user_id_str = payload.get("sub")
    if user_id_str is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    try:
        return int(user_id_str)
    except (ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid token")


async def check_token_valid(user_id: int, payload: dict) -> None:
    """
    校验规则：
    1. jti 在黑名单中 -> 已撤销
    2. 该类型的 active jti 与 payload.jti 不一致 -> 已被轮换顶替
    两条命中任意一条即 401。
    """
    jti = payload.get("jti")
    token_type = payload.get("type")

    if await _in_blacklist(user_id, jti):
        raise HTTPException(status_code=401, detail="Token has been revoked")

    active_jti = await _get_active(user_id, token_type)
    if active_jti is not None and jti != active_jti:
        raise HTTPException(status_code=401, detail="Token has been replaced by a new token")


async def get_current_user(
    authorization: str = Header(default=None),
    db: AsyncSession = Depends(get_db)
):
    from crud.user import get_user_by_id

    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    parts = authorization.split(" ")
    token = parts[1] if len(parts) > 1 else parts[0]

    payload = await decode_token(token)

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type, please use access token")

    user_id = _resolve_user_id(payload)
    await check_token_valid(user_id, payload)

    # 先查用户快照（Redis），未命中再查库并回写，省去每请求的 DB 查询
    snap = await get_user_snapshot(user_id)
    if snap is not None:
        return _user_from_snapshot(snap)

    user = await get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    await _set_user_snapshot(user)

    return user


async def verify_refresh_token(token: str, db: AsyncSession) -> Any:
    from crud.user import get_user_by_id

    payload = await decode_token(token)

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type, please use refresh token")

    user_id = _resolve_user_id(payload)
    await check_token_valid(user_id, payload)

    user = await get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")

    return user
