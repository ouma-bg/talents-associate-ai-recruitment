"""add candidates pagination index on created_at, id

Revision ID: 20260621_pagination_idx
Revises: 20260620_ai_profile_fields
Create Date: 2026-06-21 15:50:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "20260621_pagination_idx"
down_revision: Union[str, None] = "20260620_ai_profile_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Composite index on (created_at DESC, id DESC) to speed up
    # ORDER BY created_at DESC pagination. Without this the DB does
    # a full table scan + sort on the 19k+ candidates table.
    op.create_index(
        "idx_candidates_created_at_desc",
        "candidates",
        [
            op.f("created_at"),
            op.f("id"),
        ],
        unique=False,
        postgresql_using="btree",
    )


def downgrade() -> None:
    op.drop_index("idx_candidates_created_at_desc", table_name="candidates")
