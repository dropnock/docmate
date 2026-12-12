"""Reclassifying a lot's customer QC marks against the document type's
current identifier fields (lot_service.reclassify_qc_marks), and the
warnings about document types with no identifier field
(review_fields.has_identifiers, lot detail, QC review)."""
import copy

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditAction, AuditEntityType, AuditLog
from app.models.batch import Batch
from app.models.document_type import DocumentType
from app.models.lot import LotRecord, LotStatus
from app.models.qc_field_result import QcFieldResult
from app.models.record import Record
from app.services import lot_service, review_fields
from tests.conftest import decide, token
from tests.test_aql_router import _make_customer_supervisor
from tests.test_qc_supervisor_review import _kw, _reviewed, bad

# The test schema (tests.test_lot_inspections.SCHEMA): surname is an
# ordinary field, dob an identifier. Lot plan: Ac critical 0 / major 0 / minor 1.


async def _doc_type(db, lot) -> DocumentType:
    return (await db.execute(
        select(DocumentType).join(Batch, Batch.document_type_id == DocumentType.id)
        .join(Record, Record.batch_id == Batch.id).join(LotRecord, LotRecord.record_id == Record.id)
        .where(LotRecord.lot_id == lot.id).limit(1)
    )).scalar_one()


async def _set_identifiers(db, doc_type: DocumentType, keys: set[str]) -> None:
    schema = copy.deepcopy(doc_type.json_schema)
    for k, node in schema["properties"].items():
        if k in keys:
            node["x-critical"] = True
        else:
            node.pop("x-critical", None)
    doc_type.json_schema = schema  # a new object, so the change is saved
    await db.flush()


async def _mark(db, record, field) -> QcFieldResult:
    return (await db.execute(select(QcFieldResult).where(
        QcFieldResult.record_id == record.id, QcFieldResult.field_key == field,
    ))).scalar_one()


def _reclassify(db, seed, lot):
    return lot_service.reclassify_qc_marks(
        db, lot_id=lot.id, user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
    )


class TestReclassify:
    async def test_identifier_ticked_after_marking_makes_the_defect_critical(self, db: AsyncSession, seed):
        # One typo on surname: minor, within Ac 1, so the lot would pass.
        lot, sampled = await _reviewed(db, seed, {0: bad("surname", "typo")})
        review = await lot_service.get_qc_review(db, lot_id=lot.id, tenant_id=seed["tenant"].id)
        assert review["accepted"] is True and review["stale_mark_count"] == 0

        await _set_identifiers(db, await _doc_type(db, lot), {"dob", "surname"})
        review = await lot_service.get_qc_review(db, lot_id=lot.id, tenant_id=seed["tenant"].id)
        # Every sampled record's surname mark is out of date, not only the defective one.
        assert review["stale_mark_count"] == len(sampled)
        assert review["stale_defect_count"] == 1  # only record 0's surname is a defect

        result = await _reclassify(db, seed, lot)
        assert result["marks_changed"] == len(sampled)
        assert result["defects_changed"] == 1
        assert result["defects_by_class"] == {"critical": 1, "major": 0, "minor": 0}
        assert result["accepted"] is False
        mark = await _mark(db, sampled[0], "surname")
        assert mark.is_critical is True and mark.severity.value == "critical"
        assert mark.error_type.value == "typo" and mark.status.value == "defective"
        assert lot.critical_defect_count == 1 and lot.minor_defect_count == 0

        event = (await db.execute(
            select(AuditLog).where(AuditLog.action == AuditAction.qc_marks_reclassified)
        )).scalar_one()
        assert event.entity_type == AuditEntityType.lot and event.entity_id == lot.id
        assert event.old_value["accepted"] is True and event.new_value["accepted"] is False
        changed = [c for c in event.metadata_["changes"] if c["class_before"]]
        assert changed == [{
            "record_id": sampled[0].id, "field_key": "surname", "is_identifier": True,
            "class_before": "minor", "class_after": "critical",
        }]

        # The decision applies the corrected classes.
        await decide(db, seed, lot)
        assert lot.status == LotStatus.failed

    async def test_override_class_is_recomputed_too(self, db: AsyncSession, seed):
        lot, sampled = await _reviewed(db, seed, {})
        await lot_service.override_qc_mark(
            db, **_kw(seed, lot, sampled[2], "surname", status="defective", error_type="missing", note="Left out"),
        )
        assert (await _mark(db, sampled[2], "surname")).override_severity.value == "major"

        await _set_identifiers(db, await _doc_type(db, lot), {"dob", "surname"})
        result = await _reclassify(db, seed, lot)
        mark = await _mark(db, sampled[2], "surname")
        assert mark.override_severity.value == "critical"
        assert mark.severity is None  # the reviewer accepted it; that mark has no class
        assert result["defects_by_class"]["critical"] == 1

    async def test_unticked_identifier_goes_back_to_the_agreement(self, db: AsyncSession, seed):
        lot, sampled = await _reviewed(db, seed, {0: bad("dob", "typo")})
        await _set_identifiers(db, await _doc_type(db, lot), set())
        result = await _reclassify(db, seed, lot)
        assert (await _mark(db, sampled[0], "dob")).severity.value == "minor"
        assert result["defects_by_class"] == {"critical": 0, "major": 0, "minor": 1}
        assert result["accepted"] is True

    async def test_nothing_to_reclassify_is_409(self, db: AsyncSession, seed):
        lot, _ = await _reviewed(db, seed, {0: bad("surname", "typo")})
        with pytest.raises(HTTPException) as e:
            await _reclassify(db, seed, lot)
        assert e.value.status_code == 409

    async def test_refused_once_decided(self, db: AsyncSession, seed):
        lot, _ = await _reviewed(db, seed, {0: bad("surname", "typo")})
        await decide(db, seed, lot)
        await _set_identifiers(db, await _doc_type(db, lot), {"dob", "surname"})
        with pytest.raises(HTTPException) as e:
            await _reclassify(db, seed, lot)
        assert e.value.status_code == 409
        assert (await db.execute(
            select(AuditLog).where(AuditLog.action == AuditAction.qc_marks_reclassified)
        )).first() is None


