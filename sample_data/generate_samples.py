"""Deterministic sample log generator. Run: python sample_data/generate_samples.py

Writes application.log (Python logging), nginx.log and json_logs.jsonl. All three describe the same
6-hour window with a database-error spike in hour 4, so uploads can be compared across formats.
"""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).parent
START = datetime(2024, 5, 1, 8, 0, 0, tzinfo=timezone.utc)
USERS = ["alice", "bob", "carol", "dave", "erin"]
TRACEBACK = [
    "Traceback (most recent call last):",
    '  File "/srv/app/db/pool.py", line 88, in acquire',
    "    conn = self._connect(host)",
    '  File "/srv/app/db/pool.py", line 41, in _connect',
    "    raise OperationalError(f'could not connect to {host}')",
    "sqlalchemy.exc.OperationalError: could not connect to server: Connection refused",
]


def rid(rng: random.Random) -> str:
    return "req-" + "".join(rng.choice("0123456789abcdef") for _ in range(8))


def events(rng: random.Random):
    """Yield (time, kind, payload) for the shared 6h scenario."""
    for minute in range(360):
        t = START + timedelta(minutes=minute, seconds=rng.randint(0, 59))
        spike = 240 <= minute < 300
        for _ in range(rng.randint(0, 2)):
            yield t, "ok", {"ms": rng.randint(20, 400)}
        if rng.random() < (0.9 if spike else 0.04):
            yield t, "db", {"host": f"db-{rng.randint(1, 3):02d}"}
        if rng.random() < 0.05:
            yield t, "gateway", {"ms": rng.choice([3000, 3000, 5000]), "order": rng.randint(1000, 9999)}
        if rng.random() < 0.04:
            yield t, "auth", {"user": rng.choice(USERS)}
        if rng.random() < 0.03:
            yield t, "mem", {"mb": rng.randint(780, 940)}


def write_application_log():
    rng = random.Random(7)
    lines = []
    for t, kind, p in events(rng):
        ts = t.strftime("%Y-%m-%d %H:%M:%S") + f",{rng.randint(0, 999):03d}"
        r = rid(rng)
        if kind == "ok":
            lines.append(f"{ts} - api.orders - INFO - Request completed in {p['ms']}ms request_id={r}")
        elif kind == "db":
            lines.append(f"{ts} - api.db - ERROR - Database connection failed for host {p['host']} request_id={r}")
            lines.extend(TRACEBACK)
        elif kind == "gateway":
            lines.append(f"{ts} - api.payments - ERROR - Payment gateway timeout after {p['ms']}ms for order {p['order']} request_id={r}")
        elif kind == "auth":
            lines.append(f"{ts} - api.auth - WARNING - Invalid token for user '{p['user']}' request_id={r}")
        else:
            lines.append(f"{ts} - worker.jobs - WARNING - Memory usage high: {p['mb']} MB of 1024 MB")
        if rng.random() < 0.01:
            lines.append("<<< corrupted write: 0x9f 0xff >>>")
    (OUT / "application.log").write_text("\n".join(lines) + "\n")


def write_nginx_log():
    rng = random.Random(11)
    lines = []
    for t, kind, p in events(rng):
        ts = t.strftime("%d/%b/%Y:%H:%M:%S +0000")
        ip = f"10.0.{rng.randint(0, 3)}.{rng.randint(2, 250)}"
        if kind == "db":
            status, path = 502, f"/api/orders/{rng.randint(100, 999)}"
        elif kind == "gateway":
            status, path = 504, f"/api/checkout/{p['order']}"
        elif kind == "auth":
            status, path = 401, "/api/session"
        else:
            status, path = 200, f"/api/orders/{rng.randint(100, 999)}"
        lines.append(f'{ip} - - [{ts}] "GET {path} HTTP/1.1" {status} {rng.randint(200, 5000)} "-" "Mozilla/5.0"')
    (OUT / "nginx.log").write_text("\n".join(lines) + "\n")


def write_json_logs():
    rng = random.Random(13)
    out = []
    for t, kind, p in events(rng):
        base = {"timestamp": t.isoformat().replace("+00:00", "Z"), "env": "production", "request_id": rid(rng)}
        if kind == "ok":
            out.append({**base, "level": "info", "service": "orders", "message": f"Request completed in {p['ms']}ms"})
        elif kind == "db":
            out.append({**base, "level": "error", "service": "orders",
                        "message": f"Database connection failed for host {p['host']}",
                        "exception": {"type": "OperationalError", "stacktrace": "\n".join(TRACEBACK)}})
        elif kind == "gateway":
            out.append({**base, "level": "error", "service": "payments",
                        "message": f"Payment gateway timeout after {p['ms']}ms for order {p['order']}", "exception_type": "TimeoutError"})
        elif kind == "auth":
            out.append({**base, "level": "warning", "service": "auth", "message": f"Invalid token for user '{p['user']}'"})
        else:
            out.append({**base, "level": "warning", "service": "worker", "message": f"Memory usage high: {p['mb']} MB of 1024 MB"})
    text = "\n".join(json.dumps(o) for o in out) + "\nthis line is not json\n"
    (OUT / "json_logs.jsonl").write_text(text)


if __name__ == "__main__":
    write_application_log()
    write_nginx_log()
    write_json_logs()
    for name in ("application.log", "nginx.log", "json_logs.jsonl"):
        print(name, sum(1 for _ in (OUT / name).open()), "lines")
