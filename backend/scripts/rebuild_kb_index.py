"""重建知识库向量集合并重新入库。

适用场景：切换向量距离度量或 Embedding 模型之后，或需要清掉没有对应资料记录的残留片段。
在 backend/ 下执行（需先启动 Chroma 与 MySQL，并配置好 EMBEDDING_API_KEY）：
    .venv/Scripts/python.exe -m scripts.rebuild_kb_index

只对账、不重建（检查资料记录、向量片段和原文件是否一致）：
    .venv/Scripts/python.exe -m scripts.rebuild_kb_index --check

先把所有已入库资料写入临时集合，全部成功后才替换原集合；
任一资料重建失败则中止，原集合保持不变。执行前请先停止主服务，或执行后重启主服务。
"""
import asyncio
import sys
from pathlib import Path

# 保证从 backend 根目录运行时可导入包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from config.db_conf import AsyncSessionLocal, async_engine  # noqa: E402
from models.kbDocument import KbDocument  # noqa: E402
from services import doc_rag_service  # noqa: E402


def check(rows: list[KbDocument]) -> None:
    """对账：列出片段数与记录不符的资料、没有记录的孤儿片段，以及磁盘上的孤儿文件和丢失的原文件。"""
    problems = 0
    unrecorded = 0
    chunk_counts = doc_rag_service.count_doc_chunks()
    for row in rows:
        actual = chunk_counts.get(str(row.id), 0)
        if row.ingested and not row.ingesting:
            if row.chunk_count is None:
                unrecorded += 1  # 旧资料没有记录片段数，重新入库后才有
            elif actual != row.chunk_count:
                problems += 1
                print(f"片段数不符：id={row.id}「{row.original_name}」记录 {row.chunk_count}，向量库 {actual}")
        elif not row.ingested and not row.ingesting and actual:
            problems += 1
            print(f"未入库却有片段：id={row.id}「{row.original_name}」向量库 {actual}")
        if not doc_rag_service.document_path(row.rel_path).is_file():
            problems += 1
            print(f"原文件丢失：id={row.id}「{row.original_name}」")
    for doc_id in sorted(set(chunk_counts) - {str(row.id) for row in rows}):
        problems += 1
        print(f"孤儿片段：doc_id={doc_id} 共 {chunk_counts[doc_id]} 个片段没有对应的资料记录")
    disk_names = {row.disk_name for row in rows}
    for path in sorted(doc_rag_service.KB_DIR.iterdir()):
        if path.is_file() and path.name not in disk_names:
            problems += 1
            print(f"孤儿文件：{path.name}")
    if unrecorded:
        print(f"另有 {unrecorded} 份旧资料没有记录片段数，无法比对，重新入库后会有记录")
    print("对账完成，没有发现问题" if not problems else f"对账完成，发现 {problems} 个问题")


async def main() -> None:
    async with AsyncSessionLocal() as db:
        rows = list((await db.scalars(select(KbDocument).order_by(KbDocument.id))).all())

    if "--check" in sys.argv:
        check(rows)
        return

    documents = [
        (row.id, doc_rag_service.document_path(row.rel_path), row.original_name, row.category, row.ingest_version)
        for row in rows
        if row.ingested
    ]
    if not documents:
        # 没有资料可重建时也要替换集合，否则残留的孤儿片段清不掉
        doc_rag_service.drop_collection()
        print(f"没有已入库的资料，已清空集合 {doc_rag_service.KB_COLLECTION}")
        return
    print(f"开始重建集合 {doc_rag_service.KB_COLLECTION}，共 {len(documents)} 份资料 ...")
    counts = doc_rag_service.rebuild_collection(documents)
    # 重建后片段数可能变化（例如切分参数改过），回写到记录里
    async with AsyncSessionLocal() as db:
        rebuilt = (await db.scalars(select(KbDocument).where(KbDocument.id.in_(counts)))).all()
        for row in rebuilt:
            row.chunk_count = counts[row.id]
        await db.commit()
    print(f"重建完成：{len(documents)} 份资料，{sum(counts.values())} 个片段")


async def run() -> None:
    try:
        await main()
    finally:
        # 脚本结束前主动释放连接池，否则事件循环关闭后连接回收会报 “Event loop is closed”
        await async_engine.dispose()


if __name__ == "__main__":
    asyncio.run(run())
