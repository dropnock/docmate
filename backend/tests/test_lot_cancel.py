"""Cancelling a lot before the customer's QC: draft lots and released lots
the customer hasn't sampled; the records are freed for another lot."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditAction, AuditEntityType, AuditLog
from app.models.lot import LotRecord, LotStatus
from app.models.lot_inspection import LotInspectionStatus
from app.models.notification import Notification
from app.services import lot_service
from tests.test_lot_inspections import _make_customer_supervisor, _make_lot, _start
from tests.test_lot_recall import _cust, _inspect_pass, _released_lot, _sup


async def _cancel(db, seed, lot, reason="Records belong to the next shipment"):
    return await lot_service.cancel_lot(
        db, lot_id=lot.id, reason=reason, user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
    )


async def _event(db, lot):
    return (await db.execute(
        select(AuditLog).where(
            AuditLog.entity_type == AuditEntityType.lot, AuditLog.entity_id == lot.id,
            AuditLog.action == AuditAction.lot_cancelled,
        )
    )).scalars().one()


class TestCancelLot:
    async def test_draft_lot_frees_its_records(self, db: AsyncSession, seed):
        lot, records = await _make_lot(db, seed, num_records=3)
        await _cancel(db, seed, lot)
        await db.flush()

        assert lot.status == LotStatus.cancelled
        assert (await db.execute(select(LotRecord).where(LotRecord.lot_id == lot.id))).scalars().all() == []
        event = await _event(db, lot)
        assert event.old_value == {"status": "draft", "record_count": 3}
        assert event.metadata_["reason"] == "Records belong to the next shipment"
        assert event.metadata_["record_ids"] == sorted(r.id for r in records)

        # The records can go into a new lot.
        new = await lot_service.create_lot(
            db, project_id=seed["project"].id, name="Again", description=None,
            record_ids=[r.id for r in records], user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        assert new.status == LotStatus.draft

    async def test_inspection_in_progress_is_cancelled(self, db: AsyncSession, seed):
        lot, _ = await _make_lot(db, seed, num_records=3)
        inspection = await _start(db, seed, lot)
        await _cancel(db, seed, lot)
        await db.refresh(inspection)
        assert inspection.status == LotInspectionStatus.cancelled
        assert (await _event(db, lot)).metadata_["cancelled_inspection_ids"] == [inspection.id]

    async def test_passed_inspection_is_superseded(self, db: AsyncSession, seed):
        lot, _ = await _make_lot(db, seed, num_records=3)
        inspection = await _inspect_pass(db, seed, lot)
        await _cancel(db, seed, lot)
        await db.refresh(inspection)
        assert inspection.status == LotInspectionStatus.superseded

    async def test_released_unsampled_lot_notifies_customer(self, db: AsyncSession, seed):
        cust = await _make_customer_supervisor(db, seed["cust_org"].id, seed)
        lot, _, _ = await _released_lot(db, seed)
        await _cancel(db, seed, lot)
        await db.flush()
        assert lot.status == LotStatus.cancelled
        assert (await _event(db, lot)).old_value["status"] == "released"
        notes = (await db.execute(select(Notification))).scalars().all()
        assert [n.user_id for n in notes] == [cust.id]
        assert notes[0].kind == "lot_cancelled"
        assert "Records belong to the next shipment" in notes[0].message

    async def test_sampled_lot_cant_be_cancelled(self, db: AsyncSession, seed):
        lot, _, _ = await _released_lot(db, seed)
        await lot_service.apply_sample(
            db, lot_id=lot.id, sample_rate=None, user_id=seed["supervisor"].id, tenant_id=seed["tenant"].id,
        )
        with pytest.raises(HTTPException) as exc:
            await _cancel(db, seed, lot)
        assert exc.value.status_code == 409

    async def test_cancelled_lot_cant_be_cancelled_or_inspected_again(self, db: AsyncSession, seed):
        lot, _ = await _make_lot(db, seed, num_records=3)
        await _cancel(db, seed, lot)
        with pytest.raises(HTTPException) as exc:
            await _cancel(db, seed, lot)
        assert exc.value.status_code == 409
        with pytest.raises(HTTPException):
            await _start(db, seed, lot)


class TestCancelApi:
    async def test_supervisor_cancels_with_a_reason(self, client, db: AsyncSession, seed):
        lot, _ = await _make_lot(db, seed, num_records=2)
        await db.commit()
        resp = await client.post(f"/api/lots/{lot.id}/cancel", json={"reason": "  "}, headers=_sup(seed))
        assert resp.status_code == 422
        resp = await client.post(f"/api/lots/{lot.id}/cancel", json={"reason": "Duplicate"}, headers=_sup(seed))
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "cancelled"

    async def test_customer_cant_cancel_or_see_it(self, client, db: AsyncSession, seed):
        cust = await _make_customer_supervisor(db, seed["cust_org"].id, seed)
        lot, _, _ = await _released_lot(db, seed)
        await db.commit()
        resp = await client.post(f"/api/lots/{lot.id}/cancel", json={"reason": "x"}, headers=_cust(cust))
        assert resp.status_code == 403

        await _cancel(db, seed, lot)
        await db.commit()
        resp = await client.get(f"/api/lots/{lot.id}", headers=_cust(cust))
        assert resp.status_code == 404
        resp = await client.get(f"/api/lots/project/{seed['project'].id}", headers=_cust(cust))
        assert lot.id not in [row["id"] for row in resp.json()]
