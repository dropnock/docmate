"""Records Management dashboard: the live counts of batches in indexing,
those held up by open flags (in indexing or QA review), and flagged records."""
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Batch, BatchStatus, Record, RecordFlag, RecordStatus
from app.models.record_flag import FlagStatus
from app.services.analytics_service import records_dashboard
from tests.conftest import token


async def _batch(db, seed, status, n_records=2):
    b = Batch(project_id=seed["project"].id, document_type_id=seed["doc_type"].id, name=f"B {status.value}", status=status)
    db.add(b)
    await db.flush()
    recs = [Record(batch_id=b.id, status=RecordStatus.pending, current_version=1) for _ in range(n_records)]
    db.add_all(recs)
    await db.flush()
    return b, recs


def _flag(seed, record, batch, status=FlagStatus.open):
    return RecordFlag(
        tenant_id=seed["tenant"].id, project_id=seed["project"].id, record_id=record.id, batch_id=batch.id,
        status=status.value, reason="cut off", raised_by=seed["indexer"].id,
    )


async def test_counts(db: AsyncSession, seed):
    # seed["batch"] is in indexing with two records.
    blocked, blocked_recs = await _batch(db, seed, BatchStatus.indexing)
    _, closed_recs = await _batch(db, seed, BatchStatus.indexing)
    qa, qa_recs = await _batch(db, seed, BatchStatus.qa_review)
    db.add_all([
        _flag(seed, blocked_recs[0], blocked),
        _flag(seed, blocked_recs[1], blocked),          # two flags, still one batch
        _flag(seed, closed_recs[0], blocked, FlagStatus.resolved),  # closed flags don't block
        _flag(seed, closed_recs[1], blocked, FlagStatus.withdrawn),
        _flag(seed, qa_recs[0], qa),                    # QA flagged it: holds the QA batch too
    ])
    passed, passed_recs = await _batch(db, seed, BatchStatus.complete)
    db.add(_flag(seed, passed_recs[0], passed))         # a complete batch isn't held up
    await db.flush()
    d = await records_dashboard(db, project_id=seed["project"].id)
    assert d["batches_being_indexed"] == 3
    assert d["batches_blocked_by_flags"] == 2
    assert d["records_flagged"] == 4


async def test_live_counts_ignore_the_date_range(db: AsyncSession, seed):
    from datetime import datetime, timedelta, timezone
    db.add(_flag(seed, seed["record"], seed["batch"]))
    await db.flush()
    future = datetime.now(timezone.utc) + timedelta(days=30)
    d = await records_dashboard(db, project_id=seed["project"].id, date_from=future)
    assert (d["batches_being_indexed"], d["batches_blocked_by_flags"], d["records_flagged"]) == (1, 1, 1)


async def test_other_projects_dont_count(db: AsyncSession, seed):
    from app.models.project import Project, S3BucketStatus
    other = Project(tenant_id=seed["tenant"].id, digitizing_org_id=seed["de_org"].id,
                    customer_org_id=seed["cust_org"].id, name="Other", s3_bucket_status=S3BucketStatus.ready)
    db.add(other)
    await db.flush()
    db.add(_flag(seed, seed["record"], seed["batch"]))
    await db.flush()
    d = await records_dashboard(db, project_id=other.id)
    assert (d["batches_being_indexed"], d["batches_blocked_by_flags"], d["records_flagged"]) == (0, 0, 0)


async def test_api(db: AsyncSession, seed, client):
    db.add(_flag(seed, seed["record"], seed["batch"]))
    await db.commit()
    resp = await client.get(
        "/api/analytics/records-dashboard", params={"project_id": seed["project"].id},
        headers={"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": "digitizing"},
    )
    assert resp.status_code == 200
    assert resp.json()["batches_blocked_by_flags"] == 1 and resp.json()["records_flagged"] == 1


