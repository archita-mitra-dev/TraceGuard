import io
from collections import Counter

from app.parsers.registry import PARSERS


def upload(client, name: str, content: bytes, **form):
    return client.post("/api/v1/logs/upload", files={"file": (name, io.BytesIO(content), "text/plain")}, data=form)


def python_lines(n_db=6, n_info=4, n_gateway=3):
    lines = []
    for i in range(n_db):
        lines.append(f"2024-05-01 10:{i:02d}:00,000 - api.db - ERROR - Database connection failed for host db-0{i % 3 + 1} request_id=req-db{i:04d}")
        lines.append("Traceback (most recent call last):")
        lines.append("sqlalchemy.exc.OperationalError: connection refused")
    for i in range(n_info):
        lines.append(f"2024-05-01 10:{i:02d}:30,000 - api.orders - INFO - Request completed in {100 + i}ms")
    for i in range(n_gateway):
        lines.append(f"2024-05-01 11:{i:02d}:00,000 - api.payments - ERROR - Payment gateway timeout after 3000ms for order {1000 + i}")
    return "\n".join(lines).encode()


# ---------- upload & summary ----------
def test_upload_reports_parsed_skipped_and_groups(client):
    content = python_lines() + b"\ngarbage line\n"
    r = upload(client, "app.log", content)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["detected_format"] == "python"
    assert body["parsed"] == 6 + 4 + 3
    assert body["skipped"] == 1
    assert body["skipped_samples"][0]["text"] == "garbage line"
    assert body["error_records"] == 6 + 3
    assert body["groups_created"] == 2  # DB errors collapse into one group, gateway errors into another


def test_logs_summary_matches_uploaded_content(client):
    upload(client, "app.log", python_lines(n_db=5, n_info=7, n_gateway=2))
    s = client.get("/api/v1/logs/summary").json()
    assert s["total"] == 14
    assert s["by_severity"]["error"] == 7 and s["by_severity"]["info"] == 7
    assert {x["name"]: x["count"] for x in s["by_service"]} == {"api.db": 5, "api.orders": 7, "api.payments": 2}
    health = {h["service"]: h for h in s["service_health"]}
    assert health["api.orders"]["status"] == "healthy" and health["api.orders"]["error_rate"] == 0.0
    assert health["api.db"]["status"] == "degraded" and health["api.db"]["errors"] == 5
    assert s["error_group_count"] == 2
    assert s["first_timestamp"].startswith("2024-05-01T10:00:00")


def test_system_config_exposes_non_secret_settings(client):
    cfg = client.get("/api/v1/system/config").json()
    assert {"environment", "demo_mode", "max_upload_mb", "max_log_lines", "log_retention_days", "rate_limit_per_minute", "database_dialect"} <= set(cfg)
    assert "database_url" not in cfg


def test_manual_format_selection_and_unknown_format(client):
    assert upload(client, "x.log", python_lines(), format="plain").json()["detected_format"] == "plain"
    r = upload(client, "x.log", python_lines(), format="bogus")
    assert r.status_code == 400


def test_sample_files_upload_and_counts_match_parser(client, sample_dir):
    for name in ("application.log", "nginx.log", "json_logs.jsonl"):
        data = (sample_dir / name).read_bytes()
        body = upload(client, name, data).json()
        fmt = body["detected_format"]
        expected = PARSERS[fmt].parse(data.decode().splitlines())
        assert body["parsed"] == len(expected.records)
        assert body["skipped"] == expected.skipped
    summary = client.get("/api/v1/logs/summary").json()
    assert summary["total"] > 1000 and summary["error_group_count"] >= 3


# ---------- validation ----------
def test_rejects_bad_extension_empty_binary_and_oversize(client):
    assert upload(client, "evil.exe", b"MZ...").status_code == 415
    assert upload(client, "empty.log", b"").status_code == 400
    assert upload(client, "bin.log", b"\x00\x01\x02\x03" * 100).status_code == 415
    assert upload(client, "big.log", b"a" * (1024 * 1024 + 10)).status_code == 413


def test_unparseable_file_returns_422_and_stores_nothing(client):
    r = upload(client, "bad.jsonl", b"nope\nstill nope\n", format="jsonl")
    assert r.status_code == 422
    assert client.get("/api/v1/logs/summary").json()["total"] == 0


def test_uploaded_content_is_never_executed(client):
    payload = b'2024-05-01 10:00:00,000 - x - ERROR - __import__("os").system("echo pwned") $(rm -rf /)\n'
    r = upload(client, "danger.log", payload)
    assert r.status_code == 201
    item = client.get("/api/v1/logs").json()["items"][0]
    assert "__import__" in item["message"]  # stored verbatim as data


# ---------- listing / filtering / pagination ----------
def test_pagination_and_total(client):
    upload(client, "app.log", python_lines(n_db=0, n_info=25, n_gateway=0))
    p1 = client.get("/api/v1/logs", params={"page_size": 10, "page": 1}).json()
    p3 = client.get("/api/v1/logs", params={"page_size": 10, "page": 3}).json()
    assert p1["total"] == 25 and len(p1["items"]) == 10 and len(p3["items"]) == 5
    ids = {i["id"] for i in p1["items"]} | {i["id"] for i in client.get("/api/v1/logs", params={"page_size": 10, "page": 2}).json()["items"]}
    assert len(ids) == 20  # pages do not overlap


