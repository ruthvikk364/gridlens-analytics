import uuid
from datetime import datetime

import pytest
from sqlalchemy import text

import app.db as _db
from app.models import Feeder, Meter, MeterReading, MeterType, Tenant, Transformer


@pytest.fixture
async def loss_data(null_pool_session):
    tenant_id = uuid.uuid4()
    async with _db.async_session() as session:
        tenant = Tenant(tenant_id=tenant_id, name="Loss AMISP", state="UP")
        session.add(tenant)

        feeder = Feeder(tenant_id=tenant_id, feeder_name="F-201", circle="C1", division="D1")
        session.add(feeder)
        await session.flush()

        dt = Transformer(
            tenant_id=tenant_id,
            feeder_id=feeder.feeder_id,
            dt_name="DT-601",
            rated_capacity_kva=100,
            lat=26.85,
            lng=80.91,
            consumer_count=3,
        )
        session.add(dt)
        await session.flush()

        # Feeder meter - total input
        feeder_meter = Meter(
            tenant_id=tenant_id,
            meter_serial="FM001",
            meter_type=MeterType.FEEDER,
            feeder_id=feeder.feeder_id,
        )
        # DT meter
        dt_meter = Meter(
            tenant_id=tenant_id,
            meter_serial="DM001",
            meter_type=MeterType.DT,
            feeder_id=feeder.feeder_id,
            dt_id=dt.dt_id,
        )
        # Consumer meters
        c1 = Meter(
            tenant_id=tenant_id,
            meter_serial="CM001",
            meter_type=MeterType.CONSUMER,
            feeder_id=feeder.feeder_id,
            dt_id=dt.dt_id,
        )
        c2 = Meter(
            tenant_id=tenant_id,
            meter_serial="CM002",
            meter_type=MeterType.CONSUMER,
            feeder_id=feeder.feeder_id,
            dt_id=dt.dt_id,
        )
        session.add_all([feeder_meter, dt_meter, c1, c2])
        await session.flush()

        # Seed readings: feeder=1000 kWh, consumers=800 kWh total → 20% loss
        for hour in range(24):
            t = datetime(2024, 1, 15, hour, 0)
            # Feeder: ~41.67 kWh per hour (1000/24)
            session.add(
                MeterReading(
                    time=t,
                    meter_id=feeder_meter.meter_id,
                    tenant_id=tenant_id,
                    kwh_import=41.67,
                    quality_score=100,
                    raw_source="CSV",
                )
            )
            # DT meter mirrors feeder input for that DT
            session.add(
                MeterReading(
                    time=t,
                    meter_id=dt_meter.meter_id,
                    tenant_id=tenant_id,
                    kwh_import=41.67,
                    quality_score=100,
                    raw_source="CSV",
                )
            )
            # Consumer 1: ~20 kWh/hr
            session.add(
                MeterReading(
                    time=t,
                    meter_id=c1.meter_id,
                    tenant_id=tenant_id,
                    kwh_import=20.0,
                    quality_score=100,
                    raw_source="CSV",
                )
            )
            # Consumer 2: ~13.33 kWh/hr  (total consumers ≈ 800 kWh/day)
            session.add(
                MeterReading(
                    time=t,
                    meter_id=c2.meter_id,
                    tenant_id=tenant_id,
                    kwh_import=13.33,
                    quality_score=100,
                    raw_source="CSV",
                )
            )

        await session.commit()
        yield tenant_id, feeder.feeder_id, dt.dt_id

        await session.execute(
            text(f"DELETE FROM meter_readings WHERE tenant_id = '{tenant_id}'")
        )
        await session.execute(
            text(f"DELETE FROM meters WHERE tenant_id = '{tenant_id}'")
        )
        await session.execute(
            text(f"DELETE FROM transformers WHERE tenant_id = '{tenant_id}'")
        )
        await session.execute(
            text(f"DELETE FROM feeders WHERE tenant_id = '{tenant_id}'")
        )
        await session.execute(
            text(f"DELETE FROM tenants WHERE tenant_id = '{tenant_id}'")
        )
        await session.commit()


START = "2024-01-15T00:00:00"
END = "2024-01-16T00:00:00"


@pytest.mark.asyncio
async def test_loss_summary(client, loss_data):
    tenant_id, _, _ = loss_data
    resp = await client.get(
        f"/api/v1/losses/summary?tenant_id={tenant_id}&start={START}&end={END}"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "atc_loss_pct" in body
    assert "energy_input_kwh" in body
    assert "energy_consumed_kwh" in body
    assert body["energy_input_kwh"] > 0
    # ~20% loss: feeder=1000, consumers≈800
    assert 15.0 <= body["atc_loss_pct"] <= 25.0


@pytest.mark.asyncio
async def test_loss_summary_filtered_by_feeder(client, loss_data):
    tenant_id, feeder_id, _ = loss_data
    resp = await client.get(
        f"/api/v1/losses/summary?tenant_id={tenant_id}&start={START}&end={END}&feeder_id={feeder_id}"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["energy_input_kwh"] > 0
    assert 15.0 <= body["atc_loss_pct"] <= 25.0


@pytest.mark.asyncio
async def test_feeder_loss(client, loss_data):
    tenant_id, feeder_id, _ = loss_data
    resp = await client.get(
        f"/api/v1/losses/feeder/{feeder_id}?tenant_id={tenant_id}&start={START}&end={END}"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "energy_input_kwh" in body
    assert "energy_consumed_kwh" in body
    assert "loss_kwh" in body
    assert "loss_pct" in body
    assert body["energy_input_kwh"] > 0
    assert body["loss_pct"] >= 0


@pytest.mark.asyncio
async def test_dt_loss(client, loss_data):
    tenant_id, _, dt_id = loss_data
    resp = await client.get(
        f"/api/v1/losses/dt/{dt_id}?tenant_id={tenant_id}&start={START}&end={END}"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "energy_input_kwh" in body
    assert "energy_consumed_kwh" in body
    assert "loss_kwh" in body
    assert "loss_pct" in body
    # DT meter input should be present and loss should be computed
    assert body["energy_input_kwh"] > 0
    assert body["loss_pct"] >= 0


@pytest.mark.asyncio
async def test_loss_trend(client, loss_data):
    tenant_id, _, _ = loss_data
    resp = await client.get(
        f"/api/v1/losses/trend?tenant_id={tenant_id}&start={START}&end={END}&interval=daily"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) >= 1
    row = body[0]
    assert "date" in row
    assert "energy_input_kwh" in row
    assert "energy_consumed_kwh" in row
    assert "loss_pct" in row
    assert row["energy_input_kwh"] > 0


@pytest.mark.asyncio
async def test_loss_heatmap(client, loss_data):
    tenant_id, _, dt_id = loss_data
    resp = await client.get(
        f"/api/v1/losses/heatmap?tenant_id={tenant_id}&start={START}&end={END}"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) >= 1
    dt_entry = next((r for r in body if r["dt_id"] == str(dt_id)), None)
    assert dt_entry is not None
    assert dt_entry["lat"] == pytest.approx(26.85)
    assert dt_entry["lng"] == pytest.approx(80.91)
    assert "loss_pct" in dt_entry
