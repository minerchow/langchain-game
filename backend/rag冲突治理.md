# kbDocument 多资料冲突治理方案

> 状态：方案待执行（本文档落盘时未改动任何代码）。实现时按"Execution Sequence"从第 1 步开始。

## Goal

当同一分类下多份上传资料对同一问题给出不一致内容时，系统有确定的处理策略：

1. 检索前排除已作废资料，检索时按管理员设定的资料优先级加权排序；
2. 进入模型的片段带上上传时间与优先级，提示词要求模型按"优先级高 > 上传时间晚"裁决，无法裁决时如实并列分歧并标注出处，不擅自调和；
3. 资料入库后后台检测与现有启用资料的高相似片段，疑似矛盾的交由模型判定并记录，管理员可据此作废/调整优先级；
4. 通过测试与评测脚本覆盖以上行为。

## Scope / Non-goals

**纳入**：资料启用/作废（含替代关系）、资料优先级、检索过滤与加权、冲突感知提示词、入库冲突检测与列表/处理接口、单元测试、冲突评测脚本、文档补充。

**不纳入**：用户自助选择"以哪份为准"的前端交互、多轮对话式澄清、GraphRAG/结构化知识图谱、OCR、语义去重(mmr)改造、文档版本历史快照（仅保留"被谁替代"的单向指针）。资料仍保持现有硬删除行为。

## Current State And Constraints

- 检索：[backend/services/doc_rag_service.py](backend/services/doc_rag_service.py) `_search_docs_sync`（693-742）按 `category` 过滤 + cosine 相似度，取 `KB_TOP_K=3`（配 rerank 先召回 `RERANK_CANDIDATES=10`），只用 `KB_MIN_SIMILARITY=0.45` 过滤，无任何资料权重/时间信号。
- 问答：[backend/routers/kbAsk.py](backend/routers/kbAsk.py) 把片段与出处拼进 `QA_PROMPT`，temperature=0.3，无冲突规则；片段 metadata 仅有 `source/doc_id/category/chunk_index/section/page`。
- 数据：[backend/models/kbDocument.py](backend/models/kbDocument.py) 无启用/优先级字段；去重只拦同名与字节相同的 `content_hash`。
- 后端硬性约定（见 `backend/AGENTS.md`）：禁止 DB 外键；新表继承 `Base` 并带 `is_deleted` 软删除；CRUD 用 `flush()` 不 `commit()`；迁移只走 Alembic；权限用 `KB_MANAGE` 等常量；响应 `success_response`；测试在 `backend/` 下 `python -m unittest discover -s tests -t .`。
- **关键设计决定**：优先级/上传时间/启用状态只存 DB，不写进 Chroma 片段 metadata，检索与提示词时从 DB 取。这样旧资料无需重新入库即可生效，也避免改优先级后向量元数据过期。

## Design

### 1. 资料治理字段（DB 为唯一事实源）

`KbDocument` 新增：
- `is_active: bool = True`（server_default "1"）：未启用/已作废的资料不参与检索与冲突检测；
- `priority: int = 0`（server_default "0"）：0 普通 / 1 重要 / 2 权威，越大越优先；
- `superseded_by: Optional[int]`：被哪份资料替代（仅记录，无外键）；作废时可选填写，用于追溯。

`created_at` 已由 `Base` 写入北京时间，直接作为"上传时间"信号。

### 2. 检索改造（doc_rag_service）

新增 `DocSignal` 数据类（`doc_id: str, priority: int, uploaded_at: str`），`_search_docs_sync(query, category, doc_signals: Dict[str, DocSignal])` / `search_docs` 增加该入参：
- 没有任何启用资料（`doc_signals` 为空）时直接返回空 items，不查向量库；
- Chroma 过滤条件加上启用文档集合：`{"$and": [{"category": {"$eq": category}}, {"doc_id": {"$in": active_ids}}]}`（无 category 时只保留 `doc_id $in`）；
- 原始相似度仍用 `KB_MIN_SIMILARITY` 过滤；排序分改为 `rank_score = relevance + KB_PRIORITY_BONUS * priority`（新增 env `KB_PRIORITY_BONUS`，默认 `0.1`；未配 rerank 时 relevance 用 cosine 相似度）；
- 返回的 items 增加 `doc_id`、`priority`、`uploaded_at` 字段，供提示词标注。

