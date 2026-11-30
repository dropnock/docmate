"""Batch state machine — all transitions are explicit methods."""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.batch import Batch, BatchStatus, BatchType
from app.models.audit_log import AuditAction, AuditEntityType
from app.models.record import Record, RecordStatus
from app.models.task import Task, TaskStatus, TaskType
from app.services import audit_service, aql_service, staff_assignment_service


async def submit_batch(
    db: AsyncSession,
    *,
    batch_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> Batch:
    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.draft:
        raise HTTPException(status_code=400, detail="Batch must be in draft to submit")

    # Snapshot current AQL level at submission time
    aql_level = await aql_service.get_current_aql_level(db, batch.project_id)
    batch.aql_level_snapshot = aql_level
    batch.status = BatchStatus.submitted

    await audit_service.write_event(
        db,
        tenant_id=tenant_id,
        entity_type=AuditEntityType.batch,
        entity_id=batch_id,
        action=AuditAction.status_changed,
        performed_by=supervisor_id,
        old_value={"status": "draft"},
        new_value={"status": "submitted"},
    )
    return batch


async def advance_to_indexing(
    db: AsyncSession,
    *,
    batch_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> Batch:
    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.submitted:
        raise HTTPException(status_code=400, detail="Batch must be submitted")
    batch.status = BatchStatus.indexing
    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.batch, entity_id=batch_id,
        action=AuditAction.status_changed, performed_by=supervisor_id,
        old_value={"status": "submitted"}, new_value={"status": "indexing"},
    )
    return batch


async def advance_to_qa(
    db: AsyncSession,
    *,
    batch_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> Batch:
    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.indexing:
        raise HTTPException(status_code=400, detail="Batch must be in indexing phase")
    batch.status = BatchStatus.qa_review
    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.batch, entity_id=batch_id,
        action=AuditAction.status_changed, performed_by=supervisor_id,
        old_value={"status": "indexing"}, new_value={"status": "qa_review"},
    )
    return batch


async def advance_to_customer_qc(
    db: AsyncSession,
    *,
    batch_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> Batch:
    """Move to customer_qc and compute AQL sample size."""
    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.qa_review:
        raise HTTPException(status_code=400, detail="Batch must be in QA review")

    record_count_result = await db.execute(
        select(Record).where(Record.batch_id == batch_id)
    )
    record_count = len(list(record_count_result.scalars().all()))
    aql_level = batch.aql_level_snapshot or 1.5
    sample_size, _ = aql_service.compute_sample_size(record_count, aql_level)
    batch.aql_sample_size = sample_size
    batch.status = BatchStatus.customer_qc

    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.batch, entity_id=batch_id,
        action=AuditAction.status_changed, performed_by=supervisor_id,
        old_value={"status": "qa_review"}, new_value={"status": "customer_qc"},
        metadata={"aql_sample_size": sample_size},
    )
    return batch


async def record_qc_result(
    db: AsyncSession,
    *,
    batch_id: int,
    defects_found: int,
    performed_by: int,
    tenant_id: int,
) -> dict:
    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.customer_qc:
        raise HTTPException(status_code=400, detail="Batch must be in customer_qc phase")

    record_count_result = await db.execute(
        select(Record).where(Record.batch_id == batch_id)
    )
    batch_size = len(list(record_count_result.scalars().all()))

    return await aql_service.evaluate_batch(
        db,
        project_id=batch.project_id,
        batch_id=batch_id,
        batch_size=batch_size,
        defects_found=defects_found,
        tenant_id=tenant_id,
        performed_by=performed_by,
    )


async def reject_record_by_customer(
    db: AsyncSession,
    *,
    record_id: int,
    user_id: int,
    tenant_id: int,
    reason: str | None = None,
) -> None:
    """Customer rejects a single record — freeze current data as v1, prep for rework."""
    from app.models.record_version import VersionReason
    from app.services.version_service import create_version

    record = await db.get(Record, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")

    # Freeze current indexed_data as a version
    await create_version(
        db,
        record=record,
        reason=VersionReason.rework_after_customer_rejection,
        user_id=user_id,
        tenant_id=tenant_id,
    )
    record.status = RecordStatus.qc_failed

    await audit_service.write_event(
        db,
        tenant_id=tenant_id,
        entity_type=AuditEntityType.record,
        entity_id=record_id,
        action=AuditAction.qc_rejected,
        performed_by=user_id,
        metadata={"reason": reason},
    )


async def complete_indexing_batch(
    db: AsyncSession,
    *,
    batch_id: int,
    user_id: int,
    tenant_id: int,
) -> Batch:
    """Explicit indexer action (the "Complete Batch" button in My Tasks) that
    replaces the old implicit auto-advance-on-last-record behavior. Indexing
    no longer auto-completes the moment every record is indexed/skipped —
    records stay visible and reopenable in My Tasks for correction until the
    indexer confirms the batch here. Blocks with a 400 (rather than silently
    ignoring or completing partially) if anything is still pending/indexing,
    so the indexer gets a clear reason instead of a button that just does
    nothing."""
    from app.models.record import SKIPPED_RECORD_STATUSES

    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.indexing:
        raise HTTPException(status_code=400, detail="Batch is not in the indexing phase")

    incomplete_result = await db.execute(
        select(Record).where(
            Record.batch_id == batch_id,
            Record.status.notin_([RecordStatus.indexed, *SKIPPED_RECORD_STATUSES]),
        )
    )
    incomplete_count = len(list(incomplete_result.scalars().all()))
    if incomplete_count:
        raise HTTPException(
            status_code=400,
            detail=f"{incomplete_count} record(s) still need to be indexed, withdrawn, "
                   f"ineligible, excluded, lapsed, or illegible before the batch can be completed",
        )

    # A flagged record waits for its supervisor here rather than going on to
    # QA with the issue unanswered (see flag_service).
    from app.services import flag_service

    flagged = await flag_service.open_flag_count_in_batch(db, batch_id)
    if flagged:
        raise HTTPException(
            status_code=400,
            detail=f"{flagged} record(s) are flagged for a supervisor — the batch can be completed "
                   f"once the flags are resolved or withdrawn",
        )

    return await auto_advance_to_qa(
        db, batch_id=batch_id, tenant_id=tenant_id, performed_by=user_id,
    )


async def auto_advance_to_qa(
    db: AsyncSession,
    *,
    batch_id: int,
    tenant_id: int,
    performed_by: int | None = None,
) -> Batch:
    """Moves an indexing batch to qa_review and creates QA tasks. Called from
    complete_indexing_batch below once the indexer has confirmed every
    record is indexed/withdrawn/ineligible/excluded/lapsed/illegible —
    performed_by is theirs.
    performed_by is None only for callers with no attributable user."""
    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.indexing:
        return batch  # Already advanced or wrong state

    batch.status = BatchStatus.qa_review
    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.batch, entity_id=batch_id,
        action=AuditAction.status_changed, performed_by=performed_by,
        old_value={"status": "indexing"}, new_value={"status": "qa_review"},
    )

    # Create QA tasks for every record in the batch
    # Skipped records (withdrawn/ineligible/legacy disqualified — see
    # task_service.skip_task) never get a QA task — there's nothing indexed
    # to review.
    from app.models.record import SKIPPED_RECORD_STATUSES
    records_result = await db.execute(
        select(Record).where(
            Record.batch_id == batch_id,
            Record.status.notin_(SKIPPED_RECORD_STATUSES),
        )
    )
    for record in records_result.scalars().all():
        record.status = RecordStatus.qa_pending
        db.add(Task(
            record_id=record.id,
            batch_id=batch_id,
            task_type=TaskType.qa,
            status=TaskStatus.pending,
        ))

    await db.flush()
    return batch


async def assign_qa_agent(
    db: AsyncSession,
    *,
    batch_id: int,
    agent_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> tuple[Batch, int]:
    """Give every pending QA task in the batch to a single QA agent —
    unassigned ones and ones still waiting with another agent alike, so
    picking a different agent actually moves the work. In-progress tasks
    stay put (that agent holds the record lock; use reassign_batch to move
    those too) and finished ones are history. Raises 409 when nothing is
    left to assign rather than reporting a success that changed nothing.
    Returns (batch, number of tasks assigned)."""
    batch = await db.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.qa_review:
        raise HTTPException(status_code=400, detail="Batch must be in qa_review to assign QA agent")

    await staff_assignment_service.require_shift_role_for_task_type(
        db, user_id=agent_id, project_id=batch.project_id, task_type=TaskType.qa,
    )

    tasks_result = await db.execute(
        select(Task).where(
            Task.batch_id == batch_id,
            Task.task_type == TaskType.qa,
            Task.status == TaskStatus.pending,
            or_(Task.assigned_to.is_(None), Task.assigned_to != agent_id),
        )
    )
    tasks = list(tasks_result.scalars().all())
    if not tasks:
        raise HTTPException(
            status_code=409,
            detail="No pending QA tasks in this batch to assign to this agent — they are "
                   "already assigned to them, in progress, or completed",
        )

    previous_agents = sorted({t.assigned_to for t in tasks if t.assigned_to is not None})
    for task in tasks:
        task.assigned_to = agent_id
        task.assigned_by = supervisor_id

    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.task, entity_id=batch_id,
        action=AuditAction.assigned, performed_by=supervisor_id,
        old_value={"agent_ids": previous_agents} if previous_agents else None,
        new_value={"agent_id": agent_id, "task_type": "qa", "task_count": len(tasks)},
    )
    return batch, len(tasks)


async def mark_complete(
    db: AsyncSession,
    *,
    batch_id: int,
    tenant_id: int,
) -> Batch:
    """Called automatically when all records in a batch are qa_passed."""
    batch = await db.get(Batch, batch_id)
    if not batch:
        return batch
    batch.status = BatchStatus.complete
    batch.completed_at = datetime.now(timezone.utc)
    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.batch, entity_id=batch_id,
        action=AuditAction.status_changed, performed_by=None,
        old_value={"status": "qa_review"}, new_value={"status": "complete"},
    )
    return batch


