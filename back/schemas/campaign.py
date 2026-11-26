from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=1)
    alias: str | None = None
    group_id: int | None = None
    traffic_source_id: int | None = None
    domain_id: int | None = None


class CampaignUpdate(BaseModel):
    name: str | None = None
    alias: str | None = None
    group_id: int | None = None
    traffic_source_id: int | None = None
    domain_id: int | None = None


class CampaignOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    keitaro_id: int
    name: str
    alias: str | None
    state: str
    group_id: int | None
    traffic_source_id: int | None
    domain_id: int | None
    created_at: datetime | None = None
