from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from models.user import User
from schemas.serviceItem import (
    ServiceItemCreate,
    ServiceItemUpdate,
    ServiceItemResponse,
    ServiceItemListResponse,
)
from crud.serviceItem import (
    get_service_items,
    get_service_item_by_service_id,
    get_service_item_by_name,
    create_service_item,
    update_service_item,
    delete_service_item,
)
from utils.response import success_response
from utils.pagination import PaginationParams
from utils.auth import get_current_user

router = APIRouter(prefix="/api/serviceItems", tags=["serviceItems"])


@router.get("")
async def list_service_items(
    pagination: PaginationParams = Depends(),
    service_name: str | None = Query(None, description="服务名称(模糊匹配)"),
    status: int | None = Query(None, description="状态(0启用 1停用)"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    items, total = await get_service_items(
        db, pagination.page, pagination.page_size, service_name, status
    )

    return success_response(
        message="获取服务项目列表成功",
        data=ServiceItemListResponse(
            items=[ServiceItemResponse.model_validate(item) for item in items],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=pagination.total_pages(total),
        ).model_dump()
    )


@router.get("/{service_id}")
async def get_service_item_detail(
    service_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    item = await get_service_item_by_service_id(db, service_id)
    if not item:
        raise HTTPException(status_code=404, detail="服务项目不存在")

    return success_response(
        message="获取服务项目详情成功",
        data=ServiceItemResponse.model_validate(item).model_dump()
    )


@router.post("")
async def create_new_service_item(
    item_data: ServiceItemCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    existing = await get_service_item_by_name(db, item_data.service_name)
    if existing:
        raise HTTPException(status_code=400, detail="服务名称已存在")

    item = await create_service_item(db, item_data)
    return success_response(
        message="创建服务项目成功",
        data=ServiceItemResponse.model_validate(item).model_dump()
    )


@router.post("/{service_id}")
async def update_existing_service_item(
    service_id: int,
    item_data: ServiceItemUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    item = await get_service_item_by_service_id(db, service_id)
    if not item:
        raise HTTPException(status_code=404, detail="服务项目不存在")

    if item_data.service_name and item_data.service_name != item.service_name:
        existing = await get_service_item_by_name(db, item_data.service_name)
        if existing:
            raise HTTPException(status_code=400, detail="服务名称已存在")

    updated_item = await update_service_item(db, item, item_data)
    return success_response(
        message="更新服务项目成功",
        data=ServiceItemResponse.model_validate(updated_item).model_dump()
    )


@router.delete("/{service_id}")
async def delete_existing_service_item(
    service_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    item = await get_service_item_by_service_id(db, service_id)
    if not item:
        raise HTTPException(status_code=404, detail="服务项目不存在")

    await delete_service_item(db, item)
    return success_response(
        message="删除服务项目成功",
        data={"service_id": service_id}
    )
