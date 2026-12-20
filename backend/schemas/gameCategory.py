from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from typing import Optional


class GameCategoryBase(BaseModel):
    game_name: str = Field(..., max_length=50, description="游戏名称")
    image: Optional[str] = Field(None, max_length=255, description="游戏图片URL")
    tags: Optional[str] = Field(None, max_length=255, description="标签(逗号分隔)")
    description: Optional[str] = Field(None, max_length=255, description="描述")
    status: int = Field(0, ge=0, le=1, description="状态(0启用 1停用)")
    game_sort: int = Field(0, ge=0, description="排序")


class GameCategoryCreate(GameCategoryBase):
    pass


class GameCategoryUpdate(BaseModel):
    game_name: Optional[str] = Field(None, max_length=50, description="游戏名称")
    image: Optional[str] = Field(None, max_length=255, description="游戏图片URL")
    tags: Optional[str] = Field(None, max_length=255, description="标签(逗号分隔)")
    description: Optional[str] = Field(None, max_length=255, description="描述")
    status: Optional[int] = Field(None, ge=0, le=1, description="状态(0启用 1停用)")
    game_sort: Optional[int] = Field(None, ge=0, description="排序")


class GameCategoryResponse(BaseModel):
    game_id: int
    game_name: str
    image: Optional[str] = None
    tags: Optional[str] = None
    description: Optional[str] = None
    status: int
    game_sort: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
