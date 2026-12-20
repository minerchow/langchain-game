"""把陪玩师资料向量化写入 chroma。

在 backend/ 下执行：
    .venv/Scripts/python.exe -m scripts.build_companion_index
需先启动 chroma 服务（CHROMA_HOST:CHROMA_PORT，见 .env）。
按 companion_id 生成固定 ID，重复执行会覆盖旧片段，天然幂等。
"""
import asyncio
import sys
from pathlib import Path

# 保证从 backend 根目录运行时可导入包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import selectinload  # noqa: E402

from config.db_conf import AsyncSessionLocal  # noqa: E402
from models.companion import Companion  # noqa: E402
from models.companionGame import CompanionGame  # noqa: E402
from models.gameCategory import GameCategory  # noqa: E402
from services import rag_service  # noqa: E402


async def build_records() -> list[dict]:
    """从数据库读取启用状态的陪玩师，拼接语义化文本记录。"""
    async with AsyncSessionLocal() as db:
        companions = (
            await db.execute(
                select(Companion)
                .options(selectinload(Companion.main_game))
                .where(Companion.status == 0)
            )
        ).scalars().all()
        records = []
        for c in companions:
            games = (
                await db.execute(
                    select(GameCategory.game_name, CompanionGame.game_rank)
                    .join(CompanionGame, CompanionGame.game_id == GameCategory.game_id)
                    .where(CompanionGame.companion_id == c.companion_id)
                )
            ).all()
            game_text = "、".join(
                f"{g}{'（段位：' + r + '）' if r else ''}" for g, r in games
            ) or "暂无登记游戏"
            text = (
                f"陪玩师「{c.nick_name}」："
                f"{'女' if c.gender == 1 else '男'}"
                f"{f'，{c.age}岁' if c.age else ''}"
                f"{f'，常驻{c.city}' if c.city else ''}"
                f"{f'，起步价{c.price}元/小时' if c.price else ''}。"
                f"会玩的游戏：{game_text}。"
                f"{f'主玩{c.main_game_name}' if c.main_game_name else ''}"
                f"{f'（段位：{c.main_rank}）' if c.main_rank else ''}。"
                f"{f'标签：{c.tags}。' if c.tags else ''}"
                f"{f'简介：{c.intro}' if c.intro else ''}"
            )
            records.append(
                {"companion_id": c.companion_id, "nick_name": c.nick_name, "text": text}
            )
        return records


async def main() -> None:
    records = await build_records()
    if not records:
        print("数据库中没有启用状态的陪玩师，无需入库")
        return
    count = rag_service.ingest_companions(records)
    print(f"已向量化入库 {count} 条陪玩师资料")


if __name__ == "__main__":
    asyncio.run(main())
