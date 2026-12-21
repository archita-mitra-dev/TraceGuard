"""Robust z-score spike detection over hourly counts (statistical signal, not a confirmed incident)."""
from statistics import mean, median

BASELINE, MIN_BASELINE, MIN_COUNT, Z, RATIO = 24, 6, 5, 3.5, 2.0


def detect_spikes(series: list[int], z: float = Z, min_count: int = MIN_COUNT) -> list[dict]:
    out = []
    for i in range(MIN_BASELINE, len(series)):
        base, x = series[max(0, i - BASELINE):i], series[i]
        med, avg = median(base), mean(base)
        mad = median(abs(v - med) for v in base)
        # Floor the spread so flat or sparse baselines don't explode the score.
        score = (x - med) / max(1.4826 * mad, med ** 0.5, 1.0)
        if x >= min_count and score >= z and x >= RATIO * max(avg, 1.0):
            out.append({"index": i, "observed": x, "mean": avg, "median": med, "score": score, "baseline": base})
    return out
