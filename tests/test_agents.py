from uuid import uuid4
from datetime import datetime, timezone

import pytest


@pytest.fixture
def enrolled_agent(client, admin_headers):

    # Create an isolated test asset
    response = client.post(
        "/api/v1/assets",
        headers=admin_headers,
        json={
            "asset_tag": f"AGENT-{uuid4().hex[:8]}",
            "name": "Agent Test Computer",
            "location": "Testing Laboratory",
            "operating_system": "Windows 11"
        }
    )

    assert response.status_code == 201, response.text

    asset_id = response.json()["id"]

    # Generate enrollment credentials
    response = client.post(
        f"/api/v1/assets/{asset_id}/enrollments",
        headers=admin_headers,
        json={}
    )

    assert response.status_code in (200, 201), response.text

    enrollment_code = response.json()["enrollment_code"]

    device_id = str(uuid4())

    registration_data = {
        "device_id": device_id,
        "computer_name": "TEST-COMPUTER",
        "operating_system": "Windows",
        "os_version": "11",
        "architecture": "AMD64",
        "agent_version": "1.0.0"
    }

    # Register the device
    response = client.post(
        "/api/v1/agent/register",
        headers={
            "Authorization": f"Bearer {enrollment_code}"
        },
        json=registration_data
    )

    assert response.status_code in (200, 201)
    result = response.json()

    assert result["status"] == "success"
    assert result["asset_id"] == asset_id

    return {
        "asset_id": asset_id,
        "agent_id": result["agent_id"],
        "device_id": device_id,
        "registration_data": registration_data,
        "headers": {
            "Authorization": f"Bearer {result['device_token']}"
        }
    }


def test_agent_registration(client, enrolled_agent):

    # Re-register with the existing device token
    response = client.post(
        "/api/v1/agent/register",
        headers=enrolled_agent["headers"],
        json=enrolled_agent["registration_data"]
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["agent_id"] == enrolled_agent["agent_id"]


def test_agent_heartbeat(client, enrolled_agent):

    response = client.post(
        "/api/v1/agent/heartbeat",
        headers=enrolled_agent["headers"],
        json={
            "device_id": enrolled_agent["device_id"],
            "agent_status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_unauthorized_agent(client):

    response = client.post(
        "/api/v1/agent/heartbeat",
        json={
            "device_id": str(uuid4()),
            "agent_status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    )

    assert response.status_code == 401


def test_agent_revocation(client, enrolled_agent, admin_headers):

    agent_id = enrolled_agent["agent_id"]

    response = client.post(
        f"/api/v1/agents/{agent_id}/revoke",
        headers=admin_headers
    )

    assert response.status_code == 200

    response = client.post(
        "/api/v1/agent/heartbeat",
        headers=enrolled_agent["headers"],
        json={
            "device_id": enrolled_agent["device_id"],
            "agent_status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    )

    assert response.status_code in (401, 403)
