import pytest
import respx
import httpx
import json
import time
from fastapi import HTTPException
from unittest.mock import patch, MagicMock

from services.keitaro import KeitaroService


@pytest.fixture
def keitaro():
    with patch("services.keitaro.redis.from_url") as mock_redis:
        service = KeitaroService()
        service.base_url = "https://test.keitaro.cc/v1"
        service.api_key = "test-api-key"
        service.redis = MagicMock()
        yield service


@respx.mock
def test_get_offers_success(keitaro):
    respx.get("https://test.keitaro.cc/v1/offers").respond(
        200,
        json=[
            {"id": 1, "name": "Offer 1"},
            {"id": 2, "name": "Offer 2"},
        ],
    )
    keitaro.redis.get.return_value = None

    offers = keitaro.get_offers()
    assert len(offers) == 2
    assert offers[0]["name"] == "Offer 1"


@respx.mock
def test_get_offers_fresh_cache(keitaro):
    cached_payload = {
        "expires_at": time.time() + 3600,
        "data": [{"id": 99, "name": "Cached Offer"}],
    }
    keitaro.redis.get.return_value = json.dumps(cached_payload)

    offers = keitaro.get_offers()
    assert len(offers) == 1
    assert offers[0]["name"] == "Cached Offer"


@respx.mock
def test_get_offers_stale_cache_on_http_error(keitaro):
    stale_payload = {
        "expires_at": time.time() - 100,
        "data": [{"id": 99, "name": "Stale Offer"}],
    }
    keitaro.redis.get.return_value = json.dumps(stale_payload)
    respx.get("https://test.keitaro.cc/v1/offers").respond(500)

    offers = keitaro.get_offers()
    assert len(offers) == 1
    assert offers[0]["name"] == "Stale Offer"


@respx.mock
def test_get_offers_no_cache_on_http_error(keitaro):
    keitaro.redis.get.return_value = None
    respx.get("https://test.keitaro.cc/v1/offers").respond(500)

    with pytest.raises(HTTPException) as exc_info:
        keitaro.get_offers()
    assert exc_info.value.status_code == 502


@respx.mock
def test_get_offers_value_error_with_stale_cache(keitaro):
    stale_payload = {
        "expires_at": time.time() - 100,
        "data": [{"id": 99, "name": "Stale Offer"}],
    }
    keitaro.redis.get.return_value = json.dumps(stale_payload)
    respx.get("https://test.keitaro.cc/v1/offers").respond(200, json={"not": "a list"})

    offers = keitaro.get_offers()
    assert len(offers) == 1
    assert offers[0]["name"] == "Stale Offer"


@respx.mock
def test_get_offers_value_error_no_cache(keitaro):
    keitaro.redis.get.return_value = None
    respx.get("https://test.keitaro.cc/v1/offers").respond(200, json={"not": "a list"})

    with pytest.raises(HTTPException) as exc_info:
        keitaro.get_offers()
    assert exc_info.value.status_code == 502


@respx.mock
def test_get_offer_success_and_not_found(keitaro):
    respx.get("https://test.keitaro.cc/v1/offers").respond(
        200,
        json=[
            {"id": 1, "name": "Offer 1"},
        ],
    )
    keitaro.redis.get.return_value = None

    offer = keitaro.get_offer(1)
    assert offer["id"] == 1

    with pytest.raises(HTTPException) as exc_info:
        keitaro.get_offer(999)
    assert exc_info.value.status_code == 404


@respx.mock
def test_get_campaign_groups(keitaro):
    respx.get("https://test.keitaro.cc/v1/groups?type=campaigns").respond(
        200, json=[{"id": 1, "name": "Group 1"}]
    )
    keitaro.redis.get.return_value = None
    groups = keitaro.get_campaign_groups()
    assert len(groups) == 1


@respx.mock
def test_get_domains(keitaro):
    respx.get("https://test.keitaro.cc/v1/domains").respond(
        200, json=[{"id": 1, "domain": "example.com"}]
    )
    keitaro.redis.get.return_value = None
    domains = keitaro.get_domains()
    assert len(domains) == 1


@respx.mock
def test_get_traffic_sources(keitaro):
    respx.get("https://test.keitaro.cc/v1/traffic_sources").respond(
        200, json=[{"id": 1, "name": "Source 1"}]
    )
    keitaro.redis.get.return_value = None
    sources = keitaro.get_traffic_sources()
    assert len(sources) == 1


def test_clear_cache(keitaro):
    keitaro.redis.keys.return_value = ["keitaro:offers:all"]
    keitaro.clear_cache()
    keitaro.redis.delete.assert_called_once_with("keitaro:offers:all")

    keitaro.redis.reset_mock()
    keitaro.redis.keys.return_value = []
    keitaro.clear_cache()
    keitaro.redis.delete.assert_not_called()


