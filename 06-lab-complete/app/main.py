import json
import logging
import signal
import sys
import time
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.auth import verify_api_key
from app.config import settings
from app.cost_guard import check_budget, record_cost
from app.rate_limiter import check_rate_limit
from app.redis_client import redis_healthy
from utils.mock_llm import ask as llm_ask


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in ("path", "status", "duration_ms", "cost_usd", "event", "signal"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def _setup_logging() -> logging.Logger:
    log = logging.getLogger("agent")
    log.handlers.clear()
    log.setLevel(logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    log.addHandler(handler)
    log.propagate = False
    return log


logger = _setup_logging()

_prev_sigterm = signal.getsignal(signal.SIGTERM)


def _handle_sigterm(signum, frame):
    logger.info(
        "Received SIGTERM, shutting down gracefully",
        extra={"event": "sigterm", "signal": "SIGTERM"},
    )
    if callable(_prev_sigterm) and _prev_sigterm is not _handle_sigterm:
        _prev_sigterm(signum, frame)


signal.signal(signal.SIGTERM, _handle_sigterm)

app = FastAPI(title="Production AI Agent")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    if not redis_healthy():
        return JSONResponse(
            status_code=503,
            content={"status": "not ready", "redis": "disconnected"},
        )
    return {"status": "ready", "redis": "connected"}


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


@app.post("/ask")
def ask(payload: AskRequest, _api_key: str = Depends(verify_api_key)):
    started = time.perf_counter()
    check_rate_limit(_api_key)
    check_budget()

    result = llm_ask(payload.question)
    answer = result.get("answer", str(result)) if isinstance(result, dict) else str(result)

    in_tokens = _estimate_tokens(payload.question)
    out_tokens = _estimate_tokens(answer)
    cost_usd = record_cost(in_tokens, out_tokens)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)

    logger.info(
        "Answered /ask request",
        extra={
            "event": "ask",
            "path": "/ask",
            "status": 200,
            "duration_ms": duration_ms,
            "cost_usd": cost_usd,
        },
    )
    return {"question": payload.question, "answer": answer, "cost_usd": cost_usd}