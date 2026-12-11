"""Customer QC reviewers correcting a record's data while reviewing it, on
projects that allow it (AQLConfig.qc_agents_can_edit, qc_edit_service): the
record's data and versions, the record's audit trail, the customer QC
supervisor's review (who may still fail an edited field), and the QC
results report."""
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditAction, AuditEntityType, AuditLog
from app.models.batch import Batch
from app.models.document_type import DocumentType
from app.models.lot import LotRecord, LotStatus
from app.models.notification import Notification
from app.models.qc_field_edit import QcFieldEdit
from app.models.record import Record, RecordStatus
from app.models.record_version import RecordVersion, VersionReason
from app.models.task import Task, TaskStatus, TaskType
from app.schemas.task import FieldResultIn
from app.services import customer_qc_report, lot_service, qc_edit_service, task_service
from tests.conftest import decide, submit_qc_batches, token
from tests.test_aql_router import _make_customer_supervisor
from tests.test_defect_classes import TestCustomerQc

QC = TestCustomerQc()
ACCEPT = [FieldResultIn(field_key="surname", status="accepted"), FieldResultIn(field_key="dob", status="accepted")]


async def _sampled_with_tasks(db, seed, *, allow=True):
    seed["aql_config"].qc_agents_can_edit = allow
    lot, _ = await QC._sample(db, seed)
    doc_type = (await db.execute(
        select(DocumentType).join(Batch, Batch.document_type_id == DocumentType.id)
        .join(Record, Record.batch_id == Batch.id).join(LotRecord, LotRecord.record_id == Record.id)
        .where(LotRecord.lot_id == lot.id).limit(1)
    )).scalar_one()
    sampled = sorted((await db.execute(
        select(LotRecord.record_id).where(LotRecord.lot_id == lot.id, LotRecord.is_sampled == True)  # noqa: E712
    )).scalars().all())
    await lot_service.create_qc_batches(
        db, lot_id=lot.id, project_id=lot.project_id, document_type_id=doc_type.id,
        assignments=[{"agent_id": seed["qc_agent"].id, "record_ids": sampled}],
        supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
    )
    await db.flush()
    tasks = (await db.execute(
        select(Task).where(Task.record_id.in_(sampled), Task.task_type == TaskType.qc).order_by(Task.record_id)
    )).scalars().all()
    return lot, list(tasks)


async def _start(db, task):
    task.status, task.started_at = TaskStatus.in_progress, datetime.now(timezone.utc)
    await db.flush()


def _kw(seed, task):
    return dict(task_id=task.id, user_id=seed["qc_agent"].id, tenant_id=seed["tenant"].id)


async def _review_all(db, seed, tasks, edits: dict[int, dict] | None = None, fails: dict[int, list] | None = None):
    """Pass every task; task i sends edits[i] as its data, or fails with fails[i]."""
    edits, fails = edits or {}, fails or {}
    for i, task in enumerate(tasks):
        await _start(db, task)
        record = await db.get(Record, task.record_id)
        data = {**record.indexed_data, **edits[i]} if i in edits else None
        if i in fails:
            await task_service.fail_task(db, reason="defect", field_results=fails[i], indexed_data=data, **_kw(seed, task))
        else:
            await task_service.complete_task(db, field_results=ACCEPT, indexed_data=data, **_kw(seed, task))
    await db.flush()


async def _edit_events(db, record_id):
    return (await db.execute(
        select(AuditLog).where(
            AuditLog.entity_type == AuditEntityType.record, AuditLog.entity_id == record_id,
            AuditLog.action == AuditAction.qc_field_edited,
        ).order_by(AuditLog.id)
    )).scalars().all()


