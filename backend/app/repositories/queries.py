"""Query helpers: project resolution and filter builders (all filtering happens in SQL)."""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import ColumnElement, case, or_, select
from sqlalchemy.orm import Session

from app.models import ErrorGroup, LogEntry, Project, Service

SEVERITY_RANK = case(
    (LogEntry.severity == "critical", 4),
    (LogEntry.severity == "error", 3),
    (LogEntry.severity == "warning", 2),
    (LogEntry.severity == "info", 1),
    else_=0,
)
GROUP_SEVERITY_RANK = case(
    (ErrorGroup.severity == "critical", 4),
    (ErrorGroup.severity == "error", 3),
    (ErrorGroup.severity == "warning", 2),
    else_=1,
)


def resolve_project(db: Session, project_id: uuid.UUID | None) -> Project:
    if project_id is not None:
        project = db.get(Project, project_id)
        if project is None:
            raise HTTPException(404, "Project not found")
        return project
    project = db.scalars(select(Project).order_by(Project.created_at)).first()
    if project is None:
        project = Project(name="Default Project", description="Created automatically on first use")
        db.add(project)
        db.commit()
    return project


def like(q: str) -> str:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def log_filters(
    project_id: uuid.UUID,
    q: str | None = None,
    severity: str | None = None,
    service: str | None = None,
    environment: str | None = None,
    error_group_id: uuid.UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    upload_id: uuid.UUID | None = None,
) -> list[ColumnElement[bool]]:
    clauses: list[ColumnElement[bool]] = [LogEntry.project_id == project_id]
    if q:
        pat = like(q.strip())
        clauses.append(
            or_(
                LogEntry.message.ilike(pat, escape="\\"),
                LogEntry.exception_type.ilike(pat, escape="\\"),
                LogEntry.request_id.ilike(pat, escape="\\"),
                LogEntry.trace_id.ilike(pat, escape="\\"),
                LogEntry.stack_trace.ilike(pat, escape="\\"),
            )
        )
    if severity:
        clauses.append(LogEntry.severity.in_([s.strip().lower() for s in severity.split(",") if s.strip()]))
    if service:
        clauses.append(LogEntry.service_id.in_(select(Service.id).where(Service.project_id == project_id, Service.name == service)))
    if environment:
        clauses.append(LogEntry.environment == environment)
    if error_group_id:
        clauses.append(LogEntry.error_group_id == error_group_id)
    if upload_id:
        clauses.append(LogEntry.upload_id == upload_id)
    if start:
        clauses.append(LogEntry.timestamp >= start)
    if end:
        clauses.append(LogEntry.timestamp <= end)
    return clauses
