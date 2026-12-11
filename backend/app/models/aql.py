import enum

from sqlalchemy import JSON, Boolean, Enum, Float, ForeignKey, Integer, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class AQLStatus(str, enum.Enum):
    normal = "normal"
    tightened = "tightened"
    reduced = "reduced"


class GeneralLevel(str, enum.Enum):
    """ISO 2859-1 general inspection level: picks the code-letter column of
    Table 1 (lot size -> code letter). II is the standard's default."""
    I = "I"
    II = "II"
    III = "III"


class SamplingMode(str, enum.Enum):
    iso = "iso"
    manual = "manual"


class AQLConfig(Base, TimestampMixin):
    __tablename__ = "aql_configs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), unique=True, nullable=False)
    # Suggested inspection level for the next lot, moved by
    # aql_service.apply_switching; the supervisor sets each lot's level.
    current_status: Mapped[AQLStatus] = mapped_column(
        Enum(AQLStatus), default=AQLStatus.normal, nullable=False
    )
    consecutive_passes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # The project's AQL. Tightened and reduced inspection use the same AQL
    # with ISO 2859-1's tightened / reduced tables (aql_service), so
    # tightened_aql and reduced_aql are no longer read; kept for history.
    normal_aql: Mapped[float] = mapped_column(Float, default=1.5, nullable=False)
    # Per-class AQLs (ISO 2859-1 classes of non-conformity; see
    # defect_class_service). normal_aql above is the MAJOR AQL (the API
    # calls it major_aql); critical_aql None = zero tolerance (Ac 0).
    critical_aql: Mapped[float | None] = mapped_column(Float, nullable=True)
    minor_aql: Mapped[float] = mapped_column(Float, default=4.0, nullable=False)
    # The agreement with the customer: error type -> "major" / "minor".
    # Identifier-field errors are always critical.
    error_classes: Mapped[dict] = mapped_column(
        JSON, nullable=False,
        default=lambda: {"missing": "major", "typo": "minor", "interpretation": "minor"},
    )
    tightened_aql: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    reduced_aql: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    # General inspection level I / II / III for every lot of the project —
    # stored as text ("I"/"II"/"III"); snapshotted on each LotInspection.
    general_level: Mapped[GeneralLevel] = mapped_column(
        Enum(GeneralLevel, native_enum=False, length=3, validate_strings=True),
        default=GeneralLevel.II, server_default="II", nullable=False,
    )
    passes_to_reduce: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    failures_to_tighten: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # Default "iso": the lot's sample size is computed from the ISO 2859-1
    # table for the lot's inspection level (aql_service.compute_sample_size).
    # A customer can opt out to "manual" to keep the old supervisor-chosen
    # percentage behavior instead — see lot_service.apply_sample.
    sampling_mode: Mapped[SamplingMode] = mapped_column(
        Enum(SamplingMode), default=SamplingMode.iso, nullable=False
    )

    # Whether the customer's QC reviewers may correct a record's data while
    # reviewing it (qc_edit_service). Set by the digitizing entity in the
    # project's settings; the customer sees it read-only. Edits are shown to
    # the customer QC supervisor, who may still fail the field.
    qc_agents_can_edit: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False,
    )

    project: Mapped["Project"] = relationship(back_populates="aql_config")
