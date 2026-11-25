"""
Refresh a training project inside one DocMate deployment: clean out all of
its records, batches, lots, tasks and images (scripts.wipe_project_data),
then copy qa_passed and/or indexed records — indexed data and image — from another project
into the training project's cabinet.

Asks for everything when run: it lists the projects (with record and
qa_passed / indexed counts), then asks for the training project, the project
to copy from, which records (qa_passed, indexed or both), how many, and — if the training project has several — which
cabinet. It then prints what would be deleted and copied and asks you to
retype the training project's name before changing anything.

    docker compose exec backend python -m scripts.refresh_training_project
    docker compose exec backend python -m scripts.refresh_training_project --dry-run

Copied records land in the training cabinet, each image under a fresh key in
the training project's bucket, and are batched under the document type their
source batch was indexed with (the training project's document type of the
same name, created as a copy if it has none), so they can be assigned:
indexed copies go into qa_review batches of up to --qa-batch-size (default
25) with an unassigned QA task each, ready for "Assign QA Agent"; qa_passed
copies go into a complete batch, ready for a lot. A source record with no
batch takes the source project's only document type, or one you choose
(--document-type-id).

Copies made before refreshes batched them can be batched in place, without
wiping or copying again:

    docker compose exec backend python -m scripts.refresh_training_project --batch-existing Records are picked newest first
(--order oldest|random to change). A JSON report of everything deleted and
copied is written to the current directory (inside the container unless
--report points at a mounted path).
"""
import argparse
import asyncio
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.batch import Batch, BatchStatus, BatchType
from app.models.cabinet import Cabinet
from app.models.document_type import DocumentType
from app.models.task import Task, TaskStatus, TaskType
from app.models.project import Project
from app.models.record import Record, RecordStatus
from app.services import s3_service
from scripts import wipe_project_data as wipe


def _in_project(project_id: int):
    return or_(
        Record.cabinet_id.in_(select(Cabinet.id).where(Cabinet.project_id == project_id)),
        Record.batch_id.in_(select(Batch.id).where(Batch.project_id == project_id)),
    )


# Statuses that may be copied, in the order they're offered.
COPYABLE_STATUSES = (RecordStatus.qa_passed, RecordStatus.indexed)


async def _select_source_records(
    db: AsyncSession, project: Project, *, limit: int, order: str,
    statuses: tuple[RecordStatus, ...] = (RecordStatus.qa_passed,),
) -> list[Record]:
    stmt = select(Record).where(
        _in_project(project.id),
        Record.status.in_(statuses),
        Record.file_reference.is_not(None),
    )
    if order == "oldest":
        stmt = stmt.order_by(Record.id.asc())
    elif order == "random":
        stmt = stmt.order_by(func.random())
    else:
        stmt = stmt.order_by(Record.id.desc())
    return list((await db.execute(stmt.limit(limit))).scalars().all())


async def _count_copyable(db: AsyncSession, project: Project) -> dict[RecordStatus, int]:
    """Records with an image per copyable status."""
    rows = (await db.execute(
        select(Record.status, func.count()).where(
            _in_project(project.id),
            Record.status.in_(COPYABLE_STATUSES),
            Record.file_reference.is_not(None),
        ).group_by(Record.status)
    )).all()
    counts = {s: 0 for s in COPYABLE_STATUSES}
    counts.update({RecordStatus(s): n for s, n in rows})
    return counts


def _prompt_statuses(counts: dict[RecordStatus, int]) -> tuple[RecordStatus, ...]:
    qa, ix = counts[RecordStatus.qa_passed], counts[RecordStatus.indexed]
    choices = {
        "1": (RecordStatus.qa_passed,),
        "2": (RecordStatus.indexed,),
        "3": (RecordStatus.qa_passed, RecordStatus.indexed),
    }
    print("Which records to copy?")
    print(f"  1) qa_passed only  ({qa})")
    print(f"  2) indexed only    ({ix})")
    print(f"  3) both            ({qa + ix})")
    while True:
        answer = input("Choice [1]: ").strip() or "1"
        if answer in choices:
            return choices[answer]
        print("  Enter 1, 2 or 3.")


