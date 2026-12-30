"""kbDocument 冲突治理：检索加权/过滤、提示词规则、冲突判定、PATCH 校验与软删除 CRUD。"""
import asyncio
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock

from fastapi import HTTPException
from langchain_core.documents import Document

from crud import kbConflict as conflict_crud
from crud import kbDocument as doc_crud
from models.kbConflict import KbConflict
from models.kbDocument import KbDocument
from routers import document, kbAsk, kbConflict
from schemas.kbConflict import KbConflictCreate
from schemas.kbDocument import KbDocumentUpdate
from services import doc_rag_service as svc
from services import kb_conflict_service as conflict_svc


def doc_signal(doc_id, priority=0, uploaded_at="2026-12-27"):
    return svc.DocSignal(doc_id=str(doc_id), priority=priority, uploaded_at=uploaded_at)


class FakeSearchStore:
    """模拟 Chroma 的 similarity_search_with_score，并记录 filter 与查询次数。"""

    def __init__(self, results):
        self.results = results  # (Document, distance) 列表
        self.calls = []

    def similarity_search_with_score(self, query, k=None, filter=None):
        self.calls.append({"query": query, "k": k, "filter": filter})
        return self.results


def hit(doc_id, content, distance, source=None, chunk_index=0):
    return (
        Document(
            page_content=content,
            metadata={"doc_id": str(doc_id), "source": source or f"{doc_id}.md", "chunk_index": chunk_index},
        ),
        distance,
    )


class RetrievalGovernanceTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeSearchStore([])
        self.patchers = [
            mock.patch.object(svc, "_open_collection", return_value=self.store),
            mock.patch.object(svc, "_collection_spaces", {svc.KB_COLLECTION: "cosine"}),
            mock.patch.object(svc, "KB_TOP_K", 3),
            mock.patch.object(svc, "KB_PRIORITY_BONUS", 0.1),
            mock.patch.object(svc, "RERANK_API_KEY", ""),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_no_active_docs_returns_empty_without_touching_chroma(self):
        result = svc._search_docs_sync("规则", "game", {})
        self.assertTrue(result["ok"])
        self.assertEqual(result["items"], [])
        self.assertEqual(self.store.calls, [])

    def test_filter_uses_and_with_category_and_active_doc_ids(self):
        signals = {"1": doc_signal(1), "2": doc_signal(2)}
        svc._search_docs_sync("规则", "game", signals)
        self.assertEqual(
            self.store.calls[0]["filter"],
            {"$and": [{"category": {"$eq": "game"}}, {"doc_id": {"$in": ["1", "2"]}}]},
        )
        self.store.calls.clear()
        svc._search_docs_sync("规则", None, signals)
        self.assertEqual(self.store.calls[0]["filter"], {"doc_id": {"$in": ["1", "2"]}})

    def test_priority_bonus_reorders_near_equal_relevance(self):
        # doc 2 相似度略低，但优先级 2（权威）加分 0.2 后排在前面
        self.store.results = [hit(1, "普通说法", 0.10), hit(2, "权威说法", 0.12)]
        signals = {"1": doc_signal(1, 0, "2026-01-01"), "2": doc_signal(2, 2, "2026-12-27")}
        result = svc._search_docs_sync("规则", "game", signals)
        self.assertTrue(result["ok"])
        self.assertEqual([item["doc_id"] for item in result["items"]], ["2", "1"])
        self.assertEqual(result["items"][0]["priority"], 2)
        self.assertEqual(result["items"][0]["uploaded_at"], "2026-12-27")
        self.assertEqual(result["items"][0]["source"], "2.md")

    def test_similarity_threshold_still_filters_before_ranking(self):
        self.store.results = [hit(1, "不相关", 0.70), hit(2, "相关", 0.30)]
        signals = {"1": doc_signal(1, 2), "2": doc_signal(2, 0)}
        result = svc._search_docs_sync("规则", "game", signals)
        self.assertEqual([item["doc_id"] for item in result["items"]], ["2"])

    def test_chunks_outside_active_signals_are_ignored(self):
        self.store.results = [hit(99, "已作废资料", 0.01), hit(1, "启用资料", 0.30)]
        result = svc._search_docs_sync("规则", "game", {"1": doc_signal(1)})
        self.assertEqual([item["doc_id"] for item in result["items"]], ["1"])


class AskPromptTest(unittest.TestCase):
    def test_context_labels_upload_date_and_priority(self):
        context = kbAsk._build_context([{
            "source": "攻略.md", "location": "规则，第 2 页",
            "content": "县级以下不得起航", "uploaded_at": "2026-12-27", "priority": 2,
        }])
        self.assertIn("（来源：攻略.md（规则，第 2 页）｜上传：2026-12-27｜优先级：权威）", context)
        self.assertIn("县级以下不得起航", context)

    def test_prompt_contains_conflict_rules(self):
        for phrase in ("优先级更高", "上传时间更晚", "分条列出各来源说法", "不要擅自调和", "没有冲突时正常回答"):
            self.assertIn(phrase, kbAsk.QA_PROMPT)

    def test_ask_passes_active_doc_signals_to_search(self):
        docs = [
            SimpleNamespace(id=2, priority=2, created_at=datetime(2026, 12, 27, 10, 0)),
            SimpleNamespace(id=1, priority=0, created_at=datetime(2026, 1, 1, 10, 0)),
        ]
        fake_llm = SimpleNamespace(ainvoke=mock.AsyncMock(return_value=SimpleNamespace(text="按权威资料回答")))
        with mock.patch.object(doc_crud, "list_active_kb_documents", mock.AsyncMock(return_value=docs)), \
             mock.patch.object(kbAsk, "search_docs", mock.AsyncMock(return_value={"ok": True, "items": [{
                 "source": "a.md", "location": "", "content": "内容", "uploaded_at": "2026-12-27", "priority": 2,
             }]})) as search, \
             mock.patch.object(kbAsk, "_get_llm", return_value=fake_llm):
            response = asyncio.run(kbAsk.ask(
                kbAsk.KbAskRequest(question="规则是什么？", category="game"),
                db=object(), user=SimpleNamespace(has_permission=lambda code: True),
            ))
        self.assertEqual(response.status_code, 200)
        signals = search.call_args.args[2]
        self.assertEqual(set(signals), {"1", "2"})
        self.assertEqual(signals["2"], svc.DocSignal("2", 2, "2026-12-27"))
        self.assertEqual(signals["1"].priority, 0)


class AskStreamTest(unittest.IsolatedAsyncioTestCase):
    async def _collect(self, response):
        chunks = [
            chunk.decode() if isinstance(chunk, bytes) else chunk
            async for chunk in response.body_iterator
        ]
        return "".join(chunks)

    async def test_stream_emits_sources_deltas_and_done(self):
        async def astream(messages):
            yield SimpleNamespace(text="第一部分")
            yield SimpleNamespace(text="第二部分")

        fake_llm = SimpleNamespace(astream=astream)
        with mock.patch.object(kbAsk, "_validate_ask", return_value="规则是什么？"), \
             mock.patch.object(kbAsk, "_prepare_ask", mock.AsyncMock(return_value=("prompt", ["a.md"], None))), \
             mock.patch.object(kbAsk, "_get_llm", return_value=fake_llm):
            response = await kbAsk.ask_stream(
                kbAsk.KbAskRequest(question="规则", category="game"), db=object(), user=object()
            )
            body = await self._collect(response)
        self.assertEqual(response.media_type, "text/event-stream")
        self.assertIn('data: {"type": "sources", "sources": ["a.md"]}', body)
        self.assertIn('data: {"type": "delta", "text": "第一部分"}', body)
        self.assertIn('data: {"type": "delta", "text": "第二部分"}', body)
        self.assertTrue(body.endswith('data: {"type": "done"}\n\n'))

    async def test_stream_without_docs_emits_fixed_answer(self):
        with mock.patch.object(kbAsk, "_validate_ask", return_value="规则是什么？"), \
             mock.patch.object(kbAsk, "_prepare_ask", mock.AsyncMock(return_value=(None, [], "未找到相关内容"))):
            response = await kbAsk.ask_stream(
                kbAsk.KbAskRequest(question="规则", category="game"), db=object(), user=object()
            )
            body = await self._collect(response)
        self.assertIn('"text": "未找到相关内容"', body)
        self.assertIn('"type": "done"', body)

    async def test_stream_llm_error_emits_error_event(self):
        async def astream(messages):
            raise RuntimeError("LLM 不可用")
            yield  # pragma: no cover

        with mock.patch.object(kbAsk, "_validate_ask", return_value="规则是什么？"), \
             mock.patch.object(kbAsk, "_prepare_ask", mock.AsyncMock(return_value=("prompt", [], None))), \
             mock.patch.object(kbAsk, "_get_llm", return_value=SimpleNamespace(astream=astream)):
            response = await kbAsk.ask_stream(
                kbAsk.KbAskRequest(question="规则", category="game"), db=object(), user=object()
            )
            body = await self._collect(response)
        self.assertIn('"type": "error"', body)


class ConflictJsonParseTest(unittest.TestCase):
    def test_parses_plain_and_fenced_json(self):
        self.assertEqual(
            conflict_svc.parse_conflict_json('{"conflict": true, "reason": "数值冲突"}'),
            {"conflict": True, "reason": "数值冲突"},
        )
        self.assertEqual(
            conflict_svc.parse_conflict_json('```json\n{"conflict": false, "reason": "仅措辞不同"}\n```'),
            {"conflict": False, "reason": "仅措辞不同"},
        )

    def test_invalid_or_non_bool_returns_none(self):
        self.assertIsNone(conflict_svc.parse_conflict_json("无法判断"))
        self.assertIsNone(conflict_svc.parse_conflict_json('{"conflict": "true"}'))
        self.assertIsNone(conflict_svc.parse_conflict_json("{}"))


class FakeConflictStore:
    """带文档正文的向量集合替身，用于冲突检测。"""

    def __init__(self, own_chunks, hits_by_text):
        self.own_chunks = own_chunks  # [(text, metadata)]
        self.hits_by_text = hits_by_text
        self.filter = None

    def get(self, where=None, include=None):
        return {"documents": [text for text, _ in self.own_chunks],
                "metadatas": [meta for _, meta in self.own_chunks]}

    def similarity_search_with_score(self, text, k=2, filter=None):
        self.filter = filter
        return self.hits_by_text.get(text, [])


class ConflictDetectionTest(unittest.TestCase):
    def test_dedups_pairs_caps_pairs_and_only_saves_confirmed(self):
        own = [
            ("舰队长燃料低于三成不得起航", {"chunk_index": 0}),
            ("每周三晚上八点集训", {"chunk_index": 1}),
        ]
        hits = {
            "舰队长燃料低于三成不得起航": [
                hit(2, "舰队长燃料低于五成不得起航", 0.15, chunk_index=0),
                hit(2, "舰队长燃料低于五成不得起航", 0.10, chunk_index=0),  # 同一配对重复
                hit(3, "每周三晚上九点集训", 0.15, chunk_index=4),
                hit(4, "措辞不同但含义一致", 0.18, chunk_index=1),          # 相似但模型判无冲突
                hit(5, "相似度不足", 0.30, chunk_index=2),                  # 低于 KB_CONFLICT_SIMILARITY
            ],
            "每周三晚上八点集训": [],
        }
        store = FakeConflictStore(own, hits)
        llm = mock.Mock()
        llm.invoke.side_effect = [
            SimpleNamespace(text='{"conflict": true, "reason": "起航燃料门槛冲突"}'),
            SimpleNamespace(text='{"conflict": false, "reason": ""}'),
            SimpleNamespace(text="解析失败"),
        ]
        with mock.patch.object(conflict_svc, "conflict_check_enabled", return_value=True), \
             mock.patch.object(conflict_svc, "_open_collection", return_value=store), \
             mock.patch.object(conflict_svc, "_collection_spaces", {svc.KB_COLLECTION: "cosine"}), \
             mock.patch.object(conflict_svc, "_get_llm", return_value=llm), \
             mock.patch.object(conflict_svc, "KB_CONFLICT_SIMILARITY", 0.8), \
             mock.patch.object(conflict_svc, "KB_CONFLICT_MAX_PAIRS", 20):
            conflicts = conflict_svc.detect_conflicts(7, "game", {
                "2": doc_signal(2), "3": doc_signal(3), "4": doc_signal(4), "5": doc_signal(5),
            })
        self.assertEqual(llm.invoke.call_count, 3)  # 重复配对已去重；推理失败的跳过
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["doc_a_id"], 7)
        self.assertEqual(conflicts[0]["doc_b_id"], 2)
        self.assertEqual(conflicts[0]["chunk_a_index"], 0)
        self.assertEqual(conflicts[0]["chunk_b_index"], 0)
        self.assertEqual(conflicts[0]["similarity"], 0.9)
        self.assertEqual(conflicts[0]["reason"], "起航燃料门槛冲突")
        self.assertEqual(store.filter["$and"][0], {"category": {"$eq": "game"}})
        self.assertEqual(set(store.filter["$and"][1]["doc_id"]["$in"]), {"2", "3", "4", "5"})

    def test_disabled_returns_empty_without_touching_chroma(self):
        with mock.patch.object(conflict_svc, "conflict_check_enabled", return_value=False), \
             mock.patch.object(conflict_svc, "_open_collection") as open_collection:
            self.assertEqual(conflict_svc.detect_conflicts(7, "game", {"2": doc_signal(2)}), [])
            open_collection.assert_not_called()