async def reassign_batch(
    db: AsyncSession,
    *,
    batch_id: int,
    task_type: TaskType,
    new_agent_id: int,
    supervisor_id: int,
    tenant_id: int,
) -> list[Task]:
    """Reassigns every still-actionable (pending/in_progress) task of the
    given type in this batch to a new agent — completed tasks are left
    alone. Delegates to task_service.reassign_task per task (same approach
    as task_service.bulk_reassign, just sourced by batch+type instead of an
    explicit id list) so lock release, shift-role validation, and the
    'reassigned' audit event all stay in one place."""
    from app.services import task_service

    tasks_result = await db.execute(
        select(Task).where(
            Task.batch_id == batch_id,
            Task.task_type == task_type,
            Task.status.in_([TaskStatus.pending, TaskStatus.in_progress]),
        )
    )
    task_ids = [t.id for t in tasks_result.scalars().all()]
    return [
        await task_service.reassign_task(
            db, task_id=tid, new_agent_id=new_agent_id,
            supervisor_id=supervisor_id, tenant_id=tenant_id,
        )
        for tid in task_ids
    ]


async def send_back_to_qa(
    db: AsyncSession,
    *,
    batch_id: int,
    note: str,
    supervisor_id: int,
    tenant_id: int,
    record_ids: list[int] | None = None,
) -> tuple[Batch, list[Record]]:
    """A digitizing supervisor reopens a complete batch for a second round
    of internal QA: its qa_passed records (or the chosen ones) go back to
    qa_pending with a fresh, unassigned QA task in this same batch, and the
    batch returns to qa_review, so "Assign QA Agent" hands the whole round
    to a reviewer in one go. When the new QA tasks pass, the batch completes
    again (task_service._maybe_complete_batch).

    The note is required: each record gets a requeued_for_qa event carrying
    it, which is what the QA reviewer's rework banner shows
    (rework_defects.open_rework_defects).

    Records already in a lot: a lot that has gone to the customer (any
    status but draft) refuses the whole send-back, since its records are
    the customer's to sample now — recall the lot first. A draft lot with an
    inspection in progress refuses too (its sample is drawn from these
    records). Otherwise a passed inspection of a draft lot is superseded,
    as when records are removed, because it no longer describes what will
    be released; release then needs a fresh one once QA is done."""
    from app.models.lot import Lot, LotRecord, LotStatus
    from app.models.lot_inspection import LotInspection, LotInspectionStatus
    from app.services import lot_inspection_service
    from app.services.lock_service import release_lock

    note = (note or "").strip()
    if not note:
        raise HTTPException(status_code=422, detail="Say why the batch is going back to QA")
    if len(note) > 2000:
        raise HTTPException(status_code=422, detail="Keep the note under 2000 characters")

    batch = (await db.execute(
        select(Batch).where(Batch.id == batch_id).with_for_update().execution_options(populate_existing=True)
    )).scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    if batch.batch_type == BatchType.qc:
        raise HTTPException(status_code=409, detail="Customer QC batches don't go through internal QA")
    if batch.status != BatchStatus.complete:
        raise HTTPException(
            status_code=409,
            detail="Only a complete batch can be sent back to QA — this one is "
                   f"{batch.status.value.replace('_', ' ')}",
        )

    passed = list((await db.execute(
        select(Record).where(
            Record.batch_id == batch_id,
            Record.status == RecordStatus.qa_passed,
        ).order_by(Record.id)
    )).scalars().all())
    if record_ids:
        wanted = set(record_ids)
        records = [r for r in passed if r.id in wanted]
        missing = sorted(wanted - {r.id for r in records})
        if missing:
            raise HTTPException(
                status_code=422, detail=f"Not QA-passed records of this batch: {missing}",
            )
    else:
        records = passed
    if not records:
        raise HTTPException(status_code=409, detail="This batch has no QA-passed records to send back")

    ids = [r.id for r in records]
    in_lots = (await db.execute(
        select(LotRecord.lot_id, LotRecord.record_id).where(LotRecord.record_id.in_(ids))
    )).all()
    by_lot: dict[int, list[int]] = {}
    for lot_id, rid in in_lots:
        by_lot.setdefault(lot_id, []).append(rid)
    lots: list[Lot] = []
    for lot_id in sorted(by_lot):
        lot = (await db.execute(
            select(Lot).where(Lot.id == lot_id).with_for_update().execution_options(populate_existing=True)
        )).scalar_one()
        if lot.status != LotStatus.draft:
            raise HTTPException(
                status_code=409,
                detail=f"{len(by_lot[lot_id])} of these records are in lot \"{lot.name}\", which has gone to "
                       "the customer — recall the lot first, or send back only the other records",
            )
        busy = (await db.execute(
            select(LotInspection.id).where(
                LotInspection.lot_id == lot_id, LotInspection.status == LotInspectionStatus.in_progress,
            )
        )).first()
        if busy:
            raise HTTPException(
                status_code=409,
                detail=f"Lot \"{lot.name}\" has an inspection in progress on these records — finish or cancel it first",
            )
        lots.append(lot)

    for record in records:
        await release_lock(db, record=record, user_id=supervisor_id, tenant_id=tenant_id)
        record.status = RecordStatus.qa_pending
        db.add(Task(
            record_id=record.id, batch_id=batch_id, task_type=TaskType.qa,
            assigned_to=None, assigned_by=supervisor_id, status=TaskStatus.pending,
        ))
        await audit_service.write_event(
            db, tenant_id=tenant_id, entity_type=AuditEntityType.record, entity_id=record.id,
            action=AuditAction.requeued_for_qa, performed_by=supervisor_id,
            old_value={"status": RecordStatus.qa_passed.value},
            new_value={"status": RecordStatus.qa_pending.value, "batch_id": batch_id},
            metadata={"note": note, "batch_sent_back": True},
        )

    batch.status = BatchStatus.qa_review
    batch.completed_at = None
    await audit_service.write_event(
        db, tenant_id=tenant_id, entity_type=AuditEntityType.batch, entity_id=batch_id,
        action=AuditAction.status_changed, performed_by=supervisor_id,
        old_value={"status": BatchStatus.complete.value},
        new_value={"status": BatchStatus.qa_review.value, "reason": "sent_back_to_qa"},
        metadata={"note": note, "record_count": len(records), "record_ids": ids},
    )

    for lot in lots:
        superseded = await lot_inspection_service.supersede_passed(db, lot)
        await audit_service.write_event(
            db, tenant_id=tenant_id, entity_type=AuditEntityType.lot, entity_id=lot.id,
            action=AuditAction.requeued_for_qa, performed_by=supervisor_id,
            new_value={"batch_id": batch_id, "record_count": len(by_lot[lot.id])},
            metadata={
                "note": note, "record_ids": sorted(by_lot[lot.id]),
                "superseded_inspection_id": superseded.id if superseded else None,
            },
        )

    await db.flush()
    return batch, records
