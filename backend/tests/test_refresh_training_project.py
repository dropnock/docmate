"""scripts/refresh_training_project.py — clean out a training project and
copy qa_passed records (data + image) into it. The helpers are exercised
against the test DB with S3 faked in memory, the same way
test_wipe_project_data.py does; main() itself opens the app's own session."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cabinet import Cabinet
from app.models.project import Project
from app.models.record import Record, RecordStatus
from scripts import refresh_training_project as refresh
from scripts import wipe_project_data as wipe


async def _world(db: AsyncSession, seed):
    source = seed["project"]
    source.s3_bucket_name = "src-bucket"
    training = Project(
        tenant_id=seed["tenant"].id, digitizing_org_id=source.digitizing_org_id,
        customer_org_id=source.customer_org_id, name="Training", s3_bucket_name="train-bucket",
    )
    db.add(training)
    await db.flush()
    src_cab = Cabinet(tenant_id=seed["tenant"].id, project_id=source.id, name="Source")
    train_cab = Cabinet(tenant_id=seed["tenant"].id, project_id=training.id, name="Train")
    db.add_all([src_cab, train_cab])
    await db.flush()
    passed = [
        Record(cabinet_id=src_cab.id, status=RecordStatus.qa_passed, current_version=3,
               file_reference=f"projects/{source.id}/cabinets/{src_cab.id}/u{i}/card{i}.png",
               original_filename=f"card{i}.png", source_identifier=f"card{i}", indexed_data={"n": i})
        for i in range(3)
    ]
    other = Record(cabinet_id=src_cab.id, status=RecordStatus.indexed, current_version=2,
                   file_reference="x/not-passed.png")
    old = Record(cabinet_id=train_cab.id, status=RecordStatus.pending, current_version=1,
                 file_reference=f"projects/{training.id}/cabinets/{train_cab.id}/old/old.png")
    db.add_all([*passed, other, old])
    await db.commit()
    return {"source": source, "training": training, "train_cab": train_cab, "passed": passed, "old": old}


class _FakeS3:
    def __init__(self):
        self.objects = {}
        self.deleted = []

    def install(self, monkeypatch):
        s3 = refresh.s3_service

        async def get_bytes(bucket, key):
            return self.objects.get((bucket, key), b"img:" + key.encode())

        async def content_type(bucket, key):
            return "image/png"

        async def put_bytes(bucket, key, data, ctype):
            self.objects[(bucket, key)] = data

        async def delete(bucket, key):
            self.deleted.append((bucket, key))

        monkeypatch.setattr(s3, "get_object_bytes", get_bytes)
        monkeypatch.setattr(s3, "resolve_content_type", content_type)
        monkeypatch.setattr(s3, "put_object_bytes", put_bytes)
        monkeypatch.setattr(s3, "delete_object", delete)


class TestRefresh:
    async def test_wipe_then_copy_qa_passed_into_training_cabinet(self, db: AsyncSession, seed, monkeypatch):
        w = await _world(db, seed)
        fake = _FakeS3()
        fake.install(monkeypatch)

        assert await refresh._count_copyable(db, w["source"]) == {
            RecordStatus.qa_passed: 3, RecordStatus.indexed: 1,
        }

        scope = await wipe._gather_scope(db, w["training"])
        assert scope["record_ids"] == [w["old"].id]
        await wipe._delete_db_rows(db, scope)
        await db.commit()
        await wipe._delete_s3_objects(w["training"], scope)
        assert ("train-bucket", w["old"].file_reference) in fake.deleted

        records = await refresh._select_source_records(db, w["source"], limit=2, order="newest")
        assert [r.id for r in records] == [w["passed"][2].id, w["passed"][1].id]
        copied, failures = await refresh._copy_records(
            db, records, target_project=w["training"], cabinet=w["train_cab"],
        )
        assert failures == [] and len(copied) == 2

        rows = list((await db.execute(
            select(Record).where(Record.cabinet_id == w["train_cab"].id).order_by(Record.id)
        )).scalars().all())
        assert len(rows) == 2
        for row, src in zip(rows, [w["passed"][2], w["passed"][1]]):
            assert row.status == RecordStatus.qa_passed and row.batch_id is None
            assert row.indexed_data == src.indexed_data and row.source_identifier == src.source_identifier
            assert row.current_version == 1
            assert row.file_reference.startswith(f"projects/{w['training'].id}/cabinets/{w['train_cab'].id}/")
            assert fake.objects[("train-bucket", row.file_reference)] == b"img:" + src.file_reference.encode()
        # Source records are untouched.
        assert (await db.get(Record, w["passed"][0].id)).status == RecordStatus.qa_passed

    async def test_copy_failure_is_reported_and_others_continue(self, db: AsyncSession, seed, monkeypatch):
        w = await _world(db, seed)
        fake = _FakeS3()
        fake.install(monkeypatch)
        real_get = refresh.s3_service.get_object_bytes

        async def flaky(bucket, key):
            if key.endswith("card1.png"):
                raise RuntimeError("boom")
            return await real_get(bucket, key)

        monkeypatch.setattr(refresh.s3_service, "get_object_bytes", flaky)
        records = await refresh._select_source_records(db, w["source"], limit=10, order="oldest")
        copied, failures = await refresh._copy_records(
            db, records, target_project=w["training"], cabinet=w["train_cab"],
        )
        assert len(copied) == 2
        assert failures == [{"source_record_id": w["passed"][1].id, "error": "boom"}]

    async def test_copies_indexed_records_keeping_their_status(self, db: AsyncSession, seed, monkeypatch):
        w = await _world(db, seed)
        _FakeS3().install(monkeypatch)
        both = (RecordStatus.qa_passed, RecordStatus.indexed)
        only_indexed = await refresh._select_source_records(
            db, w["source"], limit=10, order="oldest", statuses=(RecordStatus.indexed,),
        )
        assert [r.status for r in only_indexed] == [RecordStatus.indexed]
        records = await refresh._select_source_records(db, w["source"], limit=10, order="oldest", statuses=both)
        assert len(records) == 4
        copied, failures = await refresh._copy_records(
            db, records, target_project=w["training"], cabinet=w["train_cab"],
        )
        assert failures == []
        assert sorted(c["status"] for c in copied) == ["indexed", "qa_passed", "qa_passed", "qa_passed"]
        new_ids = [c["training_record_id"] for c in copied]
        rows = list((await db.execute(select(Record).where(Record.id.in_(new_ids)))).scalars())
        assert sorted(r.status.value for r in rows) == ["indexed", "qa_passed", "qa_passed", "qa_passed"]

    def test_status_prompt(self, monkeypatch):
        counts = {RecordStatus.qa_passed: 5, RecordStatus.indexed: 2}
        answers = iter(["", "9", "2", "3"])
        monkeypatch.setattr("builtins.input", lambda _p: next(answers))
        assert refresh._prompt_statuses(counts) == (RecordStatus.qa_passed,)
        assert refresh._prompt_statuses(counts) == (RecordStatus.indexed,)
        assert refresh._prompt_statuses(counts) == (RecordStatus.qa_passed, RecordStatus.indexed)

    def test_count_prompt_defaults_to_1000(self, monkeypatch):
        answers = iter(["", ])
        monkeypatch.setattr("builtins.input", lambda _p: next(answers))
        assert refresh._prompt_count(1000) == 1000
        answers2 = iter(["abc", "0", "250"])
        monkeypatch.setattr("builtins.input", lambda _p: next(answers2))
        assert refresh._prompt_count(1000) == 250


# ── Copies are batched under a document type, so they can be assigned ──

from app.models.batch import Batch, BatchStatus  # noqa: E402
from app.models.document_type import DocumentType  # noqa: E402
from app.models.lot import Lot, LotRecord, LotStatus  # noqa: E402
from app.models.lot_inspection import LotInspectionItem  # noqa: E402
from app.models.shift import ShiftRole, UserProjectAssignment  # noqa: E402
from app.models.task import Task, TaskStatus, TaskType  # noqa: E402
from app.services import batch_service, lot_inspection_service  # noqa: E402

CAVEAT = {"type": "object", "properties": {"caveat_number": {"type": "string"}, "estate": {"type": "string"},
                                           "address": {"type": "string"}}}


async def _batched_source(db, seed, w, *, indexed: int, passed: int):
    """Source records indexed under a 'Caveat' batch in the source project."""
    doc = DocumentType(project_id=w["source"].id, name="Caveat", json_schema=CAVEAT)
    db.add(doc)
    await db.flush()
    batch = Batch(project_id=w["source"].id, document_type_id=doc.id, name="Src", status=BatchStatus.complete)
    db.add(batch)
    await db.flush()
    rows = [
        Record(batch_id=batch.id, status=status, current_version=2, file_reference=f"s/{status.value}{i}.png",
               original_filename=f"{status.value}{i}.png", indexed_data={"caveat_number": str(i)})
        for status, n in ((RecordStatus.indexed, indexed), (RecordStatus.qa_passed, passed)) for i in range(n)
    ]
    db.add_all(rows)
    await db.commit()
    return doc, rows


async def _copy_and_batch(db, w, rows, *, qa_batch_size=25, fallback=None):
    mapping, created, unresolved = await refresh._training_doc_types(
        db, rows, source=w["source"], training=w["training"], fallback=fallback,
    )
    copied, failures = await refresh._copy_records(db, rows, target_project=w["training"], cabinet=w["train_cab"])
    assert failures == []
    new = list((await db.execute(
        select(Record).where(Record.id.in_([c["training_record_id"] for c in copied]))
    )).scalars().all())
    src_of = {c["training_record_id"]: c["source_record_id"] for c in copied}
    batches = await refresh._place_in_batches(
        db, new, {r.id: mapping[src_of[r.id]] for r in new if src_of[r.id] in mapping},
        training=w["training"], cabinet=w["train_cab"], qa_batch_size=qa_batch_size,
    )
    await db.commit()
    return new, batches, created, unresolved


class TestBatching:
    async def test_copies_get_source_document_type_and_assignable_batches(self, db: AsyncSession, seed, monkeypatch):
        w = await _world(db, seed)
        _FakeS3().install(monkeypatch)
        src_doc, rows = await _batched_source(db, seed, w, indexed=3, passed=2)
        new, batches, created, unresolved = await _copy_and_batch(db, w, rows)

        # The training project got a copy of the source document type, schema key order kept.
        assert unresolved == [] and [d.name for d in created] == ["Caveat"]
        train_doc = created[0]
        assert train_doc.project_id == w["training"].id and train_doc.id != src_doc.id
        assert list(train_doc.json_schema["properties"]) == ["caveat_number", "estate", "address"]

        by_status = {b["status"]: b for b in batches}
        assert set(by_status) == {"qa_review", "complete"}
        qa_batch = await db.get(Batch, by_status["qa_review"]["batch_id"])
        assert qa_batch.document_type_id == train_doc.id and qa_batch.cabinet_id == w["train_cab"].id
        assert qa_batch.project_id == w["training"].id
        assert len(by_status["qa_review"]["record_ids"]) == 3 and len(by_status["complete"]["record_ids"]) == 2
        for r in new:
            await db.refresh(r)
            assert r.batch_id is not None
            assert r.status == (RecordStatus.qa_pending if r.id in by_status["qa_review"]["record_ids"]
                                else RecordStatus.qa_passed)
        tasks = list((await db.execute(select(Task).where(Task.batch_id == qa_batch.id))).scalars())
        assert len(tasks) == 3
        assert all(t.task_type == TaskType.qa and t.status == TaskStatus.pending and t.assigned_to is None
                   for t in tasks)

        # The supervisor can now assign the QA batch to an agent.
        db.add(UserProjectAssignment(
            user_id=seed["qa_staff"].id, project_id=w["training"].id, shift_id=seed["shift"].id,
            shift_role=ShiftRole.qa, is_active=True,
        ))
        await db.flush()
        _, assigned = await batch_service.assign_qa_agent(
            db, batch_id=qa_batch.id, agent_id=seed["qa_staff"].id,
            supervisor_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        assert assigned == 3

        # qa_passed copies inspect with their document type's fields.
        lot = Lot(tenant_id=seed["tenant"].id, project_id=w["training"].id, name="T", status=LotStatus.draft)
        db.add(lot)
        await db.flush()
        db.add_all([LotRecord(lot_id=lot.id, record_id=rid) for rid in by_status["complete"]["record_ids"]])
        await db.flush()
        inspection = await lot_inspection_service.start_inspection(
            db, lot_id=lot.id, inspection_level="normal", user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        items = (await db.execute(
            select(LotInspectionItem).where(LotInspectionItem.inspection_id == inspection.id)
        )).scalars().all()
        assert items and all(i.document_type_id == train_doc.id for i in items)

    async def test_reuses_training_document_type_of_same_name(self, db: AsyncSession, seed, monkeypatch):
        w = await _world(db, seed)
        _FakeS3().install(monkeypatch)
        existing = DocumentType(project_id=w["training"].id, name="Caveat", json_schema={"type": "object"})
        db.add(existing)
        await db.flush()
        _, rows = await _batched_source(db, seed, w, indexed=1, passed=1)
        _, batches, created, _ = await _copy_and_batch(db, w, rows)
        assert created == []
        for b in batches:
            assert (await db.get(Batch, b["batch_id"])).document_type_id == existing.id

    async def test_indexed_copies_split_into_qa_batches(self, db: AsyncSession, seed, monkeypatch):
        w = await _world(db, seed)
        _FakeS3().install(monkeypatch)
        _, rows = await _batched_source(db, seed, w, indexed=7, passed=0)
        _, batches, _, _ = await _copy_and_batch(db, w, rows, qa_batch_size=3)
        assert [len(b["record_ids"]) for b in batches] == [3, 3, 1]
        assert all(b["status"] == "qa_review" for b in batches)
        assert batches[0]["name"].startswith("Training QA — Caveat 1/3")

    async def test_unbatched_source_record_uses_only_doc_type_or_fallback(self, db: AsyncSession, seed, monkeypatch):
        w = await _world(db, seed)
        _FakeS3().install(monkeypatch)
        # The source project has one document type ("Form A"): unbatched records take it.
        mapping, created, unresolved = await refresh._training_doc_types(
            db, w["passed"], source=w["source"], training=w["training"], fallback=None, create=False,
        )
        assert unresolved == [] and {d.name for d in mapping.values()} == {"Form A"}
        assert created and created[0].id is None  # preview only: nothing saved
        assert (await db.execute(select(DocumentType).where(DocumentType.project_id == w["training"].id))).first() is None

        # With a second source document type there is no telling: fallback, or unresolved.
        db.add(DocumentType(project_id=w["source"].id, name="Other", json_schema={}))
        await db.flush()
        _, _, unresolved = await refresh._training_doc_types(
            db, w["passed"], source=w["source"], training=w["training"], fallback=None, create=False,
        )
        assert sorted(unresolved) == sorted(r.id for r in w["passed"])
        fallback = DocumentType(project_id=w["training"].id, name="Train Type", json_schema={})
        db.add(fallback)
        await db.flush()
        mapping, created, unresolved = await refresh._training_doc_types(
            db, w["passed"], source=w["source"], training=w["training"], fallback=fallback,
        )
        assert unresolved == [] and created == [] and set(mapping.values()) == {fallback}

    async def test_batch_existing_unbatched_copies(self, db: AsyncSession, seed):
        w = await _world(db, seed)
        doc = DocumentType(project_id=w["training"].id, name="Caveat", json_schema=CAVEAT)
        db.add(doc)
        copies = [Record(cabinet_id=w["train_cab"].id, status=s, current_version=1)
                  for s in (RecordStatus.indexed, RecordStatus.indexed, RecordStatus.qa_passed)]
        db.add_all(copies)
        await db.flush()
        batches = await refresh._place_in_batches(
            db, copies, {r.id: doc for r in copies},
            training=w["training"], cabinet=w["train_cab"], qa_batch_size=25,
        )
        assert sorted((b["status"], len(b["record_ids"])) for b in batches) == [("complete", 1), ("qa_review", 2)]
        assert [r.status for r in copies] == [RecordStatus.qa_pending, RecordStatus.qa_pending, RecordStatus.qa_passed]
