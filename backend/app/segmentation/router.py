from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.segmentation.profiler import segment_consumers, get_load_profile

router = APIRouter(prefix="/segmentation", tags=["segmentation"])


@router.get("/consumers")
async def consumer_segments(tenant_id: str = Query(...), feeder_id: str | None = Query(None),
                             db: AsyncSession = Depends(get_db)):
    return await segment_consumers(db, tenant_id, feeder_id)


@router.get("/load-profile")
async def load_profile(tenant_id: str = Query(...), feeder_id: str | None = Query(None),
                        db: AsyncSession = Depends(get_db)):
    return await get_load_profile(db, tenant_id, feeder_id)
