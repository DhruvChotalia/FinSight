"""
Saves results in Redis under a hash of everything that produced them, so a changed input
is a different entry and nothing goes stale. If Redis is missing or down, nothing is
cached and the service works as before.
"""

import hashlib
import json
import logging
import os

import redis.asyncio as redis
from redis.exceptions import RedisError

log = logging.getLogger(__name__)

TIMEOUT_SECONDS = 0.5   # a slow cache must not hold up an answer

_client: redis.Redis | None = None


def _get_client() -> redis.Redis | None:
    global _client
    url = os.getenv("REDIS_URL", "")
    if _client is None and url:
        _client = redis.from_url(url, socket_connect_timeout=TIMEOUT_SECONDS, socket_timeout=TIMEOUT_SECONDS)
    return _client


def make_key(kind: str, *inputs) -> str:
    return f"finsight:{kind}:{hashlib.sha256(json.dumps(inputs).encode()).hexdigest()}"


async def get(key: str):
    """The saved value, or None."""
    try:
        client = _get_client()
        saved = await client.get(key) if client is not None else None
        return json.loads(saved) if saved else None
    except (RedisError, OSError, ValueError) as e:
        log.warning("Cache read failed: %s", e)
        return None


async def put(key: str, value, seconds: int) -> None:
    try:
        client = _get_client()
        if client is not None:
            await client.set(key, json.dumps(value), ex=seconds)
    except (RedisError, OSError) as e:
        log.warning("Cache write failed: %s", e)


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
