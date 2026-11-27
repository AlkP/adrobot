import pytest
from unittest.mock import patch
from models.campaign import Campaign
from models.stream import Stream, StreamOffer

# Workaround for SQLAlchemy 2.1.9 + Python 3.14 string order_by bug
Stream.offers.property.order_by = (StreamOffer.id,)


@patch("routers.streams.keitaro_service")
def test_list_streams_empty(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    response = client.get(f"/api/v1/campaigns/{camp.id}/streams")
    assert response.status_code == 200
    assert response.json() == []


@patch("routers.streams.keitaro_service")
def test_list_streams_populated(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    stream = Stream(keitaro_id=10, campaign_id=camp.id, name="Stream 1", position=0)
    db.add(stream)
    db.commit()
    db.refresh(stream)

    response = client.get(f"/api/v1/campaigns/{camp.id}/streams")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Stream 1"
    assert data[0]["keitaro_id"] == 10


def test_sync_streams_campaign_not_found(client):
    response = client.post("/api/v1/campaigns/9999/streams/sync")
    assert response.status_code == 404
    assert response.json()["detail"] == "Кампания не найдена"


@patch("routers.streams.keitaro_service")
def test_sync_streams_success(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    # Existing stream that will be updated and have offer synced
    existing_stream = Stream(keitaro_id=101, campaign_id=camp.id, name="Old Stream", position=1)
    db.add(existing_stream)
    db.flush()
    existing_offer = StreamOffer(stream_id=existing_stream.id, offer_id=20, share=50, is_active=True)
    # Stale offer that should be deactivated
    stale_offer = StreamOffer(stream_id=existing_stream.id, offer_id=30, share=50, is_active=True)
    db.add_all([existing_offer, stale_offer])

    # Another stream that is not in keitaro anymore (should be deleted)
    deleted_stream = Stream(keitaro_id=999, campaign_id=camp.id, name="Deleted Stream", position=2)
    db.add(deleted_stream)
    db.commit()

    mock_keitaro.get_campaign_streams.return_value = [
        {
            "id": 101,
            "name": "Updated Stream",
            "position": 0,
            "offers": [
                {"offer_id": 20, "share": 100},  # update share, active=True
                {"invalid_offer": 99},  # missing offer_id to test `if "offer_id" in o`
            ],
        },
        {
            "id": 102,
            # missing name & position to test defaults
            "offers": None,
        }
    ]

    response = client.post(f"/api/v1/campaigns/{camp.id}/streams/sync")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2

    # Check updated stream
    stream_101 = db.query(Stream).filter(Stream.keitaro_id == 101).first()
    assert stream_101.name == "Updated Stream"
    assert stream_101.position == 0

    offers_101 = {o.offer_id: o for o in stream_101.offers}
    assert offers_101[20].share == 100
    assert offers_101[20].is_active is True
    assert offers_101[30].is_active is False  # stale offer deactivated
    assert offers_101[30].share == 0
    assert 99 not in offers_101

    # Check new stream
    stream_102 = db.query(Stream).filter(Stream.keitaro_id == 102).first()
    assert stream_102 is not None
    assert stream_102.name == "Stream #102"
    assert stream_102.position == 1

    # Check deleted stream
    assert db.query(Stream).filter(Stream.keitaro_id == 999).first() is None


def test_create_stream_campaign_not_found(client):
    payload = {"name": "New Stream", "offer_id": 10}
    response = client.post("/api/v1/campaigns/9999/streams", json=payload)
    assert response.status_code == 404
    assert response.json()["detail"] == "Кампания не найдена"


@patch("routers.streams.keitaro_service")
def test_create_stream(mock_keitaro, client, db):
    mock_keitaro.create_stream.return_value = {
        "id": 500,
        "campaign_id": 1,
        # missing name to test `kt_stream.get("name", data.name)`
        # missing position to test default 0
    }

    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    payload = {"name": "Main Stream", "offer_id": 10}
    response = client.post(f"/api/v1/campaigns/{camp.id}/streams", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Main Stream"
    assert data["keitaro_id"] == 500

    # Verify DB
    stream = db.query(Stream).filter(Stream.keitaro_id == 500).first()
    assert stream is not None
    assert len(stream.offers) == 1
    assert stream.offers[0].offer_id == 10


def test_update_stream_offers_not_found(client):
    payload = {"offers": []}
    response = client.put("/api/v1/streams/9999/offers", json=payload)
    assert response.status_code == 404
    assert response.json()["detail"] == "Поток не найден"


@patch("routers.streams.keitaro_service")
def test_update_stream_offers_success(mock_keitaro, client, db):
    mock_keitaro.update_stream_offers.return_value = {"status": "ok"}

    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    stream = Stream(keitaro_id=501, campaign_id=camp.id, name="Stream", position=0)
    db.add(stream)
    db.commit()
    db.refresh(stream)

    payload = {
        "offers": [
            {"offer_id": 11, "share": 70, "is_active": True, "is_pinned": True},
            {"offer_id": 12, "share": 30, "is_active": True, "is_pinned": False},
            {"offer_id": 13, "share": 0, "is_active": False, "is_pinned": False},
        ]
    }
    response = client.put(f"/api/v1/streams/{stream.id}/offers", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert len(data["offers"]) == 3

    mock_keitaro.update_stream_offers.assert_called_once_with(
        501,
        [
            {"offer_id": 11, "share": 70, "state": "active"},
            {"offer_id": 12, "share": 30, "state": "active"},
        ]
    )

    db.refresh(stream)
    offers = {o.offer_id: o for o in stream.offers}
    assert offers[11].is_active is True
    assert offers[11].is_pinned is True
    assert offers[11].share == 70
    assert offers[12].is_active is True
    assert offers[12].is_pinned is False
    assert offers[12].share == 30
    assert offers[13].is_active is False
    assert offers[13].share == 0


@patch("routers.streams.keitaro_service")
def test_share_recalculation_with_pinning(mock_keitaro, client, db):
    mock_keitaro.update_stream_offers.return_value = {"status": "ok"}

    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    stream = Stream(keitaro_id=502, campaign_id=camp.id, name="Stream", position=0)
    db.add(stream)
    db.commit()
    db.refresh(stream)

    # Pinned 40%, two unpinned -> remaining 60% split across 2 unpinned (30 each)
    payload = {
        "offers": [
            {"offer_id": 101, "share": 40, "is_active": True, "is_pinned": True},
            {"offer_id": 102, "share": 0, "is_active": True, "is_pinned": False},
            {"offer_id": 103, "share": 0, "is_active": True, "is_pinned": False},
        ]
    }
    response = client.put(f"/api/v1/streams/{stream.id}/offers", json=payload)
    assert response.status_code == 200

    db.refresh(stream)
    offers = {o.offer_id: o for o in stream.offers}
    assert offers[101].share == 40
    assert offers[102].share == 30
    assert offers[103].share == 30


@patch("routers.streams.keitaro_service")
def test_soft_delete_and_restore_offer(mock_keitaro, client, db):
    mock_keitaro.update_stream_offers.return_value = {"status": "ok"}

    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    stream = Stream(keitaro_id=503, campaign_id=camp.id, name="Stream", position=0)
    db.add(stream)
    db.commit()
    db.refresh(stream)

    # 1. Add offer active
    payload1 = {
        "offers": [
            {"offer_id": 201, "share": 100, "is_active": True, "is_pinned": False}
        ]
    }
    client.put(f"/api/v1/streams/{stream.id}/offers", json=payload1)
    db.refresh(stream)
    assert len(stream.offers) == 1
    assert stream.offers[0].is_active is True
    assert stream.offers[0].share == 100

    # 2. Soft delete offer (is_active = False, share = 0)
    payload2 = {
        "offers": [
            {"offer_id": 201, "share": 0, "is_active": False, "is_pinned": False}
        ]
    }
    client.put(f"/api/v1/streams/{stream.id}/offers", json=payload2)
    db.refresh(stream)
    assert len(stream.offers) == 1
    assert stream.offers[0].is_active is False
    assert stream.offers[0].share == 0

    # 3. Restore offer (is_active = True)
    payload3 = {
        "offers": [
            {"offer_id": 201, "share": 100, "is_active": True, "is_pinned": False}
        ]
    }
    client.put(f"/api/v1/streams/{stream.id}/offers", json=payload3)
    db.refresh(stream)
    assert len(stream.offers) == 1
    assert stream.offers[0].is_active is True
    assert stream.offers[0].share == 100


def test_delete_stream_not_found(client):
    response = client.delete("/api/v1/streams/9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Поток не найден"


@patch("routers.streams.keitaro_service")
def test_delete_stream(mock_keitaro, client, db):
    mock_keitaro.delete_stream.return_value = {"status": "ok"}

    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    stream = Stream(keitaro_id=501, campaign_id=camp.id, name="Stream to delete", position=0)
    db.add(stream)
    db.commit()
    db.refresh(stream)

    response = client.delete(f"/api/v1/streams/{stream.id}")
    assert response.status_code == 200
    assert response.json() == {"status": "deleted", "id": stream.id}

    assert db.query(Stream).filter(Stream.id == stream.id).first() is None


@patch("routers.streams.keitaro_service")
def test_recalculate_shares_pinned_sum_not_100(mock_keitaro, client, db):
    mock_keitaro.update_stream_offers.return_value = {"status": "ok"}

    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    stream = Stream(keitaro_id=504, campaign_id=camp.id, name="Stream", position=0)
    db.add(stream)
    db.commit()
    db.refresh(stream)

    # Pinned offers sum to 90 (no unpinned offers, so `elif pinned and sum_pinned != 100:` triggers)
    payload = {
        "offers": [
            {"offer_id": 301, "share": 50, "is_active": True, "is_pinned": True},
            {"offer_id": 302, "share": 40, "is_active": True, "is_pinned": True},
        ]
    }
    response = client.put(f"/api/v1/streams/{stream.id}/offers", json=payload)
    assert response.status_code == 200

    db.refresh(stream)
    offers = {o.offer_id: o for o in stream.offers}
    # Last pinned offer should have its share adjusted by +10 to reach 100
    assert offers[301].share == 50
    assert offers[302].share == 50


@patch("routers.streams.keitaro_service")
def test_sync_stream_offers_existing_new(mock_keitaro, client, db):
    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    existing_stream = Stream(keitaro_id=105, campaign_id=camp.id, name="Stream Sync", position=0)
    db.add(existing_stream)
    db.flush()
    # Offer already exists in db, but not in kt_offers (will be deactivated) -> triggers line 47 or similar
    # Also offer present in both -> updates share
    existing_offer = StreamOffer(stream_id=existing_stream.id, offer_id=40, share=50, is_active=True)
    db.add(existing_offer)
    db.commit()

    mock_keitaro.get_campaign_streams.return_value = [
        {
            "id": 105,
            "name": "Stream Sync",
            "position": 0,
            "offers": [
                {"offer_id": 40, "share": 100},  # existing offer id update
                {"offer_id": 41, "share": 0},  # new offer added via sync
            ],
        }
    ]

    response = client.post(f"/api/v1/campaigns/{camp.id}/streams/sync")
    assert response.status_code == 200

    db.refresh(existing_stream)
    offers = {o.offer_id: o for o in existing_stream.offers}
    assert offers[40].share == 100
    assert offers[41].share == 0
    assert offers[41].is_active is True


@patch("routers.streams.keitaro_service")
def test_update_stream_offers_new_and_deactivate(mock_keitaro, client, db):
    mock_keitaro.update_stream_offers.return_value = {"status": "ok"}

    camp = Campaign(keitaro_id=1, name="Camp 1", state="active")
    db.add(camp)
    db.commit()
    db.refresh(camp)

    stream = Stream(keitaro_id=506, campaign_id=camp.id, name="Stream", position=0)
    db.add(stream)
    db.flush()
    db_off = StreamOffer(stream_id=stream.id, offer_id=70, share=100, is_active=True, is_pinned=True)
    db.add(db_off)
    db.commit()

    payload = {
        "offers": [
            {"offer_id": 60, "share": 100, "is_active": True, "is_pinned": True},
        ]
    }
    response = client.put(f"/api/v1/streams/{stream.id}/offers", json=payload)
    assert response.status_code == 200

    db.refresh(stream)
    offers = {o.offer_id: o for o in stream.offers}
    assert 60 in offers
    assert offers[60].share == 100
    assert offers[60].is_active is True
    assert offers[70].is_active is False
    assert offers[70].share == 0
    assert offers[70].is_pinned is False
