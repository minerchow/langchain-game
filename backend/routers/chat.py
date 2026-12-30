from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import get_db
from models.user import User
from models.chat import ChatConversation
from schemas.chat import (
    ChatConversationCreate,
    ChatConversationResponse,
    ChatConversationListResponse,
    ChatMessageCreate,
    ChatMessageResponse,
    ChatMessageListResponse,
)
from crud.chat import (
    get_conversation_by_id,
    get_conversations_by_user,
    create_conversation,
    update_conversation,
    delete_conversation,
    delete_conversations_by_user,
    get_messages_by_conversation,
    create_message,
)
from utils.response import success_response
from utils.pagination import PaginationParams
from utils.auth import get_current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])


async def _get_own_conversation(
    conversation_id: int, db: AsyncSession, user: User
) -> ChatConversation:
    conversation = await get_conversation_by_id(db, conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    if conversation.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该会话")
    return conversation


@router.get("/conversations")
async def list_conversations(
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """我的会话列表（最近会话在前）。"""
    conversations, total = await get_conversations_by_user(
        db, user.id, pagination.page, pagination.page_size
    )
    return success_response(
        message="获取会话列表成功",
        data=ChatConversationListResponse(
            items=[ChatConversationResponse.model_validate(c) for c in conversations],
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=pagination.total_pages(total),
        ).model_dump(),
    )


@router.post("/conversations")
async def create_new_conversation(
    data: ChatConversationCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = await create_conversation(db, data, user.id)
    return success_response(
        message="创建会话成功",
        data=ChatConversationResponse.model_validate(conversation),
    )


@router.delete("/conversations")
async def clear_conversations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """清空我的全部会话记录。"""
    count = await delete_conversations_by_user(db, user.id)
    return success_response(message="会话记录已清空", data={"deleted": count})


@router.get("/conversations/{conversation_id}/messages")
async def list_conversation_messages(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = await _get_own_conversation(conversation_id, db, user)
    messages, total = await get_messages_by_conversation(db, conversation.id)
    return success_response(
        message="获取会话消息成功",
        data=ChatMessageListResponse(
            items=[ChatMessageResponse.model_validate(m) for m in messages],
            total=total,
        ).model_dump(),
    )


@router.post("/conversations/{conversation_id}/messages")
async def append_conversation_message(
    conversation_id: int,
    data: ChatMessageCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """向会话追加一条消息（补录/续传场景）。"""
    conversation = await _get_own_conversation(conversation_id, db, user)
    message = await create_message(db, conversation.id, data)
    return success_response(
        message="添加消息成功",
        data=ChatMessageResponse.model_validate(message),
    )


@router.put("/conversations/{conversation_id}")
async def rename_conversation(
    conversation_id: int,
    data: ChatConversationCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = await _get_own_conversation(conversation_id, db, user)
    updated = await update_conversation(db, conversation, data.title)
    return success_response(
        message="重命名会话成功",
        data=ChatConversationResponse.model_validate(updated),
    )


@router.delete("/conversations/{conversation_id}")
async def delete_existing_conversation(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = await _get_own_conversation(conversation_id, db, user)
    await delete_conversation(db, conversation)
    return success_response(message="删除会话成功", data={"id": conversation_id})
