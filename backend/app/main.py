from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.router import api_router
from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.ratelimit import RateLimitMiddleware
from app.services.demo import seed_demo
from app.services.retention import purge_old_logs

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # In production, migrations (alembic upgrade head) own the schema.
    # create_all keeps first-run local development and tests friction-free.
    import app.models  # noqa: F401  (register models)

    Base.metadata.create_all(bind=engine)
    if settings.demo_mode and settings.auto_seed_demo:
        with Session(engine) as db:
            seed_demo(db)
    with Session(engine) as db:
        purge_old_logs(db, settings.log_retention_days)
    yield


app = FastAPI(
    title="TraceGuard API",
    version="0.1.0",
    description="Failure intelligence: log parsing, error grouping, anomalies, flaky tests, incidents.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_middleware(RateLimitMiddleware, limit_per_minute=settings.rate_limit_per_minute)
app.include_router(api_router)


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception) -> JSONResponse:
    # Never leak internals or environment details.
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/v1/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "service": settings.app_name, "environment": settings.environment}
