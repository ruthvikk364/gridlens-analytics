"""Seed the database with realistic demo data for GridLens dashboard."""
import asyncio
import uuid
import random
from datetime import datetime, timedelta

from app.db import async_session, engine
from app.models import (
    Base, Tenant, Feeder, Transformer, Meter, MeterReading,
    MeterType, MeterStatus, DataQualityLog, IssueType, ActionTaken,
)


TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")

# Realistic UP/Rajasthan DISCOM structure
FEEDERS = [
    {"name": "FDR-MATHURA-01", "circle": "Mathura", "division": "Mathura City", "subdivision": "Sub-1"},
    {"name": "FDR-MATHURA-02", "circle": "Mathura", "division": "Mathura City", "subdivision": "Sub-2"},
    {"name": "FDR-BAREILLY-01", "circle": "Bareilly", "division": "Bareilly Urban", "subdivision": "Sub-1"},
]

# DTs per feeder with real UP coordinates
DTS = {
    "FDR-MATHURA-01": [
        {"name": "DT-MTH-101", "lat": 27.4924, "lng": 77.6737, "kva": 100, "consumers": 45},
        {"name": "DT-MTH-102", "lat": 27.4985, "lng": 77.6812, "kva": 63, "consumers": 30},
        {"name": "DT-MTH-103", "lat": 27.5012, "lng": 77.6690, "kva": 100, "consumers": 50},
    ],
    "FDR-MATHURA-02": [
        {"name": "DT-MTH-201", "lat": 27.4830, "lng": 77.6850, "kva": 250, "consumers": 120},
        {"name": "DT-MTH-202", "lat": 27.4890, "lng": 77.6920, "kva": 100, "consumers": 55},
    ],
    "FDR-BAREILLY-01": [
        {"name": "DT-BLY-101", "lat": 28.3670, "lng": 79.4304, "kva": 100, "consumers": 40},
        {"name": "DT-BLY-102", "lat": 28.3720, "lng": 79.4250, "kva": 63, "consumers": 25},
        {"name": "DT-BLY-103", "lat": 28.3650, "lng": 79.4380, "kva": 160, "consumers": 75},
    ],
}


