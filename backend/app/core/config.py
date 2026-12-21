"""Environment-driven configuration. No secrets are hardcoded."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "TraceGuard"
    environment: str = "development"
    # Local default is SQLite so the app runs with zero setup.
    # Production should set a PostgreSQL URL (Neon / Supabase).
    database_url: str = "sqlite:///./traceguard.db"
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 10
    max_log_lines: int = 100_000
    rate_limit_per_minute: int = 120
    demo_mode: bool = True
    auto_seed_demo: bool = True
    log_retention_days: int = 0  # 0 keeps logs forever

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        # Render/Neon/Supabase often hand out postgres:// or postgresql:// URLs.
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
