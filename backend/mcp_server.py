"""陪玩助手 MCP 服务：FastMCP Streamable HTTP。

在 backend/ 下执行：python -m mcp_server
工具均为只读查询；用户身份来自请求透传的 JWT Authorization 头，
模型参数不能指定查询对象，防止越权。
"""
import logging
from typing import Annotated, Optional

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


async def _current_user_id() -> int:
    """从当前 HTTP 请求头解析 JWT，返回 user_id；失败抛异常由工具捕获。"""
    headers = get_http_headers(include_all=True) or {}
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    parts = auth.split(" ")
    token = parts[1] if len(parts) > 1 else parts[0]
    if not token:
        raise ValueError("Missing Authorization header")
    payload = await decode_token(token)
    user_id = int(payload["sub"])
    await check_token_valid(user_id, payload)
    return user_id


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


async def _get_companion_games_impl(name: str) -> dict:
    try:
        user_id = await _current_user_id()
    except Exception:
        return {"error": "未登录或登录已失效，请重新登录", "items": []}

    try:
        async with AsyncSessionLocal() as db:
            stmt = (
                select(Companion, CompanionGame.game_rank, GameCategory.game_name)
                .options(selectinload(Companion.main_game))
                .join(CompanionGame, CompanionGame.companion_id == Companion.companion_id)
                .join(GameCategory, GameCategory.game_id == CompanionGame.game_id)
                .where(Companion.nick_name == name, Companion.status == 0)
            )
            rows = (await db.execute(stmt)).all()
            if not rows:
                # 区分"没有这个陪玩师"与"陪玩师没登记任何游戏"
                exists = await db.scalar(
                    select(Companion)
                    .options(selectinload(Companion.main_game))
                    .where(Companion.nick_name == name, Companion.status == 0)
                )
                if exists is None:
                    return {"items": [], "message": f"没有找到昵称为「{name}」的启用陪玩师"}
                return {"items": [], "message": f"陪玩师「{name}」暂未登记任何游戏"}
            games = [
                {"game_name": game_name, "game_rank": rank}
                for _, rank, game_name in rows
            ]
            return {"companion": _companion_brief(rows[0][0]), "items": games, "count": len(games)}
    except Exception:
        logger.exception("MCP 查询陪玩师游戏失败, name=%s, user_id=%s", name, user_id)
        return {"error": "查询陪玩师游戏服务异常，请查看后端日志", "items": []}


@mcp.tool()
async def get_companion_games(
    name: Annotated[str, Field(description="陪玩师昵称，例如：大司马")],
) -> dict:
    """按昵称查询启用状态的陪玩师及其会玩的游戏列表（含各游戏段位）。

    返回 companion（陪玩师基本信息）和 items（游戏列表，每条含 game_name、game_rank）。
    查询失败返回 error；陪玩师不存在或未登记游戏时 items 为空并带 message 说明。
    """
    return await _get_companion_games_impl(name)


async def _search_companions_impl(game: Optional[str], limit: int) -> dict:
    try:
        await _current_user_id()
    except Exception:
        return {"error": "未登录或登录已失效，请重新登录", "items": []}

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


async def _get_companion_detail_impl(name: str) -> dict:
    try:
        await _current_user_id()
    except Exception:
        return {"error": "未登录或登录已失效，请重新登录"}

    try:
        async with AsyncSessionLocal() as db:
            c = await db.scalar(
                select(Companion)
                .options(selectinload(Companion.main_game))
                .where(Companion.nick_name == name, Companion.status == 0)
            )
            if c is None:
                return {"message": f"没有找到昵称为「{name}」的启用陪玩师"}
            games = (
                (
                    await db.execute(
                        select(GameCategory.game_name, CompanionGame.game_rank)
                        .join(CompanionGame, CompanionGame.game_id == GameCategory.game_id)
                        .where(CompanionGame.companion_id == c.companion_id)
                    )
                )
                .all()
            )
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
        logger.exception("MCP 查询陪玩师详情失败, name=%s", name)
        return {"error": "查询陪玩师详情服务异常，请查看后端日志"}


@mcp.tool()
async def get_companion_detail(
    name: Annotated[str, Field(description="陪玩师昵称")],
) -> dict:
    """按昵称查询陪玩师完整详情：基本信息、简介、价格、会玩的游戏与段位。

    查询失败返回 error；不存在时 message 说明。
    """
    return await _get_companion_detail_impl(name)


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
    except Exception:
        return {"error": "未登录或登录已失效，请重新登录", "items": []}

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
