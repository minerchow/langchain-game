"""重建知识库向量集合并重新入库。

适用场景：切换向量距离度量或 Embedding 模型之后，或需要清掉没有对应资料记录的残留片段。
在 backend/ 下执行（需先启动 Chroma 与 MySQL，并配置好 EMBEDDING_API_KEY）：
    .venv/Scripts/python.exe -m scripts.rebuild_kb_index

先把所有已入库资料写入临时集合，全部成功后才替换原集合；
任一资料重建失败则中止，原集合保持不变。执行前请先停止主服务，或执行后重启主服务。
"""
import asyncio
import sys
from pathlib import Path

# 保证从 backend 根目录运行时可导入包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from config.db_conf import AsyncSessionLocal  # noqa: E402
from crud import kbDocument as crud  # noqa: E402
from models.kbDocument import KbDocument  # noqa: E402
from services import doc_rag_service  # noqa: E402


async def main() -> None:
    async with AsyncSessionLocal() as db:
        rows = (
            await db.scalars(
                select(KbDocument)
                .where(KbDocument.ingested.is_(True))
                .order_by(KbDocument.id)
            )
        ).all()
        documents = [
            (row.id, crud.document_path(row.rel_path), row.original_name, row.category)
            for row in rows
        ]
    if not documents:
        print("没有已入库的资料，无需重建")
        return
    print(f"开始重建集合 {doc_rag_service.KB_COLLECTION}，共 {len(documents)} 份资料 ...")
    count = doc_rag_service.rebuild_collection(documents)
    print(f"重建完成：{len(documents)} 份资料，{count} 个片段")


if __name__ == "__main__":
    asyncio.run(main())
