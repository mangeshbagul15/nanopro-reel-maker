from pathlib import Path
import json
import sys
from types import SimpleNamespace

from PIL import Image

from webstudio import pipeline


def test_scene_render_workers_respect_memory_caps():
    gib = 1024**3
    assert pipeline._scene_render_worker_count(9, cpu_count=8, memory_limit_bytes=1 * gib) == 1
    assert pipeline._scene_render_worker_count(9, cpu_count=8, memory_limit_bytes=3 * gib) == 2
    assert pipeline._scene_render_worker_count(9, cpu_count=8, memory_limit_bytes=8 * gib) == 3
    assert pipeline._scene_render_worker_count(1, cpu_count=8, memory_limit_bytes=8 * gib) == 1


def _scene():
    return {
        "scene_id": 1,
        "narration": "First we collect the events.",
        "duration": 3.2,
        "audio_duration_sec": 3.2,
        "start_time": 0.0,
        "end_time": 3.2,
        "beats": [{"text": "collect events", "start_sec": 0.0, "end_sec": 3.2}],
        "focus_coordinates": {"x": 0.5, "y": 0.5},
        "visual_data": {
            "layout": "data_flow",
            "title": "Collect",
            "subtitle": "Event source",
            "blocks": [{"label": "Events", "text": "Events"}],
            "nodes": [{"label": "Events"}],
        },
    }


def test_visual_qa_correction_changes_only_approved_fields_and_preserves_timing():
    original = [_scene()]
    report = {
        "status": "reviewed",
        "model": "gemini-test",
        "verdict": "corrected",
        "summary": "Move the focus away from the caption-safe area.",
        "corrections": [{
            "scene_num": 1,
            "title": "Collect events",
            "blocks": ["App events", "Audit trail"],
            "focus_coordinates": {"x": 0.65, "y": 0.42},
        }],
    }

    corrected, clean_report = pipeline._apply_visual_qa_corrections(original, report)

    assert corrected[0]["visual_data"]["title"] == "Collect events"
    assert [x["label"] for x in corrected[0]["visual_data"]["blocks"]] == ["App events", "Audit trail"]
    assert corrected[0]["focus_coordinates"] == {"x": 0.65, "y": 0.42}
    assert corrected[0]["narration"] == original[0]["narration"]
    assert corrected[0]["duration"] == original[0]["duration"]
    assert corrected[0]["start_time"] == original[0]["start_time"]
    assert corrected[0]["end_time"] == original[0]["end_time"]
    assert corrected[0]["beats"] == original[0]["beats"]
    assert original[0]["visual_data"]["title"] == "Collect"
    assert clean_report["corrections_applied"] == 1
    assert "corrections" not in clean_report


def test_invalid_correction_is_rejected_atomically():
    original = [_scene()]
    report = {
        "status": "reviewed", "verdict": "corrected", "summary": "bad edit",
        "corrections": [{"scene_num": 1, "title": "A changed title", "blocks": ["", "bad"]}],
    }

    corrected, clean_report = pipeline._apply_visual_qa_corrections(original, report)

    assert corrected[0]["visual_data"]["title"] == "Collect"
    assert corrected[0]["visual_data"]["blocks"] == original[0]["visual_data"]["blocks"]
    assert clean_report["corrections_applied"] == 0
    assert clean_report["corrections_rejected"] == ["scene_1_invalid_visual_edit"]


def test_qa_cannot_change_narration_or_timing_fields():
    original = [_scene()]
    report = {
        "status": "reviewed", "verdict": "corrected", "summary": "unsafe edit",
        "corrections": [{"scene_num": 1, "title": "Should not apply", "narration": "new line", "duration": 8}],
    }

    corrected, clean_report = pipeline._apply_visual_qa_corrections(original, report)

    assert corrected[0]["visual_data"]["title"] == "Collect"
    assert corrected[0]["narration"] == original[0]["narration"]
    assert corrected[0]["duration"] == original[0]["duration"]
    assert clean_report["corrections_rejected"] == ["unsupported_correction_fields"]


def test_preview_sheet_isolated_and_contains_a_tile_per_scene(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "OUTPUT_DIR", tmp_path)

    def fake_render(scene, scene_idx, total_scenes, **kwargs):
        out_dir = pipeline._scene_renderer.OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
        out_dir.mkdir(parents=True, exist_ok=True)
        image_path = out_dir / "frame_00000.jpg"
        Image.new("RGB", (1080, 1920), (scene_idx * 20, 40, 80)).save(image_path)
        return [image_path]

    monkeypatch.setattr(pipeline, "render_new_scene_frames", fake_render)
    original_renderer_dir = pipeline._scene_renderer.OUTPUT_DIR

    sheet_path = pipeline._build_visual_preview_sheet([_scene(), _scene()], [])

    assert sheet_path is not None and sheet_path.exists()
    with Image.open(sheet_path) as sheet:
        assert sheet.width == 600
        assert sheet.height == 578
    assert pipeline._scene_renderer.OUTPUT_DIR == original_renderer_dir
    assert not list(tmp_path.glob("scene_*_frames"))


def test_incomplete_preview_coverage_returns_no_sheet_and_cleans_temp_files(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "OUTPUT_DIR", tmp_path)

    def render_first_only(scene, scene_idx, total_scenes, **kwargs):
        if scene_idx == 2:
            raise RuntimeError("simulated frame error")
        out_dir = pipeline._scene_renderer.OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
        out_dir.mkdir(parents=True, exist_ok=True)
        image_path = out_dir / "frame_00000.jpg"
        Image.new("RGB", (100, 200), (20, 40, 60)).save(image_path)
        return [image_path]

    monkeypatch.setattr(pipeline, "render_new_scene_frames", render_first_only)
    original_renderer_dir = pipeline._scene_renderer.OUTPUT_DIR

    sheet_path = pipeline._build_visual_preview_sheet([_scene(), _scene()], [])

    assert sheet_path is None
    assert pipeline._scene_renderer.OUTPUT_DIR == original_renderer_dir
    assert list(tmp_path.iterdir()) == []


def test_groq_vision_fallback_receives_image_and_json_mode(tmp_path, monkeypatch):
    import core.config

    sheet = tmp_path / "sheet.jpg"
    sheet.write_bytes(b"jpeg bytes")
    calls = {}

    class FakeGroq:
        def __init__(self, **kwargs):
            calls["init"] = kwargs
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            calls["request"] = kwargs
            payload = {"verdict": "pass", "summary": "Matches the spoken beat.", "corrections": []}
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])

    monkeypatch.setattr(core.config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(core.config, "GROQ_API_KEY", "test-groq-key")
    monkeypatch.setitem(sys.modules, "groq", SimpleNamespace(Groq=FakeGroq))

    result = pipeline._visual_qa_response("Event pipeline", [_scene()], [], sheet)

    assert result["status"] == "reviewed"
    assert result["provider"] == "groq"
    assert result["model"] == "qwen/qwen3.8-27b"
    request = calls["request"]
    assert request["response_format"] == {"type": "json_object"}
    content = request["messages"][0]["content"]
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
