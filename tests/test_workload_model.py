from datetime import datetime, timedelta, timezone
import json

from app.analytics.workload_model import Window, WINDOW, fit_baseline, score_recent


END = datetime(2027, 1, 1, tzinfo=timezone.utc)


def historical(end=END):
    return [
        Window(end - timedelta(hours=8) + i * WINDOW,
               10 + i % 20, 30 + i % 15, 15 + i % 20, 35 + i % 15)
        for i in range(80)
    ]


def current(features, end=END):
    return [Window(end - i * WINDOW, *features) for i in (3, 2, 1)]


def test_not_enough_history():
    model, evidence = fit_baseline(historical()[:30])
    assert model is None
    assert evidence["model_status"] == "TRAINING_DATA_INSUFFICIENT"


def test_requires_variation():
    model, evidence = fit_baseline([
        Window(w.start, 20, 40, 20, 40) for w in historical()
    ])
    assert model is None
    assert evidence["model_status"] == "INSUFFICIENT_VARIATION"


def test_learned_unusual_workload_below_rule_thresholds():
    model, evidence = fit_baseline(historical())
    assert model is not None
    assert evidence["training_windows"] == 64
    assert evidence["calibration_windows"] == 16
    state, evidence = score_recent(model, current((78, 82, 78, 82)), END)
    assert state == "TRIGGERED"
    assert evidence["anomalous_windows"] == 3
    assert evidence["scored"] is True
    json.dumps(evidence, allow_nan=False)


def test_normal_workload():
    model, _ = fit_baseline(historical())
    state, evidence = score_recent(model, current((20, 40, 25, 45)), END)
    assert state == "CLEAR"
    assert evidence["anomalous_windows"] == 0


def test_single_anomaly_does_not_clear_or_trigger():
    model, _ = fit_baseline(historical())
    windows = current((20, 40, 25, 45))
    windows[-1] = Window(windows[-1].start, 78, 82, 78, 82)
    state, evidence = score_recent(model, windows, END)
    assert state == "UNKNOWN"
    assert evidence["model_status"] == "WATCH"
    assert evidence["anomalous_windows"] == 1


def test_missing_window_not_assessed():
    model, _ = fit_baseline(historical())
    state, evidence = score_recent(model, current((20, 40, 25, 45))[:2], END)
    assert state == "UNKNOWN"
    assert not evidence["scored"]


def test_historical_pressure_excluded():
    model, evidence = fit_baseline([
        Window(w.start, 95, 40, 98, 40) for w in historical()
    ])
    assert model is None
    assert evidence["baseline_windows"] == 0
