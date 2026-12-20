"""订单与支付流水数据访问层。

订单不做软删除：关闭/退款是状态流转，历史单仍需可查，不存在 is_deleted 列。
"""
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from models.order import Order, Payment

# 订单活跃状态：未终态（未关闭未退款），创建订单幂等校验用
ACTIVE_ORDER_STATUSES = (0, 1)

_TZ_BEIJING = timezone(timedelta(hours=8))


def _now_beijing() -> datetime:
    return datetime.now(_TZ_BEIJING)


async def get_order_by_id(db: AsyncSession, order_id: int) -> Order | None:
    query = (
        select(Order)
        .options(
            joinedload(Order.user),
            joinedload(Order.booking),
        )
        .where(Order.order_id == order_id)
    )
    result = await db.execute(query)
    return result.scalars().unique().one_or_none()


async def get_active_order_by_booking(
    db: AsyncSession, booking_id: int
) -> Order | None:
    """预约的未关闭订单（待支付/已支付），用于创建订单的幂等校验。"""
    query = (
        select(Order)
        .options(joinedload(Order.booking))
        .where(
            Order.booking_id == booking_id,
            Order.status.in_(ACTIVE_ORDER_STATUSES),
        )
        .order_by(Order.order_id.desc())
        .limit(1)
    )
    result = await db.execute(query)
    return result.scalars().unique().one_or_none()


async def get_orders(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    *,
    user_id: Optional[int] = None,
    order_no: Optional[str] = None,
    status: Optional[int] = None,
    pay_channel: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> tuple[list[Order], int]:
    offset = (page - 1) * page_size

    conditions = []
    if user_id is not None:
        conditions.append(Order.user_id == user_id)
    if order_no:
        conditions.append(Order.order_no.like(f"%{order_no}%"))
    if status is not None:
        conditions.append(Order.status == status)
    if start_date is not None:
        conditions.append(func.date(Order.created_at) >= start_date)
    if end_date is not None:
        conditions.append(func.date(Order.created_at) <= end_date)

    count_query = select(func.count(Order.order_id))
    if conditions:
        count_query = count_query.where(*conditions)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = (
        select(Order)
        .options(
            joinedload(Order.user),
            joinedload(Order.booking),
        )
        .order_by(Order.created_at.desc(), Order.order_id.desc())
        .offset(offset)
        .limit(page_size)
    )
    if conditions:
        query = query.where(*conditions)
    result = await db.execute(query)
    orders = list(result.scalars().unique().all())
    return orders, total


async def create_order(
    db: AsyncSession,
    *,
    order_no: str,
    booking_id: int,
    user_id: int,
    amount: int,
) -> Order:
    order = Order(
        order_no=order_no,
        booking_id=booking_id,
        user_id=user_id,
        amount=amount,
    )
    db.add(order)
    await db.flush()
    await db.refresh(order)
    return order


async def create_payment(
    db: AsyncSession,
    *,
    payment_no: str,
    order_id: int,
    pay_channel: int,
    amount: int,
) -> Payment:
    """创建一笔支付流水，初始状态为支付中。"""
    payment = Payment(
        payment_no=payment_no,
        order_id=order_id,
        pay_channel=pay_channel,
        amount=amount,
    )
    db.add(payment)
    await db.flush()
    await db.refresh(payment)
    return payment


async def mark_order_paid(
    db: AsyncSession, order: Order, payment: Payment
) -> Order:
    """模拟支付成功：流水置成功、订单置已支付。与预约状态联动由路由层负责。"""
    now = _now_beijing()
    payment.status = 1
    payment.paid_at = now
    order.status = 1
    order.pay_time = now
    await db.flush()
    await db.refresh(order)
    return order


async def close_order(db: AsyncSession, order: Order, close_reason: str) -> Order:
    """关闭订单（用户取消支付/超时未付，仅待支付单）。"""
    order.status = 2
    order.close_reason = close_reason
    await db.flush()
    await db.refresh(order)
    return order


async def refund_order(db: AsyncSession, order: Order, reason: str) -> Order:
    """已支付订单退款（模拟环境直接置已退款，真实渠道留接入时补充）。"""
    order.status = 3
    order.close_reason = reason
    await db.flush()
    await db.refresh(order)
    return order


async def get_payments_by_order(db: AsyncSession, order_id: int) -> list[Payment]:
    result = await db.execute(
        select(Payment)
        .where(Payment.order_id == order_id)
        .order_by(Payment.payment_id.desc())
    )
    return list(result.scalars().all())


async def get_order_stats(db: AsyncSession) -> dict:
    """管理端营收概况：累计/今日支付金额、支付单数、待支付数。"""
    now = _now_beijing()
    today = now.date()

    total_result = await db.execute(
        select(func.coalesce(func.sum(Order.amount), 0), func.count(Order.order_id))
        .where(Order.status == 1)
    )
    total_amount, total_paid = total_result.one()

    today_result = await db.execute(
        select(func.coalesce(func.sum(Order.amount), 0))
        .where(Order.status == 1, func.date(Order.pay_time) == today)
    )
    today_amount = today_result.scalar()

    pending_result = await db.execute(
        select(func.count(Order.order_id)).where(Order.status == 0)
    )
    pending = pending_result.scalar()

    return {
        "total_paid_amount": total_amount,
        "today_paid_amount": today_amount,
        "total_paid_orders": total_paid,
        "pending_orders": pending,
    }
