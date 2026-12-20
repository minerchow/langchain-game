from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# 北京时间(UTC+8)：项目所有表时间戳统一用本地时区存储
_TZ_BEIJING = timezone(timedelta(hours=8))


def _now_beijing() -> datetime:
    return datetime.now(_TZ_BEIJING)


class Base(DeclarativeBase):
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now_beijing)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=_now_beijing,
        onupdate=_now_beijing
    )


class BaseNoTimestamp(Base):
    """无 created_at/updated_at 列的抽象基类（companion_game / companion_service 等纯关联表使用）。

    与 Base 共享同一 MetaData 和 registry，仅将继承的时间戳列覆盖为 None 以移除。
    """
    __abstract__ = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None