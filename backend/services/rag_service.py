"""陪玩师资料语义检索（chromadb + OpenAI 兼容 Embedding）。

chroma 为独立 HTTP 服务（见 .env 的 CHROMA_HOST / CHROMA_PORT），
向量化入库见 scripts/build_companion_index.py。
"""
import logging
import os
from typing import Any, Dict

import anyio
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

load_dotenv()

CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "companion_docs")
CHROMA_HOST = os.getenv("CHROMA_HOST", "127.0.0.1")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8002"))
EMBEDDING_API_KEY = os.getenv("EMBEDDING_API_KEY", "")
EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")

logger = logging.getLogger(__name__)


def _embeddings() -> OpenAIEmbeddings:
    """创建向量模型客户端；缺少密钥时在调用前给出明确错误。"""
    if not EMBEDDING_API_KEY:
        raise RuntimeError("请先配置 EMBEDDING_API_KEY")
    return OpenAIEmbeddings(
        api_key=EMBEDDING_API_KEY,
        base_url=EMBEDDING_BASE_URL,
        model=EMBEDDING_MODEL,
        # 兼容 OpenAI 兼容服务，避免按 OpenAI token 规则拆输入
        check_embedding_ctx_length=False,
        chunk_size=32,
    )


def get_vectorstore() -> Chroma:
    """连接共享的 Chroma 服务并打开陪玩师资料集合。"""
    return Chroma(
        collection_name=CHROMA_COLLECTION,
        embedding_function=_embeddings(),
        host=CHROMA_HOST,
        port=CHROMA_PORT,
    )


def ingest_companions(records: list[Dict[str, Any]]) -> int:
    """把陪玩师资料写入向量库，返回实际保存的片段数。

    �条记录结构：{"companion_id": int, "nick_name": str, "text": str}。
    按 companion_id 生成固定 ID，重复执行会覆盖旧片段，天然幂等。
    """
    if not records:
        return 0
    texts = [r["text"] for r in records]
    metadatas = [{"source": f"companions:{r['companion_id']}", "nick_name": r["nick_name"]} for r in records]
    ids = [f"companion-{r['companion_id']}" for r in records]
    store = get_vectorstore()
    for offset in range(0, len(texts), 32):
        store.add_texts(
            texts=texts[offset : offset + 32],
            metadatas=metadatas[offset : offset + 32],
            ids=ids[offset : offset + 32],
        )
    return len(texts)


def _search_docs_sync(query: str) -> Dict[str, Any]:
    """检索最相近的 3 个片段，区分服务失败与没有可用片段。"""
    question = query.strip()
    if not question:
        return {"ok": False, "error": "检索问题不能为空", "items": []}

    try:
        documents = get_vectorstore().similarity_search(question, k=3)
    except Exception:
        logger.exception("检索陪玩师资料失败")
        return {"ok": False, "error": "资料检索服务异常，请查看后端日志", "items": []}

    items = [
        {
            "content": document.page_content.strip(),
            "source": (document.metadata or {}).get("source", "未知来源"),
        }
        for document in documents
        if document.page_content.strip()
    ]
    if not items:
        return {"ok": True, "items": [], "message": "没有检索到资料片段"}
    return {"ok": True, "items": items}


async def search_docs(query: str) -> Dict[str, Any]:
    """异步包装：chroma/langchain 调用是同步阻塞的，放到线程池执行。"""
    return await anyio.to_thread.run_sync(_search_docs_sync, query)