### 3. 提示词冲突规则（kbAsk）

- `ask` 增加 `db: AsyncSession = Depends(get_db)`，通过 `crud.list_kb_documents(db, category)` 过滤 `is_active` 后构造 `doc_signals` 传给 `search_docs`。
- `_build_context` 的片段头改为：`（来源：{文件名}{（章节，第 N 页）}｜上传：{YYYY-MM-DD}｜优先级：{普通/重要/权威}）`。
- `QA_PROMPT` 在现有规则后追加：
  1. 若不同资料对同一问题说法不一致：以优先级更高的资料为准；优先级相同则以上传时间更晚的为准，并说明采用了哪份；
  2. 优先级与时间都相同仍存在冲突：不要擅自调和或编造一致结论，分条列出各来源说法并标注出处，提示用户资料存在冲突；
  3. 没有冲突时正常回答，仍须标注出处。
- `KbAskResponse` 维持 `{answer, sources}` 不变，`sources` 仍按片段顺序去重。

### 4. 治理接口与响应字段（document 路由）

- `KbDocumentResponse` 增加 `is_active`、`priority`、`superseded_by`。
- 新增 `KbDocumentUpdate`（字段全 Optional：`is_active`、`priority`、`superseded_by`）。
- `PATCH /api/documents/{doc_id}`：需 `KB_MANAGE`；校验 `priority ∈ {0,1,2}`、`superseded_by` 若填须为存在的其他资料；`crud.update_kb_document(db, doc, data)`。
- 置 `is_active=False` 时，自动把涉及该资料的待处理冲突标记为已处理（说明"资料已作废"）。
- 上传接口不变（默认启用、优先级 0，上传后再通过 PATCH 调整）。

### 5. 入库冲突检测（best-effort）

- 新模型 `KbConflict(Base, is_deleted)` → 表 `kb_conflicts`：`doc_a_id`（新入库资料）、`doc_b_id`（库内资料）、`category`、`chunk_a_index`、`chunk_b_index`、`similarity`、`reason`（模型判定理由）、`status`（0 待处理 / 1 已处理）、`is_deleted`；为 `doc_a_id`、`doc_b_id`、`status` 建普通索引。
- 新增 `backend/services/kb_conflict_service.py`：
  - 遍历新资料片段（每个片段复用 `doc_rag_service._open_collection` + 现有 embedding 做 `similarity_search_with_score`，k=2，过滤 `category` 与启用 doc_id，排除自身 doc_id）；
  - `similarity >= KB_CONFLICT_SIMILARITY`（默认 0.8）的配对按 `(doc_b_id, chunk_b_index)` 去重，最多 `KB_CONFLICT_MAX_PAIRS`（默认 20）对；
  - 每对调用 `ChatOpenAI(temperature=0)`（复用 `LLM_*` 环境变量），提示词要求只输出 JSON `{"conflict": true/false, "reason": "..."}`，解析失败按无冲突跳过；
  - 返回确认冲突的列表；任何异常只记日志，不影响入库。
- 接入点：`routers/document.py` 的 `_index_document` 在 `finish_ingest` + commit 成功后，`try` 内调用检测并写 `kb_conflicts`（独立会话、加超时）；受 env `KB_CONFLICT_CHECK`（默认 `"1"`，未配置 LLM 密钥时自动跳过）控制。重新入库同样会触发。
- 新增 `crud/kbConflict.py`：`create_kb_conflict`、`list_kb_conflicts(db, status=None, doc_id=None)`、`resolve_kb_conflict(db, obj)`、`resolve_conflicts_by_doc(db, doc_id)`。
- 新路由 `backend/routers/kbConflict.py`，前缀 `/api/kb-conflicts`，需 `KB_MANAGE`：`GET ""`（可按 `status`/`doc_id` 过滤，平铺列表即可，不引入分页依赖外的复杂结构）、`POST /{id}/resolve`。在 `routers/__init__.py` 与 `main.py` 两处注册。

