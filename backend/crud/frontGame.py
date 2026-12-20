from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.companionGame import CompanionGame
from models.companionService import CompanionService
from models.gameCategory import GameCategory


async def get_front_games(db: AsyncSession) -> list[dict]:
    """前台游戏专区列表：game_category 为主表，聚合陪玩师数与最低服务价。

    定价挂在 companion_service(陪玩师×服务项目) 上，与游戏无直接关联，
    这里取「会玩该游戏的陪玩师」全部服务价格的 MIN 作为起步价。
    """
    # 每个游戏的陪玩师数量
    players_sq = (
        select(
            CompanionGame.game_id.label("game_id"),
            func.count(func.distinct(CompanionGame.companion_id)).label("players"),
        )
        .group_by(CompanionGame.game_id)
        .subquery()
    )

    # 每个游戏的最低服务价：陪玩师-游戏 → 陪玩师-服务定价
    price_sq = (
        select(
            CompanionGame.game_id.label("game_id"),
            func.min(CompanionService.price).label("min_price"),
        )
        .join(
            CompanionService,
            CompanionService.companion_id == CompanionGame.companion_id,
        )
        .group_by(CompanionGame.game_id)
        .subquery()
    )

    query = (
        select(
            GameCategory,
            func.coalesce(players_sq.c.players, 0),
            func.coalesce(price_sq.c.min_price, 0),
        )
        .outerjoin(players_sq, players_sq.c.game_id == GameCategory.game_id)
        .outerjoin(price_sq, price_sq.c.game_id == GameCategory.game_id)
        .where(GameCategory.status == 0)
        .order_by(GameCategory.game_sort.asc(), GameCategory.game_id.asc())
    )
    result = await db.execute(query)
    rows = result.all()

    return [
        {
            "game_id": game.game_id,
            "game_name": game.game_name,
            "image": game.image,
            "tags": game.tags,
            "description": game.description,
            "player_count": players,
            "min_price": min_price,
        }
        for game, players, min_price in rows
    ]
