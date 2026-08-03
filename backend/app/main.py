from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.db import engine
from app.ingest.router import router as ingest_router
from app.quality.router import router as quality_router
from app.meters.router import router as meters_router
from app.losses.router import router as losses_router
from app.theft.router import router as theft_router
from app.auth.router import router as auth_router
from app.reports.router import router as reports_router
from app.forecast.router import router as forecast_router
from app.energyatlas.router import router as grid_router
from app.webhooks.router import router as webhooks_router
from app.transformer_health.router import router as th_router
from app.segmentation.router import router as seg_router
from app.solar.router import router as solar_router
from app.ev.router import router as ev_router
from app.optimization.router import router as optimization_router

app = FastAPI(title="GridLens", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest_router, prefix=settings.API_PREFIX)
app.include_router(quality_router, prefix=settings.API_PREFIX)
app.include_router(meters_router, prefix=settings.API_PREFIX)
app.include_router(losses_router, prefix=settings.API_PREFIX)
app.include_router(theft_router, prefix=settings.API_PREFIX)
app.include_router(auth_router, prefix=settings.API_PREFIX)
app.include_router(reports_router, prefix=settings.API_PREFIX)
app.include_router(forecast_router, prefix=settings.API_PREFIX)
app.include_router(grid_router, prefix=settings.API_PREFIX)
app.include_router(webhooks_router, prefix=settings.API_PREFIX)
app.include_router(th_router, prefix=settings.API_PREFIX)
app.include_router(seg_router, prefix=settings.API_PREFIX)
app.include_router(solar_router, prefix=settings.API_PREFIX)
app.include_router(ev_router, prefix=settings.API_PREFIX)
app.include_router(optimization_router, prefix=settings.API_PREFIX)


@app.get(f"{settings.API_PREFIX}/health")
async def health():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok", "db": "connected"}
