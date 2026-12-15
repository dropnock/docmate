import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditAction, AuditEntityType
from app.models.batch import Batch, BatchStatus, BatchType
from app.models.cabinet import Cabinet
from app.models.record import Record, RecordStatus
from app.models.record_version import RecordVersion, VersionReason
from app.models.task import Task, TaskStatus, TaskType
from app.models.user import User
from app.services import audit_service, task_timing
from app.services.lock_service import release_lock
from app.services.version_service import create_version


async def attach_task_attribution(db: AsyncSession, records: list[Record]) -> None:
    """Sets transient .indexed_by_id/.indexed_by_name/.qa_by_id/.qa_by_name
    attributes on each Record in place — same non-column-attribute pattern
    as batches.py's _attach_assignee_names setting .indexer_name on Batch.

    "Who indexed / who QA'd" = the assignee of the most recently *completed*
    indexing/qa Task for that record — no indexed_by/qa_by column exists on
    Record, and Batch.indexer_name is a per-batch majority-task-count
    heuristic, not per-record attribution.

    Two queries total regardless of len(records) — no N+1.
    """
    record_ids = [r.id for r in records]
    if not record_ids:
        return

    latest = (
        select(
            Task.record_id, Task.task_type,
            func.max(Task.completed_at).label("latest_completed_at"),
        )
        .where(
            Task.record_id.in_(record_ids),
            Task.task_type.in_([TaskType.indexing, TaskType.qa]),
            Task.status == TaskStatus.completed,
        )
        .group_by(Task.record_id, Task.task_type)
        .subquery()
    )
    rows = (await db.execute(
        select(Task.record_id, Task.task_type, Task.assigned_to, User.full_name)
        .join(
            latest,
            (Task.record_id == latest.c.record_id)
            & (Task.task_type == latest.c.task_type)
            & (Task.completed_at == latest.c.latest_completed_at),
        )
        .outerjoin(User, Task.assigned_to == User.id)
    )).all()

    by_record: dict[int, dict[str, tuple[int | None, str | None]]] = {}
    for record_id, task_type, assigned_to, full_name in rows:
        by_record.setdefault(record_id, {})[task_type.value] = (assigned_to, full_name)

    for r in records:
        indexing = by_record.get(r.id, {}).get("indexing", (None, None))
        qa = by_record.get(r.id, {}).get("qa", (None, None))
        r.indexed_by_id, r.indexed_by_name = indexing
        r.qa_by_id, r.qa_by_name = qa


async def attach_lot(db: AsyncSession, records: list[Record]) -> None:
    """Sets transient .lot_id/.lot_name on each Record: the lot it is in, if
    any. One query."""
    from app.models.lot import Lot, LotRecord

    if not records:
        return
    rows = (await db.execute(
        select(LotRecord.record_id, Lot.id, Lot.name)
        .join(Lot, Lot.id == LotRecord.lot_id)
        .where(LotRecord.record_id.in_([r.id for r in records]))
    )).all()
    by_record = {record_id: (lid, name) for record_id, lid, name in rows}
    for r in records:
        r.lot_id, r.lot_name = by_record.get(r.id, (None, None))


# What "sent back" means: rejected by QA or by customer QC (audit events —
# a rejection QA later re-passes unchanged leaves no version), or requeued by
# a supervisor (its version reason). current_version alone can't tell this:
# the first indexing pass already takes a record to version 2.
SENT_BACK_ACTIONS = (AuditAction.qa_failed, AuditAction.qc_rejected)
SENT_BACK_REASONS = (
    VersionReason.rework_after_qa,
    VersionReason.rework_after_customer_rejection,
    VersionReason.supervisor_requeue,
)


