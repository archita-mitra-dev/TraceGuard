"""Shared parser primitives: record type, level normalisation, field extraction."""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

SEVERITY_MAP = {
    "trace": "debug", "debug": "debug", "fine": "debug", "finer": "debug", "finest": "debug",
    "info": "info", "information": "info", "notice": "info", "config": "info",
    "warn": "warning", "warning": "warning",
    "error": "error", "err": "error", "severe": "error",
    "critical": "critical", "crit": "critical", "fatal": "critical", "alert": "critical",
    "emerg": "critical", "emergency": "critical", "panic": "critical",
}
SEVERITY_ORDER = {"debug": 0, "info": 1, "warning": 2, "error": 3, "critical": 4}

MAX_SKIPPED_SAMPLES = 10

_CONT_RE = re.compile(r"^(?:\s+\S|Traceback \(most recent call last\)|Caused by:|\.\.\. \d+ (?:more|common))")
_EXC_LINE_RE = re.compile(r"^[A-Za-z_][\w.$]*(?:Error|Exception|Failure|Timeout|Fault)\b(?::.*)?$")
_EXC_ANY_RE = re.compile(r"([A-Za-z_][\w.$]*(?:Error|Exception|Failure|Timeout|Fault))\b")
_EXC_STACK_RE = re.compile(r"^(?:Caused by:\s*)?([A-Za-z_][\w.$]*(?:Error|Exception|Failure|Timeout|Fault))\b")
_REQ_RE = re.compile(r"(?i)\b(?:x-request-id|request[_-]?id|req[_-]?id)[\"']?\s*[=:]\s*[\"']?([\w-]{4,64})")
_TRACE_RE = re.compile(r"(?i)\btrace[_-]?id[\"']?\s*[=:]\s*[\"']?([\w-]{4,64})")
_ENV_RE = re.compile(r"(?i)\benv(?:ironment)?\s*=\s*([\w-]+)")


def normalize_level(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        v = int(value)  # pino-style numeric levels
        return "debug" if v <= 20 else "info" if v <= 30 else "warning" if v <= 40 else "error" if v <= 50 else "critical"
    return SEVERITY_MAP.get(str(value).strip().lower())


def infer_level(message: str) -> str:
    low = message.lower()
    if re.search(r"\b(fatal|panic|critical)\b", low):
        return "critical"
    if re.search(r"\b(error|exception|failed|failure|traceback|refused|timed out|timeout)\b", low):
        return "error"
    if re.search(r"\b(warn|warning|deprecated|retry|retrying)\b", low):
        return "warning"
    return "info"


def extract_exception_type(message: str, stack: str | None) -> str | None:
    """Short class name of the exception, from the message or (root-most) stack line."""
    m = _EXC_ANY_RE.search(message or "")
    if m:
        return m.group(1).split(".")[-1].split("$")[-1]
    if stack:
        found = None
        for line in stack.splitlines():
            sm = _EXC_STACK_RE.match(line.strip())
            if sm:
                found = sm.group(1)
        if found:
            return found.split(".")[-1].split("$")[-1]
    return None


@dataclass
class ParsedRecord:
    message: str
    raw: str
    severity: str = "info"
    timestamp: datetime | None = None
    service: str | None = None
    environment: str | None = None
    exception_type: str | None = None
    stack_trace: str | None = None
    request_id: str | None = None
    trace_id: str | None = None
    file_name: str | None = None
    function_name: str | None = None
    line_number: int | None = None
    extra_lines: list[str] = field(default_factory=list)

    def finalize(self) -> "ParsedRecord":
        if self.extra_lines:
            self.stack_trace = (self.stack_trace + "\n" if self.stack_trace else "") + "\n".join(self.extra_lines)
            self.raw = self.raw + "\n" + "\n".join(self.extra_lines)
            self.extra_lines = []
        self.exception_type = self.exception_type or extract_exception_type(self.message, self.stack_trace)
        head = self.raw.split("\n", 1)[0]
        if not self.request_id and (m := _REQ_RE.search(head)):
            self.request_id = m.group(1)
        if not self.trace_id and (m := _TRACE_RE.search(head)):
            self.trace_id = m.group(1)
        if not self.environment and (m := _ENV_RE.search(head)):
            self.environment = m.group(1)
        return self


@dataclass
class ParseResult:
    records: list[ParsedRecord]
    skipped: int = 0
    skipped_samples: list[dict] = field(default_factory=list)
    truncated: bool = False


class LineParser:
    """Line-oriented parser with multiline (stack trace) support.

    Subclasses implement ``match_start`` which returns a new record when a line begins one.
    Continuation lines (indented, tracebacks, "Caused by", bare exception lines) are attached
    to the previous record's stack trace. Any other unmatched line is counted as skipped.
    """

    name = "base"

    def match_start(self, line: str) -> ParsedRecord | None:  # pragma: no cover - interface
        raise NotImplementedError

    def is_continuation(self, line: str, current: ParsedRecord) -> bool:
        return bool(_CONT_RE.match(line) or _EXC_LINE_RE.match(line))

    def parse(self, lines: Iterable[str], max_records: int | None = None) -> ParseResult:
        result = ParseResult(records=[])
        current: ParsedRecord | None = None

        def flush() -> None:
            nonlocal current
            if current is not None:
                result.records.append(current.finalize())
                current = None

        for line_no, line in enumerate(lines, start=1):
            line = line.rstrip("\r\n")
            if not line.strip():
                continue
            try:
                started = self.match_start(line)
            except Exception:  # a parser bug must never take down an upload
                started = None
            if started is not None:
                flush()
                if max_records is not None and len(result.records) >= max_records:
                    result.truncated = True
                    return result
                current = started
                continue
            if current is not None and self.is_continuation(line, current):
                current.extra_lines.append(line)
                continue
            result.skipped += 1
            if len(result.skipped_samples) < MAX_SKIPPED_SAMPLES:
                result.skipped_samples.append({"line": line_no, "text": line[:200]})
        flush()
        return result
