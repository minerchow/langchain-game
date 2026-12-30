"""知识库资料冲突记录管理：查询与标记已处理，需要 kb:manage 权限。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud import kbConflict as crud
from schemas.kbConflict import KbConflictResponse
from utils.permissions import KB_MANAGE, require_permission
from utils.response import success_response

router = APIRouter(
    prefix="/api/kb-conflicts",
    tags=["kb-conflicts"],
    dependencies=[Depends(require_permission(KB_MANAGE))],
)


@router.get("")
async def list_conflicts(
    status: Optional[int] = None,
    doc_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
):
    """按处理状态和资料 ID 过滤未软删除的冲突记录（平铺列表）。"""
    if status is not None and status not in (0, 1):
        raise HTTPException(status_code=400, detail="status 只能是 0（待处理）/ 1（已处理）")
    rows = await crud.list_kb_conflicts(db, status=status, doc_id=doc_id)
    return success_response(
        message="获取冲突列表成功",
        data=[KbConflictResponse.model_validate(row).model_dump(mode="json") for row in rows],
    )


@router.post("/{conflict_id}/resolve")
async def resolve_conflict(
    conflict_id: int,
    db: AsyncSession = Depends(get_db),
):
    """把一条冲突记录标记为已处理。"""
    obj = await crud.get_kb_conflict_by_id(db, conflict_id)
    if not obj:
        raise HTTPException(status_code=404, detail="冲突记录不存在")
    resolved = await crud.resolve_kb_conflict(db, obj)
    return success_response(
        message="已处理",
        data=KbConflictResponse.model_validate(resolved).model_dump(mode="json"),
    )
