"""QC Rework batches get the record's cabinet (the customer's QC batch has
none), so they show in Cabinet Assignment, the screen that assigns a
batch's QA; and the migration backfill gives existing ones theirs."""
import importlib.util
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.batch import Batch, BatchType
from app.models.record import Record, RecordStatus
from app.models.task import Task, TaskStatus, TaskType
from app.services import record_service
from tests.conftest import token
from tests.test_lot_inspections import DE_HEADERS
from tests.test_lot_resubmit import _failed_and_remediated


async def _rejected_and_rework_batch(db, records):
    for r in records:
        await db.refresh(r)
    rejected = next(r for r in records if r.status == RecordStatus.qc_failed)
    task = (await db.execute(select(Task).where(
        Task.record_id == rejected.id, Task.task_type == TaskType.qa, Task.status == TaskStatus.pending,
    ))).scalar_one()
    return rejected, await db.get(Batch, task.batch_id)


def _backfill_sql() -> str:
    path = Path(__file__).parent.parent / "alembic" / "versions" / "d4a8b2c6e0f1_rework_batch_cabinet.py"
    spec = importlib.util.spec_from_file_location("rework_batch_cabinet", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.BACKFILL_SQL


class TestReworkBatchCabinet:
    async def test_qc_rework_batch_takes_the_records_cabinet(self, db: AsyncSession, seed):
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        rejected, rework = await _rejected_and_rework_batch(db, records)
        assert rework.name.startswith("QC Rework")
        assert rejected.cabinet_id is not None
        assert rework.cabinet_id == rejected.cabinet_id
        # The customer's QC batch itself still has none.
        qc_batches = (await db.execute(select(Batch).where(Batch.batch_type == BatchType.qc))).scalars().all()
        assert qc_batches and all(b.cabinet_id is None for b in qc_batches)

    async def test_requeue_from_an_old_cabinetless_rework_batch(self, db: AsyncSession, seed):
        """A rework batch made before the fix has no cabinet; a Supervisor
        QA Recheck made from it takes the record's instead."""
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        rejected, rework = await _rejected_and_rework_batch(db, records)
        rework.cabinet_id = None
        await db.flush()
        record = await record_service.requeue_record(
            db, record_id=rejected.id, target="qa", supervisor_id=seed["supervisor"].id,
            tenant_id=seed["tenant"].id, note="check again",
        )
        recheck = await db.get(Batch, record.batch_id)
        assert recheck.name.startswith("Supervisor QA Recheck")
        assert recheck.cabinet_id == rejected.cabinet_id

    async def test_cabinet_assignment_lists_it_with_the_unassigned_warning(self, client, db: AsyncSession, seed):
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        rejected, rework = await _rejected_and_rework_batch(db, records)
        await db.commit()
        sup = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": DE_HEADERS}
        batches = (await client.get(f"/api/projects/{seed['project'].id}/batches", headers=sup)).json()
        row = next(b for b in batches if b["id"] == rework.id)
        # The page filters on the cabinet; the row carries what its warning needs.
        assert row["cabinet_id"] == rejected.cabinet_id
        assert row["status"] == "qa_review" and row["unassigned_qa_count"] == 1


class TestBackfill:
    async def test_fills_cabinetless_rework_batches_only(self, db: AsyncSession, seed):
        lot, records, _, _ = await _failed_and_remediated(db, seed)
        rejected, rework = await _rejected_and_rework_batch(db, records)
        cabinet = rejected.cabinet_id
        rework.cabinet_id = None  # as rework batches were before the fix
        # An indexing batch whose tasks span two cabinets stays as it is.
        other = (await db.execute(select(Record).where(
            Record.id != rejected.id, Record.cabinet_id.is_not(None)))).scalars().first()
        mixed = Batch(project_id=rework.project_id, document_type_id=rework.document_type_id,
                      name="mixed", batch_type=BatchType.indexing, status=rework.status)
        db.add(mixed)
        await db.flush()
        other_cabinet = other.cabinet_id
        other.cabinet_id = cabinet + 1000 if other_cabinet == cabinet else other_cabinet
        db.add_all([
            Task(record_id=rejected.id, batch_id=mixed.id, task_type=TaskType.qa, status=TaskStatus.completed),
            Task(record_id=other.id, batch_id=mixed.id, task_type=TaskType.qa, status=TaskStatus.completed),
        ])
        await db.flush()

        await db.execute(text(_backfill_sql()))
        await db.flush()
        for b in (rework, mixed):
            await db.refresh(b)
        assert rework.cabinet_id == cabinet
        assert mixed.cabinet_id is None
        # Customer QC batches are untouched.
        qc_batches = (await db.execute(select(Batch).where(Batch.batch_type == BatchType.qc))).scalars().all()
        assert all(b.cabinet_id is None for b in qc_batches)
