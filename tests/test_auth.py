def test_endpoint_inventory(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    methods = {"get", "post", "patch", "put", "delete"}

    application = [
        (method, path)
        for path, operations in paths.items()
        for method in operations
        if (
            method in methods
            and path.startswith("/api/v1/")
        )
    ]

    assert len(application) == 41


def test_health(client):

    response = client.get("/health")

    assert response.status_code == 200

    assert response.json()["database"] == "connected"


def test_invalid_login(client, admin):

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": admin["email"],
            "password": "incorrect-password"
        }
    )

    assert response.status_code == 401


def test_unauthenticated_access(client):

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_authentication_lifecycle(client, admin):

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": admin["email"],
            "password": admin["password"]
        }
    )

    assert login.status_code == 200

    first_tokens = login.json()

    old_headers = {
        "Authorization":
        "Bearer " + first_tokens["access_token"]
    }

    me = client.get(
        "/api/v1/auth/me",
        headers=old_headers
    )

    assert me.status_code == 200
    assert me.json()["role"] == "ADMIN"

    refresh = client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": first_tokens["refresh_token"]
        }
    )

    assert refresh.status_code == 200

    new_tokens = refresh.json()

    assert (
        new_tokens["access_token"]
        != first_tokens["access_token"]
    )

    assert (
        new_tokens["refresh_token"]
        != first_tokens["refresh_token"]
    )

    assert client.get(
        "/api/v1/auth/me",
        headers=old_headers
    ).status_code == 401

    assert client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": first_tokens["refresh_token"]
        }
    ).status_code == 401

    headers = {
        "Authorization":
        "Bearer " + new_tokens["access_token"]
    }

    assert client.get(
        "/api/v1/auth/me",
        headers=headers
    ).status_code == 200

    assert client.post(
        "/api/v1/auth/logout",
        headers=headers
    ).status_code == 204

    assert client.get(
        "/api/v1/auth/me",
        headers=headers
    ).status_code == 401

    assert client.post(
        "/api/v1/auth/refresh",
        json={
            "refresh_token": new_tokens["refresh_token"]
        }
    ).status_code == 401
