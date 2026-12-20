from typing import Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from models.base import BaseNoTimestamp


class CompanionService(BaseNoTimestamp):
    __tablename__ = 'companion_service'

    companion_id: Mapped[int] = mapped_column(Integer, primary_key=True, comment='陪玩师ID')
    service_id: Mapped[int] = mapped_column(Integer, primary_key=True, comment='服务项目ID(service_item)')
    price: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='该服务价格(元/小时)')
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='该服务说明')

    # 所属陪玩师；ORM级联删除：删除 Companion 时同步删除其 companion_service 记录（替代原DB级 ON DELETE CASCADE）
    companion: Mapped["Companion"] = relationship(
        "Companion",
        foreign_keys="CompanionService.companion_id",
        primaryjoin="CompanionService.companion_id == Companion.companion_id",
        backref=backref("services", cascade="all, delete-orphan"),
    )
    # 服务项目
    service: Mapped[Optional["ServiceItem"]] = relationship(
        "ServiceItem",
        foreign_keys="CompanionService.service_id",
        primaryjoin="CompanionService.service_id == ServiceItem.service_id",
    )

    @property
    def service_name(self) -> Optional[str]:
        return self.service.service_name if self.service else None

    def __repr__(self):
        return f"<CompanionService(companion_id={self.companion_id}, service_id={self.service_id}, price={self.price})>"
