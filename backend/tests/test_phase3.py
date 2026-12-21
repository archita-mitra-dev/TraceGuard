from datetime import datetime, timedelta

from app.ml.anomaly import detect_spikes
from app.ml.flaky import classify


def test_spike_and_safeguards():
    assert [s["index"] for s in detect_spikes([4] * 12 + [37])] == [12]
    assert detect_spikes([4, 5, 3, 6, 4, 5, 7, 4]) == []
    assert detect_spikes([0, 0, 50]) == []  # not enough history


def test_classification():
    p, f = "passed", "failed"
    assert classify([p, f, p, f, p])["classification"] == "potentially_flaky"
    assert classify([f] * 4)["classification"] == "consistently_failing"
    assert classify([p, p, p, f, f, f])["classification"] == "consistently_failing"
    assert classify([p, p, f, p])["classification"] == "insufficient_data"
    assert classify([p] * 5)["classification"] == "stable"


def test_junit_flow(client):
    def send(i, body):
        xml = f'<testsuite name="s" timestamp="2026-01-0{i}T00:00:00"><testcase classname="C" name="t">{body}</testcase></testsuite>'
        return client.post("/api/v1/tests/upload", files={"file": ("r.xml", xml)})

    for i, body in enumerate(["", '<failure message="x"/>', "", '<failure message="x"/>'], 1):
        assert send(i, body).status_code == 201
    assert send(1, "").status_code == 409
    assert client.get("/api/v1/tests/flaky").json()[0]["transitions"] == 3


def test_anomaly_to_incident_report(client):
    base = datetime(2026, 1, 1)
    lines = []
    for hour in range(12):
        for i in range(30 if hour == 11 else 1):
            t = base + timedelta(hours=hour, seconds=i)
            lines.append(f"{t:%Y-%m-%d %H:%M:%S},000 - api - ERROR - Database connection failed for host db-{i:02d}")
    assert client.post("/api/v1/logs/upload", files={"file": ("a.log", "\n".join(lines))}).status_code == 201
    assert client.get("/api/v1/anomalies").json()["total"] == 1
    res = client.post("/api/v1/incidents", json={"title": "DB spike", "start": "2026-01-01T11:00:00", "end": "2026-01-01T12:00:00"})
    assert res.status_code == 201, res.text
    url = f"/api/v1/incidents/{res.json()['id']}/report"
    assert client.get(url).json()["confidence"] == "medium"
    assert "Possible cause" in client.get(url + "?format=markdown").text
