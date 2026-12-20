from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class KbDocumentResponse(BaseModel):
    """上传结果和资料列表共用的资料记录。"""

    id: int
    original_name: str  # 上传时的文件名，供页面显示
    disk_name: str      # 为避免重名而生成的磁盘文件名
    rel_path: str       # 相对于 data/kb 的保存路径
    size: int           # 文件大小，单位为字节
    ext: str            # 小写扩展名，例如 .pdf
    category: str = "game"  # 资料分类：game 游戏资料 / companion 陪玩师资料
    ingested: bool      # 是否已写入共享向量库
    ingest_status: str  # 入库状态：indexing 入库中 / ready 已入库 / failed 入库失败
    ingest_error: Optional[str] = None  # 最近一次入库失败的原因，入库中或成功时为空
    created_at: Optional[datetime] = None

    # 列表和上传服务返回 ORM 记录时，允许直接读取模型属性。
    model_config = ConfigDict(from_attributes=True)


class KbDocumentPreviewResponse(BaseModel):
    """预览接口返回的资料信息和抽取后的纯文本。"""

    id: int
    original_name: str
    ext: str
    text: str        # 从文件中抽取、用于页面预览的纯文本
    char_count: int  # text 的字符数，不是原文件的字节数


class KbAskRequest(BaseModel):
    """资料问答请求：在指定分类的上传资料中检索并回答。"""

    question: str          # 用户问题；具体校验（非空、长度）在路由里做，以便返回明确的提示
    category: str = "game" # 资料分类：game / companion


class KbAskResponse(BaseModel):
    """资料问答结果：模型回答与引用的资料来源。"""

    answer: str
    sources: list[str]
