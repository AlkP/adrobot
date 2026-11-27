from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.campaign import Campaign
from models.stream import Stream, StreamOffer
from schemas.stream import StreamCreate, StreamOffersSyncRequest, StreamOut
from services.keitaro import keitaro_service

router = APIRouter(tags=["Streams"])


def _recalculate_shares(stream: Stream) -> None:
    active_offers = [o for o in stream.offers if o.is_active]
    inactive_offers = [o for o in stream.offers if not o.is_active]

    for o in inactive_offers:
        o.share = 0

    if not active_offers:
        return

    pinned = [o for o in active_offers if o.is_pinned]
    unpinned = [o for o in active_offers if not o.is_pinned]

    sum_pinned = sum(o.share for o in pinned)
    remaining = max(0, 100 - sum_pinned)
    n = len(unpinned)

    if n > 0:
        base = remaining // n
        rem = remaining % n
        for i, o in enumerate(unpinned):
            o.share = (base + rem) if (i == n - 1) else base
    elif pinned and sum_pinned != 100:
        pinned[-1].share += (100 - sum_pinned)


def _sync_stream_offers(db: Session, db_stream: Stream, kt_offers: list[dict]) -> None:
    kt_map = {o["offer_id"]: o for o in kt_offers if "offer_id" in o}
    existing = {o.offer_id: o for o in db_stream.offers}

    for offer_id, kt_off in kt_map.items():
        if offer_id in existing:
            existing[offer_id].share = kt_off.get("share", existing[offer_id].share)
            existing[offer_id].is_active = True
        else:
            db.add(StreamOffer(
                stream_id=db_stream.id,
                offer_id=offer_id,
                share=kt_off.get("share", 0),
                is_active=True,
                is_pinned=False,
            ))

    for offer_id, db_off in existing.items():
        if offer_id not in kt_map:
            db_off.is_active = False
            db_off.share = 0
            db_off.is_pinned = False

    _recalculate_shares(db_stream)


@router.get("/campaigns/{campaign_id}/streams", response_model=list[StreamOut])
def list_streams(campaign_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Stream)
        .filter(Stream.campaign_id == campaign_id)
        .order_by(Stream.position.asc(), Stream.id.asc())
        .all()
    )

@router.post("/campaigns/{campaign_id}/streams/sync", response_model=list[StreamOut])
def sync_streams(campaign_id: int, db: Session = Depends(get_db)):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    kt_streams = keitaro_service.get_campaign_streams(camp.keitaro_id)
    kt_ids = set()

    for idx, item in enumerate(kt_streams):
        kt_id = item["id"]
        kt_ids.add(kt_id)
        db_stream = db.query(Stream).filter(Stream.keitaro_id == kt_id).first()

        if not db_stream:
            db_stream = Stream(
                keitaro_id=kt_id,
                campaign_id=camp.id,
                name=item.get("name", f"Stream #{kt_id}"),
                position=item.get("position", idx),
            )
            db.add(db_stream)
            db.flush()
        else:
            db_stream.name = item.get("name", db_stream.name)
            db_stream.position = item.get("position", idx)

        _sync_stream_offers(db, db_stream, item.get("offers") or [])

    if kt_ids:
        db.query(Stream).filter(
            Stream.campaign_id == camp.id, Stream.keitaro_id.notin_(kt_ids)
        ).delete(synchronize_session=False)

    db.commit()
    return list_streams(campaign_id, db)

@router.post("/campaigns/{campaign_id}/streams", response_model=StreamOut)
def create_stream(campaign_id: int, data: StreamCreate, db: Session = Depends(get_db)):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    kt_stream = keitaro_service.create_stream(camp.keitaro_id, data.name, data.offer_id)

    db_stream = Stream(
        keitaro_id=kt_stream["id"],
        campaign_id=camp.id,
        name=kt_stream.get("name", data.name),
        position=kt_stream.get("position", 0),
    )
    db.add(db_stream)
    db.flush()

    db.add(StreamOffer(
        stream_id=db_stream.id,
        offer_id=data.offer_id,
        share=100,
        is_active=True,
        is_pinned=False,
    ))
    db.commit()
    db.refresh(db_stream)
    return db_stream


@router.put("/streams/{stream_id}/offers", response_model=StreamOut)
def update_stream_offers(
    stream_id: int, payload: StreamOffersSyncRequest, db: Session = Depends(get_db)
):
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    if not stream:
        raise HTTPException(status_code=404, detail="Поток не найден")

    db.flush()
    existing = {o.offer_id: o for o in stream.offers}
    incoming_map = {o.offer_id: o for o in payload.offers}

    for item in payload.offers:
        is_active = item.is_active
        is_pinned = item.is_pinned if is_active else False
        if item.offer_id in existing:
            db_off = existing[item.offer_id]
            db_off.is_active = is_active
            db_off.is_pinned = is_pinned
            if is_active and is_pinned:
                db_off.share = item.share
            elif not is_active:
                db_off.share = 0
        else:
            db_off = StreamOffer(
                stream_id=stream.id,
                offer_id=item.offer_id,
                share=item.share if is_pinned else 0,
                is_active=is_active,
                is_pinned=is_pinned,
            )
            db.add(db_off)
            existing[item.offer_id] = db_off

    for offer_id, db_off in existing.items():
        if offer_id not in incoming_map:
            db_off.is_active = False
            db_off.share = 0
            db_off.is_pinned = False

    db.flush()
    db.refresh(stream)
    _recalculate_shares(stream)

    # В Keitaro передаём только активные офферы с их актуальными share
    kt_offers = [
        {"offer_id": o.offer_id, "share": o.share, "state": "active"}
        for o in stream.offers if o.is_active
    ]
    keitaro_service.update_stream_offers(stream.keitaro_id, kt_offers)

    db.commit()
    db.refresh(stream)
    return stream


@router.delete("/streams/{stream_id}")
def delete_stream(stream_id: int, db: Session = Depends(get_db)):
    stream = db.query(Stream).filter(Stream.id == stream_id).first()
    if not stream:
        raise HTTPException(status_code=404, detail="Поток не найден")

    keitaro_service.delete_stream(stream.keitaro_id)
    db.delete(stream)
    db.commit()
    return {"status": "deleted", "id": stream_id}
