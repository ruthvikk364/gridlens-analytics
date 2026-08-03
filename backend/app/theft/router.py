from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import TheftFlag, FlagStatus, Meter
from app.theft.detector import run_detection

router = APIRouter(prefix="/theft", tags=["theft"])


@router.post("/scan")
async def run_theft_scan(
    tenant_id: str = Query(...),
    end: datetime | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Run full 3-layer theft detection scan. Saves results to DB.
    Optionally pass end datetime to anchor the analysis window (useful for historical data)."""
    detections = await run_detection(db, tenant_id, end=end)

    saved = 0
    for d in detections:
        flag = TheftFlag(
            meter_id=d.meter_id,
            tenant_id=tenant_id,
            detection_method=d.detection_method,
            anomaly_type=d.anomaly_type,
            confidence_score=d.confidence_score,
            estimated_loss_kwh=d.estimated_loss_kwh,
            estimated_loss_inr=d.estimated_loss_kwh * 8.0,  # ~₹8/kWh avg tariff
            evidence=d.evidence,
        )
        db.add(flag)
        saved += 1
    await db.commit()

    return {
        "flags_created": saved,
        "detections": [
            {
                "meter_serial": d.meter_serial,
                "method": d.detection_method,
                "anomaly_type": d.anomaly_type,
                "confidence": d.confidence_score,
                "estimated_loss_kwh": round(d.estimated_loss_kwh, 1),
            }
            for d in detections
        ],
    }


@router.get("/flags")
async def list_flags(
    tenant_id: str = Query(...),
    status: str | None = Query(None),
    min_confidence: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """List theft flags with filters."""
    q = (
        select(TheftFlag, Meter.meter_serial)
        .join(Meter, TheftFlag.meter_id == Meter.meter_id)
        .where(TheftFlag.tenant_id == tenant_id)
    )

    if status:
        q = q.where(TheftFlag.status == status)
    q = q.where(TheftFlag.confidence_score >= min_confidence)
    q = q.order_by(TheftFlag.confidence_score.desc())

    result = await db.execute(q)
    rows = result.all()
    return [
        {
            "flag_id": str(r.TheftFlag.flag_id),
            "meter_id": str(r.TheftFlag.meter_id),
            "meter_serial": r.meter_serial,
            "detection_method": r.TheftFlag.detection_method.value,
            "anomaly_type": r.TheftFlag.anomaly_type.value,
            "confidence_score": r.TheftFlag.confidence_score,
            "estimated_loss_kwh": r.TheftFlag.estimated_loss_kwh,
            "estimated_loss_inr": r.TheftFlag.estimated_loss_inr,
            "status": r.TheftFlag.status.value,
            "detected_at": r.TheftFlag.detected_at.isoformat() if r.TheftFlag.detected_at else None,
            "evidence": r.TheftFlag.evidence,
        }
        for r in rows
    ]


@router.get("/flags/{flag_id}")
async def get_flag(
    flag_id: str, tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    """Get detailed theft flag with full evidence for investigation."""
    result = await db.execute(
        select(TheftFlag, Meter.meter_serial)
        .join(Meter, TheftFlag.meter_id == Meter.meter_id)
        .where(TheftFlag.flag_id == flag_id, TheftFlag.tenant_id == tenant_id)
    )
    row = result.first()
    if not row:
        return {"error": "not found"}

    flag, serial = row.TheftFlag, row.meter_serial
    return {
        "flag_id": str(flag.flag_id),
        "meter_id": str(flag.meter_id),
        "meter_serial": serial,
        "detection_method": flag.detection_method.value,
        "anomaly_type": flag.anomaly_type.value,
        "confidence_score": flag.confidence_score,
        "estimated_loss_kwh": flag.estimated_loss_kwh,
        "estimated_loss_inr": flag.estimated_loss_inr,
        "status": flag.status.value,
        "detected_at": flag.detected_at.isoformat() if flag.detected_at else None,
        "evidence": flag.evidence,
    }


@router.patch("/flags/{flag_id}")
async def update_flag(
    flag_id: str,
    status: str = Query(...),
    tenant_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Update flag status (INVESTIGATING, CONFIRMED, FALSE_POSITIVE)."""
    resolved_at = (
        datetime.utcnow() if status in ("CONFIRMED", "FALSE_POSITIVE") else None
    )
    await db.execute(
        update(TheftFlag)
        .where(TheftFlag.flag_id == flag_id, TheftFlag.tenant_id == tenant_id)
        .values(status=status, resolved_at=resolved_at)
    )
    await db.commit()
    return {"flag_id": flag_id, "status": status}


@router.get("/stats")
async def theft_stats(
    tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    """Theft detection statistics."""
    total = await db.scalar(
        select(func.count(TheftFlag.flag_id)).where(TheftFlag.tenant_id == tenant_id)
    )
    new = await db.scalar(
        select(func.count(TheftFlag.flag_id)).where(
            TheftFlag.tenant_id == tenant_id, TheftFlag.status == FlagStatus.NEW
        )
    )
    confirmed = await db.scalar(
        select(func.count(TheftFlag.flag_id)).where(
            TheftFlag.tenant_id == tenant_id, TheftFlag.status == FlagStatus.CONFIRMED
        )
    )
    total_loss_kwh = await db.scalar(
        select(func.coalesce(func.sum(TheftFlag.estimated_loss_kwh), 0.0)).where(
            TheftFlag.tenant_id == tenant_id
        )
    )
    total_loss_inr = await db.scalar(
        select(func.coalesce(func.sum(TheftFlag.estimated_loss_inr), 0.0)).where(
            TheftFlag.tenant_id == tenant_id
        )
    )

    by_method = {}
    for method in ("RULE", "STATISTICAL", "ML"):
        count = await db.scalar(
            select(func.count(TheftFlag.flag_id)).where(
                TheftFlag.tenant_id == tenant_id,
                TheftFlag.detection_method == method,
            )
        )
        by_method[method] = count or 0

    by_type = {}
    for atype in ("SUDDEN_DROP", "ZERO_LOAD", "REVERSE_FLOW", "PEER_OUTLIER", "PATTERN"):
        count = await db.scalar(
            select(func.count(TheftFlag.flag_id)).where(
                TheftFlag.tenant_id == tenant_id,
                TheftFlag.anomaly_type == atype,
            )
        )
        by_type[atype] = count or 0

    return {
        "total_flags": total or 0,
        "new": new or 0,
        "confirmed": confirmed or 0,
        "total_estimated_loss_kwh": round(float(total_loss_kwh), 1),
        "total_estimated_loss_inr": round(float(total_loss_inr), 1),
        "by_method": by_method,
        "by_anomaly_type": by_type,
    }


@router.get("/queue")
async def inspection_queue(
    tenant_id: str = Query(...),
    limit: int = Query(20),
    db: AsyncSession = Depends(get_db),
):
    """Prioritized inspection queue — highest confidence first, only NEW flags."""
    q = (
        select(TheftFlag, Meter.meter_serial, Meter.location_lat, Meter.location_lng)
        .join(Meter, TheftFlag.meter_id == Meter.meter_id)
        .where(
            TheftFlag.tenant_id == tenant_id,
            TheftFlag.status == FlagStatus.NEW,
        )
        .order_by(TheftFlag.confidence_score.desc())
        .limit(limit)
    )

    result = await db.execute(q)
    rows = result.all()
    return [
        {
            "rank": i + 1,
            "flag_id": str(r.TheftFlag.flag_id),
            "meter_serial": r.meter_serial,
            "anomaly_type": r.TheftFlag.anomaly_type.value,
            "confidence_score": r.TheftFlag.confidence_score,
            "estimated_loss_inr": round(r.TheftFlag.estimated_loss_inr, 0),
            "location": (
                {"lat": r.location_lat, "lng": r.location_lng}
                if r.location_lat
                else None
            ),
            "detection_method": r.TheftFlag.detection_method.value,
        }
        for i, r in enumerate(rows)
    ]
