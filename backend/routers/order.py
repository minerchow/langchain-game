import random
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from models.user import User
from schemas.order import (
    OrderCreate,
    OrderPay,
    OrderClose,
    OrderResponse,
    OrderListResponse,
    PaymentResponse,
    OrderStatsResponse,
)
from crud.order import (
    get_order_by_id,
    get_orders,
    get_active_order_by_booking,
    get_payments_by_order,
    get_order_stats,
    create_order,
    create_payment,
    mark_order_paid,
    close_order,
)
from crud.booking import get_booking_by_id, update_booking_status
from utils.auth import get_current_user
from utils.response import success_response
from utils.pagination import PaginationParams
from utils.permissions import (
    require_permission,
    ORDER_CREATE,
    ORDER_READ,
    ORDER_MANAGE,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])

# 订单状态: 0待支付 1已支付 2已关闭 3已退款


def _generate_no(prefix: str, length: int = 32) -> str:
    """业务单号：前缀 + UTC时间戳 + 随机数。"""
    random_len = length - len(prefix) - 14
    return (
        prefix
        + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        + f"{random.randint(0, 10 ** random_len - 1):0{random_len}d}"
    )


def _serialize(order) -> dict:
    return OrderResponse.model_validate(order).model_dump()


# --- 创建订单（从预约下单）---
@router.post("")
async def create_new_order(
    order_data: OrderCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(ORDER_CREATE)),
):
    # FOR UPDATE 锁住预约行，串行化“查重+建单”，防并发重复订单
    booking = await get_booking_by_id(db, order_data.booking_id, for_update=True)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="预约不存在")
    if booking.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只能为自己的预约下单")
    if booking.status not in (0, 1):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该预约当前状态不可支付")

    # 幂等：已有未关闭订单则直接返回
    existing = await get_active_order_by_booking(db, booking.booking_id)
    if existing:
        return success_response(message="订单已存在", data=_serialize(existing))

    order = await create_order(
        db,
        order_no=_generate_no("OP"),
        booking_id=booking.booking_id,
        user_id=user.id,
        amount=booking.total_amount,
    )
    loaded = await get_order_by_id(db, order.order_id)
    return success_response(message="订单创建成功", data=_serialize(loaded or order))


# --- 我的订单列表 ---
@router.get("")
async def list_my_orders(
    order_status: Optional[int] = Query(None, ge=0, le=3, alias="status", description="状态筛选"),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    orders, total = await get_orders(db, pagination.page, pagination.page_size, user_id=user.id, status=order_status)
    return success_response(
        message="获取订单列表成功",
        data=OrderListResponse(
            items=[OrderResponse.model_validate(o) for o in orders],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=pagination.total_pages(total),
        ).model_dump()
    )


# --- 管理端列表（ORDER_MANAGE 权限）---
@router.get("/manage")
async def list_managed_orders(
    order_status: Optional[int] = Query(None, ge=0, le=3, alias="status", description="状态筛选"),
    user_id: Optional[int] = Query(None, ge=1, description="下单用户ID(admin筛选)"),
    order_no: Optional[str] = Query(None, max_length=32, description="订单号模糊筛选"),
    start_date: Optional[date] = Query(None, description="创建日期区间起(含)"),
    end_date: Optional[date] = Query(None, description="创建日期区间止(含)"),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(ORDER_MANAGE)),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="开始日期不能晚于结束日期")
    orders, total = await get_orders(
        db, pagination.page, pagination.page_size,
        user_id=user_id, order_no=order_no, status=order_status,
        start_date=start_date, end_date=end_date,
    )
    return success_response(
        message="获取订单列表成功",
        data=OrderListResponse(
            items=[OrderResponse.model_validate(o) for o in orders],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=pagination.total_pages(total),
        ).model_dump()
    )


# --- 管理端统计 ---
@router.get("/stats")
async def get_order_stats_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(ORDER_MANAGE)),
):
    stats = await get_order_stats(db)
    return success_response(
        message="获取订单统计成功",
        data=OrderStatsResponse(**stats).model_dump(),
    )


# --- 详情（本人或 admin）---
@router.get("/{order_id}")
async def get_order_detail(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = await get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.user_id != user.id and not user.has_permission(ORDER_READ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权查看该订单")
    return success_response(message="获取订单详情成功", data=_serialize(order))


# --- 模拟支付 ---
@router.post("/{order_id}/pay")
async def pay_order(
    order_id: int,
    pay_data: OrderPay,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(ORDER_CREATE)),
):
    order = await get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只能支付自己的订单")
    if order.status == 1:
        # 幂等：已支付直接返回成功
        return success_response(message="订单已支付", data=_serialize(order))
    if order.status != 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="订单已关闭，无法支付")

    booking = await get_booking_by_id(db, order.booking_id)
    if booking is None or booking.status not in (0, 1):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="关联预约不可支付")

    payment = await create_payment(
        db,
        payment_no=_generate_no("PM", 64),
        order_id=order.order_id,
        pay_channel=pay_data.pay_channel,
        amount=order.amount,
    )
    # 模拟支付：同一事务内流水置成功、订单置已支付、预约自动确认
    await mark_order_paid(db, order, payment)
    if booking.status == 0:
        await update_booking_status(db, booking, 1)

    loaded = await get_order_by_id(db, order.order_id)
    return success_response(message="支付成功", data=_serialize(loaded or order))


# --- 关闭订单（仅本人：用户取消支付联动取消预约；管理端走预约管理取消，不直接关单）---
@router.put("/{order_id}/close")
async def close_order_endpoint(
    order_id: int,
    close_data: OrderClose,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = await get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="仅下单用户可关闭订单")
    if order.status != 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅待支付订单可关闭")

    updated = await close_order(db, order, close_data.close_reason)
    # 联动取消关联预约(0/1→3)，释放被占的可约时段
    booking = await get_booking_by_id(db, order.booking_id)
    if booking and booking.status in (0, 1):
        await update_booking_status(
            db, booking, 3, f"订单关闭联动取消: {close_data.close_reason}"
        )
    return success_response(message="订单已关闭", data=_serialize(updated))


# --- 支付流水（本人或 admin）---
@router.get("/{order_id}/payments")
async def list_order_payments(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = await get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.user_id != user.id and not user.has_permission(ORDER_READ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权查看该订单")
    payments = await get_payments_by_order(db, order_id)
    return success_response(
        message="获取支付流水成功",
        data=[PaymentResponse.model_validate(p).model_dump() for p in payments],
    )
