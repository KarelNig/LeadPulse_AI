"""Add summary column to leads

Revision ID: a3c1f8e2d904
Revises: d3f2b9da9e4f
Create Date: 2026-06-05 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'a3c1f8e2d904'
down_revision: Union[str, None] = 'd3f2b9da9e4f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('leads', sa.Column('summary', sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column('leads', 'summary')
