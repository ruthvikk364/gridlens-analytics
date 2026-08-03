from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://gridlens:gridlens_dev@localhost:5433/gridlens"
    DATABASE_URL_SYNC: str = "postgresql://gridlens:gridlens_dev@localhost:5433/gridlens"
    REDIS_URL: str = "redis://localhost:6380/0"
    API_PREFIX: str = "/api/v1"

    ENERGY_ATLAS_API_KEY: str = ""

    model_config = {"env_prefix": "GRIDLENS_"}


settings = Settings()
