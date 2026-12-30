"""知识库文档 RAG：文本提取 → 分块 → Embedding → Chroma 入库与检索。

与 services/rag_service.py（陪玩师资料）共用同一套 Embedding 配置，
但使用独立的 collection（KB_COLLECTION，默认 kb_docs），
片段 metadata 带 category（game / companion），检索时按分类过滤。
片段 ID 带入库版本号：重新入库写入新版本、成功后才清理旧版本，失败不影响已有向量。

文本提取统一走 LangChain document_loaders（TextLoader / PyPDFLoader / 自定义 StructuredDocxLoader）。
切分规则：Markdown / DOCX 先按标题切成章节（一节一个片段，超长章节再按句子切），
TXT / PDF 按中文句末标点切，PDF 片段带页码。检索配置 rerank 时先多召回候选再精排。
"""
import logging
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

import anyio
import charset_normalizer
import chromadb
import httpx
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 环境变量由 config/db_conf.py 统一加载（所有入口都先导入它）


def _env(name: str, default: str = "") -> str:
    """读环境变量，空值视为未配置：os.getenv 的默认值只在变量不存在时生效，.env 里留空会拿到空串。"""
    return os.getenv(name) or default


KB_COLLECTION = _env("KB_COLLECTION", "kb_docs")
CHROMA_HOST = _env("CHROMA_HOST", "127.0.0.1")
CHROMA_PORT = int(_env("CHROMA_PORT", "8002"))
EMBEDDING_API_KEY = _env("EMBEDDING_API_KEY")
EMBEDDING_BASE_URL = _env("EMBEDDING_BASE_URL")
EMBEDDING_MODEL = _env("EMBEDDING_MODEL", "BAAI/bge-m3")

# 超时（秒）：向量库单次请求、Embedding 单次请求、单份资料入库总时长、单次检索总时长。
# 不设超时时，一次挂起的请求会一直占着入库名额或线程池
CHROMA_TIMEOUT = int(_env("CHROMA_TIMEOUT", "30"))
EMBEDDING_TIMEOUT = int(_env("EMBEDDING_TIMEOUT", "60"))
EMBEDDING_MAX_RETRIES = int(_env("EMBEDDING_MAX_RETRIES", "2"))
KB_INDEX_TIMEOUT = int(_env("KB_INDEX_TIMEOUT", "600"))
KB_SEARCH_TIMEOUT = int(_env("KB_SEARCH_TIMEOUT", "60"))

# 资料分类入口：游戏资料与陪玩师资料，上传与问答共用。
KB_CATEGORIES = {"game": "游戏资料", "companion": "陪玩师资料"}

# 上传资料的原文件保存目录：backend/data/kb
KB_DIR = Path(__file__).resolve().parent.parent / "data" / "kb"
KB_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MiB
# 单次上传的文件数上限：整批在请求内同步解析，批太大响应会被代理的超时掐断
MAX_FILES_PER_BATCH = 20
# 预览最多返回的字符数；全文动辄几十万字，直接渲染会卡住页面
KB_PREVIEW_MAX_CHARS = 20000
DOC_EXTS = {".txt", ".md", ".pdf", ".docx"}

