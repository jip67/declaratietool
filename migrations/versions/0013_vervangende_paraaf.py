"""vervangende paraaf: iemand anders parafeert als de voorzitter zelf een declaratie indient

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-21 15:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('signs_for_chair', sa.Boolean(), server_default=sa.false(), nullable=False))
    with op.batch_alter_table('claims', schema=None) as batch_op:
        batch_op.add_column(sa.Column('substitute_signer_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_claims_substitute_signer_id_users', 'users', ['substitute_signer_id'], ['id'])


def downgrade() -> None:
    with op.batch_alter_table('claims', schema=None) as batch_op:
        batch_op.drop_constraint('fk_claims_substitute_signer_id_users', type_='foreignkey')
        batch_op.drop_column('substitute_signer_id')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('signs_for_chair')
