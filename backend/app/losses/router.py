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
