from typing import Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class ServiceItem(Base):
    __tablename__ = 'service_item'

    service_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='服务项目id')
    service_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, comment='服务名称')
    image: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='服务图片URL')
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='描述')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0启用 1停用)')
    service_sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='排序')

    def __repr__(self):
        return f"<ServiceItem(service_id={self.service_id}, service_name='{self.service_name}')>"
