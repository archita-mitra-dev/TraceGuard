import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.timeutil import as_utc
from app.ml.grouping import DBSCAN_EPS, MATCH_THRESHOLD, MIN_MEMBER_SIMILARITY
from app.models import ErrorGroup, ErrorGroupOccurrence, LogEntry, Service
from app.repositories.queries import GROUP_SEVERITY_RANK, like, resolve_project
from app.schemas import (
    CountItem,
    ErrorGroupDetail,
    ErrorGroupOut,
    GroupingExplanation,
    GroupMember,
    LogEntryOut,
    Page,
    TrendPoint,
)

router = APIRouter(prefix="/errors", tags=["errors"])
TREND_HOURS = 24


def _services_for(db: Session, group_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    out: dict[uuid.UUID, list[str]] = defaultdict(list)
    if not group_ids:
        return out
    rows = db.execute(
        select(LogEntry.error_group_id, Service.name)
        .join(Service, Service.id == LogEntry.service_id)
        .where(LogEntry.error_group_id.in_(group_ids))
        .group_by(LogEntry.error_group_id, Service.name)
        .order_by(Service.name)
    ).all()
    for gid, name in rows:
        out[gid].append(name)
    return out


def _latest_window(db: Session, project_id: uuid.UUID) -> datetime | None:
    value = db.scalar(
        select(func.max(ErrorGroupOccurrence.window_start))
        .join(ErrorGroup, ErrorGroup.id == ErrorGroupOccurrence.error_group_id)
        .where(ErrorGroup.project_id == project_id)
    )
    return as_utc(value)


def _sparklines(db: Session, project_id: uuid.UUID, group_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[int]]:
    """Counts for the last 24 hourly windows, ending at the project's most recent data."""
    latest = _latest_window(db, project_id)
    result = {gid: [0] * TREND_HOURS for gid in group_ids}
    if latest is None or not group_ids:
        return result
    first = latest - timedelta(hours=TREND_HOURS - 1)
    rows = db.execute(
        select(ErrorGroupOccurrence.error_group_id, ErrorGroupOccurrence.window_start, func.sum(ErrorGroupOccurrence.count))
        .where(ErrorGroupOccurrence.error_group_id.in_(group_ids), ErrorGroupOccurrence.window_start >= first)
        .group_by(ErrorGroupOccurrence.error_group_id, ErrorGroupOccurrence.window_start)
    ).all()
    for gid, window, count in rows:
        idx = int((as_utc(window) - first).total_seconds() // 3600)
        if 0 <= idx < TREND_HOURS:
            result[gid][idx] += int(count)
    return result


def _group_out(g: ErrorGroup, services: list[str], trend: list[int]) -> dict:
    return dict(
        id=g.id, fingerprint=g.fingerprint, title=g.title, error_type=g.error_type, severity=g.severity,
        occurrence_count=g.occurrence_count, first_seen=g.first_seen, last_seen=g.last_seen,
        services=services, trend=trend,
    )


@router.get("/groups", response_model=Page[ErrorGroupOut])
def list_groups(
    project_id: uuid.UUID | None = None,
    q: str | None = Query(None, max_length=200),
    severity: str | None = None,
    service: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    sort: Literal["occurrences", "last_seen", "first_seen", "severity"] = "occurrences",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    project = resolve_project(db, project_id)
    where = [ErrorGroup.project_id == project.id]
    if q:
        pat = like(q.strip())
        where.append(
            or_(
                ErrorGroup.title.ilike(pat, escape="\\"),
                ErrorGroup.error_type.ilike(pat, escape="\\"),
                ErrorGroup.normalized_message.ilike(pat, escape="\\"),
                ErrorGroup.fingerprint.ilike(pat, escape="\\"),
            )
        )
    if severity:
        where.append(ErrorGroup.severity.in_([s.strip().lower() for s in severity.split(",") if s.strip()]))
    if service:
        where.append(
            ErrorGroup.id.in_(
                select(LogEntry.error_group_id).join(Service, Service.id == LogEntry.service_id).where(Service.name == service)
            )
        )
    if start:
        where.append(ErrorGroup.last_seen >= start)
    if end:
        where.append(ErrorGroup.first_seen <= end)
    total = db.scalar(select(func.count(ErrorGroup.id)).where(*where)) or 0
    key = {
        "occurrences": ErrorGroup.occurrence_count,
        "last_seen": ErrorGroup.last_seen,
        "first_seen": ErrorGroup.first_seen,
        "severity": GROUP_SEVERITY_RANK,
    }[sort]
    groups = list(
        db.scalars(
            select(ErrorGroup).where(*where)
            .order_by(key.desc() if order == "desc" else key.asc(), ErrorGroup.id)
            .offset((page - 1) * page_size).limit(page_size)
        )
    )
    ids = [g.id for g in groups]
    services, spark = _services_for(db, ids), _sparklines(db, project.id, ids)
    return Page(items=[ErrorGroupOut(**_group_out(g, services.get(g.id, []), spark[g.id])) for g in groups],
                total=total, page=page, page_size=page_size)


@router.get("/groups/{group_id}", response_model=ErrorGroupDetail)
def get_group(group_id: uuid.UUID, db: Session = Depends(get_db)):
    g = db.get(ErrorGroup, group_id)
    if g is None:
        raise HTTPException(404, "Error group not found")
    service_counts = [
        CountItem(name=n, count=c)
        for n, c in db.execute(
            select(Service.name, func.count(LogEntry.id))
            .join(LogEntry, LogEntry.service_id == Service.id)
            .where(LogEntry.error_group_id == g.id)
            .group_by(Service.name).order_by(func.count(LogEntry.id).desc())
        ).all()
    ]
    timeline_rows = db.execute(
        select(ErrorGroupOccurrence.window_start, func.sum(ErrorGroupOccurrence.count))
        .where(ErrorGroupOccurrence.error_group_id == g.id)
        .group_by(ErrorGroupOccurrence.window_start).order_by(ErrorGroupOccurrence.window_start)
    ).all()
    samples = db.execute(
        select(LogEntry, Service.name).join(Service, Service.id == LogEntry.service_id, isouter=True)
        .where(LogEntry.error_group_id == g.id).order_by(LogEntry.timestamp.desc()).limit(10)
    ).all()
    info = g.cluster_info or {}
    spark = _sparklines(db, g.project_id, [g.id])[g.id]
    return ErrorGroupDetail(
        **_group_out(g, [c.name for c in service_counts], spark),
        representative_stack=g.representative_stack,
        normalized_message=g.normalized_message,
        service_counts=service_counts,
        timeline=[TrendPoint(window_start=w, count=int(c)) for w, c in timeline_rows],
        grouping=GroupingExplanation(
            normalized_message=g.normalized_message,
            fingerprint=g.fingerprint,
            members=[GroupMember(**m) for m in info.get("members", [])],
            shared_tokens=info.get("shared_tokens", []),
            similarity_threshold=round(1 - DBSCAN_EPS, 2),
            min_member_similarity=MIN_MEMBER_SIMILARITY,
            method=f"TF-IDF cosine similarity + DBSCAN (join existing group at >= {MATCH_THRESHOLD})",
        ),
        sample_logs=[
            LogEntryOut(
                id=e.id, timestamp=e.timestamp, severity=e.severity, service=n, environment=e.environment,
                message=e.message, exception_type=e.exception_type, request_id=e.request_id,
                trace_id=e.trace_id, error_group_id=e.error_group_id,
            )
            for e, n in samples
        ],
    )


@router.get("/trends", response_model=list[TrendPoint])
def error_trends(
    project_id: uuid.UUID | None = None,
    error_group_id: uuid.UUID | None = None,
    service: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    bucket_hours: int = Query(1, ge=1, le=24),
    db: Session = Depends(get_db),
):
    """Error-group occurrences over time, aggregated from stored hourly windows."""
    project = resolve_project(db, project_id)
    where = [ErrorGroup.project_id == project.id]
    if error_group_id:
        where.append(ErrorGroupOccurrence.error_group_id == error_group_id)
    if service:
        where.append(ErrorGroupOccurrence.service_id.in_(select(Service.id).where(Service.project_id == project.id, Service.name == service)))
    if start:
        where.append(ErrorGroupOccurrence.window_start >= start)
    if end:
        where.append(ErrorGroupOccurrence.window_start <= end)
    rows = db.execute(
        select(ErrorGroupOccurrence.window_start, func.sum(ErrorGroupOccurrence.count))
        .join(ErrorGroup, ErrorGroup.id == ErrorGroupOccurrence.error_group_id)
        .where(*where).group_by(ErrorGroupOccurrence.window_start).order_by(ErrorGroupOccurrence.window_start)
    ).all()
    buckets: dict[datetime, int] = defaultdict(int)
    for window, count in rows:
        w = as_utc(window)
        epoch_hours = int(w.timestamp() // 3600)
        key_hours = epoch_hours - (epoch_hours % bucket_hours)
        buckets[datetime.fromtimestamp(key_hours * 3600, tz=w.tzinfo)] += int(count)
    return [TrendPoint(window_start=k, count=v) for k, v in sorted(buckets.items())]
