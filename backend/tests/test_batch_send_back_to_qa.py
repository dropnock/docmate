"""A digitizing supervisor sends a complete batch back for a second round of
internal QA (batch_service.send_back_to_qa,
POST /api/cabinets/batches/{id}/send-back-to-qa)."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AuditAction, AuditEntityType, AuditLog, BatchStatus, Record, RecordStatus, Task, TaskStatus, TaskType,
)
from app.models.batch import BatchType
from app.models.lot import LotStatus
from app.models.lot_inspection import LotInspectionStatus
from app.services import batch_service, rework_defects, task_service
from tests.conftest import token
from tests.test_lot_inspections import _complete, _make_lot, _review_all, _start


async def _complete_batch(db: AsyncSession, seed, n=3):
    """A complete batch of n qa_passed records, each with a finished first
    round QA task by seed's QA agent; the records are in a draft lot (from
    _make_lot) that the tests take them out of unless they need it."""
    lot, records = await _make_lot(db, seed, num_records=n)
    batch = await db.get(type(seed["batch"]), records[0].batch_id)
    batch.status = BatchStatus.complete
    for r in records:
        db.add(Task(record_id=r.id, batch_id=batch.id, task_type=TaskType.qa, status=TaskStatus.completed,
                    assigned_to=seed["qa_staff"].id))
    await db.flush()
    return batch, records, lot


async def _no_lot(db, lot):
    from app.models.lot import LotRecord
    for lr in (await db.execute(select(LotRecord).where(LotRecord.lot_id == lot.id))).scalars():
        await db.delete(lr)
    await db.flush()


async def _send(db, seed, batch, note="Second look at the surnames", **kw):
    return await batch_service.send_back_to_qa(
        db, batch_id=batch.id, note=note, supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id, **kw,
    )


async def _open_qa(db, batch):
    return list((await db.execute(
        select(Task).where(Task.batch_id == batch.id, Task.task_type == TaskType.qa,
                           Task.status == TaskStatus.pending).order_by(Task.record_id)
    )).scalars().all())


class TestSendBack:
    async def test_whole_batch_goes_back_and_completes_again(self, db: AsyncSession, seed):
        batch, records, lot = await _complete_batch(db, seed)
        await _no_lot(db, lot)

        _, sent = await _send(db, seed, batch)
        assert [r.id for r in sent] == [r.id for r in records]
        assert batch.status == BatchStatus.qa_review and batch.completed_at is None
        assert all(r.status == RecordStatus.qa_pending and r.batch_id == batch.id for r in records)
        tasks = await _open_qa(db, batch)
        assert [t.record_id for t in tasks] == [r.id for r in records]
        assert all(t.assigned_to is None for t in tasks)

        events = (await db.execute(
            select(AuditLog).where(AuditLog.action == AuditAction.requeued_for_qa)
        )).scalars().all()
        assert {(e.entity_type, e.entity_id) for e in events} == {(AuditEntityType.record, r.id) for r in records}
        assert all(e.metadata_["note"] == "Second look at the surnames" for e in events)
        batch_event = (await db.execute(
            select(AuditLog).where(AuditLog.entity_type == AuditEntityType.batch, AuditLog.entity_id == batch.id)
        )).scalars().one()
        assert batch_event.new_value == {"status": "qa_review", "reason": "sent_back_to_qa"}

        # the QA reviewer sees why, until they finish it
        banner = await rework_defects.open_rework_defects(db, records[0])
        assert banner and banner["source"] == "supervisor"

        # the usual assignment hands the round over in one go...
        _, count = await batch_service.assign_qa_agent(
            db, batch_id=batch.id, agent_id=seed["qa_staff"].id,
            supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        assert count == len(records)
        # ...and passing them all completes the batch again
        for t in tasks:
            await task_service.start_task(db, task_id=t.id, user_id=seed["qa_staff"].id, tenant_id=seed["tenant"].id)
            await task_service.complete_task(db, task_id=t.id, user_id=seed["qa_staff"].id, tenant_id=seed["tenant"].id)
        assert batch.status == BatchStatus.complete
        assert all(r.status == RecordStatus.qa_passed for r in records)
        assert await rework_defects.open_rework_defects(db, records[0]) is None

    async def test_chosen_records_only(self, db: AsyncSession, seed):
        batch, records, lot = await _complete_batch(db, seed)
        await _no_lot(db, lot)
        _, sent = await _send(db, seed, batch, record_ids=[records[1].id])
        assert [r.id for r in sent] == [records[1].id]
        assert [r.status for r in records] == [RecordStatus.qa_passed, RecordStatus.qa_pending, RecordStatus.qa_passed]
        assert [t.record_id for t in await _open_qa(db, batch)] == [records[1].id]

    @pytest.mark.parametrize("case", ["no_note", "not_complete", "qc_batch", "foreign_record"])
    async def test_refusals(self, db: AsyncSession, seed, case):
        batch, records, lot = await _complete_batch(db, seed)
        await _no_lot(db, lot)
        kw: dict = {}
        if case == "no_note":
            kw["note"] = "   "
        elif case == "not_complete":
            batch.status = BatchStatus.qa_review
        elif case == "qc_batch":
            batch.batch_type = BatchType.qc
        else:
            kw["record_ids"] = [records[0].id, seed["record"].id]
        await db.flush()
        with pytest.raises(HTTPException) as e:
            await _send(db, seed, batch, **kw)
        assert e.value.status_code == {"no_note": 422, "foreign_record": 422}.get(case, 409)
        assert all(r.status == RecordStatus.qa_passed for r in records)


class TestLots:
    async def test_lot_with_the_customer_blocks_it(self, db: AsyncSession, seed):
        batch, records, lot = await _complete_batch(db, seed)
        lot.status = LotStatus.released
        await db.flush()
        with pytest.raises(HTTPException) as e:
            await _send(db, seed, batch)
        assert e.value.status_code == 409 and "recall the lot" in e.value.detail
        assert batch.status == BatchStatus.complete

    async def test_inspection_in_progress_blocks_it(self, db: AsyncSession, seed):
        batch, _, lot = await _complete_batch(db, seed)
        await _start(db, seed, lot)
        with pytest.raises(HTTPException) as e:
            await _send(db, seed, batch)
        assert e.value.status_code == 409 and "inspection in progress" in e.value.detail

    async def test_draft_lot_loses_its_passed_inspection(self, db: AsyncSession, seed):
        batch, records, lot = await _complete_batch(db, seed)
        inspection = await _start(db, seed, lot)
        await _review_all(db, seed, lot, inspection)
        await _complete(db, seed, lot, inspection)
        assert inspection.status == LotInspectionStatus.passed

        await _send(db, seed, batch)
        assert inspection.status == LotInspectionStatus.superseded
        lot_event = (await db.execute(
            select(AuditLog).where(AuditLog.entity_type == AuditEntityType.lot, AuditLog.entity_id == lot.id,
                                   AuditLog.action == AuditAction.requeued_for_qa)
        )).scalars().one()
        assert lot_event.metadata_["superseded_inspection_id"] == inspection.id
        assert sorted(lot_event.metadata_["record_ids"]) == sorted(r.id for r in records)


class TestApi:
    async def test_supervisor_sends_back_and_list_shows_no_stale_qa_agent(self, client, db: AsyncSession, seed):
        batch, _, lot = await _complete_batch(db, seed, n=2)
        await _no_lot(db, lot)
        await db.commit()
        sup = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": "digitizing"}
        url = f"/api/projects/{seed['project'].id}/batches"
        before = next(b for b in (await client.get(url, headers=sup)).json() if b["id"] == batch.id)
        assert before["qa_agent_name"] == seed["qa_staff"].full_name

        qa = {"Authorization": f"Bearer {token(seed['qa_staff'])}", "X-Portal": "digitizing"}
        r = await client.post(f"/api/cabinets/batches/{batch.id}/send-back-to-qa", json={"note": "Recheck"}, headers=qa)
        assert r.status_code == 403

        r = await client.post(f"/api/cabinets/batches/{batch.id}/send-back-to-qa", json={"note": "Recheck"}, headers=sup)
        assert r.status_code == 200, r.text
        assert r.json() == {"id": batch.id, "status": "qa_review", "sent_back_count": 2}
        after = next(b for b in (await client.get(url, headers=sup)).json() if b["id"] == batch.id)
        assert after["status"] == "qa_review" and after["qa_agent_name"] is None

        r = await client.post(f"/api/cabinets/batches/{batch.id}/send-back-to-qa", json={"note": "Again"}, headers=sup)
        assert r.status_code == 409
