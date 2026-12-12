from sqlalchemy import JSON, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class QcFieldEdit(Base, TimestampMixin):
    """A field a customer QC reviewer changed in a record's data while
    reviewing it (qc_edit_service.apply_edits), allowed only on projects with
    AQLConfig.qc_agents_can_edit. One row per QC task and field (a review
    field key, as review_fields makes them), so going back to the record and
    changing the field again updates the row, and changing it back to what it
    was removes it. value_before is the value before the reviewer's first
    change; value_after the value now. Each change is also in the record's
    audit trail (qc_field_edited, with who made it).

    The customer QC supervisor sees these edits when reviewing the lot, and
    may still rule the field non-conforming (lot_service.override_qc_mark);
    the QC results report lists them (customer_qc_report)."""

    __tablename__ = "qc_field_edits"
    __table_args__ = (UniqueConstraint("task_id", "field_key", name="uq_qc_field_edits_task_field"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id"), nullable=False, index=True)
    record_id: Mapped[int] = mapped_column(Integer, ForeignKey("records.id"), nullable=False, index=True)
    # The sampled lot the record was reviewed in and its QC round (None for
    # a QC task outside any lot).
    lot_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("lots.id"), nullable=True, index=True)
    qc_round: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    field_key: Mapped[str] = mapped_column(String(255), nullable=False)
    value_before: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSON, nullable=True)
    value_after: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSON, nullable=True)
    edited_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)

    editor = relationship("User", foreign_keys=[edited_by])
