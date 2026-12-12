from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.aql import SamplingMode
from app.models.audit_log import AuditAction, AuditEntityType
from app.models.batch import Batch, BatchStatus, BatchType
from app.models.document_type import DocumentType
from app.models.qc_field_result import QcFieldResult, QcFieldStatus
from app.models.record import Record, RecordStatus
from app.models.task import Task, TaskStatus, TaskType
from app.schemas.task import FieldResultIn
from app.services import (
    aql_service, audit_service, hold_service, required_fields, staff_assignment_service, task_timing,
)
from app.services import qc_edit_service, review_fields
from app.services.lock_service import acquire_lock, release_lock


async def assign_task(
    db: AsyncSession,
    *,
    record_id: int,
    batch_id: int,
    task_type: TaskType,
    agent_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> Task:
    batch = await db.get(Batch, batch_id)
    await staff_assignment_service.require_shift_role_for_task_type(
        db, user_id=agent_id, project_id=batch.project_id, task_type=task_type,
    )
    await hold_service.require_not_held(db, [record_id])
    task = Task(
        record_id=record_id,
        batch_id=batch_id,
        task_type=task_type,
        assigned_to=agent_id,
        assigned_by=supervisor_id,
        status=TaskStatus.pending,
    )
    db.add(task)
    await db.flush()

    await audit_service.write_event(
        db,
        tenant_id=tenant_id,
        entity_type=AuditEntityType.task,
        entity_id=task.id,
        action=AuditAction.assigned,
        performed_by=supervisor_id,
        new_value={"agent_id": agent_id, "task_type": task_type.value},
        metadata={"batch_id": batch_id, "record_id": record_id},
    )
    return task


async def start_task(
    db: AsyncSession,
    *,
    task_id: int,
    user_id: int,
    tenant_id: int,
) -> Task:
    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.assigned_to != user_id:
        raise HTTPException(status_code=403, detail="Not your task")
    old_status = task.status
    if task.status in (TaskStatus.completed, TaskStatus.failed):
        # Reopening finished work is only for an indexer correcting their own
        # record while its batch is still in indexing (My Tasks' Review /
        # Correct and Previous record) — once the batch has moved on, QA or
        # QC may be working the record and reopening would pull it back.
        # The same goes for a customer QC reviewer going back to a record in
        # a QC batch they haven't submitted yet (lot_service.submit_qc_batch).
        batch = await db.get(Batch, task.batch_id)
        reopenable = (
            task.task_type == TaskType.indexing and task.status == TaskStatus.completed
            and batch is not None and batch.status == BatchStatus.indexing
        ) or await qc_task_reopenable(db, task=task, batch=batch)
        if not reopenable:
            raise HTTPException(
                status_code=409,
                detail="This task is finished and its batch has moved on, so it can't be reopened",
            )

    record = await db.get(Record, task.record_id)
    await acquire_lock(db, record=record, user_id=user_id, tenant_id=tenant_id)

    # Only mark the record as "indexing" for actual indexing tasks.
    # QA and QC tasks leave the record in its current qa_pending / qc_pending state
    # so the status accurately reflects the workflow phase.
    if task.task_type == TaskType.indexing:
        record.status = RecordStatus.indexing
    task_timing.begin_session(task, datetime.now(timezone.utc))
    task.status = TaskStatus.in_progress
    await audit_service.write_event(
        db,
        tenant_id=tenant_id,
        entity_type=AuditEntityType.task,
        entity_id=task.id,
        action=AuditAction.status_changed,
        performed_by=user_id,
        old_value={"status": old_status.value},
        new_value={"status": "in_progress"},
    )
    return task


async def qc_task_reopenable(db: AsyncSession, *, task: Task, batch: Batch | None) -> bool:
    """A finished QC task can be reviewed again while its QC batch is still
    open (not yet submitted) and its record is in a sampled lot that is
    still in QC. Records outside a lot go back for rework the moment they
    are rejected (fail_task), so those can't be reopened."""
    if task.task_type != TaskType.qc or task.status not in (TaskStatus.completed, TaskStatus.failed):
        return False
    if batch is None or batch.batch_type != BatchType.qc or batch.status != BatchStatus.indexing:
        return False
    lr = await _find_sampled_lot_record(db, record_id=task.record_id)
    if lr is None:
        return False
    from app.models.lot import Lot, LotStatus
    lot = await db.get(Lot, lr.lot_id)
    return lot is not None and lot.status == LotStatus.qc_in_progress


async def heartbeat_task(db: AsyncSession, *, task_id: int, user_id: int, opened: bool = False) -> Task:
    """The agent is still working on the task: count the time since the last
    beat (services/task_timing.py)."""
    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.assigned_to != user_id:
        raise HTTPException(status_code=403, detail="Not your task")
    if task.status != TaskStatus.in_progress:
        raise HTTPException(status_code=409, detail="Task is not in progress")
    task_timing.heartbeat(task, datetime.now(timezone.utc), opened=opened)
    return task


async def _check_required_fields(db: AsyncSession, *, task: Task, indexed_data: dict) -> None:
    """422 when a field the document type marks required has no value — the
    same rules the form enforces (see required_fields). Every indexing/QA
    completion goes through here. Save Progress (PATCH /records/{id}/draft)
    still accepts partial data; the form warns which required fields are
    still empty, and the record can't complete until they're filled."""
    batch = await db.get(Batch, task.batch_id)
    doc_type = await db.get(DocumentType, batch.document_type_id) if batch else None
    schema = (doc_type.json_schema if doc_type else None) or {}
    missing = required_fields.find_missing_required(schema, indexed_data)
    if missing:
        labels = [required_fields.describe_path(schema, p) for p in missing]
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Required fields have no value: " + "; ".join(labels),
                "missing": [".".join(str(s) for s in p) for p in missing],
            },
        )


