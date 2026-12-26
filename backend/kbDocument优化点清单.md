# kbDocument 模块优化点清单

> 生成时间：2026-12-26 · 只读评审，未修改任何代码
> 处理时间：2026-12-26 · 已按清单优化，勾选项为已完成的改动，未做的子项在各条里单独注明
> 范围：`models/kbDocument.py`、`schemas/kbDocument.py`、`crud/kbDocument.py`、`routers/document.py`、`routers/kbAsk.py`、`services/doc_rag_service.py`、`scripts/rebuild_kb_index.py`、`frontend/src/api/kbDocument.ts`、`frontend/src/pages/knowledgeBase/index.tsx`
>
> README「模块实现思路：kbDocument」第 10 节和 `ragStudy.md` 第 12 节里已经记录的已知点（MyISAM 无事务、BackgroundTasks 不是队列、多进程恢复误判、旧集合为 L2、无 OCR、混合检索/多轮对话等演进方向）这里不再重复。

## 上线前必做

1. **执行迁移**：已完成（2026-12-26），数据库在 `a7c3e9f1b5d2`。迁移内容是 `alembic/versions/a7c3e9f1b5d2_add_kb_documents_ingest_versioning.py`：5 列 + 1 个唯一索引，可用 `alembic downgrade -1` 回退。
2. **给角色授权**：已完成一半。权限码 `kb:read`、`kb:read:companion`、`kb:manage` 已写入数据库并绑定到 `admin`（只新增，没有重置任何已有绑定）。其他角色需要资料库权限时，在角色管理里勾选，或重新执行 `scripts/init_rbac.py`（注意它会重置四个预设角色的权限绑定）。
3. **重启 Chroma**：测试中发现 8002 端口上的 Chroma 进程处于故障状态，所有写入都被拒绝，见下面的「Chroma 故障」。关掉 `chroma-8002` 窗口，重新执行 `start_all.bat`。
4. **清理测试资料**：Chroma 恢复后，在页面上删除 `kbtest-长文.txt`（状态为“更新失败”的测试资料）。重启后可以重跑 `scripts/e2e_kb.py` 的 d 组代劳。
5. **旧资料补数据**：两份旧资料已经重新入库，`chunk_count` 已补上；`content_hash` 只有新上传的资料才有。

## 测试结果（2026-12-26，针对运行中的后端 / Chroma / MySQL）

端到端测试脚本在 `backend/scripts/e2e_kb.py`，用法见文件头（登录密码通过环境变量 `KB_E2E_PASSWORD` 传入）。单元测试 21 个全部通过。

| 组 | 内容 | 结果 |
|---|---|---|
| a | 上传 / 列表 / 预览 / 同名与同内容去重 / 20 个上限 / 空文件、扩展名、分类校验 / 长文截断 | 16/16 |
| b | 并发触发重新入库（两次都真实撞上竞态：一个 200 一个 400）/ 失败的重新入库保留旧向量 / stale 再次入库 / 恢复后回到 ready | 8/8 |
| c | 问答答案与出处 / 分类隔离 / 无权限账号 7 类操作全部 403 / 限流第 21 次 429 | 15/15 |
| e | 启动续跑、重试次数用完后放弃 | 2/5，原因见下 |
| d | 删除、对账 | 未完成，原因见下 |

- **测试中发现并修复的问题**：未指定分类的列表接口（`GET /api/documents`）对没有任何资料库权限的登录用户仍会返回游戏资料。已修复，用临时普通账号验证为 403。
- **e 组没过的 3 项都不是逻辑问题**：其中 1 项是续跑后的写入被故障中的 Chroma 拒绝；另 2 项是测试脚本按字节偏移截取中文日志出错，已修正。后端日志里能看到两条恢复记录（`续跑 1 条，放弃 0 条`、`续跑 0 条，放弃 1 条`），“重试次数用完”那条断言也通过了。
- **d 组没跑**：Chroma 故障期间删除资料会在清理向量这一步失败并返回 500，所以没有执行。对账脚本 `rebuild_kb_index.py --check` 单独跑过，结果“没有发现问题”。
- **没测到的路径**：入库或检索超时、Embedding / Chroma 请求超时、重新入库时写向量失败（测试里制造的是提取文本失败）、前端页面在浏览器里的实际操作。

## Chroma 故障（测试中发现，与本次改动无关）

