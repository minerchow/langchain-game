import json
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import AsyncSessionLocal
from crud.chat import (
    get_conversation_by_id,
    create_message,
    update_conversation,
)
from models.base import _now_beijing
from schemas.chat import ChatMessageCreate
from services.agent_service import stream_ask
from utils.auth import get_current_user

router = APIRouter(prefix="/api/ai", tags=["ai"])


class UIMessagePart(BaseModel):
    type: str = "text"
    text: str = ""


class UIMessage(BaseModel):
    role: str
    parts: List[UIMessagePart]


class ChatRequest(BaseModel):
    messages: List[UIMessage]
    conversation_id: Optional[int] = None


@router.post("/chat")
async def chat(
    request: ChatRequest, raw_request: Request, user=Depends(get_current_user)
):
    """AI 助手对话：JWT 鉴权后由 agent（LangChain + MCP 工具）流式回答。

    输出为 AI SDK UI Message Stream（SSE data: {...}），
    前端 @ai-sdk/react useChat 直接渲染。
    携带 conversation_id 时，本轮用户消息与 AI 回复在该流结束后落库。
    """
    authorization = raw_request.headers.get("Authorization") or ""

    return StreamingResponse(
        _chat_stream(
            [m.model_dump() for m in request.messages],
            authorization,
            request.conversation_id,
            user.id,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _extract_text(message: dict) -> str:
    return "".join(
        p.get("text", "") for p in message.get("parts", []) if p.get("type") == "text"
    ).strip()


async def _chat_stream(
    history: list[dict], authorization: str, conversation_id: Optional[int], user_id: int
):
    """包装 agent 流：转发 SSE 的同时收集本轮文本，结束后把消息落库。"""
    deltas: list[str] = []
    try:
        async for chunk in stream_ask(history, authorization):
            # 收集 text-delta 以便流结束后存库
            if chunk.startswith("data: "):
                try:
                    payload = json.loads(chunk[len("data: "):])
                    if payload.get("type") == "text-delta":
                        deltas.append(payload.get("delta", ""))
                except (ValueError, KeyError):
                    pass
            yield chunk
    finally:
        assistant_text = "".join(deltas).strip()
        user_text = _extract_text(history[-1]) if history else ""
        if conversation_id is None or (not user_text and not assistant_text):
            return
        try:
            async with AsyncSessionLocal() as db:
                if not await _persist_turn(db, conversation_id, user_id, user_text, assistant_text):
                    return
                await db.commit()
        except Exception:
            import logging

            logging.getLogger(__name__).exception("AI 对话记录落库失败")


async def _persist_turn(
    db: AsyncSession, conversation_id: int, user_id: int, user_text: str, assistant_text: str
) -> bool:
    """校验属主并写入本轮消息；会话不存在或非本人时返回 False。"""
    conversation = await get_conversation_by_id(db, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        return False
    if user_text:
        await create_message(
            db, conversation_id, ChatMessageCreate(role="user", content=user_text)
        )
    if assistant_text:
        await create_message(
            db, conversation_id, ChatMessageCreate(role="assistant", content=assistant_text)
        )
    # 刷新 updated_at，会话列表按最近活动排序
    conversation.updated_at = _now_beijing()
    await update_conversation(db, conversation, conversation.title)
    return True
