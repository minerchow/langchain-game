from sqlalchemy import Boolean, Float, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class KbConflict(Base):
    """入库后检测到的疑似资料冲突记录：由模型判定后写入，供管理员处理。

    片段内容仍以向量库为准，这里只记录配对位置、相似度和判定理由；
    status=0 待处理 / 1 已处理，is_deleted 为软删除标记，无数据库层外键。
    """

    __tablename__ = "kb_conflicts"
    __table_args__ = (
        Index("ix_kb_conflicts_doc_a_id", "doc_a_id"),
        Index("ix_kb_conflicts_doc_b_id", "doc_b_id"),
        Index("ix_kb_conflicts_status", "status"),
        {"comment": "知识库资料冲突记录"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    doc_a_id: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="新入库资料 ID"
    )
    doc_b_id: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="库内已有资料 ID"
    )
    category: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="资料分类：game / companion"
    )
    chunk_a_index: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="新资料片段序号"
    )
    chunk_b_index: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="已有资料片段序号"
    )
    similarity: Mapped[float] = mapped_column(
        Float, nullable=False, comment="两个片段的 cosine 相似度"
    )
    reason: Mapped[str] = mapped_column(
        String(500), nullable=False, comment="模型判定冲突的理由"
    )
    status: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
        comment="0 待处理 / 1 已处理",
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标记"
    )

    def __repr__(self):
        return f"<KbConflict(id={self.id}, doc_a_id={self.doc_a_id}, doc_b_id={self.doc_b_id}, status={self.status})>"
