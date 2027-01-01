import pytest


@pytest.mark.parametrize("endpoint", [
    "/api/v1/dashboard/overview",
    "/api/v1/reports/maintenance",
    "/api/v1/reports/monitoring",
    "/api/v1/reports/analytics"
])
def test_report_endpoints(client, admin_headers, endpoint):

    response = client.get(
        endpoint,
        headers=admin_headers
    )

    assert response.status_code == 200, response.text
    assert isinstance(response.json(), dict)

    # Verify that unauthenticated users cannot access reports
    response = client.get(endpoint)

    assert response.status_code == 401
