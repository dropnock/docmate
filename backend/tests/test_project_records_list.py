"""Project-wide, status-filterable record list for supervisor review
(record_service.list_project_records, attach_task_attribution)."""
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cabinet, Record, RecordStatus, Task, TaskStatus, TaskType
from app.services import record_service, task_service


class TestListProjectRecords:
    async def test_resolves_project_via_batch_when_no_cabinet(self, db: AsyncSession, seed):
        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename=None, limit=100, offset=0,
        )
        assert {r.id for r in records} == {seed["record"].id, seed["record2"].id}
        assert total == 2

    async def test_resolves_project_via_cabinet_for_unassigned_record(self, db: AsyncSession, seed):
        cabinet = Cabinet(tenant_id=seed["tenant"].id, project_id=seed["project"].id, name="Intake Cabinet")
        db.add(cabinet)
        await db.flush()
        unassigned = Record(cabinet_id=cabinet.id, status=RecordStatus.pending, current_version=1)
        db.add(unassigned)
        await db.flush()

        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename=None, limit=100, offset=0,
        )
        assert unassigned.id in {r.id for r in records}
        assert total == 3

    async def test_status_filter(self, db: AsyncSession, seed):
        seed["record"].status = RecordStatus.qa_failed
        seed["record2"].status = RecordStatus.indexed
        await db.flush()

        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=[RecordStatus.qa_failed], filename=None, limit=100, offset=0,
        )
        assert {r.id for r in records} == {seed["record"].id}
        assert total == 1

    async def test_pagination(self, db: AsyncSession, seed):
        first_page, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename=None, limit=1, offset=0,
        )
        second_page, total2 = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename=None, limit=1, offset=1,
        )
        assert len(first_page) == 1
        assert len(second_page) == 1
        assert first_page[0].id != second_page[0].id
        assert total == total2 == 2

    async def test_other_project_scoping(self, db: AsyncSession, seed):
        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id + 999, statuses=None, filename=None, limit=100, offset=0,
        )
        assert records == []
        assert total == 0

    async def test_filename_search_matches_without_typing_extension(self, db: AsyncSession, seed):
        seed["record"].original_filename = "Invoice123.pdf"
        seed["record2"].original_filename = "Receipt456.tiff"
        await db.flush()

        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename="invoice123", limit=100, offset=0,
        )
        assert {r.id for r in records} == {seed["record"].id}
        assert total == 1

    async def test_filename_search_is_case_insensitive_substring(self, db: AsyncSession, seed):
        seed["record"].original_filename = "Deed_Of_Trust_2024.pdf"
        await db.flush()

        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename="of_trust", limit=100, offset=0,
        )
        assert {r.id for r in records} == {seed["record"].id}

    async def test_filename_search_falls_back_to_source_identifier(self, db: AsyncSession, seed):
        seed["record"].original_filename = None
        seed["record"].source_identifier = "scan-batch-42"
        await db.flush()

        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename="batch-42", limit=100, offset=0,
        )
        assert {r.id for r in records} == {seed["record"].id}

    async def test_filename_search_no_match_returns_empty(self, db: AsyncSession, seed):
        seed["record"].original_filename = "Invoice123.pdf"
        await db.flush()

        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename="nonexistent", limit=100, offset=0,
        )
        assert records == []
        assert total == 0


class TestAttachTaskAttribution:
    async def test_resolves_most_recent_indexer_and_qa_reviewer(self, db: AsyncSession, seed):
        idx_task = await task_service.assign_task(
            db, record_id=seed["record"].id, batch_id=seed["batch"].id,
            task_type=TaskType.indexing, agent_id=seed["indexer"].id,
            supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        await db.flush()
        await task_service.start_task(db, task_id=idx_task.id, user_id=seed["indexer"].id, tenant_id=seed["tenant"].id)
        await task_service.complete_task(
            db, task_id=idx_task.id, user_id=seed["indexer"].id,
            tenant_id=seed["tenant"].id, indexed_data={"title": "A"},
        )

        qa_task = await task_service.assign_task(
            db, record_id=seed["record"].id, batch_id=seed["batch"].id,
            task_type=TaskType.qa, agent_id=seed["qa_staff"].id,
            supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        await db.flush()
        await task_service.start_task(db, task_id=qa_task.id, user_id=seed["qa_staff"].id, tenant_id=seed["tenant"].id)
        await task_service.complete_task(
            db, task_id=qa_task.id, user_id=seed["qa_staff"].id, tenant_id=seed["tenant"].id,
        )
        await db.flush()

        record = await db.get(Record, seed["record"].id)
        await record_service.attach_task_attribution(db, [record])

        assert record.indexed_by_id == seed["indexer"].id
        assert record.indexed_by_name == seed["indexer"].full_name
        assert record.qa_by_id == seed["qa_staff"].id
        assert record.qa_by_name == seed["qa_staff"].full_name

    async def test_no_completed_tasks_yields_none(self, db: AsyncSession, seed):
        record = await db.get(Record, seed["record2"].id)
        await record_service.attach_task_attribution(db, [record])
        assert record.indexed_by_id is None
        assert record.indexed_by_name is None
        assert record.qa_by_id is None
        assert record.qa_by_name is None

    async def test_empty_list_is_a_noop(self, db: AsyncSession, seed):
        await record_service.attach_task_attribution(db, [])  # must not raise


class TestLotFilter:
    """Review & Requeue picks records by lot: lot_id filters the list and every
    row carries its lot (record_service.attach_lot)."""

    async def _lot(self, db, seed, records):
        from app.models.lot import Lot, LotRecord, LotStatus

        lot = Lot(tenant_id=seed["tenant"].id, project_id=seed["project"].id, name="LT-1", status=LotStatus.draft)
        db.add(lot)
        await db.flush()
        db.add_all([LotRecord(lot_id=lot.id, record_id=r.id) for r in records])
        await db.flush()
        return lot

    async def test_lot_filter(self, db: AsyncSession, seed):
        lot = await self._lot(db, seed, [seed["record"]])
        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=None, filename=None, limit=100, offset=0, lot_id=lot.id,
        )
        assert [r.id for r in records] == [seed["record"].id]
        assert total == 1

    async def test_lot_filter_combines_with_status(self, db: AsyncSession, seed):
        lot = await self._lot(db, seed, [seed["record"], seed["record2"]])
        seed["record"].status = RecordStatus.qa_failed
        seed["record2"].status = RecordStatus.indexed
        await db.flush()
        records, total = await record_service.list_project_records(
            db, project_id=seed["project"].id, statuses=[RecordStatus.indexed], filename=None,
            limit=100, offset=0, lot_id=lot.id,
        )
        assert [r.id for r in records] == [seed["record2"].id]
        assert total == 1

    async def test_api_filters_and_names_the_lot(self, db: AsyncSession, seed, client):
        from tests.conftest import token

        lot = await self._lot(db, seed, [seed["record2"]])
        await db.commit()
        headers = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": "digitizing"}
        r = await client.get(f"/api/projects/{seed['project'].id}/records", params={"lot_id": lot.id}, headers=headers)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["total"] == 1
        assert body["items"][0]["id"] == seed["record2"].id
        assert body["items"][0]["lot_id"] == lot.id
        assert body["items"][0]["lot_name"] == "LT-1"

        r = await client.get(f"/api/projects/{seed['project'].id}/records", headers=headers)
        by_id = {i["id"]: i for i in r.json()["items"]}
        assert by_id[seed["record"].id]["lot_name"] is None
        assert by_id[seed["record2"].id]["lot_name"] == "LT-1"