## Key Files

- [backend/models/kbDocument.py](backend/models/kbDocument.py) — 新增治理字段
- [backend/models/kbConflict.py](backend/models/kbConflict.py) — 新模型（新建）
- [backend/models/__init__.py](backend/models/__init__.py) — 导出 KbConflict
- [backend/schemas/kbDocument.py](backend/schemas/kbDocument.py) — 响应字段、`KbDocumentUpdate`
- [backend/crud/kbDocument.py](backend/crud/kbDocument.py) — 更新函数、启用资料查询
- [backend/crud/kbConflict.py](backend/crud/kbConflict.py) — 冲突 CRUD（新建）
- [backend/services/doc_rag_service.py](backend/services/doc_rag_service.py) — `DocSignal`、检索过滤/加权/返回信号
- [backend/services/kb_conflict_service.py](backend/services/kb_conflict_service.py) — 冲突检测（新建）
- [backend/routers/kbAsk.py](backend/routers/kbAsk.py) — 传 doc_signals、提示词冲突规则、片段头元信息
- [backend/routers/document.py](backend/routers/document.py) — PATCH 治理接口、入库后触发检测
- [backend/routers/kbConflict.py](backend/routers/kbConflict.py) — 冲突路由（新建）
- [backend/routers/__init__.py](backend/routers/__init__.py)、[backend/main.py](backend/main.py) — 注册路由
- [backend/alembic/versions/](backend/alembic/versions/) — 新迁移
- [backend/tests/test_kb_governance.py](backend/tests/test_kb_governance.py) — 单元测试（新建）
- [backend/scripts/eval_kb_conflicts.py](backend/scripts/eval_kb_conflicts.py) — 冲突评测脚本（新建，可选）
- [backend/ragStudy.md](backend/ragStudy.md)、[backend/README.md](backend/README.md) — 文档补充

## Execution Sequence

1. **模型与迁移**：给 `KbDocument` 加 `is_active/priority/superseded_by`；新建 `KbConflict`；`models/__init__.py` 导出。在 `backend/` 执行 `uv run alembic revision --autogenerate -m "add kb governance fields and conflicts"`，人工检查迁移（默认值、索引、无外键），`uv run alembic upgrade head`。
2. **CRUD**：`crud/kbDocument.py` 加 `update_kb_document(db, doc, data)`；`crud/kbConflict.py` 按约定实现四个函数（flush 不 commit，查询带 `is_deleted == False`）。
3. **schemas**：`KbDocumentResponse` 加字段；新增 `KbDocumentUpdate`。
4. **检索**：`doc_rag_service.py` 加 `DocSignal`、`KB_PRIORITY_BONUS`、新过滤与 rank_score、items 附加字段；同步更新 `search_docs` 签名与调用处。
5. **问答**：`kbAsk.py` 注入 `get_db`、构造 `doc_signals`、`_build_context` 标注元信息、`QA_PROMPT` 加冲突规则。
6. **治理接口**：`document.py` 加 `PATCH /api/documents/{doc_id}`（校验 + 更新 + 作废时清理冲突）；上传/列表/预览沿用现有逻辑。
7. **冲突检测与路由**：新建 `kb_conflict_service.py`，在 `_index_document` 成功路径接入（独立会话、异常隔离）；新建 `kbConflict.py` 路由；在两处注册路由。
8. **测试**：新建 `tests/test_kb_governance.py`，覆盖：优先级加权排序（用 mock 的 Chroma 结果）、无启用资料返回空、`$in` 过滤条件构造、提示词片段头标签与冲突规则存在、冲突 JSON 解析、PATCH 校验与作废清理冲突、CRUD 软删除过滤。
9. **评测脚本（可选但推荐）**：仿 `scripts/e2e_kb.py` 写 `scripts/eval_kb_conflicts.py`：对运行中的后端上传两份矛盾资料（不同优先级 / 同优先级各一组），连续提问两次，断言：高优先级组答案采用高优先级来源；同优先级组答案列出分歧且两次一致；输出通过率。
10. **文档**：在 `backend/ragStudy.md` 的问答/检索章节补一段"冲突治理"说明，README 的 kbDocument 节补字段与接口。