- **现象**：`chromadb.errors.InternalError: Error in compaction: Failed to apply logs to the metadata segment`。8002 端口上正在运行的 Chroma 进程从 10:25 起对任何集合的写入都返回这个错误（同一压力下 341 个请求失败 333 个），检索仍然可用。上游没有修复：chroma-core/chroma [#5552](https://github.com/chroma-core/chroma/issues/5552)、[#5366](https://github.com/chroma-core/chroma/issues/5366)。
- **排查结论**（都是同一个 chromadb 1.5.9 做的对照）：全新数据目录的新实例、挂载现有 `chroma_data` 副本的新实例，在同样的压力下（并发写入、4096 维向量、写后删再写、运行 7 分钟后）全部 0 失败，服务端日志没有错误。说明数据目录没有问题，是那个进程的运行时状态坏了，重启即可恢复。
- **没有确认的部分**：那个进程为什么会坏。唯一没有排除的差别是启动时的临时目录——Chroma 合并元数据段时要写临时文件，而在这台机器上 Python 进程写不了 `C:\Users\Administrator\AppData\Local\Temp`（`tempfile.gettempdir()` 会退化成当前目录）；诊断实例是把 `TEMP` 指到工作区里才正常的。所以 `start_all.bat` 里给 Chroma 单独指定了可写的 `TEMP`（`backend\data\tmp`），这是预防措施，不确定是否对症。
- **怎么确认**：重启 Chroma 后，在启动它的那个控制台里执行 `.venv\Scripts\python.exe -c "import tempfile; print(tempfile.gettempdir())"`。如果打印的不是 `C:\Users\...\Temp` 而是 backend 目录，就说明是临时目录不可写导致的。如果打印正常但过一阵又出现同样的报错，需要看 `chroma-8002` 窗口里 `Error in compaction` 下面的详细错误。

## 验证情况（改动当时）

- 已验证：`backend/tests/` 下 21 个单元测试通过；`main.py` 及全部路由可正常导入；前端 `tsc --noEmit` 和 eslint 通过。
- 未验证：前端页面没有在浏览器里实际操作过；下面的端到端测试不覆盖前端。

## 一、会丢数据或卡死（优先处理）

- [x] 1. **重新入库可被触发两次，结果是“已入库”但向量为 0**
  - 位置：`routers/document.py` `reingest_document`、`crud/kbDocument.py` `begin_reingest`
  - 问题：触发入库是“读状态、判断、再写入”，不是原子操作，两个并发请求都能通过“不在入库中”的检查。第二个任务回写时匹配 0 行，被当成“记录已删除”，于是清空全部片段。
  - 已处理：触发入库改成条件更新（不在入库中、且版本号未变才生效），并发时只有一个请求能开始，另一个得到 400。回写按版本号匹配（`finish_ingest`）。

- [x] 2. **原本正常的资料，重新入库失败后旧向量也被清空**
  - 位置：`services/doc_rag_service.py` `chunk_ids` / `write_chunks` / `delete_stale_chunks` / `delete_version_chunks`
  - 问题：片段 ID 不带版本，新片段原地覆盖旧片段；失败后按文档整体删除，新旧一起清掉。
  - 已处理：片段 ID 改为 `kb-doc-{doc_id}-v{版本号}-chunk-{序号}`。入库成功后先清理旧版本再回写状态；失败只清理这次写入的片段，旧版本继续可检索。新增状态 `stale`（已入库但最近一次重新入库失败），页面上显示为“更新失败”。

- [x] 3. **入库和检索链路没有任何超时**
  - 位置：`services/doc_rag_service.py` `_get_chroma_client` / `get_embeddings` / `search_docs`，`routers/document.py` `_index_document`
  - 问题：chromadb 1.5.9 的 `HttpClient` 没有超时参数，底层是 `httpx.Client(timeout=None)`；Embedding 默认读超时 600 秒、重试 2 次。两个任务挂住后所有入库永久停住；检索挂起会占着线程池。
  - 已处理：创建 Chroma 客户端后给底层会话设置超时（`CHROMA_TIMEOUT`）；Embedding 设了超时和重试次数（`EMBEDDING_TIMEOUT` / `EMBEDDING_MAX_RETRIES`）；单份资料入库有总时长上限（`KB_INDEX_TIMEOUT`，默认 600 秒），到点后放弃等待、通知线程停止并清理它写入的片段；单次检索有上限（`KB_SEARCH_TIMEOUT`，默认 60 秒），到点按检索失败返回。
  - 未做：给资料库调用单独分配线程池容量（`CapacityLimiter`）。有了上面的超时后，挂起的线程不再无限期占用；预览等操作只有管理员会用，风险低。

- [x] 4. **批量入库没有逐个兜底**
  - 位置：`routers/document.py` `_index_documents`
  - 问题：循环里没有 `try`，回写状态时数据库一报错，后面的资料永远停在“入库中”。
  - 已处理：循环内逐个 `try/except` 并记日志。

## 二、健壮性、安全、配置

- [x] 5. **空环境变量会绕过默认值**
  - 位置：`services/doc_rag_service.py` `_env`、`.env.example`
  - 问题：`.env.example` 里 `CHROMA_PORT=` 等是空值，`os.getenv("X", "默认")` 拿到空串，`int("")` 在导入时就崩溃。
  - 已处理：资料库的环境变量统一经 `_env` 读取，空值回退默认值；`.env.example` 补上了资料库的全部可调项（切分、召回、重试、超时）。

- [x] 6. **`/api/kb/ask` 没有限流**
  - 位置：`routers/kbAsk.py`
  - 已处理：复用 `utils/rate_limit.py`，同一 IP 每分钟 20 次。

- [x] 7. **访问控制偏松**
  - 位置：`utils/permissions.py`、`routers/document.py`、`routers/kbAsk.py`、`schemas/kbDocument.py`、`scripts/init_rbac.py`
  - 已处理：新增权限码 `kb:read`（游戏资料的列表、预览、问答）、`kb:read:companion`（陪玩师资料）、`kb:manage`（上传、重新入库、删除，另需所操作分类的读权限）；管理接口改用 `require_permission`；响应去掉 `disk_name`、`rel_path`；未指定分类的列表只返回有权限看的分类；`init_rbac.py` 已补三个权限码。
  - 需要人工：见文首“上线前必做”第 2 条。另外 `scripts/init_menus.py` 里没有这个页面，菜单入口是否只对有权限的角色可见需要到库里确认。

- [x] 8. **上传整批回滚，且没有数量上限**
  - 位置：`routers/document.py` `upload_documents`、`frontend/src/pages/knowledgeBase/index.tsx`
  - 已处理：单次最多上传 20 个文件（后端拒绝、前端提前提示）。
  - 未做：改成逐文件返回结果。整批回滚的语义没变，一个坏文件仍会让整批失败。

- [x] 9. **重启后只标记失败，不自动续跑**
  - 位置：`routers/document.py` `recover_interrupted_documents`、`crud/kbDocument.py` `recover_interrupted_documents`
  - 已处理：启动时中断的资料换一个新版本重新排队，自动重试超过 3 次（`KB_MAX_AUTO_RESUME_ATTEMPTS`）才标记为失败。

- [x] 10. **MySQL、Chroma、磁盘三者没有对账手段**
  - 位置：`models/kbDocument.py`、`routers/document.py` `delete_document`、`scripts/rebuild_kb_index.py`
  - 已处理：入库成功时写入 `chunk_count`；原文件删除失败会记日志；重建脚本在没有已入库资料时直接清空集合；新增 `--check` 只对账不重建，列出片段数不符的资料、孤儿片段、孤儿文件和丢失的原文件。

## 三、体验与整理

- [x] 11. **前端页面**（`frontend/src/pages/knowledgeBase/index.tsx`）
  - 已处理：轮询改为由状态驱动——表格里有“入库中”的资料、或有结果没等到时才定时刷新，页面在后台时暂停，组件卸载后停止；上传按钮只在上传请求期间锁定，不用等入库完成；刷新页面后“入库中”的行会自己刷新；等待超过 12 分钟会提示仍在入库中；删除资料后停留在当前页（删掉当前页最后一条时退回上一页）；切换分类时清掉上一个分类的问答结果。
  - 未做：回答的 Markdown 渲染。前端没有现成的 Markdown 渲染依赖，为此新增一个依赖需要你来决定。

- [x] 12. **预览没有上限**
  - 位置：`routers/document.py` `preview_document`、`schemas/kbDocument.py`
  - 已处理：最多返回前 2 万字，并带上总字数 `char_count` 和是否截断 `truncated`。
  - 未做：缓存解析结果。预览仍然每次重新解析文件，只是返回给浏览器的文本变小了。

- [x] 13. **代码整理**
  - 已处理：删除没有调用方的 `ingest_kb_file`；`document_path` 移到 `services/doc_rag_service.py`（CRUD 不再反向依赖 services）；删除 `services/doc_rag_service.py`、`routers/kbAsk.py`、`routers/ai.py` 三处多余的 `load_dotenv()`（环境变量统一由 `config/db_conf.py` 加载）；每次检索不再重复调用 `_check_collection`。

- [x] 14. **整个仓库没有测试**
  - 已处理：新增 `backend/tests/`，用标准库 `unittest`，不引入新依赖。运行方式见 `AGENTS.md`。第 1、2、3、4 条的回归都包含在内。

- [x] 15. **检索质量**
  - 已处理：新增 `content_hash` 列（唯一索引），内容相同的文件换名上传会被拒绝；`KB_CHUNK_SIZE`、`KB_CHUNK_OVERLAP`、`KB_EMBEDDING_BATCH` 改为可配置。
  - 未做：命中片段带上相邻片段、问答支持指定资料、记录每份资料入库时用的参数。前两项没有评测集，无法判断效果好坏；第三项目前没有使用方。

## 核对过、不用处理的

- `backend/data/` 和 `.env*` 都已被 git 忽略。
- 前端拦截器已经是 `Promise.reject`（根目录 `优化点清单.md` 第 12 条已修）。
- uvicorn 正常关停会等待后台任务跑完，只有强杀才丢任务。
