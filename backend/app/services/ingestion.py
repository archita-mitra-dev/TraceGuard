"""Log ingestion: validate -> detect/parse -> group -> persist. Uploaded bytes are never stored."""
from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePath

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.timeutil import as_utc, floor_hour
from app.ml.grouping import ExistingGroup, Sig, group_signatures, shared_tokens
from app.ml.normalize import make_signature
from app.models import (
    ErrorGroup,
    ErrorGroupOccurrence,
    LogEntry,
    LogUpload,
    Project,
    Service,
)
from app.parsers.base import SEVERITY_ORDER, ParsedRecord
from app.parsers.registry import FORMATS, PARSERS, detect_format

ALLOWED_EXTENSIONS = {".log", ".txt", ".out", ".jsonl", ".ndjson", ".json"}
GROUPED_SEVERITIES = {"warning", "error", "critical"}
INSERT_BATCH = 2000
MAX_MEMBERS_STORED = 50


class UploadError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class IngestSummary:
    upload_id: uuid.UUID
    filename: str
    detected_format: str
    parsed: int
    skipped: int
    skipped_samples: list[dict]
    missing_timestamps: int
    truncated: bool
    error_records: int
    groups_created: int
    groups_updated: int
    services: list[str] = field(default_factory=list)


def decode_and_validate(filename: str, data: bytes, settings: Settings) -> str:
    ext = PurePath(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadError(f"Unsupported file type '{ext or 'none'}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}", 415)
    if len(data) == 0:
        raise UploadError("The uploaded file is empty.")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise UploadError(f"File exceeds the {settings.max_upload_mb} MB upload limit.", 413)
    if b"\x00" in data[:8192]:
        raise UploadError("File appears to be binary, not text.", 415)
    text = data.decode("utf-8", errors="replace")
    if text.count("\ufffd") > max(10, len(text) * 0.02):
        raise UploadError("File is not valid UTF-8 text.", 415)
    return text


def _record_signature(rec: ParsedRecord):
    return make_signature(rec.message, rec.exception_type)


def ingest_log_file(
    db: Session,
    project: Project,
    filename: str,
    data: bytes,
    fmt: str,
    environment: str | None,
    settings: Settings,
) -> IngestSummary:
    if fmt not in FORMATS:
        raise UploadError(f"Unknown format '{fmt}'. Choose one of: {', '.join(FORMATS)}")
    text = decode_and_validate(filename, data, settings)
    lines = text.splitlines()
    chosen = detect_format(lines) if fmt == "auto" else fmt
    result = PARSERS[chosen].parse(lines, max_records=settings.max_log_lines)  # type: ignore[arg-type]
    records = result.records
    if not records:
        raise UploadError(
            f"No log records could be parsed using the '{chosen}' format. Try selecting a different format.", 422
        )

    default_service = PurePath(filename).stem or "unknown"
    for rec in records:
        rec.service = (rec.service or default_service)[:120]
        rec.environment = (rec.environment or environment or None)
        if rec.timestamp is not None:
            rec.timestamp = as_utc(rec.timestamp)

    upload = LogUpload(
        project_id=project.id,
        filename=PurePath(filename).name[:255],
        detected_format=chosen,
        parsed_count=len(records),
        skipped_count=result.skipped,
        size_bytes=len(data),
    )
    db.add(upload)
    db.flush()

    services = _ensure_services(db, project.id, {r.service for r in records if r.service})
    record_groups, created, updated = _assign_groups(db, project.id, records, services)

    rows = []
    for idx, rec in enumerate(records):
        rows.append(
            dict(
                id=uuid.uuid4(),
                project_id=project.id,
                upload_id=upload.id,
                service_id=services[rec.service].id if rec.service else None,
                error_group_id=record_groups.get(idx),
                timestamp=rec.timestamp,
                severity=rec.severity,
                environment=rec.environment,
                message=rec.message[:20000],
                raw=rec.raw[:50000],
                exception_type=(rec.exception_type or None) and rec.exception_type[:200],
                stack_trace=(rec.stack_trace or None) and rec.stack_trace[:50000],
                request_id=rec.request_id[:100] if rec.request_id else None,
                trace_id=rec.trace_id[:100] if rec.trace_id else None,
                file_name=rec.file_name[:255] if rec.file_name else None,
                function_name=rec.function_name[:200] if rec.function_name else None,
                line_number=rec.line_number,
            )
        )
    for i in range(0, len(rows), INSERT_BATCH):
        db.execute(insert(LogEntry), rows[i : i + INSERT_BATCH])
    db.commit()

    return IngestSummary(
        upload_id=upload.id,
        filename=upload.filename,
        detected_format=chosen,
        parsed=len(records),
        skipped=result.skipped,
        skipped_samples=result.skipped_samples,
        missing_timestamps=sum(1 for r in records if r.timestamp is None),
        truncated=result.truncated,
        error_records=len(record_groups),
        groups_created=created,
        groups_updated=updated,
        services=sorted(services),
    )


def _ensure_services(db: Session, project_id: uuid.UUID, names: set[str]) -> dict[str, Service]:
    existing = {s.name: s for s in db.scalars(select(Service).where(Service.project_id == project_id))}
    for name in names:
        if name not in existing:
            svc = Service(project_id=project_id, name=name)
            db.add(svc)
            existing[name] = svc
    db.flush()
    return {n: existing[n] for n in names}


def _assign_groups(
    db: Session, project_id: uuid.UUID, records: list[ParsedRecord], services: dict[str, Service]
) -> tuple[dict[int, uuid.UUID], int, int]:
    """Group warning+ records. Returns (record index -> group id, groups created, groups updated)."""
    candidates = [i for i, r in enumerate(records) if r.severity in GROUPED_SEVERITIES]
    if not candidates:
        return {}, 0, 0

    # 1. Aggregate unique signatures.
    sig_of: dict[int, str] = {}
    sigs: dict[str, Sig] = {}
    for i in candidates:
        s = _record_signature(records[i])
        sig_of[i] = s.fingerprint
        if s.fingerprint in sigs:
            sigs[s.fingerprint].count += 1
        else:
            sigs[s.fingerprint] = Sig(s.fingerprint, s.exception_type, s.normalized, 1)

    # 2. Compare with groups that already exist in this project (cross-upload recognition).
    existing_rows = list(db.scalars(select(ErrorGroup).where(ErrorGroup.project_id == project_id)))
    existing_by_id = {g.id: g for g in existing_rows}
    existing = [
        ExistingGroup(
            group_id=g.id,
            exception_type=g.error_type,
            normalized=g.normalized_message,
            member_fingerprints=set((g.cluster_info or {}).get("member_fingerprints", [])) | {g.fingerprint},
        )
        for g in existing_rows
    ]
    result = group_signatures(list(sigs.values()), existing)

    # 3. Create new groups, record fingerprint -> group id.
    fp_group: dict[str, uuid.UUID] = {}
    fp_similarity: dict[str, float] = {}
    new_group_ids: dict[uuid.UUID, tuple[ErrorGroup, list]] = {}
    for fp, (gid, sim) in result.to_existing.items():
        fp_group[fp] = gid  # type: ignore[assignment]
        fp_similarity[fp] = sim
    for cluster in result.new_clusters:
        rep = cluster.representative
        sample = next(records[i] for i in candidates if sig_of[i] == rep.fingerprint)
        group = ErrorGroup(
            project_id=project_id,
            fingerprint=rep.fingerprint,
            title=_title(sample),
            error_type=rep.exception_type,
            normalized_message=rep.normalized,
            severity="warning",
            occurrence_count=0,
            cluster_info={"member_fingerprints": [], "members": []},
        )
        db.add(group)
        db.flush()
        new_group_ids[group.id] = (group, cluster.members)
        for m in cluster.members:
            fp_group[m.fingerprint] = group.id
            fp_similarity[m.fingerprint] = cluster.similarity[m.fingerprint]

    # 4. Per-record assignment + per-group statistics.
    record_groups: dict[int, uuid.UUID] = {i: fp_group[sig_of[i]] for i in candidates}
    stats: dict[uuid.UUID, dict] = defaultdict(lambda: {"count": 0, "first": None, "last": None, "sev": "warning", "stack": None})
    windows: dict[tuple[uuid.UUID, uuid.UUID | None, datetime], int] = defaultdict(int)
    for i, gid in record_groups.items():
        rec = records[i]
        st = stats[gid]
        st["count"] += 1
        if SEVERITY_ORDER[rec.severity] > SEVERITY_ORDER[st["sev"]]:
            st["sev"] = rec.severity
        if rec.stack_trace and not st["stack"]:
            st["stack"] = rec.stack_trace
        if rec.timestamp:
            st["first"] = rec.timestamp if st["first"] is None else min(st["first"], rec.timestamp)
            st["last"] = rec.timestamp if st["last"] is None else max(st["last"], rec.timestamp)
            svc_id = services[rec.service].id if rec.service else None
            windows[(gid, svc_id, floor_hour(rec.timestamp))] += 1

    # 5. Apply statistics and cluster_info to group rows.
    created = len(new_group_ids)
    updated = 0
    members_by_group: dict[uuid.UUID, list[tuple[Sig, float]]] = defaultdict(list)
    for cluster in result.new_clusters:
        gid = fp_group[cluster.representative.fingerprint]
        for m in cluster.members:
            members_by_group[gid].append((m, cluster.similarity[m.fingerprint]))
    known_fps = {fp for g in existing for fp in g.member_fingerprints}
    for fp, (gid, sim) in result.to_existing.items():
        if fp not in known_fps:  # a *new* variant joined an existing group
            members_by_group[gid].append((sigs[fp], sim))

    for gid, st in stats.items():
        group = new_group_ids[gid][0] if gid in new_group_ids else existing_by_id[gid]
        if gid not in new_group_ids:
            updated += 1
        group.occurrence_count += st["count"]
        if gid in new_group_ids or SEVERITY_ORDER[st["sev"]] > SEVERITY_ORDER.get(group.severity, 0):
            group.severity = st["sev"]
        if st["stack"] and not group.representative_stack:
            group.representative_stack = st["stack"]
        first, last = as_utc(group.first_seen), as_utc(group.last_seen)
        if st["first"]:
            group.first_seen = st["first"] if first is None else min(first, st["first"])
            group.last_seen = st["last"] if last is None else max(last, st["last"])
        info = dict(group.cluster_info or {})
        fps = list(info.get("member_fingerprints", []))
        members = list(info.get("members", []))
        for sig, sim in members_by_group.get(gid, []):
            if sig.fingerprint not in fps:
                fps.append(sig.fingerprint)
                if len(members) < MAX_MEMBERS_STORED:
                    members.append({"fingerprint": sig.fingerprint, "normalized": sig.normalized, "count": sig.count, "similarity": sim})
        info["member_fingerprints"] = fps
        info["members"] = members
        info["shared_tokens"] = shared_tokens([Sig(m["fingerprint"], group.error_type, m["normalized"]) for m in members])
        group.cluster_info = info

    _upsert_occurrences(db, windows, existing_by_id.keys())
    db.flush()
    return record_groups, created, updated


def _upsert_occurrences(db: Session, windows: dict, existing_group_ids) -> None:
    existing_rows: dict[tuple, ErrorGroupOccurrence] = {}
    touched_existing = {k[0] for k in windows if k[0] in set(existing_group_ids)}
    if touched_existing:
        for row in db.scalars(select(ErrorGroupOccurrence).where(ErrorGroupOccurrence.error_group_id.in_(touched_existing))):
            existing_rows[(row.error_group_id, row.service_id, as_utc(row.window_start))] = row
    for (gid, svc_id, window), count in windows.items():
        row = existing_rows.get((gid, svc_id, window))
        if row:
            row.count += count
        else:
            db.add(ErrorGroupOccurrence(error_group_id=gid, service_id=svc_id, window_start=window, count=count))


def _title(rec: ParsedRecord) -> str:
    first = rec.message.strip().split("\n", 1)[0]
    return first[:160] or (rec.exception_type or "Unknown error")
