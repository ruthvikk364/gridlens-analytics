import uuid
from datetime import datetime
import pytest
from sqlalchemy import text
import app.db as _db
from app.models import Feeder, Meter, MeterReading, MeterType, Tenant, Transformer

@pytest.fixture
async def topology_data(null_pool_session):
    tenant_id = uuid.uuid4()
    async with _db.async_session() as session:
        tenant = Tenant(tenant_id=tenant_id, name="Topo AMISP", state="Assam")
        session.add(tenant)
        feeder = Feeder(tenant_id=tenant_id, feeder_name="F-101", circle="Circle A", division="Div 1")
        session.add(feeder)
        await session.flush()
        dt = Transformer(tenant_id=tenant_id, feeder_id=feeder.feeder_id, dt_name="DT-501",
                         rated_capacity_kva=100.0, consumer_count=25)
        session.add(dt)
        await session.flush()
        meter = Meter(tenant_id=tenant_id, meter_serial="TOPO001", meter_type=MeterType.CONSUMER,
                      feeder_id=feeder.feeder_id, dt_id=dt.dt_id)
        session.add(meter)
        await session.flush()
        session.add(MeterReading(time=datetime(2024, 1, 15, 10, 0, ),
            meter_id=meter.meter_id, tenant_id=tenant_id, kwh_import=200.0,
            voltage_avg=230.0, quality_score=95, raw_source="CSV"))
        await session.commit()
        yield tenant_id, feeder.feeder_id, dt.dt_id, meter.meter_id
        await session.execute(text(f"DELETE FROM meter_readings WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM meters WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM transformers WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM feeders WHERE tenant_id = '{tenant_id}'"))
        await session.execute(text(f"DELETE FROM tenants WHERE tenant_id = '{tenant_id}'"))
        await session.commit()

@pytest.mark.asyncio
async def test_list_meters(client, topology_data):
    tenant_id, _, _, _ = topology_data
    resp = await client.get(f"/api/v1/meters?tenant_id={tenant_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["meter_serial"] == "TOPO001"

@pytest.mark.asyncio
async def test_get_meter_detail(client, topology_data):
    tenant_id, _, _, meter_id = topology_data
    resp = await client.get(f"/api/v1/meters/{meter_id}?tenant_id={tenant_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["meter_serial"] == "TOPO001"
    assert "latest_reading" in body

@pytest.mark.asyncio
async def test_list_feeders(client, topology_data):
    tenant_id, _, _, _ = topology_data
    resp = await client.get(f"/api/v1/feeders?tenant_id={tenant_id}")
    assert resp.status_code == 200
    assert len(resp.json()) == 1

@pytest.mark.asyncio
async def test_feeder_tree(client, topology_data):
    tenant_id, feeder_id, _, _ = topology_data
    resp = await client.get(f"/api/v1/feeders/{feeder_id}/tree?tenant_id={tenant_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["feeder_name"] == "F-101"
    assert len(body["transformers"]) == 1
    assert len(body["transformers"][0]["meters"]) == 1

@pytest.mark.asyncio
async def test_list_transformers(client, topology_data):
    tenant_id, _, _, _ = topology_data
    resp = await client.get(f"/api/v1/transformers?tenant_id={tenant_id}")
    assert resp.status_code == 200
    assert len(resp.json()) == 1
