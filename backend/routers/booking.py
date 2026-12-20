import random
from datetime import date, datetime, time, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from models.user import User
from models.booking import Booking
from schemas.booking import (
    BookingCreate,
    BookingStatusUpdate,
    BookingCancel,
    BookingResponse,
    BookingListResponse,
    BookedSlotItem,
    BookedSlotsResponse,
)
from crud.booking import (
    get_booking_by_id,
    get_bookings,
    get_companion_service,
    get_companion_ids_by_user,
    get_active_bookings_for_update,
    get_active_bookings_in_range,
    create_booking,
    update_booking_status,
)
from crud.companion import get_companion_by_id
from crud.order import get_active_order_by_booking, close_order, refund_order
from utils.auth import get_current_user
from utils.response import success_response
from utils.pagination import PaginationParams
from utils.permissions import (
    require_permission,
    BOOKING_CREATE,
    BOOKING_READ,
    BOOKING_MANAGE,
)

router = APIRouter(prefix="/api/bookings", tags=["bookings"])

# C 端可约时段：免登录（与 frontGame 风格一致）
slot_router = APIRouter(prefix="/api/front/companions", tags=["front"])

# /status 接口允许的状态迁移（取消走 /cancel 接口）
_ALLOWED_TRANSITIONS = {(0, 1), (0, 4), (1, 2)}


def _generate_booking_no() -> str:
    return (
        "BK"
        + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        + f"{random.randint(0, 9999):04d}"
    )


def _range_minutes(start: time, hours: int) -> tuple[int, int]:
    s = start.hour * 60 + start.minute
    return s, s + hours * 60


def _is_companion_side(user: User, booking: Booking) -> bool:
    return booking.companion is not None and booking.companion.user_id == user.id


def _serialize(booking: Booking) -> dict:
    return BookingResponse.model_validate(booking).model_dump()


# --- 下单 ---
@router.post("")
async def create_new_booking(
    booking_data: BookingCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(BOOKING_CREATE)),
):
    companion = await get_companion_by_id(db, booking_data.companion_id)
    if not companion or companion.status != 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="陪玩师不存在或已停用")
    if companion.user_id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能预约自己")

    companion_service = await get_companion_service(db, booking_data.companion_id, booking_data.service_id)
    if not companion_service or companion_service.service is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该陪玩师未提供此服务")
    if companion_service.service.status != 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="服务项目已停用")

    if booking_data.booking_date < date.today():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="预约日期不能早于今天")
    start_min, end_min = _range_minutes(booking_data.start_time, booking_data.hours)
    if end_min > 24 * 60:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="预约时段不能跨越当天")

    # FOR UPDATE 锁住该陪玩当日活跃单，防并发重复占档
    active_bookings = await get_active_bookings_for_update(db, booking_data.companion_id, booking_data.booking_date)
    for booked in active_bookings:
        bs, be = _range_minutes(booked.start_time, booked.hours)
        if bs < end_min and start_min < be:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该时段已被预约，请选择其他时段")

    booking = await create_booking(
        db,
        booking_data,
        user_id=user.id,
        booking_no=_generate_booking_no(),
        service_name=companion_service.service.service_name,
        price=companion_service.price,
    )
    loaded = await get_booking_by_id(db, booking.booking_id)
    return success_response(message="预约下单成功", data=_serialize(loaded or booking))


