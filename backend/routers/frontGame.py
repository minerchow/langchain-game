from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from crud.companion import get_companion_with_relations
from crud.frontCompanion import get_front_companions, get_front_filters
from crud.frontGame import get_front_games
from schemas.frontCompanion import (
    FrontCompanionDetailResponse,
    FrontCompanionResponse,
    FrontFilterResponse,
    FrontFilterOption,
)
from schemas.frontGame import FrontGameResponse
from utils.pagination import PaginationParams
from utils.response import success_response

# C 端游戏专区：免登录访问（无 get_current_user 依赖）
router = APIRouter(prefix="/api/front", tags=["front"])


@router.get("/companion/filters")
async def list_front_companion_filters(db: AsyncSession = Depends(get_db)):
    """C 端陪玩师筛选区选项：游戏/服务/段位，免登录。"""
    data = await get_front_filters(db)
    return success_response(
        message="获取筛选项成功",
        data=FrontFilterResponse(
            games=[FrontFilterOption(**g) for g in data["games"]],
            services=[FrontFilterOption(**s) for s in data["services"]],
            ranks=data["ranks"],
        ).model_dump(),
    )


@router.get("/companions")
async def list_front_companions(
    pagination: PaginationParams = Depends(),
    keyword: Optional[str] = Query(None, description="昵称/城市/标签/段位关键词"),
    game_id: Optional[int] = Query(None, description="游戏ID(主游戏或任一游戏)"),
    gender: Optional[int] = Query(None, ge=0, le=1, description="性别(0男 1女)"),
    service_id: Optional[int] = Query(None, description="服务项目ID"),
    rank_tier: Optional[str] = Query(
        None, description="段位档位(peak/king/master/diamond/gold)"
    ),
    price_min: Optional[int] = Query(None, ge=0, description="最低价格(元/小时)"),
    price_max: Optional[int] = Query(None, ge=0, description="最高价格上界(开区间)"),
    sort: str = Query("default", description="排序(default/priceAsc/priceDesc)"),
    db: AsyncSession = Depends(get_db),
):
    """C 端陪玩师列表：支持筛选/排序，免登录。"""
    companions, total = await get_front_companions(
        db,
        pagination.page,
        pagination.page_size,
        keyword=keyword,
        game_id=game_id,
        gender=gender,
        service_id=service_id,
        rank_tier=rank_tier,
        price_min=price_min,
        price_max=price_max,
        sort=sort,
    )
    return success_response(
        message="获取陪玩师列表成功",
        data={
            "items": [
                FrontCompanionResponse.model_validate(c).model_dump()
                for c in companions
            ],
            "total": total,
            "page": pagination.page,
            "page_size": pagination.page_size,
            "total_pages": pagination.total_pages(total),
        },
    )


@router.get("/companion/{companion_id}")
async def get_front_companion_detail(
    companion_id: int,
    db: AsyncSession = Depends(get_db),
):
    """C 端陪玩师详情：资料 + 擅长游戏 + 服务项目，免登录；停用按 404 处理。"""
    companion = await get_companion_with_relations(db, companion_id)
    if not companion or companion.status != 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="陪玩师不存在")
    return success_response(
        message="获取陪玩师详情成功",
        data=FrontCompanionDetailResponse.model_validate(companion).model_dump(),
    )


@router.get("/games")
async def list_front_games(db: AsyncSession = Depends(get_db)):
    games = await get_front_games(db)
    return success_response(
        message="获取游戏列表成功",
        data=[FrontGameResponse.model_validate(g).model_dump() for g in games],
    )
