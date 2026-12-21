"""Python logging, Spring Boot, Nginx and plain-text parsers."""
from __future__ import annotations

import re

from app.core.timeutil import parse_timestamp
from app.parsers.base import (
    LineParser,
    ParsedRecord,
    infer_level,
    normalize_level,
    _CONT_RE,
    _EXC_LINE_RE,
)

_TS = r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[,.]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
_LEVEL = r"DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL|FATAL"


class PythonLogParser(LineParser):
    """``%(asctime)s [- name -] LEVEL [- ][svc] message`` style lines."""

    name = "python"
    _re = re.compile(
        rf"^(?P<ts>{_TS})\s*(?:[-|]\s*)?(?:(?P<logger>[\w.]+)\s*[-|:]\s*)?"
        rf"(?P<level>{_LEVEL})\b\s*(?:[-|:]\s*)?(?:\[(?P<svc>[^\]]+)\]\s*)?(?P<msg>.*)$"
    )
    _logger_prefix = re.compile(r"^([A-Za-z_][\w.]*):\s+(.*)$")

    def match_start(self, line: str) -> ParsedRecord | None:
        m = self._re.match(line)
        if not m:
            return None
        msg = m.group("msg").strip()
        service = m.group("svc") or m.group("logger")
        if not service and (lp := self._logger_prefix.match(msg)):
            service, msg = lp.group(1), lp.group(2)
        return ParsedRecord(
            message=msg,
            raw=line,
            severity=normalize_level(m.group("level")) or "info",
            timestamp=parse_timestamp(m.group("ts")),
            service=service,
        )


class SpringBootParser(LineParser):
    """Spring Boot default console pattern (2.x and 3.x)."""

    name = "spring"
    _re = re.compile(
        rf"^(?P<ts>{_TS})\s+(?P<level>TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+(?P<pid>\d+)\s+---\s+"
        r"(?:\[(?P<app>[^\]]*)\]\s+)?\[(?P<thread>[^\]]*)\]\s+(?P<logger>[\w.$]+)\s*:\s?(?P<msg>.*)$"
    )

    def match_start(self, line: str) -> ParsedRecord | None:
        m = self._re.match(line)
        if not m:
            return None
        logger = m.group("logger")
        return ParsedRecord(
            message=m.group("msg").strip(),
            raw=line,
            severity=normalize_level(m.group("level")) or "info",
            timestamp=parse_timestamp(m.group("ts")),
            service=(m.group("app") or "").strip() or logger.split(".")[-1],
            file_name=logger,
        )


class NginxParser(LineParser):
    """Nginx combined access log and error log lines."""

    name = "nginx"
    _access = re.compile(
        r'^(?P<ip>\S+)\s+\S+\s+\S+\s+\[(?P<ts>[^\]]+)\]\s+"(?P<method>[A-Z]+)\s+(?P<path>\S+)(?:\s+[^"]*)?"\s+'
        r'(?P<status>\d{3})\s+(?P<size>\d+|-)(?P<rest>.*)$'
    )
    _error = re.compile(
        r"^(?P<ts>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) \[(?P<level>\w+)\] \d+#\d+: (?:\*\d+ )?(?P<msg>.*)$"
    )

    def match_start(self, line: str) -> ParsedRecord | None:
        m = self._access.match(line)
        if m:
            status = int(m.group("status"))
            severity = "error" if status >= 500 else "warning" if status >= 400 else "info"
            rec = ParsedRecord(
                message=f"HTTP {status} {m.group('method')} {m.group('path')}",
                raw=line,
                severity=severity,
                timestamp=parse_timestamp(m.group("ts")),
                service="nginx",
                exception_type=f"HTTP {status}" if status >= 400 else None,
            )
            return rec
        m = self._error.match(line)
        if m:
            msg = m.group("msg")
            msg = msg.split(", client:")[0].strip()
            return ParsedRecord(
                message=msg,
                raw=line,
                severity=normalize_level(m.group("level")) or "error",
                timestamp=parse_timestamp(m.group("ts")),
                service="nginx",
            )
        return None

    def is_continuation(self, line: str, current: ParsedRecord) -> bool:
        return False  # nginx records are single-line


class PlainTextParser(LineParser):
    """Fallback: every non-continuation line starts a record; level is inferred if absent."""

    name = "plain"
    _re = re.compile(
        rf"^(?:(?P<ts>{_TS})\s*)?(?:\[?(?P<level>{_LEVEL}|SEVERE|TRACE)\]?:?\s+)?(?P<msg>.+)$"
    )

    def match_start(self, line: str) -> ParsedRecord | None:
        if _CONT_RE.match(line):
            return None
        m = self._re.match(line)
        if not m:
            return None
        msg = m.group("msg").strip()
        if _EXC_LINE_RE.match(msg) and not m.group("ts") and not m.group("level"):
            return None  # bare exception line belongs to the previous record's trace
        level = normalize_level(m.group("level")) or infer_level(msg)
        return ParsedRecord(message=msg, raw=line, severity=level, timestamp=parse_timestamp(m.group("ts")))
