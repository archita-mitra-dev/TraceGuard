"""Parser registry and automatic format detection."""
from __future__ import annotations

import json

from app.parsers.base import _CONT_RE, _EXC_LINE_RE
from app.parsers.json_parsers import JsonDocumentParser, JsonLinesParser
from app.parsers.text_parsers import NginxParser, PlainTextParser, PythonLogParser, SpringBootParser

PARSERS = {
    "jsonl": JsonLinesParser(),
    "json": JsonDocumentParser(),
    "spring": SpringBootParser(),
    "nginx": NginxParser(),
    "python": PythonLogParser(),
    "plain": PlainTextParser(),
}
FORMATS = ["auto", *PARSERS.keys()]

# Priority order matters: Spring lines also satisfy the looser Python pattern.
_DETECT_ORDER = ["spring", "nginx", "python"]
_SAMPLE_LINES = 100
_MIN_SCORE = 0.5


def detect_format(lines: list[str]) -> str:
    sample = [ln for ln in lines if ln.strip()][:_SAMPLE_LINES]
    if not sample:
        return "plain"
    text = "\n".join(lines).lstrip()
    if text.startswith("[") or (text.startswith("{") and _is_single_json(text)):
        return "json"
    json_hits = sum(1 for ln in sample if ln.lstrip().startswith("{") and _is_json_object(ln))
    if json_hits / len(sample) >= _MIN_SCORE:
        return "jsonl"
    for name in _DETECT_ORDER:
        parser = PARSERS[name]
        hits = sum(1 for ln in sample if parser.match_start(ln) is not None)  # type: ignore[union-attr]
        # Stack-trace continuation lines must not count against a format.
        candidates = sum(1 for ln in sample if not _CONT_RE.match(ln) and not _EXC_LINE_RE.match(ln)) or 1
        if hits and hits / candidates >= _MIN_SCORE:
            return name
    return "plain"


def _is_json_object(line: str) -> bool:
    try:
        return isinstance(json.loads(line), dict)
    except (json.JSONDecodeError, RecursionError):
        return False


def _is_single_json(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except (json.JSONDecodeError, RecursionError):
        return False
