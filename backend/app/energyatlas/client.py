"""
India Energy Atlas API client (energymap.in)
Free Sandbox: 100 calls/day, 3 calls/min, 60 days history
"""
import httpx
from datetime import datetime
from app.config import settings

BASE_URL = "https://api.energymap.in/developer/v1"


class EnergyAtlasClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or getattr(settings, 'ENERGY_ATLAS_API_KEY', None)
        self.headers = {"X-API-Key": self.api_key} if self.api_key else {}

    async def get_grid_demand(self, state: str | None = None) -> dict:
        """Get current all-India or state-level grid demand."""
        async with httpx.AsyncClient(timeout=10) as client:
            params = {}
            if state:
                params["state"] = state
            try:
                resp = await client.get(f"{BASE_URL}/grid/demand", headers=self.headers, params=params)
                if resp.status_code == 200:
                    return {"status": "ok", "data": resp.json()}
                return {"status": "error", "code": resp.status_code, "message": resp.text[:200]}
            except Exception as e:
                return {"status": "error", "message": str(e)}

    async def get_frequency(self) -> dict:
        """Get current grid frequency."""
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.get(f"{BASE_URL}/grid/frequency", headers=self.headers)
                if resp.status_code == 200:
                    return {"status": "ok", "data": resp.json()}
                return {"status": "error", "code": resp.status_code, "message": resp.text[:200]}
            except Exception as e:
                return {"status": "error", "message": str(e)}

    async def get_iex_prices(self) -> dict:
        """Get current IEX DAM/RTM prices."""
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.get(f"{BASE_URL}/market/iex/prices", headers=self.headers)
                if resp.status_code == 200:
                    return {"status": "ok", "data": resp.json()}
                return {"status": "error", "code": resp.status_code, "message": resp.text[:200]}
            except Exception as e:
                return {"status": "error", "message": str(e)}

    async def get_fuel_mix(self) -> dict:
        """Get current fuel mix (coal, solar, wind, etc.)."""
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.get(f"{BASE_URL}/grid/fuel-mix", headers=self.headers)
                if resp.status_code == 200:
                    return {"status": "ok", "data": resp.json()}
                return {"status": "error", "code": resp.status_code, "message": resp.text[:200]}
            except Exception as e:
                return {"status": "error", "message": str(e)}

    async def get_state_demand(self, state: str) -> dict:
        """Get state-specific demand data."""
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.get(f"{BASE_URL}/grid/demand", headers=self.headers, params={"state": state})
                if resp.status_code == 200:
                    return {"status": "ok", "data": resp.json()}
                return {"status": "error", "code": resp.status_code, "message": resp.text[:200]}
            except Exception as e:
                return {"status": "error", "message": str(e)}


# Singleton
_client: EnergyAtlasClient | None = None


def get_atlas_client() -> EnergyAtlasClient:
    global _client
    if _client is None:
        _client = EnergyAtlasClient()
    return _client
