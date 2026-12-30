"""资料库 RAG 问答：先在上传资料的向量片段中检索，再让模型按片段作答。"""
import json
import logging
import os
import threading
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud import kbDocument as crud
from models.user import User
from schemas.kbDocument import KbAskRequest, KbAskResponse
from services.doc_rag_service import KB_CATEGORIES, DocSignal, search_docs
from utils.auth import get_current_user
from utils.permissions import check_kb_category
from utils.rate_limit import rate_limit
from utils.response import success_response

# 环境变量由 config/db_conf.py 统一加载（所有入口都先导入它）
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "")

# 用户问题的长度上限（字符）：过长的输入没有检索意义，还会白白消耗向量化和模型调用
MAX_QUESTION_LENGTH = 500
# 同一 IP 每分钟最多提问次数：每次提问都有一次 Embedding 和一次模型调用的开销
ASK_RATE_LIMIT = 20

logger = logging.getLogger(__name__)

QA_PROMPT = """你是游戏资料与陪玩师资料问答助手，使用中文回答。
今天是 {today}。
请只根据下面的资料片段回答用户问题，不要凭自身知识编造资料内容。
- 回答时在相应内容后标明出处，写法与片段开头标注的来源保持一致。
- 若片段中没有问题所需的明确答案，直接说明资料中未找到相关内容。
- 与资料无关的闲聊，简单回应并把话题引回资料问答。
1. 若不同资料对同一问题说法不一致：以优先级更高的资料为准；优先级相同则以上传时间更晚的为准，并说明采用了哪份资料（优先级由管理员设定，不要自行推断）。
2. 若优先级与上传时间都相同仍存在冲突：不要擅自调和或编造一致结论，分条列出各来源说法并标注出处，提示用户资料存在冲突。
3. 没有冲突时正常回答，仍须标注出处。

【资料片段】
{context}

【用户问题】
{question}
"""

router = APIRouter(prefix="/api/kb", tags=["kb"])

_llm_lock = threading.Lock()
_llm: Optional[ChatOpenAI] = None


def _get_llm() -> ChatOpenAI:
    """返回进程内复用的对话模型客户端，避免每次提问都重新建立连接。"""
    global _llm
    if _llm is None:
        with _llm_lock:
            if _llm is None:
                _llm = ChatOpenAI(
                    model=LLM_MODEL_NAME,
                    base_url=LLM_BASE_URL,
                    api_key=LLM_API_KEY,
                    temperature=0.3,
                )
    return _llm


def _source_label(item: dict) -> str:
    """片段的出处标签：文件名，带章节或页码时一并标出。"""
    return f"{item['source']}（{item['location']}）" if item.get("location") else item["source"]


PRIORITY_LABELS = {0: "普通", 1: "重要", 2: "权威"}


def _build_context(items: list[dict]) -> str:
    """把检索片段拼成提示词中的资料区，标明来源、上传时间与优先级。"""
    return "\n\n".join(
        f"（来源：{_source_label(item)}｜上传：{item.get('uploaded_at') or '未知'}｜"
        f"优先级：{PRIORITY_LABELS.get(item.get('priority', 0), '普通')}）\n{item['content']}"
        for item in items
    )


def _validate_ask(question: str, category: str, user: User) -> str:
    text = question.strip()
    if not text:
        raise HTTPException(status_code=400, detail="问题不能为空")
    if len(text) > MAX_QUESTION_LENGTH:
        raise HTTPException(status_code=400, detail=f"问题不能超过 {MAX_QUESTION_LENGTH} 个字符")
    if category not in KB_CATEGORIES:
        raise HTTPException(status_code=400, detail="无效的资料分类")
    check_kb_category(user, category)
    if not LLM_API_KEY.strip():
        raise HTTPException(status_code=500, detail="未配置 LLM_API_KEY，请先填写模型密钥")
    return text


async def _prepare_ask(question: str, category: str, db: AsyncSession):
    """检索并拼好提示词；无片段时返回 (None, [], 固定文案)，检索出错抛 500。"""
    # 启用状态、优先级与上传时间以数据库为准，不写进向量片段元数据
    active_docs = await crud.list_active_kb_documents(db, category)
    doc_signals = {
        str(doc.id): DocSignal(
            doc_id=str(doc.id),
            priority=doc.priority,
            uploaded_at=doc.created_at.strftime("%Y-%m-%d") if doc.created_at else "",
        )
        for doc in active_docs
    }
    result = await search_docs(question, category, doc_signals)
    # 检索失败必须如实报错，不能让模型在无片段时凭空作答。
    if not result["ok"]:
        raise HTTPException(status_code=500, detail=result["error"])

    items = result["items"]
    if not items:
        return None, [], "资料库中暂未检索到与问题相关的内容，请先上传相关资料。"
    prompt = QA_PROMPT.format(
        today=date.today().isoformat(),
        context=_build_context(items),
        question=question,
    )
    # 来源按片段首次出现顺序去重，供前端展示引用。
    sources = list(dict.fromkeys(_source_label(item) for item in items))
    return prompt, sources, None


@router.post("/ask", dependencies=[Depends(rate_limit(limit=ASK_RATE_LIMIT, window=60, prefix="kb-ask"))])
async def ask(
    body: KbAskRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """在指定分类的上传资料中检索，并基于片段生成回答。"""
    question = _validate_ask(body.question, body.category, user)
    prompt, sources, empty_answer = await _prepare_ask(question, body.category, db)
    if prompt is None:
        data = KbAskResponse(answer=empty_answer, sources=[]).model_dump()
        return success_response(message="回答成功", data=data)

    try:
        message = await _get_llm().ainvoke([HumanMessage(content=prompt)])
    except Exception:
        logger.exception("资料问答模型调用失败")
        raise HTTPException(status_code=500, detail="模型调用失败，请查看后端日志")

    answer = (message.text if hasattr(message, "text") else str(message.content)).strip()
    if not answer:
        raise HTTPException(status_code=500, detail="助手未生成回答，请重新提问")
    data = KbAskResponse(answer=answer, sources=sources).model_dump()
    return success_response(message="回答成功", data=data)


@router.post("/ask/stream", dependencies=[Depends(rate_limit(limit=ASK_RATE_LIMIT, window=60, prefix="kb-ask"))])
async def ask_stream(
    body: KbAskRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """与 /ask 共用检索与提示词，逐 token 以 SSE 返回答案与出处。"""
    question = _validate_ask(body.question, body.category, user)
    prompt, sources, empty_answer = await _prepare_ask(question, body.category, db)

    async def events():
        def emit(payload: dict) -> str:
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        if prompt is None:
            yield emit({"type": "delta", "text": empty_answer})
            yield emit({"type": "sources", "sources": []})
            yield emit({"type": "done"})
            return
        yield emit({"type": "sources", "sources": sources})
        try:
            async for chunk in _get_llm().astream([HumanMessage(content=prompt)]):
                text = chunk.text if hasattr(chunk, "text") else chunk.content
                if isinstance(text, list):
                    text = "".join(part if isinstance(part, str) else part.get("text", "") for part in text)
                if text:
                    yield emit({"type": "delta", "text": text})
        except Exception:
            logger.exception("资料问答流式模型调用失败")
            yield emit({"type": "error", "message": "模型调用失败，请查看后端日志"})
            return
        yield emit({"type": "done"})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
