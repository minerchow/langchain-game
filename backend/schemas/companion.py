from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CompanionGameItem(BaseModel):
    """陪玩师会的游戏（companion_game 关联行 + 游戏分类名称）"""

    game_id: int
    game_rank: Optional[str] = Field(None, description="段位")
    game_name: Optional[str] = Field(None, description="游戏分类名称")

    model_config = ConfigDict(from_attributes=True)


class CompanionServiceItem(BaseModel):
    """陪玩师提供的服务（companion_service 关联行 + 服务项目名称）"""

    service_id: int
    price: int = Field(..., description="该服务价格(元/小时)")
    description: Optional[str] = Field(None, description="该服务说明")
    service_name: Optional[str] = Field(None, description="服务项目名称")

    model_config = ConfigDict(from_attributes=True)


class CompanionGameCreate(BaseModel):
    """创建陪玩师时的擅长游戏项"""

    game_id: int = Field(..., description="游戏分类ID(game_category)")
    game_rank: Optional[str] = Field(None, max_length=50, description="段位")


class CompanionServiceCreate(BaseModel):
    """创建陪玩师时的服务项目项"""

    service_id: int = Field(..., description="服务项目ID(service_item)")
    price: int = Field(0, ge=0, description="该服务价格(元/小时)")
    description: Optional[str] = Field(None, max_length=255, description="该服务说明")


class CompanionCreate(BaseModel):
    nick_name: str = Field(..., max_length=50, description="昵称")
    user_id: int = Field(..., description="关联用户ID(user表)，创建时必填绑定")
    gender: int = Field(0, ge=0, le=1, description="性别(0男 1女)")
    age: Optional[int] = Field(None, ge=0, le=120, description="年龄")
    city: Optional[str] = Field(None, max_length=50, description="城市")
    voice: Optional[str] = Field(None, max_length=50, description="声线")
    price: Optional[int] = Field(None, ge=0, description="起步价(元/小时)")
    certified: int = Field(0, ge=0, le=1, description="认证状态(0未认证 1已认证)")
    status: int = Field(0, ge=0, le=1, description="状态(0启用 1停用)")
    tags: Optional[str] = Field(None, max_length=255, description="标签(逗号分隔)")
    intro: Optional[str] = Field(None, max_length=500, description="个人简介")
    avatar: Optional[str] = Field(None, max_length=255, description="头像URL")
    games: list[CompanionGameCreate] = Field(default_factory=list, description="擅长游戏列表")
    services: list[CompanionServiceCreate] = Field(default_factory=list, description="服务项目列表")


class CompanionUpdate(BaseModel):
    """编辑陪玩师：不含 user_id，关联账号创建后不允许修改。"""

    nick_name: Optional[str] = Field(None, max_length=50, description="昵称")
    gender: Optional[int] = Field(None, ge=0, le=1, description="性别(0男 1女)")
    age: Optional[int] = Field(None, ge=0, le=120, description="年龄")
    city: Optional[str] = Field(None, max_length=50, description="城市")
    voice: Optional[str] = Field(None, max_length=50, description="声线")
    price: Optional[int] = Field(None, ge=0, description="起步价(元/小时)")
    certified: Optional[int] = Field(None, ge=0, le=1, description="认证状态(0未认证 1已认证)")
    status: Optional[int] = Field(None, ge=0, le=1, description="状态(0启用 1停用)")
    tags: Optional[str] = Field(None, max_length=255, description="标签(逗号分隔)")
    intro: Optional[str] = Field(None, max_length=500, description="个人简介")
    avatar: Optional[str] = Field(None, max_length=255, description="头像URL")
    games: Optional[list[CompanionGameCreate]] = Field(None, description="擅长游戏列表(整体替换)")
    services: Optional[list[CompanionServiceCreate]] = Field(None, description="服务项目列表(整体替换)")


class CompanionResponse(BaseModel):
    companion_id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = Field(None, description="关联账号用户名(user表)")
    nick_name: str = Field(..., description="昵称")
    gender: int = Field(..., description="性别(0男 1女)")
    age: Optional[int] = None
    city: Optional[str] = None
    avatar: Optional[str] = None
    voice: Optional[str] = None
    price: Optional[int] = Field(None, description="起步价(元/小时)")
    intro: Optional[str] = None
    tags: Optional[str] = None
    certified: int = Field(..., description="认证状态(0未认证 1已认证)")
    status: int = Field(..., description="状态(0启用 1停用)")
    main_game_id: Optional[int] = None
    main_rank: Optional[str] = None
    main_game_name: Optional[str] = Field(None, description="主游戏分类名称")
    created_at: datetime
    updated_at: datetime
    games: list[CompanionGameItem] = []
    services: list[CompanionServiceItem] = []

    model_config = ConfigDict(from_attributes=True)
