from typing import List, Optional, Tuple

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.kbDocument import KbDocument
from schemas.kbDocument import KbDocumentUpdate

# 入库任务随进程中断、且自动重试次数已用完时写入的失败原因，提示管理员重新入库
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


async def list_active_kb_documents(
    db: AsyncSession, category: Optional[str] = None
) -> List[KbDocument]:
    """按 ID 倒序返回启用中的资料记录，供检索与冲突检测构造向量过滤条件。"""
    return [doc for doc in await list_kb_documents(db, category) if doc.is_active]


async def update_kb_document(
    db: AsyncSession, doc: KbDocument, data: KbDocumentUpdate
) -> KbDocument:
    """局部更新资料的治理字段（is_active / priority / superseded_by）。"""
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(doc, field, value)
    await db.flush()
    await db.refresh(doc)
    return doc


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


async def get_kb_document_by_hash(
    db: AsyncSession, content_hash: str
) -> Optional[KbDocument]:
    """内容相同的文档不允许重复上传，用于上传前的去重校验。"""
    result = await db.scalars(
        select(KbDocument).where(KbDocument.content_hash == content_hash)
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


async def begin_reingest(db: AsyncSession, doc: KbDocument) -> int:
    """把资料标记为入库中并开始新的入库版本，返回新版本号；资料已在入库中时返回 0。

    条件更新：版本号未变且不在入库中才生效，并发触发时只有一个请求能开始入库。
    """
    version = doc.ingest_version + 1
    result = await db.execute(
        update(KbDocument)
        .where(
            KbDocument.id == doc.id,
            KbDocument.ingesting.is_(False),
            KbDocument.ingest_version == doc.ingest_version,
        )
        .values(ingesting=True, ingest_version=version, ingest_error=None, ingest_attempts=0)
        .execution_options(synchronize_session=False)
    )
    return version if result.rowcount == 1 else 0


async def finish_ingest(
    db: AsyncSession, doc_id: int, version: int, *,
    error: Optional[str] = None, chunk_count: Optional[int] = None,
) -> bool:
    """后台入库结束时回写结果，返回是否更新到了记录。

    只更新仍在进行这一次入库（版本号一致）的记录：入库期间记录被删除或被新的入库取代时
    不做任何改动，由调用方清理这次写入的片段。
    失败时不动 ingested：旧版本的片段仍然可检索，状态为 stale。
    """
    values: dict = {"ingesting": False, "ingest_error": error}
    if error is None:
        values.update(ingested=True, chunk_count=chunk_count)
    result = await db.execute(
        update(KbDocument)
        .where(
            KbDocument.id == doc_id,
            KbDocument.ingesting.is_(True),
            KbDocument.ingest_version == version,
        )
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


async def recover_interrupted_documents(
    db: AsyncSession, max_attempts: int
) -> Tuple[List[Tuple[int, int, int]], List[Tuple[int, int]]]:
    """启动时处理停在“入库中”的资料（入库任务随上次进程结束而中断），返回 (续跑的, 放弃的)。

    续跑的每项为 (资料 ID, 中断的版本号, 新版本号)：保持入库中并换一个新版本重新入库，
    中断那次写入的片段由调用方清理。放弃的每项为 (资料 ID, 版本号)：标记为失败，
    同样由调用方清理片段，之后由管理员重新入库。
    """
    rows = (await db.execute(
        select(KbDocument.id, KbDocument.ingest_version, KbDocument.ingest_attempts)
        .where(KbDocument.ingesting.is_(True))
    )).all()
    resume = [(doc_id, version, version + 1) for doc_id, version, attempts in rows if attempts < max_attempts]
    give_up = [(doc_id, version) for doc_id, version, attempts in rows if attempts >= max_attempts]
    if resume:
        await db.execute(
            update(KbDocument)
            .where(KbDocument.id.in_([doc_id for doc_id, _, _ in resume]))
            .values(
                ingest_version=KbDocument.ingest_version + 1,
                ingest_attempts=KbDocument.ingest_attempts + 1,
            )
            .execution_options(synchronize_session=False)
        )
    if give_up:
        await db.execute(
            update(KbDocument)
            .where(KbDocument.id.in_([doc_id for doc_id, _ in give_up]))
            .values(ingesting=False, ingest_error=INGEST_INTERRUPTED)
            .execution_options(synchronize_session=False)
        )
    return resume, give_up
