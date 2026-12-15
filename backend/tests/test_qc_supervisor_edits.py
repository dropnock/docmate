"""The customer QC supervisor correcting a non-conforming field while she
reviews a lot (lot_service.correct_qc_field, qc_edit_service.
apply_supervisor_edit), on projects that let customer QC change data."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.batch import Batch
from app.models.document_type import DocumentType
from app.models.lot import LotStatus
from app.models.qc_field_edit import QcFieldEdit
from app.models.record import Record, RecordStatus
from app.models.record_version import RecordVersion, VersionReason
from app.schemas.task import FieldResultIn
from app.services import customer_qc_report, lot_service
from tests.conftest import submit_qc_batches, token
from tests.test_aql_router import _make_customer_supervisor
from tests.test_qc_agent_edits import _edit_events, _review_all, _sampled_with_tasks

TYPO = [FieldResultIn(field_key="surname", status="defective", error_type="typo"),
        FieldResultIn(field_key="dob", status="accepted")]


async def _awaiting(db, seed, *, allow=True, edits=None):
    """A lot awaiting the supervisor's decision; the first sampled record's
    surname marked a typo by the reviewer."""
    lot, tasks = await _sampled_with_tasks(db, seed, allow=allow)
    await _review_all(db, seed, tasks, edits=edits, fails={0: TYPO})
    await submit_qc_batches(db, seed, lot)
    assert lot.status == LotStatus.awaiting_decision
    return lot, tasks


def _kw(seed, lot, record_id, key="surname", value="Smyth"):
    return dict(lot_id=lot.id, record_id=record_id, field_key=key, value=value,
                user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id)


class TestCorrectQcField:
    async def test_corrects_the_data_and_keeps_the_ruling(self, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed)
        rid = tasks[0].record_id
        before = (await db.get(Record, rid)).indexed_data["surname"]
        result = await lot_service.correct_qc_field(db, **_kw(seed, lot, rid))
        assert result == {"changed": ["surname"]}
        record = await db.get(Record, rid)
        assert record.indexed_data["surname"] == "Smyth"
        assert record.status == RecordStatus.qc_failed  # still non-conforming
        version = (await db.execute(
            select(RecordVersion).where(RecordVersion.record_id == rid).order_by(RecordVersion.id.desc())
        )).scalars().first()
        assert version.reason == VersionReason.qc_correction
        [edit] = (await db.execute(select(QcFieldEdit).where(QcFieldEdit.record_id == rid))).scalars().all()
        assert (edit.task_id, edit.value_before, edit.value_after, edit.edited_by) == (
            tasks[0].id, before, "Smyth", seed["supervisor"].id,
        )
        [event] = await _edit_events(db, rid)
        assert event.performed_by == seed["supervisor"].id
        assert event.metadata_["by"] == "qc_supervisor"

        review = await lot_service.get_qc_review(db, lot_id=lot.id, tenant_id=seed["tenant"].id)
        assert review["can_correct_data"] is True
        rec = next(r for r in review["records"] if r["record_id"] == rid)
        surname = next(f for f in rec["fields"] if f["field_key"] == "surname")
        assert surname["edit"]["value_after"] == "Smyth"
        assert surname["effective"]["status"] == "defective"

        # The decided report lists it as corrected and still non-conforming.
        await lot_service.decide_lot(db, lot_id=lot.id, user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id)
        await db.flush()
        report = await customer_qc_report.build(db, lot_id=lot.id, tenant_id=seed["tenant"].id, include_names=True)
        [row] = report["edits"]
        assert row["value_after"] == "Smyth" and row["result"] == "defective"
        assert row["edited_by"] == seed["supervisor"].full_name

    async def test_after_a_reviewer_correction_the_original_value_is_kept(self, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed, edits={0: {"surname": "Smith"}})
        rid = tasks[0].record_id
        original = (await db.execute(select(QcFieldEdit).where(QcFieldEdit.record_id == rid))).scalar_one().value_before
        await lot_service.correct_qc_field(db, **_kw(seed, lot, rid, value="Smyth"))
        [edit] = (await db.execute(select(QcFieldEdit).where(QcFieldEdit.record_id == rid))).scalars().all()
        assert (edit.value_before, edit.value_after) == (original, "Smyth")
        # Putting the original back removes the correction.
        await lot_service.correct_qc_field(db, **_kw(seed, lot, rid, value=original))
        assert (await db.execute(select(QcFieldEdit).where(QcFieldEdit.record_id == rid))).scalars().all() == []

    async def test_only_non_conforming_fields(self, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed)
        with pytest.raises(HTTPException) as e:
            await lot_service.correct_qc_field(db, **_kw(seed, lot, tasks[0].record_id, key="dob", value="1999-01-01"))
        assert e.value.status_code == 409
        with pytest.raises(HTTPException) as e:
            await lot_service.correct_qc_field(db, **_kw(seed, lot, tasks[1].record_id))
        assert e.value.status_code == 409

    async def test_a_dismissed_defect_can_no_longer_be_corrected(self, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed)
        rid = tasks[0].record_id
        await lot_service.override_qc_mark(
            db, lot_id=lot.id, record_id=rid, field_key="surname", status="accepted", error_type=None,
            note="Card is ambiguous", user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        with pytest.raises(HTTPException) as e:
            await lot_service.correct_qc_field(db, **_kw(seed, lot, rid))
        assert e.value.status_code == 409

    async def test_refused_when_the_project_does_not_allow_qc_changes(self, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed, allow=False)
        with pytest.raises(HTTPException) as e:
            await lot_service.correct_qc_field(db, **_kw(seed, lot, tasks[0].record_id))
        assert e.value.status_code == 403
        review = await lot_service.get_qc_review(db, lot_id=lot.id, tenant_id=seed["tenant"].id)
        assert review["can_correct_data"] is False

    async def test_only_while_awaiting_the_decision(self, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed)
        await lot_service.decide_lot(db, lot_id=lot.id, user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id)
        with pytest.raises(HTTPException) as e:
            await lot_service.correct_qc_field(db, **_kw(seed, lot, tasks[0].record_id))
        assert e.value.status_code == 409

    async def test_a_required_field_cannot_be_emptied(self, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed)
        rid = tasks[0].record_id
        batch = await db.get(Batch, (await db.get(Record, rid)).batch_id)
        dt = await db.get(DocumentType, batch.document_type_id)
        dt.json_schema = {**dt.json_schema, "required": ["surname", "dob"]}
        await db.flush()
        with pytest.raises(HTTPException) as e:
            await lot_service.correct_qc_field(db, **_kw(seed, lot, rid, value=""))
        assert e.value.status_code == 422

    async def test_api(self, client, db: AsyncSession, seed):
        lot, tasks = await _awaiting(db, seed)
        cust_sup = await _make_customer_supervisor(db, seed)
        await db.commit()
        url = f"/api/lots/{lot.id}/qc-review/{tasks[0].record_id}/data/surname"
        r = await client.put(url, json={"value": "Smyth"},
                             headers={"Authorization": f"Bearer {token(cust_sup)}", "X-Portal": "customer"})
        assert r.status_code == 200, r.text
        assert r.json() == {"changed": ["surname"]}
        r = await client.put(url, json={"value": "Other"},
                             headers={"Authorization": f"Bearer {token(seed['qc_agent'])}", "X-Portal": "customer"})
        assert r.status_code == 403
