"""Thread-safe AI Prompt & Payload Inspector log for NanoPro Studio.

Records the exact outgoing prompts, settings context, provider/model chosen,
latency, status, and raw response returned by Gemini / Groq / Claude /
OpenRouter / Mistral so creators can audit what NanoPro actually sends to AI.
Never logs API keys or secrets.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Mapping, Optional

_LOCK = threading.Lock()
_TLS = threading.local()
_MAX_ENTRIES = 250
_LOG: Deque[Dict[str, Any]] = deque(maxlen=_MAX_ENTRIES)
_LOG_FILE = Path(__file__).resolve().parent.parent / "output" / "ai_prompt_log.json"


def _scrub_secrets(text: str) -> str:
    txt = str(text or "")
    # Defensive scrub in case a provider error message echoes part of a key.
    for prefix in ("sk-ant-", "sk-or-v1-", "sk-eden-", "gsk_", "mstrl_", "AQ."):
        if prefix in txt:
            import re
            txt = re.sub(re.escape(prefix) + r"[A-Za-z0-9_\-]{8,}", prefix + "***REDACTED***", txt)
    return txt


def set_prompt_stage(stage: str, meta: Optional[Mapping[str, Any]] = None) -> None:
    """Attach a thread-local stage label for the next LLM call(s) on this thread."""
    _TLS.stage = str(stage or "ai_json_call").strip()
    _TLS.meta = dict(meta or {})


def get_prompt_stage() -> str:
    return str(getattr(_TLS, "stage", "") or "ai_json_call")


def get_prompt_meta() -> Dict[str, Any]:
    val = getattr(_TLS, "meta", None)
    return dict(val) if isinstance(val, Mapping) else {}


def clear_prompt_stage() -> None:
    _TLS.stage = ""
    _TLS.meta = {}


def record_ai_prompt(
    *,
    stage: str = "",
    provider: str = "",
    model: str = "",
    prompt: str = "",
    response: str = "",
    status: str = "ok",
    latency_ms: int = 0,
    error: str = "",
    meta: Optional[Mapping[str, Any]] = None,
    persist: bool = True,
) -> Dict[str, Any]:
    eff_stage = str(stage or get_prompt_stage() or "ai_json_call").strip()
    eff_meta = dict(get_prompt_meta())
    if isinstance(meta, Mapping):
        eff_meta.update(meta)
    p_clean = _scrub_secrets(prompt)
    r_clean = _scrub_secrets(response)
    entry: Dict[str, Any] = {
        "id": int(time.time() * 1000) % 10_000_000_000,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "stage": eff_stage,
        "provider": str(provider or "unknown"),
        "model": str(model or ""),
        "status": str(status or "ok"),
        "latency_ms": max(0, int(latency_ms or 0)),
        "prompt_chars": len(p_clean),
        "response_chars": len(r_clean),
        "prompt": p_clean[:24000],
        "response": r_clean[:24000],
        "error": _scrub_secrets(error)[:400],
        "meta": eff_meta,
    }
    with _LOCK:
        _LOG.appendleft(entry)
        if persist:
            _persist_locked()
    return entry


def _persist_locked() -> None:
    try:
        _LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = list(_LOG)[:60]
        _LOG_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def get_ai_prompt_log(limit: int = 60, stage_filter: str = "") -> List[Dict[str, Any]]:
    with _LOCK:
        items = list(_LOG)
        if not items and _LOG_FILE.is_file():
            try:
                loaded = json.loads(_LOG_FILE.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    for row in reversed(loaded[:_MAX_ENTRIES]):
                        if isinstance(row, dict):
                            _LOG.appendleft(row)
                    items = list(_LOG)
            except Exception:
                items = []
    flt = str(stage_filter or "").strip().lower()
    if flt and flt != "all":
        items = [x for x in items if flt in str(x.get("stage") or "").lower()]
    return items[: max(1, int(limit or 60))]


def clear_ai_prompt_log() -> None:
    with _LOCK:
        _LOG.clear()
        try:
            if _LOG_FILE.is_file():
                _LOG_FILE.unlink()
        except Exception:
            pass
