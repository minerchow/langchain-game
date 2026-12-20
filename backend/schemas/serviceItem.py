from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ServiceItemBase(BaseModel):
    service_name: str = Field(..., max_length=50, description="服务名称")
    image: Optional[str] = Field(None, max_length=255, description="服务图片URL")
    description: Optional[str] = Field(None, max_length=255, description="描述")
    status: int = Field(0, ge=0, le=1, description="状态(0启用 1停用)")
    service_sort: int = Field(0, ge=0, description="排序")


class ServiceItemCreate(ServiceItemBase):
    pass


class ServiceItemUpdate(BaseModel):
    service_name: Optional[str] = Field(None, max_length=50, description="服务名称")
    image: Optional[str] = Field(None, max_length=255, description="服务图片URL")
    description: Optional[str] = Field(None, max_length=255, description="描述")
    status: Optional[int] = Field(None, ge=0, le=1, description="状态(0启用 1停用)")
    service_sort: Optional[int] = Field(None, ge=0, description="排序")


class ServiceItemResponse(BaseModel):
    service_id: int
    service_name: str
    image: Optional[str] = None
    description: Optional[str] = None
    status: int
    service_sort: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ServiceItemListResponse(BaseModel):
    items: list[ServiceItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
