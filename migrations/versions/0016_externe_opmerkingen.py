"""opmerkingen: intern of ook zichtbaar voor de indiener

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-25 10:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0016'
down_revision = '0015'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Bestaande opmerkingen zijn als intern geschreven en blijven intern.
    op.add_column('comments', sa.Column('external', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('comments', sa.Column('by_submitter', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column('comments', 'by_submitter')
    op.drop_column('comments', 'external')
