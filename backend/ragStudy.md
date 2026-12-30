# kbDocument 模块 RAG 实现思路总结

整个 kbDocument 模块是一个完整的 **RAG 落地参考实现**。下面按 RAG 的生命周期拆解，并讲清每一步为什么这么做，照着即可复刻一套。

---

## 0. 全局架构：两个数据源 + 一条流水线

```
MySQL（kb_documents 表）          ChromaDB（kb_docs 集合）
  ├─ 文件元数据、入库状态            └─ 向量片段（chunk + metadata）
  └─ 原文件存在 data/kb/ 磁盘

上传：文件落盘 → 提取文本 → 切片 → 后台 Embedding → 写 Chroma → 回写状态
问答：用户问题 → Embedding → Chroma 相似度检索 → 拼提示词 → LLM 作答
```

关键设计决策：**元数据（状态机）在 MySQL，向量在 Chroma**。因为向量库不擅长事务和状态管理，而 MySQL 存不了向量。`ingesting / ingested / ingest_error` 三个字段构成入库状态机（`models/kbDocument.py` 的 `ingest_status` 属性：indexing / ready / stale / failed），这是保证“上传→异步入库”不丢账的核心。

---

## 1. 建表：为状态管理而设计

`models/kbDocument.py`，关键字段：

| 字段 | 作用 |
|---|---|
| `original_name`（唯一索引） | 防止同名文档重复上传 |
| `disk_name` / `rel_path` | 用 uuid 重命名落盘，避免重名和路径遍历 |
| `category` | game / companion，上传和检索时都按它过滤 |
| `ingesting` + `ingested` + `ingest_error` | 入库状态机：是否正在入库、是否有可检索的向量、最近一次失败原因（500 字截断） |
| `ingest_version` | 入库版本号：片段 ID 带着它，新旧版本互不覆盖 |

自己做时的要点：**状态字段一定要有**，因为向量化是耗时异步操作，必须能回答“这份文档现在能不能被检索到”、“上次为什么失败”。`crud/kbDocument.py` 的 `begin_reingest`（触发入库）和 `finish_ingest`（回写结果）都是条件更新——前者保证并发触发时只有一个请求能开始入库，后者只在“仍在进行这一次入库（版本号一致）”时才回写；入库期间记录被删除时不再回写，转而清理已写入的向量，避免脏数据。

---

## 2. 上传：同步校验 + 异步入库

`routers/document.py:166` 的 `upload_documents`，流程：

1. **校验**：扩展名白名单（`.txt/.md/.pdf/.docx`）、文件名长度、库内重名 + 批内重名检查（前端 accept 只是辅助，后端必须再校验）。
2. **落盘**：`_save_upload` 流式读写（64KB 分块），边写边查 100MiB 上限；文件名 `{uuid}{ext}`，目录 `data/kb`。
3. **插入 DB 记录**，`ingesting=True`（状态 = indexing）。
4. **同步做文本提取 + 切片**（`load_chunks`，放线程池避免阻塞事件循环）：这一步在请求内完成，是为了**文件有问题时立即给用户报错并整批撤销**（`_discard_upload`：回滚 + 显式删记录 + 删文件，兼容 MyISAM 非事务引擎）。
5. 提交后挂 `BackgroundTasks` 做向量化，接口立即返回“上传成功，正在后台入库”。

自己做时的要点：**把“能不能切片”这类廉价且确定性的校验放在请求内同步做，把昂贵的 Embedding 调用放后台**。入库状态由列表接口轮询查询。

---

## 3. 文本提取：统一走 LangChain loader（`doc_rag_service.py:176` 起）

