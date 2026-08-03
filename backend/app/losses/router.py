from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.losses.calculator import (
    compute_atc_loss,
    compute_energy_balance,
    compute_loss_heatmap,
    compute_loss_trend,
)

router = APIRouter(prefix="/losses", tags=["losses"])


@router.get("/summary")
async def loss_summary(
    tenant_id: str = Query(...),
    start: datetime = Query(...),
    end: datetime = Query(...),
    feeder_id: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    return await compute_atc_loss(db, tenant_id, start, end, feeder_id)


@router.get("/feeder/{feeder_id}")
async def feeder_loss(
    feeder_id: str,
    tenant_id: str = Query(...),
    start: datetime = Query(...),
    end: datetime = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await compute_energy_balance(db, tenant_id, "FEEDER", feeder_id, start, end)


@router.get("/dt/{dt_id}")
async def dt_loss(
    dt_id: str,
    tenant_id: str = Query(...),
    start: datetime = Query(...),
    end: datetime = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await compute_energy_balance(db, tenant_id, "DT", dt_id, start, end)


@router.get("/trend")
async def loss_trend(
    tenant_id: str = Query(...),
    start: datetime = Query(...),
    end: datetime = Query(...),
    interval: str = Query("daily"),
    feeder_id: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    return await compute_loss_trend(db, tenant_id, start, end, interval, feeder_id)


@router.get("/heatmap")
async def loss_heatmap(
    tenant_id: str = Query(...),
    start: datetime = Query(...),
    end: datetime = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await compute_loss_heatmap(db, tenant_id, start, end)


@router.get("/localize")
async def loss_localization(
    tenant_id: str = Query(...),
    start: datetime = Query(...),
    end: datetime = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Pinpoint loss sources: which DTs and feeders contribute most to total losses."""
    from app.losses.calculator import _strip_tz
    from app.models import Feeder, Transformer
    from sqlalchemy import select

    start = _strip_tz(start)
    end = _strip_tz(end)

    # Get all feeders
    feeders = (
        await db.execute(select(Feeder).where(Feeder.tenant_id == tenant_id))
    ).scalars().all()

    results = []
    for feeder in feeders:
        feeder_balance = await compute_energy_balance(
            db, tenant_id, "FEEDER", str(feeder.feeder_id), start, end
        )

        # Get DTs under this feeder
        dts = (
            await db.execute(
                select(Transformer).where(Transformer.feeder_id == feeder.feeder_id)
            )
        ).scalars().all()

        dt_details = []
        for dt in dts:
            dt_balance = await compute_energy_balance(
                db, tenant_id, "DT", str(dt.dt_id), start, end
            )
            dt_details.append(
                {
                    "dt_id": str(dt.dt_id),
                    "dt_name": dt.dt_name,
                    "lat": dt.lat,
                    "lng": dt.lng,
                    **dt_balance,
                    "contribution_pct": round(
                        (dt_balance["loss_kwh"] / feeder_balance["loss_kwh"] * 100)
                        if feeder_balance["loss_kwh"] > 0
                        else 0,
                        1,
                    ),
                }
            )

        dt_details.sort(key=lambda x: x["loss_kwh"], reverse=True)

        results.append(
            {
                "feeder_id": str(feeder.feeder_id),
                "feeder_name": feeder.feeder_name,
                "circle": feeder.circle,
                **feeder_balance,
                "dts": dt_details,
            }
        )

    results.sort(key=lambda x: x["loss_kwh"], reverse=True)
    return results
