"""Thread-safe per-(provider, model) circuit breaker for AI Director LLM calls.

Prevents NanoPro from repeatedly hammering quota-exhausted (429), unbilled (400),
removed (404), or timed-out (504) models on every scene and retry.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Dict, List

_LOCK = threading.Lock()
_COOLDOWNS: Dict[str, Dict[str, Any]] = {}


def _key(provider: str, model: str) -> str:
    return f"{str(provider or '').strip().lower()}:{str(model or '').strip()}"


def is_model_available(provider: str, model: str) -> bool:
    """Return False while ``(provider, model)`` is in cooldown."""
    k = _key(provider, model)
    now = time.time()
    with _LOCK:
        entry = _COOLDOWNS.get(k)
        if not entry:
            return True
        if entry.get("status") == "healthy":
            return True
        if now >= float(entry.get("until") or 0.0):
            _COOLDOWNS.pop(k, None)
            return True
        return False


def mark_model_success(provider: str, model: str) -> None:
    k = _key(provider, model)
    with _LOCK:
        _COOLDOWNS[k] = {
            "provider": provider,
            "model": model,
            "status": "healthy",
            "until": 0.0,
            "reason": "",
            "updated_at": time.time(),
        }


def mark_model_failure(
    provider: str,
    model: str,
    reason: str = "",
    *,
    status_code: int = 0,
) -> int:
    """Place ``(provider, model)`` into cooldown and return cooldown seconds."""
    low = str(reason or "").lower()
    if status_code in (400, 401, 403, 404) or any(
        tok in low for tok in ("credit balance", "invalid_api_key", "unauthorized", "unavailable for free", "http_400", "http_401", "http_403", "http_404")
    ):
        secs = 1800  # 30 min (billing / invalid key / dead model)
        st = "blocked"
    elif status_code == 429 or any(
        tok in low for tok in ("429", "resource_exhausted", "rate limit", "rate_limited", "quota", "tokens per day", "tpd")
    ):
        secs = 600  # 10 min (quota / rate limit)
        st = "rate_limited"
    elif status_code in (504, 408) or any(tok in low for tok in ("504", "deadline", "timeout", "timed out")):
        secs = 120  # 2 min (transient timeout)
        st = "timeout"
    else:
        secs = 45  # short backoff on transient errors
        st = "error"

    k = _key(provider, model)
    now = time.time()
    with _LOCK:
        _COOLDOWNS[k] = {
            "provider": provider,
            "model": model,
            "status": st,
            "until": now + secs,
            "reason": str(reason or "")[:180],
            "updated_at": now,
        }
    return secs


def get_provider_health_snapshot() -> List[Dict[str, Any]]:
    now = time.time()
    rows: List[Dict[str, Any]] = []
    with _LOCK:
        for _, e in _COOLDOWNS.items():
            rem = max(0, int(round(float(e.get("until") or 0.0) - now)))
            rows.append({
                "provider": str(e.get("provider") or ""),
                "model": str(e.get("model") or ""),
                "status": "healthy" if rem == 0 else str(e.get("status") or "cooldown"),
                "cooldown_sec_left": rem,
                "reason": "" if rem == 0 else str(e.get("reason") or ""),
            })
    rows.sort(key=lambda r: (0 if r["status"] == "healthy" else 1, r["provider"], r["model"]))
    return rows


def reset_provider_health() -> None:
    with _LOCK:
        _COOLDOWNS.clear()
