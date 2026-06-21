"""add embedding storage

Revision ID: e1f2a3b4c5d6
Revises: d4e5f6a7b8c9
Create Date: 2026-06-19 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE extracted_cv_data ADD COLUMN IF NOT EXISTS embedding JSONB")
    op.execute("ALTER TABLE extracted_cv_data ADD COLUMN IF NOT EXISTS embedding_generated_at TIMESTAMPTZ")
    op.execute("ALTER TABLE job_offers ADD COLUMN IF NOT EXISTS embedding JSONB")
    op.execute("ALTER TABLE job_offers ADD COLUMN IF NOT EXISTS embedding_generated_at TIMESTAMPTZ")


def downgrade() -> None:
    op.execute("ALTER TABLE job_offers DROP COLUMN IF EXISTS embedding_generated_at")
    op.execute("ALTER TABLE job_offers DROP COLUMN IF EXISTS embedding")
    op.execute("ALTER TABLE extracted_cv_data DROP COLUMN IF EXISTS embedding_generated_at")
    op.execute("ALTER TABLE extracted_cv_data DROP COLUMN IF EXISTS embedding")
