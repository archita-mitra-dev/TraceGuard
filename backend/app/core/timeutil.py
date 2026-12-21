from datetime import datetime, timezone

_FORMATS = ("%d/%b/%Y:%H:%M:%S %z", "%Y/%m/%d %H:%M:%S")


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat naive values as UTC everywhere."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def floor_hour(dt: datetime) -> datetime:
    return dt.replace(minute=0, second=0, microsecond=0)


def parse_timestamp(value: object) -> datetime | None:
    """Best-effort timestamp parsing. Returns timezone-aware UTC or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        v = float(value)
        if v > 1e14:
            v /= 1e6
        elif v > 1e11:
            v /= 1e3
        try:
            return datetime.fromtimestamp(v, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    s = str(value).strip()
    if not s:
        return None
    try:
        return parse_timestamp(float(s)) if s.replace(".", "", 1).isdigit() else _parse_str(s)
    except ValueError:
        return None


def _parse_str(s: str) -> datetime | None:
    s = s.replace(",", ".")
    try:
        return as_utc(datetime.fromisoformat(s))
    except ValueError:
        pass
    for fmt in _FORMATS:
        try:
            return as_utc(datetime.strptime(s, fmt))
        except ValueError:
            continue
    return None