async def attach_sent_back(db: AsyncSession, records: list[Record]) -> None:
    """Sets transient .previously_sent_back on each Record in place (two queries)."""
    from app.models.audit_log import AuditLog

    ids = [r.id for r in records]
    if not ids:
        return
    sent_back = set((await db.execute(
        select(AuditLog.entity_id).where(
            AuditLog.entity_type == AuditEntityType.record, AuditLog.entity_id.in_(ids),
            AuditLog.action.in_(SENT_BACK_ACTIONS),
        ).distinct()
    )).scalars())
    sent_back |= set((await db.execute(
        select(RecordVersion.record_id).where(
            RecordVersion.record_id.in_(ids), RecordVersion.reason.in_(SENT_BACK_REASONS),
        ).distinct()
    )).scalars())
    for r in records:
        r.previously_sent_back = r.id in sent_back


async def list_project_records(
    db: AsyncSession,
    *,
    project_id: int,
    statuses: list[RecordStatus] | None,
    filename: str | None,
    limit: int,
    offset: int,
    lot_id: int | None = None,
) -> tuple[list[Record], int]:
    """Project-wide (not batch-scoped) record list. Resolves each record's
    project via Cabinet.project_id first, falling back to Batch.project_id
    (Record.batch_id is nullable) — same precedence
    s3_service.resolve_record_project uses per-record, expressed here as a
    SQL join for bulk-list efficiency.

    filename is a case-insensitive substring match against
    original_filename OR source_identifier (the same fallback the frontend
    table's "Filename" column itself displays) — a plain substring match
    already lets a search like "invoice123" find "invoice123.pdf" with no
    special extension-stripping needed.

    lot_id keeps the records of that lot only (a record is in at most one)."""
    resolved_project_id = func.coalesce(Cabinet.project_id, Batch.project_id)
    base = (
        select(Record)
        .outerjoin(Cabinet, Record.cabinet_id == Cabinet.id)
        .outerjoin(Batch, Record.batch_id == Batch.id)
        .where(resolved_project_id == project_id)
    )
    if statuses:
        base = base.where(Record.status.in_(statuses))
    if filename:
        pattern = f"%{filename}%"
        base = base.where(
            or_(Record.original_filename.ilike(pattern), Record.source_identifier.ilike(pattern))
        )
    if lot_id is not None:
        from app.models.lot import LotRecord

        base = base.where(
            Record.id.in_(select(LotRecord.record_id).where(LotRecord.lot_id == lot_id))
        )

    total = (await db.execute(
        select(func.count()).select_from(base.with_only_columns(Record.id).subquery())
    )).scalar_one()

    page = (await db.execute(
        base.order_by(Record.updated_at.desc(), Record.id.desc()).limit(limit).offset(offset)
    )).scalars().all()

    return list(page), total


# Lot statuses in which the lot's records are the customer's to sample or
# have been judged: nothing of the digitizing entity's may move them.
_LOT_WITH_CUSTOMER = {"released", "qc_in_progress", "awaiting_decision", "passed"}
# A lot the customer failed: only its records still being reworked may be
# requeued (e.g. one QA sent back to an indexer inside its QC Rework batch).
_LOT_IN_REMEDIATION = {"failed", "remediation"}


async def _check_lot_allows_requeue(db: AsyncSession, record: Record) -> None:
    """Refuse a supervisor requeue that would pull a record back out of a
    lot the customer holds, or out of a finished state in a lot the customer
    failed. Requeueing a corrected (qa_passed) or customer-passed (qc_passed)
    record of a failed lot sends it to a new QA batch nobody is looking for,
    and the lot then can't be resubmitted until it comes back. Draft lots are
    unaffected: release already waits for every record to be qa_passed, and
    the outgoing inspection requeues its defective records through here."""
    from app.models.lot import Lot, LotRecord

    lot = (await db.execute(
        select(Lot).join(LotRecord, LotRecord.lot_id == Lot.id).where(LotRecord.record_id == record.id)
    )).scalar_one_or_none()
    if lot is None:
        return
    status = lot.status.value
    if status in _LOT_WITH_CUSTOMER:
        raise HTTPException(
            status_code=409,
            detail=f"Record {record.id} is in lot \"{lot.name}\", which is with the customer "
                   f"({status.replace('_', ' ')}) — recall the lot first if it hasn't been sampled",
        )
    if status in _LOT_IN_REMEDIATION and record.status in (RecordStatus.qa_passed, RecordStatus.qc_passed):
        why = ("the customer passed it" if record.status == RecordStatus.qc_passed
               else "its rework is already back through QA")
        raise HTTPException(
            status_code=409,
            detail=f"Record {record.id} is in failed lot \"{lot.name}\" and {why} — resubmit the lot "
                   "instead; its fresh outgoing inspection checks the records again",
        )


