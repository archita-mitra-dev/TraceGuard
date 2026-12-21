from app.parsers.registry import PARSERS, detect_format

PY_LOG = """\
2024-05-01 12:00:00,123 - app.db - ERROR - Database connection failed for host db-01 request_id=req-abc123
Traceback (most recent call last):
  File "/srv/app/db.py", line 42, in connect
    raise OperationalError("refused")
sqlalchemy.exc.OperationalError: connection refused
this line is garbage
2024-05-01 12:00:01,000 - app.db - INFO - ok
""".splitlines()


def test_python_multiline_traceback_attached_to_record():
    result = PARSERS["python"].parse(PY_LOG)
    assert len(result.records) == 2
    first = result.records[0]
    assert first.severity == "error"
    assert first.service == "app.db"
    assert first.request_id == "req-abc123"
    assert first.exception_type == "OperationalError"
    assert first.stack_trace.splitlines()[0].startswith("Traceback")
    assert len(first.stack_trace.splitlines()) == 4
    assert "Traceback" in first.raw  # original text preserved


def test_python_malformed_line_is_skipped_not_fatal():
    result = PARSERS["python"].parse(PY_LOG)
    assert result.skipped == 1
    assert result.skipped_samples[0]["text"] == "this line is garbage"


def test_python_timestamp_parsed_with_comma_millis():
    rec = PARSERS["python"].parse(PY_LOG).records[1]
    assert rec.timestamp.year == 2024 and rec.timestamp.microsecond == 0


def test_logger_prefix_style():
    line = "2024-05-01 12:00:00,000 ERROR payments.api: Gateway unreachable"
    rec = PARSERS["python"].parse([line]).records[0]
    assert rec.service == "payments.api"
    assert rec.message == "Gateway unreachable"


SPRING = """\
2024-05-01T12:00:00.123+05:30 ERROR 1234 --- [orders] [nio-8080-exec-1] c.e.OrderController : Failed to load order 99
java.lang.IllegalStateException: boom
\tat com.x.Y.z(Y.java:10)
Caused by: java.sql.SQLException: db down
\tat a.b(C.java:1)
2024-05-01T12:00:01.000+05:30  INFO 1234 --- [orders] [nio-8080-exec-1] c.e.OrderController : Loaded
""".splitlines()


def test_spring_parser_timezone_service_and_root_cause():
    result = PARSERS["spring"].parse(SPRING)
    assert len(result.records) == 2
    rec = result.records[0]
    assert rec.service == "orders"
    assert rec.timestamp.utcoffset().total_seconds() == 0  # converted to UTC
    assert rec.timestamp.hour == 6 and rec.timestamp.minute == 30
    # The root-most exception ("Caused by") is used, so wrappers around the same cause group together.
    assert rec.exception_type == "SQLException"
    assert rec.stack_trace.count("\n") == 3


def test_spring_boot_2_format_without_app_name():
    line = "2024-05-01 12:00:00.123  WARN 77 --- [main] o.s.b.Thing : Slow startup"
    rec = PARSERS["spring"].parse([line]).records[0]
    assert rec.severity == "warning" and rec.service == "Thing"


NGINX = [
    '10.0.0.1 - - [10/Oct/2023:13:55:36 +0000] "GET /api/orders/123 HTTP/1.1" 502 12 "-" "curl"',
    '10.0.0.2 - - [10/Oct/2023:13:55:37 +0000] "GET /health HTTP/1.1" 200 2 "-" "curl"',
    "2023/10/10 13:55:36 [error] 29#29: *1 connect() failed (111: Connection refused) while connecting to upstream, client: 10.0.0.1, server: x",
]


def test_nginx_access_and_error_lines():
    recs = PARSERS["nginx"].parse(NGINX).records
    assert [r.severity for r in recs] == ["error", "info", "error"]
    assert recs[0].exception_type == "HTTP 502"
    assert recs[1].exception_type is None
    assert "client:" not in recs[2].message
    assert recs[0].timestamp.year == 2023


def test_jsonl_with_nested_exception_numeric_level_and_bad_line():
    lines = [
        '{"ts":"2024-05-01T12:00:00Z","level":"error","msg":"Timeout calling payments","service":"api","exception":{"type":"TimeoutError","stacktrace":"trace"}}',
        "not json at all",
        '{"level":30,"msg":"hello"}',
        "[1, 2]",
    ]
    result = PARSERS["jsonl"].parse(lines)
    assert len(result.records) == 2
    assert result.skipped == 2
    first, second = result.records
    assert first.exception_type == "TimeoutError" and first.stack_trace == "trace"
    assert first.service == "api"
    assert second.severity == "info"
    assert second.timestamp is None


def test_json_document_array_and_wrapped_object():
    arr = '[{"level":"error","message":"a"},{"level":"warn","message":"b"}]'
    assert len(PARSERS["json"].parse([arr]).records) == 2
    wrapped = '{"logs":[{"level":"error","message":"a"}]}'
    assert len(PARSERS["json"].parse([wrapped]).records) == 1
    assert PARSERS["json"].parse(["{broken"]).skipped == 1


def test_plain_text_infers_level_and_groups_trace():
    lines = ["Service started", "Connection failed: timed out", "  at foo.bar(Baz.java:1)", "WARN low disk"]
    recs = PARSERS["plain"].parse(lines).records
    assert [r.severity for r in recs] == ["info", "error", "warning"]
    assert recs[1].stack_trace is not None


def test_detect_format_for_each_style():
    assert detect_format(PY_LOG) == "python"
    assert detect_format(SPRING) == "spring"
    assert detect_format(NGINX) == "nginx"
    assert detect_format(['{"a":1}', '{"b":2}']) == "jsonl"
    assert detect_format(['[{"a":1}]']) == "json"
    assert detect_format(["hello", "world"]) == "plain"
    assert detect_format([]) == "plain"


def test_sample_files_detected_and_parse_cleanly(sample_dir):
    expected = {"application.log": "python", "nginx.log": "nginx", "json_logs.jsonl": "jsonl"}
    for name, fmt in expected.items():
        lines = (sample_dir / name).read_text().splitlines()
        assert detect_format(lines) == fmt
        result = PARSERS[fmt].parse(lines)
        assert len(result.records) > 100
        assert result.skipped <= 0.05 * len(lines)
