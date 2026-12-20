from typing import Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from models.base import BaseNoTimestamp


class CompanionGame(BaseNoTimestamp):
    __tablename__ = 'companion_game'

    companion_id: Mapped[int] = mapped_column(Integer, primary_key=True, comment='陪玩师ID')
    game_id: Mapped[int] = mapped_column(Integer, primary_key=True, comment='游戏ID(game_category)')
    game_rank: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, comment='段位')

    # 所属陪玩师；ORM级联删除：删除 Companion 时同步删除其 companion_game 记录（替代原DB级 ON DELETE CASCADE）
    companion: Mapped["Companion"] = relationship(
        "Companion",
        foreign_keys="CompanionGame.companion_id",
        primaryjoin="CompanionGame.companion_id == Companion.companion_id",
        backref=backref("games", cascade="all, delete-orphan"),
    )
    # 游戏分类
    game: Mapped[Optional["GameCategory"]] = relationship(
        "GameCategory",
        foreign_keys="CompanionGame.game_id",
        primaryjoin="CompanionGame.game_id == GameCategory.game_id",
    )

    @property
    def game_name(self) -> Optional[str]:
        return self.game.game_name if self.game else None

    def __repr__(self):
        return f"<CompanionGame(companion_id={self.companion_id}, game_id={self.game_id}, game_rank='{self.game_rank}')>"