# 切分：单个片段的字符数上限、相邻片段的重叠字符数，以及单份资料的片段数上限
CHUNK_SIZE = int(_env("KB_CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(_env("KB_CHUNK_OVERLAP", "50"))
KB_MAX_CHUNKS = int(_env("KB_MAX_CHUNKS", "5000"))

# 检索：最多取回的片段数，以及 cosine 相似度低于多少视为不相关
KB_TOP_K = int(_env("KB_TOP_K", "3"))
KB_MIN_SIMILARITY = float(_env("KB_MIN_SIMILARITY", "0.45"))
# 排序加权：每级优先级（0 普通 / 1 重要 / 2 权威）给相关性分数加的加分
KB_PRIORITY_BONUS = float(_env("KB_PRIORITY_BONUS", "0.1"))

# 检索侧 rerank：候选召回数、rerank 服务与模型；未配置时回退到向量相似度排序
RERANK_CANDIDATES = int(_env("RERANK_CANDIDATES", "10"))
RERANK_API_KEY = _env("RERANK_API_KEY")
RERANK_BASE_URL = _env("RERANK_BASE_URL")
RERANK_MODEL = _env("RERANK_MODEL")

# 向量化：每批送去做 Embedding 的片段数（也是一次写入 Chroma 的条数）与并发的批数
EMBEDDING_BATCH = int(_env("KB_EMBEDDING_BATCH", "32"))
KB_EMBEDDING_WORKERS = int(_env("KB_EMBEDDING_WORKERS", "4"))

# 启动时自动续跑中断入库的次数上限：防止总是把进程打崩的资料每次启动都重来
KB_MAX_AUTO_RESUME_ATTEMPTS = int(_env("KB_MAX_AUTO_RESUME_ATTEMPTS", "3"))


def document_path(rel_path: str) -> Path:
    """把相对路径解析为 data/kb 内的绝对路径，拒绝越出目录边界。"""
    path = (KB_DIR / rel_path).resolve()
    if not path.is_relative_to(KB_DIR.resolve()):
        raise ValueError("非法资料路径")
    return path


# 集合的向量距离度量用 cosine（Chroma 默认是 l2），并记录建库时的向量模型以便校验
COLLECTION_METADATA = {"hnsw:space": "cosine", "embedding_model": EMBEDDING_MODEL}

# 自动识别编码对很短的内容不可靠（例如把 GBK 认成 Big5），
# 不足这个字节数时优先按 GB18030 解码
_DETECT_MIN_BYTES = 512
_GB_ENCODINGS = {"gbk", "gb2312", "gb18030"}

logger = logging.getLogger(__name__)


class DocumentError(ValueError):
    """资料无法读取或切分；提示文案可以直接展示给用户。"""


class EmbeddingConfigError(RuntimeError):
    """Embedding 配置缺失，或与向量库建库时的配置不一致。"""


# ---------------------------------------------------------------------------
# 向量库连接
# ---------------------------------------------------------------------------
_client_lock = threading.Lock()
_chroma_client: Optional[chromadb.ClientAPI] = None
_embeddings: Optional[OpenAIEmbeddings] = None
_collection_spaces: Dict[str, str] = {}  # 已校验过的集合及其距离度量


def get_embeddings() -> OpenAIEmbeddings:
    """返回进程内复用的向量模型客户端；缺少密钥时给出明确错误。"""
    global _embeddings
    if _embeddings is None:
        with _client_lock:
            if _embeddings is None:
                if not EMBEDDING_API_KEY:
                    raise EmbeddingConfigError("未配置 EMBEDDING_API_KEY，请先填写向量模型密钥")
                _embeddings = OpenAIEmbeddings(
                    api_key=EMBEDDING_API_KEY,
                    base_url=EMBEDDING_BASE_URL,
                    model=EMBEDDING_MODEL,
                    # 兼容 OpenAI 兼容服务，避免按 OpenAI token 规则拆输入
                    check_embedding_ctx_length=False,
                    chunk_size=EMBEDDING_BATCH,
                    timeout=EMBEDDING_TIMEOUT,
                    max_retries=EMBEDDING_MAX_RETRIES,
                )
    return _embeddings


def _get_chroma_client() -> chromadb.ClientAPI:
    """返回进程内复用的 Chroma 客户端；构造时会校验 tenant / database，不必每次重连。"""
    global _chroma_client
    if _chroma_client is None:
        with _client_lock:
            if _chroma_client is None:
                _chroma_client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
                # chromadb 1.5.9 的 HttpClient 没有超时参数，底层 httpx 客户端默认永不超时。
                # shortcut: 依赖私有属性 _server._session，chromadb 升级后若结构变化则退回无超时
                session = getattr(getattr(_chroma_client, "_server", None), "_session", None)
                if isinstance(session, httpx.Client):
                    session.timeout = httpx.Timeout(CHROMA_TIMEOUT)
                else:
                    logger.warning("未能给 Chroma 客户端设置超时，请检查 chromadb 版本")
    return _chroma_client


def _check_collection(client: chromadb.ClientAPI, name: str) -> str:
    """返回集合的距离度量；集合不存在时创建，并校验建库时的向量模型（结果会缓存）。"""
    with _client_lock:
        if name in _collection_spaces:
            return _collection_spaces[name]
        try:
            collection = client.get_collection(name)
        except chromadb.errors.NotFoundError:
            client.create_collection(name, metadata=COLLECTION_METADATA)
            _collection_spaces[name] = "cosine"
            return "cosine"

        built_with = (collection.metadata or {}).get("embedding_model")
        if built_with and built_with != EMBEDDING_MODEL:
            raise EmbeddingConfigError(
                f"向量库由 {built_with} 建立，与当前配置的 {EMBEDDING_MODEL} 不一致，"
                "请执行 python -m scripts.rebuild_kb_index 重建"
            )
        configuration = collection.configuration
        if not isinstance(configuration, dict):
            configuration = configuration.model_dump()
        space = ((configuration or {}).get("hnsw") or {}).get("space") or "l2"
        if space != "cosine":
            logger.warning(
                "向量集合 %s 的距离度量为 %s（建议 cosine），相关性阈值暂不生效，"
                "请执行 python -m scripts.rebuild_kb_index 重建",
                name,
                space,
            )
        _collection_spaces[name] = space
        return space


def _open_collection(
    with_embeddings: bool = True, check: bool = True, name: Optional[str] = None
) -> Chroma:
    """打开知识库集合；集合句柄每次重新取，集合被重建后不会沿用失效的句柄。"""
    name = name or KB_COLLECTION
    client = _get_chroma_client()
    if check:
        _check_collection(client, name)
    options: Dict[str, Any] = {
        "client": client,
        "collection_name": name,
        "embedding_function": get_embeddings() if with_embeddings else None,
        "create_collection_if_not_exists": False,
    }
    try:
        return Chroma(**options)
    except chromadb.errors.NotFoundError:
        if not check:
            raise
        # 集合在外部被删除后校验缓存已失效：清掉缓存重新校验，不存在时会重新创建
        with _client_lock:
            _collection_spaces.pop(name, None)
        _check_collection(client, name)
        return Chroma(**options)


# ---------------------------------------------------------------------------
# 文本读取：LangChain loader + 文本编码识别
# ---------------------------------------------------------------------------
def _detect_encoding(data: bytes) -> str:
    """识别文本文件编码：先按 UTF-8，失败后自动识别；简体中文内容优先按 GB18030（兼容 GBK）。"""
    try:
        # utf-8-sig 同时接受带 BOM 和不带 BOM 的 UTF-8
        data.decode("utf-8-sig")
        return "utf-8-sig"
    except UnicodeDecodeError:
        pass

    match = charset_normalizer.from_bytes(data).best()
    detected = (match.encoding or "") if match else ""
    is_gb = detected.lower().replace("-", "").replace("_", "") in _GB_ENCODINGS
    prefer_gb18030 = is_gb or len(data) < _DETECT_MIN_BYTES
    candidates = ["gb18030", detected] if prefer_gb18030 else [detected, "gb18030"]
    for encoding in candidates:
        if not encoding:
            continue
        try:
            data.decode(encoding)
            return encoding
        except (UnicodeDecodeError, LookupError):
            continue
    raise DocumentError("无法识别文本文件的编码，请另存为 UTF-8 后重新上传")


_DOCX_HEADING_STYLE = re.compile(r"^(?:heading|标题)\s*([1-9])$", re.IGNORECASE)


def _docx_heading_level(paragraph) -> int:
    """按段落样式名判断标题级别（兼容中英文样式的 Word 文档），非标题返回 0。"""
    style = paragraph.style
    for _ in range(3):  # 自定义样式可能继承自内置标题样式，沿 base_style 向上找
        if style is None:
            break
        name = (style.name or "").replace(" ", "")
        matched = _DOCX_HEADING_STYLE.match(name)
        if matched:
            return int(matched.group(1))
        if name.lower() == "title":
            return 1
        style = style.base_style
    return 0


def _docx_table_to_markdown(table) -> str:
    """把 Word 表格转成 Markdown 表格；横向合并的单元格只保留一次。"""
    lines: List[str] = []
    for row in table.rows:
        cells: List[str] = []
        seen = set()
        for cell in row.cells:
            # 合并单元格在 row.cells 里会重复出现，按底层节点去重
            if id(cell._tc) in seen:
                continue
            seen.add(id(cell._tc))
            cells.append(" ".join(cell.text.split()))  # 单元格内的换行压成空格
        lines.append("| " + " | ".join(cells) + " |")
        if len(lines) == 1:
            lines.append("|" + " --- |" * len(cells))
    return "\n".join(lines)


class StructuredDocxLoader(BaseLoader):
    """按文档顺序读取 DOCX 段落与表格，标题转 Markdown，供按标题切分章节。"""

    def __init__(self, path: Path):
        self.path = path

    def lazy_load(self) -> Iterator[Document]:
        from docx import Document as open_docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        parts: List[str] = []
        for block in open_docx(str(self.path)).iter_inner_content():
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text:
                    continue
                level = _docx_heading_level(block)
                parts.append(f"{'#' * level} {text}" if level else text)
            elif isinstance(block, Table):
                markdown = _docx_table_to_markdown(block)
                if markdown:
                    parts.append(markdown)
        yield Document(page_content="\n\n".join(parts), metadata={"structured": True})


def extract_document_blocks(path: Path) -> List[Document]:
    """从资料文件中提取文本块：PDF 一页一块（metadata 带 page），其余整篇一块。

    metadata 的 structured 表示内容带 Markdown 标题（.md / .docx），切分时按标题切章节。
    空内容或解析失败时抛出 DocumentError。
    """
    if not path.is_file():
        raise DocumentError("资料文件不存在")
    ext = path.suffix.lower()
    try:
        if ext in {".txt", ".md"}:
            encoding = _detect_encoding(path.read_bytes())
            blocks = [
                Document(page_content=doc.page_content, metadata={"structured": ext == ".md"})
                for doc in TextLoader(str(path), encoding=encoding).load()
            ]
        elif ext == ".pdf":
            blocks = [
                Document(page_content=doc.page_content, metadata={"page": int(doc.metadata["page"]) + 1})
                for doc in PyPDFLoader(str(path)).load()
                if doc.page_content.strip()
            ]
        elif ext == ".docx":
            blocks = list(StructuredDocxLoader(path).load())
        else:
            raise DocumentError("不支持的文档格式")
    except DocumentError:
        raise
    except ModuleNotFoundError as exc:
        raise DocumentError(
            f"服务缺少解析 {ext} 文件的依赖（{exc.name}），请在后端目录执行 uv sync"
        ) from exc
    except Exception as exc:
        logger.exception("提取文档文字失败：%s", path.name)
        raise DocumentError("无法读取文档，请确认文件未损坏") from exc

    for block in blocks:
        block.page_content = block.page_content.strip()
    if not any(block.page_content for block in blocks):
        raise DocumentError("未能抽取到文本，空白文档或扫描件无法入库")
    return blocks


def extract_document_text(path: Path) -> str:
    """从资料文件中提取纯文本（用于预览），与入库使用同一套提取逻辑。"""
    return "\n\n".join(block.page_content for block in extract_document_blocks(path) if block.page_content)


# ---------------------------------------------------------------------------
# 切分
# ---------------------------------------------------------------------------
# 纯文本按中文句末标点切分，避免在句子中间截断；分隔符留在句尾，片段以完整句子结束
_PLAIN_SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
    keep_separator="end",
)
_HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_PATTERN = re.compile(r"^\s*(`{3,}|~{3,})")


def _split_plain(text: str) -> List[str]:
    """把纯文本切成不超过 CHUNK_SIZE 的片段，并压掉多余的空行。"""
    return [
        re.sub(r"\n\s*\n\s*", "\n\n", chunk).strip()
        for chunk in _PLAIN_SPLITTER.split_text(text)
        if chunk.strip()
    ]


def _split_markdown_sections(text: str) -> List[Tuple[str, str]]:
    """按 Markdown 标题把正文切成章节，返回 (标题路径, 章节正文)。

    代码块里的 # 行不算标题；只有标题、没有正文的空章节不会单独输出，
    避免标题和正文被切到不同片段。
    """
    sections: List[Tuple[str, str]] = []
    titles: Dict[int, str] = {}  # 当前章节路径上各级标题
    current: List[str] = []
    current_path = ""
    fence = ""
    for line in text.splitlines():
        marker = _FENCE_PATTERN.match(line)
        if fence:
            # 位于代码块内：遇到同字符且不短于开头的标记才算结束
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence):
                fence = ""
        elif marker:
            fence = marker.group(1)
        else:
            heading = _HEADING_PATTERN.match(line)
            if heading:
                has_body = any(
                    item.strip() and not _HEADING_PATTERN.match(item) for item in current
                )
                if has_body:
                    sections.append((current_path, "\n".join(current).strip()))
                    current = []
                level = len(heading.group(1))
                titles = {depth: title for depth, title in titles.items() if depth < level}
                titles[level] = heading.group(2).strip()
                current_path = " > ".join(titles[depth] for depth in sorted(titles))
        current.append(line)
    if any(item.strip() and not _HEADING_PATTERN.match(item) for item in current):
        sections.append((current_path, "\n".join(current).strip()))
    return sections


