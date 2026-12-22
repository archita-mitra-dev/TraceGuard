import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.timeutil import as_utc
from app.ml.flaky import classify
from app.models import AnomalyEvent, Incident, Service, TestCase, TestExecution, TestSuite
from app.repositories.queries import resolve_project
from app.services import anomalies, incidents, testing

router = APIRouter()
Id = uuid.UUID | None


def row(obj) -> dict:
    return {
        c.name: as_utc(v) if isinstance((v := getattr(obj, c.name)), datetime) else v
        for c in obj.__table__.columns
    }


def found(obj):
    if obj is None:
        raise HTTPException(404, "Not found")
    return obj


def paged(db, stmt, page, size) -> dict:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    items = [row(x) for x in db.scalars(stmt.offset((page - 1) * size).limit(size))]
    return {"items": items, "total": total, "page": page, "page_size": size}


@router.post("/anomalies/detect", tags=["anomalies"])
def detect(project_id: Id = None, z: float = Query(3.5, ge=1, le=20), min_count: int = Query(5, ge=1, le=10000),
           db: Session = Depends(get_db)):
    return {"detected": anomalies.run_detection(db, resolve_project(db, project_id).id, z=z, min_count=min_count)}


@router.get("/anomalies", tags=["anomalies"])
def list_anomalies(project_id: Id = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                   db: Session = Depends(get_db)):
    p = resolve_project(db, project_id)
    stmt = select(AnomalyEvent).where(AnomalyEvent.project_id == p.id).order_by(AnomalyEvent.window_start.desc())
    result = paged(db, stmt, page, page_size)
    for item in result["items"]:
        service = db.get(Service, item["service_id"]) if item["service_id"] else None
        item["service"] = service.name if service else None
    return result


@router.get("/anomalies/{item_id}", tags=["anomalies"])
def get_anomaly(item_id: uuid.UUID, db: Session = Depends(get_db)):
    return row(found(db.get(AnomalyEvent, item_id)))


@router.post("/tests/upload", status_code=201, tags=["tests"])
def upload_tests(file: UploadFile = File(...), project_id: Id = None, db: Session = Depends(get_db)):
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "File too large")
    if not (file.filename or "").lower().endswith(".xml"):
        raise HTTPException(415, "Upload a JUnit .xml report")
    try:
        return testing.ingest_junit(db, resolve_project(db, project_id).id, data)
    except FileExistsError as exc:
        raise HTTPException(409, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


def analyse(db, case: TestCase, history=False) -> dict:
    runs = list(db.scalars(select(TestExecution).where(TestExecution.case_id == case.id)
                           .order_by(TestExecution.executed_at, TestExecution.run_label)))
    out = {"id": case.id, "name": case.name, "class_name": case.class_name,
           "average_duration": sum(r.duration_seconds for r in runs) / len(runs) if runs else 0,
           **classify([r.status for r in runs])}
    if history:
        out["history"] = [row(r) for r in runs]
    return out


def all_cases(db, project_id):
    p = resolve_project(db, project_id)
    return select(TestCase).join(TestSuite).where(TestSuite.project_id == p.id).order_by(TestCase.class_name, TestCase.name)


@router.get("/tests", tags=["tests"])
def list_tests(project_id: Id = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
               db: Session = Depends(get_db)):
    result = paged(db, all_cases(db, project_id), page, page_size)
    result["items"] = [analyse(db, db.get(TestCase, x["id"])) for x in result["items"]]
    return result


@router.get("/tests/flaky", tags=["tests"])
def flaky(project_id: Id = None, db: Session = Depends(get_db)):
    results = [analyse(db, c) for c in db.scalars(all_cases(db, project_id))]
    return sorted((r for r in results if r["classification"] == "potentially_flaky"), key=lambda r: -r["score"])


@router.get("/tests/{item_id}", tags=["tests"])
def get_test(item_id: uuid.UUID, db: Session = Depends(get_db)):
    return analyse(db, found(db.get(TestCase, item_id)), history=True)


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    start: datetime
    end: datetime
    project_id: Id = None


@router.post("/incidents", status_code=201, tags=["incidents"])
def create(body: IncidentCreate, db: Session = Depends(get_db)):
    start, end = as_utc(body.start), as_utc(body.end)
    if end <= start:
        raise HTTPException(422, "end must be after start")
    try:
        return row(incidents.create_incident(db, resolve_project(db, body.project_id).id, body.title, start, end))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/incidents", tags=["incidents"])
def list_incidents(project_id: Id = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                   db: Session = Depends(get_db)):
    p = resolve_project(db, project_id)
    stmt = select(Incident).where(Incident.project_id == p.id).order_by(Incident.started_at.desc())
    return paged(db, stmt, page, page_size)


@router.get("/incidents/{item_id}", tags=["incidents"])
def get_incident(item_id: uuid.UUID, db: Session = Depends(get_db)):
    return row(found(db.get(Incident, item_id)))


@router.get("/incidents/{item_id}/report", tags=["incidents"])
def report(item_id: uuid.UUID, format: str = Query("json", pattern="^(json|markdown)$"), db: Session = Depends(get_db)):
    data = incidents.build_report(db, found(db.get(Incident, item_id)))
    return PlainTextResponse(incidents.to_markdown(data), media_type="text/markdown") if format == "markdown" else data
