"""/api/documents 接口背后的入库编排：版本、回写条件、失败与超时时的清理。"""
import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from fastapi import HTTPException

from crud import kbDocument as crud
from models.kbDocument import KbDocument
from routers import document
from services import doc_rag_service as svc
from tests.fakes import FakeSession, FakeStore
from utils.permissions import check_kb_category


def chunks(count):
    return [SimpleNamespace(page_content=f"片段{index}", metadata={"doc_id": "7", "category": "game"}) for index in range(count)]


class IngestStatusTest(unittest.TestCase):
    def status(self, **fields):
        base = dict(original_name="a", disk_name="a", rel_path="a", size=1, ext=".md", category="game")
        return KbDocument(**base, **fields).ingest_status

    def test_states(self):
        self.assertEqual(self.status(ingested=False, ingesting=True, ingest_error=None), "indexing")
        self.assertEqual(self.status(ingested=True, ingesting=True, ingest_error=None), "indexing")
        self.assertEqual(self.status(ingested=True, ingesting=False, ingest_error=None), "ready")
        self.assertEqual(self.status(ingested=True, ingesting=False, ingest_error="x"), "stale")
        self.assertEqual(self.status(ingested=False, ingesting=False, ingest_error="x"), "failed")


class KbCategoryPermissionTest(unittest.TestCase):
    def test_companion_category_needs_its_own_permission(self):
        user = SimpleNamespace(has_permission=lambda code: code == "kb:read")
        check_kb_category(user, "game")
        with self.assertRaises(HTTPException) as caught:
            check_kb_category(user, "companion")
        self.assertEqual(caught.exception.status_code, 403)


class IngestFlowTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = FakeStore()
        # 一条正在入库的记录；finish_ingest 的替身按 crud 里的条件更新语义修改它
        self.row = dict(ingested=False, ingesting=True, ingest_version=1, ingest_error=None, chunk_count=None)
        patchers = [
            mock.patch.object(svc, "_open_collection", lambda **kwargs: self.store),
            mock.patch.object(crud, "get_kb_document_by_id", self.get_doc),
            mock.patch.object(crud, "finish_ingest", self.finish_ingest),
            mock.patch.object(document, "AsyncSessionLocal", FakeSession),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    async def get_doc(self, db, doc_id):
        return SimpleNamespace(id=7, rel_path="a.md", original_name="a.md", category="game")

    async def finish_ingest(self, db, doc_id, version, *, error=None, chunk_count=None):
        if not (self.row["ingesting"] and self.row["ingest_version"] == version):
            return False
        self.row.update(ingesting=False, ingest_error=error)
        if error is None:
            self.row.update(ingested=True, chunk_count=chunk_count)
        return True

    def previous_version(self, version, count):
        self.store.add_texts(
            [f"旧{index}" for index in range(count)], [{"doc_id": "7"}] * count, svc.chunk_ids(7, version, count)
        )

    async def test_first_ingest_marks_ready(self):
        await document._index_document(7, 1, chunks(3))
        self.assertEqual(self.row, dict(ingested=True, ingesting=False, ingest_version=1, ingest_error=None, chunk_count=3))
        self.assertEqual(sorted(self.store.texts), svc.chunk_ids(7, 1, 3))

    async def test_failed_reingest_keeps_previous_version(self):
        self.row.update(ingested=True, ingest_version=2)
        self.previous_version(1, 2)
        self.store.fail_on = svc.chunk_ids(7, 2, 5)[4]
        await document._index_document(7, 2, chunks(5))
        self.assertEqual(sorted(self.store.texts), svc.chunk_ids(7, 1, 2))  # 旧版本仍然可检索
        self.assertTrue(self.row["ingested"])
        self.assertFalse(self.row["ingesting"])
        self.assertIn("入库失败", self.row["ingest_error"])

    async def test_successful_reingest_replaces_previous_version(self):
        self.row.update(ingested=True, ingest_version=2)
        self.previous_version(1, 2)
        self.store.add_texts(["改造前的旧片段"], [{"doc_id": "7"}], ["kb-doc-7-chunk-0"])
        await document._index_document(7, 2, chunks(3))
        self.assertEqual(sorted(self.store.texts), svc.chunk_ids(7, 2, 3))

    async def test_result_of_superseded_attempt_is_discarded(self):
        """入库期间记录被删除或被新的入库取代：回写不生效，这次写入的片段被清掉。"""
        async def finish_ingest(*args, **kwargs):
            return False
        with mock.patch.object(crud, "finish_ingest", finish_ingest):
            await document._index_document(7, 2, chunks(3))
        self.assertEqual(self.store.texts, {})

    async def test_index_timeout_marks_failed_without_waiting(self):
        def slow_write(all_chunks, doc_id, version, cancel=None, **kwargs):
            time.sleep(1.0)
            self.store.add_texts([c.page_content for c in all_chunks], [c.metadata for c in all_chunks], svc.chunk_ids(doc_id, version, len(all_chunks)))

        started = time.monotonic()
        with mock.patch.object(document, "write_chunks", slow_write), mock.patch.object(document, "KB_INDEX_TIMEOUT", 0.2):
            await document._index_document(7, 1, chunks(2))
        self.assertLess(time.monotonic() - started, 0.8)
        self.assertFalse(self.row["ingesting"])
        self.assertIn("未完成", self.row["ingest_error"])

    async def test_batch_continues_after_one_document_fails(self):
        indexed = []

        async def failing_index(doc_id, version, chunks=None):
            indexed.append(doc_id)
            if doc_id == 1:
                raise RuntimeError("数据库不可用")

        with mock.patch.object(document, "_index_document", failing_index):
            await document._index_documents([(1, 1, []), (2, 1, [])])
        self.assertEqual(indexed, [1, 2])


if __name__ == "__main__":
    unittest.main()