def _strip_headings(text: str) -> str:
    """去掉章节开头连续的标题行和空行，只留正文。"""
    lines = text.split("\n")
    start = 0
    while start < len(lines) and (not lines[start].strip() or _HEADING_PATTERN.match(lines[start])):
        start += 1
    return "\n".join(lines[start:])


def _split_block(block: Document) -> List[Tuple[str, str]]:
    """把一个文本块切成片段，返回 (章节标题, 片段正文)。"""
    text = block.page_content
    if not block.metadata.get("structured"):
        return [("", piece) for piece in _split_plain(text)]

    pieces: List[Tuple[str, str]] = []
    for path, section in _split_markdown_sections(text):
        title = path.split(" > ")[-1] if path else ""
        if len(section) <= CHUNK_SIZE:
            pieces.append((title, section))
            continue
        # 超长章节只切正文，每个片段都带上标题路径，脱离章节开头也能知道在讲什么
        for chunk in _split_plain(_strip_headings(section)):
            pieces.append((title, f"{path}\n{chunk}" if path else chunk))
    return pieces


def load_chunks(path: Path, source: str, doc_id: int, category: str = "game") -> List[Document]:
    """提取文本并切分成片段；只做本地计算，不调用 Embedding 服务。

    片段 metadata：source 原文件名、doc_id、category、chunk_index 片段序号，
    以及可选的 section 章节标题、page 页码。
    """
    blocks = extract_document_blocks(path)
    text_chars = sum(len(block.page_content) for block in blocks)
    if text_chars > KB_MAX_CHUNKS * CHUNK_SIZE:
        raise DocumentError(f"资料共 {text_chars} 个字符，超过上限 {KB_MAX_CHUNKS * CHUNK_SIZE}，请拆分后再上传")

    documents: List[Document] = []
    for block in blocks:
        for section, content in _split_block(block):
            metadata: Dict[str, Any] = {
                "source": source,
                "doc_id": str(doc_id),
                "category": category,
                "section": section,
            }
            if block.metadata.get("page"):
                metadata["page"] = block.metadata["page"]
            documents.append(Document(page_content=content, metadata=metadata))
    if not documents:
        raise DocumentError("资料分块后没有可入库的文字")
    if len(documents) > KB_MAX_CHUNKS:
        raise DocumentError(f"资料切分出 {len(documents)} 个片段，超过上限 {KB_MAX_CHUNKS}，请拆分后再上传")
    for index, document in enumerate(documents):
        document.metadata["chunk_index"] = index
    return documents


