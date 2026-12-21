# Anomaly detection
Hourly counts per error group. Baseline: up to 24 previous hours that contain any logs (at least 6).
score = (x - median) / max(1.4826*MAD, sqrt(median), 1). Flagged when x >= 5, score >= 3.5 and x >= 2*mean.
Limits: no seasonality, fixed 1-hour window, entries without timestamps are ignored.

# Flaky scoring
score = transitions / (runs - 1); skipped runs are ignored; 3 runs minimum.
potentially_flaky needs >= 2 transitions and >= 2 failures. Environment differences between runs are not tracked.

# Incidents
Built from error/critical logs in a chosen window. Causes come from keyword rules and are only suggestions.
