from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from models.user import User
from schemas.banner import (
    BannerCreate,
    BannerUpdate,
    BannerResponse,
    BannerListResponse,
)
from crud.banner import (
    get_banners,
    get_banner_by_banner_id,
    create_banner,
    update_banner,
    delete_banner,
    get_enabled_banners,
)
from utils.response import success_response
from utils.pagination import PaginationParams
from utils.auth import get_current_user

router = APIRouter(prefix="/api/banners", tags=["banners"])


# C 端首页轮播：免登录访问（无 get_current_user 依赖），须声明在 /{banner_id} 之前避免被路径参数吞掉
@router.get("/public")
async def list_public_banners(db: AsyncSession = Depends(get_db)):
    banners = await get_enabled_banners(db)
    return success_response(
        message="获取轮播图列表成功",
        data=[BannerResponse.model_validate(banner).model_dump() for banner in banners]
    )


@router.get("")
async def list_banners(
    pagination: PaginationParams = Depends(),
    title: str | None = Query(None, description="标题(模糊匹配)"),
    status: int | None = Query(None, description="状态(0启用 1停用)"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    banners, total = await get_banners(
        db, pagination.page, pagination.page_size, title, status
    )

    return success_response(
        message="获取轮播图列表成功",
        data=BannerListResponse(
            items=[BannerResponse.model_validate(banner) for banner in banners],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=pagination.total_pages(total),
        ).model_dump()
    )


@router.get("/{banner_id}")
async def get_banner_detail(
    banner_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    banner = await get_banner_by_banner_id(db, banner_id)
    if not banner:
        raise HTTPException(status_code=404, detail="轮播图不存在")

    return success_response(
        message="获取轮播图详情成功",
        data=BannerResponse.model_validate(banner).model_dump()
    )


@router.post("")
async def create_new_banner(
    banner_data: BannerCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    banner = await create_banner(db, banner_data)
    return success_response(
        message="创建轮播图成功",
        data=BannerResponse.model_validate(banner).model_dump()
    )


@router.post("/{banner_id}")
async def update_existing_banner(
    banner_id: int,
    banner_data: BannerUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    banner = await get_banner_by_banner_id(db, banner_id)
    if not banner:
        raise HTTPException(status_code=404, detail="轮播图不存在")

    updated_banner = await update_banner(db, banner, banner_data)
    return success_response(
        message="更新轮播图成功",
        data=BannerResponse.model_validate(updated_banner).model_dump()
    )


@router.delete("/{banner_id}")
async def delete_existing_banner(
    banner_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    banner = await get_banner_by_banner_id(db, banner_id)
    if not banner:
        raise HTTPException(status_code=404, detail="轮播图不存在")

    await delete_banner(db, banner)
    return success_response(
        message="删除轮播图成功",
        data={"banner_id": banner_id}
    )
