from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.chat import ChatConversation, ChatMessage
from schemas.chat import ChatConversationCreate, ChatMessageCreate


async def get_conversation_by_id(db: AsyncSession, conversation_id: int) -> ChatConversation | None:
    query = select(ChatConversation).where(
        ChatConversation.id == conversation_id, ChatConversation.is_deleted == False
    )
    result = await db.execute(query)
    return result.scalars().one_or_none()


async def get_conversations_by_user(
    db: AsyncSession, user_id: int, page: int = 1, page_size: int = 10
) -> tuple[list[ChatConversation], int]:
    """某用户的会话列表，按更新时间倒序（最近会话在前）。"""
    offset = (page - 1) * page_size

    count_query = select(func.count(ChatConversation.id)).where(
        ChatConversation.user_id == user_id, ChatConversation.is_deleted == False
    )
    total = (await db.execute(count_query)).scalar()

    query = (
        select(ChatConversation)
        .where(ChatConversation.user_id == user_id, ChatConversation.is_deleted == False)
        .order_by(ChatConversation.updated_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    conversations = list((await db.execute(query)).scalars().all())
    return conversations, total


async def create_conversation(
    db: AsyncSession, data: ChatConversationCreate, user_id: int
) -> ChatConversation:
    conversation = ChatConversation(**data.model_dump(), user_id=user_id)
    db.add(conversation)
    await db.flush()
    await db.refresh(conversation)
    return conversation


async def update_conversation(
    db: AsyncSession, conversation: ChatConversation, title: str
) -> ChatConversation:
    conversation.title = title
    await db.flush()
    await db.refresh(conversation)
    return conversation


async def delete_conversation(db: AsyncSession, conversation: ChatConversation) -> ChatConversation:
    """软删除会话并连同其消息一起置位。"""
    conversation.is_deleted = True
    await db.flush()
    result = await db.execute(
        select(ChatMessage).where(
            ChatMessage.conversation_id == conversation.id, ChatMessage.is_deleted == False
        )
    )
    for message in result.scalars().all():
        message.is_deleted = True
    await db.flush()
    await db.refresh(conversation)
    return conversation


async def delete_conversations_by_user(db: AsyncSession, user_id: int) -> int:
    """清空某用户的全部会话（含消息），返回删除的会话数。"""
    result = await db.execute(
        select(ChatConversation).where(
            ChatConversation.user_id == user_id, ChatConversation.is_deleted == False
        )
    )
    conversations = result.scalars().all()
    conversation_ids = [c.id for c in conversations]
    if conversation_ids:
        msg_result = await db.execute(
            select(ChatMessage).where(
                ChatMessage.conversation_id.in_(conversation_ids),
                ChatMessage.is_deleted == False,
            )
        )
        for message in msg_result.scalars().all():
            message.is_deleted = True
    for conversation in conversations:
        conversation.is_deleted = True
    await db.flush()
    return len(conversations)


async def get_messages_by_conversation(
    db: AsyncSession, conversation_id: int
) -> tuple[list[ChatMessage], int]:
    """某会话内全部消息，按创建时间正序。"""
    count_query = select(func.count(ChatMessage.id)).where(
        ChatMessage.conversation_id == conversation_id, ChatMessage.is_deleted == False
    )
    total = (await db.execute(count_query)).scalar()

    query = (
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id, ChatMessage.is_deleted == False)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
    )
    messages = list((await db.execute(query)).scalars().all())
    return messages, total


async def create_message(
    db: AsyncSession, conversation_id: int, data: ChatMessageCreate
) -> ChatMessage:
    message = ChatMessage(**data.model_dump(), conversation_id=conversation_id)
    db.add(message)
    await db.flush()
    await db.refresh(message)
    return message
