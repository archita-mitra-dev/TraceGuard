from datetime import timedelta

from sqlalchemy import func, select

from app.core.timeutil import as_utc
from app.models import AnomalyEvent, ErrorGroup, Incident, IncidentEvidence, LogEntry, Service

HINTS = [  # (keywords, possible cause, investigation step)
    (("database", "connection pool", "sql"), "database availability or connection exhaustion", "Check database health and pool usage."),
    (("timeout", "timed out"), "a slow or unreachable dependency", "Check latency of downstream services."),
    (("auth", "token", "unauthorized"), "credential or token validation problems", "Check token expiry, keys and auth config."),
    (("memory", "heap", "oom"), "memory pressure", "Review memory usage and recent allocation changes."),
]


def create_incident(db, project_id, title, start, end) -> Incident:
    where = (LogEntry.project_id == project_id, LogEntry.timestamp >= start, LogEntry.timestamp <= end,
             LogEntry.severity.in_(("error", "critical")))
    total = db.scalar(select(func.count(LogEntry.id)).where(*where))
    if not total:
        raise ValueError("No error logs in that time range")
    gids = [g for g in db.scalars(select(LogEntry.error_group_id).where(*where).group_by(LogEntry.error_group_id)
                                  .order_by(func.count().desc()).limit(10)) if g]
    names = list(db.scalars(select(Service.name).join(LogEntry, LogEntry.service_id == Service.id).where(*where).distinct()))
    anomalies = [a for a in db.scalars(select(AnomalyEvent).where(AnomalyEvent.project_id == project_id))
                 if as_utc(a.window_start) <= end and as_utc(a.window_start) + timedelta(hours=1) > start]
    critical = db.scalar(select(func.count(LogEntry.id)).where(*where, LogEntry.severity == "critical"))
    inc = Incident(project_id=project_id, title=title, severity="critical" if critical else "error",
                   started_at=start, ended_at=end, affected_services=names, occurrence_count=total,
                   error_group_ids=[str(g) for g in gids], anomaly_ids=[str(a.id) for a in anomalies])
    db.add(inc)
    db.flush()
    for gid in gids[:5]:
        log = db.scalars(select(LogEntry).where(*where, LogEntry.error_group_id == gid)
                         .order_by(LogEntry.timestamp).limit(1)).first()
        db.add(IncidentEvidence(incident_id=inc.id, log_entry_id=log.id, kind="log",
                                note=log.raw[:1000], occurred_at=log.timestamp))
    for a in anomalies:
        db.add(IncidentEvidence(incident_id=inc.id, kind="anomaly", note=a.explanation, occurred_at=a.window_start))
    db.commit()
    return inc


def build_report(db, inc: Incident) -> dict:
    ids = set(inc.error_group_ids)
    groups = [g for g in db.scalars(select(ErrorGroup).where(ErrorGroup.project_id == inc.project_id)) if str(g.id) in ids]
    text = " ".join(f"{g.title} {g.normalized_message}" for g in groups).lower()
    hits = [h for h in HINTS if any(k in text for k in h[0])]
    evidence = db.scalars(select(IncidentEvidence).where(IncidentEvidence.incident_id == inc.id)
                          .order_by(IncidentEvidence.occurred_at))
    return {
        "title": inc.title, "severity": inc.severity, "status": inc.status,
        "start": as_utc(inc.started_at).isoformat(), "end": as_utc(inc.ended_at).isoformat(),
        "affected_services": inc.affected_services, "occurrences": inc.occurrence_count,
        "symptoms": [g.title for g in groups],
        "possible_causes": [f"Possible cause: {h[1]}" for h in hits] or ["Not enough evidence to suggest a cause."],
        "investigation_steps": [h[2] for h in hits] + ["Compare the start time with recent deployments and config changes."],
        "confidence": "medium" if hits and inc.anomaly_ids else "low",
        "timeline": [{"time": as_utc(e.occurred_at).isoformat(), "kind": e.kind, "detail": e.note} for e in evidence],
    }


def to_markdown(r: dict) -> str:
    out = [f"# {r['title']}", "", f"Severity: {r['severity']} | Confidence: {r['confidence']}",
           f"Window: {r['start']} to {r['end']}", f"Services: {', '.join(r['affected_services']) or 'unknown'}",
           f"Error occurrences: {r['occurrences']}"]
    for key, head in (("symptoms", "Observed symptoms"), ("possible_causes", "Potential contributing factors"),
                      ("investigation_steps", "Investigation steps")):
        out += ["", f"## {head}", *[f"- {x}" for x in r[key]]]
    out += ["", "## Evidence timeline"]
    for e in r["timeline"]:
        out += [f"- {e['time']} ({e['kind']})", *[f"      {line}" for line in e["detail"].splitlines()]]
    return "\n".join(out) + "\n"