async def _prompt_cabinet(db: AsyncSession, project: Project) -> Cabinet:
    cabinets = list((await db.execute(
        select(Cabinet).where(Cabinet.project_id == project.id).order_by(Cabinet.id)
    )).scalars().all())
    if not cabinets:
        sys.exit(f"ERROR: training project {project.name!r} has no cabinet — create one in the app first.")
    if len(cabinets) == 1:
        return cabinets[0]
    print("Cabinets in the training project:")
    for c in cabinets:
        print(f"  {c.id:>5}  {c.name}")
    by_id = {c.id: c for c in cabinets}
    while True:
        answer = input("Copy into which cabinet (id): ").strip()
        if answer.isdigit() and int(answer) in by_id:
            return by_id[int(answer)]
        print("  Not one of the cabinets above.")


def _prompt_count(default: int) -> int:
    while True:
        answer = input(f"How many records to copy [{default}]: ").strip()
        if not answer:
            return default
        if answer.isdigit() and int(answer) > 0:
            return int(answer)
        print("  Enter a positive whole number.")


async def _copy_records(
    db: AsyncSession, records: list[Record], *, target_project: Project, cabinet: Cabinet,
) -> tuple[list[dict], list[dict]]:
    """Copy each record's image into the training bucket under a fresh key
    and insert a record with the same status (qa_passed / indexed) in the
    training cabinet. Commits every 50
    records so a failure late in the run keeps what was already copied."""
    copied: list[dict] = []
    failures: list[dict] = []
    for i, record in enumerate(records, 1):
        try:
            source_project = await s3_service.resolve_record_project(record, db)
            if not source_project or not source_project.s3_bucket_name:
                raise RuntimeError("no resolvable source bucket")
            data = await s3_service.get_object_bytes(source_project.s3_bucket_name, record.file_reference)
            content_type = await s3_service.resolve_content_type(
                source_project.s3_bucket_name, record.file_reference
            )
            key = s3_service.record_image_key(
                target_project.id, cabinet.id, record.file_reference.rsplit("/", 1)[-1]
            )
            await s3_service.put_object_bytes(target_project.s3_bucket_name, key, data, content_type)
            new = Record(
                cabinet_id=cabinet.id,
                batch_id=None,
                file_reference=key,
                original_filename=record.original_filename,
                source_identifier=record.source_identifier,
                indexed_data=record.indexed_data,
                current_version=1,
                status=record.status,
            )
            db.add(new)
            await db.flush()
            copied.append({
                "source_record_id": record.id, "training_record_id": new.id,
                "status": record.status.value, "key": key,
            })
        except Exception as exc:  # noqa: BLE001 — report and carry on
            failures.append({"source_record_id": record.id, "error": str(exc)})
            print(f"  FAILED record {record.id}: {exc}", file=sys.stderr)
        if i % 50 == 0:
            await db.commit()
            print(f"  {i}/{len(records)} done", flush=True)
    await db.commit()
    return copied, failures


async def _project_doc_types(db: AsyncSession, project: Project) -> list[DocumentType]:
    return list((await db.execute(
        select(DocumentType).where(DocumentType.project_id == project.id).order_by(DocumentType.id)
    )).scalars().all())


def _copy_doc_type(source: DocumentType, training: Project) -> DocumentType:
    """A copy of a source document type in the training project: every
    column but the keys and timestamps (the schema dict keeps its key
    order, so the form lays out the same)."""
    skip = {"id", "project_id", "created_at", "updated_at"}
    values = {c.key: getattr(source, c.key) for c in DocumentType.__table__.columns if c.key not in skip}
    return DocumentType(project_id=training.id, **values)


