from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud.companion import (
    create_companion,
    delete_companion,
    get_companion_by_nick_name,
    get_companion_with_relations,
    get_companions,
    update_companion,
)
from models.user import User
from schemas.companion import CompanionCreate, CompanionResponse, CompanionUpdate
from utils.auth import get_current_user
from utils.pagination import PaginationParams
from utils.response import success_response

router = APIRouter(prefix="/api/companions", tags=["companions"])


@router.get("")
async def list_companions(
    pagination: PaginationParams = Depends(),
    nick_name: str | None = Query(None, description="昵称(模糊匹配)"),
    gender: int | None = Query(None, ge=0, le=1, description="性别(0男 1女)"),
    city: str | None = Query(None, description="城市(模糊匹配)"),
    game_id: int | None = Query(None, description="会玩的游戏分类ID(game_category)"),
    certified: int | None = Query(None, ge=0, le=1, description="认证状态(0未认证 1已认证)"),
    status: int | None = Query(None, ge=0, le=1, description="状态(0启用 1停用)"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    companions, total = await get_companions(
        db, pagination.page, pagination.page_size,
        nick_name=nick_name, gender=gender, city=city,
        game_id=game_id, certified=certified, status=status,
    )

    return success_response(
        message="获取陪玩师列表成功",
        data={
            "items": [CompanionResponse.model_validate(c).model_dump() for c in companions],
            "total": total,
            "page": pagination.page,
            "page_size": pagination.page_size,
            "total_pages": pagination.total_pages(total),
        }
    )


@router.post("")
async def create_new_companion(
    data: CompanionCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    existing = await get_companion_by_nick_name(db, data.nick_name)
    if existing:
        raise HTTPException(status_code=400, detail="昵称已存在")

    try:
        companion = await create_companion(db, data)
    except ValueError as e:
        # 游戏/服务ID无效或重复：校验信息在 ValueError 文案中
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        raise HTTPException(status_code=400, detail="创建陪玩师失败，请检查提交数据")

    return success_response(
        message="创建陪玩师成功",
        data=CompanionResponse.model_validate(companion).model_dump(),
    )


@router.post("/{companion_id}")
async def update_existing_companion(
    companion_id: int,
    data: CompanionUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    companion = await get_companion_with_relations(db, companion_id)
    if not companion:
        raise HTTPException(status_code=404, detail="陪玩师不存在")

    # 关联账号不可变：CompanionUpdate 不含 user_id，请求中即使携带也会被忽略
    if data.nick_name and data.nick_name != companion.nick_name:
        existing = await get_companion_by_nick_name(db, data.nick_name)
        if existing:
            raise HTTPException(status_code=400, detail="昵称已存在")

    try:
        updated = await update_companion(db, companion, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        raise HTTPException(status_code=400, detail="更新陪玩师失败，请检查提交数据")

    return success_response(
        message="更新陪玩师成功",
        data=CompanionResponse.model_validate(updated).model_dump(),
    )


@router.delete("/{companion_id}")
async def delete_existing_companion(
    companion_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    companion = await get_companion_with_relations(db, companion_id)
    if not companion:
        raise HTTPException(status_code=404, detail="陪玩师不存在")

    await delete_companion(db, companion)
    return success_response(
        message="删除陪玩师成功",
        data={"companion_id": companion_id},
    )