# ---------------------------------------------------------------------------
# 写入、删除、检索
# ---------------------------------------------------------------------------
# 按 ID 删除片段时每批的条数，避免单次请求过大
_DELETE_BATCH = 1000


def chunk_ids(doc_id: int, version: int, count: int) -> List[str]:
    """片段 ID 带入库版本号：新旧版本互不覆盖，失败的一次可以单独清理。"""
    return [f"kb-doc-{doc_id}-v{version}-chunk-{index}" for index in range(count)]


def write_chunks(
    documents: List[Document],
    doc_id: int,
    version: int,
    collection: Optional[str] = None,
    cancel: Optional[threading.Event] = None,
) -> int:
    """把片段向量化并写入向量库，返回写入的片段数；失败时不留下这次写入的任何片段。

    同一版本重复写入会覆盖。旧版本的片段不在这里动：入库成功后由调用方调用 delete_stale_chunks，
    这样重新入库失败时旧版本仍然可检索。
    cancel 是异步侧超时后的放弃信号：还没开始的批不再执行，已写入的片段同样会被清理。
    """
    if not documents:
        raise ValueError("资料分块后没有可入库的文字")
    store = _open_collection(name=collection)
    texts = [document.page_content for document in documents]
    metadatas = [document.metadata for document in documents]
    ids = chunk_ids(doc_id, version, len(documents))

    def add_batch(offset: int) -> None:
        if cancel is not None and cancel.is_set():
            raise RuntimeError("入库任务已放弃")
        store.add_texts(
            texts[offset:offset + EMBEDDING_BATCH],
            metadatas[offset:offset + EMBEDDING_BATCH],
            ids[offset:offset + EMBEDDING_BATCH],
        )

    failed = False
    pool = ThreadPoolExecutor(max_workers=KB_EMBEDDING_WORKERS)
    try:
        # 分批并发：每批一次 Embedding 请求加一次 Chroma 写入
        futures = [
            pool.submit(add_batch, offset)
            for offset in range(0, len(texts), EMBEDDING_BATCH)
        ]
        for future in futures:
            future.result()
    except Exception as exc:
        failed = True
        if cancel is not None and cancel.is_set():
            logger.warning("文档入库超时放弃，doc_id=%s version=%s", doc_id, version)
        else:
            logger.exception("文档向量入库失败，doc_id=%s version=%s", doc_id, version)
        raise RuntimeError("向量入库失败，请检查 Embedding 与 Chroma 服务配置及后端日志") from exc
    finally:
        # 等正在执行的批结束后再清理，否则清理完还可能有片段写进来
        pool.shutdown(wait=True, cancel_futures=True)
        if failed or (cancel is not None and cancel.is_set()):
            try:
                _delete_ids(store, ids)
            except Exception:
                logger.exception("清理入库失败的片段失败，doc_id=%s version=%s", doc_id, version)
    return len(documents)


