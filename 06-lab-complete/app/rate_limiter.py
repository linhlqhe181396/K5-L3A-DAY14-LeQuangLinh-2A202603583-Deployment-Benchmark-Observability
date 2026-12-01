import time
import uuid

from fastapi import HTTPException
from app.config import settings
from app.redis_client import redis_client

WINDOW_SECONDS = 60


def check_rate_limit(key: str) -> None:
    limit = max(1, settings.rate_limit_per_minute)
    now = time.time()
    cutoff = now - WINDOW_SECONDS
    redis_key = f"rate_limit:{key}"
    member = f"{now}:{uuid.uuid4().hex}"

    pipe = redis_client.pipeline()
    pipe.zremrangebyscore(redis_key, 0, cutoff)
    pipe.zcard(redis_key)
    _, count = pipe.execute()

    if int(count or 0) >= limit:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(WINDOW_SECONDS)},
        )

    pipe = redis_client.pipeline()
    pipe.zadd(redis_key, {member: now})
    pipe.expire(redis_key, WINDOW_SECONDS + 5)
    pipe.execute()