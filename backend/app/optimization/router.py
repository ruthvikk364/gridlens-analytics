from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.optimization.engine import generate_recommendations

router = APIRouter(prefix="/optimization", tags=["optimization"])


@router.get("/recommendations")
async def recommendations(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    return await generate_recommendations(db, tenant_id)
