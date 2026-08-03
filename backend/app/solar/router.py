from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.solar.analyzer import analyze_solar_potential

router = APIRouter(prefix="/solar", tags=["solar"])


@router.get("/potential")
async def solar_potential(tenant_id: str = Query(...), feeder_id: str | None = Query(None),
                           db: AsyncSession = Depends(get_db)):
    return await analyze_solar_potential(db, tenant_id, feeder_id)
