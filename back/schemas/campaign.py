from datetime import datetime
import re
from pydantic import BaseModel, ConfigDict, Field, field_validator


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=1)
    countries: list[str] = Field(..., min_length=1, description="Список ISO-кодов стран")
    offer_id: int = Field(..., description="ID стартового оффера")
    alias: str | None = None
    group_id: int | None = None
    traffic_source_id: int | None = None
    domain_id: int | None = None

    @field_validator("countries")
    @classmethod
    def validate_country_codes(cls, v: list[str]) -> list[str]:
        cleaned = []
        for code in v:
            c = code.strip().upper()
            if not re.fullmatch(r"[A-Z]{2}", c):
                raise ValueError(f"Некорректный код страны: '{code}'. Ожидается 2 латинские буквы (например, RU, MD).")
            cleaned.append(c)
        return cleaned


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
