"""Bounded, per-agent model cache and PostgreSQL telemetry aggregation."""
from collections import OrderedDict
from datetime import timedelta
from threading import Lock

from sqlalchemy import select, func, text, literal_column

from app.models.telemetry import TelemetrySample
from app.analytics.workload_model import (
    Window, WINDOW, MODEL_VERSION, fit_baseline, score_recent,
)

_CACHE = OrderedDict()
_LOCK = Lock()
_CACHE_LIMIT = 16
CODE = "ML_WORKLOAD_ANOMALY"


def result(state, evidence):
    return {
        "code": CODE, "state": state, "evidence": evidence,
        "level": "MEDIUM",
        "title": "Unusual workload detected by machine learning",
        "explanation": (
            "At least two of the last three complete five-minute windows "
            "differ from this device's learned workload baseline."
        ),
        "recommendation": (
            "Review running applications, scheduled jobs and resource usage. "
            "Investigate unexpected changes before they affect service."
        ),
    }


def unavailable(status):
    return result("UNKNOWN", {
        "model_version": MODEL_VERSION, "model_status": status, "scored": False,
    })


def load_windows(db, agent_id, start, end, now):
    sample = TelemetrySample
    cpu = sample.payload["cpu"]["usage_percent"].as_float()
    ram = sample.payload["memory"]["ram"]["usage_percent"].as_float()
    bucket = func.date_bin(
        text("INTERVAL '5 minutes'"), sample.collected_at,
        literal_column("TIMESTAMPTZ '1970-01-01 00:00:00+00'"),
    )
    rows = db.execute(
        select(bucket, func.avg(cpu), func.avg(ram), func.max(cpu),
               func.max(ram), func.min(sample.collected_at),
               func.max(sample.collected_at))
        .where(sample.agent_id == agent_id, sample.telemetry_type == "fast",
               sample.collected_at >= start, sample.collected_at < end,
               sample.received_at <= now,
               cpu.between(0, 100), ram.between(0, 100))
        .group_by(bucket).having(func.count() >= 6).order_by(bucket)
    ).all()
    return [
        Window(row[0], *map(float, row[1:5]))
        for row in rows if row[6] - row[5] >= timedelta(minutes=3)
    ]


def cached_baseline(db, agent_id, now, end):
    with _LOCK:
        entry = _CACHE.get(agent_id)
        if entry and now < entry[0]:
            _CACHE.move_to_end(agent_id)
            return entry[1], entry[2]
    windows = load_windows(db, agent_id, end - timedelta(days=7),
                           end - timedelta(hours=1), now)
    baseline, evidence = fit_baseline(windows)
    if baseline:
        evidence["trained_at"] = now.isoformat()
    refresh = now + (timedelta(hours=6) if baseline else timedelta(minutes=10))
    with _LOCK:
        _CACHE[agent_id] = (refresh, baseline, evidence)
        _CACHE.move_to_end(agent_id)
        while len(_CACHE) > _CACHE_LIMIT:
            _CACHE.popitem(last=False)
    return baseline, evidence


def assess_workload(db, agent_id, now, fast_fresh):
    if not agent_id or not fast_fresh:
        return unavailable("NO_FRESH_TELEMETRY")
    end = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0)
    baseline, evidence = cached_baseline(db, agent_id, now, end)
    if not baseline:
        return result("UNKNOWN", evidence)
    recent = load_windows(db, agent_id, end - 3 * WINDOW, end, now)
    state, evidence = score_recent(baseline, recent, end)
    return result(state, evidence)
