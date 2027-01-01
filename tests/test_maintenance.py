from uuid import uuid4
from datetime import datetime, timezone, timedelta

import pytest


@pytest.fixture
def test_asset(client, admin_headers):

    response = client.post(
        "/api/v1/assets",
        headers=admin_headers,
        json={
            "asset_tag": f"MAINT-{uuid4().hex[:8]}",
            "name": "Maintenance Test Computer",
            "location": "Testing Laboratory",
            "operating_system": "Windows 11"
        }
    )

    assert response.status_code == 201

    return response.json()


@pytest.fixture
def incident(client, admin_headers, test_asset):

    response = client.post(
        "/api/v1/incidents",
        headers=admin_headers,
        json={
            "asset_id": test_asset["id"],
            "title": "Simulated performance issue",
            "symptoms": "Computer responding slowly",
            "category": "PERFORMANCE",
            "severity": "MEDIUM"
        }
    )

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "OPEN"

    return response.json()


@pytest.fixture
def task(client, admin_headers, admin, test_asset, incident):

    response = client.post(
        "/api/v1/tasks",
        headers=admin_headers,
        json={
            "asset_id": test_asset["id"],
            "incident_id": incident["id"],
            "assigned_to": admin["id"],
            "title": "Inspect computer performance",
            "description": "Simulated maintenance procedure",
            "priority": "MEDIUM",
            "due_at": (
                datetime.now(timezone.utc) + timedelta(days=1)
            ).isoformat()
        }
    )

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "PENDING"

    return response.json()


def test_incident_lifecycle(client, admin_headers, incident):

    incident_id = incident["id"]
    url = f"/api/v1/incidents/{incident_id}"

    # Retrieve incident
    response = client.get(url, headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["id"] == incident_id

    # Start working on incident
    response = client.patch(
        url,
        headers=admin_headers,
        json={"status": "IN_PROGRESS"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "IN_PROGRESS"

    # Resolve incident
    response = client.post(
        f"{url}/resolve",
        headers=admin_headers,
        json={
            "diagnosis": "Simulated memory utilization issue",
            "resolution_action": "Test maintenance performed",
            "resolution_outcome": "Simulated successful outcome",
            "fault_confirmed": False
        }
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "RESOLVED"
    assert response.json()["resolved_at"] is not None
    assert response.json()["fault_confirmed"] is False

    # Resolved incidents cannot be reopened
    response = client.patch(
        url,
        headers=admin_headers,
        json={"status": "IN_PROGRESS"}
    )

    assert response.status_code in (409, 422)


def test_maintenance_task_lifecycle(client, admin_headers, task):

    task_id = task["id"]
    url = f"/api/v1/tasks/{task_id}"

    # Retrieve task
    response = client.get(url, headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "PENDING"

    # Start the task
    response = client.patch(
        url,
        headers=admin_headers,
        json={"status": "IN_PROGRESS"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "IN_PROGRESS"

    # Complete task
    response = client.post(
        f"{url}/complete",
        headers=admin_headers,
        json={
            "diagnosed_fault": "Simulated performance issue",
            "actions_taken": "Performed simulated inspection",
            "confirmed_outcome": "Test completed successfully",
            "fault_confirmed": False
        }
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "COMPLETED"
    assert response.json()["completed_at"] is not None

    # Completed tasks cannot be restarted
    response = client.patch(
        url,
        headers=admin_headers,
        json={"status": "IN_PROGRESS"}
    )

    assert response.status_code in (409, 422)


def test_task_cancellation(client, admin_headers, task):

    response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers=admin_headers,
        json={
            "status": "CANCELLED",
            "cancellation_reason": "Automated cancellation test"
        }
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "CANCELLED"
    assert response.json()["cancelled_at"] is not None


def test_maintenance_unauthorized(client):

    assert client.get("/api/v1/incidents").status_code == 401
    assert client.get("/api/v1/tasks").status_code == 401
