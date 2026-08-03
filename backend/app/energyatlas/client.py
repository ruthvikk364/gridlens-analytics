"""
India Energy Atlas API client (energymap.in)
Free Sandbox: 100 calls/day, 3 calls/min, 60 days history
"""
import httpx
from app.config import settings

BASE_URL = "https://api.energymap.in/developer/v1"


class EnergyAtlasClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or getattr(settings, 'ENERGY_ATLAS_API_KEY', None)
        self.headers = {"X-API-Key": self.api_key} if self.api_key else {}

    async def _get(self, path: str, params: dict | None = None) -> dict:
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.get(f"{BASE_URL}{path}", headers=self.headers, params=params)
                if resp.status_code == 200:
                    return {"status": "ok", "data": resp.json()}
                return {"status": "error", "code": resp.status_code, "message": resp.text[:300]}
            except Exception as e:
                return {"status": "error", "message": str(e)}

    async def get_grid_demand(self, state: str | None = None) -> dict:
        params = {"state": state} if state else None
        return await self._get("/grid/demand/latest", params)

    async def get_demand_history(self, state: str | None = None) -> dict:
        params = {"state": state} if state else None
        return await self._get("/grid/demand/history", params)

    async def get_frequency(self) -> dict:
        return await self._get("/grid/frequency")

    async def get_iex_prices(self) -> dict:
        return await self._get("/market/iex/latest")

    async def get_iex_spread(self) -> dict:
        return await self._get("/market/iex/spread")

    async def get_fuel_mix(self) -> dict:
        return await self._get("/fuel-mix/latest")

    async def get_state_demand(self, state: str) -> dict:
        return await self._get("/grid/demand/latest", {"state": state})

    async def get_weather(self) -> dict:
        return await self._get("/grid/weather")


_client: EnergyAtlasClient | None = None


def get_atlas_client() -> EnergyAtlasClient:
    global _client
    if _client is None:
        _client = EnergyAtlasClient()
    return _client
