from app.main import app
from app.core.rate_limit import (
    LoginRateLimiter,
    get_login_rate_limiter
)


def test_login_rate_limiting(client, admin):

    limiter = LoginRateLimiter()

    app.dependency_overrides[get_login_rate_limiter] = (
        lambda: limiter
    )

    try:

        for _ in range(5):

            response = client.post(
                "/api/v1/auth/login",
                json={
                    "email": admin["email"],
                    "password": "IncorrectPassword123!"
                }
            )

            assert response.status_code == 401

        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": admin["email"],
                "password": admin["password"]
            }
        )

        assert response.status_code == 429
        assert "Retry-After" in response.headers

    finally:

        app.dependency_overrides.pop(
            get_login_rate_limiter, None
        )


from datetime import datetime, timezone
from test_agents import enrolled_agent


def test_agent_token_cannot_access_user_api(
    client, enrolled_agent
):

    response = client.get(
        "/api/v1/users",
        headers=enrolled_agent["headers"]
    )

    assert response.status_code == 401


def test_user_token_cannot_authenticate_as_agent(
    client, admin_headers, enrolled_agent
):

    response = client.post(
        "/api/v1/agent/heartbeat",
        headers=admin_headers,
        json={
            "device_id": enrolled_agent["device_id"],
            "agent_status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    )

    assert response.status_code == 401
