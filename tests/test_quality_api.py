import uuid
from datetime import datetime
import pytest
from sqlalchemy import text
import app.db as _db
from app.models import ActionTaken, DataQualityLog, IssueType, Meter, MeterReading, MeterType, Tenant

@pytest.fixture
async def quality_data(null_pool_session):
    tenant_id = uuid.uuid4()
    async with _db.async_session() as session:
        tenant = Tenant(tenant_id=tenant_id, name="Test AMISP", state="Bihar")
        session.add(tenant)
        m1 = Meter(tenant_id=tenant_id, meter_serial="QM001", meter_type=MeterType.CONSUMER)
        m2 = Meter(tenant_id=tenant_id, meter_serial="QM002", meter_type=MeterType.CONSUMER)
        session.add_all([m1, m2])
        await session.flush()
        for i, (meter, score) in enumerate([(m1, 100), (m1, 95), (m1, 90), (m2, 60), (m2, 55)]):
            session.add(MeterReading(time=datetime(2024, 1, 15, 10, i * 3, ),
                meter_id=meter.meter_id, tenant_id=tenant_id, kwh_import=100.0 + i,
                quality_score=score, raw_source="CSV"))
        session.add(DataQualityLog(meter_id=m2.meter_id, tenant_id=tenant_id,
            time_range_start=datetime(2024, 1, 15, 10, 0, ),
            time_range_end=datetime(2024, 1, 15, 10, 3, ),
            issue_type=IssueType.OUT_OF_RANGE, records_affected=2, action_taken=ActionTaken.FLAGGED))
        await session.commit()
        yield tenant_id, m1.meter_id, m2.meter_id
        await session.execute(text(f"DELETE FROM data_quality_log WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM meter_readings WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM meters WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM tenants WHERE tenant_id = '{tenant_id}'"))
        await session.commit()

@pytest.mark.asyncio
async def test_quality_overview(client, quality_data):
    tenant_id, _, _ = quality_data
    resp = await client.get(f"/api/v1/quality/overview?tenant_id={tenant_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_meters"] == 2
    assert "avg_quality_score" in body

@pytest.mark.asyncio
async def test_quality_issues(client, quality_data):
    tenant_id, _, _ = quality_data
    resp = await client.get(f"/api/v1/quality/issues?tenant_id={tenant_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) >= 1
    assert body[0]["issue_type"] == "OUT_OF_RANGE"
