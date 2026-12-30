"""测试用的替身：内存版向量集合和数据库会话。"""
from typing import Optional


class FakeStore:
    """内存版向量集合，只实现 doc_rag_service 用到的 add_texts / get / delete。"""

    def __init__(self):
        self.texts: dict = {}
        self.metadatas: dict = {}
        self.fail_on: Optional[str] = None  # 写入这个 ID 时抛错，模拟 Embedding 或 Chroma 故障

    def add_texts(self, texts, metadatas, ids):
        for text, metadata, chunk_id in zip(texts, metadatas, ids):
            if chunk_id == self.fail_on:
                raise RuntimeError("embedding provider 503")
            self.texts[chunk_id] = text
            self.metadatas[chunk_id] = metadata

    def get(self, where=None, include=None, limit=None, offset=None):
        ids = [
            chunk_id for chunk_id, metadata in self.metadatas.items()
            if not where or all(metadata.get(key) == value for key, value in where.items())
        ]
        start = offset or 0
        ids = ids[start:start + limit] if limit else ids[start:]
        return {"ids": ids, "metadatas": [self.metadatas[chunk_id] for chunk_id in ids]}

    def delete(self, ids=None, where=None):
        if where:
            ids = [
                chunk_id for chunk_id, metadata in self.metadatas.items()
                if all(metadata.get(key) == value for key, value in where.items())
            ]
        for chunk_id in ids or []:
            self.texts.pop(chunk_id, None)
            self.metadatas.pop(chunk_id, None)


class FakeSession:
    """后台入库用的数据库会话替身：不连数据库，commit 不做任何事。"""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def commit(self):
        pass

    async def scalars(self, statement):
        """供入库后冲突检测读取启用资料时返回空列表；不连数据库。"""
        class _Empty:
            def all(self):
                return []
        return _Empty()
