from app.core.database import SessionLocal
from app.services.retention import purge_old_logs


def test_purge_removes_only_old_logs(client):
    log = b"2020-01-01 10:00:00 ERROR old failure\n2099-01-01 10:00:00 ERROR new failure\n"
    client.post("/api/v1/logs/upload", files={"file": ("a.log", log)})
    with SessionLocal() as db:
        assert purge_old_logs(db, 0) == 0
        assert purge_old_logs(db, 30) == 1