async def _training_doc_types(
    db: AsyncSession, records: list[Record], *, source: Project, training: Project,
    fallback: DocumentType | None, create: bool = True,
) -> tuple[dict[int, DocumentType], list[DocumentType], list[int]]:
    """The training-project document type for each source record: the one
    its source batch was indexed under, matched to the training project's
    document type of the same name, which is created as a copy when the
    training project has none. A source record without a batch takes the
    source project's only document type, else `fallback`.
    With create=False nothing is added (the copies it would create are
    returned unsaved), for the preview.
    Returns ({source record id: doc type}, created doc types, unresolved ids)."""
    training_by_name = {d.name: d for d in await _project_doc_types(db, training)}
    source_types = await _project_doc_types(db, source)
    only_source = source_types[0] if len(source_types) == 1 else None
    batch_ids = {r.batch_id for r in records if r.batch_id is not None}
    doc_type_by_batch = dict((await db.execute(
        select(Batch.id, Batch.document_type_id).where(Batch.id.in_(batch_ids))
    )).all()) if batch_ids else {}
    source_by_id = {d.id: d for d in source_types}

    mapping, created, unresolved = {}, [], []
    for record in records:
        src = source_by_id.get(doc_type_by_batch.get(record.batch_id)) or only_source
        if src is None:
            if fallback is None:
                unresolved.append(record.id)
            else:
                mapping[record.id] = fallback
            continue
        target = training_by_name.get(src.name)
        if target is None:
            target = _copy_doc_type(src, training)
            if create:
                db.add(target)
                await db.flush()
            training_by_name[src.name] = target
            created.append(target)
        mapping[record.id] = target
    return mapping, created, unresolved


async def _place_in_batches(
    db: AsyncSession, records: list[Record], doc_type_for: dict[int, DocumentType], *,
    training: Project, cabinet: Cabinet, qa_batch_size: int,
) -> list[dict]:
    """Batch the copied records the way the app leaves them, so they carry
    a document type and can be assigned:
      indexed   → qa_review batches of up to qa_batch_size, each record
                  qa_pending with an unassigned QA task (as when an indexer
                  completes a batch), ready for "Assign QA Agent";
      qa_passed → one complete batch per document type.
    Doesn't commit. Returns a summary row per batch created."""
    groups: dict[tuple[int, RecordStatus], list[Record]] = defaultdict(list)
    for r in records:
        if r.id in doc_type_for and r.status in COPYABLE_STATUSES:
            groups[(doc_type_for[r.id].id, r.status)].append(r)
    doc_types = {d.id: d for d in doc_type_for.values()}
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d-%H%M%S")

    made = []
    for (doc_type_id, status), members in sorted(groups.items(), key=lambda g: (g[0][0], g[0][1].value)):
        members.sort(key=lambda r: r.id)
        chunks = (
            [members[i:i + qa_batch_size] for i in range(0, len(members), qa_batch_size)]
            if status == RecordStatus.indexed else [members]
        )
        for n, chunk in enumerate(chunks, 1):
            batch = Batch(
                project_id=training.id, cabinet_id=cabinet.id, document_type_id=doc_type_id,
                name="", batch_type=BatchType.indexing,
                status=BatchStatus.qa_review if status == RecordStatus.indexed else BatchStatus.complete,
                completed_at=None if status == RecordStatus.indexed else now,
            )
            db.add(batch)
            await db.flush()
            label = "QA" if status == RecordStatus.indexed else "QA passed"
            part = f" {n}/{len(chunks)}" if len(chunks) > 1 else ""
            batch.name = f"Training {label} — {doc_types[doc_type_id].name}{part} — {batch.id} — {stamp}"
            for r in chunk:
                r.batch_id = batch.id
                if status == RecordStatus.indexed:
                    r.status = RecordStatus.qa_pending
                    db.add(Task(record_id=r.id, batch_id=batch.id, task_type=TaskType.qa, status=TaskStatus.pending))
            made.append({
                "batch_id": batch.id, "name": batch.name, "document_type": doc_types[doc_type_id].name,
                "status": batch.status.value, "record_ids": [r.id for r in chunk],
            })
    await db.flush()
    return made


async def _prompt_doc_type(db: AsyncSession, training: Project, *, why: str) -> DocumentType:
    types = await _project_doc_types(db, training)
    if not types:
        sys.exit(f"ERROR: {why}, and the training project has no document type to use — create one first.")
    if len(types) == 1:
        print(f"{why}: using the training project's document type {types[0].name!r}.")
        return types[0]
    print(f"{why}. Document types in the training project:")
    for d in types:
        print(f"  {d.id:>5}  {d.name}")
    by_id = {d.id: d for d in types}
    while True:
        answer = input("Use which document type (id): ").strip()
        if answer.isdigit() and int(answer) in by_id:
            return by_id[int(answer)]
        print("  Not one of the document types above.")


