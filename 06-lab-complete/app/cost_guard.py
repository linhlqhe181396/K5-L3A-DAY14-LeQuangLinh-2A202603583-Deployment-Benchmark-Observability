from datetime import datetime, timezone
from fastapi import HTTPException

from app.config import settings
from app.redis_client import redis_client

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _budget_key() -> str:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"cost_guard:daily:{day}"


def check_budget() -> None:
    raw = redis_client.get(_budget_key())
    spent = float(raw) if raw is not None else 0.0
    if spent >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Daily budget exceeded")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    cost = (
        (max(0, input_tokens) / 1000.0) * PRICE_INPUT_PER_1K
        + (max(0, output_tokens) / 1000.0) * PRICE_OUTPUT_PER_1K
    )
    cost = round(cost, 8)
    key = _budget_key()
    redis_client.incrbyfloat(key, cost)
    redis_client.expire(key, 48 * 3600)
    return cost