"""audit action qc_marks_reclassified: a lot's QC marks reclassified against
the document type's current identifier fields

Revision ID: c3f9a1d5e7b2
Revises: c9d1e3f5a7b2
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

revision: str = 'c3f9a1d5e7b2'
down_revision: Union[str, None] = 'c9d1e3f5a7b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'qc_marks_reclassified'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum values; it stays.
    pass
