"""Customer QC reviewers correcting a record's data while they review it.

Allowed only on projects whose AQLConfig.qc_agents_can_edit is on (set by the
digitizing entity in the project's settings). The reviewer sends the edited
data with their review (task_service.complete_task / fail_task); apply_edits
then

- works out which fields changed, one per review field (review_fields: a
  plain field, or one part of a list entry such as ``caveators/1/address``),
- stores the new data on the record and snapshots it as a version
  (VersionReason.qc_correction),
- writes one qc_field_edited event per changed field to the record's audit
  trail, with the old and new value and who made the change, and
- keeps one QcFieldEdit row per QC task and field: value_before is the value
  before the reviewer's first change, so going back to the record and
  changing the field back removes the row.

An edit doesn't make the field defective: the reviewer marks it as they
judge it. The customer QC supervisor sees every edit when reviewing the lot
(lot_service.get_qc_review) and may still rule the field non-conforming
(lot_service.override_qc_mark). On the same projects the supervisor may
correct a non-conforming field herself while reviewing
(lot_service.correct_qc_field → apply_supervisor_edit); her correction is
stored the same way, on the record's QC task, and leaves the ruling as it is. The QC results report counts and lists them
(customer_qc_report).
"""
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditAction, AuditEntityType
from app.models.batch import Batch
from app.models.document_type import DocumentType
from app.models.lot import Lot, LotRecord
from app.models.qc_field_edit import QcFieldEdit
from app.models.record import Record
from app.models.task import Task, TaskStatus, TaskType
from app.services import aql_service, audit_service, required_fields, review_fields
from app.services.required_fields import has_value


def value_at(data: Any, key: str) -> Any:
    """The value a review field key points at in the record's data (None
    when the path isn't there)."""
    node = data
    for seg in review_fields.parse_key(key):
        if isinstance(seg, int):
            if not isinstance(node, list) or seg >= len(node):
                return None
            node = node[seg]
        else:
            if not isinstance(node, dict):
                return None
            node = node.get(seg)
    return node


def same_value(a: Any, b: Any) -> bool:
    """Two values are the same when both are empty (None, "", [] …) or equal."""
    if not has_value(a) and not has_value(b):
        return True
    return a == b


def changed_fields(schema: dict | None, old: dict | None, new: dict | None) -> list[str]:
    """The review field keys whose value differs between the two versions of
    the data, in form order (new data's fields first, then any only the old
    data had). A whole-list key ("caveators", a list with no entries) is
    left out when the other version has entries under it, so adding the
    first entry counts its parts, not the list as well."""
    old, new = old or {}, new or {}
    keys: list[str] = []
    for f in [*review_fields.review_fields(schema, new), *review_fields.review_fields(schema, old)]:
        if f["key"] not in keys:
            keys.append(f["key"])
    keys = [k for k in keys if not any(other.startswith(k + "/") for other in keys)]
    return [k for k in keys if not same_value(value_at(old, k), value_at(new, k))]


def merge_schema_fields(schema: dict | None, old: dict | None, new: dict) -> dict:
    """The reviewer's data for the schema's fields, keeping anything else
    the record holds (keys outside the schema) as it was."""
    props = (schema or {}).get("properties") if isinstance(schema, dict) else None
    props = props if isinstance(props, dict) else {}
    out = {k: v for k, v in (old or {}).items() if k not in props}
    for k in props:
        if k in new:
            out[k] = new[k]
    return out


async def project_allows_edits(db: AsyncSession, project_id: int) -> bool:
    config = await aql_service.get_config(db, project_id)
    return bool(config and config.qc_agents_can_edit)


async def apply_edits(
    db: AsyncSession,
    *,
    task: Task,
    record: Record,
    indexed_data: dict,
    user_id: int,
    tenant_id: int,
) -> list[str]:
    """Apply the QC reviewer's edited data to the record (see the module
    docstring). Returns the keys of the fields changed by this submission;
    nothing is written when the data is unchanged. 403 when the project
    doesn't let QC reviewers change data."""
    if task.task_type != TaskType.qc:
        raise HTTPException(status_code=400, detail="Not a QC task")
    if task.status != TaskStatus.in_progress:
        raise HTTPException(status_code=409, detail="Task is not in progress")

    batch = await db.get(Batch, task.batch_id)
    doc_type = await db.get(DocumentType, batch.document_type_id) if batch else None
    schema = (doc_type.json_schema if doc_type else None) or {}
    old = dict(record.indexed_data or {})
    new = merge_schema_fields(schema, old, indexed_data)
    keys = changed_fields(schema, old, new)
    if not keys:
        return []
    if batch is None or not await project_allows_edits(db, batch.project_id):
        raise HTTPException(
            status_code=403, detail="This project doesn't let QC reviewers change a record's data",
        )
    # The same rule as indexing and QA: a required field can't be left
    # without a value (task_service._check_required_fields).
    missing = required_fields.find_missing_required(schema, new)
    if missing:
        labels = [required_fields.describe_path(schema, p) for p in missing]
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Required fields have no value: " + "; ".join(labels),
                "missing": [".".join(str(s) for s in p) for p in missing],
            },
        )

    return await _write_edits(
        db, task=task, record=record, schema=schema, old=old, new=new, keys=keys,
        user_id=user_id, tenant_id=tenant_id,
    )


