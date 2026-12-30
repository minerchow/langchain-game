from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class KbDocumentResponse(BaseModel):
    """上传结果和资料列表共用的资料记录。"""

    id: int
    original_name: str  # 上传时的文件名，供页面显示
    size: int           # 文件大小，单位为字节
    ext: str            # 小写扩展名，例如 .pdf
    category: str = "game"  # 资料分类：game 游戏资料 / companion 陪玩师资料
    ingested: bool      # 是否有可检索的向量；重新入库期间和失败后保持不变
    ingest_status: str  # 入库状态：indexing 入库中 / ready 已入库 / stale 已入库但最近一次重新入库失败 / failed 入库失败
    ingest_error: Optional[str] = None  # 最近一次入库失败的原因，没有失败的入库时为空
    chunk_count: Optional[int] = None  # 最近一次成功入库写入的片段数
    is_active: bool = True  # 是否启用；作废资料不参与检索与冲突检测
    priority: int = 0      # 资料优先级：0 普通 / 1 重要 / 2 权威
    superseded_by: Optional[int] = None  # 被哪份资料替代（仅记录，无外键）
    created_at: Optional[datetime] = None

    # 列表和上传服务返回 ORM 记录时，允许直接读取模型属性。
    model_config = ConfigDict(from_attributes=True)


class KbDocumentUpdate(BaseModel):
    """资料治理字段的局部更新；字段全 Optional，局部更新由 exclude_unset 控制。"""

    is_active: Optional[bool] = None
    priority: Optional[int] = None  # 校验 0/1/2 在路由层做，以便返回明确的提示
    superseded_by: Optional[int] = None


class KbDocumentPreviewResponse(BaseModel):
    """预览接口返回的资料信息和抽取后的纯文本。"""

    id: int
    original_name: str
    ext: str
    text: str        # 从文件中抽取、用于页面预览的纯文本；超过上限时只返回开头部分
    char_count: int  # 抽取出的总字符数，不是原文件的字节数，也不是 text 的长度
    truncated: bool  # text 是否因过长被截断


class KbAskRequest(BaseModel):
    """资料问答请求：在指定分类的上传资料中检索并回答。"""

    question: str          # 用户问题；具体校验（非空、长度）在路由里做，以便返回明确的提示
    category: str = "game" # 资料分类：game / companion


class KbAskResponse(BaseModel):
    """资料问答结果：模型回答与引用的资料来源。"""

    answer: str
    sources: list[str]
