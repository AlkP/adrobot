import os
import json
import redis

# Создаем единое подключение к Redis
redis_client = redis.from_url(
    os.getenv("REDIS_URL", "redis://redis:6379/0"),
    decode_responses=True
)

def get_cache(key: str):
    """Получить данные из кэша (автоматически парсит JSON)"""
    data = redis_client.get(key)
    return json.loads(data) if data else None

def set_cache(key: str, value, expire_seconds: int = 60):
    """Сохранить данные в кэш с временем жизни (по умолчанию 60 сек)"""
    redis_client.set(key, json.dumps(value), ex=expire_seconds)

def delete_cache(key: str):
    """Удалить ключ из кэша (инвалидация)"""
    redis_client.delete(key)
