from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from models.companion import Companion
from models.companionGame import CompanionGame
from models.companionService import CompanionService
from models.gameCategory import GameCategory
from models.serviceItem import ServiceItem
from models.user import User
from schemas.companion import CompanionCreate, CompanionUpdate


async def get_companion_by_nick_name(
    db: AsyncSession, nick_name: str
) -> Companion | None:
    query = select(Companion).where(Companion.nick_name == nick_name)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def get_companion_by_id(db: AsyncSession, companion_id: int) -> Companion | None:
    query = select(Companion).where(Companion.companion_id == companion_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def get_companion_with_relations(
    db: AsyncSession, companion_id: int
) -> Companion | None:
    """按主键取陪玩师并预加载 user/main_game/games/services，供响应序列化与编辑使用。"""
    query = (
        select(Companion)
        .options(
            joinedload(Companion.user),
            joinedload(Companion.main_game),
            selectinload(Companion.games).selectinload(CompanionGame.game),
            selectinload(Companion.services).selectinload(CompanionService.service),
        )
        .where(Companion.companion_id == companion_id)
    )
    result = await db.execute(query)
    return result.scalars().unique().first()


async def _validate_game_ids(db: AsyncSession, game_ids: list[int]) -> None:
    """校验擅长游戏ID存在且不重复，无效时抛出 ValueError 由路由转为 400。"""
    if len(set(game_ids)) != len(game_ids):
        raise ValueError("擅长游戏中存在重复的游戏")
    result = await db.execute(
        select(GameCategory.game_id).where(GameCategory.game_id.in_(game_ids))
    )
    found = set(result.scalars().all())
    missing = [gid for gid in game_ids if gid not in found]
    if missing:
        raise ValueError(f"游戏分类不存在: {missing}")


async def _validate_service_ids(db: AsyncSession, service_ids: list[int]) -> None:
    """校验服务项目ID存在且不重复，无效时抛出 ValueError 由路由转为 400。"""
    if len(set(service_ids)) != len(service_ids):
        raise ValueError("服务项目中存在重复的服务")
    result = await db.execute(
        select(ServiceItem.service_id).where(ServiceItem.service_id.in_(service_ids))
    )
    found = set(result.scalars().all())
    missing = [sid for sid in service_ids if sid not in found]
    if missing:
        raise ValueError(f"服务项目不存在: {missing}")


async def _validate_user_id(db: AsyncSession, user_id: int) -> None:
    """校验关联用户存在（未软删除）且未绑定其他陪玩师，无效时抛出 ValueError 由路由转为 400。"""
    result = await db.execute(
        select(User.id).where(User.id == user_id, User.is_deleted == False)
    )
    if result.scalar_one_or_none() is None:
        raise ValueError(f"关联用户不存在: {user_id}")
    result = await db.execute(
        select(Companion.companion_id).where(Companion.user_id == user_id)
    )
    if result.scalar_one_or_none() is not None:
        raise ValueError(f"用户 #{user_id} 已绑定其他陪玩师")


async def create_companion(
    db: AsyncSession, data: CompanionCreate
) -> Companion:
    """创建陪玩师及其游戏/服务关联行。

    主游戏沿用列表页约定：取擅长游戏的第一项。
    """
    game_ids = [item.game_id for item in data.games]
    service_ids = [item.service_id for item in data.services]
    if game_ids:
        await _validate_game_ids(db, game_ids)
    if service_ids:
        await _validate_service_ids(db, service_ids)
    await _validate_user_id(db, data.user_id)

    companion = Companion(
        nick_name=data.nick_name,
        user_id=data.user_id,
        gender=data.gender,
        age=data.age,
        city=data.city,
        voice=data.voice,
        price=data.price,
        certified=data.certified,
        status=data.status,
        tags=data.tags,
        intro=data.intro,
        avatar=data.avatar,
        main_game_id=game_ids[0] if game_ids else None,
        main_rank=data.games[0].game_rank if data.games else None,
    )
    db.add(companion)
    await db.flush()

    for item in data.games:
        db.add(
            CompanionGame(
                companion_id=companion.companion_id,
                game_id=item.game_id,
                game_rank=item.game_rank,
            )
        )
    for item in data.services:
        db.add(
            CompanionService(
                companion_id=companion.companion_id,
                service_id=item.service_id,
                price=item.price,
                description=item.description,
            )
        )
    await db.flush()

    # 重新以预加载方式取回，避免 async 会话下懒加载关系字段失败
    loaded = await get_companion_with_relations(db, companion.companion_id)
    assert loaded is not None
    return loaded


async def update_companion(
    db: AsyncSession, companion: Companion, data: CompanionUpdate
) -> Companion:
    """编辑陪玩师（不含 user_id，关联账号不可变）。

    games/services 为整体替换：清空关联行后按提交内容重建；
    擅长游戏更新时，主游戏沿用列表页约定同步为第一项。
    """
    update_data = data.model_dump(exclude_unset=True)
    games_payload = update_data.pop("games", None)
    services_payload = update_data.pop("services", None)

    for field, value in update_data.items():
        setattr(companion, field, value)

    if games_payload is not None:
        await _validate_game_ids(db, [item["game_id"] for item in games_payload])
        # 给 relationship 赋新列表：旧关联行由 delete-orphan 级联清理
        companion.games = [
            CompanionGame(game_id=item["game_id"], game_rank=item["game_rank"])
            for item in games_payload
        ]
        companion.main_game_id = games_payload[0]["game_id"] if games_payload else None
        companion.main_rank = games_payload[0]["game_rank"] if games_payload else None

    if services_payload is not None:
        await _validate_service_ids(
            db, [item["service_id"] for item in services_payload]
        )
        companion.services = [
            CompanionService(
                service_id=item["service_id"],
                price=item["price"],
                description=item["description"],
            )
            for item in services_payload
        ]

    await db.flush()
    # 重新以预加载方式取回，避免 async 会话下懒加载关系字段失败
    loaded = await get_companion_with_relations(db, companion.companion_id)
    assert loaded is not None
    return loaded


async def delete_companion(db: AsyncSession, companion: Companion) -> None:
    """删除陪玩师。

    companion_game / companion_service 关联行由 ORM delete-orphan 级联清理；
    关联用户账号不受影响，其 is_companion 标识因按 companion 表动态计算而自动消失。
    """
    await db.delete(companion)
    await db.flush()


async def get_companions(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    nick_name: str | None = None,
    gender: int | None = None,
    city: str | None = None,
    game_id: int | None = None,
    certified: int | None = None,
    status: int | None = None,
) -> tuple[list[Companion], int]:
    """分页获取陪玩师列表，附带其游戏与服务的关联数据。"""
    offset = (page - 1) * page_size

    conditions = []
    if nick_name:
        conditions.append(Companion.nick_name.like(f"%{nick_name}%"))
    if gender is not None:
        conditions.append(Companion.gender == gender)
    if city:
        conditions.append(Companion.city.like(f"%{city}%"))
    if game_id is not None:
        # 按会玩的游戏过滤：子查询避免 join 导致的行数膨胀
        conditions.append(
            Companion.companion_id.in_(
                select(CompanionGame.companion_id).where(CompanionGame.game_id == game_id)
            )
        )
    if certified is not None:
        conditions.append(Companion.certified == certified)
    if status is not None:
        conditions.append(Companion.status == status)

    count_query = select(func.count(Companion.companion_id))
    if conditions:
        count_query = count_query.where(*conditions)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = (
        select(Companion)
        .options(
            joinedload(Companion.user),
            joinedload(Companion.main_game),
            selectinload(Companion.games).selectinload(CompanionGame.game),
            selectinload(Companion.services).selectinload(CompanionService.service),
        )
        .order_by(Companion.created_at.desc(), Companion.companion_id.desc())
        .offset(offset)
        .limit(page_size)
    )
    if conditions:
        query = query.where(*conditions)
    result = await db.execute(query)
    companions = list(result.scalars().unique().all())

    return companions, total
