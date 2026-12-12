"""customer QC reviewers may correct a record's data

aql_configs.qc_agents_can_edit (off by default), the qc_field_edits table,
auditaction 'qc_field_edited' and versionreason 'qc_correction'
(qc_edit_service).

Revision ID: c9d1e3f5a7b2
Revises: b8e2d4f6a0c3
Create Date: 2026-12-10 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'c9d1e3f5a7b2'
down_revision: Union[str, None] = 'b8e2d4f6a0c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'qc_field_edited'")
    op.execute("ALTER TYPE versionreason ADD VALUE IF NOT EXISTS 'qc_correction'")
    op.add_column(
        "aql_configs",
        sa.Column("qc_agents_can_edit", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "qc_field_edits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id"), nullable=False),
        sa.Column("record_id", sa.Integer(), sa.ForeignKey("records.id"), nullable=False),
        sa.Column("lot_id", sa.Integer(), sa.ForeignKey("lots.id"), nullable=True),
        sa.Column("qc_round", sa.Integer(), server_default="1", nullable=False),
        sa.Column("field_key", sa.String(255), nullable=False),
        sa.Column("value_before", sa.JSON(), nullable=True),
        sa.Column("value_after", sa.JSON(), nullable=True),
        sa.Column("edited_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("task_id", "field_key", name="uq_qc_field_edits_task_field"),
    )
    for col in ("tenant_id", "task_id", "record_id", "lot_id"):
        op.create_index(f"ix_qc_field_edits_{col}", "qc_field_edits", [col])


def downgrade() -> None:
    op.drop_table("qc_field_edits")
    op.drop_column("aql_configs", "qc_agents_can_edit")
    # PostgreSQL does not support removing enum values; they stay.
