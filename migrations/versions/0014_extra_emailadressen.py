"""extra e-mailadressen per gebruiker

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-21 16:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'user_emails',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_user_emails_user_id_users', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_user_emails_email', 'user_emails', ['email'], unique=True)
    op.create_index('ix_user_emails_user_id', 'user_emails', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_user_emails_user_id', table_name='user_emails')
    op.drop_index('ix_user_emails_email', table_name='user_emails')
    op.drop_table('user_emails')
