"""add kb_documents ingest versioning

Revision ID: a7c3e9f1b5d2
Revises: f4a1c6d2e8b3
Create Date: 2026-12-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c3e9f1b5d2'
down_revision: Union[str, Sequence[str], None] = 'f4a1c6d2e8b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('kb_documents') as batch:
        batch.add_column(sa.Column(
            'ingesting', sa.Boolean(), nullable=False, server_default=sa.text("'0'"),
            comment='是否有入库任务正在进行',
        ))
        batch.add_column(sa.Column(
            'ingest_version', sa.Integer(), nullable=False, server_default=sa.text("'0'"),
            comment='入库版本号：每次入库加 1，片段 ID 带着它以区别新旧版本',
        ))
        batch.add_column(sa.Column(
            'ingest_attempts', sa.Integer(), nullable=False, server_default=sa.text("'0'"),
            comment='启动时自动续跑的次数，手动触发入库时清零',
        ))
        batch.add_column(sa.Column(
            'chunk_count', sa.Integer(), nullable=True,
            comment='最近一次成功入库写入的片段数，用于和向量库对账',
        ))
        batch.add_column(sa.Column(
            'content_hash', sa.String(length=64), nullable=True,
            comment='文件内容的 SHA-256，用于内容去重',
        ))
    op.create_index('uq_kb_documents_content_hash', 'kb_documents', ['content_hash'], unique=True)

    # 旧记录一律视为版本 1（已有的片段是不带版本号的旧 ID，下次入库成功时会被清理）。
    # 停在“入库中”的旧记录置为入库中，服务启动时由恢复逻辑重新排队
    op.execute("UPDATE kb_documents SET ingest_version = 1")
    op.execute("UPDATE kb_documents SET ingesting = 1 WHERE ingested = 0 AND ingest_error IS NULL")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('uq_kb_documents_content_hash', table_name='kb_documents')
    with op.batch_alter_table('kb_documents') as batch:
        batch.drop_column('content_hash')
        batch.drop_column('chunk_count')
        batch.drop_column('ingest_attempts')
        batch.drop_column('ingest_version')
        batch.drop_column('ingesting')
