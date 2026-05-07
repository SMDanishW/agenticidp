from __future__ import annotations

import json
import os

import redis.asyncio as aioredis

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

_redis: aioredis.Redis | None = None


async def _get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis


async def publish_event(job_id: str, event: dict) -> None:
    client = await _get_redis()
    await client.publish(f"job:{job_id}", json.dumps(event))
