from typing import Optional

from pydantic import BaseModel, Field


class FrontGameResponse(BaseModel):
    game_id: int
    game_name: str = Field(..., description="游戏名称")
    image: Optional[str] = Field(None, description="游戏图片URL")
    tags: Optional[str] = Field(None, description="标签(逗号分隔)")
    description: Optional[str] = Field(None, description="描述")
    player_count: int = Field(..., description="该游戏下的陪玩师数量")
    min_price: int = Field(..., description="该游戏下陪玩师服务的最低价(元/小时)，无则0")
