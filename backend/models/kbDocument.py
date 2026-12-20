from typing import Optional

from sqlalchemy import Boolean, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class KbDocument(Base):
    """知识库文档：上传的原始文件记录及向量入库状态。

    与 services/doc_rag_service.py 配合：文件保存在 data/kb 下，
    提取文本、分块后写入 Chroma，ingested 标记是否已成功入库。
    """

    __tablename__ = "kb_documents"
    __table_args__ = (
        Index(
            "uq_kb_documents_original_name",
            "original_name",
            unique=True,
            mysql_length=191,
        ),
        {"comment": "知识库文档"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    original_name: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="原始文件名"
    )
    disk_name: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="磁盘文件名"
    )
    rel_path: Mapped[str] = mapped_column(
        String(512), nullable=False, comment="相对 data/kb 的路径"
    )
    size: Mapped[int] = mapped_column(Integer, nullable=False, comment="字节数")
    ext: Mapped[str] = mapped_column(String(20), nullable=False, comment="扩展名")
    category: Mapped[str] = mapped_column(
        String(20), nullable=False, default="game", server_default="game",
        comment="资料分类：game 游戏资料 / companion 陪玩师资料",
    )
    ingested: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, comment="是否已写入共享向量库"
    )
    ingest_error: Mapped[Optional[str]] = mapped_column(
        String(500), nullable=True, comment="最近一次入库失败的原因；入库中或成功时为空"
    )

    @property
    def ingest_status(self) -> str:
        """入库状态：indexing 入库中 / ready 已入库 / failed 入库失败。"""
        if self.ingested:
            return "ready"
        return "failed" if self.ingest_error else "indexing"
