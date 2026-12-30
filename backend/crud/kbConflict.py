from typing import List, Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.kbConflict import KbConflict
from schemas.kbConflict import KbConflictCreate


async def create_kb_conflict(db: AsyncSession, data: KbConflictCreate) -> KbConflict:
    obj = KbConflict(**data.model_dump())
    db.add(obj)
    await db.flush()
    await db.refresh(obj)
    return obj


async def get_kb_conflict_by_id(
    db: AsyncSession, conflict_id: int
) -> Optional[KbConflict]:
    result = await db.execute(
        select(KbConflict).where(
            KbConflict.id == conflict_id, KbConflict.is_deleted == False
        )
    )
    return result.scalars().one_or_none()


async def list_kb_conflicts(
    db: AsyncSession, status: Optional[int] = None, doc_id: Optional[int] = None
) -> List[KbConflict]:
    """按 ID 倒序返回未软删除的冲突；status、doc_id（任一配对方）可选过滤。"""
    stmt = select(KbConflict).where(KbConflict.is_deleted == False)
    if status is not None:
        stmt = stmt.where(KbConflict.status == status)
    if doc_id is not None:
        stmt = stmt.where(
            or_(KbConflict.doc_a_id == doc_id, KbConflict.doc_b_id == doc_id)
        )
    result = await db.execute(stmt.order_by(KbConflict.id.desc()))
    return list(result.scalars().all())


async def resolve_kb_conflict(db: AsyncSession, obj: KbConflict) -> KbConflict:
    obj.status = 1
    await db.flush()
    await db.refresh(obj)
    return obj


async def resolve_conflicts_by_doc(db: AsyncSession, doc_id: int) -> int:
    """资料作废时，把涉及该资料的待处理冲突标记为已处理并注明原因，返回处理条数。"""
    result = await db.execute(
        select(KbConflict).where(
            KbConflict.is_deleted == False,
            KbConflict.status == 0,
            or_(KbConflict.doc_a_id == doc_id, KbConflict.doc_b_id == doc_id),
        )
    )
    rows = list(result.scalars().all())
    for obj in rows:
        obj.status = 1
        note = "资料已作废"
        if note not in obj.reason:
            obj.reason = f"{obj.reason}；{note}"[:500]
    if rows:
        await db.flush()
    return len(rows)
