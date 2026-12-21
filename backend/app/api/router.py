from fastapi import APIRouter

from app.api import demo, errors, insights, logs, projects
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