@respx.mock
def test_send_request_status_error(keitaro):
    respx.get("https://test.keitaro.cc/v1/campaigns/999").respond(
        404, text="Campaign not found"
    )
    with pytest.raises(HTTPException) as exc_info:
        keitaro.get_campaign(999)
    assert exc_info.value.status_code == 404


@respx.mock
def test_send_request_http_error(keitaro):
    respx.get("https://test.keitaro.cc/v1/campaigns/1").side_effect = httpx.ConnectError("Connection failed")
    with pytest.raises(HTTPException) as exc_info:
        keitaro.get_campaign(1)
    assert exc_info.value.status_code == 502


@respx.mock
def test_send_request_empty_content(keitaro):
    respx.delete("https://test.keitaro.cc/v1/campaigns/1").respond(204)
    res = keitaro.delete_campaign(1)
    assert res == {"status": "ok"}


@respx.mock
def test_get_campaigns(keitaro):
    respx.get("https://test.keitaro.cc/v1/campaigns").respond(
        200,
        json=[
            {"id": 1, "name": "Camp 1"},
            {"id": 5, "name": "Camp 5"},
        ],
    )
    camps = keitaro.get_campaigns()
    assert camps[0]["id"] == 5  # Sorted descending

    respx.get("https://test.keitaro.cc/v1/campaigns").respond(200, json={"not": "list"})
    assert keitaro.get_campaigns() == []


@respx.mock
def test_campaign_crud_and_actions(keitaro):
    respx.get("https://test.keitaro.cc/v1/campaigns/1").respond(200, json={"id": 1})
    respx.post("https://test.keitaro.cc/v1/campaigns").respond(201, json={"id": 10, "name": "New"})
    respx.put("https://test.keitaro.cc/v1/campaigns/1").respond(200, json={"id": 1, "name": "Updated"})
    respx.post("https://test.keitaro.cc/v1/campaigns/1/enable").respond(200, json={"status": "enabled"})
    respx.post("https://test.keitaro.cc/v1/campaigns/1/disable").respond(200, json={"status": "disabled"})

    assert keitaro.get_campaign(1)["id"] == 1
    assert keitaro.create_campaign({"name": "New"})["id"] == 10
    assert keitaro.update_campaign(1, {"name": "Updated"})["name"] == "Updated"
    assert keitaro.enable_campaign(1)["status"] == "enabled"
    assert keitaro.disable_campaign(1)["status"] == "disabled"


@respx.mock
def test_stream_methods(keitaro):
    respx.get("https://test.keitaro.cc/v1/campaigns/1/streams").respond(
        200,
        json=[
            {"id": 2, "position": 2},
            {"id": 1, "position": 1},
        ],
    )
    streams = keitaro.get_campaign_streams(1)
    assert streams[0]["id"] == 1  # Sorted by position ascending

    respx.get("https://test.keitaro.cc/v1/campaigns/1/streams").respond(200, json={"not": "list"})
    assert keitaro.get_campaign_streams(1) == []

    respx.get("https://test.keitaro.cc/v1/streams/1").respond(200, json={"id": 1})
    assert keitaro.get_stream(1)["id"] == 1

    respx.post("https://test.keitaro.cc/v1/streams").respond(
        201, json={"id": 10, "name": "Stream without offer"}
    )
    assert keitaro.create_stream(1, "Stream without offer")["id"] == 10

    respx.post("https://test.keitaro.cc/v1/streams").respond(
        201, json={"id": 11, "name": "Stream with offer"}
    )
    assert keitaro.create_stream(1, "Stream with offer", offer_id=5)["id"] == 11

    respx.put("https://test.keitaro.cc/v1/streams/1").respond(200, json={"id": 1, "name": "Updated Stream"})
    assert keitaro.update_stream(1, {"name": "Updated Stream"})["name"] == "Updated Stream"

    respx.delete("https://test.keitaro.cc/v1/streams/1").respond(204)
    assert keitaro.delete_stream(1) == {"status": "ok"}

    respx.post("https://test.keitaro.cc/v1/streams").respond(
        201, json={"id": 20, "name": "Redirect Stream"}
    )
    redir = keitaro.create_redirect_stream(1, "Redirect Stream", ["US", "RU"])
    assert redir["id"] == 20


@respx.mock
def test_create_redirect_stream(keitaro):
    respx.post("https://test.keitaro.cc/v1/streams").respond(
        201, json={"id": 30, "name": "Redirect"}
    )
    res = keitaro.create_redirect_stream(1, "Redirect", ["US"])
    assert res["id"] == 30


@respx.mock
def test_update_stream_offers_service(keitaro):
    respx.put("https://test.keitaro.cc/v1/streams/100").respond(
        200, json={"id": 100, "schema": "landings"}
    )
    res = keitaro.update_stream_offers(100, [{"offer_id": 1, "share": 100, "state": "active"}])
    assert res["id"] == 100



