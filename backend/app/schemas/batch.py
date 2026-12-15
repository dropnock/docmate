from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DocumentTypeCreate(BaseModel):
    name: str
    json_schema: dict


class DocumentTypeOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    project_id: int
    name: str
    json_schema: dict


class BatchOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    project_id: int
    cabinet_id: int | None = None
    batch_type: str | None = None
    document_type_id: int
    name: str
    status: str
    aql_level_snapshot: float | None
    aql_sample_size: int | None
    indexer_name: str | None = None
    qa_agent_name: str | None = None
    # Open QA tasks nobody has been given: nothing moves them until a
    # supervisor assigns a QA agent (Cabinet Assignment warns on these).
    unassigned_qa_count: int = 0
    record_count: int | None = None
    created_at: datetime
    completed_at: datetime | None = None


class BatchReassignRequest(BaseModel):
    task_type: Literal["indexing", "qa", "qc"]
    agent_id: int


class RecordOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    batch_id: int | None = None
    file_reference: str | None
    original_filename: str | None = None
    indexed_data: dict | None
    current_version: int
    locked_by: int | None
    locked_at: datetime | None = None
    status: str
    indexed_by_id: int | None = None
    indexed_by_name: str | None = None
    qa_by_id: int | None = None
    qa_by_name: str | None = None
    # The record's lot, if any — set by GET /projects/{id}/records.
    lot_id: int | None = None
    lot_name: str | None = None
    # Open flag for a supervisor (flag_service) — set by GET /batches/{id}/records.
    flagged: bool = False
    # Rejected by QA or customer QC, or requeued, at some point — set by
    # GET /records/{id} (record_service.attach_sent_back).
    previously_sent_back: bool = False


class RecordListOut(RecordOut):
    cabinet_id: int | None = None
    source_identifier: str | None = None
    updated_at: datetime | None = None


class RecordListResponse(BaseModel):
    items: list[RecordListOut]
    total: int


class RequeueRecordsRequest(BaseModel):
    record_ids: list[int]
    target: Literal["indexing", "qa"]
    note: str | None = None
    # target="qa": spread the records over this many new batches (at least
    # one per cabinet/document type); omitted, each record gets its own.
    batch_count: int | None = Field(default=None, ge=1)


class MarkQaPassedRequest(BaseModel):
    record_ids: list[int]
    reason: str


class ExportRecordsRequest(BaseModel):
    record_ids: list[int]


class IndexDataRequest(BaseModel):
    indexed_data: dict


class RecordVersionOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    record_id: int
    version_number: int
    indexed_data: dict
    created_by: int
    reason: str


class ReworkDefectField(BaseModel):
    field_key: str
    label: str
    error_type: str | None = None
    error_label: str | None = None
    severity: str | None = None
    note: str | None = None


class ReworkDefectsOut(BaseModel):
    """rework_defects.open_rework_defects: the send-back a record is being
    reworked for."""
    source: Literal["inspection", "customer_qc", "qa", "supervisor"]
    title: str
    at: datetime
    by: str | None = None
    note: str | None = None
    fields: list[ReworkDefectField]


class AuditEventOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    entity_type: str
    entity_id: int
    action: str
    performed_by: int | None
    performed_at: str
    old_value: dict | None
    new_value: dict | None
    metadata_: dict | None
