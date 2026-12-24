"""omschrijving 1: leverancier en factuurnummer

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-24 12:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0015'
down_revision = '0014'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('claims', sa.Column('invoice_info', sa.String(length=500), nullable=False, server_default=''))


def downgrade() -> None:
    op.drop_column('claims', 'invoice_info')