class TestChangedFields:
    SCHEMA = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "caveators": {"type": "array", "items": {"type": "object", "properties": {
                "name": {"type": "string"}, "address": {"type": "string"},
            }}},
        },
    }

    def test_plain_field(self):
        assert qc_edit_service.changed_fields(self.SCHEMA, {"name": "A"}, {"name": "B"}) == ["name"]

    def test_empty_values_are_the_same(self):
        assert qc_edit_service.changed_fields(self.SCHEMA, {"name": None}, {"name": ""}) == []

    def test_first_list_entry_counts_its_parts_not_the_list(self):
        new = {"caveators": [{"name": "X", "address": ""}]}
        assert qc_edit_service.changed_fields(self.SCHEMA, {"caveators": []}, new) == ["caveators/0/name"]

    def test_entry_part(self):
        old = {"caveators": [{"name": "X", "address": "1 Rd"}]}
        new = {"caveators": [{"name": "X", "address": "2 Rd"}]}
        assert qc_edit_service.changed_fields(self.SCHEMA, old, new) == ["caveators/0/address"]

    def test_keys_outside_the_schema_are_kept(self):
        merged = qc_edit_service.merge_schema_fields(self.SCHEMA, {"name": "A", "_ocr": 1}, {"name": "B", "_ocr": 2})
        assert merged == {"name": "B", "_ocr": 1}


