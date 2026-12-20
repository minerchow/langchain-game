import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from models.user import User
from utils.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

# 上传根目录：默认 backend/uploads，可通过 UPLOAD_DIR 环境变量覆盖
UPLOAD_ROOT = Path(__file__).resolve().parent.parent / "uploads"

# 单文件大小上限(MB)
MAX_FILE_SIZE_MB = 10
# 危险扩展名黑名单（通用上传不限制业务类型，仅拦截可执行/服务端脚本类文件）
BLOCKED_EXTENSIONS = {
    ".exe", ".bat", ".cmd", ".com", ".msi", ".scr",
    ".sh", ".php", ".jsp", ".asp", ".aspx", ".dll", ".so",
}


def get_upload_root() -> Path:
    """上传根目录，环境变量 UPLOAD_DIR 支持自定义路径。"""
    import os

    override = os.getenv("UPLOAD_DIR")
    return Path(override) if override else UPLOAD_ROOT


@router.post("")
async def upload_file(
    file: UploadFile,
    user: User = Depends(get_current_user),
):
    """通用文件上传：按年月分目录存储，返回可直接访问的相对 URL。

    保存路径：uploads/{YYYYMM}/{uuid}{ext}
    访问地址：/uploads/{YYYYMM}/{uuid}{ext}（main.py 静态挂载）
    """
    # 扩展名校验：白名单策略过严会限制"通用"场景，这里只拦危险扩展名
    original_name = file.filename or ""
    ext = Path(original_name).suffix.lower()
    if ext in BLOCKED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}")

    max_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
    month_dir = datetime.now().strftime("%Y%m")
    target_dir = get_upload_root() / month_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{uuid.uuid4().hex}{ext}"

    # 流式写盘并累计大小，超限即中断并清理半成品文件
    size = 0
    try:
        with target.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=400,
                        detail=f"文件大小不能超过 {MAX_FILE_SIZE_MB}MB",
                    )
                out.write(chunk)
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    except Exception:
        target.unlink(missing_ok=True)
        raise

    if size == 0:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="文件内容为空")

    url = f"/uploads/{month_dir}/{target.name}"
    return success_response(
        message="上传成功",
        data={
            "url": url,
            "file_name": original_name,
            "size": size,
        },
    )
