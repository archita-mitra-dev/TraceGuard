"""Transparent flaky-test heuristic. score = pass/fail transitions / (runs - 1)."""
MIN_RUNS = 3


def classify(statuses: list[str]) -> dict:
    """statuses are in chronological order; skipped runs are ignored."""
    ok = [s == "passed" for s in statuses if s != "skipped"]
    n, fails = len(ok), ok.count(False)
    flips = sum(a != b for a, b in zip(ok, ok[1:]))
    score = flips / (n - 1) if n > 1 else 0.0
    if n < MIN_RUNS:
        label, why = "insufficient_data", f"Only {n} run(s); at least {MIN_RUNS} are needed."
    elif fails == 0:
        label, why = "stable", f"All {n} runs passed."
    elif fails == n or (flips == 1 and not any(ok[-MIN_RUNS:])):
        label, why = "consistently_failing", f"Failing steadily ({fails} of {n} runs), without flipping back."
    elif flips >= 2 and fails >= 2:
        label, why = "potentially_flaky", f"Result flipped {flips} times across {n} runs ({fails} failures)."
    else:
        label, why = "insufficient_data", f"{fails} failure(s) and {flips} flip(s) are too little evidence."
    return {"classification": label, "explanation": why, "score": round(score, 3), "total": n,
            "passed": n - fails, "failed": fails, "transitions": flips,
            "failure_rate": round(fails / n, 3) if n else 0.0}
