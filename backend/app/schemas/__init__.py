from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Generic, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict

from app.core.timeutil import as_utc

T = TypeVar("T")

# All API datetimes are timezone-aware UTC (SQLite returns naive values; normalise them).
UTCDatetime = Annotated[datetime, AfterValidator(as_utc)]


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- projects ----
class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


class ProjectOut(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None
    is_demo: bool
    created_at: UTCDatetime


# ---- logs ----
class SkippedSample(BaseModel):
    line: int
    text: str


class UploadSummaryOut(BaseModel):
    upload_id: uuid.UUID
    filename: str
    detected_format: str
    parsed: int
    skipped: int
    skipped_samples: list[SkippedSample]
    missing_timestamps: int
    truncated: bool
    error_records: int
    groups_created: int
    groups_updated: int
    services: list[str]


class LogEntryOut(BaseModel):
    id: uuid.UUID
    timestamp: UTCDatetime | None
    severity: str
    service: str | None
    environment: str | None
    message: str
    exception_type: str | None
    request_id: str | None
    trace_id: str | None
    error_group_id: uuid.UUID | None


class GroupRef(BaseModel):
    id: uuid.UUID
    title: str
    fingerprint: str


class LogEntryDetail(LogEntryOut):
    raw: str
    stack_trace: str | None
    file_name: str | None
    function_name: str | None
    line_number: int | None
    upload_id: uuid.UUID | None
    error_group: GroupRef | None
    nearby: list[LogEntryOut]


class CountItem(BaseModel):
    name: str
    count: int


class ServiceHealthItem(BaseModel):
    service: str
    total: int
    warnings: int
    errors: int
    critical: int
    error_rate: float
    status: str


class LogSummaryOut(BaseModel):
    total: int
    by_severity: dict[str, int]
    by_service: list[CountItem]
    by_environment: list[CountItem]
    service_health: list[ServiceHealthItem] = []
    first_timestamp: UTCDatetime | None
    last_timestamp: UTCDatetime | None
    error_group_count: int


# ---- error groups ----
class ErrorGroupOut(BaseModel):
    id: uuid.UUID
    fingerprint: str
    title: str
    error_type: str | None
    severity: str
    occurrence_count: int
    first_seen: UTCDatetime | None
    last_seen: UTCDatetime | None
    services: list[str]
    trend: list[int]


class TrendPoint(BaseModel):
    window_start: UTCDatetime
    count: int


class GroupMember(BaseModel):
    fingerprint: str
    normalized: str
    count: int
    similarity: float


class GroupingExplanation(BaseModel):
    normalized_message: str
    fingerprint: str
    members: list[GroupMember]
    shared_tokens: list[str]
    similarity_threshold: float
    min_member_similarity: float
    method: str


class ErrorGroupDetail(ErrorGroupOut):
    representative_stack: str | None
    normalized_message: str
    service_counts: list[CountItem]
    timeline: list[TrendPoint]
    grouping: GroupingExplanation
    sample_logs: list[LogEntryOut]
