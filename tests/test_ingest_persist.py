import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import select, text

from app.db import async_session, engine
from app.ingest.base import RawReading
from app.ingest.persist import persist_readings
from app.models import Meter, MeterReading, MeterType, Tenant


@pytest.fixture
async def seeded_tenant():
    # Dispose any stale pool connections from other tests before using the engine directly
    await engine.dispose()
    tenant_id = uuid.uuid4()
    async with async_session() as session:
        tenant = Tenant(tenant_id=tenant_id, name="Test AMISP", state="Rajasthan")
        session.add(tenant)
        m1 = Meter(tenant_id=tenant_id, meter_serial="MTR001", meter_type=MeterType.CONSUMER)
        m2 = Meter(tenant_id=tenant_id, meter_serial="MTR002", meter_type=MeterType.CONSUMER)
        session.add_all([m1, m2])
        await session.commit()
        yield tenant_id, m1.meter_id, m2.meter_id
        await session.execute(text(f"DELETE FROM meter_readings WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM data_quality_log WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM meters WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM tenants WHERE tenant_id = '{tenant_id}'"))
        await session.commit()
    # Dispose connection pool so subsequent tests get fresh connections on their loop
    await engine.dispose()


@pytest.mark.asyncio
async def test_persist_readings_saves_to_db(seeded_tenant):
    tenant_id, m1_id, m2_id = seeded_tenant
    readings = [
        RawReading(time=datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc), meter_serial="MTR001", kwh_import=150.5, voltage_avg=230.2),
        RawReading(time=datetime(2024, 1, 15, 10, 3, tzinfo=timezone.utc), meter_serial="MTR001", kwh_import=150.8, voltage_avg=229.8),
    ]
    async with async_session() as session:
        count = await persist_readings(session, str(tenant_id), readings, source="CSV")
        assert count == 2
        result = await session.execute(select(MeterReading).where(MeterReading.tenant_id == tenant_id))
        saved = result.scalars().all()
        assert len(saved) == 2
        assert saved[0].raw_source == "CSV"


@pytest.mark.asyncio
async def test_csv_upload_endpoint(client):
    from pathlib import Path
    data = (Path(__file__).parent / "fixtures" / "sample_readings.csv").read_bytes()
    resp = await client.post("/api/v1/ingest/csv", files={"file": ("readings.csv", data, "text/csv")}, params={"tenant_id": "00000000-0000-0000-0000-000000000001"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["records_parsed"] == 5
    assert "job_id" in body
