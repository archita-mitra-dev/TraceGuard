from datetime import timedelta

from sqlalchemy import delete, select

from app.models import LogEntry, Project, utcnow


def purge_old_logs(db, days: int) -> int:
    if days <= 0:
        return 0
    real = select(Project.id).where(Project.is_demo.is_(False))
    result = db.execute(delete(LogEntry).where(
        LogEntry.project_id.in_(real), LogEntry.timestamp < utcnow() - timedelta(days=days)))
    db.commit()
    return result.rowcount
