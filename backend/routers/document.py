"""知识库文档管理：上传、列表、预览、删除、重新入库。

管理接口需要 kb:manage 权限，读接口按资料分类需要 kb:read / kb:read:companion 权限。
上传接口只同步保存文件并校验能否切分（任一文件失败则整批撤销），
向量入库在后台进行，结果通过列表接口的入库状态（ingest_status / ingest_error）查询。
"""
import asyncio
import hashlib
import logging
import threading
import uuid
from functools import partial
from pathlib import Path
from typing import List, Optional, Set, Tuple

import anyio
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from langchain_core.documents import Document
from sqlalchemy.ext.asyncio import AsyncSession

from config.db_conf import AsyncSessionLocal, get_db
from crud import kbConflict as crud_conflict
from crud import kbDocument as crud
from models.user import User
from schemas.kbConflict import KbConflictCreate
from schemas.kbDocument import KbDocumentPreviewResponse, KbDocumentResponse, KbDocumentUpdate
from services.doc_rag_service import (
    DOC_EXTS,
    KB_CATEGORIES,
    KB_DIR,
    KB_INDEX_TIMEOUT,
    KB_MAX_AUTO_RESUME_ATTEMPTS,
    KB_PREVIEW_MAX_CHARS,
    MAX_FILES_PER_BATCH,
    MAX_FILE_SIZE,
    DocSignal,
    DocumentError,
    chunk_ids,
    delete_by_doc_id,
    delete_stale_chunks,
    delete_version_chunks,
    document_path,
    extract_document_text,
    load_chunks,
    write_chunks,
)
from services.kb_conflict_service import (
    KB_CONFLICT_CHECK_TIMEOUT,
    conflict_check_enabled,
    detect_conflicts,
)
from utils.auth import get_current_user
from utils.permissions import KB_MANAGE, KB_READ, KB_READ_COMPANION, check_kb_category, require_permission
from utils.response import success_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# 同时执行的后台入库任务数：多个上传批次一起入库时，限制打向 Embedding 服务的并发
INDEX_CONCURRENCY = 2
_index_semaphore = asyncio.Semaphore(INDEX_CONCURRENCY)
# 启动时续跑的入库任务：持有引用，避免任务还没跑完就被垃圾回收
_resume_tasks: Set[asyncio.Task] = set()


def _serialize(doc) -> dict:
    return KbDocumentResponse.model_validate(doc).model_dump(mode="json")


