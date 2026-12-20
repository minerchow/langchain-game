"""add kb_documents.ingest_error

Revision ID: f4a1c6d2e8b3
Revises: e2f3a4b5c6d7
Create Date: 2026-12-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f4a1c6d2e8b3'
down_revision: Union[str, Sequence[str], None] = 'e2f3a4b5c6d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 可空且无默认值：MySQL 8 走 INSTANT DDL，不锁表
    op.add_column(
        'kb_documents',
        sa.Column(
            'ingest_error', sa.String(length=500), nullable=True,
            comment='最近一次入库失败的原因；入库中或成功时为空',
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('kb_documents', 'ingest_error')
