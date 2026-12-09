"""lot cancel: lotstatus 'cancelled', auditaction 'lot_cancelled'

The digitizing supervisor can cancel a lot that hasn't gone into the
customer's QC (lot_service.cancel_lot).

Revision ID: b8e2d4f6a0c3
Revises: d5f7b9c1e3a6
Create Date: 2026-12-09 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

revision: str = 'b8e2d4f6a0c3'
down_revision: Union[str, None] = 'd5f7b9c1e3a6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE lotstatus ADD VALUE IF NOT EXISTS 'cancelled'")
    op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'lot_cancelled'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum values; they stay.
    pass
