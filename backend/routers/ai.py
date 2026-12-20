from typing import List

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from services.agent_service import stream_ask
from utils.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/api/ai", tags=["ai"])


class UIMessagePart(BaseModel):
    type: str = "text"
    text: str = ""


class UIMessage(BaseModel):
    role: str
    parts: List[UIMessagePart]


class ChatRequest(BaseModel):
    messages: List[UIMessage]


@router.post("/chat")
async def chat(
    request: ChatRequest, raw_request: Request, user=Depends(get_current_user)
):
    """AI 助手对话：JWT 鉴权后由 agent（LangChain + MCP 工具）流式回答。

    输出为 AI SDK UI Message Stream（SSE data: {...}），
    前端 @ai-sdk/react useChat 直接渲染文本与工具调用过程。
    """
    authorization = raw_request.headers.get("Authorization") or ""
    return StreamingResponse(
        stream_ask([m.model_dump() for m in request.messages], authorization),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
