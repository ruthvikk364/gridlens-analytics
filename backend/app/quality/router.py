from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.models import DataQualityLog, Meter, MeterReading

router = APIRouter(prefix="/quality", tags=["quality"])

@router.get("/overview")
async def quality_overview(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    total = await db.scalar(select(func.count(Meter.meter_id)).where(Meter.tenant_id == tenant_id))
    avg_score = await db.scalar(select(func.avg(MeterReading.quality_score)).where(MeterReading.tenant_id == tenant_id))
    subq = (select(MeterReading.meter_id, func.avg(MeterReading.quality_score).label("avg_score"))
            .where(MeterReading.tenant_id == tenant_id).group_by(MeterReading.meter_id).subquery())
    below_80 = await db.scalar(select(func.count()).select_from(subq).where(subq.c.avg_score < 80))
    return {"total_meters": total or 0, "avg_quality_score": round(float(avg_score or 0), 1), "meters_below_80": below_80 or 0}

@router.get("/meters")
async def quality_per_meter(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Meter.meter_serial, func.avg(MeterReading.quality_score).label("avg_score"))
        .join(MeterReading, MeterReading.meter_id == Meter.meter_id)
        .where(Meter.tenant_id == tenant_id)
        .group_by(Meter.meter_serial)
        .order_by(func.avg(MeterReading.quality_score).asc())
    )
    return [{"meter_serial": row.meter_serial, "quality_score": round(float(row.avg_score), 1)} for row in result]

@router.get("/issues")
async def quality_issues(tenant_id: str = Query(...), limit: int = Query(50, le=200), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(DataQualityLog).where(DataQualityLog.tenant_id == tenant_id)
        .order_by(DataQualityLog.time_range_start.desc()).limit(limit)
    )
    logs = result.scalars().all()
    return [{"log_id": str(l.log_id), "meter_id": str(l.meter_id),
             "time_range_start": l.time_range_start.isoformat() if l.time_range_start else None,
             "time_range_end": l.time_range_end.isoformat() if l.time_range_end else None,
             "issue_type": l.issue_type.value, "records_affected": l.records_affected,
             "action_taken": l.action_taken.value} for l in logs]

@router.get("/meter/{meter_id}")
async def quality_for_meter(meter_id: str, tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(MeterReading.time, MeterReading.quality_score)
        .where(MeterReading.meter_id == meter_id, MeterReading.tenant_id == tenant_id)
        .order_by(MeterReading.time.desc()).limit(100)
    )
    readings = [{"time": row.time.isoformat(), "quality_score": row.quality_score} for row in result]
    issues_result = await db.execute(
        select(DataQualityLog).where(DataQualityLog.meter_id == meter_id, DataQualityLog.tenant_id == tenant_id)
        .order_by(DataQualityLog.time_range_start.desc()).limit(20)
    )
    issues = [{"issue_type": l.issue_type.value, "time_range_start": l.time_range_start.isoformat() if l.time_range_start else None,
               "action_taken": l.action_taken.value} for l in issues_result.scalars()]
    return {"meter_id": meter_id, "readings": readings, "issues": issues}