class TestEdits:
    async def test_refused_when_the_project_does_not_allow_it(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed, allow=False)
        await _start(db, tasks[0])
        with pytest.raises(HTTPException) as e:
            await task_service.complete_task(
                db, field_results=ACCEPT, indexed_data={"surname": "Changed", "dob": "2000-01-01"}, **_kw(seed, tasks[0]),
            )
        assert e.value.status_code == 403

    async def test_unchanged_data_is_not_an_edit(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed, allow=False)
        await _start(db, tasks[0])
        record = await db.get(Record, tasks[0].record_id)
        version = record.current_version
        await task_service.complete_task(
            db, field_results=ACCEPT, indexed_data=dict(record.indexed_data), **_kw(seed, tasks[0]),
        )
        assert record.current_version == version
        assert (await db.execute(select(QcFieldEdit))).scalars().all() == []

    async def test_edit_updates_the_record_its_versions_and_history(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        record = await db.get(Record, tasks[0].record_id)
        before = record.indexed_data["surname"]
        version = record.current_version
        await _start(db, tasks[0])
        await task_service.complete_task(
            db, field_results=ACCEPT, indexed_data={**record.indexed_data, "surname": "Corrected"}, **_kw(seed, tasks[0]),
        )
        assert record.indexed_data["surname"] == "Corrected"
        assert record.status == RecordStatus.qc_passed
        assert record.current_version == version + 1
        snap = (await db.execute(
            select(RecordVersion).where(RecordVersion.record_id == record.id).order_by(RecordVersion.id.desc())
        )).scalars().first()
        assert snap.reason == VersionReason.qc_correction and snap.indexed_data["surname"] == "Corrected"
        assert snap.created_by == seed["qc_agent"].id
        [edit] = (await db.execute(select(QcFieldEdit))).scalars().all()
        assert (edit.field_key, edit.value_before, edit.value_after) == ("surname", before, "Corrected")
        assert (edit.lot_id, edit.qc_round, edit.edited_by) == (lot.id, 1, seed["qc_agent"].id)
        [event] = await _edit_events(db, record.id)
        assert event.performed_by == seed["qc_agent"].id
        assert event.old_value == {"field_key": "surname", "value": before}
        assert event.new_value == {"field_key": "surname", "value": "Corrected"}
        assert event.metadata_["label"] == "Surname" and event.metadata_["lot_id"] == lot.id

    async def test_changing_it_back_removes_the_edit_but_keeps_the_history(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        record = await db.get(Record, tasks[0].record_id)
        original = dict(record.indexed_data)
        await _start(db, tasks[0])
        await task_service.complete_task(
            db, field_results=ACCEPT, indexed_data={**original, "surname": "Corrected"}, **_kw(seed, tasks[0]),
        )
        # Reopened before the QC batch is submitted, and changed again.
        await _start(db, tasks[0])
        await task_service.complete_task(
            db, field_results=ACCEPT, indexed_data={**original, "surname": "Again"}, **_kw(seed, tasks[0]),
        )
        [edit] = (await db.execute(select(QcFieldEdit))).scalars().all()
        assert (edit.value_before, edit.value_after) == (original["surname"], "Again")
        await _start(db, tasks[0])
        await task_service.complete_task(db, field_results=ACCEPT, indexed_data=original, **_kw(seed, tasks[0]))
        assert (await db.execute(select(QcFieldEdit))).scalars().all() == []
        events = await _edit_events(db, record.id)
        assert [e.new_value["value"] for e in events] == ["Corrected", "Again", original["surname"]]
        assert events[-1].metadata_["reverted_to_original"] is True

    async def test_edit_with_a_rejection(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        record = await db.get(Record, tasks[0].record_id)
        await _start(db, tasks[0])
        await task_service.fail_task(
            db, reason="bad dob", field_results=QC._bad("dob", "typo"),
            indexed_data={**record.indexed_data, "surname": "Fixed"}, **_kw(seed, tasks[0]),
        )
        assert record.status == RecordStatus.qc_failed and record.indexed_data["surname"] == "Fixed"
        assert len((await db.execute(select(QcFieldEdit))).scalars().all()) == 1

    async def test_a_required_field_cannot_be_emptied(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        doc_type = (await db.execute(select(DocumentType).join(Batch).where(Batch.id == tasks[0].batch_id))).scalar_one()
        doc_type.json_schema = {**doc_type.json_schema, "required": ["surname"]}
        await db.flush()
        record = await db.get(Record, tasks[0].record_id)
        await _start(db, tasks[0])
        with pytest.raises(HTTPException) as e:
            await task_service.complete_task(
                db, field_results=ACCEPT, indexed_data={**record.indexed_data, "surname": ""}, **_kw(seed, tasks[0]),
            )
        assert e.value.status_code == 422

    async def test_api_fail_carries_the_data(self, client, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        record = await db.get(Record, tasks[0].record_id)
        await _start(db, tasks[0])
        resp = await client.post(
            f"/api/tasks/{tasks[0].id}/fail",
            headers={"Authorization": f"Bearer {token(seed['qc_agent'])}", "X-Portal": "customer"},
            json={
                "reason": "dob wrong",
                "field_results": [f.model_dump() for f in QC._bad("dob", "typo")],
                "indexed_data": {**record.indexed_data, "surname": "Via API"},
            },
        )
        assert resp.status_code == 200, resp.text
        await db.refresh(record)
        assert record.indexed_data["surname"] == "Via API"


class TestSupervisorReview:
    async def test_review_shows_the_edit_and_the_supervisor_can_still_fail_it(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        await _review_all(db, seed, tasks, edits={0: {"surname": "Corrected"}})
        await submit_qc_batches(db, seed, lot)
        assert lot.status == LotStatus.awaiting_decision
        review = await lot_service.get_qc_review(db, lot_id=lot.id, tenant_id=seed["tenant"].id)
        assert review["edited_field_count"] == 1
        rec = next(r for r in review["records"] if r["record_id"] == tasks[0].record_id)
        assert rec["edited_count"] == 1
        surname = next(f for f in rec["fields"] if f["field_key"] == "surname")
        assert surname["edit"]["value_after"] == "Corrected"
        assert surname["edit"]["edited_by"] == seed["qc_agent"].full_name
        assert surname["effective"]["status"] == "accepted"

        # The supervisor overrides the reviewer: the field is non-conforming.
        result = await lot_service.override_qc_mark(
            db, lot_id=lot.id, record_id=tasks[0].record_id, field_key="surname", status="defective",
            error_type="typo", note="The card says Smyth; the correction hides an indexing error",
            user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        assert result["defects_by_class"]["minor"] == 1
        record = await db.get(Record, tasks[0].record_id)
        assert record.status == RecordStatus.qc_failed

        await lot_service.decide_lot(db, lot_id=lot.id, user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id)
        await db.flush()
        report = await customer_qc_report.build(db, lot_id=lot.id, tenant_id=seed["tenant"].id, include_names=True)
        assert (report["edited_field_count"], report["edited_failed_count"], report["edited_record_count"]) == (1, 1, 1)
        [edit] = report["edits"]
        assert edit["record_id"] == tasks[0].record_id and edit["label"] == "Surname"
        assert edit["value_after"] == "Corrected"
        assert edit["result"] == "defective" and edit["failed_by_customer_supervisor"] is True
        assert edit["edited_by"] == seed["qc_agent"].full_name

    async def test_report_for_the_digitizing_team_has_no_names(self, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        await _review_all(db, seed, tasks, edits={2: {"surname": "X"}, 3: {"surname": "Y"}})
        await decide(db, seed, lot)
        report = await customer_qc_report.build(db, lot_id=lot.id, tenant_id=seed["tenant"].id)
        assert report["edited_field_count"] == 2 and report["edited_failed_count"] == 0
        assert all(e["edited_by"] is None and e["result"] == "accepted" for e in report["edits"])


class TestReportAccess:
    async def test_customer_supervisor_reads_the_report(self, client, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        await _review_all(db, seed, tasks, edits={0: {"surname": "Corrected"}})
        await decide(db, seed, lot)
        cust_sup = await _make_customer_supervisor(db, seed)
        await db.flush()
        resp = await client.get(
            f"/api/lots/{lot.id}/customer-qc-results",
            headers={"Authorization": f"Bearer {token(cust_sup)}", "X-Portal": "customer"},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["edited_field_count"] == 1
        assert body["edits"][0]["edited_by"] == seed["qc_agent"].full_name

    async def test_qc_reviewer_cannot(self, client, db: AsyncSession, seed):
        lot, tasks = await _sampled_with_tasks(db, seed)
        await _review_all(db, seed, tasks)
        await decide(db, seed, lot)
        resp = await client.get(
            f"/api/lots/{lot.id}/customer-qc-results",
            headers={"Authorization": f"Bearer {token(seed['qc_agent'])}", "X-Portal": "customer"},
        )
        assert resp.status_code == 403


class TestSetting:
    def _h(self, user, portal="digitizing"):
        return {"Authorization": f"Bearer {token(user)}", "X-Portal": portal}

    async def test_digitizing_team_turns_it_on_and_both_sides_are_told(self, client, db: AsyncSession, seed):
        cust_sup = await _make_customer_supervisor(db, seed)
        await db.flush()
        pid = seed["project"].id
        resp = await client.patch(f"/api/projects/{pid}", headers=self._h(seed["supervisor"]), json={"qc_agents_can_edit": True})
        assert resp.status_code == 200, resp.text
        await db.refresh(seed["aql_config"])
        assert seed["aql_config"].qc_agents_can_edit is True
        event = (await db.execute(select(AuditLog).where(
            AuditLog.entity_type == AuditEntityType.project, AuditLog.action == AuditAction.settings_changed,
        ))).scalars().all()[-1]
        assert event.new_value == {"qc_agents_can_edit": True}
        notes = (await db.execute(select(Notification).where(Notification.kind == "qc_edit_setting_changed"))).scalars().all()
        assert cust_sup.id in {n.user_id for n in notes}
        got = await client.get(f"/api/projects/{pid}/aql", headers=self._h(cust_sup, "customer"))
        assert got.json()["qc_agents_can_edit"] is True

    async def test_customer_cannot_change_it(self, client, db: AsyncSession, seed):
        cust_sup = await _make_customer_supervisor(db, seed)
        await db.flush()
        resp = await client.patch(
            f"/api/projects/{seed['project'].id}/aql", headers=self._h(cust_sup, "customer"),
            json={"qc_agents_can_edit": True},
        )
        assert resp.status_code == 403

    async def test_null_leaves_it_alone(self, client, db: AsyncSession, seed):
        seed["aql_config"].qc_agents_can_edit = True
        await db.flush()
        resp = await client.patch(
            f"/api/projects/{seed['project'].id}", headers=self._h(seed["supervisor"]), json={"qc_agents_can_edit": None},
        )
        assert resp.status_code == 200, resp.text
        await db.refresh(seed["aql_config"])
        assert seed["aql_config"].qc_agents_can_edit is True
