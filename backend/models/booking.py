from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import Date, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Booking(Base):
    __tablename__ = 'booking'

    booking_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='预约单ID')
    booking_no: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, comment='业务单号')
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment='预约用户ID(user表)')
    companion_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment='陪玩师ID(companion表)')
    service_id: Mapped[int] = mapped_column(Integer, nullable=False, comment='服务项目ID(service_item表)')
    service_name: Mapped[str] = mapped_column(String(50), nullable=False, comment='服务名称快照')
    price: Mapped[int] = mapped_column(Integer, nullable=False, comment='单价快照(元/小时)')
    hours: Mapped[int] = mapped_column(Integer, nullable=False, comment='预约时长(小时)')
    total_amount: Mapped[int] = mapped_column(Integer, nullable=False, comment='总金额(元)')
    booking_date: Mapped[date] = mapped_column(Date, nullable=False, comment='预约日期')
    start_time: Mapped[time] = mapped_column(Time, nullable=False, comment='开始时间')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0待确认 1已确认 2已完成 3已取消 4已拒绝)')
    cancel_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='取消/拒绝原因')
    remark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='用户备注')

    # 关联（无DB级外键，仅ORM relationship维护）
    user: Mapped["User"] = relationship(
        "User", foreign_keys=[user_id], primaryjoin="Booking.user_id == User.id"
    )
    companion: Mapped["Companion"] = relationship(
        "Companion", foreign_keys=[companion_id], primaryjoin="Booking.companion_id == Companion.companion_id"
    )
    service: Mapped["ServiceItem"] = relationship(
        "ServiceItem", foreign_keys=[service_id], primaryjoin="Booking.service_id == ServiceItem.service_id"
    )

    @property
    def user_name(self) -> Optional[str]:
        return self.user.username if self.user else None

    @property
    def companion_name(self) -> Optional[str]:
        return self.companion.nick_name if self.companion else None

    def __repr__(self):
        return f"<Booking(booking_id={self.booking_id}, booking_no='{self.booking_no}', status={self.status})>"
