from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.models import Feeder, Meter, MeterReading, Transformer

router = APIRouter(tags=["meters"])

@router.get("/meters")
async def list_meters(tenant_id: str = Query(...), meter_type: str | None = Query(None),
                      feeder_id: str | None = Query(None), limit: int = Query(100, le=500),
                      db: AsyncSession = Depends(get_db)):
    q = select(Meter).where(Meter.tenant_id == tenant_id)
    if meter_type: q = q.where(Meter.meter_type == meter_type)
    if feeder_id: q = q.where(Meter.feeder_id == feeder_id)
    result = await db.execute(q.limit(limit))
    return [{"meter_id": str(m.meter_id), "meter_serial": m.meter_serial,
             "meter_type": m.meter_type.value, "status": m.status.value if m.status else None,
             "feeder_id": str(m.feeder_id) if m.feeder_id else None,
             "dt_id": str(m.dt_id) if m.dt_id else None} for m in result.scalars()]

@router.get("/meters/{meter_id}")
async def get_meter(meter_id: str, tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Meter).where(Meter.meter_id == meter_id, Meter.tenant_id == tenant_id))
    meter = result.scalar_one_or_none()
    if not meter: return {"error": "not found"}
    latest = await db.execute(select(MeterReading).where(MeterReading.meter_id == meter_id).order_by(MeterReading.time.desc()).limit(1))
    reading = latest.scalar_one_or_none()
    return {"meter_id": str(meter.meter_id), "meter_serial": meter.meter_serial,
            "meter_type": meter.meter_type.value, "status": meter.status.value if meter.status else None,
            "latest_reading": {"time": reading.time.isoformat(), "kwh_import": reading.kwh_import,
                               "voltage_avg": reading.voltage_avg, "quality_score": reading.quality_score} if reading else None}

@router.get("/meters/{meter_id}/readings")
async def get_meter_readings(meter_id: str, tenant_id: str = Query(...), limit: int = Query(100, le=1000),
                              db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(MeterReading).where(MeterReading.meter_id == meter_id, MeterReading.tenant_id == tenant_id)
        .order_by(MeterReading.time.desc()).limit(limit))
    return [{"time": r.time.isoformat(), "kwh_import": r.kwh_import, "kwh_export": r.kwh_export,
             "voltage_avg": r.voltage_avg, "current_avg": r.current_avg, "frequency": r.frequency,
             "power_factor": r.power_factor, "quality_score": r.quality_score} for r in result.scalars()]

@router.get("/feeders")
async def list_feeders(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Feeder).where(Feeder.tenant_id == tenant_id))
    return [{"feeder_id": str(f.feeder_id), "feeder_name": f.feeder_name, "circle": f.circle,
             "division": f.division, "subdivision": f.subdivision,
             "rated_capacity_kva": f.rated_capacity_kva} for f in result.scalars()]

@router.get("/feeders/{feeder_id}/tree")
async def feeder_tree(feeder_id: str, tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    feeder_result = await db.execute(select(Feeder).where(Feeder.feeder_id == feeder_id, Feeder.tenant_id == tenant_id))
    feeder = feeder_result.scalar_one_or_none()
    if not feeder: return {"error": "not found"}
    dt_result = await db.execute(select(Transformer).where(Transformer.feeder_id == feeder_id))
    dts = dt_result.scalars().all()
    tree_dts = []
    for dt in dts:
        meter_result = await db.execute(select(Meter).where(Meter.dt_id == dt.dt_id))
        meters = meter_result.scalars().all()
        tree_dts.append({"dt_id": str(dt.dt_id), "dt_name": dt.dt_name,
                         "rated_capacity_kva": dt.rated_capacity_kva, "consumer_count": dt.consumer_count,
                         "meters": [{"meter_id": str(m.meter_id), "meter_serial": m.meter_serial,
                                     "meter_type": m.meter_type.value} for m in meters]})
    return {"feeder_id": str(feeder.feeder_id), "feeder_name": feeder.feeder_name,
            "circle": feeder.circle, "division": feeder.division, "transformers": tree_dts}

@router.get("/transformers")
async def list_transformers(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Transformer).where(Transformer.tenant_id == tenant_id))
    return [{"dt_id": str(dt.dt_id), "dt_name": dt.dt_name, "feeder_id": str(dt.feeder_id),
             "rated_capacity_kva": dt.rated_capacity_kva, "consumer_count": dt.consumer_count} for dt in result.scalars()]
