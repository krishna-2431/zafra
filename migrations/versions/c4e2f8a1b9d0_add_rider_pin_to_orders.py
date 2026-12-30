"""add rider pin to orders

Revision ID: c4e2f8a1b9d0
Revises: 9a7ff20291db
Create Date: 2026-12-29 21:42:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'c4e2f8a1b9d0'
down_revision = '9a7ff20291db'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('rider_pin', sa.String(length=6), nullable=True))


def downgrade():
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.drop_column('rider_pin')