async def _write_edits(
    db: AsyncSession,
    *,
    task: Task,
    record: Record,
    schema: dict,
    old: dict,
    new: dict,
    keys: list[str],
    user_id: int,
    tenant_id: int,
    by_qc_supervisor: bool = False,
) -> list[str]:
    """Stores changed data on the record with its version, one QcFieldEdit
    row per field on the QC task and one qc_field_edited event per field."""
    from app.models.record_version import VersionReason
    from app.services.version_service import create_version

    lot_record = (await db.execute(
        select(LotRecord).where(LotRecord.record_id == record.id, LotRecord.is_sampled == True)  # noqa: E712
    )).scalar_one_or_none()
    lot = await db.get(Lot, lot_record.lot_id) if lot_record else None

    existing = {
        e.field_key: e for e in (await db.execute(
            select(QcFieldEdit).where(QcFieldEdit.task_id == task.id)
        )).scalars()
    }

    record.indexed_data = new
    await create_version(db, record=record, reason=VersionReason.qc_correction, user_id=user_id, tenant_id=tenant_id)

    for key in keys:
        before, after = value_at(old, key), value_at(new, key)
        row = existing.get(key)
        reverted = False
        if row is None:
            db.add(QcFieldEdit(
                tenant_id=tenant_id, task_id=task.id, record_id=record.id,
                lot_id=lot.id if lot else None, qc_round=lot.qc_round if lot else 1,
                field_key=key, value_before=before, value_after=after, edited_by=user_id,
            ))
        elif same_value(row.value_before, after):
            reverted = True
            await db.delete(row)
        else:
            row.value_after = after
            row.edited_by = user_id
        await audit_service.write_event(
            db,
            tenant_id=tenant_id,
            entity_type=AuditEntityType.record,
            entity_id=record.id,
            action=AuditAction.qc_field_edited,
            performed_by=user_id,
            old_value={"field_key": key, "value": before},
            new_value={"field_key": key, "value": after},
            metadata={
                "label": review_fields.label_for(schema, key),
                "task_id": task.id,
                "lot_id": lot.id if lot else None,
                "qc_round": lot.qc_round if lot else None,
                "reverted_to_original": reverted,
                **({"by": "qc_supervisor"} if by_qc_supervisor else {}),
            },
        )
    await db.flush()
    return keys


def with_value_at(data: dict | None, key: str, value: Any) -> dict:
    """A copy of the record's data with the review field at key set to
    value (missing objects on the way are created; a list entry must
    exist)."""
    import copy

    out = copy.deepcopy(data or {})
    segs = review_fields.parse_key(key)
    node: Any = out
    for i, seg in enumerate(segs):
        last = i == len(segs) - 1
        if isinstance(seg, int):
            if not isinstance(node, list) or seg >= len(node):
                raise HTTPException(status_code=404, detail=f"The record has no field {key!r}")
            if last:
                node[seg] = value
            else:
                if not isinstance(node[seg], dict):
                    node[seg] = {}
                node = node[seg]
        else:
            if not isinstance(node, dict):
                raise HTTPException(status_code=404, detail=f"The record has no field {key!r}")
            if last:
                node[seg] = value
            else:
                nxt = node.get(seg)
                if not isinstance(nxt, (dict, list)):
                    nxt = node[seg] = {} if not isinstance(segs[i + 1], int) else []
                node = nxt
    return out


async def apply_supervisor_edit(
    db: AsyncSession,
    *,
    task: Task,
    record: Record,
    schema: dict,
    field_key: str,
    value: Any,
    user_id: int,
    tenant_id: int,
) -> list[str]:
    """The customer QC supervisor corrects one field while reviewing the
    lot (lot_service.correct_qc_field checks which fields may be). Stored
    like a reviewer's correction, on the record's QC task: the edit row's
    value_before stays the value before the first correction in the round.
    403 when the project doesn't let QC change data; 422 when the change
    would leave a required field empty that had a value."""
    if not await project_allows_edits(db, (await db.get(Batch, task.batch_id)).project_id):
        raise HTTPException(
            status_code=403, detail="This project doesn't let customer QC change a record's data",
        )
    old = dict(record.indexed_data or {})
    new = with_value_at(old, field_key, value)
    keys = changed_fields(schema, old, new)
    if not keys:
        return []
    # Only what this change empties is refused: the record may already
    # lack a required value (that can be the very defect being corrected).
    missing_before = {tuple(p) for p in required_fields.find_missing_required(schema, old)}
    newly_missing = [p for p in required_fields.find_missing_required(schema, new) if tuple(p) not in missing_before]
    if newly_missing:
        labels = [required_fields.describe_path(schema, p) for p in newly_missing]
        raise HTTPException(status_code=422, detail="A required field can't be left without a value: " + "; ".join(labels))
    return await _write_edits(
        db, task=task, record=record, schema=schema, old=old, new=new, keys=keys,
        user_id=user_id, tenant_id=tenant_id, by_qc_supervisor=True,
    )


async def edits_for_records(db: AsyncSession, *, lot: Lot, record_ids: list[int], qc_round: int) -> dict[int, list[QcFieldEdit]]:
    """The QC reviewers' edits on these records in one QC round of the lot,
    by record, oldest first."""
    if not record_ids:
        return {}
    rows = (await db.execute(
        select(QcFieldEdit).where(
            QcFieldEdit.lot_id == lot.id, QcFieldEdit.qc_round == qc_round,
            QcFieldEdit.record_id.in_(record_ids),
        ).order_by(QcFieldEdit.record_id, QcFieldEdit.id)
    )).scalars().all()
    out: dict[int, list[QcFieldEdit]] = {}
    for e in rows:
        out.setdefault(e.record_id, []).append(e)
    return out