def test_filters_run_in_the_backend(client):
    upload(client, "app.log", python_lines(n_db=4, n_info=5, n_gateway=3))
    def count(**params):
        return client.get("/api/v1/logs", params=params).json()["total"]
    assert count(severity="error") == 7
    assert count(severity="info") == 5
    assert count(service="api.payments") == 3
    assert count(q="gateway") == 3
    assert count(q="req-db0002") == 1  # search by request id
    assert count(q="OperationalError") == 4  # search by exception type / stack trace
    assert count(start="2024-05-01T11:00:00Z") == 3
    assert count(q="100%_") == 0  # wildcard characters are escaped
    assert client.get("/api/v1/logs", params={"page_size": 500}).status_code == 422


def test_sort_by_timestamp(client):
    upload(client, "app.log", python_lines())
    asc = [i["timestamp"] for i in client.get("/api/v1/logs", params={"order": "asc", "page_size": 100}).json()["items"]]
    assert asc == sorted(asc)


def test_log_detail_includes_stack_group_and_nearby(client):
    upload(client, "app.log", python_lines())
    entry = client.get("/api/v1/logs", params={"q": "req-db0002"}).json()["items"][0]
    d = client.get(f"/api/v1/logs/{entry['id']}").json()
    assert d["exception_type"] == "OperationalError"
    assert "Traceback" in d["stack_trace"] and "Traceback" in d["raw"]
    assert d["error_group"]["fingerprint"]
    assert len(d["nearby"]) > 0
    assert client.get("/api/v1/logs/00000000-0000-0000-0000-000000000000").status_code == 404


# ---------- error groups ----------
def test_error_groups_list_and_detail(client):
    upload(client, "app.log", python_lines(n_db=6, n_info=3, n_gateway=3))
    page = client.get("/api/v1/errors/groups").json()
    assert page["total"] == 2
    top = page["items"][0]
    assert top["occurrence_count"] == 6 and top["services"] == ["api.db"]
    assert sum(top["trend"]) == 6 and len(top["trend"]) == 24
    detail = client.get(f"/api/v1/errors/groups/{top['id']}").json()
    assert detail["grouping"]["normalized_message"] == "Database connection failed for host db-<NUM>"
    assert detail["grouping"]["fingerprint"] == top["fingerprint"]
    assert sum(p["count"] for p in detail["timeline"]) == 6
    assert len(detail["sample_logs"]) == 6
    assert "OperationalError" in detail["representative_stack"]


def test_group_filters_and_sorting(client):
    upload(client, "app.log", python_lines(n_db=6, n_gateway=3))
    g = lambda **p: client.get("/api/v1/errors/groups", params=p).json()  # noqa: E731
    assert g(q="gateway")["total"] == 1
    assert g(service="api.payments")["items"][0]["occurrence_count"] == 3
    assert [i["occurrence_count"] for i in g(sort="occurrences", order="asc")["items"]] == [3, 6]
    assert g(severity="critical")["total"] == 0


def test_second_upload_joins_existing_groups_and_accumulates(client):
    upload(client, "a.log", python_lines(n_db=4, n_gateway=2))
    second = upload(client, "b.log", python_lines(n_db=3, n_gateway=1)).json()
    assert second["groups_created"] == 0 and second["groups_updated"] == 2
    groups = client.get("/api/v1/errors/groups").json()["items"]
    assert Counter(g["occurrence_count"] for g in groups) == Counter([7, 3])
    assert sum(client.get("/api/v1/errors/trends").json()[i]["count"] for i in range(len(client.get("/api/v1/errors/trends").json()))) == 10


def test_trends_endpoint_aggregates_hourly(client):
    upload(client, "app.log", python_lines(n_db=4, n_info=0, n_gateway=3))
    pts = client.get("/api/v1/errors/trends").json()
    by_hour = {p["window_start"][:13]: p["count"] for p in pts}
    assert by_hour == {"2024-05-01T10": 4, "2024-05-01T11": 3}
    daily = client.get("/api/v1/errors/trends", params={"bucket_hours": 24}).json()
    assert [p["count"] for p in daily] == [7]


def test_unknown_group_404(client):
    assert client.get("/api/v1/errors/groups/00000000-0000-0000-0000-000000000000").status_code == 404


# ---------- projects ----------
def test_projects_crud_and_isolation(client):
    assert len(client.get("/api/v1/projects").json()) == 1  # default project auto-created
    p = client.post("/api/v1/projects", json={"name": "Checkout"})
    assert p.status_code == 201
    assert client.post("/api/v1/projects", json={"name": "Checkout"}).status_code == 409
    pid = p.json()["id"]
    upload(client, "a.log", python_lines(), project_id=pid)
    assert client.get("/api/v1/logs/summary", params={"project_id": pid}).json()["total"] > 0
    default = client.get("/api/v1/projects").json()[0]["id"]
    assert client.get("/api/v1/logs/summary", params={"project_id": default}).json()["total"] == 0
    assert client.get(f"/api/v1/projects/{pid}").json()["name"] == "Checkout"
    assert client.get("/api/v1/projects/00000000-0000-0000-0000-000000000000").status_code == 404


def test_health(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