async def _check_not_flagged(db: AsyncSession, record: Record) -> None:
    """A QA reviewer can't pass (or send back) a record they've flagged for
    a supervisor: it waits in QA until the flag is resolved or withdrawn,
    as a flagged record holds an indexing batch back from Complete Batch
    (flag_service). Its QA batch can't complete meanwhile, and it can't be
    put in a lot, which only takes qa_passed records."""
    from app.services import flag_service

    if await flag_service.open_flag(db, record.id) is not None:
        raise HTTPException(
            status_code=409,
            detail="This record is flagged for a supervisor — it can be submitted once the flag is "
                   "resolved or removed",
        )


async def complete_task(
    db: AsyncSession,
    *,
    task_id: int,
    user_id: int,
    tenant_id: int,
    indexed_data: dict | None = None,
    field_results: list[FieldResultIn] | None = None,
) -> Task:
    from app.models.record_version import VersionReason
    from app.services.version_service import create_version

    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.assigned_to != user_id:
        raise HTTPException(status_code=403, detail="Not your task")

    record = await db.get(Record, task.record_id)
    status_before_completion = record.status

    if task.task_type == TaskType.qa:
        await _check_not_flagged(db, record)

    if task.task_type in (TaskType.indexing, TaskType.qa):
        # Before anything is mutated, so a 422 leaves the task untouched.
        # With no indexed_data in the request the record completes on what
        # it already holds (e.g. a partial Save Progress draft) — check that.
        await _check_required_fields(
            db, task=task,
            indexed_data=indexed_data if indexed_data is not None else (record.indexed_data or {}),
        )

    # Persist indexed data and version it for indexing and QA submissions
    if indexed_data is not None and task.task_type in (TaskType.indexing, TaskType.qa):
        record.indexed_data = indexed_data
        # qa_failed → this is the reworked resubmission a QA rejection sent
        # back (fail_task creates the follow-up indexing task). Still on
        # v1 → the original indexing pass. Anything else reaching here is
        # the indexer reopening their own already-submitted record — from
        # My Tasks, before the batch is completed — to fix a mistake,
        # which isn't "rework" in the QA-rejection sense.
        if status_before_completion == RecordStatus.qa_failed:
            reason = VersionReason.rework_after_qa
        # qc_failed → QA correcting a record customer QC rejected (fail_task
        # routes it to a QC Rework batch with a fresh QA task).
        elif status_before_completion == RecordStatus.qc_failed:
            reason = VersionReason.rework_after_customer_rejection
        elif record.current_version == 1:
            reason = VersionReason.initial_indexing
        else:
            reason = VersionReason.correction
        await create_version(db, record=record, reason=reason, user_id=user_id, tenant_id=tenant_id)
        await audit_service.write_event(
            db,
            tenant_id=tenant_id,
            entity_type=AuditEntityType.record,
            entity_id=record.id,
            action=(
                AuditAction.indexing_submitted
                if task.task_type == TaskType.indexing
                else AuditAction.qa_passed
            ),
            performed_by=user_id,
        )
    elif task.task_type == TaskType.qc:
        # A QC reviewer's corrections to the data, on projects that allow
        # them (qc_edit_service) — before the marks, whose fields follow the
        # record's data.
        if indexed_data is not None:
            await qc_edit_service.apply_edits(
                db, task=task, record=record, indexed_data=indexed_data, user_id=user_id, tenant_id=tenant_id,
            )
        # No-ops on manual-mode/no-config projects; on ISO-mode projects,
        # requires every field marked and none defective (a defective mark
        # here means the caller should have called fail_task instead — see
        # its own require_defective=True call below).
        await _persist_qc_field_results(
            db, task=task, record=record, tenant_id=tenant_id,
            field_results=field_results, require_defective=False,
        )
        await audit_service.write_event(
            db, tenant_id=tenant_id, entity_type=AuditEntityType.record, entity_id=record.id,
            action=AuditAction.qc_passed, performed_by=user_id,
        )

    await release_lock(db, record=record, user_id=user_id, tenant_id=tenant_id)

    _COMPLETE_STATUS: dict[TaskType, RecordStatus] = {
        TaskType.indexing: RecordStatus.indexed,
        TaskType.qa: RecordStatus.qa_passed,
        TaskType.qc: RecordStatus.qc_passed,
    }
    record.status = _COMPLETE_STATUS.get(task.task_type, RecordStatus.indexed)
    now = datetime.now(timezone.utc)
    task.status = TaskStatus.completed
    task.completed_at = now
    task_timing.end_session(task, now)

    await audit_service.write_event(
        db,
        tenant_id=tenant_id,
        entity_type=AuditEntityType.task,
        entity_id=task.id,
        action=AuditAction.status_changed,
        performed_by=user_id,
        old_value={"status": "in_progress"},
        new_value={"status": "completed"},
    )

    # Indexing no longer auto-advances the batch to QA the moment the last
    # record is indexed/skipped — the indexer stays in the batch (My Tasks
    # keeps every record visible and reopenable for correction) until they
    # explicitly press Complete Batch (see batch_service.complete_indexing_batch).
    # QA and QC are unchanged: still auto-advance on their own last task.
    await db.flush()
    if task.task_type == TaskType.qa:
        await _maybe_complete_batch(db, batch_id=task.batch_id, tenant_id=tenant_id)
    elif task.task_type == TaskType.qc:
        await _maybe_finalise_lot(db, record=record, tenant_id=tenant_id)

    return task


