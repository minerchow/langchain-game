from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from models.gameCategory import GameCategory
from schemas.gameCategory import GameCategoryCreate, GameCategoryUpdate


async def get_game_category_by_game_id(db: AsyncSession, game_id: int) -> GameCategory | None:
    query = select(GameCategory).where(GameCategory.game_id == game_id)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def get_game_category_by_name(db: AsyncSession, game_name: str) -> GameCategory | None:
    query = select(GameCategory).where(GameCategory.game_name == game_name)
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def create_game_category(
    db: AsyncSession, category_data: GameCategoryCreate
) -> GameCategory:
    category = GameCategory(**category_data.model_dump())
    db.add(category)
    await db.flush()
    await db.refresh(category)
    return category


async def update_game_category(
    db: AsyncSession, category: GameCategory, category_data: GameCategoryUpdate
) -> GameCategory:
    update_data = category_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(category, field, value)
    await db.flush()
    await db.refresh(category)
    return category


async def delete_game_category(db: AsyncSession, category: GameCategory) -> None:
    await db.delete(category)
    await db.flush()


async def get_game_categories(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    game_name: str | None = None,
    status: int | None = None,
) -> tuple[list[GameCategory], int]:
    offset = (page - 1) * page_size

    conditions = []
    if game_name:
        conditions.append(GameCategory.game_name.like(f"%{game_name}%"))
    if status is not None:
        conditions.append(GameCategory.status == status)

    count_query = select(func.count(GameCategory.game_id))
    if conditions:
        count_query = count_query.where(*conditions)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = select(GameCategory)
    if conditions:
        query = query.where(*conditions)
    query = query.order_by(GameCategory.game_sort.asc(), GameCategory.game_id.asc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    categories = list(result.scalars().all())

    return categories, total
