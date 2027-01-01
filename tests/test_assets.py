from uuid import uuid4


def test_asset_management(client, admin_headers):

    payload = {
        "asset_tag": f"TEST-{uuid4().hex[:8]}",
        "name": "Automated Test Computer",
        "manufacturer": "Dell",
        "model": "Test Model",
        "location": "Testing Laboratory",
        "operating_system": "Windows 11"
    }

    # Create asset
    response = client.post(
        "/api/v1/assets",
        json=payload,
        headers=admin_headers
    )

    assert response.status_code == 201, response.text

    asset = response.json()
    asset_id = asset["id"]

    assert asset["status"] == "ACTIVE"

    # Retrieve asset
    response = client.get(
        f"/api/v1/assets/{asset_id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == asset_id

    # Search assets
    response = client.get(
        "/api/v1/assets",
        params={"search": payload["asset_tag"]},
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1

    # Reject duplicate asset tag
    response = client.post(
        "/api/v1/assets",
        json=payload,
        headers=admin_headers
    )

    assert response.status_code == 409

    # Update asset
    response = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"location": "Updated Laboratory"},
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["location"] == "Updated Laboratory"

    # Retrieve asset history
    response = client.get(
        f"/api/v1/assets/{asset_id}/history",
        headers=admin_headers
    )

    assert response.status_code == 200

    # Retire asset
    response = client.patch(
        f"/api/v1/assets/{asset_id}",
        json={"status": "RETIRED"},
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "RETIRED"


def test_asset_not_found(client, admin_headers):

    response = client.get(
        f"/api/v1/assets/{uuid4()}",
        headers=admin_headers
    )

    assert response.status_code == 404


def test_asset_unauthorized(client):

    response = client.get("/api/v1/assets")

    assert response.status_code == 401
