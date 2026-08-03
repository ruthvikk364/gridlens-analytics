from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.ev.analyzer import analyze_ev_readiness

router = APIRouter(prefix="/ev", tags=["ev"])


@router.get("/readiness")
async def ev_readiness(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    return await analyze_ev_readiness(db, tenant_id)
