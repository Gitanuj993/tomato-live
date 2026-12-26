
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Tomato Live"
    environment: str = "dev"

    database_url: str = "postgresql+asyncpg://postgres:root@localhost:5432/tomato"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=1440, gt=0)

    webhook_secret: str = "whsec_aiopen_r2_test"
    webhook_tolerance_seconds: int = Field(default=300, gt=0)

    eval_enabled: bool = False

    dispatch_radius_m: int = Field(default=3000, gt=0)
    offer_ttl_seconds: int = Field(default=30, gt=0)
    rider_offline_seconds: int = Field(default=60, gt=0)

    @field_validator("database_url")
    @classmethod
    def async_driver(cls, v: str) -> str:
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+asyncpg://" + v[len(prefix):]
        return v

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, v: str) -> str:
        # Hosts like Render hand out postgres:// or postgresql:// URLs.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+asyncpg://" + v[len(prefix):]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings() # type: ignore
