from typing import Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Companion(Base):
    __tablename__ = 'companion'

    companion_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='陪玩师ID')
    user_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True, comment='关联用户ID(user表)')
    nick_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, comment='昵称')
    gender: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='性别(0男 1女)')
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment='年龄')
    city: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, comment='城市')
    avatar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='头像URL')
    voice: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, comment='声线')
    price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment='起步价(元/小时)')
    intro: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, comment='个人简介')
    tags: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='标签(逗号分隔)')
    certified: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='认证状态(0未认证 1已认证)')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0启用 1停用)')
    main_game_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True, comment='主游戏ID(game_category)')
    main_rank: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, comment='主游戏段位')

    # 关联用户（无DB级外键，仅ORM relationship维护）
    user: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys="Companion.user_id", primaryjoin="Companion.user_id == User.id", backref="companions"
    )
    # 主游戏（game_category）
    main_game: Mapped[Optional["GameCategory"]] = relationship(
        "GameCategory", foreign_keys="Companion.main_game_id", primaryjoin="Companion.main_game_id == GameCategory.game_id"
    )

    @property
    def main_game_name(self) -> Optional[str]:
        return self.main_game.game_name if self.main_game else None

    @property
    def user_name(self) -> Optional[str]:
        return self.user.username if self.user else None

    def __repr__(self):
        return f"<Companion(companion_id={self.companion_id}, nick_name='{self.nick_name}', user_id={self.user_id})>"
