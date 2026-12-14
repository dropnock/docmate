import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import check_project_access, get_current_user, require_roles
from app.models.batch import Batch, BatchStatus
from app.models.document_type import DocumentType
from app.models.project import Project
from app.models.record import Record, RecordStatus
from app.models.task import Task, TaskStatus, TaskType
from app.models.user import User
from app.schemas.batch import (
    BatchOut, BatchReassignRequest, DocumentTypeCreate, DocumentTypeOut, RecordListResponse,
    RecordOut,
)
from app.schemas.task import TaskOut
from app.services import batch_service, flag_service, image_service, record_service, s3_service

router = APIRouter(prefix="/api", tags=["batches"])


@router.post("/document-types", response_model=DocumentTypeOut, status_code=201)
async def create_document_type(
    body: DocumentTypeCreate,
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles("admin")),
):
    dt = DocumentType(project_id=project_id, name=body.name, json_schema=body.json_schema)
    db.add(dt)
    await db.flush()
    return dt


@router.get("/projects/{project_id}/document-types", response_model=list[DocumentTypeOut])
async def list_document_types(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    project = await db.get(Project, project_id)
    check_project_access(project, current_user)
    result = await db.execute(
        select(DocumentType).where(DocumentType.project_id == project_id)
    )
    return list(result.scalars().all())


async def _attach_assignee_names(db: AsyncSession, batches: list[Batch]) -> list[Batch]:
    """Batches have no first-class assignee — the indexer (QA agent) is
    whoever holds the most indexing (QA) tasks in the batch. In practice a
    single agent, since create_indexing_batch and assign_qa_agent give every
    task to one agent, but tasks can drift to other agents via reassignment."""
    batch_ids = [b.id for b in batches]
    if not batch_ids:
        return batches

    open_task = Task.status.in_([TaskStatus.pending, TaskStatus.in_progress])
    counts = (await db.execute(
        select(Task.batch_id, Task.task_type, Task.assigned_to, open_task, func.count())
        .where(
            Task.batch_id.in_(batch_ids),
            Task.task_type.in_([TaskType.indexing, TaskType.qa]),
        )
        .group_by(Task.batch_id, Task.task_type, Task.assigned_to, open_task)
    )).all()
    # A batch sent back for another QA round (batch_service.send_back_to_qa)
    # has finished QA tasks from the first round and open ones for this one:
    # while any are open, the QA agent is whoever holds the open ones (or
    # nobody yet), not the first round's reviewer.
    open_qa = {b for b, t, _, is_open, _ in counts if t == TaskType.qa and is_open}
    unassigned_qa: dict[int, int] = {}
    for batch_id, task_type, assigned_to, is_open, count in counts:
        if task_type == TaskType.qa and is_open and assigned_to is None:
            unassigned_qa[batch_id] = unassigned_qa.get(batch_id, 0) + count
    per_agent: dict[tuple[int, TaskType, int], int] = {}
    for batch_id, task_type, assigned_to, is_open, count in counts:
        if assigned_to is None:
            continue
        if task_type == TaskType.qa and batch_id in open_qa and not is_open:
            continue
        key = (batch_id, task_type, assigned_to)
        per_agent[key] = per_agent.get(key, 0) + count
    agent_by_key: dict[tuple[int, TaskType], int] = {}
    best_count: dict[tuple[int, TaskType], int] = {}
    for (batch_id, task_type, assigned_to), count in per_agent.items():
        key = (batch_id, task_type)
        if count > best_count.get(key, 0):
            best_count[key] = count
            agent_by_key[key] = assigned_to

    user_ids = set(agent_by_key.values())
    names: dict[int, str] = {}
    if user_ids:
        users_result = await db.execute(select(User).where(User.id.in_(user_ids)))
        names = {u.id: u.full_name for u in users_result.scalars().all()}

    for b in batches:
        b.indexer_name = names.get(agent_by_key.get((b.id, TaskType.indexing)))
        b.qa_agent_name = names.get(agent_by_key.get((b.id, TaskType.qa)))
        b.unassigned_qa_count = unassigned_qa.get(b.id, 0)
    return batches


async def _attach_record_counts(db: AsyncSession, batches: list[Batch]) -> list[Batch]:
    batch_ids = [b.id for b in batches]
    if not batch_ids:
        return batches

    counts = await db.execute(
        select(Record.batch_id, func.count())
        .where(Record.batch_id.in_(batch_ids))
        .group_by(Record.batch_id)
    )
    count_by_batch = dict(counts.all())
    for b in batches:
        b.record_count = count_by_batch.get(b.id, 0)
    return batches


@router.get("/projects/{project_id}/batches", response_model=list[BatchOut])
async def list_batches(
    project_id: int,
    status: BatchStatus | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    project = await db.get(Project, project_id)
    check_project_access(project, current_user)
    query = select(Batch).where(Batch.project_id == project_id)
    if status is not None:
        query = query.where(Batch.status == status)
    # Filtered on created_at (when the batch was created/began indexing), not
    # completed_at — most batches sit in an in-progress status for a while,
    # and completed_at is NULL until they reach a terminal status, which
    # would silently exclude every still-active batch from any date range.
    if date_from is not None:
        query = query.where(Batch.created_at >= date_from)
    if date_to is not None:
        query = query.where(Batch.created_at <= date_to)
    result = await db.execute(query)
    batches = list(result.scalars().all())
    batches = await _attach_assignee_names(db, batches)
    return await _attach_record_counts(db, batches)


@router.get("/projects/{project_id}/records", response_model=RecordListResponse)
async def list_records_for_project(
    project_id: int,
    status: list[RecordStatus] | None = Query(None),
    filename: str | None = Query(None),
    lot_id: int | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles("de_supervisor", "admin")),
):
    """Project-wide, status-filterable record list for supervisor review —
    unlike list_batches/get_batch_records above, this isn't scoped to a
    single batch. See record_service.list_project_records for the
    cabinet-then-batch project resolution and the filename search
    semantics."""
    project = await db.get(Project, project_id)
    check_project_access(project, current_user)
    records, total = await record_service.list_project_records(
        db, project_id=project_id, statuses=status, filename=filename, limit=limit, offset=offset,
        lot_id=lot_id,
    )
    await record_service.attach_task_attribution(db, records)
    await record_service.attach_lot(db, records)
    return {"items": records, "total": total}


@router.post("/batches/{batch_id}/reassign", response_model=list[TaskOut])
async def reassign_batch(
    batch_id: int,
    body: BatchReassignRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles("de_supervisor", "customer_supervisor", "admin")),
):
    batch = await db.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    project = await db.get(Project, batch.project_id)
    check_project_access(project, current_user)
    # Customer QC work is the customer supervisor's to move; indexing and QA
    # work the digitizing supervisor's.
    role = getattr(current_user.role, "value", current_user.role)
    if role != "admin" and (body.task_type == "qc") != (role == "customer_supervisor"):
        raise HTTPException(status_code=403, detail=f"{role} cannot reassign {body.task_type} tasks")
    return await batch_service.reassign_batch(
        db,
        batch_id=batch_id,
        task_type=TaskType(body.task_type),
        new_agent_id=body.agent_id,
        supervisor_id=current_user.id,
        tenant_id=current_user._tenant_id,
    )


