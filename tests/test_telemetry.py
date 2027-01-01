from datetime import datetime, timezone

from test_agents import enrolled_agent


def test_telemetry_ingestion(client, enrolled_agent, admin_headers):

    payload = {
        "telemetry_type": "fast",
        "data": {
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "cpu": {
                "usage_percent": 35.0
            },
            "memory": {
                "ram": {
                    "usage_percent": 65.0
                }
            }
        }
    }

    # Submit telemetry
    response = client.post(
        "/api/v1/telemetry",
        headers=enrolled_agent["headers"],
        json=payload
    )

    assert response.status_code in (200, 201), response.text
    assert response.json()["status"] == "success"
    assert response.json()["duplicate"] is False

    sample_id = response.json()["sample_id"]

    # Resubmit identical telemetry
    response = client.post(
        "/api/v1/telemetry",
        headers=enrolled_agent["headers"],
        json=payload
    )

    assert response.status_code == 200
    assert response.json()["duplicate"] is True
    assert response.json()["sample_id"] == sample_id

    # Retrieve latest telemetry
    response = client.get(
        f"/api/v1/assets/{enrolled_agent['asset_id']}/telemetry/latest",
        headers=admin_headers
    )

    assert response.status_code == 200

    result = response.json()

    assert result["fast"]["status"] == "AVAILABLE"
    assert result["fast"]["sample"]["data"]["cpu"]["usage_percent"] == 35.0


def test_health_telemetry(client, enrolled_agent, admin_headers):

    payload = {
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

    response = client.post(
        "/api/v1/telemetry",
        headers=enrolled_agent["headers"],
        json=payload
    )

    assert response.status_code in (200, 201), response.text
    assert response.json()["status"] == "success"

    response = client.get(
        f"/api/v1/assets/{enrolled_agent['asset_id']}/telemetry/latest",
        headers=admin_headers
    )

    assert response.status_code == 200

    result = response.json()

    assert result["health"]["status"] == "AVAILABLE"
    assert result["health"]["sample"]["data"]["battery_health"]["health_percent"] == 54.46
