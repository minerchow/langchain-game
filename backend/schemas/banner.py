from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BannerBase(BaseModel):
    title: str = Field(..., max_length=50, description="标题")
    subtitle: Optional[str] = Field(None, max_length=100, description="副标题")
    tag: Optional[str] = Field(None, max_length=20, description="标签角标文字")
    image: Optional[str] = Field(None, max_length=255, description="轮播图片URL(/profile/upload/..)")
    bg_color: Optional[str] = Field(None, max_length=10, description="回退背景色(图片缺失时, 如 #fff3e8)")
    fg_color: Optional[str] = Field(None, max_length=10, description="回退前景色(标签/按钮色, 如 #07c2a)")
    link_text: Optional[str] = Field(None, max_length=20, description="按钮文字")
    link_url: Optional[str] = Field(None, max_length=255, description="跳转地址(站内路由)")
    status: int = Field(0, ge=0, le=1, description="状态(0启用 1停用)")
    banner_sort: int = Field(0, ge=0, description="排序(小的在前)")


class BannerCreate(BannerBase):
    pass


class BannerUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=50, description="标题")
    subtitle: Optional[str] = Field(None, max_length=100, description="副标题")
    tag: Optional[str] = Field(None, max_length=20, description="标签角标文字")
    image: Optional[str] = Field(None, max_length=255, description="轮播图片URL(/profile/upload/..)")
    bg_color: Optional[str] = Field(None, max_length=10, description="回退背景色(图片缺失时, 如 #fff3e8)")
    fg_color: Optional[str] = Field(None, max_length=10, description="回退前景色(标签/按钮色, 如 #07c2a)")
    link_text: Optional[str] = Field(None, max_length=20, description="按钮文字")
    link_url: Optional[str] = Field(None, max_length=255, description="跳转地址(站内路由)")
    status: Optional[int] = Field(None, ge=0, le=1, description="状态(0启用 1停用)")
    banner_sort: Optional[int] = Field(None, ge=0, description="排序(小的在前)")


class BannerResponse(BaseModel):
    banner_id: int
    title: str
    subtitle: Optional[str] = None
    tag: Optional[str] = None
    image: Optional[str] = None
    bg_color: Optional[str] = None
    fg_color: Optional[str] = None
    link_text: Optional[str] = None
    link_url: Optional[str] = None
    status: int
    banner_sort: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BannerListResponse(BaseModel):
    items: list[BannerResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
