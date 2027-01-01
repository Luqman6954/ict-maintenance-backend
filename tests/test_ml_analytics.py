"""PostgreSQL integration: learned anomaly becomes a real assessment and alert."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select

from app.analytics import risk_engine
from app.models.telemetry import TelemetrySample
from app.models.risk_alert import RiskAlert
from test_agents import enrolled_agent


def test_ml_anomaly_creates_alert(db, enrolled_agent, monkeypatch):
    now = datetime.now(timezone.utc)
    end = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0)

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return end.astimezone(tz) if tz else end.replace(tzinfo=None)

    monkeypatch.setattr(risk_engine, "datetime", FixedClock)
    agent_id = UUID(enrolled_agent["agent_id"])
    asset_id = UUID(enrolled_agent["asset_id"])

    def sample(at, cpu, ram):
        db.add(TelemetrySample(
            agent_id=agent_id, telemetry_type="fast",
            collected_at=at, received_at=at,
            payload={
                "cpu": {"usage_percent": cpu},
                "memory": {"ram": {"usage_percent": ram}},
                "disk_capacity": [{"device": "C:", "usage_percent": 35}],
            },
        ))

    for index in range(80):
        start = end - timedelta(hours=8) + timedelta(minutes=5 * index)
        for j in range(8):
            sample(start + timedelta(seconds=j * 30),
                   10 + index % 20 + (5 if j == 4 else 0),
                   30 + index % 15 + (5 if j == 4 else 0))
    for index in (3, 2, 1):
        start = end - timedelta(minutes=index * 5)
        for j in range(10):
            sample(start + timedelta(seconds=j * 30), 78, 82)
    db.commit()
    assessment = risk_engine.evaluate_asset(db, asset_id)
    assert assessment.method == "HYBRID"
    assert assessment.risk_level == "MEDIUM"
    assert assessment.coverage["HIGH_CPU_USAGE"]["state"] == "CLEAR"
    assert assessment.coverage["HIGH_MEMORY_USAGE"]["state"] == "CLEAR"
    model = assessment.coverage["ML_WORKLOAD_ANOMALY"]
    assert model["state"] == "TRIGGERED"
    assert model["evidence"]["anomalous_windows"] == 3
    alert = db.scalar(select(RiskAlert).where(
        RiskAlert.asset_id == asset_id,
        RiskAlert.reason_code == "ML_WORKLOAD_ANOMALY",
    ))
    assert alert is not None
    assert alert.status == "OPEN"
