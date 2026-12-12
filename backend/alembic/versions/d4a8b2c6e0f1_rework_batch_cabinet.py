"""QC Rework (and Supervisor QA Recheck) batches made from a customer QC batch
got no cabinet, so they never showed in Cabinet Assignment, the only screen
that assigns a batch's QA. Give each cabinet-less indexing batch the cabinet
of the records its tasks are for, when they all share one.

Records move on to other batches after rework, so the link is through the
batch's own tasks, not records.batch_id. Customer QC batches (batch_type qc)
are left without a cabinet: they're the customer's, not assigned per cabinet.

Revision ID: d4a8b2c6e0f1
Revises: c3f9a1d5e7b2
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

revision: str = 'd4a8b2c6e0f1'
down_revision: Union[str, None] = 'c3f9a1d5e7b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


BACKFILL_SQL = """
        UPDATE batches AS b
           SET cabinet_id = sub.cabinet_id
          FROM (
                SELECT t.batch_id, MIN(r.cabinet_id) AS cabinet_id
                  FROM tasks t
                  JOIN records r ON r.id = t.record_id
                 WHERE r.cabinet_id IS NOT NULL
                 GROUP BY t.batch_id
                HAVING COUNT(DISTINCT r.cabinet_id) = 1
               ) AS sub
         WHERE b.id = sub.batch_id
           AND b.cabinet_id IS NULL
           AND b.batch_type = 'indexing'
"""


def upgrade() -> None:
    op.execute(BACKFILL_SQL)


def downgrade() -> None:
    # Which batches were filled in isn't recorded; they keep their cabinet.
    pass
