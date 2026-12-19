"""Universal 3D Clay Squad Pipeline regression tests."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from core.clay_squad_pipeline import (
    MODEL_ID,
    audio_normalization_filter,
    map_roles,
    render_resumable_job,
    safe_label,
)
from core.model_registry import VISUAL_MODEL_RENDERERS
from core.visual_model_catalog import TIMELINE_VISUAL_MODELS, VISUAL_MODEL_IDS


SCENARIOS = [
    {
        "topic": "SQL window ties",
        "domain": "analytics",
        "scenes": [
            {"title": "Read partitions", "narration": "Slice rows by account and date."},
            {"title": "Rank ties", "narration": "Compare duplicate values and rank them."},
            {"title": "Validate result", "narration": "Check schema and SLA before delivery."},
            {"title": "Commit summary", "narration": "Emit the warehouse summary."},
        ],
    },
    {
        "topic": "BFSI EOD recon",
        "domain": "finance",
        "scenes": [
            {"title": "Ingest ledger", "narration": "Partition the daily source inputs."},
            {"title": "Deduplicate trades", "narration": "Filter and compare duplicate records."},
            {"title": "Audit controls", "narration": "Validate PII, schema and reconciliation SLA."},
            {"title": "Vault output", "narration": "Commit the reconciled result to the sink."},
        ],
    },
    {
        "topic": "RAG reranking",
        "domain": "retrieval",
        "scenes": [
            {"title": "Chunk context", "narration": "Slice the source into retrieval chunks."},
            {"title": "Rerank candidates", "narration": "Compare and rank the retrieved passages."},
            {"title": "Guard citations", "narration": "Validate citations and retry missing evidence."},
            {"title": "Deliver answer", "narration": "Emit a grounded answer summary."},
        ],
    },
]


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[x["topic"] for x in SCENARIOS])
def test_universal_scenario_has_role_and_layout_diversity(scenario):
    mapped = map_roles(scenario["scenes"])
    assert len(mapped) == len(scenario["scenes"])
    assert all(item["scene_role"] and item["cooldown_group"] for item in mapped)
    assert all(a["layout"] != b["layout"] for a, b in zip(mapped, mapped[1:]))
    assert all(a["scene_role"] != b["scene_role"] for a, b in zip(mapped, mapped[1:]))
    for item in mapped:
        assert safe_label(item["title"], 54)
        assert safe_label(item["narration"], 120)
        assert len(safe_label(item["narration"], 120)) <= 120


def test_model_is_canonical_and_registry_wired():
    assert MODEL_ID in VISUAL_MODEL_IDS
    assert MODEL_ID in TIMELINE_VISUAL_MODELS
    assert MODEL_ID in VISUAL_MODEL_RENDERERS


def test_resume_support_and_nonzero_mp4_output(tmp_path: Path):
    job_dir = render_resumable_job("universal-test", SCENARIOS[0]["scenes"], tmp_path, size=(270, 480))
    done_flags = sorted(job_dir.glob("scene_*/done.flag"))
    assert len(done_flags) == 4
    first_frame = job_dir / "scene_01" / "frame_0000.png"
    before = first_frame.stat().st_mtime_ns
    resumed = render_resumable_job("universal-test", SCENARIOS[0]["scenes"], tmp_path, size=(270, 480))
    assert resumed == job_dir
    assert first_frame.stat().st_mtime_ns == before
    assert (job_dir / "status.json").read_text(encoding="utf-8").find('"state": "complete"') >= 0

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.fail("ffmpeg is required to verify non-zero MP4 output")
    sequence_dir = tmp_path / "sequence"
    sequence_dir.mkdir()
    for index, frame_path in enumerate(sorted(job_dir.glob("scene_*/frame_0000.png"))):
        (sequence_dir / f"frame_{index:04d}.png").write_bytes(frame_path.read_bytes())
    mp4 = tmp_path / "clay-squad.mp4"
    result = subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-framerate", "1", "-i", str(sequence_dir / "frame_%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mp4)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert mp4.exists() and mp4.stat().st_size > 0


def test_audio_normalization_flags_quiet_inputs_and_targets_reels():
    filt, diagnostic = audio_normalization_filter(-21.0)
    assert diagnostic == "low_input_flag"
    assert "dynaudnorm" in filt and "loudnorm=I=-14" in filt
