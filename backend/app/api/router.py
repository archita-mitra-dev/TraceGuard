from fastapi import APIRouter

from app.api import demo, errors, insights, logs, projects
from app.core.config import get_settings
from app.core.database import engine
from app.parsers.registry import FORMATS

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(projects.router)
api_router.include_router(logs.router)
api_router.include_router(errors.router)
api_router.include_router(insights.router)
api_router.include_router(demo.router)


@api_router.get("/logs-formats", tags=["logs"])
def supported_formats() -> dict:
    return {"formats": FORMATS}


@api_router.get("/system/config", tags=["system"])
def runtime_config() -> dict:
    """Non-secret runtime limits & retention policy for display in Settings."""
    s = get_settings()
    return {
        "environment": s.environment,
        "demo_mode": s.demo_mode,
        "max_upload_mb": s.max_upload_mb,
        "max_log_lines": s.max_log_lines,
        "log_retention_days": s.log_retention_days,
        "rate_limit_per_minute": s.rate_limit_per_minute,
        "database_dialect": engine.dialect.name,
    }