def _open_collection_for_cleanup(collection: Optional[str] = None) -> Optional[Chroma]:
    """清理和对账用的集合句柄：不调用 Embedding 服务，也不校验向量模型（配置变更后仍要能清理）；集合不存在时返回 None。"""
    try:
        return _open_collection(with_embeddings=False, check=False, name=collection)
    except chromadb.errors.NotFoundError:
        return None


def _doc_chunk_ids(store: Chroma, doc_id: int) -> List[str]:
    return list(store.get(where={"doc_id": str(doc_id)}, include=[])["ids"])


def _delete_ids(store: Chroma, ids: List[str]) -> None:
    for offset in range(0, len(ids), _DELETE_BATCH):
        store.delete(ids=ids[offset:offset + _DELETE_BATCH])


def delete_by_doc_id(doc_id: int, collection: Optional[str] = None) -> None:
    """按文档 ID 删除全部片段（所有版本）；集合不存在时没有可删除的内容。"""
    store = _open_collection_for_cleanup(collection)
    if store is not None:
        store.delete(where={"doc_id": str(doc_id)})


def delete_version_chunks(doc_id: int, version: int, collection: Optional[str] = None) -> None:
    """删除某一次入库（指定版本）写入的片段：这次入库失败、被放弃，或记录已被删除时使用。"""
    store = _open_collection_for_cleanup(collection)
    if store is None:
        return
    prefix = f"kb-doc-{doc_id}-v{version}-chunk-"
    _delete_ids(store, [chunk_id for chunk_id in _doc_chunk_ids(store, doc_id) if chunk_id.startswith(prefix)])


