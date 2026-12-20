from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from models.banner import Banner
from schemas.banner import BannerCreate, BannerUpdate


async def get_banner_by_banner_id(db: AsyncSession, banner_id: int) -> Banner | None:
    query = select(Banner).where(Banner.banner_id == banner_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def create_banner(db: AsyncSession, banner_data: BannerCreate) -> Banner:
    banner = Banner(**banner_data.model_dump())
    db.add(banner)
    await db.flush()
    await db.refresh(banner)
    return banner


async def update_banner(
    db: AsyncSession, banner: Banner, banner_data: BannerUpdate
) -> Banner:
    update_data = banner_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(banner, field, value)
    await db.flush()
    await db.refresh(banner)
    return banner


async def delete_banner(db: AsyncSession, banner: Banner) -> None:
    await db.delete(banner)
    await db.flush()


async def get_banners(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    title: str | None = None,
    status: int | None = None,
) -> tuple[list[Banner], int]:
    offset = (page - 1) * page_size

    conditions = []
    if title:
        conditions.append(Banner.title.like(f"%{title}%"))
    if status is not None:
        conditions.append(Banner.status == status)

    count_query = select(func.count(Banner.banner_id))
    if conditions:
        count_query = count_query.where(*conditions)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = select(Banner)
    if conditions:
        query = query.where(*conditions)
    query = query.order_by(Banner.banner_sort.asc(), Banner.banner_id.asc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    banners = list(result.scalars().all())

    return banners, total


async def get_enabled_banners(db: AsyncSession) -> list[Banner]:
    """C 端首页轮播：仅启用状态，按排序升序（不分页）。"""
    query = (
        select(Banner)
        .where(Banner.status == 0)
        .order_by(Banner.banner_sort.asc(), Banner.banner_id.asc())
    )
    result = await db.execute(query)
    return list(result.scalars().all())
