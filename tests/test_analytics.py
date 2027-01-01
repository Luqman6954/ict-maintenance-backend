from uuid import UUID
from datetime import datetime, timezone, timedelta

from app.analytics.risk_engine import evaluate_asset
from test_agents import enrolled_agent


def run_assessment(db, asset_id):

    evaluate_asset(db, UUID(asset_id))
    db.commit()


def test_unknown_risk(client, db, enrolled_agent, admin_headers):

    asset_id = enrolled_agent["asset_id"]

    run_assessment(db, asset_id)

    response = client.get(
        f"/api/v1/assets/{asset_id}/risk",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["risk_level"] == "UNKNOWN"


def test_battery_risk_and_alert(
    client, db, enrolled_agent, admin_headers
):

    asset_id = enrolled_agent["asset_id"]

    # Simulate battery degradation
    response = client.post(
        "/api/v1/telemetry",
        headers=enrolled_agent["headers"],
        json={
            "telemetry_type": "health",
            "data": {
                "collected_at": datetime.now(timezone.utc).isoformat(),
                "battery_health": {
                    "status": "available",
                    "health_percent": 54.46
                },
                "storage_health": []
            }
        }
    )

    assert response.status_code in (200, 201), response.text

    # Run intelligent assessment
    run_assessment(db, asset_id)

    response = client.get(
        f"/api/v1/assets/{asset_id}/risk",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["risk_level"] == "MEDIUM"

    # Retrieve generated alert
    response = client.get(
        "/api/v1/alerts",
        headers=admin_headers,
        params={"asset_id": asset_id}
    )

    assert response.status_code == 200

    alerts = [
        alert for alert in response.json()["items"]
        if alert["asset_id"] == asset_id
        and alert["reason_code"] == "BATTERY_DEGRADATION"
    ]

    assert len(alerts) == 1
    assert alerts[0]["status"] == "OPEN"

    alert_id = alerts[0]["id"]

    # Acknowledge the alert
    response = client.post(
        f"/api/v1/alerts/{alert_id}/acknowledge",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ACKNOWLEDGED"

    # Reassess without creating duplicate alerts
    run_assessment(db, asset_id)

    response = client.get(
        "/api/v1/alerts",
        headers=admin_headers,
        params={"asset_id": asset_id}
    )

    assert response.status_code == 200

    alerts = [
        alert for alert in response.json()["items"]
        if alert["asset_id"] == asset_id
        and alert["reason_code"] == "BATTERY_DEGRADATION"
    ]

    assert len(alerts) == 1
    assert alerts[0]["id"] == alert_id
    assert alerts[0]["status"] == "ACKNOWLEDGED"


def test_sustained_cpu_usage(
    client, db, enrolled_agent, admin_headers
):

    asset_id = enrolled_agent["asset_id"]

    now = datetime.now(timezone.utc)

    # Simulate seven high-CPU samples over three minutes
    for index in range(7):

        collected_at = now - timedelta(
            seconds=180 - (index * 30)
        )

        response = client.post(
            "/api/v1/telemetry",
            headers=enrolled_agent["headers"],
            json={
                "telemetry_type": "fast",
                "data": {
                    "collected_at": collected_at.isoformat(),
                    "cpu": {
                        "usage_percent": 95.0
                    },
                    "memory": {
                        "ram": {
                            "usage_percent": 45.0
                        }
                    }
                }
            }
        )

        assert response.status_code in (200, 201), response.text

    run_assessment(db, asset_id)

    response = client.get(
        f"/api/v1/assets/{asset_id}/risk",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["risk_level"] == "MEDIUM"

    response = client.get(
        "/api/v1/alerts",
        headers=admin_headers,
        params={"asset_id": asset_id}
    )

    assert response.status_code == 200

    assert any(
        alert["reason_code"] == "HIGH_CPU_USAGE"
        and alert["asset_id"] == asset_id
        for alert in response.json()["items"]
    )


def test_low_risk_with_partial_smart_coverage(
    client, db, enrolled_agent, admin_headers
):
    asset_id = enrolled_agent["asset_id"]
    now = datetime.now(timezone.utc)

    for index in range(7):
        response = client.post(
            "/api/v1/telemetry",
            headers=enrolled_agent["headers"],
            json={
                "telemetry_type": "fast",
                "data": {
                    "collected_at": (
                        now - timedelta(seconds=180 - index * 30)
                    ).isoformat(),
                    "cpu": {"usage_percent": 22.67},
                    "memory": {"ram": {"usage_percent": 66}},
                    "disk_capacity": [
                        {"device": "C:", "usage_percent": 37.8}
                    ],
                },
            },
        )
        assert response.status_code in (200, 201), response.text

    response = client.post(
        "/api/v1/telemetry",
        headers=enrolled_agent["headers"],
        json={
            "telemetry_type": "health",
            "data": {
                "collected_at": now.isoformat(),
                "battery_health": None,
                "storage_health": [
                    {
                        "storage": {"device": "PhysicalDrive0"},
                        "smart_health": {
                            "device": "PhysicalDrive0",
                            "status": "unsupported",
                            "smart_passed": None,
                        },
                    }
                ],
            },
        },
    )
    assert response.status_code in (200, 201), response.text

    run_assessment(db, asset_id)

    response = client.get(
        f"/api/v1/assets/{asset_id}/risk",
        headers=admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "LOW"
    coverage = body["assessment"]["coverage"]
    assert coverage["SMART_FAILURE"]["state"] == "UNKNOWN"
    summary = coverage["assessment_summary"]
    assert summary["quality"] == "PARTIAL"
    assert "SMART_FAILURE" in summary["unassessed_checks"]


def test_native_windows_health_ingestion_and_risk(
    client, db, enrolled_agent, admin_headers
):
    asset_id = enrolled_agent["asset_id"]
    response = client.post(
        "/api/v1/telemetry",
        headers=enrolled_agent["headers"],
        json={
            "telemetry_type": "health",
            "data": {
                "collected_at": datetime.now(timezone.utc).isoformat(),
                "battery_health": None,
                "storage_health": [{
                    "storage": {"device": "PhysicalDrive0"},
                    "smart_health": {
                        "device": "PhysicalDrive0",
                        "status": "unsupported",
                    },
                    "native_health": {
                        "source": "WINDOWS_STORAGE",
                        "status": "collected",
                        "health_status": "UNHEALTHY",
                        "counter_status": "collected",
                        "read_errors_uncorrected": 3,
                        "write_errors_uncorrected": 0,
                        "wear_percent": 94,
                    },
                }],
            },
        },
    )
    assert response.status_code in (200, 201), response.text
    run_assessment(db, asset_id)
    response = client.get(
        f"/api/v1/assets/{asset_id}/risk",
        headers=admin_headers,
    )
    body = response.json()
    assert response.status_code == 200
    assert body["risk_level"] == "HIGH"
    coverage = body["assessment"]["coverage"]
    assert coverage["SMART_FAILURE"]["state"] == "UNKNOWN"
    assert coverage["WINDOWS_DISK_HEALTH"]["state"] == "TRIGGERED"
    assert coverage["STORAGE_UNCORRECTED_ERRORS"]["state"] == "TRIGGERED"
    assert coverage["STORAGE_WEAR"]["state"] == "TRIGGERED"
