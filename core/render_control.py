"""Shared cooperative cancellation helpers for NanoPro background renders."""
from __future__ import annotations

import threading
from typing import Dict, Optional


class RenderCancelled(Exception):
    """Raised when the user clicks Stop Render to abort an in-flight render."""


_LOCK = threading.Lock()
_JOB_EVENTS: Dict[str, threading.Event] = {}
_LOCAL = threading.local()
_ACTIVE_GLOBAL: Optional[threading.Event] = None


def register_job_cancel(job_id: str, event: Optional[threading.Event] = None) -> threading.Event:
    ev = event or threading.Event()
    with _LOCK:
        _JOB_EVENTS[str(job_id)] = ev
    return ev


def cancel_job(job_id: str) -> bool:
    with _LOCK:
        ev = _JOB_EVENTS.get(str(job_id))
    if ev is not None:
        ev.set()
        return True
    return False


def clear_job_cancel(job_id: str) -> None:
    with _LOCK:
        _JOB_EVENTS.pop(str(job_id), None)


def set_current_cancel(event: Optional[threading.Event]) -> None:
    """Bind a cancel event for the current worker thread and global active render."""
    global _ACTIVE_GLOBAL
    _LOCAL.cancel_event = event
    with _LOCK:
        _ACTIVE_GLOBAL = event


def get_current_cancel() -> Optional[threading.Event]:
    ev = getattr(_LOCAL, "cancel_event", None)
    if ev is not None:
        return ev
    with _LOCK:
        return _ACTIVE_GLOBAL


def is_cancelled(event: Optional[threading.Event] = None) -> bool:
    ev = event or get_current_cancel()
    return bool(ev is not None and ev.is_set())


def raise_if_cancelled(event: Optional[threading.Event] = None, msg: str = "Render stopped by user.") -> None:
    if is_cancelled(event):
        raise RenderCancelled(msg)
