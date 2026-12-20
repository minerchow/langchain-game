from typing import Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Banner(Base):
    __tablename__ = 'banner'

    banner_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='轮播图ID')
    title: Mapped[str] = mapped_column(String(50), nullable=False, comment='标题')
    subtitle: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment='副标题')
    tag: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, comment='标签角标文字')
    image: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='轮播图片URL(/profile/upload/..)')
    bg_color: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, comment='回退背景色(图片缺失时, 如 #fff3e8)')
    fg_color: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, comment='回退前景色(标签/按钮色, 如 #07c2a)')
    link_text: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, comment='按钮文字')
    link_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='跳转地址(站内路由)')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0启用 1停用)')
    banner_sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='排序(小的在前)')

    def __repr__(self):
        return f"<Banner(banner_id={self.banner_id}, title='{self.title}', status={self.status})>"