## Verification

| 项 | 方式 | 通过标准 |
|---|---|---|
| 编译/导入 | `backend/` 下 `.venv/Scripts/python.exe -c "import main"` | 无异常 |
| 单元测试 | `.venv/Scripts/python.exe -m unittest discover -s tests -t .` | 全部通过（含新增 `test_kb_governance.py`） |
| 迁移 | `uv run alembic upgrade head` 后 `uv run alembic downgrade -1` 再 upgrade | 升降级均无报错，字段默认值正确 |
| 检索过滤/加权 | 单测 mock + 实际：作废一份资料后提问 | 作废资料不再出现在 `sources`；高优先级资料在同等相关时排在前面 |
| 提示词行为 | 手工/脚本：两份矛盾资料（高优先级 vs 低优先级）提问 | 答案采用高优先级来源并标出处；同优先级时答案明示冲突、列两种说法 |
| 冲突检测 | 上传与已有资料矛盾的资料 | `kb_conflicts` 生成待处理记录；LLM 不可用时入库仍成功、无冲突记录 |
| 冲突接口 | `GET /api/kb-conflicts`、`POST /{id}/resolve` | 鉴权（非 `KB_MANAGE` 403）、列表过滤、处理后状态变更 |
| 回归 | 现有 `tests/test_kb_ingest_flow.py` 与正常上传/预览/重新入库/删除 | 行为不变 |

本方案为纯后端 Python，不涉及 ArkTS，无需 `devecocli check arkts`。

## Risks And Compatibility

- **Chroma `$in` 过滤**：启用资料很少/很多都可用；`doc_signals` 为空已提前返回，避免空 `$in`。若未来启用资料上千，再考虑改"停用即删向量"方案（本期不做）。
- **旧数据兼容**：新字段均有默认值（启用、优先级 0），旧资料无需重新入库；旧片段在没有 `uploaded_at` 信号前不会出现（信号来自 DB）。
- **入库检测成本与阻塞**：每份新资料最多 `KB_CONFLICT_MAX_PAIRS` 次相似查询 + LLM 调用，已限量并加超时；异常/无 LLM 密钥只记日志，不影响入库与 `ingest_status`。可随时用 `KB_CONFLICT_CHECK=0` 关闭。
- **模型输出不稳定**：冲突判定要求严格 JSON，解析失败按"无冲突"跳过；temperature=0；误报/漏报属可接受风险，记录仅供管理员参考，不自动改资料状态。
- **优先级被误用**：priority 仅由 `KB_MANAGE` 设置；提示词把"优先级"描述为管理员设定，模型不得自行推断。
- **响应字段变更**：`KbDocumentResponse` 新增字段，前端旧代码会忽略多余字段，向后兼容。
- 新增权限码？不需要，复用 `KB_MANAGE`；若未来拆分需同步 `scripts/init_rbac.py`。

## Rollback

- 关功能：`KB_CONFLICT_CHECK=0` 停止入库检测；`KB_PRIORITY_BONUS=0` 取消优先级加权；提示词冲突规则可单独回退到原 `QA_PROMPT`。
- 代码回退：`git revert` 本次提交（涉及文件见 Key Files）。
- 数据库回退：`uv run alembic downgrade -1` 删除 `kb_conflicts` 表与 `kb_documents` 三个新列；已有资料记录与 Chroma 片段不受影响（本期未改片段 metadata）。
- 冲突检测若产生大量误报：删 `kb_conflicts` 表记录（`UPDATE kb_conflicts SET is_deleted=1`）并关开关即可，不影响检索与问答。
