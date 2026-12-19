import sys

import pytest

from core.renderer import _run_ffmpeg


def test_non_progress_ffmpeg_process_has_an_overall_timeout():
    command = [sys.executable, "-c", "import time; time.sleep(3)"]
    with pytest.raises(TimeoutError, match="encode timeout"):
        _run_ffmpeg(command, stall_timeout_sec=0.1)


def test_progress_ffmpeg_without_output_is_terminated(tmp_path):
    stalled = tmp_path / "stalled-ffmpeg"
    stalled.write_text("#!/bin/sh\nsleep 4\n", encoding="utf-8")
    stalled.chmod(0o755)

    with pytest.raises(TimeoutError, match="no progress output"):
        _run_ffmpeg(
            [str(stalled)],
            progress_callback=lambda current, total: None,
            duration_sec=12,
            stall_timeout_sec=1,
        )