- **TXT/MD**：`TextLoader` 读取文件；编码由 `_detect_encoding` 识别后传给 loader——先 `utf-8-sig`（兼容 BOM），失败用 `charset_normalizer` 兜底；短文件（<512 字节）自动识别不可靠（GBK 易被认成 Big5），优先按 GB18030 解码。识别失败抛明确的 `DocumentError`。
- **PDF**：`PyPDFLoader` 按页产出 Document，loader 的 `page` 是 0 基，这里转成 1 基；没有文字层的扫描页跳过（metadata 带 `page`，出处可溯源）。
- **DOCX**：`StructuredDocxLoader`（继承 LangChain `BaseLoader`）用 `python-docx` 按文档顺序读段落与表格，标题样式转 Markdown `#`、表格转 Markdown 表格，产出 `structured=True` 的 Document，供按标题切章节。

统一产物是 `List[Document]`，metadata 里 `structured=True` 表示内容带 Markdown 标题（`.md` / `.docx`），PDF 带 `page`。这个标记决定了下一步用哪种切分策略。

---

## 4. 切片：RAG 效果的地基（`doc_rag_service.py:322` 起）

参数：`CHUNK_SIZE=500` 字符、`CHUNK_OVERLAP=50`（中文场景按字符数，英文应换 token 数）。

**两种切分策略：**

