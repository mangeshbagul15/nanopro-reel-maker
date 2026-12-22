"""Tests for cooperative Stop Render cancellation."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.render_control import (
    RenderCancelled,
    cancel_job,
    clear_job_cancel,
    raise_if_cancelled,
    register_job_cancel,
    set_current_cancel,
)
from core.renderer import _run_ffmpeg
from webstudio.pipeline import render_reel


def test_job_cancel_lifecycle():
    ev = register_job_cancel("job-abc")
    assert not ev.is_set()
    assert cancel_job("job-abc") is True
    assert ev.is_set()
    try:
        raise_if_cancelled(ev)
        raise AssertionError("Expected RenderCancelled")
    except RenderCancelled:
        pass
    clear_job_cancel("job-abc")
    assert cancel_job("job-abc") is False


def test_ffmpeg_runner_aborts_immediately_on_cancel():
    from core.config import FFMPEG_EXE

    ev = threading.Event()
    set_current_cancel(ev)
    try:
        def trigger():
            time.sleep(0.3)
            ev.set()

        threading.Thread(target=trigger, daemon=True).start()
        t0 = time.time()
        try:
            _run_ffmpeg(
                [FFMPEG_EXE, "-y", "-f", "lavfi", "-i", "color=c=black:s=320x320:d=60:r=30", "-c:v", "libx264", "-f", "null", "-"],
                progress_callback=lambda _a, _b: None,
                duration_sec=60.0,
            )
            raise AssertionError("Expected RenderCancelled")
        except RenderCancelled:
            assert (time.time() - t0) < 4.0
    finally:
        set_current_cancel(None)


def test_pipeline_render_reel_respects_cancel_event():
    ev = threading.Event()
    ev.set()
    try:
        render_reel(lambda **_kw: None, {"scenes": [{"title": "S1"}]}, cancel_event=ev)
        raise AssertionError("Expected RenderCancelled")
    except RenderCancelled:
        pass
