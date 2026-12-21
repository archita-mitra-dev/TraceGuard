from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import select

from app.core.timeutil import as_utc, floor_hour
from app.ml.anomaly import detect_spikes
from app.models import AnomalyEvent, ErrorGroup, ErrorGroupOccurrence as Occ, LogEntry


def run_detection(db, project_id, **thresholds) -> int:
    # Only hours that contain logs count, so gaps in uploads aren't read as "zero errors".
    hours = sorted({floor_hour(as_utc(t)) for t in db.scalars(
        select(LogEntry.timestamp).where(LogEntry.project_id == project_id, LogEntry.timestamp.is_not(None))
        .execution_options(yield_per=5000))})
    data = defaultdict(Counter)
    services = defaultdict(Counter)
    for occ in db.scalars(select(Occ).join(ErrorGroup).where(ErrorGroup.project_id == project_id)):
        hour = floor_hour(as_utc(occ.window_start))
        data[occ.error_group_id][hour] += occ.count
        services[occ.error_group_id, hour][occ.service_id] += occ.count
    existing = {(a.error_group_id, as_utc(a.window_start)): a for a in db.scalars(
        select(AnomalyEvent).where(AnomalyEvent.project_id == project_id))}
    found = 0
    for gid, counts in data.items():
        group = db.get(ErrorGroup, gid)
        for s in detect_spikes([counts[h] for h in hours], **thresholds):
            hour = hours[s["index"]]
            row = existing.pop((gid, hour), None) or AnomalyEvent(project_id=project_id, error_group_id=gid, window_start=hour)
            row.service_id = services[gid, hour].most_common(1)[0][0]
            row.window_minutes, row.method = 60, "robust_zscore_mad"
            row.observed, row.baseline_mean, row.baseline_median = s["observed"], s["mean"], s["median"]
            row.score, row.baseline_series = s["score"], s["baseline"]
            row.deviation_pct = (s["observed"] - s["mean"]) / max(s["mean"], 1) * 100
            row.severity = "critical" if s["score"] >= 8 else "error"
            row.explanation = (f"{group.title} rose from an average of {s['mean']:.1f} per hour to {s['observed']} "
                               f"in the hour starting {hour:%Y-%m-%d %H:%M} UTC. This is a statistical anomaly, "
                               "not a confirmed incident.")
            db.add(row)
            found += 1
    for stale in existing.values():
        db.delete(stale)
    db.commit()
    return found
