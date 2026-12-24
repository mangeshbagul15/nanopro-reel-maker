"""Regression tests for AI Prompt Inspector, 2D/2.5D zero-3D isolation & Director Cut Apply."""
from __future__ import annotations

from pathlib import Path


def test_ai_prompt_log_captures_and_scrubs_secrets():
    from core.ai_prompt_log import (
        clear_ai_prompt_log,
        clear_prompt_stage,
        get_ai_prompt_log,
        record_ai_prompt,
        set_prompt_stage,
    )

    clear_ai_prompt_log()
    set_prompt_stage("director_cut_reauthor:S2[mermaid]", {"scene": 2})
    entry = record_ai_prompt(
        provider="gemini",
        model="gemini-3.1-flash-lite",
        prompt="Build flowchart with key gsk_ABCDEFGHIJKLMNOP1234",
        response='{"engines":{"mermaid":"ok"}}',
        status="ok",
        latency_ms=420,
        persist=False,
    )
    clear_prompt_stage()
    assert entry["stage"] == "director_cut_reauthor:S2[mermaid]"
    assert "ABCDEFGHIJKLMNOP" not in entry["prompt"]
    assert "***REDACTED***" in entry["prompt"]
    logs = get_ai_prompt_log(limit=10, stage_filter="director_cut_reauthor")
    assert len(logs) == 1 and logs[0]["provider"] == "gemini"
    clear_ai_prompt_log()


def test_blueprint_prompt_text_respects_visual_dimension():
    from core.new_nanopro_flow import build_blueprint_prompt_text

    p2d = build_blueprint_prompt_text("Apache Kafka Lag", 6, visual_dimension="2d")
    p25d = build_blueprint_prompt_text("Apache Kafka Lag", 6, visual_dimension="2.5d")
    p3d = build_blueprint_prompt_text("Apache Kafka Lag", 6, visual_dimension="3d")
    assert "2D FLAT MOTION GRAPHICS" in p2d and "ZERO 3D" in p2d
    assert "3d_microservices_mesh" not in p2d
    assert "2.5D KINETIC UI & GLASS" in p25d and "ZERO Blender 3D" in p25d
    assert "3d_microservices_mesh" not in p25d
    assert "3D HYBRID / BLENDER 5.3 EEVEE" in p3d
    assert "3d_microservices_mesh" in p3d


def test_auto_mix_routing_blocks_all_3d_in_2d_and_25d():
    from core.html25d_engines import apply_auto_mix_routing

    _3d_set = {"three", "babylon", "r3f", "zdog", "blender_py"}
    _shader_set = {"glsl", "webgpu", "regl"}
    for dim in ("2d", "2.5d"):
        scenes = [
            {
                "role": "hook" if i == 0 else ("summary" if i == 5 else "content"),
                "title": f"Kafka Stage {i+1}",
                "narration": f"Pipeline architecture consumer partition lag stage {i+1}",
                "use_blender_3d": True,
                "blender_py": "import bpy # stale",
                "visual_data": {"title": f"Kafka Stage {i+1}", "use_blender_3d": True, "blender_py": "stale", "active_engines": ["blender_py"]},
                "html_card_data": {"use_blender_3d": True, "blender_py": "stale", "active_engines": ["blender_py"]},
            }
            for i in range(6)
        ]
        res = apply_auto_mix_routing(
            scenes, "Apache Kafka Streaming",
            blender_available=True, blender_mode="heavy", visual_dimension=dim,
        )
        assert res["blender_scenes"] == 0, f"{dim} leaked Blender!"
        assert res["blender_mode"] == "off"
        for sc in scenes:
            act = set(sc["html_card_data"].get("active_engines") or [])
            assert not (act & _3d_set), f"{dim} leaked 3D engine: {act}"
            assert not sc.get("use_blender_3d") and not sc.get("blender_py")
            assert not sc["visual_data"].get("blender_py")
            assert not sc["html_card_data"].get("blender_py")
            if dim == "2d":
                assert not (act & _shader_set), f"2d leaked WebGL shader: {act}"


