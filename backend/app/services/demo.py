"""Deterministic synthetic demo data, pushed through the same pipeline as real uploads."""
import json
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import get_settings
from app.models import Project
from app.services.anomalies import run_detection
from app.services.incidents import create_incident
from app.services.ingestion import ingest_log_file
from app.services.testing import ingest_junit

NAME = "Demo (synthetic data)"
START = datetime(2026, 12, 1, tzinfo=timezone.utc)
SPIKE_HOUR = 40
ERRORS = [  # service, level, message
    ("orders", "ERROR", "Database connection failed for host db-{:02d}"),
    ("payments", "ERROR", "Request to gateway timed out after {}000 ms"),
    ("auth", "ERROR", "Authentication token expired for user {}"),
    ("search", "WARNING", "High memory usage: heap at {} percent"),
]


def _logs() -> bytes:
    rng, out = random.Random(42), []
    for hour in range(48):
        events = [(s, "INFO", "Request {} completed") for s, _, _ in ERRORS for _ in range(40)]
        events += [e for e in ERRORS for _ in range(rng.randint(1, 3))]
        if hour == SPIKE_HOUR:
            events += [ERRORS[0]] * 40
        for service, level, message in events:
            at = START + timedelta(hours=hour, seconds=rng.randrange(3600))
            out.append(json.dumps({"timestamp": at.isoformat(), "level": level, "service": service,
                                   "environment": "production", "message": message.format(rng.randint(1, 90))}))
    return "\n".join(out).encode()


def _junit(run: int) -> bytes:
    fail = '<failure message="assertion failed"/>'
    cases = {"test_login": "", "test_signup": "", "test_search": "", "test_export": fail if run in (2, 5) else "", "test_refund": fail, "test_checkout_retry": fail if run % 2 else ""}
    body = "".join(f'<testcase classname="shop" name="{n}" time="0.{run + 1}">{r}</testcase>' for n, r in cases.items())
    stamp = (START + timedelta(hours=run * 6)).isoformat()
    return f'<testsuite name="demo-suite" timestamp="{stamp}">{body}</testsuite>'.encode()


def demo_project(db):
    return db.scalar(select(Project).where(Project.name == NAME, Project.is_demo.is_(True)))


def seed_demo(db, reset: bool = False) -> Project:
    existing = demo_project(db)
    if existing and not reset:
        return existing
    if existing:
        db.delete(existing)
        db.commit()
    project = Project(name=NAME, description="Synthetic data for exploring TraceGuard", is_demo=True)
    db.add(project)
    db.commit()
    ingest_log_file(db, project, "demo.jsonl", _logs(), "auto", "production",
                    get_settings().model_copy(update={"max_upload_mb": 10, "max_log_lines": 100_000}))
    run_detection(db, project.id)
    for run in range(8):
        ingest_junit(db, project.id, _junit(run))
    spike = START + timedelta(hours=SPIKE_HOUR)
    create_incident(db, project.id, "Database error spike", spike, spike + timedelta(minutes=59, seconds=59))
    return project