class GovernanceCrudAndRouteTest(unittest.IsolatedAsyncioTestCase):
    async def test_list_active_filters_inactive_documents(self):
        rows = [
            SimpleNamespace(id=1, is_active=True),
            SimpleNamespace(id=2, is_active=False),
        ]
        fake_db = SimpleNamespace(scalars=mock.AsyncMock(return_value=SimpleNamespace(all=lambda: rows)))
        active = await doc_crud.list_active_kb_documents(fake_db, "game")
        self.assertEqual([row.id for row in active], [1])

    async def test_update_kb_document_uses_partial_update_and_flush(self):
        doc = KbDocument(id=1, original_name="a.md", disk_name="a", rel_path="a", size=1,
                         ext=".md", category="game", ingested=True, is_active=True, priority=0)
        db = SimpleNamespace(flush=mock.AsyncMock(), refresh=mock.AsyncMock())
        updated = await doc_crud.update_kb_document(db, doc, KbDocumentUpdate(priority=2))
        self.assertEqual(updated.priority, 2)
        self.assertTrue(updated.is_active)  # 未传的字段保持默认
        self.assertIsNone(updated.superseded_by)
        db.flush.assert_awaited_once()
        db.refresh.assert_awaited_once()

    async def test_kb_conflict_queries_always_filter_soft_delete(self):
        captured = []

        class Result:
            def scalars(self):
                return SimpleNamespace(all=lambda: [])

        db = SimpleNamespace(execute=mock.AsyncMock(side_effect=lambda stmt: (captured.append(str(stmt)), Result())[1]))
        await conflict_crud.list_kb_conflicts(db, status=0, doc_id=7)
        sql = captured[-1]
        self.assertIn("kb_conflicts.is_deleted = false", sql)
        self.assertIn("kb_conflicts.status = :status_1", sql)
        self.assertIn("kb_conflicts.doc_a_id = :doc_a_id_1", sql)
        self.assertIn("kb_conflicts.doc_b_id = :doc_b_id_1", sql)

    async def test_resolve_conflicts_by_doc_marks_status_and_reason(self):
        objs = [KbConflict(id=1, doc_a_id=7, doc_b_id=2, category="game", chunk_a_index=0,
                           chunk_b_index=0, similarity=0.9, reason="说法不一致")]
        db = SimpleNamespace(
            execute=mock.AsyncMock(return_value=SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: objs))),
            flush=mock.AsyncMock(),
        )
        count = await conflict_crud.resolve_conflicts_by_doc(db, 7)
        self.assertEqual(count, 1)
        self.assertEqual(objs[0].status, 1)
        self.assertIn("资料已作废", objs[0].reason)
        db.flush.assert_awaited_once()

    async def test_patch_validates_priority_and_superseded_by(self):
        with mock.patch.object(document, "_get_doc_or_404", mock.AsyncMock(return_value=SimpleNamespace(id=7, category="game"))), \
             mock.patch.object(document, "check_kb_category", lambda *args: None):
            for priority in (-1, 3):
                with self.assertRaises(HTTPException) as caught:
                    await document.update_document(7, KbDocumentUpdate(priority=priority), object(), object())
                self.assertEqual(caught.exception.status_code, 400)
            with self.assertRaises(HTTPException) as caught:
                await document.update_document(7, KbDocumentUpdate(superseded_by=7), object(), object())
            self.assertEqual(caught.exception.status_code, 400)
            with mock.patch.object(doc_crud, "get_kb_document_by_id", mock.AsyncMock(return_value=None)):
                with self.assertRaises(HTTPException) as caught:
                    await document.update_document(7, KbDocumentUpdate(superseded_by=99), object(), object())
                self.assertEqual(caught.exception.status_code, 400)

    async def test_patch_deactivation_resolves_conflicts(self):
        doc = KbDocument(id=7, original_name="a.md", disk_name="a", rel_path="a", size=1,
                         ext=".md", category="game", ingested=True, is_active=True, priority=0)
        with mock.patch.object(document, "_get_doc_or_404", mock.AsyncMock(return_value=doc)), \
             mock.patch.object(document, "check_kb_category", lambda *args: None), \
             mock.patch.object(doc_crud, "get_kb_document_by_id", mock.AsyncMock(return_value=SimpleNamespace(id=9))), \
             mock.patch.object(doc_crud, "update_kb_document", mock.AsyncMock(return_value=doc)) as update, \
             mock.patch.object(conflict_crud, "resolve_conflicts_by_doc", mock.AsyncMock()) as resolve:
            db = object()
            response = await document.update_document(
                7, KbDocumentUpdate(is_active=False, priority=1, superseded_by=9), db, object()
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(update.call_args.args[2].model_dump(exclude_unset=True),
                         {"is_active": False, "priority": 1, "superseded_by": 9})
        resolve.assert_awaited_once_with(db, 7)

    async def test_conflict_route_validation_and_404(self):
        with self.assertRaises(HTTPException) as caught:
            await kbConflict.list_conflicts(status=2, db=object())
        self.assertEqual(caught.exception.status_code, 400)
        with mock.patch.object(conflict_crud, "get_kb_conflict_by_id", mock.AsyncMock(return_value=None)):
            with self.assertRaises(HTTPException) as caught:
                await kbConflict.resolve_conflict(999, db=object())
        self.assertEqual(caught.exception.status_code, 404)

    async def test_post_ingest_conflict_check_writes_records_and_isolates_errors(self):
        class FakeDb:
            def __init__(self):
                self.committed = False
            async def __aenter__(self):
                return self
            async def __aexit__(self, *exc_info):
                return False
            async def commit(self):
                self.committed = True

        db = FakeDb()
        active = [SimpleNamespace(id=7, priority=0, created_at=None),
                  SimpleNamespace(id=2, priority=2, created_at=datetime(2026, 12, 27))]
        pair = {"doc_a_id": 7, "doc_b_id": 2, "category": "game", "chunk_a_index": 0,
                "chunk_b_index": 0, "similarity": 0.9, "reason": "说法不一致"}
        with mock.patch.object(document, "conflict_check_enabled", return_value=True), \
             mock.patch.object(document, "AsyncSessionLocal", lambda: db), \
             mock.patch.object(doc_crud, "list_active_kb_documents", mock.AsyncMock(return_value=active)), \
             mock.patch.object(document, "detect_conflicts", return_value=[pair]) as detect, \
             mock.patch.object(conflict_crud, "create_kb_conflict", mock.AsyncMock()) as create:
            await document._check_conflicts_after_ingest(7, "game")
        self.assertEqual(set(detect.call_args.args[2]), {"2"})  # 排除自身，保留其他启用资料
        create.assert_awaited_once()
        self.assertTrue(db.committed)

        with mock.patch.object(document, "conflict_check_enabled", return_value=True), \
             mock.patch.object(document, "AsyncSessionLocal", lambda: db), \
             mock.patch.object(doc_crud, "list_active_kb_documents", mock.AsyncMock(return_value=active)), \
             mock.patch.object(document, "detect_conflicts", side_effect=RuntimeError("Chroma 不可用")):
            await document._check_conflicts_after_ingest(7, "game")  # 异常只记日志，不抛出

    async def test_create_kb_conflict_flushes(self):
        obj = KbConflict(id=1, doc_a_id=7, doc_b_id=2, category="game", chunk_a_index=0,
                         chunk_b_index=0, similarity=0.9, reason="冲突")
        db = SimpleNamespace(add=mock.Mock(), flush=mock.AsyncMock(), refresh=mock.AsyncMock())
        data = KbConflictCreate(doc_a_id=7, doc_b_id=2, category="game", chunk_a_index=0,
                                chunk_b_index=0, similarity=0.9, reason="冲突")
        result = await conflict_crud.create_kb_conflict(db, data)
        self.assertEqual(result.doc_a_id, 7)
        db.flush.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
