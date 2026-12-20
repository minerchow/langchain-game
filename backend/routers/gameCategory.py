from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from models.user import User
from schemas.gameCategory import (
    GameCategoryCreate,
    GameCategoryUpdate,
    GameCategoryResponse,
)
from crud.gameCategory import (
    get_game_categories,
    get_game_category_by_game_id,
    get_game_category_by_name,
    create_game_category,
    update_game_category,
    delete_game_category,
)
from utils.response import success_response
from utils.pagination import PaginationParams
from utils.auth import get_current_user

router = APIRouter(prefix="/api/gameCategories", tags=["gameCategories"])


@router.get("")
async def list_game_categories(
    pagination: PaginationParams = Depends(),
    game_name: str | None = Query(None, description="游戏名称(模糊匹配)"),
    status: int | None = Query(None, description="状态(0启用 1停用)"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    categories, total = await get_game_categories(
        db, pagination.page, pagination.page_size, game_name, status
    )

    return success_response(
        message="获取游戏分类列表成功",
        data={
            "items": [GameCategoryResponse.model_validate(c).model_dump() for c in categories],
            "total": total,
            "page": pagination.page,
            "page_size": pagination.page_size,
            "total_pages": pagination.total_pages(total),
        }
    )


@router.get("/{game_id}")
async def get_game_category_detail(
    game_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    category = await get_game_category_by_game_id(db, game_id)
    if not category:
        raise HTTPException(status_code=404, detail="游戏分类不存在")

    return success_response(
        message="获取游戏分类详情成功",
        data=GameCategoryResponse.model_validate(category).model_dump()
    )


@router.post("")
async def create_new_game_category(
    category_data: GameCategoryCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    existing = await get_game_category_by_name(db, category_data.game_name)
    if existing:
        raise HTTPException(status_code=400, detail="游戏名称已存在")

    category = await create_game_category(db, category_data)
    return success_response(
        message="创建游戏分类成功",
        data=GameCategoryResponse.model_validate(category).model_dump()
    )


@router.post("/{game_id}")
async def update_existing_game_category(
    game_id: int,
    category_data: GameCategoryUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    category = await get_game_category_by_game_id(db, game_id)
    if not category:
        raise HTTPException(status_code=404, detail="游戏分类不存在")

    if category_data.game_name and category_data.game_name != category.game_name:
        existing = await get_game_category_by_name(db, category_data.game_name)
        if existing:
            raise HTTPException(status_code=400, detail="游戏名称已存在")

    updated_category = await update_game_category(db, category, category_data)
    return success_response(
        message="更新游戏分类成功",
        data=GameCategoryResponse.model_validate(updated_category).model_dump()
    )


@router.delete("/{game_id}")
async def delete_existing_game_category(
    game_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    category = await get_game_category_by_game_id(db, game_id)
    if not category:
        raise HTTPException(status_code=404, detail="游戏分类不存在")

    await delete_game_category(db, category)
    return success_response(
        message="删除游戏分类成功",
        data={"game_id": game_id}
    )