async def requeue_record(
    db: AsyncSession,
    *,
    record_id: int,
    target: Literal["indexing", "qa"],
    supervisor_id: int,
    tenant_id: int,
    note: str | None = None,
) -> Record:
    """Supervisor-initiated rework trigger — not tied to any in-flight Task
    (unlike task_service.fail_task, which fails a task the caller currently
    holds).

    target="indexing" resets the record to RecordStatus.pending and detaches
    it from any batch (batch_id=None) — the same "raw, not yet indexed"
    state a never-before-batched record is in. This deliberately reuses the
    existing unbatched-pending pool cabinet_service.create_indexing_batch
    already serves (surfaced today via the digitizing portal's Cabinet
    Assignment screen: "Allocate pending records to indexers") rather than
    inventing a bespoke rework batch/task — a record set to qa_failed in a
    dedicated one-off batch had no assignment UI anywhere, since the
    existing screens only know how to allocate *unbatched pending* records
    (create_indexing_batch) or assign QA agents to *qa_review* batches
    (assign_qa_agent). No new Task is created here; one gets created later,
    when a supervisor actually allocates the record to an indexer via that
    existing flow. Requires record.cabinet_id (a record with no cabinet can
    never appear in that pool at all — 400 rather than silently orphaning
    it).

    target="qa" mirrors batch_service.auto_advance_to_qa (RecordStatus.
    qa_pending, new pending qa Task) — but since there's no "unbatched
    qa_pending pool" equivalent, this still creates a dedicated 1-record
    rework Batch (same convention fail_task's QC-fail branch uses) so the
    existing "Assign QA Agent" control (for qa_review batches) can find it.
    Requires record.batch_id, to copy document_type_id/cabinet_id from.
    """
    record = await _check_requeue(db, record_id, target)
    return await _apply_requeue(
        db, record=record, target=target, supervisor_id=supervisor_id, tenant_id=tenant_id, note=note,
    )


