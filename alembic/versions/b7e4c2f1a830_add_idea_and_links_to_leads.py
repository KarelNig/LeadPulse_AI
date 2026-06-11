"""Add idea and links columns to leads

Revision ID: b7e4c2f1a830
Revises: a3c1f8e2d904
Create Date: 2026-06-08 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'b7e4c2f1a830'
down_revision: Union[str, None] = 'a3c1f8e2d904'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('leads', sa.Column('idea', sa.String(), nullable=True))
    op.add_column('leads', sa.Column('links', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('leads', 'links')
    op.drop_column('leads', 'idea')
