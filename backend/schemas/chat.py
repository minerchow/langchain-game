from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from typing import Optional


class ChatConversationBase(BaseModel):
    title: str = Field(..., max_length=255, description="会话标题")


class ChatConversationCreate(ChatConversationBase):
    pass


class ChatConversationUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255, description="会话标题")


class ChatConversationResponse(ChatConversationBase):
    id: int
    user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatConversationListResponse(BaseModel):
    items: list[ChatConversationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ChatMessageBase(BaseModel):
    role: str = Field(..., max_length=20, description="消息角色 user/assistant")
    content: Optional[str] = Field(None, description="消息文本内容")


class ChatMessageCreate(ChatMessageBase):
    pass


class ChatMessageResponse(ChatMessageBase):
    id: int
    conversation_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatMessageListResponse(BaseModel):
    items: list[ChatMessageResponse]
    total: int
