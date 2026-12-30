"""入库后冲突检测（best-effort）。

新入库资料的片段与同分类、已启用、非自身的片段比对，高相似配对交由模型判定是否真的矛盾；
只返回确认冲突的配对，不写数据库、不改资料状态，任何异常由调用方隔离，不影响入库。
"""
import json
import logging
import os
import re
import threading
from typing import Any, Dict, List, Optional

import config.db_conf  # noqa: F401  确保 .env 先于下面的环境变量读取加载
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from services.doc_rag_service import (
    KB_COLLECTION,
    DocSignal,
    _collection_spaces,
    _open_collection,
)


def _env(name: str, default: str = "") -> str:
    """读环境变量，空值视为未配置（与 doc_rag_service._env 一致）。"""
    return os.getenv(name) or default


KB_CONFLICT_CHECK = _env("KB_CONFLICT_CHECK", "1")
KB_CONFLICT_SIMILARITY = float(_env("KB_CONFLICT_SIMILARITY", "0.8"))
KB_CONFLICT_MAX_PAIRS = int(_env("KB_CONFLICT_MAX_PAIRS", "20"))
# 入库检测总超时（秒）：限制相似查询与 LLM 判定的总耗时
KB_CONFLICT_CHECK_TIMEOUT = int(_env("KB_CONFLICT_CHECK_TIMEOUT", "180"))
LLM_BASE_URL = _env("LLM_BASE_URL")
LLM_API_KEY = _env("LLM_API_KEY")
LLM_MODEL_NAME = _env("LLM_MODEL_NAME")

logger = logging.getLogger(__name__)

CONFLICT_PROMPT = """你是资料冲突核查助手。下面两段来自同一分类、内容高度相似的资料片段，
请判断它们是否对同一事实或规则给出了不一致的说法（措辞不同但含义一致不算冲突）。
只输出严格 JSON，不要输出解释或 Markdown 代码块：
{{"conflict": true/false, "reason": "简明判定理由，不超过150字"}}

【资料 A】
{a_text}

【资料 B】
{b_text}
"""

_llm_lock = threading.Lock()
_llm: Optional[ChatOpenAI] = None


def conflict_check_enabled() -> bool:
    """未显式关闭且配置了对话模型密钥时才做入库冲突检测。"""
    flag = _env("KB_CONFLICT_CHECK", KB_CONFLICT_CHECK).strip().lower()
    if flag in {"0", "false", "no", "off"}:
        return False
    return bool(_env("LLM_API_KEY", LLM_API_KEY))


def _get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        with _llm_lock:
            if _llm is None:
                _llm = ChatOpenAI(
                    model=_env("LLM_MODEL_NAME", LLM_MODEL_NAME),
                    base_url=_env("LLM_BASE_URL", LLM_BASE_URL),
                    api_key=_env("LLM_API_KEY", LLM_API_KEY),
                    temperature=0,
                )
    return _llm


def parse_conflict_json(text: str) -> Optional[Dict[str, Any]]:
    """从模型输出解析 {"conflict": true/false, "reason": "..."}；解析失败返回 None。"""
    if not text:
        return None
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        payload = json.loads(cleaned[start:end + 1])
    except (ValueError, TypeError):
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("conflict"), bool):
        return None
    reason = payload.get("reason")
    return {
        "conflict": payload["conflict"],
        "reason": reason.strip() if isinstance(reason, str) else "",
    }


def detect_conflicts(
    doc_id: int, category: str, doc_signals: Dict[str, DocSignal]
) -> List[Dict[str, Any]]:
    """检测新入库资料与库内启用资料的疑似冲突，返回确认冲突的配对列表。

    签名是同步的，由调用方通过 anyio.to_thread.run_sync 放进线程池执行。
    doc_signals 为库内其他启用资料的信号（不含 doc_id 自身）。
    """
    if not conflict_check_enabled():
        return []
    active_ids = [key for key in doc_signals if key != str(doc_id)]
    if not active_ids:
        return []

    store = _open_collection()
    raw = store.get(where={"doc_id": str(doc_id)}, include=["documents", "metadatas"])
    chunks = list(zip(raw.get("documents") or [], raw.get("metadatas") or []))[:KB_CONFLICT_MAX_PAIRS]
    if not chunks:
        return []

    where: Dict[str, Any] = {"doc_id": {"$in": active_ids}}
    if category:
        where = {"$and": [{"category": {"$eq": category}}, where]}
    space = _collection_spaces.get(KB_COLLECTION, "cosine")

    # 按 (doc_b_id, chunk_b_index) 去重，保留相似度最高的一次
    pairs: Dict[tuple, Dict[str, Any]] = {}
    for text, metadata in chunks:
        text = (text or "").strip()
        chunk_a_index = (metadata or {}).get("chunk_index")
        if not text or chunk_a_index is None:
            continue
        try:
            hits = store.similarity_search_with_score(text, k=2, filter=where)
        except Exception:
            logger.warning("冲突检测相似查询失败，doc_id=%s chunk=%s", doc_id, chunk_a_index, exc_info=True)
            continue
        for document, distance in hits:
            other_meta = document.metadata or {}
            other_id = str(other_meta.get("doc_id", ""))
            chunk_b_index = other_meta.get("chunk_index")
            if other_id not in doc_signals or chunk_b_index is None:
                continue
            similarity = round(1 - distance, 3) if space == "cosine" else None
            if similarity is None or similarity < KB_CONFLICT_SIMILARITY:
                continue
            key = (other_id, int(chunk_b_index))
            existing = pairs.get(key)
            if existing and existing["similarity"] >= similarity:
                continue
            pairs[key] = {
                "doc_a_id": int(doc_id),
                "doc_b_id": int(other_id),
                "category": category,
                "chunk_a_index": int(chunk_a_index),
                "chunk_b_index": int(chunk_b_index),
                "similarity": similarity,
                "text_a": text,
                "text_b": (document.page_content or "").strip(),
            }

    confirmed: List[Dict[str, Any]] = []
    top_pairs = sorted(pairs.values(), key=lambda item: item["similarity"], reverse=True)[:KB_CONFLICT_MAX_PAIRS]
    for pair in top_pairs:
        try:
            response = _get_llm().invoke([HumanMessage(content=CONFLICT_PROMPT.format(
                a_text=pair["text_a"], b_text=pair["text_b"]
            ))])
            output = response.text if hasattr(response, "text") else str(response.content)
            parsed = parse_conflict_json(output)
        except Exception:
            logger.warning("冲突判定调用失败，跳过该配对：doc_a=%s doc_b=%s", doc_id, pair["doc_b_id"], exc_info=True)
            continue
        if parsed and parsed["conflict"]:
            confirmed.append({
                "doc_a_id": pair["doc_a_id"],
                "doc_b_id": pair["doc_b_id"],
                "category": pair["category"],
                "chunk_a_index": pair["chunk_a_index"],
                "chunk_b_index": pair["chunk_b_index"],
                "similarity": pair["similarity"],
                "reason": (parsed["reason"] or "高相似片段表述存在分歧")[:500],
            })
    return confirmed