async def _get_doc_or_404(db: AsyncSession, doc_id: int):
    doc = await crud.get_kb_document_by_id(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


async def _save_upload(upload: UploadFile, path: Path) -> Tuple[int, str]:
    """把上传文件落盘（异步读写，不阻塞事件循环），返回字节数和文件内容的 SHA-256。"""
    size = 0
    digest = hashlib.sha256()
    async with await anyio.open_file(path, "xb") as target:
        while True:
            chunk = await upload.read(64 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_FILE_SIZE:
                raise HTTPException(status_code=400, detail="单个文件不能超过 100 MiB")
            digest.update(chunk)
            await target.write(chunk)
    return size, digest.hexdigest()


async def _quietly(func, *args) -> None:
    """在线程池执行向量库的清理操作；向量库不可用时只记录日志，不中断后面的状态回写。"""
    try:
        await anyio.to_thread.run_sync(func, *args)
    except Exception:
        logger.exception("清理文档向量片段失败：%s doc_id=%s", func.__name__, args[0] if args else None)


async def _discard_upload(db: AsyncSession, row_ids: List[int], paths: List[Path]) -> None:
    """上传失败时整批撤销：删除本批的记录和已落盘的原文件。

    清理失败只记录日志，不掩盖原始错误；删不掉的记录会停在“入库中”，由启动恢复重新排队。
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


async def _check_conflicts_after_ingest(doc_id: int, category: str) -> None:
    """入库成功后检测与启用资料的疑似冲突（独立会话、限时、异常隔离）。"""
    if not conflict_check_enabled():
        return
    try:
        with anyio.fail_after(KB_CONFLICT_CHECK_TIMEOUT):
            async with AsyncSessionLocal() as db:
                active = await crud.list_active_kb_documents(db, category)
                # 排除自身：只和库内其他启用资料比对，优先级/上传时间同样以 DB 为准
                signals = {
                    str(row.id): DocSignal(
                        doc_id=str(row.id),
                        priority=row.priority,
                        uploaded_at=row.created_at.strftime("%Y-%m-%d") if row.created_at else "",
                    )
                    for row in active if row.id != doc_id
                }
                if not signals:
                    return
                pairs = await anyio.to_thread.run_sync(detect_conflicts, doc_id, category, signals)
                for pair in pairs:
                    await crud_conflict.create_kb_conflict(db, KbConflictCreate(**pair))
                if pairs:
                    await db.commit()
                    logger.info("入库后冲突检测完成，doc_id=%s 新增 %s 条冲突记录", doc_id, len(pairs))
    except Exception:
        logger.exception("入库后冲突检测失败，doc_id=%s", doc_id)


async def _index_document(doc_id: int, version: int, chunks: Optional[List[Document]] = None) -> None:
    """后台入库单个文档并回写结果；使用独立会话，不依赖已经结束的请求。

    这次入库的片段带版本号，不会覆盖旧版本：成功后先清理旧片段再回写状态
    （回写之后才允许触发下一次入库），失败则只清理这次写入的片段，旧版本继续可检索。
    chunks 为空时（重新入库、启动续跑）从原文件重新提取。
    """
    async with _index_semaphore:
        # 超时后放弃等待：通知线程停止，它退出前会清理自己写入的片段
        cancel = threading.Event()
        async with AsyncSessionLocal() as db:
            doc = await crud.get_kb_document_by_id(db, doc_id)
            if doc is None:
                return
            try:
                if chunks is None:
                    chunks = await anyio.to_thread.run_sync(
                        load_chunks, document_path(doc.rel_path), doc.original_name, doc.id, doc.category
                    )
                with anyio.fail_after(KB_INDEX_TIMEOUT):
                    await anyio.to_thread.run_sync(
                        partial(write_chunks, chunks, doc.id, version, cancel=cancel),
                        abandon_on_cancel=True,
                    )
            except Exception as exc:
                cancel.set()
                if isinstance(exc, TimeoutError):
                    logger.error("文档后台入库超时，doc_id=%s version=%s", doc_id, version)
                    error = f"入库超过 {KB_INDEX_TIMEOUT} 秒未完成，请稍后重新入库"
                else:
                    logger.exception("文档后台入库失败，doc_id=%s version=%s", doc_id, version)
                    error = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else "入库失败，请查看后端日志"
                await _quietly(delete_version_chunks, doc.id, version)
                await crud.finish_ingest(db, doc.id, version, error=error[:500])
                await db.commit()
                return

            await _quietly(delete_stale_chunks, doc.id, chunk_ids(doc.id, version, len(chunks)))
            updated = await crud.finish_ingest(db, doc.id, version, chunk_count=len(chunks))
            await db.commit()
        if not updated:
            # 记录已删除，或已被新的入库取代：清掉这次写入的片段
            await _quietly(delete_version_chunks, doc.id, version)
        else:
            await _check_conflicts_after_ingest(doc.id, doc.category)


async def _index_documents(pending: List[Tuple[int, int, List[Document]]]) -> None:
    """后台依次入库一批文档；单个文档的意外错误不影响后面的文档。"""
    for doc_id, version, chunks in pending:
        try:
            await _index_document(doc_id, version, chunks)
        except Exception:
            # 回写状态失败时记录会停在“入库中”，下次启动由恢复逻辑续跑
            logger.exception("文档后台入库异常，doc_id=%s version=%s", doc_id, version)


async def recover_interrupted_documents() -> None:
    """启动时处理停在“入库中”的资料：入库任务随上次进程结束而中断。

    入库是幂等的：自动重试次数未用完的换一个新版本重新排队；超过上限的标记为失败，
    之后由管理员重新入库。两种情况都清理中断那次写入的片段。
    多进程部署时，这里会打断其他进程正在进行的入库：对方完成时发现版本已被取代，
    会清理自己写入的片段，不会留下脏数据，但那次入库要重做。
    """
    async with AsyncSessionLocal() as db:
        resume, give_up = await crud.recover_interrupted_documents(db, KB_MAX_AUTO_RESUME_ATTEMPTS)
        await db.commit()
    for doc_id, version in [(doc_id, old) for doc_id, old, _ in resume] + give_up:
        await _quietly(delete_version_chunks, doc_id, version)
    for doc_id, _, version in resume:
        task = asyncio.create_task(_index_document(doc_id, version))
        _resume_tasks.add(task)
        task.add_done_callback(_resume_tasks.discard)
    if resume or give_up:
        logger.warning("入库中断的资料：续跑 %s 条，放弃 %s 条", len(resume), len(give_up))


@router.get("")
async def list_documents(
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """资料列表按分类入口筛选；未指定分类时只返回调用方有权限查看的分类。"""
    if category is None and not (user.has_permission(KB_READ) and user.has_permission(KB_READ_COMPANION)):
        # 两个分类的读权限没有凑齐时，不能借“全部分类”看到无权查看的那一个
        category = "game" if user.has_permission(KB_READ) else "companion"
    check_kb_category(user, category or "companion")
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
    user: User = Depends(require_permission(KB_MANAGE)),
):
    """批量上传资料：同步保存文件并校验能否切分，向量入库在后台进行。

    文件保存或文本校验阶段任一文件失败则整批撤销；入库结果通过列表接口的入库状态查询。
    """
    if category not in KB_CATEGORIES:
        raise HTTPException(status_code=400, detail="无效的资料分类")
    check_kb_category(user, category)
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一个文件")
    if len(files) > MAX_FILES_PER_BATCH:
        raise HTTPException(
            status_code=400, detail=f"单次最多上传 {MAX_FILES_PER_BATCH} 个文件，请分批上传"
        )

    saved_paths: List[Path] = []   # 本批创建的原文件，失败时逐个删除
    rows = []                      # 本批新增的记录，入库前统一为“入库中”
    row_ids: List[int] = []        # 本批记录的 ID；回滚后不能再读 ORM 对象，撤销时按 ID 删除
    pending = []                   # 已切分好的 (文档 ID, 版本号, 片段)，供后台入库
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
            size, content_hash = await _save_upload(upload, path)
            if size == 0:
                raise HTTPException(status_code=400, detail=f"文件不能为空：{original}")
            duplicate = await crud.get_kb_document_by_hash(db, content_hash)
            if duplicate:
                raise HTTPException(
                    status_code=400, detail=f"已有内容相同的资料：{duplicate.original_name}"
                )

            row = await crud.create_kb_document(
                db,
                original_name=original,
                disk_name=disk_name,
                rel_path=disk_name,
                size=size,
                ext=ext,
                category=category,
                ingesting=True,
                ingest_version=1,
                content_hash=content_hash,
            )
            rows.append(row)
            row_ids.append(row.id)
            # 在请求内完成文本提取与切分：文件有问题时立即反馈，并整批撤销
            chunks = await anyio.to_thread.run_sync(load_chunks, path, original, row.id, category)
            pending.append((row.id, 1, chunks))

        # 记录先提交为“入库中”，向量写入交给后台任务，避免入库期间长时间占着数据库事务
        await db.commit()
    except Exception as exc:
        await _discard_upload(db, row_ids, saved_paths)
        if isinstance(exc, DocumentError):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        raise

    background_tasks.add_task(_index_documents, pending)
    return success_response(message="上传成功，正在后台入库", data=[_serialize(row) for row in rows])


@router.patch("/{doc_id}")
async def update_document(
    doc_id: int,
    body: KbDocumentUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(KB_MANAGE)),
):
    """更新资料治理字段：启用/作废、优先级、替代资料。

    作废时自动把涉及该资料的待处理冲突标记为已处理，避免管理员重复核查。
    """
    doc = await _get_doc_or_404(db, doc_id)
    check_kb_category(user, doc.category)
    if body.priority is not None and body.priority not in (0, 1, 2):
        raise HTTPException(status_code=400, detail="优先级只能是 0（普通）/ 1（重要）/ 2（权威）")
    if body.superseded_by is not None:
        if body.superseded_by == doc_id:
            raise HTTPException(status_code=400, detail="替代资料不能是自身")
        if not await crud.get_kb_document_by_id(db, body.superseded_by):
            raise HTTPException(status_code=400, detail="替代资料不存在")
    updated = await crud.update_kb_document(db, doc, body)
    if body.is_active is False:
        await crud_conflict.resolve_conflicts_by_doc(db, doc.id)
    return success_response(message="更新成功", data=_serialize(updated))


@router.get("/{doc_id}/preview")
async def preview_document(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = await _get_doc_or_404(db, doc_id)
    check_kb_category(user, doc.category)
    try:
        text = await anyio.to_thread.run_sync(extract_document_text, document_path(doc.rel_path))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return success_response(
        message="预览成功",
        data=KbDocumentPreviewResponse(
            id=doc.id,
            original_name=doc.original_name,
            ext=doc.ext,
            text=text[:KB_PREVIEW_MAX_CHARS],
            char_count=len(text),
            truncated=len(text) > KB_PREVIEW_MAX_CHARS,
        ).model_dump(mode="json"),
    )


@router.post("/{doc_id}/reingest")
async def reingest_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(KB_MANAGE)),
):
    """重新提取、分块并入库（后台执行，接口立即返回）。"""
    doc = await _get_doc_or_404(db, doc_id)
    check_kb_category(user, doc.category)
    # 条件更新：并发触发时只有一个请求能开始入库；新片段全部写入之前，旧片段仍然可以被检索到
    version = await crud.begin_reingest(db, doc)
    if not version:
        raise HTTPException(status_code=400, detail="该资料正在入库中，请稍后再试")
    await db.commit()
    await db.refresh(doc)

    background_tasks.add_task(_index_document, doc.id, version)
    return success_response(message="已开始重新入库", data=_serialize(doc))


@router.delete("/{doc_id}")
async def delete_document(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(KB_MANAGE)),
):
    """删除资料记录、向量片段和原文件。"""
    doc = await _get_doc_or_404(db, doc_id)
    check_kb_category(user, doc.category)
    path = document_path(doc.rel_path)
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
        # 记录已删除；原文件成了孤儿文件，用重建脚本的 --check 可以找出来
        logger.warning("资料记录已删除，但原文件清理失败：%s", path)
    return success_response(message="删除成功")
