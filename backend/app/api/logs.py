import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models import ErrorGroup, LogEntry, Service
from app.repositories.queries import SEVERITY_RANK, log_filters, resolve_project
from app.schemas import (
    CountItem,
    GroupRef,
    LogEntryDetail,
    LogEntryOut,
    LogSummaryOut,
    Page,
    ServiceHealthItem,
    UploadSummaryOut,
)
from app.services.anomalies import run_detection
from app.services.ingestion import UploadError, ingest_log_file

router = APIRouter(prefix="/logs", tags=["logs"])
settings = get_settings()


def _entry_out(entry: LogEntry, service_name: str | None) -> LogEntryOut:
    return LogEntryOut(
        id=entry.id,
        timestamp=entry.timestamp,
        severity=entry.severity,
        service=service_name,
        environment=entry.environment,
        message=entry.message,
        exception_type=entry.exception_type,
        request_id=entry.request_id,
        trace_id=entry.trace_id,
        error_group_id=entry.error_group_id,
    )


@router.post("/upload", response_model=UploadSummaryOut, status_code=201)
def upload_logs(
    file: UploadFile = File(...),
    format: str = Form("auto"),
    environment: str | None = Form(None),
    project_id: uuid.UUID | None = Form(None),
    db: Session = Depends(get_db),
):
    project = resolve_project(db, project_id)
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)  # never buffer more than limit+1 bytes
    try:
        summary = ingest_log_file(db, project, file.filename or "upload.log", data, format.lower(), environment, settings)
    except UploadError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, exc.message)
    run_detection(db, project.id)
    return UploadSummaryOut(**summary.__dict__)


@router.get("/summary", response_model=LogSummaryOut)
def logs_summary(
    project_id: uuid.UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    db: Session = Depends(get_db),
):
    project = resolve_project(db, project_id)
    where = log_filters(project.id, start=start, end=end)
    total = db.scalar(select(func.count(LogEntry.id)).where(*where)) or 0
    by_sev = dict(db.execute(select(LogEntry.severity, func.count()).where(*where).group_by(LogEntry.severity)).all())
    by_service = [
        CountItem(name=n or "unknown", count=c)
        for n, c in db.execute(
            select(Service.name, func.count(LogEntry.id))
            .join(Service, Service.id == LogEntry.service_id, isouter=True)
            .where(*where)
            .group_by(Service.name)
            .order_by(func.count(LogEntry.id).desc())
        ).all()
    ]
    by_env = [
        CountItem(name=n or "unspecified", count=c)
        for n, c in db.execute(
            select(LogEntry.environment, func.count()).where(*where).group_by(LogEntry.environment).order_by(func.count().desc())
        ).all()
    ]
    health_rows = db.execute(
        select(
            Service.name,
            func.count(LogEntry.id),
            func.coalesce(func.sum(case((LogEntry.severity == "warning", 1), else_=0)), 0),
            func.coalesce(func.sum(case((LogEntry.severity == "error", 1), else_=0)), 0),
            func.coalesce(func.sum(case((LogEntry.severity == "critical", 1), else_=0)), 0),
        )
        .join(Service, Service.id == LogEntry.service_id, isouter=True)
        .where(*where)
        .group_by(Service.name)
        .order_by(func.count(LogEntry.id).desc())
    ).all()
    service_health = []
    for name, svc_total, warns, errs, crits in health_rows:
        warns_i, errs_i, crits_i = int(warns or 0), int(errs or 0), int(crits or 0)
        rate = round((errs_i + crits_i) / svc_total, 4) if svc_total else 0.0
        status = "critical" if crits_i > 0 else "degraded" if errs_i > 0 else "warning" if warns_i > 0 else "healthy"
        service_health.append(
            ServiceHealthItem(
                service=name or "unknown",
                total=svc_total,
                warnings=warns_i,
                errors=errs_i,
                critical=crits_i,
                error_rate=rate,
                status=status,
            )
        )
    first, last = db.execute(select(func.min(LogEntry.timestamp), func.max(LogEntry.timestamp)).where(*where)).one()
    groups = db.scalar(select(func.count(ErrorGroup.id)).where(ErrorGroup.project_id == project.id)) or 0
    return LogSummaryOut(
        total=total,
        by_severity={s: by_sev.get(s, 0) for s in ("debug", "info", "warning", "error", "critical")},
        by_service=by_service,
        by_environment=by_env,
        service_health=service_health,
        first_timestamp=first,
        last_timestamp=last,
        error_group_count=groups,
    )


@router.get("", response_model=Page[LogEntryOut])
def list_logs(
    project_id: uuid.UUID | None = None,
    q: str | None = Query(None, max_length=200),
    severity: str | None = None,
    service: str | None = None,
    environment: str | None = None,
    error_group_id: uuid.UUID | None = None,
    upload_id: uuid.UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    sort: Literal["timestamp", "severity"] = "timestamp",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    project = resolve_project(db, project_id)
    where = log_filters(project.id, q, severity, service, environment, error_group_id, start, end, upload_id)
    total = db.scalar(select(func.count(LogEntry.id)).where(*where)) or 0
    key = LogEntry.timestamp if sort == "timestamp" else SEVERITY_RANK
    ordering = key.desc() if order == "desc" else key.asc()
    rows = db.execute(
        select(LogEntry, Service.name)
        .join(Service, Service.id == LogEntry.service_id, isouter=True)
        .where(*where)
        .order_by(ordering, LogEntry.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page(items=[_entry_out(e, n) for e, n in rows], total=total, page=page, page_size=page_size)


@router.get("/{log_id}", response_model=LogEntryDetail)
def get_log(log_id: uuid.UUID, db: Session = Depends(get_db)):
    row = db.execute(
        select(LogEntry, Service.name).join(Service, Service.id == LogEntry.service_id, isouter=True).where(LogEntry.id == log_id)
    ).first()
    if row is None:
        raise HTTPException(404, "Log entry not found")
    entry, service_name = row
    group = db.get(ErrorGroup, entry.error_group_id) if entry.error_group_id else None

    nearby: list[LogEntryOut] = []
    if entry.timestamp is not None:
        base = [LogEntry.project_id == entry.project_id, LogEntry.service_id == entry.service_id, LogEntry.id != entry.id]
        before = db.execute(
            select(LogEntry, Service.name).join(Service, Service.id == LogEntry.service_id, isouter=True)
            .where(*base, LogEntry.timestamp <= entry.timestamp).order_by(LogEntry.timestamp.desc()).limit(5)
        ).all()
        after = db.execute(
            select(LogEntry, Service.name).join(Service, Service.id == LogEntry.service_id, isouter=True)
            .where(*base, LogEntry.timestamp > entry.timestamp).order_by(LogEntry.timestamp.asc()).limit(5)
        ).all()
        nearby = [_entry_out(e, n) for e, n in [*reversed(before), *after]]

    base_out = _entry_out(entry, service_name)
    return LogEntryDetail(
        **base_out.model_dump(),
        raw=entry.raw,
        stack_trace=entry.stack_trace,
        file_name=entry.file_name,
        function_name=entry.function_name,
        line_number=entry.line_number,
        upload_id=entry.upload_id,
        error_group=GroupRef(id=group.id, title=group.title, fingerprint=group.fingerprint) if group else None,
        nearby=nearby,
    )
