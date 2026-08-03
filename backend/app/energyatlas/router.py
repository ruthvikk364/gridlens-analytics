from fastapi import APIRouter, Query
from app.energyatlas.client import get_atlas_client

router = APIRouter(prefix="/grid", tags=["grid"])


@router.get("/demand")
async def grid_demand(state: str | None = Query(None)):
    """Get live grid demand from India Energy Atlas."""
    client = get_atlas_client()
    return await client.get_grid_demand(state)


@router.get("/frequency")
async def grid_frequency():
    """Get live grid frequency."""
    client = get_atlas_client()
    return await client.get_frequency()


@router.get("/prices")
async def market_prices():
    """Get live IEX market prices."""
    client = get_atlas_client()
    return await client.get_iex_prices()


@router.get("/fuel-mix")
async def fuel_mix():
    """Get live fuel mix data."""
    client = get_atlas_client()
    return await client.get_fuel_mix()


@router.get("/state/{state}")
async def state_demand(state: str):
    """Get state-specific demand."""
    client = get_atlas_client()
    return await client.get_state_demand(state)