def delete_stale_chunks(doc_id: int, keep_ids: List[str], collection: Optional[str] = None) -> None:
    """删除该文档不在 keep_ids 里的片段，即旧版本入库留下的片段；入库成功后调用。"""
    store = _open_collection_for_cleanup(collection)
    if store is None:
        return
    keep = set(keep_ids)
    _delete_ids(store, [chunk_id for chunk_id in _doc_chunk_ids(store, doc_id) if chunk_id not in keep])


def count_doc_chunks() -> Dict[str, int]:
    """向量库中各资料的片段数（键为 doc_id 字符串），供对账脚本与资料记录比对；集合不存在时为空。"""
    counts: Dict[str, int] = {}
    store = _open_collection_for_cleanup()
    if store is None:
        return counts
    offset = 0
    while True:
        metadatas = store.get(limit=_DELETE_BATCH, offset=offset, include=["metadatas"])["metadatas"]
        for metadata in metadatas:
            doc_id = str(metadata.get("doc_id"))
            counts[doc_id] = counts.get(doc_id, 0) + 1
        offset += len(metadatas)
        if len(metadatas) < _DELETE_BATCH:
            return counts


def drop_collection() -> None:
    """删除整个知识库集合：没有资料可重建时用它清掉残留片段，下次使用时会重新创建。"""
    client = _get_chroma_client()
    try:
        client.delete_collection(KB_COLLECTION)
    except chromadb.errors.NotFoundError:
        pass
    with _client_lock:
        _collection_spaces.pop(KB_COLLECTION, None)