async def _check_requeue(db: AsyncSession, record_id: int, target: Literal["indexing", "qa"]) -> Record:
    """requeue_record's refusals; changes nothing."""
    record = await db.get(Record, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    await _check_lot_allows_requeue(db, record)
    if target == "indexing" and record.cabinet_id is None:
        raise HTTPException(
            status_code=400,
            detail="Record has no cabinet — cannot re-enter the indexing queue",
        )
    if target == "qa" and record.batch_id is None:
        raise HTTPException(
            status_code=400,
            detail="Record has no associated batch — nothing to copy a rework batch from",
        )
    return record


async def _new_recheck_batch(db: AsyncSession, *, original_batch: Batch, record: Record) -> Batch:
    """An empty qa_review batch shaped like the record's current batch, for
    records sent back for a fresh QA pass."""
    batch = Batch(
        project_id=original_batch.project_id,
        # A QC Rework batch made before rework batches took the record's
        # cabinet has none; Cabinet Assignment only lists a cabinet's batches.
        cabinet_id=original_batch.cabinet_id or record.cabinet_id,
        document_type_id=original_batch.document_type_id,
        name="",
        batch_type=BatchType.indexing,
        status=BatchStatus.qa_review,
    )
    db.add(batch)
    await db.flush()
    return batch


async def _apply_requeue(
    db: AsyncSession,
    *,
    record: Record,
    target: Literal["indexing", "qa"],
    supervisor_id: int,
    tenant_id: int,
    note: str | None,
    rework_batch: Batch | None = None,
) -> Record:
    """Requeues a record _check_requeue passed. For target="qa" the record
    goes into rework_batch, or into a new one-record batch when none is
    given."""
    old_status = record.status

    # Force-unlock unconditionally — same escape hatch as POST
    # /records/{id}/unlock, folded into this transaction. No-op if already
    # unlocked.
    await release_lock(db, record=record, user_id=supervisor_id, tenant_id=tenant_id)

    # Close out any task still open on this record so we never leave two
    # simultaneously-actionable tasks behind, and so calling this twice on
    # the same record is idempotent rather than creating duplicate pending
    # tasks.
    now = datetime.now(timezone.utc)
    open_tasks = (await db.execute(
        select(Task).where(
            Task.record_id == record.id,
            Task.status.in_([TaskStatus.pending, TaskStatus.in_progress]),
        )
    )).scalars().all()
    for t in open_tasks:
        prior = t.status.value
        t.status = TaskStatus.failed
        t.completed_at = now
        task_timing.end_session(t, now)
        await audit_service.write_event(
            db, tenant_id=tenant_id, entity_type=AuditEntityType.task, entity_id=t.id,
            action=AuditAction.status_changed, performed_by=supervisor_id,
            old_value={"status": prior}, new_value={"status": "failed", "reason": "supervisor_requeue"},
        )

    if target == "indexing":
        await create_version(
            db, record=record, reason=VersionReason.supervisor_requeue,
            user_id=supervisor_id, tenant_id=tenant_id,
        )
        record.status = RecordStatus.pending
        record.batch_id = None
        action = AuditAction.requeued_for_indexing
        new_value = {"status": record.status.value}
    else:
        if rework_batch is None:
            original_batch = await db.get(Batch, record.batch_id)
            rework_batch = await _new_recheck_batch(db, original_batch=original_batch, record=record)
            rework_batch.name = f"Supervisor QA Recheck {rework_batch.id} — Record {record.id}"
        record.batch_id = rework_batch.id
        record.status = RecordStatus.qa_pending
        db.add(Task(
            record_id=record.id, batch_id=rework_batch.id, task_type=TaskType.qa,
            assigned_to=None, assigned_by=supervisor_id, status=TaskStatus.pending,
        ))
        action = AuditAction.requeued_for_qa
        new_value = {"status": record.status.value, "batch_id": rework_batch.id}

    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.record, entity_id=record.id,
        action=action, performed_by=supervisor_id,
        old_value={"status": old_status.value},
        new_value=new_value,
        metadata={"note": note} if note else None,
    )
    await db.flush()
    return record


# Records a supervisor may mark qa_passed: waiting for QA, or sent back by
# QA to an indexer. Anything else is either not indexed yet, already past
# QA, or the customer's (qc_*): a customer-rejected record's correction
# goes through QA.
_MARKABLE_QA_PASSED = {RecordStatus.qa_pending, RecordStatus.qa_failed}


async def mark_qa_passed(
    db: AsyncSession,
    *,
    record_id: int,
    supervisor_id: int,
    tenant_id: int,
    reason: str,
) -> Record:
    """The digitizing supervisor passes a record without (another) QA
    review: one waiting for QA (qa_pending) or one QA sent back to an
    indexer (qa_failed). The record's data is kept as it is.

    Refused when the record is in a lot the customer holds (as requeue is),
    is flagged, is being worked on (a task in progress: unlock or wait), or
    misses a required field (the same check a QA pass makes). Its open QA
    task is completed in the supervisor's name and a pending re-index task
    is closed unassigned, so neither counts against an agent's figures. Its
    batch completes when this was the last record waiting."""
    reason = (reason or "").strip()
    if not reason:
        raise HTTPException(status_code=422, detail="A reason is required")
    record, batch, open_tasks = await _check_markable_qa_passed(db, record_id)
    return await _apply_qa_passed(
        db, record=record, batch=batch, open_tasks=open_tasks,
        supervisor_id=supervisor_id, tenant_id=tenant_id, reason=reason,
    )


