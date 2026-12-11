"""The customer's QC results for a lot, as the digitizing supervisor sees them
(GET /api/lots/{id}/customer-qc-results, "Customer QC results" on the DE
Lots page).

A round is reported once the customer QC supervisor has decided it: the
current round when the lot is passed, failed or in remediation, and every
round resubmit_lot archived. Before that the marks are provisional and the
customer's own business, so nothing is shown.

The report holds the round's plan and result, the defect tabulation per
field (lot_service.get_field_result_tabulation, without the customer's
reviewer names), and each sampled record with the defects that count (the
customer supervisor's correction where they made one). Which records went
back for rework is read from the decision's audit event (decide_lot's
records_sent_for_rework), so it holds for manual-rate lots too and doesn't
drift as reworked records change status.

Fields the customer's QC reviewers corrected while reviewing
(qc_edit_service) are counted and listed with their value before and after
and the mark that counts on the field — whether the QC supervisor still
failed it. The customer QC supervisor sees the same report, with their own
reviewers' names (include_names); the digitizing team doesn't get names.
"""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditAction, AuditEntityType, AuditLog
from app.models.batch import Batch
from app.models.document_type import DocumentType
from app.models.lot import Lot, LotQcRound, LotRecord, LotStatus
from app.models.qc_field_result import QcFieldResult, QcFieldStatus
from app.models.record import Record
from app.models.task import Task
from app.models.user import User
from app.services import defect_class_service, lot_service, qc_edit_service, review_fields

DECIDED = (LotStatus.passed, LotStatus.failed, LotStatus.remediation)


def _value(v):
    return getattr(v, "value", v)


async def _archived(db: AsyncSession, lot: Lot) -> dict[int, LotQcRound]:
    rows = (await db.execute(
        select(LotQcRound).where(LotQcRound.lot_id == lot.id).order_by(LotQcRound.round_number)
    )).scalars().all()
    return {r.round_number: r for r in rows}


async def _sent_back(db: AsyncSession, lot: Lot, round_no: int) -> set[int] | None:
    """Records the customer's decision on this round sent back for rework;
    None when the round was decided before decisions were recorded (0.9.5)."""
    events = (await db.execute(
        select(AuditLog).where(
            AuditLog.entity_type == AuditEntityType.lot, AuditLog.entity_id == lot.id,
            AuditLog.action == AuditAction.qc_lot_decided,
        ).order_by(AuditLog.performed_at.desc(), AuditLog.id.desc())
    )).scalars().all()
    for e in events:
        meta = e.metadata_ or {}
        if meta.get("qc_round", 1) == round_no:
            return set(meta.get("records_sent_for_rework") or [])
    return None


