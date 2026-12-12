import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AuditEntityType(str, enum.Enum):
    record = "record"
    task = "task"
    batch = "batch"
    project = "project"
    user = "user"
    lot = "lot"
    cabinet = "cabinet"
    organization = "organization"


class AuditAction(str, enum.Enum):
    created = "created"
    status_changed = "status_changed"
    locked = "locked"
    unlocked = "unlocked"
    assigned = "assigned"
    reassigned = "reassigned"
    sampled = "sampled"
    indexing_submitted = "indexing_submitted"
    version_created = "version_created"
    qa_passed = "qa_passed"
    qa_failed = "qa_failed"
    qc_passed = "qc_passed"
    qc_rejected = "qc_rejected"
    batch_escalated = "batch_escalated"
    deactivated = "deactivated"
    shift_role_changed = "shift_role_changed"
    disqualified = "disqualified"
    requeued_for_indexing = "requeued_for_indexing"
    requeued_for_qa = "requeued_for_qa"
    record_flagged = "record_flagged"
    flag_withdrawn = "flag_withdrawn"
    flag_resolved = "flag_resolved"
    recalled = "recalled"
    lot_records_removed = "lot_records_removed"
    lot_cancelled = "lot_cancelled"
    resubmitted = "resubmitted"
    data_imported = "data_imported"
    record_held = "record_held"
    hold_released = "hold_released"
    flags_exported = "flags_exported"
    flag_shared = "flag_shared"
    flag_unshared = "flag_unshared"
    flag_comment_added = "flag_comment_added"
    # A project's details or quality settings (AQLs, agreement) were edited.
    settings_changed = "settings_changed"
    # A customer user downloaded a manual PDF stamped with their organisation.
    manual_downloaded = "manual_downloaded"
    # The customer QC supervisor changed a reviewer's mark (record entity),
    # and confirmed a lot's verdict (lot entity).
    qc_mark_overridden = "qc_mark_overridden"
    qc_lot_decided = "qc_lot_decided"
    # A customer QC reviewer changed a field of the record's data while
    # reviewing it (qc_edit_service); old/new value hold the field's value.
    qc_field_edited = "qc_field_edited"
    # The customer QC supervisor reclassified a lot's marks against the
    # document type's current identifier fields (lot entity;
    # lot_service.reclassify_qc_marks).
    qc_marks_reclassified = "qc_marks_reclassified"
    marked_qa_passed = "marked_qa_passed"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    # BigInteger with an Integer variant for SQLite: SQLite only auto-increments
    # a rowid-aliased "INTEGER PRIMARY KEY" column, not BIGINT — this only
    # affects the SQLite test DB, Postgres still gets a real bigint via the
    # migration's explicit column type.
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    entity_type: Mapped[AuditEntityType] = mapped_column(Enum(AuditEntityType), nullable=False)
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction), nullable=False)
    performed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    performed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    old_value: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new_value: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)

    actor: Mapped["User | None"] = relationship(foreign_keys=[performed_by])
