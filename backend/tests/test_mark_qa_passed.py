"""The digitizing supervisor marks records QA passed without a QA review
(record_service.mark_qa_passed, POST /api/records/mark-qa-passed)."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Batch, BatchStatus, Record, RecordStatus, Task, TaskStatus, TaskType
from app.models.audit_log import AuditAction, AuditEntityType, AuditLog
from app.models.record_flag import RecordFlag
from app.services import analytics_service, record_service
from tests.conftest import token
from tests.test_lot_inspections import DE_HEADERS, _make_lot
from tests.test_lot_resubmit import _failed_and_remediated, _inspect_and_release


async def _in_qa(db, seed, assign_to=None):
    """Both seed records indexed and waiting for QA in a qa_review batch."""
    batch = seed["batch"]
    batch.status = BatchStatus.qa_review
    tasks = []
    for r in (seed["record"], seed["record2"]):
        r.status = RecordStatus.qa_pending
        r.indexed_data = {"title": "Doc"}
        t = Task(record_id=r.id, batch_id=batch.id, task_type=TaskType.qa, status=TaskStatus.pending,
                 assigned_to=assign_to)
        db.add(t)
        tasks.append(t)
    await db.flush()
    return tasks


async def _mark(db, seed, record, reason="QA backlog; checked by supervisor"):
    return await record_service.mark_qa_passed(
        db, record_id=record.id, supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id, reason=reason,
    )


class TestMarkQaPassed:
    async def test_waiting_record_passes_and_qa_task_completes_in_supervisors_name(self, db: AsyncSession, seed):
        tasks = await _in_qa(db, seed, assign_to=seed["qa_staff"].id)
        record = await _mark(db, seed, seed["record"])
        assert record.status == RecordStatus.qa_passed
        await db.refresh(tasks[0])
        assert tasks[0].status == TaskStatus.completed
        assert tasks[0].assigned_to == seed["supervisor"].id

        event = (await db.execute(select(AuditLog).where(
            AuditLog.entity_type == AuditEntityType.record, AuditLog.entity_id == record.id,
            AuditLog.action == AuditAction.marked_qa_passed,
        ))).scalar_one()
        assert event.performed_by == seed["supervisor"].id
        assert event.old_value == {"status": "qa_pending"}
        assert event.metadata_["reason"] == "QA backlog; checked by supervisor"
        assert event.metadata_["tasks_closed"] == [tasks[0].id]

        # The QA agent's figures aren't touched: no failed task of theirs.
        stats = await analytics_service.staff_productivity(db, project_id=seed["project"].id)
        qa = next((s for s in stats if s["user_id"] == seed["qa_staff"].id), None)
        assert qa is None or qa.get("error_rate", 0) == 0

    async def test_batch_completes_with_its_last_record(self, db: AsyncSession, seed):
        await _in_qa(db, seed)
        await _mark(db, seed, seed["record"])
        await db.refresh(seed["batch"])
        assert seed["batch"].status == BatchStatus.qa_review
        await _mark(db, seed, seed["record2"])
        await db.refresh(seed["batch"])
        assert seed["batch"].status == BatchStatus.complete

    async def test_record_qa_sent_back_closes_the_reindex_task_unassigned(self, db: AsyncSession, seed):
        tasks = await _in_qa(db, seed)
        record = seed["record"]
        tasks[0].status = TaskStatus.failed
        record.status = RecordStatus.qa_failed
        reindex = Task(record_id=record.id, batch_id=seed["batch"].id, task_type=TaskType.indexing,
                       status=TaskStatus.pending, assigned_to=seed["indexer"].id)
        db.add(reindex)
        await db.flush()

        await _mark(db, seed, record)
        assert record.status == RecordStatus.qa_passed
        await db.refresh(reindex)
        assert reindex.status == TaskStatus.failed and reindex.assigned_to is None

    @pytest.mark.parametrize("status,words", [
        (RecordStatus.pending, "only records waiting for QA"),
        (RecordStatus.indexed, "only records waiting for QA"),
        (RecordStatus.qa_passed, "already passed QA"),
        (RecordStatus.qc_failed, "customer rejected it"),
    ])
    async def test_other_statuses_refused(self, db: AsyncSession, seed, status, words):
        await _in_qa(db, seed)
        seed["record"].status = status
        await db.flush()
        with pytest.raises(HTTPException) as exc:
            await _mark(db, seed, seed["record"])
        assert exc.value.status_code == 409 and words in exc.value.detail

    async def test_reason_required(self, db: AsyncSession, seed):
        await _in_qa(db, seed)
        with pytest.raises(HTTPException) as exc:
            await _mark(db, seed, seed["record"], reason="  ")
        assert exc.value.status_code == 422

    async def test_task_in_progress_refused(self, db: AsyncSession, seed):
        tasks = await _in_qa(db, seed, assign_to=seed["qa_staff"].id)
        tasks[0].status = TaskStatus.in_progress
        await db.flush()
        with pytest.raises(HTTPException) as exc:
            await _mark(db, seed, seed["record"])
        assert exc.value.status_code == 409 and "QA Staff" in exc.value.detail

    async def test_flagged_record_refused(self, db: AsyncSession, seed):
        await _in_qa(db, seed)
        db.add(RecordFlag(tenant_id=seed["tenant"].id, project_id=seed["project"].id, record_id=seed["record"].id,
                          batch_id=seed["batch"].id, reason="smudged", raised_by=seed["qa_staff"].id))
        await db.flush()
        with pytest.raises(HTTPException) as exc:
            await _mark(db, seed, seed["record"])
        assert exc.value.status_code == 409 and "flagged" in exc.value.detail

    async def test_missing_required_field_refused(self, db: AsyncSession, seed):
        await _in_qa(db, seed)
        seed["doc_type"].json_schema = {
            "type": "object", "properties": {"title": {"type": "string"}, "volume": {"type": "string"}},
            "required": ["volume"],
        }
        await db.flush()
        with pytest.raises(HTTPException) as exc:
            await _mark(db, seed, seed["record"])
        assert exc.value.status_code == 422 and "required fields" in exc.value.detail

    async def test_lot_with_customer_refused(self, db: AsyncSession, seed):
        lot, records = await _make_lot(db, seed, num_records=2)
        await _inspect_and_release(db, seed, lot)
        await db.refresh(records[0])
        records[0].status = RecordStatus.qa_pending  # as if stranded
        await db.flush()
        with pytest.raises(HTTPException) as exc:
            await _mark(db, seed, records[0])
        assert exc.value.status_code == 409 and "with the customer" in exc.value.detail


class TestEndpoint:
    async def test_supervisor_marks_several_all_or_nothing(self, client, db: AsyncSession, seed):
        await _in_qa(db, seed)
        seed["record2"].status = RecordStatus.qa_passed
        await db.commit()
        sup = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": DE_HEADERS}
        body = {"record_ids": [seed["record"].id, seed["record2"].id], "reason": "checked"}
        r = await client.post("/api/records/mark-qa-passed", json=body, headers=sup)
        assert r.status_code == 409
        await db.refresh(seed["record"])
        assert seed["record"].status == RecordStatus.qa_pending  # rolled back

        r = await client.post("/api/records/mark-qa-passed",
                              json={"record_ids": [seed["record"].id], "reason": "checked"}, headers=sup)
        assert r.status_code == 200, r.text
        assert r.json()[0]["status"] == "qa_passed"

    async def test_staff_refused(self, client, db: AsyncSession, seed):
        await _in_qa(db, seed)
        await db.commit()
        h = {"Authorization": f"Bearer {token(seed['qa_staff'])}", "X-Portal": DE_HEADERS}
        r = await client.post("/api/records/mark-qa-passed",
                              json={"record_ids": [seed["record"].id], "reason": "x"}, headers=h)
        assert r.status_code == 403
