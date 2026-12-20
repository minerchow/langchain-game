"""预约单数据访问层。

与 AGENTS.md 通用规范的有意偏差：预约单不做软删除——取消是状态流转
（status=3），历史上被取消/拒绝的单仍需可查，不存在 is_deleted 列。
"""
from datetime import date
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from models.booking import Booking
from models.companion import Companion
from models.companionService import CompanionService
from schemas.booking import BookingCreate

# 占用时段的活跃状态：待确认/已确认
ACTIVE_STATUSES = (0, 1)


async def get_booking_by_id(
    db: AsyncSession, booking_id: int, *, for_update: bool = False
) -> Booking | None:
    query = (
        select(Booking)
        .options(
            joinedload(Booking.user),
            joinedload(Booking.companion),
            joinedload(Booking.service),
        )
        .where(Booking.booking_id == booking_id)
    )
    if for_update:
        # 行锁供“查订单+建订单”串行化，防并发重复建单
        query = query.with_for_update()
    result = await db.execute(query)
    return result.scalars().unique().one_or_none()


async def get_bookings(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    *,
    user_id: Optional[int] = None,
    companion_ids: Optional[list[int]] = None,
    companion_id: Optional[int] = None,
    booking_no: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    status: Optional[int] = None,
) -> tuple[list[Booking], int]:
    offset = (page - 1) * page_size

    conditions = []
    if user_id is not None:
        conditions.append(Booking.user_id == user_id)
    if companion_ids is not None:
        conditions.append(Booking.companion_id.in_(companion_ids))
    if companion_id is not None:
        conditions.append(Booking.companion_id == companion_id)
    if booking_no:
        conditions.append(Booking.booking_no.like(f"%{booking_no}%"))
    if start_date is not None:
        conditions.append(Booking.booking_date >= start_date)
    if end_date is not None:
        conditions.append(Booking.booking_date <= end_date)
    if status is not None:
        conditions.append(Booking.status == status)

    count_query = select(func.count(Booking.booking_id))
    if conditions:
        count_query = count_query.where(*conditions)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = (
        select(Booking)
        .options(
            joinedload(Booking.user),
            joinedload(Booking.companion),
        )
        .order_by(Booking.created_at.desc(), Booking.booking_id.desc())
        .offset(offset)
        .limit(page_size)
    )
    if conditions:
        query = query.where(*conditions)
    result = await db.execute(query)
    bookings = list(result.scalars().unique().all())
    return bookings, total


async def get_companion_service(
    db: AsyncSession, companion_id: int, service_id: int
) -> CompanionService | None:
    """取陪玩师某服务的关联行（单价来源），预加载 service_item。"""
    query = (
        select(CompanionService)
        .options(joinedload(CompanionService.service))
        .where(
            CompanionService.companion_id == companion_id,
            CompanionService.service_id == service_id,
        )
    )
    result = await db.execute(query)
    return result.scalars().unique().one_or_none()


async def get_companion_ids_by_user(
    db: AsyncSession, user_id: int
) -> list[int]:
    """当前登录用户绑定的陪玩师ID列表（用于接单视角过滤）。"""
    result = await db.execute(
        select(Companion.companion_id).where(Companion.user_id == user_id)
    )
    return list(result.scalars().all())


async def get_active_bookings_for_update(
    db: AsyncSession, companion_id: int, booking_date: date
) -> list[Booking]:
    """某陪玩某日的活跃预约，FOR UPDATE 锁定范围，防并发重复占档。"""
    query = (
        select(Booking)
        .where(
            Booking.companion_id == companion_id,
            Booking.booking_date == booking_date,
            Booking.status.in_(ACTIVE_STATUSES),
        )
        .with_for_update()
    )
    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def get_active_bookings_in_range(
    db: AsyncSession, companion_id: int, start_date: date, end_date: date
) -> list[Booking]:
    """某陪玩日期区间内的活跃预约，供可约时段计算。"""
    query = (
        select(Booking)
        .where(
            Booking.companion_id == companion_id,
            Booking.booking_date >= start_date,
            Booking.booking_date <= end_date,
            Booking.status.in_(ACTIVE_STATUSES),
        )
        .order_by(Booking.booking_date, Booking.start_time)
    )
    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def create_booking(
    db: AsyncSession,
    data: BookingCreate,
    *,
    user_id: int,
    booking_no: str,
    service_name: str,
    price: int,
) -> Booking:
    booking = Booking(
        **data.model_dump(),
        user_id=user_id,
        booking_no=booking_no,
        service_name=service_name,
        price=price,
        total_amount=price * data.hours,
    )
    db.add(booking)
    await db.flush()
    await db.refresh(booking)
    return booking


async def update_booking_status(
    db: AsyncSession, booking: Booking, status: int,
    cancel_reason: Optional[str] = None,
) -> Booking:
    booking.status = status
    if cancel_reason is not None:
        booking.cancel_reason = cancel_reason
    await db.flush()
    await db.refresh(booking)
    return booking
