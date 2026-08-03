from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.forecast.engine import forecast_demand

router = APIRouter(prefix="/forecast", tags=["forecast"])


@router.get("/demand")
async def get_demand_forecast(
    tenant_id: str = Query(...),
    horizon_days: int = Query(7, le=30),
    feeder_id: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    return await forecast_demand(db, tenant_id, horizon_days, feeder_id)
