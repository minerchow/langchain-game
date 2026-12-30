from typing import Optional

from sqlalchemy import Boolean, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class KbDocument(Base):
    """知识库文档：上传的原始文件记录及向量入库状态。

    与 services/doc_rag_service.py 配合：文件保存在 data/kb 下，
    提取文本、分块后写入 Chroma，ingested 标记是否已有可检索的向量。
    """

    __tablename__ = "kb_documents"
    __table_args__ = (
        Index(
            "uq_kb_documents_original_name",
            "original_name",
            unique=True,
            mysql_length=191,
        ),
        Index("uq_kb_documents_content_hash", "content_hash", unique=True),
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
        Boolean, nullable=False, default=False, comment="是否有可检索的向量；重新入库期间和失败后保持不变"
    )
    ingesting: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0", comment="是否有入库任务正在进行"
    )
    ingest_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
        comment="入库版本号：每次入库加 1，片段 ID 带着它以区别新旧版本",
    )
    ingest_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
        comment="启动时自动续跑的次数，手动触发入库时清零",
    )
    chunk_count: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True, comment="最近一次成功入库写入的片段数，用于和向量库对账"
    )
    ingest_error: Mapped[Optional[str]] = mapped_column(
        String(500), nullable=True,
        comment="最近一次入库失败的原因；没有失败的入库时为空（已入库的资料重新入库失败时旧向量仍可检索）",
    )
    content_hash: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, comment="文件内容的 SHA-256，用于内容去重"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1",
        comment="是否启用；未启用/已作废的资料不参与检索与冲突检测",
    )
    priority: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
        comment="资料优先级：0 普通 / 1 重要 / 2 权威，越大越优先",
    )
    superseded_by: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True, comment="被哪份资料替代（仅记录，无外键）"
    )

    def __repr__(self):
        return f"<KbDocument(id={self.id}, original_name='{self.original_name}', is_active={self.is_active}, priority={self.priority})>"

    @property
    def ingest_status(self) -> str:
        """入库状态：indexing 入库中 / ready 已入库 / stale 已入库但最近一次重新入库失败 / failed 入库失败。"""
        if self.ingesting:
            return "indexing"
        if not self.ingested:
            return "failed"
        return "stale" if self.ingest_error else "ready"
