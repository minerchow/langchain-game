from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class FrontFilterOption(BaseModel):
    """筛选项通用结构：ID + 名称。"""

    id: int
    name: str


class FrontFilterResponse(BaseModel):
    """C 端陪玩师筛选区选项：游戏/服务取自字典表并保证有陪玩师，段位取自实际数据。

    性别为固定枚举、价格档位为前端固定 UI，均不在此返回。
    """

    games: list[FrontFilterOption] = []
    services: list[FrontFilterOption] = []
    ranks: list[str] = []


class FrontCompanionResponse(BaseModel):
    """C 端陪玩师列表项：companion 表字段 + 关联 game_category 的主游戏名。

    评分、成单数等聚合指标暂不包含。
    """

    companion_id: int
    nick_name: str = Field(..., description="昵称")
    gender: int = Field(..., description="性别(0男 1女)")
    age: Optional[int] = None
    city: Optional[str] = None
    avatar: Optional[str] = Field(None, description="头像URL")
    voice: Optional[str] = Field(None, description="声线")
    price: Optional[int] = Field(None, description="起步价(元/小时)")
    tags: Optional[str] = Field(None, description="标签(逗号分隔)")
    certified: int = Field(..., description="认证状态(0未认证 1已认证)")
    main_rank: Optional[str] = Field(None, description="主游戏段位")
    main_game_id: Optional[int] = None
    main_game_name: Optional[str] = Field(None, description="主游戏分类名称(game_category)")

    model_config = ConfigDict(from_attributes=True)


class FrontCompanionGameItem(BaseModel):
    """C 端详情：擅长游戏（companion_game 关联行 + 游戏分类名称）"""

    game_id: int
    game_rank: Optional[str] = Field(None, description="段位")
    game_name: Optional[str] = Field(None, description="游戏分类名称")

    model_config = ConfigDict(from_attributes=True)


class FrontCompanionServiceItem(BaseModel):
    """C 端详情：服务项目（companion_service 关联行 + 服务项目名称）"""

    service_id: int
    price: int = Field(..., description="该服务价格(元/小时)")
    description: Optional[str] = Field(None, description="该服务说明")
    service_name: Optional[str] = Field(None, description="服务项目名称")

    model_config = ConfigDict(from_attributes=True)


class FrontCompanionDetailResponse(BaseModel):
    """C 端陪玩师详情：companion 字段 + 主游戏名 + 擅长/服务列表。

    不返回 user_id/status 等后台字段；评分、成单数等聚合指标暂无数据表，不包含。
    """

    companion_id: int
    nick_name: str = Field(..., description="昵称")
    gender: int = Field(..., description="性别(0男 1女)")
    age: Optional[int] = None
    city: Optional[str] = None
    avatar: Optional[str] = Field(None, description="头像URL")
    voice: Optional[str] = Field(None, description="声线")
    price: Optional[int] = Field(None, description="起步价(元/小时)")
    intro: Optional[str] = Field(None, description="个人简介")
    tags: Optional[str] = Field(None, description="标签(逗号分隔)")
    certified: int = Field(..., description="认证状态(0未认证 1已认证)")
    main_game_id: Optional[int] = None
    main_rank: Optional[str] = Field(None, description="主游戏段位")
    main_game_name: Optional[str] = Field(None, description="主游戏分类名称")
    created_at: datetime = Field(..., description="入驻时间")
    games: list[FrontCompanionGameItem] = []
    services: list[FrontCompanionServiceItem] = []

    model_config = ConfigDict(from_attributes=True)
