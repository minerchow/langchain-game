from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from models.serviceItem import ServiceItem
from schemas.serviceItem import ServiceItemCreate, ServiceItemUpdate


async def get_service_item_by_service_id(db: AsyncSession, service_id: int) -> ServiceItem | None:
    query = select(ServiceItem).where(ServiceItem.service_id == service_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def get_service_item_by_name(db: AsyncSession, service_name: str) -> ServiceItem | None:
    query = select(ServiceItem).where(ServiceItem.service_name == service_name)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def create_service_item(
    db: AsyncSession, item_data: ServiceItemCreate
) -> ServiceItem:
    item = ServiceItem(**item_data.model_dump())
    db.add(item)
    await db.flush()
    await db.refresh(item)
    return item


async def update_service_item(
    db: AsyncSession, item: ServiceItem, item_data: ServiceItemUpdate
) -> ServiceItem:
    update_data = item_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(item, field, value)
    await db.flush()
    await db.refresh(item)
    return item


async def delete_service_item(db: AsyncSession, item: ServiceItem) -> None:
    await db.delete(item)
    await db.flush()


async def get_service_items(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    service_name: str | None = None,
    status: int | None = None,
) -> tuple[list[ServiceItem], int]:
    offset = (page - 1) * page_size

    conditions = []
    if service_name:
        conditions.append(ServiceItem.service_name.like(f"%{service_name}%"))
    if status is not None:
        conditions.append(ServiceItem.status == status)

    count_query = select(func.count(ServiceItem.service_id))
    if conditions:
        count_query = count_query.where(*conditions)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = select(ServiceItem)
    if conditions:
        query = query.where(*conditions)
    query = query.order_by(ServiceItem.service_sort.asc(), ServiceItem.service_id.asc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    items = list(result.scalars().all())

    return items, total
