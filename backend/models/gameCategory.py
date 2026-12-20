from typing import Optional

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class GameCategory(Base):
    __tablename__ = 'game_category'

    game_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='游戏ID')
    game_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, comment='游戏名称')
    image: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='游戏图片URL')
    tags: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='标签(逗号分隔)')
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='描述')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0启用 1停用)')
    game_sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='排序')

    def __repr__(self):
        return f"<GameCategory(game_id={self.game_id}, game_name='{self.game_name}')>"
