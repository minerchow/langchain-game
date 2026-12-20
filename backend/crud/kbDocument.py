from pathlib import Path
from typing import List, Optional

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.kbDocument import KbDocument

# 入库任务随进程中断时写进去的失败原因，提示管理员重新入库
INGEST_INTERRUPTED = "入库中断，请重新入库"


async def list_kb_documents(
    db: AsyncSession, category: Optional[str] = None
) -> List[KbDocument]:
    """按 ID 倒序返回资料记录；category 不为空时只返回该分类。"""
    stmt = select(KbDocument).order_by(KbDocument.id.desc())
    if category:
        stmt = stmt.where(KbDocument.category == category)
    result = await db.scalars(stmt)
    return list(result.all())


async def get_kb_document_by_id(db: AsyncSession, doc_id: int) -> Optional[KbDocument]:
    return await db.get(KbDocument, doc_id)


async def get_kb_document_by_name(
    db: AsyncSession, original_name: str
) -> Optional[KbDocument]:
    """同名文档不允许重复上传，用于上传前的唯一性校验。"""
    result = await db.scalars(
        select(KbDocument).where(KbDocument.original_name == original_name)
    )
    return result.first()


async def create_kb_document(db: AsyncSession, **fields) -> KbDocument:
    doc = KbDocument(**fields)
    db.add(doc)
    await db.flush()
    return doc


async def delete_kb_document(db: AsyncSession, doc: KbDocument) -> None:
    await db.delete(doc)


async def delete_kb_documents_by_ids(db: AsyncSession, doc_ids: List[int]) -> None:
    """按 ID 批量删除资料记录：上传失败时，用来撤销本批已经插入的记录。"""
    if doc_ids:
        await db.execute(delete(KbDocument).where(KbDocument.id.in_(doc_ids)))


async def set_ingest_result(
    db: AsyncSession, doc_id: int, *, ingested: bool, error: Optional[str]
) -> bool:
    """回写后台入库的结果，返回是否更新到了记录。

    只更新仍处于“入库中”的记录：入库期间记录已被删除时不做任何改动，
    由调用方清理刚写入的向量片段。
    """
    result = await db.execute(
        update(KbDocument)
        .where(
            KbDocument.id == doc_id,
            KbDocument.ingested.is_(False),
            KbDocument.ingest_error.is_(None),
        )
        .values(ingested=ingested, ingest_error=error)
    )
    return result.rowcount == 1


async def fail_interrupted_documents(db: AsyncSession) -> List[int]:
    """把停留在“入库中”的记录标记为失败（入库任务随进程中断），返回这些记录的 ID。"""
    result = await db.scalars(
        select(KbDocument.id).where(
            KbDocument.ingested.is_(False), KbDocument.ingest_error.is_(None)
        )
    )
    doc_ids = list(result.all())
    if doc_ids:
        await db.execute(
            update(KbDocument)
            .where(KbDocument.id.in_(doc_ids))
            .values(ingest_error=INGEST_INTERRUPTED)
        )
    return doc_ids


def document_path(rel_path: str) -> Path:
    """把相对路径解析为 data/kb 内的绝对路径，拒绝越出目录边界。"""
    from services.doc_rag_service import KB_DIR

    path = (KB_DIR / rel_path).resolve()
    if not path.is_relative_to(KB_DIR.resolve()):
        raise ValueError("非法资料路径")
    return path
