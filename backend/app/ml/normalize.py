"""Message normalisation and stable error signatures/fingerprints.

Normalisation replaces dynamic values (timestamps, UUIDs, IPs, ids, numbers, quoted values,
file paths) with typed placeholders so that "failed for host db-01" and "failed for host db-02"
produce the same signature. Deliberately kept as an ordered list of simple regex rules so
behaviour is easy to read, test and extend.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

MAX_NORMALIZED_LEN = 300

_PLACEHOLDER_RE = re.compile(r"<[A-Z]+>")
_CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
# Numbers that directly follow these words are HTTP-style codes and are meaningful: keep them.
_KEEP_CODE_RE = re.compile(r"(?i)(?:status|code|http|returned|response)\s*[:=]?\s*$")

_RULES: list[tuple[re.Pattern[str], str]] = [
    # Request/trace id key=value pairs are metadata (already extracted into their own fields), not
    # part of the error's meaning: drop them entirely rather than leaving "<ID>=<ID>" noise.
    (re.compile(r"(?i)\b(?:x-request-id|request[_-]?id|req[_-]?id|trace[_-]?id|correlation[_-]?id)[\"']?\s*[=:]\s*[\"']?[\w-]+[\"']?"), ""),
    (re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<TS>"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<UUID>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d{1,5})?\b"), "<IP>"),
    (re.compile(r"(?:[A-Za-z]:\\|/)(?:[\w.\-]+[\\/])+[\w.\-]+\.\w{1,6}"), "<FILE>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<HEX>"),
    (re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{12,}\b"), "<HEX>"),
    (re.compile(r"(?i)\b(?:req|request|trace|txn|tx|session|sess|job|task|corr)[-_][\w-]+\b"), "<ID>"),
    (re.compile(r"(?<!\w)'[^'\n]{1,80}'(?!\w)"), "'<STR>'"),
    (re.compile(r'(?<!\w)"[^"\n]{1,80}"(?!\w)'), '"<STR>"'),
]
_SUFFIX_NUM_RE = re.compile(r"\b([A-Za-z][A-Za-z_]*[-_])\d+\b")
_NUM_RE = re.compile(r"(?<![\w<])\d+(?:\.\d+)?")


def _num_sub(m: re.Match[str]) -> str:
    prefix = m.string[max(0, m.start() - 12) : m.start()]
    value = m.group(0)
    if value.isdigit() and len(value) == 3 and 100 <= int(value) <= 599 and _KEEP_CODE_RE.search(prefix):
        return value
    return "<NUM>"


def normalize_message(message: str) -> str:
    """Return the message (first line) with dynamic values replaced by placeholders."""
    text = (message or "").strip().split("\n", 1)[0]
    for pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    text = _SUFFIX_NUM_RE.sub(r"\1<NUM>", text)
    text = _NUM_RE.sub(_num_sub, text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_NORMALIZED_LEN]


def text_for_vectorizer(exception_type: str | None, normalized: str) -> str:
    """Lowercased word text for TF-IDF: placeholders removed, CamelCase split."""
    parts = []
    if exception_type:
        parts.append(_CAMEL_RE.sub(" ", exception_type))
    parts.append(_CAMEL_RE.sub(" ", _PLACEHOLDER_RE.sub(" ", normalized)))
    return " ".join(parts).lower()


@dataclass(frozen=True)
class Signature:
    exception_type: str | None
    normalized: str
    fingerprint: str


def make_signature(message: str, exception_type: str | None) -> Signature:
    """Stable signature: identical across uploads for the same logical error."""
    normalized = normalize_message(message)
    key = f"{(exception_type or '').lower()}|{normalized.lower()}"
    return Signature(exception_type, normalized, hashlib.sha1(key.encode("utf-8")).hexdigest()[:16])
