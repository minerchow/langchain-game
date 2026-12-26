"""doc_rag_service 里纯逻辑部分的测试。"""
import os
import threading
import unittest
from unittest import mock

from langchain_core.documents import Document

from services import doc_rag_service as svc
from tests.fakes import FakeStore


def chunks(count, doc_id="7"):
    return [
        Document(page_content=f"片段{index}", metadata={"doc_id": doc_id, "category": "game"})
        for index in range(count)
    ]


class EnvTest(unittest.TestCase):
    def test_blank_value_falls_back_to_default(self):
        with mock.patch.dict(os.environ, {"KB_TEST_BLANK": "", "KB_TEST_SET": "x"}):
            self.assertEqual(svc._env("KB_TEST_BLANK", "默认"), "默认")
            self.assertEqual(svc._env("KB_TEST_MISSING", "默认"), "默认")
            self.assertEqual(svc._env("KB_TEST_SET", "默认"), "x")


class ExtractAndSplitTest(unittest.TestCase):
    def test_markdown_sections_follow_headings_and_skip_fences(self):
        text = "# 一\n正文一\n## 子\n正文二\n```python\n# 不是标题\n```\n# 二\n"
        self.assertEqual(
            svc._split_markdown_sections(text),
            [
                ("一", "# 一\n正文一"),
                ("一 > 子", "## 子\n正文二\n```python\n# 不是标题\n```"),
            ],
        )

    def test_detect_encoding_prefers_gb18030_for_short_chinese_text(self):
        self.assertEqual(svc._detect_encoding("你好".encode("gbk")), "gb18030")
        self.assertEqual(svc._detect_encoding("你好".encode()), "utf-8-sig")


class DocumentPathTest(unittest.TestCase):
    def test_rejects_escaping_path(self):
        with self.assertRaises(ValueError):
            svc.document_path("../.env")

    def test_accepts_file_in_kb_dir(self):
        self.assertEqual(svc.document_path("a.md"), (svc.KB_DIR / "a.md").resolve())


class ChunkStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        patcher = mock.patch.object(svc, "_open_collection", lambda **kwargs: self.store)
        patcher.start()
        self.addCleanup(patcher.stop)

    def add(self, doc_id, version, count, category="game"):
        """按 service 的 ID 规则直接写入，模拟之前入库留下的片段。"""
        self.store.add_texts(
            [f"v{version}-{index}" for index in range(count)],
            [{"doc_id": str(doc_id), "category": category}] * count,
            svc.chunk_ids(doc_id, version, count),
        )

    def test_chunk_ids_carry_version(self):
        self.assertEqual(svc.chunk_ids(7, 2, 2), ["kb-doc-7-v2-chunk-0", "kb-doc-7-v2-chunk-1"])

    def test_write_keeps_other_versions_and_legacy_chunks(self):
        self.store.add_texts(["改造前的旧片段"], [{"doc_id": "7"}], ["kb-doc-7-chunk-0"])
        self.add(7, 1, 1)
        self.assertEqual(svc.write_chunks(chunks(3), 7, 2), 3)
        self.assertEqual(
            sorted(self.store.texts),
            sorted(["kb-doc-7-chunk-0", "kb-doc-7-v1-chunk-0", *svc.chunk_ids(7, 2, 3)]),
        )

    def test_failed_write_leaves_nothing_from_that_version(self):
        self.add(7, 1, 2)
        self.store.fail_on = "kb-doc-7-v2-chunk-35"  # 第二批（每批 32 个）里失败
        with self.assertRaises(RuntimeError):
            svc.write_chunks(chunks(40), 7, 2)
        self.assertEqual(sorted(self.store.texts), svc.chunk_ids(7, 1, 2))

    def test_cancelled_write_is_cleaned_up(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(RuntimeError):
            svc.write_chunks(chunks(3), 7, 2, cancel=cancel)
        self.assertEqual(self.store.texts, {})

    def test_delete_version_only_removes_that_version(self):
        self.store.add_texts(["旧"], [{"doc_id": "7"}], ["kb-doc-7-chunk-0"])
        self.add(7, 1, 2)
        self.add(7, 2, 3)
        svc.delete_version_chunks(7, 2)
        self.assertEqual(sorted(self.store.texts), sorted(["kb-doc-7-chunk-0", *svc.chunk_ids(7, 1, 2)]))

    def test_delete_stale_keeps_given_ids(self):
        self.store.add_texts(["旧"], [{"doc_id": "7"}], ["kb-doc-7-chunk-0"])
        self.add(7, 1, 2)
        self.add(7, 2, 3)
        svc.delete_stale_chunks(7, svc.chunk_ids(7, 2, 3))
        self.assertEqual(sorted(self.store.texts), svc.chunk_ids(7, 2, 3))

    def test_delete_by_doc_id_removes_every_version(self):
        self.add(7, 1, 2)
        self.add(7, 2, 3)
        self.add(8, 1, 1)
        svc.delete_by_doc_id(7)
        self.assertEqual(sorted(self.store.texts), svc.chunk_ids(8, 1, 1))

    def test_count_doc_chunks(self):
        self.add(7, 1, 2)
        self.add(8, 1, 1)
        self.assertEqual(svc.count_doc_chunks(), {"7": 2, "8": 1})


if __name__ == "__main__":
    unittest.main()
