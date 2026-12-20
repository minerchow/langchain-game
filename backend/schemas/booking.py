from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BookingCreate(BaseModel):
    companion_id: int = Field(..., description="陪玩师ID")
    service_id: int = Field(..., description="服务项目ID")
    hours: int = Field(..., ge=1, le=4, description="预约时长(小时)")
    booking_date: date = Field(..., description="预约日期")
    start_time: time = Field(..., description="开始时间(整点)")
    remark: Optional[str] = Field(None, max_length=255, description="备注")

    @field_validator("start_time")
    @classmethod
    def _start_time_on_hour(cls, value: time) -> time:
        if value.minute or value.second:
            raise ValueError("开始时间必须为整点")
        return value


class BookingStatusUpdate(BaseModel):
    status: int = Field(..., ge=1, le=4, description="目标状态(1已确认 2已完成 3已取消 4已拒绝)")
    cancel_reason: Optional[str] = Field(None, max_length=255, description="取消/拒绝原因")


class BookingCancel(BaseModel):
    cancel_reason: Optional[str] = Field(None, max_length=255, description="取消原因")


class BookingResponse(BaseModel):
    booking_id: int
    booking_no: str
    user_id: int
    user_name: Optional[str] = None
    companion_id: int
    companion_name: Optional[str] = None
    service_id: int
    service_name: str
    price: int
    hours: int
    total_amount: int
    booking_date: date
    start_time: time
    status: int
    cancel_reason: Optional[str] = None
    remark: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BookingListResponse(BaseModel):
    items: list[BookingResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class BookedSlotItem(BaseModel):
    booking_id: int
    booking_date: date
    start_time: time
    end_time: str = Field(..., description="结束时间 HH:MM，跨零点收尾时为 24:00")
    hours: int


class BookedSlotsResponse(BaseModel):
    companion_id: int
    start_date: date
    days: int
    items: list[BookedSlotItem]
