def test_demo_seed_and_reset(client):
    for _ in range(2):  # the second call exercises delete + reseed
        pid = client.post("/api/v1/demo/reset").json()["project_id"]
        q = f"?project_id={pid}"
        assert client.get("/api/v1/anomalies" + q).json()["total"] >= 1
        assert client.get("/api/v1/incidents" + q).json()["total"] == 1
    assert len(client.get("/api/v1/projects").json()) >= 1