class TestAnalyticsAccess:
    """Every analytics endpoint 404s for a project outside the caller's
    tenant or, for a customer, outside their organisation."""

    ENDPOINTS = [
        "/api/analytics/records-dashboard?project_id={pid}",
        "/api/analytics/staff-productivity?project_id={pid}",
        "/api/analytics/qc-staff-productivity?project_id={pid}",
        "/api/analytics/project-kpis/{pid}",
        "/api/analytics/project-kpis/{pid}/burnup",
        "/api/analytics/project-kpis/{pid}/qc-summary",
    ]

    async def _other_customer_project(self, db, seed):
        from app.models.organization import Organization, OrgType
        from app.models.project import Project, S3BucketStatus
        org = Organization(tenant_id=seed["tenant"].id, name="Other Customer", type=OrgType.customer)
        db.add(org)
        await db.flush()
        project = Project(tenant_id=seed["tenant"].id, digitizing_org_id=seed["de_org"].id,
                          customer_org_id=org.id, name="Not yours", s3_bucket_status=S3BucketStatus.ready)
        db.add(project)
        await db.commit()
        return project

    async def test_customer_gets_404_for_another_customers_project(self, db, seed, client):
        from tests.test_aql_router import _make_customer_supervisor
        cust = await _make_customer_supervisor(db, seed)
        other = await self._other_customer_project(db, seed)
        headers = {"Authorization": f"Bearer {token(cust)}", "X-Portal": "customer"}
        for url in self.ENDPOINTS:
            assert (await client.get(url.format(pid=other.id), headers=headers)).status_code == 404, url
            assert (await client.get(url.format(pid=seed["project"].id), headers=headers)).status_code == 200, url

    async def test_unknown_project_is_404(self, db, seed, client):
        headers = {"Authorization": f"Bearer {token(seed['admin'])}", "X-Portal": "digitizing"}
        for url in self.ENDPOINTS:
            assert (await client.get(url.format(pid=99999), headers=headers)).status_code == 404, url

    async def test_digitizing_supervisor_sees_any_tenant_project(self, db, seed, client):
        other = await self._other_customer_project(db, seed)
        headers = {"Authorization": f"Bearer {token(seed['supervisor'])}", "X-Portal": "digitizing"}
        resp = await client.get(f"/api/analytics/records-dashboard?project_id={other.id}", headers=headers)
        assert resp.status_code == 200


class TestLots:
    async def test_lot_counts(self, db: AsyncSession, seed):
        from app.models.lot import LotStatus
        from tests.test_lot_inspections import _complete, _make_lot, _review_all, _start
        from tests.test_lot_resubmit import _inspect_and_release

        preparing, _ = await _make_lot(db, seed, num_records=3)
        inspecting, _ = await _make_lot(db, seed, num_records=3)
        await _start(db, seed, inspecting)
        ready, _ = await _make_lot(db, seed, num_records=3)
        insp = await _start(db, seed, ready)
        await _review_all(db, seed, ready, insp)
        await _complete(db, seed, ready, insp)
        failed_inspection, _ = await _make_lot(db, seed, num_records=3)
        insp = await _start(db, seed, failed_inspection)
        await _review_all(db, seed, failed_inspection, insp, {0: {"surname": ("", "missing")}})
        await _complete(db, seed, failed_inspection, insp)  # back to preparing: rework first
        released, _ = await _make_lot(db, seed, num_records=3)
        await _inspect_and_release(db, seed, released)
        for status in (LotStatus.qc_in_progress, LotStatus.passed, LotStatus.passed,
                       LotStatus.failed, LotStatus.remediation):
            lot, _ = await _make_lot(db, seed, num_records=1)
            lot.status = status
        # QA-passed records outside any lot.
        from app.models.cabinet import Cabinet
        cab = Cabinet(tenant_id=seed["tenant"].id, project_id=seed["project"].id, name="Loose")
        db.add(cab)
        await db.flush()
        db.add_all([Record(cabinet_id=cab.id, status=RecordStatus.qa_passed, current_version=1) for _ in range(4)]
                   + [Record(cabinet_id=cab.id, status=RecordStatus.indexed, current_version=1)])
        await db.flush()

        d = await records_dashboard(db, project_id=seed["project"].id)
        assert d["lots"] == {
            "preparing": 2, "inspecting": 1, "ready_to_release": 1,
            "released": 1, "in_customer_qc": 1, "passed": 2, "rejected": 2,
            "records_not_in_lot": 4,
        }
