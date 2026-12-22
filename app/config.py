from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Tomato Live"
    environment: str = "dev"

    database_url: str = "postgresql+asyncpg://tomato:tomato@localhost:5432/tomato"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me"
    jwt_expire_minutes: int = 60 * 24

    webhook_secret: str = "whsec_aiopen_r2_test"
    webhook_tolerance_seconds: int = 300

    eval_enabled: bool = False

    dispatch_radius_m: int = 3000
    offer_ttl_seconds: int = 30
    rider_offline_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()