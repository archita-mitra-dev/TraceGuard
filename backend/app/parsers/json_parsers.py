"""JSON Lines and structured-JSON parsers."""
from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from app.core.timeutil import parse_timestamp
from app.parsers.base import (
    MAX_SKIPPED_SAMPLES,
    ParsedRecord,
    ParseResult,
    infer_level,
    normalize_level,
)

_TS_KEYS = ("timestamp", "@timestamp", "time", "ts", "datetime", "asctime", "date")
_LEVEL_KEYS = ("level", "severity", "levelname", "log_level", "lvl")
_MSG_KEYS = ("message", "msg", "event", "text", "log")
_SERVICE_KEYS = ("service", "service_name", "app", "application", "component", "logger", "logger_name")
_ENV_KEYS = ("environment", "env", "deployment_environment")
_EXC_TYPE_KEYS = ("exception_type", "exc_type", "error_type", "exception_class", "error_class")
_STACK_KEYS = ("stack_trace", "stacktrace", "stack", "traceback", "exc_info", "exception_trace")
_REQ_KEYS = ("request_id", "requestId", "req_id", "x_request_id")
_TRACE_KEYS = ("trace_id", "traceId", "trace")
_FILE_KEYS = ("file", "filename", "file_name", "pathname", "module")
_FUNC_KEYS = ("function", "func", "funcName", "function_name", "method")
_LINE_KEYS = ("line", "lineno", "line_number")
_LIST_KEYS = ("logs", "entries", "records", "events", "items", "data")


def _first(obj: dict, keys: tuple[str, ...]) -> Any:
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    return None


def _flat_str(v: Any) -> str | None:
    if v is None:
        return None
    return v if isinstance(v, str) else json.dumps(v, default=str)


def map_json_record(obj: dict, raw: str) -> ParsedRecord:
    exc_type = _first(obj, _EXC_TYPE_KEYS)
    stack = _first(obj, _STACK_KEYS)
    # Nested exception/error objects: {"exception": {"type": ..., "message": ..., "stacktrace": ...}}
    for key in ("exception", "error", "err"):
        nested = obj.get(key)
        if isinstance(nested, dict):
            exc_type = exc_type or _first(nested, ("type", "class", "name"))
            stack = stack or _first(nested, _STACK_KEYS + ("stack",))
        elif isinstance(nested, str) and not exc_type:
            if "\n" in nested:
                stack = stack or nested
            else:
                exc_type = nested.split(":")[0].strip() or None
    message = _flat_str(_first(obj, _MSG_KEYS)) or ""
    if not message and isinstance(obj.get("error"), dict):
        message = _flat_str(_first(obj["error"], ("message", "msg"))) or ""
    level = normalize_level(_first(obj, _LEVEL_KEYS)) or infer_level(message)
    line = _first(obj, _LINE_KEYS)
    service = _first(obj, _SERVICE_KEYS)
    return ParsedRecord(
        message=message or raw[:300],
        raw=raw,
        severity=level,
        timestamp=parse_timestamp(_first(obj, _TS_KEYS)),
        service=str(service) if service is not None else None,
        environment=str(_first(obj, _ENV_KEYS)) if _first(obj, _ENV_KEYS) else None,
        exception_type=str(exc_type).split(".")[-1] if exc_type else None,
        stack_trace=_flat_str(stack),
        request_id=str(_first(obj, _REQ_KEYS)) if _first(obj, _REQ_KEYS) else None,
        trace_id=str(_first(obj, _TRACE_KEYS)) if _first(obj, _TRACE_KEYS) else None,
        file_name=str(_first(obj, _FILE_KEYS)) if _first(obj, _FILE_KEYS) else None,
        function_name=str(_first(obj, _FUNC_KEYS)) if _first(obj, _FUNC_KEYS) else None,
        line_number=int(line) if isinstance(line, (int, str)) and str(line).isdigit() else None,
    ).finalize()


class JsonLinesParser:
    name = "jsonl"

    def parse(self, lines: Iterable[str], max_records: int | None = None) -> ParseResult:
        result = ParseResult(records=[])
        for line_no, line in enumerate(lines, start=1):
            line = line.strip()
            if not line:
                continue
            obj = None
            try:
                obj = json.loads(line)
            except (json.JSONDecodeError, RecursionError):
                pass
            if not isinstance(obj, dict):
                result.skipped += 1
                if len(result.skipped_samples) < MAX_SKIPPED_SAMPLES:
                    result.skipped_samples.append({"line": line_no, "text": line[:200]})
                continue
            if max_records is not None and len(result.records) >= max_records:
                result.truncated = True
                break
            result.records.append(map_json_record(obj, line))
        return result


class JsonDocumentParser:
    """A single JSON document: an array of log objects, or an object wrapping one."""

    name = "json"

    def parse(self, lines: Iterable[str], max_records: int | None = None) -> ParseResult:
        text = "\n".join(lines)
        result = ParseResult(records=[])
        try:
            doc = json.loads(text)
        except (json.JSONDecodeError, RecursionError):
            result.skipped = 1
            result.skipped_samples.append({"line": 1, "text": "Not valid JSON"})
            return result
        items: Any = doc
        if isinstance(doc, dict):
            items = next((doc[k] for k in _LIST_KEYS if isinstance(doc.get(k), list)), [doc])
        if not isinstance(items, list):
            items = [items]
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                result.skipped += 1
                if len(result.skipped_samples) < MAX_SKIPPED_SAMPLES:
                    result.skipped_samples.append({"line": idx, "text": str(item)[:200]})
                continue
            if max_records is not None and len(result.records) >= max_records:
                result.truncated = True
                break
            result.records.append(map_json_record(item, json.dumps(item, default=str)))
        return result