async def _check_markable_qa_passed(db: AsyncSession, record_id: int) -> tuple:
    """mark_qa_passed's refusals; changes nothing. Returns the record, its
    batch and its open tasks."""
    from app.services import flag_service, required_fields
    from app.models.document_type import DocumentType

    record = await db.get(Record, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    if record.status not in _MARKABLE_QA_PASSED:
        why = {
            RecordStatus.qa_passed: "it has already passed QA",
            RecordStatus.qc_failed: "the customer rejected it — its correction goes through QA; "
                                    "assign a QA agent to its QC Rework batch in Cabinet Assignment",
        }.get(record.status, f"it is {record.status.value.replace('_', ' ')} — only records waiting "
                             "for QA or sent back by QA can be marked QA passed")
        raise HTTPException(status_code=409, detail=f"Record {record.id} can't be marked QA passed: {why}")
    await _check_lot_allows_requeue(db, record)
    batch = await db.get(Batch, record.batch_id) if record.batch_id else None
    if batch is None or batch.status != BatchStatus.qa_review:
        raise HTTPException(
            status_code=409, detail=f"Record {record.id} can't be marked QA passed: its batch isn't in QA review",
        )
    if await flag_service.open_flag(db, record.id) is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Record {record.id} is flagged for a supervisor — resolve or withdraw the flag first",
        )
    open_tasks = (await db.execute(
        select(Task).where(
            Task.record_id == record.id,
            Task.status.in_([TaskStatus.pending, TaskStatus.in_progress]),
        )
    )).scalars().all()
    busy = next((t for t in open_tasks if t.status == TaskStatus.in_progress), None)
    if busy is not None:
        who = await db.get(User, busy.assigned_to) if busy.assigned_to else None
        raise HTTPException(
            status_code=409,
            detail=f"Record {record.id} is being worked on ({busy.task_type.value}"
                   f"{f' by {who.full_name}' if who else ''}) — wait for them, or unlock it first",
        )
    doc_type = await db.get(DocumentType, batch.document_type_id)
    schema = (doc_type.json_schema if doc_type else None) or {}
    missing = required_fields.find_missing_required(schema, record.indexed_data or {})
    if missing:
        labels = [required_fields.describe_path(schema, p) for p in missing]
        raise HTTPException(
            status_code=422,
            detail=f"Record {record.id} can't be marked QA passed: required fields have no value: "
                   + "; ".join(labels),
        )
    return record, batch, open_tasks


async def _apply_qa_passed(
    db: AsyncSession, *, record: Record, batch: Batch, open_tasks: list, supervisor_id: int, tenant_id: int,
    reason: str,
) -> Record:
    from app.services.task_service import _maybe_complete_batch

    old_status = record.status
    await release_lock(db, record=record, user_id=supervisor_id, tenant_id=tenant_id)
    now = datetime.now(timezone.utc)
    closed = []
    for t in open_tasks:
        before = {"status": t.status.value, "assigned_to": t.assigned_to}
        if t.task_type == TaskType.qa:
            t.status = TaskStatus.completed
            t.assigned_to = supervisor_id
        else:
            # The re-index QA asked for, never started: closed, not counted.
            t.status = TaskStatus.failed
            t.assigned_to = None
        t.completed_at = now
        closed.append(t.id)
        await audit_service.write_event(
            db, tenant_id=tenant_id, entity_type=AuditEntityType.task, entity_id=t.id,
            action=AuditAction.status_changed, performed_by=supervisor_id,
            old_value=before,
            new_value={"status": t.status.value, "assigned_to": t.assigned_to, "reason": "supervisor_marked_qa_passed"},
        )

    record.status = RecordStatus.qa_passed
    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.record, entity_id=record.id,
        action=AuditAction.marked_qa_passed, performed_by=supervisor_id,
        old_value={"status": old_status.value},
        new_value={"status": record.status.value},
        metadata={"reason": reason, "batch_id": batch.id, "tasks_closed": closed},
    )
    await db.flush()
    await _maybe_complete_batch(db, batch_id=batch.id, tenant_id=tenant_id)
    await db.flush()
    return record


