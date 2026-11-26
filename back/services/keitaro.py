# example to use:
# keitaro_service.get_offers()  -> list[dict]
# keitaro_service.clear_cache()

import os
import json
import time
import logging
from typing import Any
import httpx
import redis
from fastapi import HTTPException

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 2 * 60 * 60               # 2 часа
STALE_STORAGE_TTL_SECONDS = 7 * 24 * 60 * 60  # 7 дней резервного хранения


class KeitaroService:
    def __init__(self):
        self.base_url = os.getenv("KEITARO_API_URL", "").rstrip("/")
        self.api_key = os.getenv("KEITARO_API_KEY", "")
        self.redis = redis.from_url(
            os.getenv("REDIS_URL", "redis://redis:6379/0"),
            decode_responses=True,
        )

    # --- 1. Работа с Redis ---

    def _get_cached_payload(self, cache_key: str) -> dict[str, Any] | None:
        raw = self.redis.get(cache_key)
        return json.loads(raw) if raw else None

    def _save_to_cache(self, cache_key: str, data: list[dict[str, Any]]) -> None:
        payload = {
            "expires_at": time.time() + CACHE_TTL_SECONDS,
            "data": data,
        }
        self.redis.set(cache_key, json.dumps(payload), ex=STALE_STORAGE_TTL_SECONDS)

    # --- 2. HTTP-запрос в Keitaro ---

    def _request_keitaro(
        self, endpoint: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        url = f"{self.base_url}{endpoint}"
        headers = {"Api-Key": self.api_key, "Accept": "application/json"}

        with httpx.Client(timeout=15.0) as client:
            response = client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

        if not isinstance(data, list):
            raise ValueError(f"Expected list from {endpoint}, got {type(data).__name__}")

        return data

    # --- 3. Главный оркестратор (кэш + обновление + fallback) ---

    def _fetch_list_with_cache(
        self, cache_key: str, endpoint: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        cached = self._get_cached_payload(cache_key)

        # Если кэш свежий — отдаём сразу
        if cached and time.time() < cached["expires_at"]:
            return cached["data"]

        # Иначе пробуем обновить из Keitaro
        try:
            fresh_data = self._request_keitaro(endpoint, params)
            self._save_to_cache(cache_key, fresh_data)
            return fresh_data
        except (httpx.HTTPError, ValueError) as exc:
            if cached is not None:
                logger.warning("Keitaro error on %s (%s). Serving stale cache.", endpoint, exc)
                return cached["data"]

            logger.error("Keitaro error on %s and no cache available: %s", endpoint, exc)
            raise HTTPException(
                status_code=502,
                detail="Внешний сервис Keitaro временно недоступен, кэш отсутствует.",
            ) from exc

    # --- Публичные методы ---

    def get_offers(self) -> list[dict[str, Any]]:
        return self._fetch_list_with_cache("keitaro:offers:all", "/offers")

    def get_offer(self, offer_id: int) -> dict[str, Any]:
        for offer in self.get_offers():
            if offer.get("id") == offer_id:
                return offer
        raise HTTPException(status_code=404, detail=f"Оффер {offer_id} не найден")

    def get_campaign_groups(self) -> list[dict[str, Any]]:
        return self._fetch_list_with_cache(
            "keitaro:groups:campaigns", "/groups", params={"type": "campaigns"}
        )

    def get_domains(self) -> list[dict[str, Any]]:
        return self._fetch_list_with_cache("keitaro:domains:all", "/domains")

    def get_traffic_sources(self) -> list[dict[str, Any]]:
        return self._fetch_list_with_cache("keitaro:traffic_sources:all", "/traffic_sources")

    def clear_cache(self) -> None:
        keys = self.redis.keys("keitaro:*")
        if keys:
            self.redis.delete(*keys)


keitaro_service = KeitaroService()