async def _maybe_complete_batch(db: AsyncSession, *, batch_id: int, tenant_id: int) -> None:
    from app.models.record import SKIPPED_RECORD_STATUSES
    # auto_advance_to_qa (batch_service.py) skips these records when
    # creating QA tasks, so they never reach qa_passed — treat them as
    # terminal here too.
    non_passed = (await db.execute(
        select(Record).where(
            Record.batch_id == batch_id,
            Record.status.notin_([RecordStatus.qa_passed, *SKIPPED_RECORD_STATUSES]),
        )
    )).scalars().all()
    if not non_passed:
        from app.services.batch_service import mark_complete
        await mark_complete(db, batch_id=batch_id, tenant_id=tenant_id)


async def _find_sampled_lot_record(db: AsyncSession, *, record_id: int):
    from app.models.lot import LotRecord
    return (await db.execute(
        select(LotRecord).where(LotRecord.record_id == record_id, LotRecord.is_sampled == True)  # noqa: E712
    )).scalar_one_or_none()


async def _maybe_finalise_lot(db: AsyncSession, *, record: Record, tenant_id: int) -> None:
    lr = await _find_sampled_lot_record(db, record_id=record.id)
    if lr:
        from app.services.lot_service import calculate_accuracy
        await calculate_accuracy(db, lot_id=lr.lot_id, tenant_id=tenant_id)