async def _batch_existing(db: AsyncSession, args) -> int:
    """--batch-existing: batch the copies already sitting unbatched in a
    training cabinet (copied before refreshes did this). Their source isn't
    recorded, so one training-project document type is used for all."""
    await wipe._print_projects(db)
    training = await wipe._prompt_project(db, "Training project")
    cabinet = await _prompt_cabinet(db, training)
    records = list((await db.execute(
        select(Record).where(
            Record.cabinet_id == cabinet.id, Record.batch_id.is_(None), Record.status.in_(COPYABLE_STATUSES),
        ).order_by(Record.id)
    )).scalars().all())
    by_status: dict[str, int] = defaultdict(int)
    for r in records:
        by_status[r.status.value] += 1
    print(f"Unbatched copies in cabinet {cabinet.name!r}: {dict(by_status) or 'none'}")
    if not records:
        return 0
    if args.document_type_id is not None:
        doc_type = await db.get(DocumentType, args.document_type_id)
        if doc_type is None or doc_type.project_id != training.id:
            sys.exit(f"ERROR: document type {args.document_type_id} is not in {training.name!r}")
    else:
        doc_type = await _prompt_doc_type(db, training, why="These records don't record their source batch")
    indexed = by_status.get(RecordStatus.indexed.value, 0)
    qa_batches = -(-indexed // args.qa_batch_size)
    print(f"Will put them under {doc_type.name!r}: {qa_batches} QA batch(es) of up to {args.qa_batch_size} "
          f"for the indexed ones, one complete batch for the qa_passed ones.")
    if args.dry_run:
        print("\nDry run — nothing changed.")
        return 0
    typed = input(f"\nType the training project's name to go ahead ({training.name!r}): ")
    if typed != training.name:
        print("Name did not match — nothing changed.", file=sys.stderr)
        return 2
    made = await _place_in_batches(
        db, records, {r.id: doc_type for r in records},
        training=training, cabinet=cabinet, qa_batch_size=args.qa_batch_size,
    )
    await db.commit()
    for b in made:
        print(f"  {b['name']}: {len(b['record_ids'])} record(s), {b['status']}")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="Show what would happen, change nothing.")
    parser.add_argument(
        "--status", action="append", choices=[s.value for s in COPYABLE_STATUSES], default=None,
        help="Status to copy (repeat for both); asked for when omitted.",
    )
    parser.add_argument("--default-count", type=int, default=1000, help="Default offered at the count prompt.")
    parser.add_argument("--order", choices=["newest", "oldest", "random"], default="newest")
    parser.add_argument("--report", type=Path, default=None, help="JSON report path (auto-named if omitted).")
    parser.add_argument("--qa-batch-size", type=int, default=25,
                        help="Indexed copies go into QA batches of up to this many records (default 25).")
    parser.add_argument("--document-type-id", type=int, default=None,
                        help="Training-project document type for records whose own can't be found "
                             "(asked for when needed).")
    parser.add_argument("--batch-existing", action="store_true",
                        help="Don't wipe or copy: batch the copies already unbatched in a training cabinet.")
    args = parser.parse_args(argv)
    if args.qa_batch_size < 1:
        parser.error("--qa-batch-size must be at least 1")
    return args


