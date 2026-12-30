from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class KbConflictCreate(BaseModel):
    """入库冲突检测确认后的冲突记录入参。"""

    doc_a_id: int
    doc_b_id: int
    category: str
    chunk_a_index: int
    chunk_b_index: int
    similarity: float
    reason: str


class KbConflictResponse(BaseModel):
    """冲突列表与处理结果共用的响应记录。"""

    id: int
    doc_a_id: int
    doc_b_id: int
    category: str
    chunk_a_index: int
    chunk_b_index: int
    similarity: float
    reason: str
    status: int  # 0 待处理 / 1 已处理
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
