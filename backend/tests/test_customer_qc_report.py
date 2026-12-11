"""The digitizing supervisor's view of the customer's QC results
(customer_qc_report.build, GET /api/lots/{id}/customer-qc-results)."""
import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import customer_qc_report, lot_service
from tests.conftest import token
from tests.test_aql_router import _make_customer_supervisor
from tests.test_qc_supervisor_review import _kw, _reviewed, bad


def _build(db, seed, lot, **kw):
    return customer_qc_report.build(db, lot_id=lot.id, tenant_id=seed["tenant"].id, **kw)


async def _decided(db, seed):
    """Two records rejected by the reviewer; the customer supervisor
    dismisses one defect and reclasses the other, then confirms."""
    lot, sampled = await _reviewed(db, seed, {0: bad("surname", "typo"), 1: bad("surname", "typo")})
    await lot_service.override_qc_mark(
        db, **_kw(seed, lot, sampled[0], "surname", status="defective", error_type="missing",
                  note="Surname left blank on the record"),
    )
    await lot_service.override_qc_mark(
        db, **_kw(seed, lot, sampled[1], "surname", status="accepted", error_type=None,
                  note="Matches the card"),
    )
    await lot_service.decide_lot(db, lot_id=lot.id, user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id)
    await db.flush()
    return lot, sampled


class TestReport:
    async def test_nothing_before_the_decision(self, db: AsyncSession, seed):
        lot, _ = await _reviewed(db, seed, {0: bad("surname", "typo")})
        with pytest.raises(HTTPException) as e:
            await _build(db, seed, lot)
        assert e.value.status_code == 409

    async def test_decided_round_as_the_customer_left_it(self, db: AsyncSession, seed):
        lot, sampled = await _decided(db, seed)
        rep = await _build(db, seed, lot)
        assert rep["rounds"] == [1] and rep["qc_round"] == 1
        assert rep["passed"] is False and rep["iso"] is True
        assert rep["sample_size"] == 13 and rep["lot_size"] == 20
        assert rep["classes"]["major"]["found"] == 1 and rep["classes"]["minor"]["found"] == 0

        surname = next(f for f in rep["fields"] if f["field_key"] == "surname")
        assert surname["defective_count"] == 1 and surname["by_class"]["major"] == 1
        assert "contributing_agents" not in surname  # the customer's reviewers aren't named

        recs = {r["record_id"]: r for r in rep["records"]}
        assert len(recs) == 13
        assert recs[sampled[0].id]["result"] == "rejected"
        assert recs[sampled[0].id]["defects"] == [{
            "field_key": "surname", "label": "Surname", "is_critical": False, "error_type": "missing",
            "error_label": "Missing data", "severity": "major", "note": "Surname left blank on the record",
            "changed_by_customer_supervisor": True,
        }]
        assert recs[sampled[1].id] == {**recs[sampled[1].id], "result": "passed", "defects": []}
        assert sum(r["result"] == "rejected" for r in rep["records"]) == 1

    async def test_unknown_round_is_404(self, db: AsyncSession, seed):
        lot, _ = await _decided(db, seed)
        with pytest.raises(HTTPException) as e:
            await _build(db, seed, lot, qc_round=2)
        assert e.value.status_code == 404

    async def test_an_archived_round_after_resubmission(self, db: AsyncSession, seed):
        from tests.test_lot_resubmit import _failed_and_remediated, _finish_rework, _resubmit
        lot, records, _, sampled = await _failed_and_remediated(db, seed)
        rejected_before = {r["record_id"] for r in (await _build(db, seed, lot))["records"] if r["result"] == "rejected"}
        assert rejected_before
        await _finish_rework(db, records)
        await _resubmit(db, seed, lot)
        await db.flush()
        rep = await _build(db, seed, lot)
        assert lot.qc_round == 2 and rep["rounds"] == [1] and rep["qc_round"] == 1
        assert rep["passed"] is False and rep["lot_size"] == len(records)
        assert {r["record_id"] for r in rep["records"] if r["result"] == "rejected"} == rejected_before


class TestApi:
    async def test_digitizing_and_customer_supervisors(self, client, db: AsyncSession, seed):
        lot, _ = await _decided(db, seed)
        cust = await _make_customer_supervisor(db, seed)
        await db.commit()
        de = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": "digitizing"}
        r = await client.get(f"/api/lots/{lot.id}/customer-qc-results", headers=de)
        assert r.status_code == 200, r.text
        assert r.json()["passed"] is False
        r = await client.get(f"/api/lots/{lot.id}/customer-qc-results?qc_round=1", headers=de)
        assert r.status_code == 200

        # The customer QC supervisor reads it as their QC inspection report.
        h = {"Authorization": f"Bearer {token(cust, portal_override='customer')}", "X-Portal": "customer"}
        r = await client.get(f"/api/lots/{lot.id}/customer-qc-results", headers=h)
        assert r.status_code == 200, r.text
        assert r.json()["edited_field_count"] == 0