async def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    async with AsyncSessionLocal() as db:
        if args.batch_existing:
            return await _batch_existing(db, args)
        await wipe._print_projects(db)
        training = await wipe._prompt_project(db, "Training project to clean out")
        source = await wipe._prompt_project(db, "Copy records from project", exclude=training.id)
        counts = await _count_copyable(db, source)
        statuses = (
            tuple(RecordStatus(s) for s in dict.fromkeys(args.status)) if args.status else _prompt_statuses(counts)
        )
        count = _prompt_count(args.default_count)
        cabinet = await _prompt_cabinet(db, training)
        if not training.s3_bucket_name:
            sys.exit(f"ERROR: training project {training.name!r} has no S3 bucket provisioned.")

        scope = await wipe._gather_scope(db, training)
        available = sum(counts[s] for s in statuses)
        status_label = " + ".join(s.value for s in statuses)
        to_copy = min(count, available)

        print("\n── Clean out ─────────────────────────────────────")
        wipe._print_summary(training, scope)
        print("\n── Copy ──────────────────────────────────────────")
        print(f"From:  {source.name!r} (id={source.id}) — {available} {status_label} record(s) with an image")
        print(f"Into:  cabinet {cabinet.name!r} (id={cabinet.id}) of {training.name!r}, bucket {training.s3_bucket_name}")
        picked = "picked at random" if args.order == "random" else f"{args.order} first"
        print(f"Copy:  {to_copy} record(s), {picked}")
        if to_copy < count:
            print(f"       (asked for {count}, only {available} available)")

        records = await _select_source_records(db, source, limit=to_copy, order=args.order, statuses=statuses)
        fallback = None
        if args.document_type_id is not None:
            fallback = await db.get(DocumentType, args.document_type_id)
            if fallback is None or fallback.project_id != training.id:
                sys.exit(f"ERROR: document type {args.document_type_id} is not in {training.name!r}")
        doc_type_for, to_create, unresolved = await _training_doc_types(
            db, records, source=source, training=training, fallback=fallback, create=False,
        )
        if unresolved:
            fallback = await _prompt_doc_type(
                db, training, why=f"{len(unresolved)} source record(s) have no batch to take a document type from",
            )
        names = sorted({d.name for d in doc_type_for.values()} | ({fallback.name} if unresolved else set()))
        indexed = sum(1 for r in records if r.status == RecordStatus.indexed)
        if to_create:
            print(f"New:   document type(s) {[d.name for d in to_create]} copied into the training project")
        print(f"Batch: under document type(s) {names}; indexed copies → {-(-indexed // args.qa_batch_size)} "
              f"QA batch(es) of up to {args.qa_batch_size}, ready to assign; qa_passed copies → a complete batch")

        if args.dry_run:
            print("\nDry run — nothing changed.")
            return 0

        typed = input(f"\nType the training project's name to go ahead ({training.name!r}): ")
        if typed != training.name:
            print("Name did not match — nothing changed.", file=sys.stderr)
            return 2

        await wipe._delete_db_rows(db, scope)
        await db.commit()
        print("\nTraining project cleaned out (database).")
        s3_failures = await wipe._delete_s3_objects(training, scope)
        print(f"Deleted images: {len(scope['s3_keys']) - len(s3_failures)} of {len(scope['s3_keys'])}")

        records = await _select_source_records(db, source, limit=to_copy, order=args.order, statuses=statuses)
        doc_type_for, created_types, _ = await _training_doc_types(
            db, records, source=source, training=training, fallback=fallback,
        )
        await db.commit()
        for d in created_types:
            print(f"Created document type {d.name!r} in the training project (copied from the source).")
        print(f"\nCopying {len(records)} record(s)…")
        copied, failures = await _copy_records(db, records, target_project=training, cabinet=cabinet)
        print(f"Copied {len(copied)} of {len(records)} record(s); {len(failures)} failure(s).")

        new_records = list((await db.execute(
            select(Record).where(Record.id.in_([c["training_record_id"] for c in copied]))
        )).scalars().all())
        new_to_source = {c["training_record_id"]: c["source_record_id"] for c in copied}
        batches = await _place_in_batches(
            db, new_records, {r.id: doc_type_for[new_to_source[r.id]] for r in new_records},
            training=training, cabinet=cabinet, qa_batch_size=args.qa_batch_size,
        )
        await db.commit()
        for b in batches:
            print(f"  {b['name']}: {len(b['record_ids'])} record(s), {b['status']}")

        report_path = args.report or Path(
            f"training_refresh_project{training.id}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
        )
        report_path.write_text(json.dumps({
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "training_project": {"id": training.id, "name": training.name, "cabinet_id": cabinet.id},
            "source_project": {"id": source.id, "name": source.name},
            "statuses": [s.value for s in statuses],
            "wiped": {
                "record_ids": scope["record_ids"], "task_ids": scope["task_ids"],
                "lot_ids": scope["lot_ids"], "batch_ids": scope["batch_ids"],
                "s3_keys": scope["s3_keys"],
                "s3_delete_failures": [{"key": k, "error": e} for k, e in s3_failures],
            },
            "copied": copied,
            "copy_failures": failures,
            "created_document_types": [{"id": d.id, "name": d.name} for d in created_types],
            "batches": batches,
        }, indent=2))
        print(f"Report written to {report_path}")
        return 1 if failures or s3_failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
