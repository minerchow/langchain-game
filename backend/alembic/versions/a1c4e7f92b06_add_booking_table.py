"""add_booking_table

Revision ID: a1c4e7f92b06
Revises: d3a9f6c1b842
Create Date: 2026-11-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7f92b06'
down_revision: Union[str, Sequence[str], None] = 'd3a9f6c1b842'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """创建预约单表。

    刻意手写而非 autogenerate（同 d3a9f6c1b842 的理由：本仓库禁止 DB 级外键）。

    - user_id / companion_id / service_id 为普通 Integer + 索引，不建外键约束，
      引用完整性由 routers/booking.py 下单前的显式校验负责。
    - 无 is_deleted 列：预约单取消是状态流转（status=3），不做软删除。
    - (companion_id, booking_date) 复合索引服务下单冲突检测与可约时段查询。
    - 时间戳不写 server_default，与 models/base.py 的 Python 侧默认一致。
    """
    op.create_table(
        'booking',
        sa.Column('booking_id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('booking_no', sa.String(length=32), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('companion_id', sa.Integer(), nullable=False),
        sa.Column('service_id', sa.Integer(), nullable=False),
        sa.Column('service_name', sa.String(length=50), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('hours', sa.Integer(), nullable=False),
        sa.Column('total_amount', sa.Integer(), nullable=False),
        sa.Column('booking_date', sa.Date(), nullable=False),
        sa.Column('start_time', sa.Time(), nullable=False),
        sa.Column('status', sa.Integer(), nullable=False),
        sa.Column('cancel_reason', sa.String(length=255), nullable=True),
        sa.Column('remark', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('booking_id'),
        sa.UniqueConstraint('booking_no', name='uq_booking_booking_no'),
    )
    op.create_index(op.f('ix_booking_user_id'), 'booking', ['user_id'], unique=False)
    op.create_index(op.f('ix_booking_companion_id'), 'booking', ['companion_id'], unique=False)
    op.create_index('ix_booking_companion_date', 'booking', ['companion_id', 'booking_date'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_booking_companion_date', table_name='booking')
    op.drop_index(op.f('ix_booking_companion_id'), table_name='booking')
    op.drop_index(op.f('ix_booking_user_id'), table_name='booking')
    op.drop_table('booking')
