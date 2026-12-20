from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Order(Base):
    __tablename__ = 'pay_order'

    order_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='订单ID')
    order_no: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, comment='订单号(OP+时间戳+随机)')
    booking_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment='关联预约ID(booking表)')
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment='下单用户ID(user表)')
    amount: Mapped[int] = mapped_column(Integer, nullable=False, comment='应付金额(元), 下单时从booking.total_amount快照')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0待支付 1已支付 2已关闭 3已退款)')
    pay_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment='支付完成时间')
    close_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='关闭原因')

    # 关联（无DB级外键，仅ORM relationship维护）
    booking: Mapped["Booking"] = relationship(
        "Booking", foreign_keys=[booking_id], primaryjoin="Order.booking_id == Booking.booking_id"
    )
    user: Mapped["User"] = relationship(
        "User", foreign_keys=[user_id], primaryjoin="Order.user_id == User.id"
    )

    @property
    def user_name(self) -> Optional[str]:
        return self.user.username if self.user else None

    @property
    def booking_no(self) -> Optional[str]:
        return self.booking.booking_no if self.booking else None

    def __repr__(self):
        return f"<Order(order_id={self.order_id}, order_no='{self.order_no}', status={self.status})>"


class Payment(Base):
    __tablename__ = 'payment'

    payment_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='支付流水ID')
    payment_no: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, comment='支付流水号(PM+时间戳+随机)')
    order_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment='订单ID(pay_order表)')
    pay_channel: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='支付渠道(0模拟支付 预留1支付宝 2微信)')
    amount: Mapped[int] = mapped_column(Integer, nullable=False, comment='支付金额(元), 与订单金额一致性校验用')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0支付中 1成功 2失败)')
    callback_data: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='回调/模拟回调附加数据')
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment='成功时间')

    order: Mapped["Order"] = relationship(
        "Order", foreign_keys=[order_id], primaryjoin="Payment.order_id == Order.order_id"
    )

    def __repr__(self):
        return f"<Payment(payment_id={self.payment_id}, payment_no='{self.payment_no}', status={self.status})>"
