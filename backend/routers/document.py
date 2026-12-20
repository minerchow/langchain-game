"""知识库文档管理：上传、列表、预览、删除、重新入库。

管理接口要求 admin 角色。上传接口只同步保存文件并校验能否切分（任一文件失败则整批撤销），
向量入库在后台进行，结果通过列表接口的入库状态（ingest_status / ingest_error）查询。
"""
import asyncio
import logging
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

import anyio
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from langchain_core.documents import Document
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import AsyncSessionLocal, get_db
from crud import kbDocument as crud
from models.user import User
from schemas.kbDocument import KbDocumentPreviewResponse, KbDocumentResponse
from services.doc_rag_service import (
    DOC_EXTS,
    KB_CATEGORIES,
    KB_DIR,
    MAX_FILE_SIZE,
    DocumentError,
    delete_by_doc_id,
    extract_document_text,
    load_chunks,
    write_chunks,
)
from utils.auth import get_current_user
from utils.permissions import require_role
from utils.response import success_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# 同时执行的后台入库任务数：多个上传批次一起入库时，限制打向 Embedding 服务的并发
INDEX_CONCURRENCY = 2
_index_semaphore = asyncio.Semaphore(INDEX_CONCURRENCY)


def _serialize(doc) -> dict:
    return KbDocumentResponse.model_validate(doc).model_dump(mode="json")


