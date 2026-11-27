import json
from unittest.mock import patch
from cache import get_cache, set_cache, delete_cache


def test_get_cache_hit():
    with patch("cache.redis_client") as mock_redis:
        mock_redis.get.return_value = json.dumps({"test": "value"})
        result = get_cache("my_key")
        mock_redis.get.assert_called_once_with("my_key")
        assert result == {"test": "value"}


def test_get_cache_miss():
    with patch("cache.redis_client") as mock_redis:
        mock_redis.get.return_value = None
        result = get_cache("missing_key")
        mock_redis.get.assert_called_once_with("missing_key")
        assert result is None


def test_set_cache_default_expire():
    with patch("cache.redis_client") as mock_redis:
        set_cache("my_key", {"data": 123})
        mock_redis.set.assert_called_once_with(
            "my_key",
            json.dumps({"data": 123}),
            ex=60
        )


def test_set_cache_custom_expire():
    with patch("cache.redis_client") as mock_redis:
        set_cache("my_key", "simple_string", expire_seconds=120)
        mock_redis.set.assert_called_once_with(
            "my_key",
            json.dumps("simple_string"),
            ex=120
        )


def test_delete_cache():
    with patch("cache.redis_client") as mock_redis:
        delete_cache("my_key")
        mock_redis.delete.assert_called_once_with("my_key")
