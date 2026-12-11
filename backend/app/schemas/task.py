from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class AssignTaskRequest(BaseModel):
    record_id: int
    batch_id: int
    task_type: str  # indexing | qa | qc
    agent_id: int


class BulkReassignRequest(BaseModel):
    task_ids: list[int]
    agent_id: int


class TaskOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    record_id: int
    batch_id: int
    task_type: str
    assigned_to: int | None
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    processing_time_seconds: int | None
    active_seconds: int = 0
    sessions: int = 0
    # Only populated by GET /tasks/mine (see that endpoint) — lets the
    # frontend tell an open indexing batch's tasks apart from everything
    # else without a second request. Absent (null) elsewhere, same pattern
    # as BatchOut.indexer_name.
    batch_status: str | None = None
    # Whether the record has an open flag for a supervisor (flag_service) —
    # also only populated by GET /tasks/mine.
    flagged: bool = False


class StartTaskRequest(BaseModel):
    pass


class FieldResultIn(BaseModel):
    field_key: str
    status: Literal["accepted", "defective"]
    note: str | None = None
    # What was wrong with a defective field; the project's agreement turns
    # it into critical / major / minor (defect_class_service.classify).
    error_type: Literal["missing", "typo", "interpretation"] | None = None


class CompleteTaskRequest(BaseModel):
    # Indexing/QA: the record's data. QC: the reviewer's corrected data, on
    # projects that let QC reviewers edit (qc_edit_service); null = unchanged.
    indexed_data: dict | None = None
    # Only meaningful for task_type=qc on a project in AQLConfig.
    # sampling_mode="iso" — see task_service.complete_task. Ignored
    # otherwise (manual mode, or non-QC tasks).
    field_results: list[FieldResultIn] | None = None


class FailTaskRequest(BaseModel):
    reason: str
    field_results: list[FieldResultIn] | None = None
    # QC only: the reviewer's corrected data (see CompleteTaskRequest).
    indexed_data: dict | None = None