class TestHasIdentifiers:
    def test_top_level_and_parts(self):
        assert not review_fields.has_identifiers({"properties": {"a": {"type": "string"}}})
        assert review_fields.has_identifiers({"properties": {"a": {"type": "string", "x-critical": True}}})
        assert review_fields.has_identifiers({"properties": {"owners": {
            "type": "array", "items": {"type": "object", "properties": {"name": {"type": "string", "x-critical": True}}},
        }}})
        assert review_fields.has_identifiers({"properties": {"md": {
            "type": "object", "properties": {"title": {"type": "string", "x-critical": True}},
        }}})
        # Through a $ref, as the form and review fields read it.
        assert review_fields.has_identifiers({
            "definitions": {"person": {"type": "object", "properties": {"name": {"type": "string", "x-critical": True}}}},
            "properties": {"owners": {"type": "array", "items": {"$ref": "#/definitions/person"}}},
        })

    def test_flag_where_review_fields_dont_look_doesnt_count(self):
        # A part of an object without "type": "object" is not reviewed as a
        # field of its own, so its flag classes nothing.
        assert not review_fields.has_identifiers({"properties": {"md": {
            "properties": {"title": {"type": "string", "x-critical": True}},
        }}})
        assert not review_fields.has_identifiers(None)


class TestApi:
    async def test_supervisor_sees_warnings_and_reclassifies(self, client, db: AsyncSession, seed):
        lot, sampled = await _reviewed(db, seed, {0: bad("surname", "typo")})
        doc_type = await _doc_type(db, lot)
        await _set_identifiers(db, doc_type, set())
        sup = await _make_customer_supervisor(db, seed)
        await db.commit()
        h = {"Authorization": f"Bearer {token(sup, portal_override='customer')}", "X-Portal": "customer"}

        review = (await client.get(f"/api/lots/{lot.id}/qc-review", headers=h)).json()
        assert review["document_types_without_identifiers"] == [{"id": doc_type.id, "name": doc_type.name}]
        # dob was an identifier when it was marked accepted: its marks are now out of date.
        assert review["stale_mark_count"] == len(sampled)
        assert review["stale_defect_count"] == 0  # the defect is on surname, never an identifier
        detail = (await client.get(f"/api/lots/{lot.id}", headers=h)).json()
        assert detail["document_types_without_identifiers"] == [{"id": doc_type.id, "name": doc_type.name}]

        r = await client.post(f"/api/lots/{lot.id}/qc-review/reclassify", headers=h)
        assert r.status_code == 200, r.text
        assert r.json()["marks_changed"] == len(sampled) and r.json()["defects_changed"] == 0
        review = (await client.get(f"/api/lots/{lot.id}/qc-review", headers=h)).json()
        assert review["stale_mark_count"] == 0

    async def test_only_the_customer_supervisor(self, client, db: AsyncSession, seed):
        lot, _ = await _reviewed(db, seed, {0: bad("surname", "typo")})
        await db.commit()
        for user, portal in ((seed["qc_agent"], "customer"), (seed["supervisor"], "digitizing")):
            h = {"Authorization": f"Bearer {token(user)}", "X-Portal": portal}
            assert (await client.post(f"/api/lots/{lot.id}/qc-review/reclassify", headers=h)).status_code == 403
