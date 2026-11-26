from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
from models.campaign import Campaign
from models.stream import Stream
from schemas.campaign import CampaignCreate, CampaignOut, CampaignUpdate
from services.keitaro import keitaro_service
from routers.streams import sync_streams

router = APIRouter(tags=["Campaigns"])


@router.get("/references")
def get_references():
    return {
        "groups": keitaro_service.get_campaign_groups(),
        "traffic_sources": keitaro_service.get_traffic_sources(),
        "domains": keitaro_service.get_domains(),
        "offers": keitaro_service.get_offers(),
    }


@router.get("/campaigns", response_model=list[CampaignOut])
def list_campaigns(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return (
        db.query(Campaign)
        .order_by(Campaign.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.post("/campaigns", response_model=CampaignOut)
def create_campaign(campaign_in: CampaignCreate, db: Session = Depends(get_db)):
    kt_payload = campaign_in.model_dump(exclude={"countries", "offer_id"}, exclude_none=True)

    # 1. Создаём в Keitaro: кампанию, редирект-поток и поток с оффером
    kt_camp = keitaro_service.create_campaign(kt_payload)
    redirect_name = f"Redirect ({', '.join(campaign_in.countries)})"
    keitaro_service.create_redirect_stream(kt_camp["id"], redirect_name, campaign_in.countries)
    keitaro_service.create_stream(kt_camp["id"], f"{campaign_in.name} - Main", campaign_in.offer_id)

    # 2. Подтягиваем свежие данные (кампанию + оба потока) из Keitaro в нашу БД
    sync_campaigns_from_keitaro(db)
    db_camp = db.query(Campaign).filter(Campaign.keitaro_id == kt_camp["id"]).first()
    if db_camp:
        sync_streams(db_camp.id, db)

    return db_camp


@router.get("/campaigns/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Кампания не найдена в локальной БД")
    return camp


@router.put("/campaigns/{campaign_id}", response_model=CampaignOut)
def update_campaign(campaign_id: int, campaign_in: CampaignUpdate, db: Session = Depends(get_db)):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Кампания не найдена в локальной БД")

    payload = campaign_in.model_dump(exclude_unset=True)

    # 1. Обновляем в Keitaro
    kt_data = keitaro_service.update_campaign(camp.keitaro_id, payload)

    # 2. Обновляем присланные поля у себя в БД
    for field, value in payload.items():
        setattr(camp, field, kt_data.get(field, value))

    db.commit()
    db.refresh(camp)
    return camp


@router.delete("/campaigns/{campaign_id}")
def delete_campaign(campaign_id: int, db: Session = Depends(get_db)):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Кампания не найдена в локальной БД")

    # 1. Удаляем в Keitaro
    keitaro_service.delete_campaign(camp.keitaro_id)

    # 2. Удаляем у себя в БД
    db.delete(camp)
    db.commit()
    return {"status": "deleted", "id": campaign_id}


@router.post("/campaigns/{campaign_id}/enable", response_model=CampaignOut)
def enable_campaign(campaign_id: int, db: Session = Depends(get_db)):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    keitaro_service.enable_campaign(camp.keitaro_id)
    camp.state = "active"
    db.commit()
    db.refresh(camp)
    return camp


@router.post("/campaigns/{campaign_id}/disable", response_model=CampaignOut)
def disable_campaign(campaign_id: int, db: Session = Depends(get_db)):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    keitaro_service.disable_campaign(camp.keitaro_id)
    camp.state = "disabled"
    db.commit()
    db.refresh(camp)
    return camp


@router.post("/campaigns/sync")
def sync_campaigns_from_keitaro(db: Session = Depends(get_db)):
    """Подтягивает существующие кампании из Keitaro в локальную БД"""
    kt_campaigns = keitaro_service.get_campaigns(offset=0, limit=500)
    synced_count = 0

    for item in kt_campaigns:
        existing = db.query(Campaign).filter(Campaign.keitaro_id == item["id"]).first()
        if existing:
            existing.name = item.get("name", existing.name)
            existing.alias = item.get("alias", existing.alias)
            existing.state = item.get("state", existing.state)
            existing.group_id = item.get("group_id")
            existing.traffic_source_id = item.get("traffic_source_id")
            existing.domain_id = item.get("domain_id")
        else:
            db.add(
                Campaign(
                    keitaro_id=item["id"],
                    name=item.get("name", f"Campaign #{item['id']}"),
                    alias=item.get("alias"),
                    state=item.get("state", "active"),
                    group_id=item.get("group_id"),
                    traffic_source_id=item.get("traffic_source_id"),
                    domain_id=item.get("domain_id"),
                )
            )
        synced_count += 1

    db.commit()
    return {"status": "ok", "synced": synced_count}