async def build(
    db: AsyncSession, *, lot_id: int, tenant_id: int, qc_round: int | None = None, include_names: bool = False,
) -> dict:
    lot = await lot_service._get_lot(db, lot_id, tenant_id)
    archived = await _archived(db, lot)
    rounds = sorted([*archived, *([lot.qc_round] if lot.status in DECIDED else [])])
    if not rounds:
        raise HTTPException(status_code=409, detail="The customer hasn't decided this lot yet")
    round_no = qc_round if qc_round is not None else rounds[-1]
    if round_no not in rounds:
        raise HTTPException(status_code=404, detail="That QC round hasn't been decided")

    if round_no == lot.qc_round and lot.status in DECIDED:
        src = lot
        passed = lot.status == LotStatus.passed
        lot_records = (await db.execute(select(LotRecord).where(LotRecord.lot_id == lot.id))).scalars().all()
        sampled_ids = [lr.record_id for lr in lot_records if lr.is_sampled]
        lot_size = len(lot_records)
    else:
        src = archived[round_no]
        passed = src.status == LotStatus.passed
        sampled_ids = list(src.sampled_record_ids or [])
        lot_size = src.record_count

    tab = await lot_service.get_field_result_tabulation(db, lot_id=lot.id, tenant_id=tenant_id, qc_round=round_no)
    for f in tab["fields"]:
        f.pop("contributing_agents", None)  # the customer's people aren't named to the team

    marks = (await db.execute(
        select(QcFieldResult, DocumentType.json_schema)
        .join(Task, Task.id == QcFieldResult.task_id)
        .join(Batch, Batch.id == Task.batch_id)
        .join(DocumentType, DocumentType.id == Batch.document_type_id)
        .where(QcFieldResult.lot_id == lot.id, QcFieldResult.qc_round == round_no)
        .order_by(QcFieldResult.record_id, QcFieldResult.id)
    )).all()
    defects: dict[int, list[dict]] = {}
    effective_by_field: dict[tuple[int, str], dict] = {}
    schema_by_record: dict[int, dict | None] = {}
    for m, schema in marks:
        status, error_type, severity = defect_class_service.effective(m)
        schema_by_record.setdefault(m.record_id, schema)
        effective_by_field[(m.record_id, m.field_key)] = {
            "status": _value(status), "severity": _value(severity),
            "changed_by_customer_supervisor": m.override_status is not None,
        }
        if status != QcFieldStatus.defective.value:
            continue
        et = _value(error_type)
        defects.setdefault(m.record_id, []).append({
            "field_key": m.field_key,
            "label": review_fields.label_for(schema, m.field_key),
            "is_critical": m.is_critical,
            "error_type": et,
            "error_label": defect_class_service.ERROR_TYPE_LABELS.get(et) if et else None,
            "severity": _value(severity),
            "note": (m.override_note if m.override_status is not None else m.note) or None,
            "changed_by_customer_supervisor": m.override_status is not None,
        })

    sent = await _sent_back(db, lot, round_no)
    records = {r.id: r for r in (await db.execute(
        select(Record).where(Record.id.in_(sampled_ids or [-1]))
    )).scalars()}
    out_records = []
    for rid in sorted(sampled_ids):
        r = records.get(rid)
        rejected = (rid in sent) if sent is not None else (bool(defects.get(rid)) if marks else None)
        out_records.append({
            "record_id": rid,
            "source_identifier": r.source_identifier if r else None,
            "original_filename": r.original_filename if r else None,
            "result": None if rejected is None else ("rejected" if rejected else "passed"),
            "defects": defects.get(rid, []),
        })

    # The QC reviewers' corrections to the data in this round.
    edits_by_record = await qc_edit_service.edits_for_records(
        db, lot=lot, record_ids=sampled_ids, qc_round=round_no,
    )
    editor_ids = {e.edited_by for es in edits_by_record.values() for e in es}
    editors = {
        u.id: u.full_name for u in (await db.execute(select(User).where(User.id.in_(editor_ids or {-1})))).scalars()
    } if include_names else {}
    no_schema = [rid for rid in edits_by_record if rid not in schema_by_record]
    if no_schema:
        rows = (await db.execute(
            select(Record.id, DocumentType.json_schema)
            .join(Batch, Batch.id == Record.batch_id)
            .join(DocumentType, DocumentType.id == Batch.document_type_id)
            .where(Record.id.in_(no_schema))
        )).all()
        for rid, schema in rows:
            schema_by_record.setdefault(rid, schema)
    edits = []
    for rid in sorted(edits_by_record):
        r = records.get(rid)
        for e in edits_by_record[rid]:
            mark = effective_by_field.get((rid, e.field_key))
            edits.append({
                "record_id": rid,
                "source_identifier": r.source_identifier if r else None,
                "field_key": e.field_key,
                "label": review_fields.label_for(schema_by_record.get(rid), e.field_key),
                "value_before": e.value_before,
                "value_after": e.value_after,
                "edited_by": editors.get(e.edited_by),
                "edited_at": e.updated_at or e.created_at,
                # The mark that counts on the field (None without field marks:
                # a manual-rate lot, or a field whose key the data no longer has).
                "result": mark["status"] if mark else None,
                "severity": mark["severity"] if mark else None,
                "failed_by_customer_supervisor": bool(
                    mark and mark["changed_by_customer_supervisor"] and mark["status"] == QcFieldStatus.defective.value
                ),
            })

    return {
        "lot_id": lot.id,
        "lot_name": lot.name,
        "project_id": lot.project_id,
        "qc_round": round_no,
        "rounds": rounds,
        "passed": passed,
        "in_remediation": round_no == lot.qc_round and lot.status == LotStatus.remediation,
        "iso": src.acceptance_number is not None,
        "inspection_level": _value(src.aql_status_snapshot),
        "lot_size": lot_size,
        "sample_size": src.sample_size,
        "sample_rate": src.sample_rate,
        "accuracy_rate": src.accuracy_rate,
        "acceptance_number": src.acceptance_number,
        "released_at": src.released_at,
        "decided_at": src.decided_at or src.qc_completed_at,
        "classes": tab["classes"],
        "any_critical_defect": tab["any_critical_defect"],
        "non_critical_defect_total": tab["non_critical_defect_total"],
        "fields": tab["fields"],
        "records": out_records,
        "edited_field_count": len(edits),
        "edited_failed_count": sum(1 for e in edits if e["result"] == QcFieldStatus.defective.value),
        "edited_record_count": len(edits_by_record),
        "edits": edits,
    }