async def _persist_qc_field_results(
    db: AsyncSession,
    *,
    task: Task,
    record: Record,
    tenant_id: int,
    field_results: list[FieldResultIn] | None,
    require_defective: bool,
) -> None:
    """Validates and stores per-field QC marks for a QC task, used by both
    complete_task and fail_task. No-ops entirely — field_results is ignored,
    nothing is persisted — unless the task's project is in AQLConfig.
    sampling_mode="iso"; manual-mode/no-config projects are unaffected
    regardless of what the client sends, same tolerance the app already
    applies to indexed_data elsewhere.

    require_defective pins which of the two QC endpoints is allowed to
    receive which shape: complete_task passes False (a defective mark here
    means the client should have called fail_task instead — see design
    decision #2 in the ISO field-marking plan: all rework-routing logic
    stays in fail_task, complete_task never creates a rework batch).
    fail_task passes True (calling fail_task with nothing marked defective
    is equally a client error).
    """
    batch = await db.get(Batch, task.batch_id)
    config = await aql_service.get_config(db, batch.project_id)
    if config is None or config.sampling_mode != SamplingMode.iso:
        return

    doc_type = await db.get(DocumentType, batch.document_type_id)
    # The fields to mark follow the schema and this record's data: one per
    # plain field, one per part of each list entry (review_fields).
    critical_by_key = {
        f["key"]: f["is_critical"] for f in review_fields.review_fields(doc_type.json_schema, record.indexed_data)
    }
    schema_fields = set(critical_by_key)
    field_results = field_results or []
    submitted_fields = {fr.field_key for fr in field_results}
    if submitted_fields != schema_fields or len(submitted_fields) != len(field_results):
        missing = sorted(schema_fields - submitted_fields)
        extra = sorted(submitted_fields - schema_fields)
        raise HTTPException(
            status_code=422,
            detail=f"field_results must cover each of the record's fields once — missing {missing}, unexpected {extra}",
        )

    if not field_results:
        # Document type has no top-level schema properties to review (e.g.
        # a schema with no "properties" key) — nothing to validate, nothing
        # to persist, no lot association needed.
        return

    any_defective = any(fr.status == "defective" for fr in field_results)
    if require_defective and not any_defective:
        raise HTTPException(status_code=422, detail="No field marked defective — use complete_task instead")
    if not require_defective and any_defective:
        raise HTTPException(status_code=422, detail="A field is marked defective — use fail_task instead")

    lot_record = await _find_sampled_lot_record(db, record_id=record.id)
    if lot_record is None:
        raise HTTPException(status_code=409, detail="Record is not part of a sampled lot")

    from app.models.lot import Lot
    lot = await db.get(Lot, lot_record.lot_id)
    from app.services import defect_class_service
    if lot.class_plan:
        unclassed = [fr.field_key for fr in field_results if fr.status == "defective" and not fr.error_type]
        if unclassed:
            raise HTTPException(
                status_code=422,
                detail=f"Say what is wrong with each defective field (missing, typo or interpretation): {unclassed}",
            )
    # A record reviewed again (reopened before its QC batch was submitted):
    # the new marks replace the earlier ones.
    await db.execute(delete(QcFieldResult).where(QcFieldResult.task_id == task.id))
    error_classes = await defect_class_service.project_error_classes(db, lot.project_id)
    for fr in field_results:
        is_critical = critical_by_key[fr.field_key]
        error_type, severity = defect_class_service.mark_class(
            fr, is_identifier=is_critical, error_classes=error_classes,
        )
        db.add(QcFieldResult(
            task_id=task.id, record_id=record.id, lot_id=lot_record.lot_id, tenant_id=tenant_id,
            field_key=fr.field_key, status=QcFieldStatus(fr.status), is_critical=is_critical, note=fr.note,
            qc_round=lot.qc_round, error_type=error_type, severity=severity,
        ))
    await db.flush()