async def seed():
    async with async_session() as session:
        # Check if already seeded
        from sqlalchemy import select, func
        count = await session.scalar(select(func.count(Tenant.tenant_id)).where(Tenant.tenant_id == TENANT_ID))
        if count and count > 0:
            print("Already seeded. Skipping.")
            return

        # Tenant
        tenant = Tenant(
            tenant_id=TENANT_ID,
            name="Demo AMISP (Gemstar Infra)",
            state="Uttar Pradesh",
            contract_details={"contract_type": "DBOOT", "duration_years": 10, "start_year": 2023},
            meter_count=0,
        )
        session.add(tenant)

        total_meters = 0
        all_readings = []
        all_quality_logs = []

        for feeder_info in FEEDERS:
            feeder = Feeder(
                tenant_id=TENANT_ID,
                feeder_name=feeder_info["name"],
                circle=feeder_info["circle"],
                division=feeder_info["division"],
                subdivision=feeder_info["subdivision"],
                rated_capacity_kva=500.0,
            )
            session.add(feeder)
            await session.flush()

            # Feeder meter
            feeder_meter = Meter(
                tenant_id=TENANT_ID,
                meter_serial=f"{feeder_info['name']}-FM",
                meter_type=MeterType.FEEDER,
                feeder_id=feeder.feeder_id,
                location_lat=27.49 if "MATHURA" in feeder_info["name"] else 28.37,
                location_lng=77.67 if "MATHURA" in feeder_info["name"] else 79.43,
                install_date=datetime(2023, 6, 1),
                status=MeterStatus.ACTIVE,
            )
            session.add(feeder_meter)
            await session.flush()
            total_meters += 1

            dt_list = DTS.get(feeder_info["name"], [])
            feeder_total_consumer_kwh_per_hour = 0

            for dt_info in dt_list:
                dt = Transformer(
                    tenant_id=TENANT_ID,
                    feeder_id=feeder.feeder_id,
                    dt_name=dt_info["name"],
                    rated_capacity_kva=dt_info["kva"],
                    lat=dt_info["lat"],
                    lng=dt_info["lng"],
                    consumer_count=dt_info["consumers"],
                )
                session.add(dt)
                await session.flush()

                # DT meter
                dt_meter = Meter(
                    tenant_id=TENANT_ID,
                    meter_serial=f"{dt_info['name']}-DM",
                    meter_type=MeterType.DT,
                    feeder_id=feeder.feeder_id,
                    dt_id=dt.dt_id,
                    location_lat=dt_info["lat"],
                    location_lng=dt_info["lng"],
                    install_date=datetime(2023, 6, 15),
                    status=MeterStatus.ACTIVE,
                )
                session.add(dt_meter)
                await session.flush()
                total_meters += 1

                # Consumer meters (create 5-8 per DT for demo, representing clusters)
                num_consumers = min(dt_info["consumers"], random.randint(5, 8))
                consumer_meters = []
                for c in range(num_consumers):
                    cm = Meter(
                        tenant_id=TENANT_ID,
                        meter_serial=f"{dt_info['name']}-C{c+1:03d}",
                        meter_type=MeterType.CONSUMER,
                        feeder_id=feeder.feeder_id,
                        dt_id=dt.dt_id,
                        location_lat=dt_info["lat"] + random.uniform(-0.002, 0.002),
                        location_lng=dt_info["lng"] + random.uniform(-0.002, 0.002),
                        install_date=datetime(2023, 7, 1),
                        status=MeterStatus.ACTIVE if random.random() > 0.05 else MeterStatus.FAULTY,
                    )
                    session.add(cm)
                    consumer_meters.append(cm)
                    total_meters += 1

                await session.flush()

                # Generate 30 days of hourly readings (Jan 2024)
                # Loss profile per DT: 8-25% (varies by DT)
                dt_loss_pct = random.uniform(0.08, 0.25)
                base_dt_load_kwh = dt_info["kva"] * 0.6  # 60% loading factor per hour

                for day in range(30):
                    for hour in range(24):
                        t = datetime(2024, 1, 1 + day, hour, 0)

                        # Time-of-day load variation
                        if 0 <= hour < 6:
                            load_factor = 0.4
                        elif 6 <= hour < 10:
                            load_factor = 0.8
                        elif 10 <= hour < 18:
                            load_factor = 1.0
                        elif 18 <= hour < 22:
                            load_factor = 1.2
                        else:
                            load_factor = 0.6

                        noise = random.uniform(0.9, 1.1)
                        dt_kwh = base_dt_load_kwh * load_factor * noise

                        # Consumer total = DT input * (1 - loss%)
                        consumer_total = dt_kwh * (1 - dt_loss_pct)

                        # DT meter reading
                        voltage = random.gauss(230, 5)
                        quality = 100
                        if random.random() < 0.02:
                            voltage = random.uniform(170, 180)
                            quality = 65
                        if random.random() < 0.01:
                            quality = 0  # missing data

                        all_readings.append(MeterReading(
                            time=t, meter_id=dt_meter.meter_id, tenant_id=TENANT_ID,
                            kwh_import=round(dt_kwh, 2), voltage_avg=round(voltage, 1),
                            current_avg=round(dt_kwh / (voltage * 0.001), 1),
                            frequency=round(random.gauss(50, 0.02), 2),
                            power_factor=round(random.gauss(0.92, 0.03), 2),
                            quality_score=quality, raw_source="CSV",
                        ))

                        feeder_total_consumer_kwh_per_hour += dt_kwh

                        # Consumer readings (split total among consumers)
                        per_consumer = consumer_total / len(consumer_meters)
                        for cm in consumer_meters:
                            cm_noise = random.uniform(0.7, 1.3)
                            cm_kwh = per_consumer * cm_noise
                            cm_voltage = random.gauss(228, 6)
                            cm_quality = 100
                            if random.random() < 0.03:
                                cm_quality = random.randint(50, 80)

                            all_readings.append(MeterReading(
                                time=t, meter_id=cm.meter_id, tenant_id=TENANT_ID,
                                kwh_import=round(cm_kwh, 2), voltage_avg=round(cm_voltage, 1),
                                current_avg=round(cm_kwh / (cm_voltage * 0.001), 1),
                                frequency=round(random.gauss(50, 0.02), 2),
                                power_factor=round(random.gauss(0.88, 0.05), 2),
                                quality_score=cm_quality, raw_source="CSV",
                            ))

                            # Quality issues for low-quality readings
                            if cm_quality < 80:
                                all_quality_logs.append(DataQualityLog(
                                    meter_id=cm.meter_id, tenant_id=TENANT_ID,
                                    time_range_start=t, time_range_end=t,
                                    issue_type=IssueType.OUT_OF_RANGE,
                                    records_affected=1,
                                    action_taken=ActionTaken.FLAGGED,
                                ))

            # Feeder meter readings (sum of all DT inputs under it + feeder-level loss ~3%)
            # We'll approximate with a simple multiplier
            for day in range(30):
                for hour in range(24):
                    t = datetime(2024, 1, 1 + day, hour, 0)
                    if 0 <= hour < 6:
                        load_factor = 0.4
                    elif 6 <= hour < 10:
                        load_factor = 0.8
                    elif 10 <= hour < 18:
                        load_factor = 1.0
                    elif 18 <= hour < 22:
                        load_factor = 1.2
                    else:
                        load_factor = 0.6

                    feeder_kwh = sum(
                        dt_info["kva"] * 0.6 * load_factor * random.uniform(0.95, 1.05)
                        for dt_info in dt_list
                    ) * 1.03  # 3% feeder-level loss on top

                    all_readings.append(MeterReading(
                        time=t, meter_id=feeder_meter.meter_id, tenant_id=TENANT_ID,
                        kwh_import=round(feeder_kwh, 2),
                        voltage_avg=round(random.gauss(232, 3), 1),
                        current_avg=round(feeder_kwh / 0.232, 1),
                        frequency=round(random.gauss(50, 0.01), 2),
                        power_factor=round(random.gauss(0.95, 0.02), 2),
                        quality_score=100, raw_source="CSV",
                    ))

        # Bulk insert readings
        print(f"Inserting {len(all_readings)} readings...")
        session.add_all(all_readings)

        print(f"Inserting {len(all_quality_logs)} quality logs...")
        session.add_all(all_quality_logs)

        # Update meter count
        tenant.meter_count = total_meters

        await session.commit()
        print(f"Seeded: 1 tenant, {len(FEEDERS)} feeders, {sum(len(v) for v in DTS.values())} DTs, {total_meters} meters, {len(all_readings)} readings, {len(all_quality_logs)} quality logs")


if __name__ == "__main__":
    asyncio.run(seed())
