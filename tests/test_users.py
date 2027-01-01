from uuid import uuid4


def test_user_management(
    client,
    admin,
    admin_headers
):

    payload = {
        "full_name": "Test Technician",
        "email": f"tech-{uuid4().hex[:10]}@example.com",
        "password": "Technician-Test-123!",
        "role": "TECHNICIAN"
    }

    created = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json=payload
    )

    assert created.status_code == 201

    technician_id = created.json()["id"]

    duplicate = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json=payload
    )

    assert duplicate.status_code == 409

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": payload["email"],
            "password": payload["password"]
        }
    )

    assert login.status_code == 200

    technician_headers = {
        "Authorization":
        "Bearer " + login.json()["access_token"]
    }

    forbidden = client.post(
        "/api/v1/users",
        headers=technician_headers,
        json=payload
    )

    assert forbidden.status_code == 403

    directory = client.get(
        "/api/v1/users",
        headers=technician_headers
    )

    assert directory.status_code == 200

    for user in directory.json()["items"]:

        assert set(user.keys()) == {
            "id", "full_name"
        }

    self_deactivation = client.patch(
        f"/api/v1/users/{admin['id']}",
        headers=admin_headers,
        json={"is_active": False}
    )

    assert self_deactivation.status_code == 409

    deactivate = client.patch(
        f"/api/v1/users/{technician_id}",
        headers=admin_headers,
        json={"is_active": False}
    )

    assert deactivate.status_code == 200

    assert client.get(
        "/api/v1/auth/me",
        headers=technician_headers
    ).status_code == 401

    assert client.post(
        "/api/v1/auth/login",
        json={
            "email": payload["email"],
            "password": payload["password"]
        }
    ).status_code == 401

    details = client.get(
        f"/api/v1/users/{technician_id}",
        headers=admin_headers
    )

    assert details.status_code == 200

    actions = {
        log["action"]
        for log in details.json()["audit_logs"]
    }

    assert "USER_CREATED" in actions
    assert "USER_UPDATED" in actions