async def reassign_task(
    db: AsyncSession,
    *,
    task_id: int,
    new_agent_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> Task:
    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    # Moving a finished task would reopen work someone already did.
    if task.status not in (TaskStatus.pending, TaskStatus.in_progress):
        raise HTTPException(status_code=409, detail=f"Task is {task.status.value} — only open tasks can be reassigned")

    batch = await db.get(Batch, task.batch_id)
    await staff_assignment_service.require_shift_role_for_task_type(
        db, user_id=new_agent_id, project_id=batch.project_id, task_type=task.task_type,
    )
    if task.task_type == TaskType.qc:
        # Customer QC work stays with the project's own customer: its QC
        # agents and supervisors (the same set it can be assigned to).
        from app.services import lot_service
        await lot_service.require_qc_assignees(
            db, project_id=batch.project_id, user_ids=[new_agent_id], tenant_id=tenant_id,
        )

    old_agent = task.assigned_to
    record = await db.get(Record, task.record_id)

    # Release lock if held by old agent
    if record.locked_by == old_agent:
        await release_lock(db, record=record, user_id=old_agent or supervisor_id, tenant_id=tenant_id)

    task.assigned_to = new_agent_id
    task.assigned_by = supervisor_id
    task.status = TaskStatus.pending
    task_timing.reset(task)

    await audit_service.write_event(
        db,
        tenant_id=tenant_id,
        entity_type=AuditEntityType.task,
        entity_id=task.id,
        action=AuditAction.reassigned,
        performed_by=supervisor_id,
        old_value={"agent_id": old_agent},
        new_value={"agent_id": new_agent_id},
    )
    return task


async def bulk_reassign(
    db: AsyncSession,
    *,
    task_ids: list[int],
    new_agent_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> list[Task]:
    return [
        await reassign_task(
            db,
            task_id=tid,
            new_agent_id=new_agent_id,
            supervisor_id=supervisor_id,
            tenant_id=tenant_id,
        )
        for tid in task_ids
    ]


async def fail_task(
    db: AsyncSession,
    *,
    task_id: int,
    user_id: int,
    reason: str,
    tenant_id: int,
    field_results: list[FieldResultIn] | None = None,
    indexed_data: dict | None = None,
) -> Task:
    """Fail a QA or QC task. QA fail re-queues the record for rework; QC fail logs and checks lot."""
    from app.models.record_version import VersionReason
    from app.services.version_service import create_version

    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.assigned_to != user_id:
        raise HTTPException(status_code=403, detail="Not your task")
    if task.status != TaskStatus.in_progress:
        raise HTTPException(status_code=409, detail="Task is not in progress")

    record = await db.get(Record, task.record_id)

    if task.task_type == TaskType.qa:
        await _check_not_flagged(db, record)

    if task.task_type == TaskType.qc:
        # The reviewer's corrections first (qc_edit_service): the fields to
        # mark follow the record's data. A 4xx from either rolls the whole
        # request back.
        if indexed_data is not None:
            await qc_edit_service.apply_edits(
                db, task=task, record=record, indexed_data=indexed_data, user_id=user_id, tenant_id=tenant_id,
            )
        await _persist_qc_field_results(
            db, task=task, record=record, tenant_id=tenant_id,
            field_results=field_results, require_defective=True,
        )

    await release_lock(db, record=record, user_id=user_id, tenant_id=tenant_id)

    now = datetime.now(timezone.utc)
    task.status = TaskStatus.failed
    task.completed_at = now
    task_timing.end_session(task, now)

    if task.task_type == TaskType.qa:
        record.status = RecordStatus.qa_failed
        # Snapshot current data as a version so rework history is preserved
        await create_version(
            db, record=record, reason=VersionReason.rework_after_qa,
            user_id=user_id, tenant_id=tenant_id,
        )
        # Create a new indexing task to send back for rework
        db.add(Task(
            record_id=record.id,
            batch_id=task.batch_id,
            task_type=TaskType.indexing,
            assigned_to=None,
            assigned_by=user_id,
            status=TaskStatus.pending,
        ))
        await audit_service.write_event(
            db, tenant_id=tenant_id, entity_type=AuditEntityType.record, entity_id=record.id,
            action=AuditAction.qa_failed, performed_by=user_id, metadata={"reason": reason},
        )

    elif task.task_type == TaskType.qc:
        record.status = RecordStatus.qc_failed
        await audit_service.write_event(
            db, tenant_id=tenant_id, entity_type=AuditEntityType.record, entity_id=record.id,
            action=AuditAction.qc_rejected, performed_by=user_id, metadata={"reason": reason},
        )

        # A sampled lot's rejections wait for the customer QC supervisor's
        # decision (lot_service.decide_lot calls route_to_rework): they may
        # dismiss the rejection first. A QC task outside any lot goes
        # straight back.
        await db.flush()
        if await _find_sampled_lot_record(db, record_id=record.id) is None:
            await route_to_rework(db, record=record, qc_task=task, user_id=user_id)
        else:
            await _maybe_finalise_lot(db, record=record, tenant_id=tenant_id)

    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.task, entity_id=task.id,
        action=AuditAction.status_changed, performed_by=user_id,
        old_value={"status": "in_progress"}, new_value={"status": "failed", "reason": reason},
    )
    return task


async def route_to_rework(db: AsyncSession, *, record: Record, qc_task: Task | None, user_id: int) -> Batch | None:
    """Send a record customer QC rejected back through QA for remediation.
    Called by lot_service.decide_lot once the customer QC supervisor has
    confirmed the lot. The original batch has typically completed long
    before, and assign_qa_agent only ever looks at unassigned QA tasks in a
    batch whose status is qa_review — so a fresh small batch is created
    (same convention as create_indexing_batch: new assignable work gets its
    own batch) to make this record immediately assignable to a QA agent."""
    batch_id = qc_task.batch_id if qc_task else record.batch_id
    original_batch = await db.get(Batch, batch_id) if batch_id else None
    if original_batch is None:
        return None  # no batch to take the project/cabinet/document type from
    rework_batch = Batch(
        project_id=original_batch.project_id,
        # The customer's QC batch has no cabinet; without one the rework
        # batch never shows in Cabinet Assignment, where QA is assigned.
        cabinet_id=original_batch.cabinet_id or record.cabinet_id,
        document_type_id=original_batch.document_type_id,
        name="",
        batch_type=BatchType.indexing,
        status=BatchStatus.qa_review,
    )
    db.add(rework_batch)
    await db.flush()
    rework_batch.name = f"QC Rework {rework_batch.id} — Record {record.id}"
    record.batch_id = rework_batch.id
    db.add(Task(
        record_id=record.id,
        batch_id=rework_batch.id,
        task_type=TaskType.qa,
        assigned_to=None,
        assigned_by=user_id,
        status=TaskStatus.pending,
    ))
    await db.flush()
    return rework_batch


SKIPPABLE_STATUSES = (
    RecordStatus.withdrawn,
    RecordStatus.ineligible,
    RecordStatus.excluded,
    RecordStatus.lapsed,
    RecordStatus.illegible,
)


async def skip_task(
    db: AsyncSession,
    *,
    task_id: int,
    user_id: int,
    status: RecordStatus,
    tenant_id: int,
) -> Task:
    """An indexer's third option alongside Save Progress / Done for a record
    that can't be indexed at all (blank page, wrong document, unreadable
    scan, etc). Skips the schema form entirely — there's no data to submit —
    and marks the record withdrawn, ineligible, excluded, lapsed, or
    illegible (the indexer's choice) rather than indexed, a terminal state that
    _maybe_complete_batch and batch_service's auto_advance_to_qa /
    complete_indexing_batch all treat as "done" without routing it through
    QA/QC. Calling this again on an already-skipped or already-indexed
    record (reopened from My Tasks before the batch is completed) just
    re-sets the terminal status — no version is created either way, since
    skip never touches indexed_data."""
    if status not in SKIPPABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"status must be one of {[s.value for s in SKIPPABLE_STATUSES]}",
        )

    task = await db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.assigned_to != user_id:
        raise HTTPException(status_code=403, detail="Not your task")
    if task.task_type != TaskType.indexing:
        raise HTTPException(status_code=400, detail="Only indexing tasks can be skipped")

    record = await db.get(Record, task.record_id)
    await release_lock(db, record=record, user_id=user_id, tenant_id=tenant_id)
    record.status = status

    now = datetime.now(timezone.utc)
    task.status = TaskStatus.completed
    task.completed_at = now
    task_timing.end_session(task, now)

    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.record, entity_id=record.id,
        action=AuditAction.disqualified, performed_by=user_id, metadata={"status": status.value},
    )
    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.task, entity_id=task.id,
        action=AuditAction.status_changed, performed_by=user_id,
        old_value={"status": "in_progress"}, new_value={"status": "completed", "reason": status.value},
    )

    return task
