"""Per-agent unsupervised early warning. Scores are not failure probabilities."""
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
from sklearn.ensemble import IsolationForest

MODEL_VERSION = "isolation-forest-1.0"
WINDOW = timedelta(minutes=5)
MIN_WINDOWS = 60
MIN_SPAN = timedelta(hours=6)


@dataclass(frozen=True)
class Window:
    start: datetime
    cpu_mean: float
    ram_mean: float
    cpu_max: float
    ram_max: float

    @property
    def features(self):
        return (self.cpu_mean, self.ram_mean, self.cpu_max, self.ram_max)


@dataclass
class Baseline:
    forest: IsolationForest
    threshold: float
    evidence: dict


def fit_baseline(windows):
    # Exclude sustained resource pressure; these are observed typical
    # workloads, not verified healthy examples or labelled failures.
    windows = sorted(
        (w for w in windows if w.cpu_mean < 90 and w.ram_mean < 90),
        key=lambda w: w.start,
    )
    span = windows[-1].start - windows[0].start if windows else timedelta()
    evidence = {
        "model_version": MODEL_VERSION,
        "baseline_windows": len(windows),
        "required_windows": MIN_WINDOWS,
        "baseline_span_hours": round(span.total_seconds() / 3600, 2),
        "required_span_hours": 6,
        "scored": False,
        "model_status": "TRAINING_DATA_INSUFFICIENT",
    }
    if len(windows) < MIN_WINDOWS or span < MIN_SPAN:
        return None, evidence
    split = int(len(windows) * 0.8)
    training = [w.features for w in windows[:split]]
    calibration = [w.features for w in windows[split:]]
    if len(set(training)) < 10:
        return None, {**evidence, "model_status": "INSUFFICIENT_VARIATION"}
    forest = IsolationForest(
        n_estimators=64, max_samples=min(128, len(training)),
        contamination="auto", random_state=42, n_jobs=1,
    )
    forest.fit(training)
    threshold = float(np.quantile(forest.score_samples(calibration), 0.05))
    evidence.update(
        model_status="READY", training_windows=len(training),
        calibration_windows=len(calibration), score_threshold=threshold,
        calibration_percentile=5,
    )
    return Baseline(forest, threshold, evidence), evidence


def score_recent(baseline, windows, end):
    expected = [end - WINDOW * i for i in (3, 2, 1)]
    if [w.start for w in windows] != expected:
        return "UNKNOWN", {
            **baseline.evidence, "model_status": "COLLECTING_RECENT_WINDOWS",
            "recent_windows": len(windows), "required_recent_windows": 3,
        }
    scores = baseline.forest.score_samples([w.features for w in windows])
    observations = [
        {"window_start": w.start.isoformat(), "score": float(score),
         "anomalous": bool(score < baseline.threshold)}
        for w, score in zip(windows, scores)
    ]
    count = sum(o["anomalous"] for o in observations)
    state = "TRIGGERED" if count >= 2 else ("CLEAR" if count == 0 else "UNKNOWN")
    return state, {
        **baseline.evidence, "scored": True,
        "model_status": "WATCH" if count == 1 else "READY",
        "anomalous_windows": count, "recent_windows": 3,
        "observations": observations,
        "interpretation": "Unusual workload relative to historical baseline; not a failure probability.",
    }