1. **纯文本**（txt、PDF）：`RecursiveCharacterTextSplitter`，分隔符优先级为中文句末标点 `["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""]`，`keep_separator="end"`——保证片段以完整句子结尾，不在句子中间截断。
2. **结构化文本**（md；docx 若正文含 `#` 标题也走此路）：`_split_markdown_sections` 自己实现：
   - 逐行扫描，遇到 `#` 标题就开新章节，并维护**标题路径**如“一级 > 二级”（`titles` 字典按层级裁剪，类似面包屑）
   - **代码围栏内的 `#` 不算标题**（`_FENCE_PATTERN`，``` 和 ~~~，结束标记要同字符且不短于开头）
   - 只有标题没有正文的空章节不单独输出，避免标题和正文被劈开
   - 短章节（≤500 字符）整段保留；**超长章节只切正文**（`_strip_headings` 去掉开头标题行），且每个子片段都在开头带上完整标题路径——这样片段脱离了章节上下文也能知道在讲什么
- 每个片段的 metadata：`source`(原文件名)、`doc_id`、`category`、`section`(章节)、`page`(PDF 页码)、`chunk_index`。**这些 metadata 是后面“回答来自哪份文档”的溯源依据。**
- 两条上限保护：总字符数 > `KB_MAX_CHUNKS × CHUNK_SIZE` 或切片数 > 5000 直接拒绝，防止单份文档炸库。

---

## 5. 写入 ChromaDB（`doc_rag_service.py:445` `write_chunks`）

1. **Embedding 客户端**（`get_embeddings`）：`OpenAIEmbeddings` 指向 OpenAI 兼容服务（默认 BAAI/bge-m3），`check_embedding_ctx_length=False`（兼容国产服务，避免按 OpenAI token 规则错误拆分输入），`chunk_size=32`；进程内复用，双重检查锁。
2. **Chroma 客户端**：`HttpClient` 连接独立部署的 Chroma 服务（默认 127.0.0.1:8002），进程内复用。
3. **集合校验**（`_check_collection`，细节决定了系统的可维护性）：
   - 集合不存在时按 `{"hnsw:space": "cosine", "embedding_model": EMBEDDING_MODEL}` 创建
   - **校验建库时的 embedding 模型与当前配置一致**——换模型会导致向量维度/语义空间不匹配，检索全错。不一致直接报错并提示执行重建脚本
   - 距离度量不是 cosine 时记录警告（因为只有 cosine 距离才能换算成相似度做阈值过滤）
4. **分批并发写入**：`EMBEDDING_BATCH=32` 个片段为一批，每批是一次 Embedding 请求 + 一次 `store.add_texts`；`ThreadPoolExecutor(4)` 并发（向 Chroma 写是同步阻塞调用）。**片段 ID 固定为 `kb-doc-{doc_id}-v{版本号}-chunk-{index}`** —— 同一版本重复写入按 ID 覆盖；重新入库写的是新版本，成功后才清理旧版本，失败只清理这次写的，已有的向量不受影响。写入失败时 `write_chunks` 会等在执行的批结束后清理本次写入的全部片段，不留下半成品。
5. **幂等收尾**：写入后 `store.get(where={"doc_id": ...})` 拿到该文档现有片段，删除差集——重新入库后片段数变少时也能保证最终一致。

删除（`delete_by_doc_id`）用 `where={"doc_id": ...}` 按 metadata 过滤删除，**不加载 embedding、不校验模型**（换模型后仍要能清理旧数据）。

---

## 6. 检索：怎么保证“回答来自用户上传的 md”（`doc_rag_service.py:546`）

这是核心问题，答案由四层机制共同保证：

1. **物理隔离**：向量集合 `kb_docs` 里**只有**上传文档的切片，没有任何其他语料。模型看到的上下文只能来自这里。
2. **分类 + 启用资料过滤**：`similarity_search_with_score` 的 filter 用 `{"$and": [{"category": {"$eq": category}}, {"doc_id": {"$in": active_ids}}]}`（无 category 时只留 `doc_id $in`）。`active_ids` 来自数据库里 `is_active=True` 的资料，作废资料在检索前就被排除；没有任何启用资料时直接返回空，不查向量库。游戏问答也不会查到陪玩师资料。
3. **相似度阈值与优先级加权**：cosine 集合的 `distance = 1 - similarity`，换算后 `score < KB_MIN_SIMILARITY`（0.45）的片段直接丢弃（l2 无法换算则不过滤，所以建库时强制 cosine）；存活候选按 `rank_score = relevance + KB_PRIORITY_BONUS * priority`（默认 0.1）排序后取 `KB_TOP_K=3`。`priority` 来自 DB，不写进向量片段 metadata，改优先级或作废资料无需重新入库。
4. **零检索→零回答**（最重要）：`routers/kbAsk.py:91-102`，检索失败时**报 500 错误**；检索成功但无片段时，直接返回固定文案“资料库中暂未检索到…”，**根本不调用 LLM**。从流水线上杜绝了“没有上下文时模型凭空编造”。

检索结果经 `anyio.to_thread.run_sync` 异步包装（Chroma 调用是同步阻塞的，不能直接在 async 路由里调用）。

---

## 7. 回答：提示词工程（`routers/kbAsk.py:30` 的 `QA_PROMPT`）

```
你是游戏资料与陪玩师资料问答助手，使用中文回答。
今天是 {today}。
请只根据下面的资料片段回答用户问题，不要凭自身知识编造资料内容。
- 回答时在相应内容后标明出处，写法与片段开头标注的来源保持一致。
- 若片段中没有问题所需的明确答案，直接说明资料中未找到相关内容。
- 与资料无关的闲聊，简单回应并把话题引回资料问答。
1. 若不同资料对同一问题说法不一致：以优先级更高的资料为准；优先级相同则以上传时间更晚的为准，并说明采用了哪份资料（优先级由管理员设定，不要自行推断）。
2. 若优先级与上传时间都相同仍存在冲突：不要擅自调和或编造一致结论，分条列出各来源说法并标注出处，提示用户资料存在冲突。
3. 没有冲突时正常回答，仍须标注出处。
```

配套机制：
- `_build_context` 把每个片段拼成 `（来源：文件名（章节/页码）｜上传：YYYY-MM-DD｜优先级：普通/重要/权威）\n{内容}` —— **出处与裁决信号直接写进上下文**，`uploaded_at` 取数据库的 `created_at`（北京时间），`priority` 由管理员通过 `PATCH /api/documents/{doc_id}` 设定；`_chunk_location` 把 section 和 page 拼成可读出处（如“角色技能，第 3 页”）
- 校验问题（非空、≤500 字）、category 合法性、`LLM_API_KEY` 已配置
- `ChatOpenAI(temperature=0.3)` 低温抑制发散；`sources` 字段把检索到的来源去重后随回答一起返给前端展示引用

**注意这个模块的 RAG 是“检索→拼 prompt→单次调用”的标准模式**，没有用 Agent/工具循环，简单可控，是入门 RAG 的正确姿势。

### 7.1 冲突治理：多份资料说法不一致时怎么办

同一分类下多份上传资料可能对同一问题给出不同内容，治理分三段闭环：

1. **检索前排除、检索时加权**：`KbDocument` 的 `is_active`（默认 True）、`priority`（0 普通 / 1 重要 / 2 权威）、`superseded_by`（被谁替代，仅追溯指针、无外键）只存 DB。`kbAsk.ask` 先读启用资料构造 `DocSignal`，`_search_docs_sync` 用 `doc_id $in` 排除作废资料，并把 `KB_PRIORITY_BONUS * priority` 加到排序分上。这样旧资料无需重新入库即可生效，改优先级也不会让向量元数据过期。
2. **回答时按确定规则裁决**：提示词先按“优先级高 > 上传时间晚”裁决并说明采用了哪份；两者都相同仍冲突时，要求模型分条并列各来源说法并标注出处，**不擅自调和或编造一致结论**。
3. **入库后自动发现**：`routers/document.py` 的 `_index_document` 成功回写后，best-effort 触发 `services/kb_conflict_service.py`：对每份新资料片段（最多 `KB_CONFLICT_MAX_PAIRS` 个）做 `similarity_search_with_score(k=2)`，与同分类、启用、非自身的片段按 `KB_CONFLICT_SIMILARITY`（默认 0.8）筛出候选并按 `(doc_b_id, chunk_b_index)` 去重，再让 `temperature=0` 的模型只输出 `{"conflict": true/false, "reason": "..."}`，确认冲突写入软删除表 `kb_conflicts`。任何异常或缺少 LLM 密钥只记日志，不影响入库；可用 `KB_CONFLICT_CHECK=0` 关闭。管理员通过 `GET /api/kb-conflicts`（按 `status` / `doc_id` 过滤）查看、`POST /{id}/resolve` 处理，或用 `PATCH /api/documents/{doc_id}` 作废资料（自动把相关待处理冲突标为已处理并注明“资料已作废”）。

---

## 8. 运维与容错（决定系统能不能上生产）

- **超时**（`doc_rag_service.py`）：向量库、Embedding 的单次请求和单份资料的入库总时长、单次检索总时长都有上限（`CHROMA_TIMEOUT` / `EMBEDDING_TIMEOUT` / `KB_INDEX_TIMEOUT` / `KB_SEARCH_TIMEOUT`）。chromadb 1.5.9 的 `HttpClient` 没有超时参数，是在创建客户端后给底层 httpx 会话设置的。不设超时时，两个挂起的任务就能占满入库名额。
- **启动续跑**（`main.py` 调 `recover_interrupted_documents`）：进程重启后，停留在“入库中”（`ingesting=True`）的记录会换一个新版本重新排队（最多自动重试 `KB_MAX_AUTO_RESUME_ATTEMPTS` 次），超过次数才标记为失败并清理残留片段——后台任务随进程死亡时不会留下永远的“入库中”，也不需要人工重新入库。
- **并发控制**：`_index_semaphore = Semaphore(2)` 限制同时执行的后台入库任务数，防止多个上传批次一起打爆 Embedding 服务。
- **删除联动**：先删向量 → 再删 DB 记录 → 最后删原文件；向量清理失败直接报错（有脏向量比没记录更糟）。
- **重建脚本**（`scripts/rebuild_kb_index.py`）：切换 Embedding 模型或距离度量后，`rebuild_collection` 先把所有已入库资料写入临时集合 `kb_docs_rebuild`，**全部成功后才删除旧集合并 rename**（Chroma 没有客户端 rename，用 `collection.modify(name=...)`），任一资料失败则中止且原集合不动——这就是 `_check_collection` 里模型不一致时敢直接报错的底气。

---

## 9. 前端交互闭环：状态轮询与来源展示

RAG 不只是后端，前端要把“后台正在入库”这段异步过程讲清楚。`frontend/src/api/kbDocument.ts` 定义了与后端一一对应的接口（列表 / 上传 / 预览 / 重新入库 / 删除 / 问答），页面在 `frontend/src/pages/knowledgeBase/index.tsx`：

- 上传接口立即返回 `indexing` 状态的记录；只要表格里有 `indexing` 的记录、或有上传 / 重新入库的结果还没等到，页面就按 2 秒间隔（`POLL_INTERVAL`）调 `getKbDocuments` 轮询，直到记录不再是 `indexing` 或超过 12 分钟（`POLL_TIMEOUT`）。上传按钮只在上传请求期间锁定，不用等后台入库完成。
- 轮询期间切换分类用 `categoryRef` 保护：仍按发起时的分类轮询，结果只在用户仍停留该分类时才 `setData`，避免数据串页；轮询失败静默重试，不打扰用户。
- 入库结束后 `notifyFinished` 汇总提示：`ready` 列文件名报成功，`failed` / `stale` 带上 `ingest_error` 原因——这就是状态机字段 `ingest_error` 的用户可见价值。
- 问答区把 `answer` 与 `sources` 分开渲染：正文 + 引用来源列表，和 prompt 里“标明出处”的约束形成闭环。
- 权限分工：上传 / 删除 / 重新入库要求 `kb:manage`；列表、预览、问答按资料分类要求 `kb:read` / `kb:read:companion`（权限码在 `utils/permissions.py`，问答接口另按 IP 限流）。

自己做时：**后端状态机 → 前端轮询 → 可读的失败原因** 是一条完整链路；没有轮询，用户根本不知道后台是否还在入库。

---

## 10. 配置与依赖：开工前要准备的东西

**必需环境变量**（`backend/.env`，密钥不要写进代码库或文档）：

| 变量 | 用途 |
|---|---|
| `EMBEDDING_API_KEY` / `EMBEDDING_BASE_URL` / `EMBEDDING_MODEL` | 向量模型（OpenAI 兼容端点，默认 `BAAI/bge-m3`） |
| `CHROMA_HOST` / `CHROMA_PORT` | 独立部署的 Chroma 服务（默认 8002） |
| `KB_COLLECTION` | 上传文档使用的集合名（默认 `kb_docs`） |
| `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL_NAME` | 对话模型 |

**可选调优变量**（不配则用代码默认值）：`KB_TOP_K=3`（召回数）、`KB_MIN_SIMILARITY=0.45`（相似度阈值）、`KB_MAX_CHUNKS=5000`（单文档片段上限）、`KB_EMBEDDING_WORKERS=4`（入库并发）。

**坑点提醒**：`.env` 里当前是 `CHROMA_COLLECTION=course_docs`，那是给 `rag_service.py`（陪玩师资料）用的；`doc_rag_service.py` 读的是 **`KB_COLLECTION`**，两者变量名不同，别改错集合。

**Python 依赖**（`pyproject.toml`）：`chromadb`、`langchain-chroma`、`langchain-community`（document_loaders）、`langchain-text-splitters`、`langchain-openai`、`httpx`（rerank 调用）、`pypdf`、`python-docx`、`charset-normalizer`（还有 FastAPI / SQLAlchemy 等底座依赖）。缺解析库时 `extract_document_blocks` 会抛出“请在后端目录执行 uv sync”的明确提示。

---
## 11. 两套 RAG 服务并存的关系

- `services/rag_service.py`：陪玩师资料，数据来自 DB 的结构化记录（`ingest_companions(records)`），集合名读 `CHROMA_COLLECTION`，由 `scripts/build_companion_index.py` 离线灌入，检索只有 3 个相似片段、无 metadata 过滤和阈值。
- `services/doc_rag_service.py`：用户上传的非结构化文件，集合名读 `KB_COLLECTION`，metadata 带 `category / section / page / doc_id`，支持分类过滤、相似度阈值和来源溯源。

两者**共用同一套 Embedding 配置**（同模型、同 Chroma 服务），但集合独立、生命周期不同。这个划分的意义：结构化业务数据走离线索引，用户上传文件走在线上传流水线——自己设计时要先想清楚数据来源属于哪一类。

---
## 12. 原理补充与局限演进（进阶清单）

**两个必须理解的原理：**

1. **建库与查询必须用同一个 Embedding 模型**：只有同一模型的向量才在同一语义空间，距离才有意义。维度不同 Chroma 会直接报错；维度相同但模型不同，检索会**静默变差**——所以 `_check_collection` 把 `embedding_model` 写进集合 metadata 并在每次使用时校验。
2. **score 的含义**：cosine 距离 = `1 - 相似度`，所以代码里 `score = round(1 - distance, 3)` 把它还原成相似度（0~1，越大越相关）；换 l2 度量就无法这样换算，阈值过滤随之失效。

**这套实现尚未覆盖、生产系统常见的演进方向：**

1. **重排序（rerank）**：已实现检索侧 API rerank——配 `RERANK_BASE_URL/API_KEY/MODEL` 后，先召回 `RERANK_CANDIDATES`（默认 10）个候选，调用兼容 SiliconFlow 的 `/rerank` 接口按相关性重排，再取 `KB_TOP_K`；未配置或调用失败自动回退到向量相似度排序。
2. **混合检索**：向量 + BM25 关键词（中文需分词），对专有名词、编号、精确匹配类问题更准。
3. **多轮对话**：当前每轮独立检索，追问“它有什么技能”会因缺少指代消解而检索失败；需 query 改写 / 历史拼接。
4. **扫描件 OCR**：PDF 无文字层直接跳过，图片型内容无法入库；可接 OCR 流水线补 text layer。
5. **阈值与 top_k 调优**：`KB_MIN_SIMILARITY` 是全局固定值，不同分类应准备评测集（问题-标准答案-应命中文档）量化召回率后分别调参。
6. **上下文压缩**：复杂问题可能需要更多片段，直接堆上下文会超 token；可做摘要 / map-reduce。
7. **多租户隔离**：当前只按 `category` 过滤；多租户场景要在 metadata 加 `tenant_id` 并在每次检索的 filter 中强制注入。

---
## 总结：自己开发 RAG 的最小工作清单

1. **设计状态表**：文件元数据 + `ingesting` + `ingested` + `ingest_error` 状态机，外加入库版本号 `ingest_version`
2. **上传链路**：格式校验 → uuid 落盘 → 写记录（indexing）→ 同步提取切片校验 → 失败整批撤销
3. **文本提取**：LangChain loader（TextLoader / PyPDFLoader / 自定义 StructuredDocxLoader）+ 编码兼容（UTF-8 优先 + GB18030 兜底）
4. **切片**：中文按句末标点的递归切分；结构化文档按标题切章节 + 标题路径回填；每片段带 source/doc_id/section/page metadata
5. **入库**：固定 ID 实现幂等、分批并 embedding、写后清理旧片段、记录建库模型便于校验
6. **检索**：cosine 度量 + top_k + 相似度阈值 + metadata 过滤 + 可选 API rerank 精排，同步调用包线程池
7. **回答**：无片段不调模型；prompt 强约束“只按片段回答 + 标明出处”；来源一并返回前端
8. **运维**：启动续跑中断任务、入库 / 检索超时、并发限流、原子化重建脚本、`--check` 对账
9. **前端闭环**：状态轮询 + 可读失败提示 + 来源展示，权限分工（管理 admin / 问答登录用户）
10. **准备配置**：环境变量、Python 依赖；注意 `KB_COLLECTION` 与 `CHROMA_COLLECTION` 的区别
11. **进阶演进**：rerank、混合检索、多轮改写、OCR、评测集调参、多租户隔离

这套代码量不大（服务层约 600 行 + 路由 420 行），但把编码、并发、幂等、状态机、原子重建这些生产级问题都覆盖了，是很好的复刻模板。
