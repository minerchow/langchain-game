"""add kb governance fields and conflicts

Revision ID: 1b28a02d5392
Revises: a7c3e9f1b5d2
Create Date: 2026-12-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1b28a02d5392'
down_revision: Union[str, Sequence[str], None] = 'a7c3e9f1b5d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 旧资料沿用默认值：启用、普通优先级；三个字段均为普通列，无外键
    with op.batch_alter_table('kb_documents') as batch:
        batch.add_column(sa.Column(
            'is_active', sa.Boolean(), nullable=False, server_default=sa.text("'1'"),
            comment='是否启用；未启用/已作废的资料不参与检索与冲突检测',
        ))
        batch.add_column(sa.Column(
            'priority', sa.Integer(), nullable=False, server_default=sa.text("'0'"),
            comment='资料优先级：0 普通 / 1 重要 / 2 权威，越大越优先',
        ))
        batch.add_column(sa.Column(
            'superseded_by', sa.Integer(), nullable=True,
            comment='被哪份资料替代（仅记录，无外键）',
        ))

    op.create_table(
        'kb_conflicts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('doc_a_id', sa.Integer(), nullable=False, comment='新入库资料 ID'),
        sa.Column('doc_b_id', sa.Integer(), nullable=False, comment='库内已有资料 ID'),
        sa.Column('category', sa.String(length=20), nullable=False, comment='资料分类：game / companion'),
        sa.Column('chunk_a_index', sa.Integer(), nullable=False, comment='新资料片段序号'),
        sa.Column('chunk_b_index', sa.Integer(), nullable=False, comment='已有资料片段序号'),
        sa.Column('similarity', sa.Float(), nullable=False, comment='两个片段的 cosine 相似度'),
        sa.Column('reason', sa.String(length=500), nullable=False, comment='模型判定冲突的理由'),
        sa.Column('status', sa.Integer(), server_default='0', nullable=False, comment='0 待处理 / 1 已处理'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, comment='软删除标记'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        comment='知识库资料冲突记录',
    )
    op.create_index('ix_kb_conflicts_doc_a_id', 'kb_conflicts', ['doc_a_id'], unique=False)
    op.create_index('ix_kb_conflicts_doc_b_id', 'kb_conflicts', ['doc_b_id'], unique=False)
    op.create_index('ix_kb_conflicts_status', 'kb_conflicts', ['status'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_kb_conflicts_status', table_name='kb_conflicts')
    op.drop_index('ix_kb_conflicts_doc_b_id', table_name='kb_conflicts')
    op.drop_index('ix_kb_conflicts_doc_a_id', table_name='kb_conflicts')
    op.drop_table('kb_conflicts')
    with op.batch_alter_table('kb_documents') as batch:
        batch.drop_column('superseded_by')
        batch.drop_column('priority')
        batch.drop_column('is_active')
