from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.transformer_health.analyzer import analyze_transformer_health

router = APIRouter(prefix="/transformer-health", tags=["transformer-health"])


@router.get("/analysis")
async def transformer_analysis(tenant_id: str = Query(...), dt_id: str | None = Query(None),
                                db: AsyncSession = Depends(get_db)):
    return await analyze_transformer_health(db, tenant_id, dt_id)


@router.get("/at-risk")
async def at_risk_transformers(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    all_dts = await analyze_transformer_health(db, tenant_id)
    return [dt for dt in all_dts if dt["risk_level"] in ("HIGH", "CRITICAL")]


@router.get("/{dt_id}")
async def dt_detail(dt_id: str, tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    results = await analyze_transformer_health(db, tenant_id, dt_id)
    return results[0] if results else {"error": "not found"}
