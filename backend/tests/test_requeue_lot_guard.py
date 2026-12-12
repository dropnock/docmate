"""Supervisor requeue vs lots: a record can't be pulled back out of a lot the
customer holds, nor out of a finished state in a lot the customer failed
(which left the lot unable to be resubmitted, its record sitting qa_pending
in a QA batch nobody assigned). The lot view says where every unfinished
record is, for the digitizing portal only."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.batch import Batch
from app.models.lot import LotStatus
from app.models.record import Record, RecordStatus
from app.models.task import Task, TaskStatus, TaskType
from app.services import lot_service, record_service
from tests.conftest import token
from tests.test_lot_inspections import DE_HEADERS, _make_customer_supervisor, _make_lot
from tests.test_lot_resubmit import _failed_and_remediated, _inspect_and_release, _resubmit


async def _requeue(db, seed, record, target="qa"):
    return await record_service.requeue_record(
        db, record_id=record.id, target=target,
        supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id, note="check again",
    )


async def _by_status(db, records, status):
    for r in records:
        await db.refresh(r)
    return [r for r in records if r.status == status]


class TestLotWithCustomer:
    @pytest.mark.parametrize("target", ["qa", "indexing"])
    async def test_released_lot_refuses_requeue(self, db: AsyncSession, seed, target):
        lot, records = await _make_lot(db, seed, num_records=2)
        await _inspect_and_release(db, seed, lot)
        await db.refresh(records[0])
        assert records[0].status == RecordStatus.qa_passed

        with pytest.raises(HTTPException) as exc:
            await _requeue(db, seed, records[0], target)
        assert exc.value.status_code == 409
        assert "with the customer" in exc.value.detail
        await db.refresh(records[0])
        assert records[0].status == RecordStatus.qa_passed


class TestFailedLot:
    async def test_customer_passed_record_refused(self, db: AsyncSession, seed):
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        passed = await _by_status(db, records, RecordStatus.qc_passed)
        assert passed
        with pytest.raises(HTTPException) as exc:
            await _requeue(db, seed, passed[0])
        assert exc.value.status_code == 409
        assert "customer passed it" in exc.value.detail

    async def test_reworked_record_refused_so_resubmit_stays_possible(self, db: AsyncSession, seed):
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        rejected = (await _by_status(db, records, RecordStatus.qc_failed))[0]
        rejected.status = RecordStatus.qa_passed  # its QC Rework QA pass
        await db.flush()

        with pytest.raises(HTTPException) as exc:
            await _requeue(db, seed, rejected)
        assert exc.value.status_code == 409
        assert "already back through QA" in exc.value.detail

        resubmitted = await _resubmit(db, seed, lot)
        assert resubmitted.status == LotStatus.draft

    async def test_record_still_in_rework_can_be_requeued(self, db: AsyncSession, seed):
        """The escape hatch for a rework record QA sent back to an indexer
        inside its QC Rework batch (already qa_review, so it can't advance)."""
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        rejected = (await _by_status(db, records, RecordStatus.qc_failed))[0]
        rejected.status = RecordStatus.indexed
        await db.flush()

        record = await _requeue(db, seed, rejected)
        assert record.status == RecordStatus.qa_pending


class TestDraftLot:
    async def test_draft_lot_record_can_still_be_requeued(self, db: AsyncSession, seed):
        lot, records = await _make_lot(db, seed, num_records=2)
        record = await _requeue(db, seed, records[0])
        assert record.status == RecordStatus.qa_pending


class TestApi:
    async def test_bulk_requeue_refused_for_released_lot(self, db: AsyncSession, seed, client):
        lot, records = await _make_lot(db, seed, num_records=2)
        await _inspect_and_release(db, seed, lot)
        await db.commit()
        sup_h = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": DE_HEADERS}
        resp = await client.post(
            "/api/records/requeue", headers=sup_h,
            json={"record_ids": [records[0].id], "target": "qa", "note": "again"},
        )
        assert resp.status_code == 409

    async def test_lot_detail_says_where_rework_records_are(self, db: AsyncSession, seed, client):
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        rejected = (await _by_status(db, records, RecordStatus.qc_failed))[0]
        rework_task = (await db.execute(
            select(Task).where(
                Task.record_id == rejected.id, Task.task_type == TaskType.qa, Task.status == TaskStatus.pending,
            )
        )).scalar_one()
        rework_batch = await db.get(Batch, rework_task.batch_id)
        cust = await _make_customer_supervisor(db, seed["cust_org"].id, seed)
        await db.commit()
        sup_h = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": DE_HEADERS}
        cust_h = {"Authorization": f"Bearer {token(cust)}", "X-Portal": "customer"}

        detail = (await client.get(f"/api/lots/{lot.id}", headers=sup_h)).json()
        by_id = {r["record_id"]: r for r in detail["records"]}
        where = by_id[rejected.id]["rework"]
        assert where["batch_id"] == rework_batch.id
        assert where["batch_name"].startswith("QC Rework")
        assert where["task"]["task_type"] == "qa"
        assert where["task"]["status"] == "pending"
        assert where["task"]["assigned_to"] is None
        # Finished records carry nothing.
        assert all(r["rework"] is None for rid, r in by_id.items() if rid != rejected.id)

        # A record with no open task shows as stuck.
        rework_task.status = TaskStatus.failed
        await db.commit()
        detail = (await client.get(f"/api/lots/{lot.id}", headers=sup_h)).json()
        where = {r["record_id"]: r for r in detail["records"]}[rejected.id]["rework"]
        assert where["task"] is None and where["batch_id"] == rework_batch.id

        # Internal batch/staff names never reach the customer.
        detail = (await client.get(f"/api/lots/{lot.id}", headers=cust_h)).json()
        assert all("rework" not in r for r in detail["records"])
