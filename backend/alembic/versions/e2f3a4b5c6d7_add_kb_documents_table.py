"""add kb_documents table

Revision ID: e2f3a4b5c6d7
Revises: c5b27c85a20a
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e2f3a4b5c6d7'
down_revision: Union[str, Sequence[str], None] = 'c5b27c85a20a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'kb_documents',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('original_name', sa.String(length=255), nullable=False, comment='原始文件名'),
        sa.Column('disk_name', sa.String(length=255), nullable=False, comment='磁盘文件名'),
        sa.Column('rel_path', sa.String(length=512), nullable=False, comment='相对 data/kb 的路径'),
        sa.Column('size', sa.Integer(), nullable=False, comment='字节数'),
        sa.Column('ext', sa.String(length=20), nullable=False, comment='扩展名'),
        sa.Column(
            'category', sa.String(length=20), nullable=False, server_default='game',
            comment='资料分类：game 游戏资料 / companion 陪玩师资料',
        ),
        sa.Column('ingested', sa.Boolean(), nullable=False, comment='是否已写入共享向量库'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        mysql_charset='utf8mb4',
        comment='知识库文档',
    )
    op.create_index(
        'uq_kb_documents_original_name', 'kb_documents', ['original_name'],
        unique=True, mysql_length=191,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('uq_kb_documents_original_name', table_name='kb_documents')
    op.drop_table('kb_documents')
