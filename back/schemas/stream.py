from pydantic import BaseModel, ConfigDict, Field


class StreamCreate(BaseModel):
    name: str = Field(..., min_length=1)
    offer_id: int = Field(..., description="ID стартового оффера")


class StreamOfferItem(BaseModel):
    offer_id: int
    share: int
    is_active: bool = True
    is_pinned: bool = False


class StreamOfferOut(StreamOfferItem):
    model_config = ConfigDict(from_attributes=True)
    id: int


class StreamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    keitaro_id: int
    campaign_id: int
    name: str
    position: int
    offers: list[StreamOfferOut] = []


class StreamOffersSyncRequest(BaseModel):
    offers: list[StreamOfferItem]