def rebuild_collection(documents: Iterable[Tuple[int, Path, str, str, int]]) -> Dict[int, int]:
    """用给定的资料重建整个知识库集合，返回每份资料写入的片段数。

    documents 的每项为 (doc_id, 文件路径, 来源文件名, 分类, 入库版本)。先写入临时集合，
    全部成功后才替换原集合；任一资料失败则中止，原集合保持不变。
    """
    client = _get_chroma_client()
    temp_name = f"{KB_COLLECTION}_rebuild"
    try:
        client.delete_collection(temp_name)
    except chromadb.errors.NotFoundError:
        pass
    with _client_lock:
        _collection_spaces.pop(temp_name, None)

    counts: Dict[int, int] = {}
    try:
        for doc_id, path, source, category, version in documents:
            counts[doc_id] = write_chunks(load_chunks(path, source, doc_id, category), doc_id, version, temp_name)
    except Exception:
        try:
            client.delete_collection(temp_name)
        except Exception:
            logger.warning("清理临时集合失败：%s", temp_name, exc_info=True)
        raise

    try:
        client.delete_collection(KB_COLLECTION)
    except chromadb.errors.NotFoundError:
        pass
    # Chroma 没有客户端级的重命名接口，改名要通过集合自身
    client.get_collection(temp_name).modify(name=KB_COLLECTION)
    with _client_lock:
        _collection_spaces.pop(KB_COLLECTION, None)
        _collection_spaces.pop(temp_name, None)
    return counts


def _chunk_location(metadata: Dict[str, Any]) -> str:
    """片段在原文档中的位置：章节标题、页码，用于标明出处。"""
    parts = []
    if metadata.get("section"):
        parts.append(metadata["section"])
    if metadata.get("page"):
        parts.append(f"第 {metadata['page']} 页")
    return "，".join(parts)


def _rerank_documents(question: str, documents: List[str]) -> Optional[List[float]]:
    """调用兼容 SiliconFlow 的 /rerank 接口打分；未配置或失败返回 None（回退到向量排序）。"""
    if not (RERANK_API_KEY and RERANK_BASE_URL and RERANK_MODEL):
        return None
    try:
        response = httpx.post(
            f"{RERANK_BASE_URL.rstrip('/')}/rerank",
            headers={"Authorization": f"Bearer {RERANK_API_KEY}"},
            json={"model": RERANK_MODEL, "query": question, "documents": documents},
            timeout=20.0,
        )
        response.raise_for_status()
        scores = [0.0] * len(documents)
        for item in response.json()["results"]:
            index = item["index"]
            if 0 <= index < len(documents):
                scores[index] = item["relevance_score"]
        return scores
    except Exception:
        logger.warning("rerank 调用失败，回退到向量相似度排序", exc_info=True)
        return None


@dataclass(frozen=True)
class DocSignal:
    """检索与提示词使用的资料信号，来自数据库而非向量元数据。"""

    doc_id: str
    priority: int
    uploaded_at: str


