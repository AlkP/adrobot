import pytest
from unittest.mock import patch
from models.campaign import Campaign


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_campaigns_empty(client):
    response = client.get("/api/v1/campaigns")
    assert response.status_code == 200
    assert response.json() == []


def test_list_campaigns_pagination_validation(client):
    assert client.get("/api/v1/campaigns?offset=-1").status_code == 422
    assert client.get("/api/v1/campaigns?limit=0").status_code == 422
    assert client.get("/api/v1/campaigns?limit=501").status_code == 422


@patch("routers.campaigns.sync_streams")
@patch("routers.campaigns.keitaro_service")
def test_create_campaign(mock_keitaro, mock_sync_streams, client, db):
    mock_keitaro.create_campaign.return_value = {"id": 10, "name": "Test Campaign", "state": "active"}
    mock_keitaro.create_redirect_stream.return_value = {"id": 101}
    mock_keitaro.create_stream.return_value = {"id": 102}
    mock_keitaro.get_campaigns.return_value = [{"id": 10, "name": "Test Campaign", "state": "active"}]

    payload = {
        "name": "Test Campaign",
        "alias": "test-alias",
        "countries": ["US", "RU"],
        "offer_id": 123,
    }

    response = client.post("/api/v1/campaigns", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Campaign"
    assert data["keitaro_id"] == 10

    # Verify db record created
    camp = db.query(Campaign).filter(Campaign.keitaro_id == 10).first()
    assert camp is not None
    assert camp.name == "Test Campaign"


def test_create_campaign_validation_error(client):
    payload = {
        "name": "",  # invalid empty name or missing fields
    }
    response = client.post("/api/v1/campaigns", json=payload)
    assert response.status_code == 422


@patch("routers.campaigns.keitaro_service")
def test_get_campaign_by_id(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=20, name="My Camp", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    response = client.get(f"/api/v1/campaigns/{camp.id}")
    assert response.status_code == 200
    assert response.json()["name"] == "My Camp"
    assert response.json()["id"] == camp.id


def test_get_campaign_not_found(client):
    response = client.get("/api/v1/campaigns/9999")
    assert response.status_code == 404


@patch("routers.campaigns.keitaro_service")
def test_delete_campaign(mock_keitaro, client, db):
    mock_keitaro.delete_campaign.return_value = {"status": "ok"}
    camp = Campaign(keitaro_id=30, name="To Delete", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    response = client.delete(f"/api/v1/campaigns/{camp.id}")
    assert response.status_code == 200
    assert response.json() == {"status": "deleted", "id": camp.id}

    assert db.query(Campaign).filter(Campaign.id == camp.id).first() is None


@patch("routers.campaigns.keitaro_service")
def test_delete_campaign_not_found(mock_keitaro, client):
    response = client.delete("/api/v1/campaigns/9999")
    assert response.status_code == 404


@patch("routers.campaigns.keitaro_service")
def test_get_references(mock_keitaro, client):
    mock_keitaro.get_campaign_groups.return_value = [{"id": 1, "name": "Group 1"}]
    mock_keitaro.get_traffic_sources.return_value = [{"id": 2, "name": "Source 1"}]
    mock_keitaro.get_domains.return_value = [{"id": 3, "name": "domain.com"}]
    mock_keitaro.get_offers.return_value = [{"id": 4, "name": "Offer 1"}]

    response = client.get("/api/v1/references")
    assert response.status_code == 200
    data = response.json()
    assert "groups" in data
    assert "traffic_sources" in data
    assert "domains" in data
    assert "offers" in data


@patch("routers.campaigns.keitaro_service")
def test_update_campaign(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=40, name="Old Name", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    mock_keitaro.update_campaign.return_value = {"id": 40, "name": "New Name", "state": "active"}

    response = client.put(f"/api/v1/campaigns/{camp.id}", json={"name": "New Name"})
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


@patch("routers.campaigns.keitaro_service")
def test_update_campaign_not_found(mock_keitaro, client):
    response = client.put("/api/v1/campaigns/9999", json={"name": "New Name"})
    assert response.status_code == 404


@patch("routers.campaigns.keitaro_service")
def test_enable_campaign(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=50, name="Disabled Camp", state="disabled")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    mock_keitaro.enable_campaign.return_value = {"status": "ok"}

    response = client.post(f"/api/v1/campaigns/{camp.id}/enable")
    assert response.status_code == 200
    assert response.json()["state"] == "active"


@patch("routers.campaigns.keitaro_service")
def test_enable_campaign_not_found(mock_keitaro, client):
    response = client.post("/api/v1/campaigns/9999/enable")
    assert response.status_code == 404


@patch("routers.campaigns.keitaro_service")
def test_disable_campaign(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=60, name="Active Camp", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    mock_keitaro.disable_campaign.return_value = {"status": "ok"}

    response = client.post(f"/api/v1/campaigns/{camp.id}/disable")
    assert response.status_code == 200
    assert response.json()["state"] == "disabled"


@patch("routers.campaigns.keitaro_service")
def test_disable_campaign_not_found(mock_keitaro, client):
    response = client.post("/api/v1/campaigns/9999/disable")
    assert response.status_code == 404


@patch("routers.campaigns.keitaro_service")
def test_sync_campaigns(mock_keitaro, client, db):
    existing_camp = Campaign(keitaro_id=70, name="Old Sync Name", state="active")
    db.add(existing_camp)
    db.commit()

    mock_keitaro.get_campaigns.return_value = [
        {"id": 70, "name": "Updated Sync Name", "state": "active", "alias": "alias1"},
        {"id": 71, "name": "New Sync Camp", "state": "active", "alias": "alias2"},
    ]

    response = client.post("/api/v1/campaigns/sync")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["synced"] == 2


@patch("routers.campaigns.keitaro_service")
def test_external_api_error(mock_keitaro, client, db):
    mock_keitaro.enable_campaign.side_effect = Exception("Keitaro API error")
    camp = Campaign(keitaro_id=80, name="Camp Error", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    with pytest.raises(Exception, match="Keitaro API error"):
        client.post(f"/api/v1/campaigns/{camp.id}/enable")


def test_campaign_create_invalid_country_code(client):
    payload = {
        "name": "Test Campaign",
        "countries": ["USA"],
        "offer_id": 123,
    }
    response = client.post("/api/v1/campaigns", json=payload)
    assert response.status_code == 422


