import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class NotificationKind(str, enum.Enum):
    flag_shared = "flag_shared"
    flag_unshared = "flag_unshared"
    flag_comment = "flag_comment"
    flag_resolved = "flag_resolved"
    # A released lot the customer hadn't sampled was cancelled.
    lot_cancelled = "lot_cancelled"
    # The project's general inspection level (I / II / III) was changed.
    general_level_changed = "general_level_changed"
    # The customer supervisor sampled a lot at another inspection level
    # (normal / tightened / reduced) than the digitizing supervisor set.
    lot_level_overridden = "lot_level_overridden"
    # The project's "QC reviewers may correct data" setting was changed.
    qc_edit_setting_changed = "qc_edit_setting_changed"


class Notification(Base):
    """An in-app notice for one user (the header bell). Written by
    notification_service in the same transaction as the change it reports."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "read_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), nullable=True)
    flag_id: Mapped[int | None] = mapped_column(ForeignKey("record_flags.id", ondelete="CASCADE"), nullable=True)
    record_id: Mapped[int | None] = mapped_column(ForeignKey("records.id", ondelete="CASCADE"), nullable=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