async def bulk_mark_qa_passed(
    db: AsyncSession,
    *,
    record_ids: list[int],
    supervisor_id: int,
    tenant_id: int,
    reason: str,
) -> list[Record]:
    """mark_qa_passed for each record, all or nothing: every record is
    checked before any is changed."""
    reason = (reason or "").strip()
    if not reason:
        raise HTTPException(status_code=422, detail="A reason is required")
    if not record_ids:
        raise HTTPException(status_code=422, detail="No records given")
    checked = [await _check_markable_qa_passed(db, rid) for rid in dict.fromkeys(record_ids)]
    return [
        await _apply_qa_passed(
            db, record=record, batch=batch, open_tasks=open_tasks,
            supervisor_id=supervisor_id, tenant_id=tenant_id, reason=reason,
        )
        for record, batch, open_tasks in checked
    ]


async def bulk_requeue_records(
    db: AsyncSession,
    *,
    record_ids: list[int],
    target: Literal["indexing", "qa"],
    supervisor_id: int,
    tenant_id: int,
    note: str | None = None,
    batch_count: int | None = None,
) -> list[Record]:
    """Requeues several records (see requeue_record for each target). Every
    record is checked before any is changed, so one refusal leaves them all
    as they were.

    target="qa" with batch_count spreads the records over that many new
    qa_review batches instead of one batch per record. A batch holds one
    cabinet's records of one document type, so records from several get at
    least a batch each: the count is raised to the number of such groups
    (and capped at the number of records), and the batches are shared out
    between the groups by size, each group's records split as evenly as
    possible in id order."""
    ids = list(dict.fromkeys(record_ids))
    records = [await _check_requeue(db, rid, target) for rid in ids]

    if target != "qa" or not batch_count:
        return [
            await _apply_requeue(
                db, record=r, target=target, supervisor_id=supervisor_id, tenant_id=tenant_id, note=note,
            )
            for r in records
        ]
    if batch_count < 1:
        raise HTTPException(status_code=422, detail="Number of batches must be at least 1")

    # Group by what a batch is: project, cabinet, document type.
    groups: dict[tuple, list[tuple[Record, Batch]]] = {}
    for r in records:
        original = await db.get(Batch, r.batch_id)
        key = (original.project_id, original.cabinet_id or r.cabinet_id, original.document_type_id)
        groups.setdefault(key, []).append((r, original))
    sizes = {k: len(v) for k, v in groups.items()}
    total = min(max(batch_count, len(groups)), len(records))
    share = {k: 1 for k in groups}
    for _ in range(total - len(groups)):
        # Next batch to the group with the most records per batch.
        k = max((k for k in groups if share[k] < sizes[k]), key=lambda k: sizes[k] / share[k])
        share[k] += 1

    out: dict[int, Record] = {}
    for key, members in groups.items():
        members.sort(key=lambda m: m[0].id)
        n, parts = len(members), share[key]
        start = 0
        for i in range(parts):
            size = n // parts + (1 if i < n % parts else 0)
            chunk = members[start:start + size]
            start += size
            batch = await _new_recheck_batch(db, original_batch=chunk[0][1], record=chunk[0][0])
            batch.name = (
                f"Supervisor QA Recheck {batch.id} — Record {chunk[0][0].id}" if len(chunk) == 1
                else f"Supervisor QA Recheck {batch.id} — {len(chunk)} records"
            )
            for r, _orig in chunk:
                out[r.id] = await _apply_requeue(
                    db, record=r, target=target, supervisor_id=supervisor_id, tenant_id=tenant_id,
                    note=note, rework_batch=batch,
                )
    return [out[r.id] for r in records]


async def export_records_zip(db: AsyncSession, *, record_ids: list[int]) -> bytes:
    """One JSON file per record, containing that record's current
    indexed_data. Read-only — no version/audit write, since nothing about
    the record changes."""
    records = (await db.execute(select(Record).where(Record.id.in_(record_ids)))).scalars().all()
    found = {r.id for r in records}
    missing = set(record_ids) - found
    if missing:
        raise HTTPException(status_code=404, detail=f"Record(s) not found: {sorted(missing)}")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for r in records:
            payload = {
                "record_id": r.id,
                "source_identifier": r.source_identifier,
                "original_filename": r.original_filename,
                "status": r.status.value,
                "current_version": r.current_version,
                "indexed_data": r.indexed_data or {},
            }
            zf.writestr(f"record_{r.id}.json", json.dumps(payload, indent=2))
    return buf.getvalue()