def test_apply_director_cut_edits_updates_fields_and_clears_cache(tmp_path: Path):
    from core.director_cut_sync import apply_director_cut_edits, scene_preview_signature

    pv_dir = tmp_path / "single_previews"
    pv_dir.mkdir()
    stale_s1 = pv_dir / "dir_scene_01_r0_111_mermaid.jpg"
    stale_s2 = pv_dir / "dir_scene_02_r0_111_hljs.jpg"
    stale_s1.write_bytes(b"old1")
    stale_s2.write_bytes(b"old2")

    scenes = [
        {
            "title": "Old Hook",
            "role": "hook",
            "director_cut_rev": 0,
            "visual_data": {
                "title": "Old Hook",
                "subtitle": "Old sub",
                "blocks": ["A", "B", "C"],
                "accent": "#38bdf8",
                "director_cut": "Old cut",
                "active_engines": ["mermaid"],
                "mermaid": "OLD_JS_CODE",
                "ai_authored_mermaid": True,
                "engine_source_mermaid": "ai",
            },
            "html_card_data": {
                "title": "Old Hook",
                "active_engines": ["mermaid"],
                "mermaid": "OLD_JS_CODE",
                "ai_authored_mermaid": True,
                "engine_source_mermaid": "ai",
            },
        },
        {
            "title": "Unchanged Code Scene",
            "role": "content",
            "director_cut_rev": 0,
            "visual_data": {
                "title": "Unchanged Code Scene",
                "subtitle": "SQL",
                "blocks": ["SELECT", "WHERE", "INDEX"],
                "code_line": "SELECT 1;",
                "accent": "#34d399",
                "director_cut": "Keep code",
                "active_engines": ["hljs"],
                "hljs": "KEEP_ME",
            },
            "html_card_data": {
                "title": "Unchanged Code Scene",
                "active_engines": ["hljs"],
                "hljs": "KEEP_ME",
            },
        },
    ]
    sig_before_s1 = scene_preview_signature(scenes[0], "2.5d")
    edited = """[D1 | 0.00-3.20s (3.2s) | HOOK | New Skew Hook]
COLOR PALETTE: #f97316 (primary) · #a855f7 (secondary) · #34d399 (highlight)
ENGINE & CAMERA: Blender 5.3 EEVEE (stack_hero / crane_drop)
ON-SCREEN ELEMENTS: Headline: 'New Skew Hook' | Subtitle: 'Hot partition alert' | Boxes: Producer, Partition 0, Lag Spike, Alert | Code: `lag > 50000`
TOPOLOGY & FX: hub_and_spoke | Motion: spring_pop_stagger | Transition: zoom_settle | Effect: spotlight_beam
DIRECTOR CUT: Show Partition 0 turning glowing orange
as Producer floods events into it.

[D2 | 3.20-6.40s (3.2s) | CONTENT | Unchanged Code Scene]
COLOR PALETTE: #34d399 (primary)
ENGINE & CAMERA: Advance Engine: HLJS (Playwright Chromium 1080×1920)
ON-SCREEN ELEMENTS: Headline: 'Unchanged Code Scene' | Subtitle: 'SQL' | Boxes: SELECT, WHERE, INDEX | Code: `SELECT 1;`
DIRECTOR CUT: Keep code"""

    res = apply_director_cut_edits(
        scenes, edited, visual_dimension="2.5d", blender_connected=True, preview_dir=pv_dir,
    )
    assert res["updated_indices"] == [0]
    assert res["blocked_3d_notes"]  # Blender must be blocked in 2.5D!
    s1 = scenes[0]
    assert s1["title"] == "New Skew Hook"
    assert s1["visual_data"]["subtitle"] == "Hot partition alert"
    assert s1["visual_data"]["blocks"] == ["Producer", "Partition 0", "Lag Spike", "Alert"]
    assert s1["visual_data"]["code_line"] == "lag > 50000"
    assert s1["visual_data"]["accent"] == "#f97316"
    assert "floods events" in s1["visual_data"]["director_cut"]
    assert s1["director_cut_rev"] == 1
    assert not s1.get("use_blender_3d")
    assert "mermaid" not in s1["html_card_data"]  # Stale JS code invalidated!
    assert not stale_s1.exists()  # Stale preview deleted!
    assert stale_s2.exists()  # Unchanged preview preserved!
    assert scenes[1]["html_card_data"]["hljs"] == "KEEP_ME"
    assert scene_preview_signature(s1, "2.5d") != sig_before_s1


def test_provider_health_circuit_breaker_cooldowns():
    from core.provider_health import (
        get_provider_health_snapshot,
        is_model_available,
        mark_model_failure,
        mark_model_success,
        reset_provider_health,
    )

    reset_provider_health()
    assert is_model_available("claude", "claude-3-7-sonnet-latest#1")
    s_400 = mark_model_failure("claude", "claude-3-7-sonnet-latest#1", "credit balance is too low", status_code=400)
    assert s_400 == 1800
    assert not is_model_available("claude", "claude-3-7-sonnet-latest#1")
    s_429 = mark_model_failure("groq", "openai/gpt-oss-120b", "429 TPD limit", status_code=429)
    assert s_429 == 600
    assert not is_model_available("groq", "openai/gpt-oss-120b")
    s_504 = mark_model_failure("gemini", "gemini-3.1-flash-lite", "504 DEADLINE_EXCEEDED", status_code=504)
    assert s_504 == 120
    assert not is_model_available("gemini", "gemini-3.1-flash-lite")
    mark_model_success("gemini", "gemini-3.1-flash-lite")
    assert is_model_available("gemini", "gemini-3.1-flash-lite")
    snap = get_provider_health_snapshot()
    assert len(snap) == 3
    reset_provider_health()
    assert is_model_available("claude", "claude-3-7-sonnet-latest#1")

