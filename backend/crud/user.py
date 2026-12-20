from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from sqlalchemy.orm import joinedload
from fastapi import HTTPException
from models.article import Article
from models.companion import Companion
from models.user import User
from models.role import Role
from schemas.user import UserCreate
from utils.security import get_hash_password_async


async def get_users(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10
) -> tuple[list[User], int]:
    offset = (page - 1) * page_size

    count_query = select(func.count(User.id)).where(User.is_deleted == False)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = select(User).options(joinedload(User.roles)).where(
        User.is_deleted == False
    ).order_by(User.id.asc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    users = list(result.scalars().unique().all())

    # 标记拥有陪玩师身份的用户（companion 表存在关联记录），供用户列表展示
    user_ids = [u.id for u in users]
    companion_uids: set[int] = set()
    if user_ids:
        rows = await db.execute(
            select(Companion.user_id).where(Companion.user_id.in_(user_ids))
        )
        companion_uids = {r[0] for r in rows.all() if r[0] is not None}
    for u in users:
        u.is_companion = u.id in companion_uids

    return users, total


async def get_user_by_username(db: AsyncSession, username: str) -> User | None:
    query = select(User).options(joinedload(User.roles)).where(
        User.username == username, User.is_deleted == False
    )
    result = await db.execute(query)
    return result.scalars().unique().one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    query = select(User).options(joinedload(User.roles)).where(
        User.id == user_id, User.is_deleted == False
    )
    result = await db.execute(query)
    user = result.scalars().unique().one_or_none()
    if user is not None:
        # 与 get_users 保持一致：按 companion 表是否存在关联记录标记陪玩师身份，
        # 否则 /info、/checkLogin 等走此函数的接口序列化时拿到字段默认值 False
        row = await db.execute(
            select(Companion.companion_id).where(Companion.user_id == user.id).limit(1)
        )
        user.is_companion = row.scalar() is not None
    return user


async def create_user(db: AsyncSession, user_data: UserCreate) -> User:
    hashed_password = await get_hash_password_async(user_data.password)
    user = User(username=user_data.username, password=hashed_password)
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def update_user_roles(db: AsyncSession, user: User, role_ids: list[int]) -> User:
    """更新用户的角色关联"""
    roles = []
    if role_ids:
        query = select(Role).where(Role.id.in_(role_ids), Role.is_deleted == False)
        result = await db.execute(query)
        roles = list(result.scalars().all())
        if len(roles) != len(role_ids):
            found_ids = {r.id for r in roles}
            missing = [rid for rid in role_ids if rid not in found_ids]
            raise HTTPException(
                status_code=400,
                detail=f"以下角色不存在: {missing}"
            )
    user.roles = roles
    await db.flush()
    await db.refresh(user)
    # 角色变了，清除该用户的认证快照，下次请求重建
    from utils.auth import invalidate_user_snapshot
    await invalidate_user_snapshot(user.id)
    return user


async def soft_delete_user(db: AsyncSession, user: User) -> User:
    user.is_deleted = True
    await db.execute(
        update(Article)
        .where(Article.user_id == user.id, Article.is_deleted == False)
        .values(is_deleted=True)
    )
    await db.flush()
    await db.refresh(user)
    return user