# --- 我的预约列表 ---
@router.get("")
async def list_my_bookings(
    booking_status: Optional[int] = Query(None, ge=0, le=4, alias="status", description="状态筛选"),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    bookings, total = await get_bookings(
        db, pagination.page, pagination.page_size,
        user_id=user.id, status=booking_status,
    )
    return success_response(
        message="获取预约列表成功",
        data=BookingListResponse(
            items=[BookingResponse.model_validate(b) for b in bookings],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=pagination.total_pages(total),
        ).model_dump()
    )


# --- 接单/管理列表（陪玩本人 / 管理员）---
@router.get("/manage")
async def list_managed_bookings(
    booking_status: Optional[int] = Query(None, ge=0, le=4, alias="status", description="状态筛选"),
    user_id: Optional[int] = Query(None, ge=1, description="下单用户ID(admin筛选)"),
    companion_id: Optional[int] = Query(None, ge=1, description="陪玩师ID筛选"),
    booking_no: Optional[str] = Query(None, max_length=32, description="单号模糊筛选"),
    start_date: Optional[date] = Query(None, description="预约日期区间起(含)"),
    end_date: Optional[date] = Query(None, description="预约日期区间止(含)"),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="开始日期不能晚于结束日期")

    if user.has_permission(BOOKING_MANAGE):
        scoped_companion_ids = None
    else:
        scoped_companion_ids = await get_companion_ids_by_user(db, user.id)
        if not scoped_companion_ids:
            scoped_companion_ids = []
    if scoped_companion_ids is not None and not scoped_companion_ids:
        data = BookingListResponse(
            items=[], total=0, page=pagination.page,
            page_size=pagination.page_size, total_pages=0,
        ).model_dump()
        return success_response(message="获取接单列表成功", data=data)

    bookings, total = await get_bookings(
        db, pagination.page, pagination.page_size,
        user_id=user_id,
        companion_ids=scoped_companion_ids,
        companion_id=companion_id,
        booking_no=booking_no,
        start_date=start_date,
        end_date=end_date,
        status=booking_status,
    )
    return success_response(
        message="获取接单列表成功",
        data=BookingListResponse(
            items=[BookingResponse.model_validate(b) for b in bookings],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=pagination.total_pages(total),
        ).model_dump()
    )


# --- 详情（仅订单相关方）---
@router.get("/{booking_id}")
async def get_booking_detail(
    booking_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    booking = await get_booking_by_id(db, booking_id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="预约不存在")
    if (
        booking.user_id != user.id
        and not _is_companion_side(user, booking)
        and not user.has_permission(BOOKING_READ)
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权查看该预约")
    return success_response(message="获取预约详情成功", data=_serialize(booking))


# --- 状态流转（陪玩确认/拒绝/完成，admin 越权）---
@router.put("/{booking_id}/status")
async def update_booking_status_endpoint(
    booking_id: int,
    status_data: BookingStatusUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if status_data.status not in (1, 2, 4):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="取消请调用取消接口")

    booking = await get_booking_by_id(db, booking_id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="预约不存在")
    if not _is_companion_side(user, booking) and not user.has_permission(BOOKING_MANAGE):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="仅陪玩师本人可操作该预约")
    if (booking.status, status_data.status) not in _ALLOWED_TRANSITIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不允许的状态流转: {booking.status} -> {status_data.status}",
        )

    updated = await update_booking_status(db, booking, status_data.status, status_data.cancel_reason)
    return success_response(message="更新预约状态成功", data=_serialize(updated))


# --- 取消（下单用户；已确认后陪玩也可取消；admin 越权）---
@router.put("/{booking_id}/cancel")
async def cancel_booking_endpoint(
    booking_id: int,
    cancel_data: BookingCancel,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    booking = await get_booking_by_id(db, booking_id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="预约不存在")
    if booking.status not in (0, 1):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前状态不可取消")

    is_owner = booking.user_id == user.id
    is_admin = user.has_permission(BOOKING_MANAGE)
    if booking.status == 0:
        if not (is_owner or is_admin):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="仅下单用户可取消待确认预约")
    else:  # 1 -> 3，任一方取消都需说明原因
        if not (is_owner or is_admin or _is_companion_side(user, booking)):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权取消该预约")
        if not cancel_data.cancel_reason:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="取消已确认预约需填写原因")

    updated = await update_booking_status(db, booking, 3, cancel_data.cancel_reason)
    # 联动订单：已支付→退款(3)；待支付→关闭(2)。真实退款在接入支付渠道时补充
    active_order = await get_active_order_by_booking(db, booking.booking_id)
    if active_order:
        reason = f"预约取消联动: {cancel_data.cancel_reason or '-'}"
        if active_order.status == 1:
            await refund_order(db, active_order, reason)
        else:
            await close_order(db, active_order, reason)
    return success_response(message="取消预约成功", data=_serialize(updated))


# --- 被占时段（免登录，供前端时间表）---
@slot_router.get("/{companion_id}/booked-slots")
async def get_booked_slots(
    companion_id: int,
    slot_date: date = Query(..., alias="date", description="起始日期"),
    days: int = Query(7, ge=1, le=31, description="向后天数(含起始日)"),
    db: AsyncSession = Depends(get_db),
):
    companion = await get_companion_by_id(db, companion_id)
    if not companion:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="陪玩师不存在")

    end_date = slot_date.toordinal() + days - 1
    end_date = date.fromordinal(end_date)
    bookings = await get_active_bookings_in_range(db, companion_id, slot_date, end_date)
    items = [
        BookedSlotItem(
            booking_id=b.booking_id,
            booking_date=b.booking_date,
            start_time=b.start_time,
            end_time=f"{b.start_time.hour + b.hours:02d}:{b.start_time.minute:02d}",
            hours=b.hours,
        )
        for b in bookings
    ]
    return success_response(
        message="获取被占时段成功",
        data=BookedSlotsResponse(
            companion_id=companion_id,
            start_date=slot_date,
            days=days,
            items=items,
        ).model_dump()
    )
