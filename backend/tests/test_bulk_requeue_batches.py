"""Bulk requeue to QA into a chosen number of batches
(record_service.bulk_requeue_records batch_count)."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Batch, BatchStatus, Cabinet, Record, RecordStatus, Task, TaskStatus, TaskType
from app.services import record_service
from tests.conftest import token


async def _records(db, seed, n, *, cabinet=None, doc_type_id=None):
    """n qa_passed records in a fresh indexing batch (of the given cabinet)."""
    if cabinet is None:
        cabinet = Cabinet(tenant_id=seed["tenant"].id, project_id=seed["project"].id, name="Cab")
        db.add(cabinet)
        await db.flush()
    batch = Batch(
        project_id=seed["project"].id, cabinet_id=cabinet.id,
        document_type_id=doc_type_id or seed["doc_type"].id, name="Src", status=BatchStatus.complete,
    )
    db.add(batch)
    await db.flush()
    recs = [Record(batch_id=batch.id, cabinet_id=cabinet.id, status=RecordStatus.qa_passed, current_version=2)
            for _ in range(n)]
    db.add_all(recs)
    await db.flush()
    return recs, cabinet


async def _requeue(db, seed, recs, count):
    return await record_service.bulk_requeue_records(
        db, record_ids=[r.id for r in recs], target="qa", supervisor_id=seed["supervisor"].id,
        tenant_id=seed["tenant"].id, note="recheck", batch_count=count,
    )


async def _batches(db, recs):
    ids = sorted({r.batch_id for r in recs})
    return (await db.execute(select(Batch).where(Batch.id.in_(ids)).order_by(Batch.id))).scalars().all()


class TestBatchCount:
    async def test_one_batch_for_all(self, db: AsyncSession, seed):
        recs, cab = await _records(db, seed, 7)
        out = await _requeue(db, seed, recs, 1)
        batches = await _batches(db, out)
        assert len(batches) == 1
        b = batches[0]
        assert b.status == BatchStatus.qa_review and b.cabinet_id == cab.id
        assert b.name == f"Supervisor QA Recheck {b.id} — 7 records"
        assert all(r.status == RecordStatus.qa_pending for r in out)
        tasks = (await db.execute(select(Task).where(Task.batch_id == b.id))).scalars().all()
        assert len(tasks) == 7 and all(t.task_type == TaskType.qa and t.status == TaskStatus.pending for t in tasks)

    async def test_split_evenly(self, db: AsyncSession, seed):
        recs, _ = await _records(db, seed, 10)
        out = await _requeue(db, seed, recs, 3)
        batches = await _batches(db, out)
        sizes = sorted(sum(1 for r in out if r.batch_id == b.id) for b in batches)
        assert sizes == [3, 3, 4]

    async def test_capped_at_record_count(self, db: AsyncSession, seed):
        recs, _ = await _records(db, seed, 2)
        out = await _requeue(db, seed, recs, 5)
        batches = await _batches(db, out)
        assert len(batches) == 2
        assert {b.name for b in batches} == {
            f"Supervisor QA Recheck {r.batch_id} — Record {r.id}" for r in out
        }

    async def test_one_batch_per_cabinet_at_least(self, db: AsyncSession, seed):
        a, _ = await _records(db, seed, 6)
        b, _ = await _records(db, seed, 2)
        out = await _requeue(db, seed, a + b, 1)
        batches = await _batches(db, out)
        assert len(batches) == 2
        for batch in batches:
            cabinets = {r.cabinet_id for r in out if r.batch_id == batch.id}
            assert cabinets == {batch.cabinet_id}

    async def test_extra_batches_go_to_bigger_group(self, db: AsyncSession, seed):
        a, _ = await _records(db, seed, 8)
        b, _ = await _records(db, seed, 2)
        out = await _requeue(db, seed, a + b, 3)
        a_batches = {r.batch_id for r in out if r.id in {x.id for x in a}}
        b_batches = {r.batch_id for r in out if r.id in {x.id for x in b}}
        assert len(a_batches) == 2 and len(b_batches) == 1

    async def test_without_count_one_batch_per_record(self, db: AsyncSession, seed):
        recs, _ = await _records(db, seed, 3)
        out = await _requeue(db, seed, recs, None)
        assert len({r.batch_id for r in out}) == 3

    async def test_refusal_changes_nothing(self, db: AsyncSession, seed):
        recs, _ = await _records(db, seed, 3)
        stray = Record(cabinet_id=recs[0].cabinet_id, status=RecordStatus.qa_passed, current_version=1)  # no batch
        db.add(stray)
        await db.flush()
        before = {r.id: r.batch_id for r in recs}
        with pytest.raises(HTTPException):
            await _requeue(db, seed, recs + [stray], 1)
        assert {r.id: r.batch_id for r in recs} == before
        assert all(r.status == RecordStatus.qa_passed for r in recs)

    async def test_api(self, db: AsyncSession, seed, client):
        recs, _ = await _records(db, seed, 5)
        await db.commit()
        headers = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": "digitizing"}
        body = {"record_ids": [r.id for r in recs], "target": "qa", "batch_count": 2}
        r = await client.post("/api/records/requeue", json=body, headers=headers)
        assert r.status_code == 200, r.text
        assert len({i["batch_id"] for i in r.json()}) == 2
        r = await client.post("/api/records/requeue", json={**body, "batch_count": 0}, headers=headers)
        assert r.status_code == 422
