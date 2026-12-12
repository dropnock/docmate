"""audit action marked_qa_passed: the digitizing supervisor passes a record
without a QA review

Revision ID: e5b9c3d7f1a2
Revises: d4a8b2c6e0f1
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

revision: str = 'e5b9c3d7f1a2'
down_revision: Union[str, None] = 'd4a8b2c6e0f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'marked_qa_passed'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum values; it stays.
    pass