def _search_docs_sync(
    query: str,
    category: Optional[str] = None,
    doc_signals: Optional[Dict[str, DocSignal]] = None,
) -> Dict[str, Any]:
    """检索最相近的片段；只查启用资料，按相关性与资料优先级加权排序。

    doc_signals 的键为 doc_id 字符串，携带启用资料的优先级与上传时间；为空时不查向量库。
    """
    question = query.strip()
    if not question:
        return {"ok": False, "error": "检索问题不能为空", "items": []}
    doc_signals = doc_signals or {}
    if not doc_signals:
        return {"ok": True, "items": [], "message": "没有启用的资料"}

    # 只查启用资料；有 category 时再加分类过滤，避免空 $in
    where: Dict[str, Any] = {"doc_id": {"$in": list(doc_signals)}}
    if category:
        where = {"$and": [{"category": {"$eq": category}}, where]}

    # 配置了 rerank 时多召回一些候选，精排后再取 KB_TOP_K
    rerank_on = bool(RERANK_API_KEY and RERANK_BASE_URL and RERANK_MODEL)
    top_k = RERANK_CANDIDATES if rerank_on else KB_TOP_K
    try:
        store = _open_collection()
        space = _collection_spaces.get(KB_COLLECTION, "cosine")  # 刚刚校验过并缓存了结果，不必再请求一次
        results = store.similarity_search_with_score(question, k=top_k, filter=where)
    except EmbeddingConfigError as exc:
        return {"ok": False, "error": str(exc), "items": []}
    except Exception:
        logger.exception("检索知识库资料失败")
        return {"ok": False, "error": "资料检索服务异常，请查看后端日志", "items": []}

    # cosine 集合返回的距离 = 1 - 相似度；其他度量无法换算成相似度，不做过滤
    scores = [round(1 - distance, 3) if space == "cosine" else None for _, distance in results]
    logger.info("资料检索 category=%s question=%r scores=%s", category, question[:50], scores)

    candidates = []
    for (document, _), score in zip(results, scores):
        content = document.page_content.strip()
        doc_id = str((document.metadata or {}).get("doc_id", ""))
        if not content or doc_id not in doc_signals or (score is not None and score < KB_MIN_SIMILARITY):
            continue
        candidates.append((document, content, score))
    if not candidates:
        return {"ok": True, "items": [], "message": "没有检索到资料片段"}

    # rerank 精排：按相关性分数重排；失败则沿用余弦相似度
    relevance = _rerank_documents(question, [content for _, content, _ in candidates]) if rerank_on else None
    weighted = []
    for index, (document, content, score) in enumerate(candidates):
        rel = relevance[index] if relevance is not None else score
        if rel is None:
            rel = 0.0
        signal = doc_signals[str((document.metadata or {}).get("doc_id", ""))]
        rank_score = rel + KB_PRIORITY_BONUS * signal.priority
        weighted.append((document, content, score, rank_score, signal))
    weighted.sort(key=lambda item: item[3], reverse=True)

    return {"ok": True, "items": [
        {
            "content": content,
            "source": (document.metadata or {}).get("source", "未知来源"),
            "location": _chunk_location(document.metadata or {}),
            "score": score,
            "doc_id": signal.doc_id,
            "priority": signal.priority,
            "uploaded_at": signal.uploaded_at,
        }
        for document, content, score, rank_score, signal in weighted[:KB_TOP_K]
    ]}


async def search_docs(
    query: str,
    category: Optional[str] = None,
    doc_signals: Optional[Dict[str, DocSignal]] = None,
) -> Dict[str, Any]:
    """异步包装：chroma/langchain 调用是同步阻塞的，放到线程池执行。

    超过 KB_SEARCH_TIMEOUT 秒不再等待（线程在后台自行结束），按检索失败返回。
    """
    try:
        with anyio.fail_after(KB_SEARCH_TIMEOUT):
            return await anyio.to_thread.run_sync(
                _search_docs_sync, query, category, doc_signals, abandon_on_cancel=True
            )
    except TimeoutError:
        logger.error("资料检索超过 %s 秒未返回，category=%s query=%r", KB_SEARCH_TIMEOUT, category, query[:50])
        return {"ok": False, "error": "资料检索超时，请稍后重试", "items": []}