@router.get("/batches/{batch_id}", response_model=BatchOut)
async def get_batch(
    batch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    batch = await db.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    project = await db.get(Project, batch.project_id)
    check_project_access(project, current_user)
    return batch


@router.get("/batches/{batch_id}/records", response_model=list[RecordOut])
async def list_records(
    batch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    batch = await db.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    project = await db.get(Project, batch.project_id)
    check_project_access(project, current_user)
    result = await db.execute(select(Record).where(Record.batch_id == batch_id))
    records = list(result.scalars().all())
    flagged = await flag_service.flagged_record_ids(db, [r.id for r in records])
    for record in records:
        record.flagged = record.id in flagged
    return records


@router.post("/batches/{batch_id}/complete-indexing", response_model=BatchOut)
async def complete_indexing_batch(
    batch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """The indexer's explicit "Complete Batch" action from My Tasks — see
    batch_service.complete_indexing_batch for the completeness check and why
    this is no longer automatic."""
    batch = await db.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    project = await db.get(Project, batch.project_id)
    check_project_access(project, current_user)
    return await batch_service.complete_indexing_batch(
        db, batch_id=batch_id, user_id=current_user.id, tenant_id=current_user._tenant_id,
    )


@router.post("/batches/{batch_id}/submit-qc", response_model=BatchOut)
async def submit_qc_batch(
    batch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles("customer_qc_agent", "customer_supervisor", "admin")),
):
    """The customer QC reviewer's "Submit batch" once every record is
    reviewed — see lot_service.submit_qc_batch."""
    from app.services import lot_service

    batch = await db.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    project = await db.get(Project, batch.project_id)
    check_project_access(project, current_user)
    return await lot_service.submit_qc_batch(
        db, batch=batch, user=current_user, tenant_id=current_user._tenant_id,
    )


@router.get("/document-types/{doc_type_id}", response_model=DocumentTypeOut)
async def get_document_type(
    doc_type_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    dt = await db.get(DocumentType, doc_type_id)
    if not dt:
        raise HTTPException(status_code=404, detail="Document type not found")
    project = await db.get(Project, dt.project_id)
    check_project_access(project, current_user)
    return dt


@router.patch("/document-types/{doc_type_id}", response_model=DocumentTypeOut)
async def update_document_type(
    doc_type_id: int,
    body: DocumentTypeCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles("admin")),
):
    dt = await db.get(DocumentType, doc_type_id)
    if not dt:
        raise HTTPException(status_code=404, detail="Document type not found")
    dt.name = body.name
    dt.json_schema = body.json_schema
    return dt


async def _resolve_record_bucket(
    record_id: int, db: AsyncSession, current_user
) -> tuple[Record, str]:
    record = await db.get(Record, record_id)
    if not record or not record.file_reference:
        raise HTTPException(status_code=404, detail="Record or file not found")

    project = await s3_service.resolve_record_project(record, db)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    check_project_access(project, current_user)
    if not project.s3_bucket_name:
        raise HTTPException(status_code=503, detail="S3 bucket not ready")
    s3_service.ensure_record_image_belongs(record, project)

    return record, project.s3_bucket_name


@router.get("/records/{record_id}/view-url")
async def get_view_url(
    record_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    record, bucket = await _resolve_record_bucket(record_id, db, current_user)
    content_type = await s3_service.resolve_content_type(bucket, record.file_reference)
    url = await s3_service.get_presigned_view_url(bucket, record.file_reference, content_type=content_type)
    return {"view_url": url, "content_type": content_type}


@router.get("/records/{record_id}/image")
async def get_record_image(
    record_id: int,
    page: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Streams the record's image/PDF bytes through the backend on the same
    origin as the rest of the API, instead of the client fetching a
    presigned URL from a separate S3/MinIO origin (see get_view_url above,
    kept for callers that still want a direct-to-S3 URL). This is what
    AgentWorkspace/QCWorkspace use for in-line viewing, since a background
    image/tile fetch to an untrusted second origin fails with no
    user-actionable prompt — see s3_service.stream_object.

    TIFF originals are converted to a single multi-page PDF at upload time
    (see cabinet_service._convert_tiff_if_needed) so the browser's own PDF
    viewer handles pagination/zoom natively — `record.file_reference` is
    repointed at the derived PDF once that happens, and this endpoint just
    streams whatever it currently points to. The self-heal branch below only
    fires for a record that reaches this endpoint still pointing at a TIFF
    (pre-existing data the backfill script hasn't reached yet, or a failed
    upload-time conversion) — it converts once and persists the result so
    every subsequent view is a plain passthrough. `page` is a no-op for PDFs
    (kept for backward-compatible callers; the PDF viewer paginates itself)."""
    record, bucket = await _resolve_record_bucket(record_id, db, current_user)
    content_type = await s3_service.resolve_content_type(bucket, record.file_reference)
    if content_type == "image/tiff":
        data = await s3_service.get_object_bytes(bucket, record.file_reference)
        pdf_bytes = await asyncio.to_thread(image_service.tiff_to_pdf, data)
        key = s3_service.derived_pdf_key(record.file_reference)
        await s3_service.put_object_bytes(bucket, key, pdf_bytes, "application/pdf")
        record.file_reference = key
        await db.commit()
        content_type = "application/pdf"
    return StreamingResponse(
        s3_service.stream_object(bucket, record.file_reference),
        media_type=content_type,
    )
