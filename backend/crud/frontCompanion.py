from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from models.companion import Companion
from models.companionGame import CompanionGame
from models.companionService import CompanionService

# 段位档位 -> 主段位匹配关键词（按档位从高到低，命中即止）
RANK_TIER_KEYWORDS: dict[str, list[str]] = {
    "peak": ["巅峰王者"],
    "king": ["最强王者", "王者"],
    "master": ["大师", "宗师"],
    "diamond": ["钻石", "铂金"],
    "gold": ["黄金", "白银", "青铜"],
}

SORT_FIELDS = {
    "default": (Companion.created_at, Companion.companion_id),
    "priceAsc": (Companion.price, Companion.companion_id),
    "priceDesc": (Companion.price.desc(), Companion.companion_id.desc()),
}


def _rank_conditions(tier: str):
    keywords = RANK_TIER_KEYWORDS.get(tier)
    if not keywords:
        return None
    return or_(*[Companion.main_rank.like(f"%{kw}%") for kw in keywords])


async def get_front_companions(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
    keyword: Optional[str] = None,
    game_id: Optional[int] = None,
    gender: Optional[int] = None,
    service_id: Optional[int] = None,
    rank_tier: Optional[str] = None,
    price_min: Optional[int] = None,
    price_max: Optional[int] = None,
    sort: str = "default",
) -> tuple[list[Companion], int]:
    """C 端陪玩师列表：companion 为主表，关联 game_category 取主游戏名。

    仅返回启用的陪玩师；支持关键词/游戏/性别/服务/段位/价格筛选与排序。
    评分/成单数等聚合指标暂不包含。
    """
    offset = (page - 1) * page_size

    conditions = [Companion.status == 0]
    if keyword:
        like = f"%{keyword}%"
        conditions.append(
            or_(
                Companion.nick_name.like(like),
                Companion.city.like(like),
                Companion.tags.like(like),
                Companion.main_rank.like(like),
            )
        )
    if game_id is not None:
        # 命中主游戏或 companion_game 中任一游戏
        conditions.append(
            or_(
                Companion.main_game_id == game_id,
                select(CompanionGame.companion_id)
                .where(
                    CompanionGame.companion_id == Companion.companion_id,
                    CompanionGame.game_id == game_id,
                )
                .exists(),
            )
        )
    if gender is not None:
        conditions.append(Companion.gender == gender)
    if service_id is not None:
        conditions.append(
            select(CompanionService.companion_id)
            .where(
                CompanionService.companion_id == Companion.companion_id,
                CompanionService.service_id == service_id,
            )
            .exists()
        )
    if rank_tier:
        rank_cond = _rank_conditions(rank_tier)
        if rank_cond is not None:
            conditions.append(rank_cond)
    if price_min is not None:
        conditions.append(Companion.price >= price_min)
    if price_max is not None:
        # 开区间：避免 40 元同时命中 20-40 与 40-60 两档
        conditions.append(Companion.price < price_max)

    count_result = await db.execute(
        select(func.count(Companion.companion_id)).where(*conditions)
    )
    total = count_result.scalar()

    order_by = list(SORT_FIELDS.get(sort, SORT_FIELDS["default"]))
    query = (
        select(Companion)
        .options(joinedload(Companion.main_game))
        .where(*conditions)
        .order_by(*order_by)
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(query)
    companions = list(result.scalars().unique().all())

    return companions, total


async def get_front_filters(db: AsyncSession) -> dict:
    """C 端筛选区选项：游戏/服务取自启用且实际有陪玩师的项，段位取实际去重值。"""
    from models.gameCategory import GameCategory
    from models.serviceItem import ServiceItem

    game_result = await db.execute(
        select(GameCategory.game_id, GameCategory.game_name, GameCategory.game_sort)
        .where(
            GameCategory.status == 0,
            or_(
                select(CompanionGame.companion_id)
                .where(CompanionGame.game_id == GameCategory.game_id)
                .exists(),
                select(Companion.companion_id)
                .where(
                    Companion.main_game_id == GameCategory.game_id,
                    Companion.status == 0,
                )
                .exists(),
            ),
        )
        .order_by(GameCategory.game_sort)
    )
    games = [
        {"id": row.game_id, "name": row.game_name} for row in game_result.all()
    ]

    service_result = await db.execute(
        select(ServiceItem.service_id, ServiceItem.service_name, ServiceItem.service_sort)
        .where(
            ServiceItem.status == 0,
            select(CompanionService.companion_id)
            .where(CompanionService.service_id == ServiceItem.service_id)
            .exists(),
        )
        .order_by(ServiceItem.service_sort)
    )
    services = [
        {"id": row.service_id, "name": row.service_name}
        for row in service_result.all()
    ]

    rank_result = await db.execute(
        select(Companion.main_rank)
        .where(Companion.status == 0, Companion.main_rank.is_not(None))
        .distinct()
    )
    ranks = [row[0] for row in rank_result.all() if row[0]]

    return {"games": games, "services": services, "ranks": ranks}
