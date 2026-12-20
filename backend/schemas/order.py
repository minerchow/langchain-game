from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class OrderCreate(BaseModel):
    booking_id: int = Field(..., ge=1, description="预约ID")


class OrderPay(BaseModel):
    pay_channel: int = Field(0, ge=0, le=2, description="支付渠道(0模拟支付 预留1支付宝 2微信)")


class OrderClose(BaseModel):
    close_reason: str = Field(..., max_length=255, description="关闭原因")


class OrderResponse(BaseModel):
    order_id: int
    order_no: str
    booking_id: int
    booking_no: Optional[str] = None
    user_id: int
    user_name: Optional[str] = None
    amount: int
    status: int
    pay_time: Optional[datetime] = None
    close_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class PaymentResponse(BaseModel):
    payment_id: int
    payment_no: str
    order_id: int
    pay_channel: int
    amount: int
    status: int
    callback_data: Optional[str] = None
    paid_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrderStatsResponse(BaseModel):
    total_paid_amount: int = Field(..., description="累计支付金额(元)")
    today_paid_amount: int = Field(..., description="今日支付金额(元)")
    total_paid_orders: int = Field(..., description="累计支付订单数")
    pending_orders: int = Field(..., description="待支付订单数")