async def _get_doc_or_404(db: AsyncSession, doc_id: int):
    doc = await crud.get_kb_document_by_id(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


async def _save_upload(upload: UploadFile, path: Path) -> int:
    """把上传文件落盘（异步读写，不阻塞事件循环），返回字节数。"""
    size = 0
    async with await anyio.open_file(path, "xb") as target:
        while True:
            chunk = await upload.read(64 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_FILE_SIZE:
                raise HTTPException(status_code=400, detail="单个文件不能超过 100 MiB")
            await target.write(chunk)
    return size


def _delete_chunks_quietly(doc_id: int) -> None:
    """尽力清理向量片段；向量库不可用时只记录日志，不中断后面的状态回写。"""
    try:
        delete_by_doc_id(doc_id)
    except Exception:
        logger.exception("清理文档向量片段失败，doc_id=%s", doc_id)


async def _discard_upload(db: AsyncSession, row_ids: List[int], paths: List[Path]) -> None:
    """上传失败时整批撤销：删除本批的记录和已落盘的原文件。

    清理失败只记录日志，不掩盖原始错误；删不掉的记录会停在“入库中”，由启动恢复标记为失败。
    """
    try:
        await db.rollback()
        if row_ids:
            # 表可能是非事务引擎（如 MyISAM）：rollback 撤销不了已插入的记录，需要显式删除
            await crud.delete_kb_documents_by_ids(db, row_ids)
            await db.commit()
    except Exception:
        logger.exception("撤销上传记录失败，doc_ids=%s", row_ids)
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


async def _index_document(doc_id: int, chunks: Optional[List[Document]] = None) -> None:
    """后台入库单个文档并回写结果；使用独立会话，不依赖已经结束的请求。

    chunks 为空时（重新入库）从原文件重新提取。入库期间记录被删除则直接放弃。
    """
    async with _index_semaphore:
        async with AsyncSessionLocal() as db:
            doc = await crud.get_kb_document_by_id(db, doc_id)
            if doc is None:
                return
            try:
                if chunks is None:
                    chunks = await anyio.to_thread.run_sync(
                        load_chunks, crud.document_path(doc.rel_path), doc.original_name, doc.id, doc.category
                    )
                await anyio.to_thread.run_sync(write_chunks, chunks, doc.id)
            except Exception as exc:
                logger.exception("文档后台入库失败，doc_id=%s", doc_id)
                error = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else "入库失败，请查看后端日志"
                # 清掉可能已经写入的片段：入库失败的资料不应再被检索到
                await anyio.to_thread.run_sync(_delete_chunks_quietly, doc.id)
                await crud.set_ingest_result(db, doc.id, ingested=False, error=error[:500])
                await db.commit()
                return

            # 条件更新：记录在入库期间被删除时不再回写，并清掉刚写入的片段
            updated = await crud.set_ingest_result(db, doc.id, ingested=True, error=None)
            await db.commit()
            if not updated:
                await anyio.to_thread.run_sync(_delete_chunks_quietly, doc.id)


async def _index_documents(pending: List[Tuple[int, List[Document]]]) -> None:
    """后台依次入库一批文档。"""
    for doc_id, chunks in pending:
        await _index_document(doc_id, chunks)


async def recover_interrupted_documents() -> None:
    """启动时处理停留在“入库中”的资料：入库任务随上次进程结束而中断。

    把它们标记为失败并清理残留片段，之后由管理员重新入库。
    多进程部署时，这里会误判其他进程正在入库的资料，对方完成时会自行清理，不会留下脏数据。
    """
    async with AsyncSessionLocal() as db:
        doc_ids = await crud.fail_interrupted_documents(db)
        await db.commit()
    for doc_id in doc_ids:
        await anyio.to_thread.run_sync(_delete_chunks_quietly, doc_id)
    if doc_ids:
        logger.warning("已将 %s 条入库中断的资料标记为失败：%s", len(doc_ids), doc_ids)


@router.get("")
async def list_documents(
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """资料列表按分类入口筛选；未指定分类时返回全部。"""
    rows = await crud.list_kb_documents(db, category)
    return success_response(
        message="获取资料列表成功",
        data=[_serialize(r) for r in rows],
    )


@router.post("")
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    category: str = Form("game"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("admin")),
):
    """批量上传资料：同步保存文件并校验能否切分，向量入库在后台进行。

    文件保存或文本校验阶段任一文件失败则整批撤销；入库结果通过列表接口的入库状态查询。
    """
    if category not in KB_CATEGORIES:
        raise HTTPException(status_code=400, detail="无效的资料分类")
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一个文件")

    saved_paths: List[Path] = []   # 本批创建的原文件，失败时逐个删除
    rows = []                      # 本批新增的记录，入库前统一为“入库中”
    row_ids: List[int] = []        # 本批记录的 ID；回滚后不能再读 ORM 对象，撤销时按 ID 删除
    pending = []                   # 已切分好的 (文档 ID, 片段)，供后台入库
    names = set()                  # 本批已使用的原始文件名，防止批内重名
    try:
        for upload in files:
            original = Path(upload.filename or "").name
            if not original or len(original) > 255:
                raise HTTPException(status_code=400, detail="文件名不能为空且不能超过 255 个字符")
            ext = Path(original).suffix.lower()
            # 前端 accept 只帮助选文件，后端仍要限制格式。
            if ext not in DOC_EXTS:
                raise HTTPException(status_code=400, detail="仅支持 .txt / .md / .pdf / .docx")
            if original in names or await crud.get_kb_document_by_name(db, original):
                raise HTTPException(status_code=400, detail=f"已存在同名文档：{original}")
            names.add(original)

            disk_name = f"{uuid.uuid4().hex}{ext}"
            path = KB_DIR / disk_name
            saved_paths.append(path)
            size = await _save_upload(upload, path)
            if size == 0:
                raise HTTPException(status_code=400, detail=f"文件不能为空：{original}")

            row = await crud.create_kb_document(
                db,
                original_name=original,
                disk_name=disk_name,
                rel_path=disk_name,
                size=size,
                ext=ext,
                category=category,
                ingested=False,
            )
            rows.append(row)
            row_ids.append(row.id)
            # 在请求内完成文本提取与切分：文件有问题时立即反馈，并整批撤销
            chunks = await anyio.to_thread.run_sync(load_chunks, path, original, row.id, category)
            pending.append((row.id, chunks))

        # 记录先提交为“入库中”，向量写入交给后台任务，避免入库期间长时间占着数据库事务
        await db.commit()
    except Exception as exc:
        await _discard_upload(db, row_ids, saved_paths)
        if isinstance(exc, DocumentError):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        raise

    background_tasks.add_task(_index_documents, pending)
    return success_response(message="上传成功，正在后台入库", data=[_serialize(row) for row in rows])


@router.get("/{doc_id}/preview")
async def preview_document(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = await _get_doc_or_404(db, doc_id)
    try:
        text = await anyio.to_thread.run_sync(extract_document_text, crud.document_path(doc.rel_path))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return success_response(
        message="预览成功",
        data=KbDocumentPreviewResponse(
            id=doc.id,
            original_name=doc.original_name,
            ext=doc.ext,
            text=text,
            char_count=len(text),
        ).model_dump(mode="json"),
    )


@router.post("/{doc_id}/reingest")
async def reingest_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("admin")),
):
    """重新提取、分块并入库（后台执行，接口立即返回）。"""
    doc = await _get_doc_or_404(db, doc_id)
    if doc.ingest_status == "indexing":
        raise HTTPException(status_code=400, detail="该资料正在入库中，请稍后再试")

    # 标记为入库中；新片段全部写入之前，旧片段仍然可以被检索到
    doc.ingested = False
    doc.ingest_error = None
    await db.commit()

    background_tasks.add_task(_index_document, doc.id)
    return success_response(message="已开始重新入库", data=_serialize(doc))


@router.delete("/{doc_id}")
async def delete_document(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("admin")),
):
    """删除资料记录、向量片段和原文件。"""
    doc = await _get_doc_or_404(db, doc_id)
    path = crud.document_path(doc.rel_path)
    try:
        await anyio.to_thread.run_sync(delete_by_doc_id, doc.id)
    except Exception:
        logger.exception("删除文档向量片段失败，doc_id=%s", doc_id)
        raise HTTPException(status_code=500, detail="向量清理失败，请查看后端日志")
    await crud.delete_kb_document(db, doc)
    await db.commit()
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # 记录已删除；原文件清理失败仅记录，不影响本次删除结果
    return success_response(message="删除成功")
