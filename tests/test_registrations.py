from uuid import uuid4
from secrets import token_urlsafe
from datetime import datetime, timezone

import pytest


@pytest.fixture
def registration(client):

    registration_token = token_urlsafe(48)
    device_token = token_urlsafe(48)

    payload = {
        "device_id": str(uuid4()),
        "device_name": "Registration Test Computer",
        "computer_name": "TEST-PC",
        "location": "Testing Laboratory",
        "manufacturer": "Dell",
        "model": "Test Model",
        "processor": "Intel Core i5",
        "ram_gb": 8.0,
        "operating_system": "Windows",
        "os_version": "11",
        "architecture": "AMD64",
        "agent_version": "1.0.0",
        "device_token": device_token
    }

    headers = {
        "Authorization": f"Bearer {registration_token}"
    }

    response = client.post(
        "/api/v1/agent/registration-requests",
        headers=headers,
        json=payload
    )

    assert response.status_code == 201
    assert response.json()["status"] == "PENDING"

    return {
        "id": response.json()["id"],
        "payload": payload,
        "headers": headers,
        "device_headers": {
            "Authorization": f"Bearer {device_token}"
        }
    }


def test_automatic_registration(
    client, admin_headers, registration
):

    # Pending computer cannot send heartbeats.
    heartbeat = {
        "device_id": registration["payload"]["device_id"],
        "agent_status": "running",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    response = client.post(
        "/api/v1/agent/heartbeat",
        headers=registration["device_headers"],
        json=heartbeat
    )

    assert response.status_code == 401

    # Administrator retrieves the pending request.
    response = client.get(
        "/api/v1/registration-requests",
        headers=admin_headers,
        params={"status": "PENDING"}
    )

    assert response.status_code == 200

    item = next(
        item for item in response.json()["items"]
        if item["id"] == registration["id"]
    )

    assert "request_token_hash" not in item
    assert "device_token_hash" not in item

    # Approve and create an asset automatically.
    response = client.post(
        f"/api/v1/registration-requests/{registration['id']}/decision",
        headers=admin_headers,
        json={
            "decision": "APPROVED",
            "asset_tag": f"AUTO-{uuid4().hex[:8]}"
        }
    )

    assert response.status_code == 200, response.text

    approved = response.json()

    assert approved["status"] == "APPROVED"
    assert approved["asset_id"] is not None
    assert approved["agent_id"] is not None

    # Agent automatically checks approval.
    response = client.post(
        "/api/v1/agent/registration-requests/status",
        headers=registration["headers"]
    )

    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED"

    # Device credential is now authorized.
    response = client.post(
        "/api/v1/agent/heartbeat",
        headers=registration["device_headers"],
        json=heartbeat
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["agent_id"] == approved["agent_id"]


def test_duplicate_registration(client, registration):

    response = client.post(
        "/api/v1/agent/registration-requests",
        headers=registration["headers"],
        json=registration["payload"]
    )

    assert response.status_code == 201
    assert response.json()["id"] == registration["id"]


def test_registration_rejection(
    client, admin_headers, registration
):

    response = client.post(
        f"/api/v1/registration-requests/{registration['id']}/decision",
        headers=admin_headers,
        json={
            "decision": "REJECTED",
            "reason": "Unauthorized test equipment"
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"
    assert response.json()["agent_id"] is None

    response = client.post(
        "/api/v1/agent/registration-requests/status",
        headers=registration["headers"]
    )

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"

    response = client.post(
        "/api/v1/agent/heartbeat",
        headers=registration["device_headers"],
        json={
            "device_id": registration["payload"]["device_id"],
            "agent_status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    )

    assert response.status_code == 401


def test_registration_unauthorized(client, registration):

    response = client.get(
        "/api/v1/registration-requests"
    )

    assert response.status_code == 401

    response = client.post(
        f"/api/v1/registration-requests/{registration['id']}/decision",
        headers=registration["headers"],
        json={
            "decision": "APPROVED",
            "asset_tag": "UNAUTHORIZED"
        }
    )

    assert response.status_code == 401


def test_invalid_registration_credential(client):

    response = client.post(
        "/api/v1/agent/registration-requests/status",
        headers={
            "Authorization": f"Bearer {token_urlsafe(48)}"
        }
    )

    assert response.status_code == 401
