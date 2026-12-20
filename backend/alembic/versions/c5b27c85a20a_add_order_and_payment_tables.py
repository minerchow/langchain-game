"""add order and payment tables

Revision ID: c5b27c85a20a
Revises: a1c4e7f92b06
Create Date: 2026-11-26 10:37:07.864284

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c5b27c85a20a'
down_revision: Union[str, Sequence[str], None] = 'a1c4e7f92b06'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('pay_order',
    sa.Column('order_id', sa.Integer(), autoincrement=True, nullable=False, comment='订单ID'),
    sa.Column('order_no', sa.String(length=32), nullable=False, comment='订单号(OP+时间戳+随机)'),
    sa.Column('booking_id', sa.Integer(), nullable=False, comment='关联预约ID(booking表)'),
    sa.Column('user_id', sa.Integer(), nullable=False, comment='下单用户ID(user表)'),
    sa.Column('amount', sa.Integer(), nullable=False, comment='应付金额(元), 下单时从booking.total_amount快照'),
    sa.Column('status', sa.Integer(), nullable=False, comment='状态(0待支付 1已支付 2已关闭 3已退款)'),
    sa.Column('pay_time', sa.DateTime(), nullable=True, comment='支付完成时间'),
    sa.Column('close_reason', sa.String(length=255), nullable=True, comment='关闭原因'),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('order_id'),
    sa.UniqueConstraint('order_no')
    )
    op.create_index(op.f('ix_pay_order_booking_id'), 'pay_order', ['booking_id'], unique=False)
    op.create_index(op.f('ix_pay_order_user_id'), 'pay_order', ['user_id'], unique=False)
    op.create_table('payment',
    sa.Column('payment_id', sa.Integer(), autoincrement=True, nullable=False, comment='支付流水ID'),
    sa.Column('payment_no', sa.String(length=64), nullable=False, comment='支付流水号(PM+时间戳+随机)'),
    sa.Column('order_id', sa.Integer(), nullable=False, comment='订单ID(pay_order表)'),
    sa.Column('pay_channel', sa.Integer(), nullable=False, comment='支付渠道(0模拟支付 预留1支付宝 2微信)'),
    sa.Column('amount', sa.Integer(), nullable=False, comment='支付金额(元), 与订单金额一致性校验用'),
    sa.Column('status', sa.Integer(), nullable=False, comment='状态(0支付中 1成功 2失败)'),
    sa.Column('callback_data', sa.String(length=255), nullable=True, comment='回调/模拟回调附加数据'),
    sa.Column('paid_at', sa.DateTime(), nullable=True, comment='成功时间'),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('payment_id'),
    sa.UniqueConstraint('payment_no')
    )
    op.create_index(op.f('ix_payment_order_id'), 'payment', ['order_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_payment_order_id'), table_name='payment')
    op.drop_table('payment')
    op.drop_index(op.f('ix_pay_order_user_id'), table_name='pay_order')
    op.drop_index(op.f('ix_pay_order_booking_id'), table_name='pay_order')
    op.drop_table('pay_order')
