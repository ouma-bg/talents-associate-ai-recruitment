"""add candidate profile ai fields

Revision ID: 20260620_ai_profile_fields
Revises: f9a8b7c6d5e4
Create Date: 2026-06-20 19:30:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "20260620_ai_profile_fields"
down_revision: Union[str, None] = "e1f2a3b4c5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("candidates", sa.Column("current_company", sa.String(length=150), nullable=True))
    op.add_column("candidates", sa.Column("gender", sa.String(length=1), nullable=True))


def downgrade() -> None:
    op.drop_column("candidates", "gender")
    op.drop_column("candidates", "current_company")
