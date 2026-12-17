import re
from pathlib import Path
from PIL import Image

import core.new_nanopro_renderer as renderer
import hero_card_plugins.plugin_renderer as bridge
from hero_card_plugins.plugin_registry import capability_catalog, director_capability_prompt, discover_adapters
from hero_card_plugins.plugin_renderer import _prepare_slots, registry, resolve_renderer_id
from core.new_nanopro_flow import _apply_plan_to_scenes


def test_registry_has_three_dynamic_cards_and_requested_topic_routes():
    config = registry()
    assert {
        "animated_beam_flow",
        "live_typing_terminal",
        "animated_sla_gauge",
    }.issubset(config["plugins"])
    assert {
        "dynamic_architecture_diagram",
        "comparison_matrix",
        "table_transformation",
        "spatial_depth_scene",
        "ambient_micro_motion",
    }.issubset(config["plugins"])
    for topic in (
        "Data Engineering CDC",
        "Data Analyst KPI",
        "Data Science metrics",
        "Cybersecurity architecture",
        "Software Engineering SQL",
        "AI/ML service score",
        "Cloud infrastructure",
        "System Design messaging",
        "Interview Prep query",
    ):
        assert resolve_renderer_id(topic=topic) in config["plugins"]
    assert resolve_renderer_id("dynamic_beam_graph") == "animated_beam_flow"
    assert resolve_renderer_id("unknown_card") is None


def test_templates_are_fixed_size_transparent_and_frame_deterministic():
    config = registry()
    for plugin_id, plugin in config["plugins"].items():
        html = (Path(__file__).resolve().parents[1] / "hero_card_plugins" / plugin["template"]).read_text(encoding="utf-8")
        assert "width:960px;height:820px" in html.replace(" ", "")
        assert "background:transparent" in html.replace(" ", "")
        assert "window.setData=" in html
        assert "window.setTheme=" in html
        assert "window.seekToFrame=" in html
        assert "setInterval(" not in html
        assert "@keyframes" not in html
        assert "https://" not in html
        assert plugin_id


def test_local_icons_are_inlined_and_unknown_keys_can_fall_back_to_monomer():
    payload = _prepare_slots(
        "animated_beam_flow",
        {"title": "Long title that overflows", "nodes": [{"id": "n1", "title": "Source", "icon_key": "database"}, {"id": "n2", "title": "No icon", "icon_key": "missing-icon"}], "edges": []},
    )
    assert payload["icons"]["database"].startswith("<svg")
    assert "missing-icon" not in payload["icons"]
    assert payload["nodes"][1]["icon_key"] == "missing-icon"


def test_adapter_manifests_are_auto_discovered_with_local_entries():
    adapters, errors = discover_adapters()
    assert errors == []
    assert len(adapters) >= 8
    assert all(Path(item["entry_path"]).is_file() for item in adapters)
    catalog = capability_catalog()
    assert all(item["license"] in {"MIT", "Apache-2.0", "ISC", "CC0-1.0", "BSD-3-Clause"} for item in catalog["adapters"])
    prompt = director_capability_prompt()
    assert "input_schema" in prompt and "animated_beam_flow" in prompt
    assert "table_transformation" in prompt and "dynamic_architecture_diagram" in prompt


def test_new_adapter_payloads_are_bounded_and_timestamp_aliases_are_supported():
    payload = _prepare_slots(
        "table_transformation",
        {
            "title": "x" * 400,
            "headers": list(range(30)),
            "rows": [["secret"]] * 40,
            "word_timestamps": [{"start": 10, "end": 20}],
            "animation_beats": [{"trigger_word_range": [0, 0], "target_element_id": "row-0"}],
        },
    )
    assert len(payload["headers"]) == 12
    assert len(payload["rows"]) == 24
    assert payload["word_timestamps"][0]["start"] == 10


def test_adapter_templates_have_no_network_or_clock_dependencies():
    adapters, _ = discover_adapters()
    for item in adapters:
        html = Path(item["entry_path"]).read_text(encoding="utf-8")
        assert "setInterval(" not in html and "requestAnimationFrame(" not in html
        assert "https://" not in html


def test_ai_director_can_select_only_discovered_plugin_with_required_slots():
    scenes = [{"visual_data": {"title": "CDC flow"}, "narration": "Events move downstream"}]
    _apply_plan_to_scenes(scenes, [{
        "title": "CDC Flow",
        "narration": "Events move downstream",
        "hero_card_plugin": {
            "renderer_id": "animated_beam_flow",
            "slots": {"nodes": [{"id": "src", "title": "Source"}], "edges": []},
        },
    }])
    assert scenes[0]["visual_data"]["plugin_renderer_id"] == "animated_beam_flow"
    assert scenes[0]["visual_data"]["plugin_slots"]["title"] == "CDC Flow"

    invalid = [{"visual_data": {}}]
    _apply_plan_to_scenes(invalid, [{"hero_card_plugin": {"renderer_id": "unregistered", "slots": {}}}])
    assert "plugin_renderer_id" not in invalid[0]["visual_data"]


def test_semantic_planner_repairs_missing_plugin_choices_per_scene():
    scenes = [
        {"visual_data": {}, "narration": "The API sends requests through the service architecture."},
        {"visual_data": {}, "narration": "Before versus after: the patched version removes the vulnerability."},
        {"visual_data": {}, "narration": "The SQL table masks the PII column before the join."},
    ]
    _apply_plan_to_scenes(scenes, [
        {"title": "Service architecture", "narration": scenes[0]["narration"], "blocks": ["API", "Service", "Database"]},
        {"title": "Before versus after", "narration": scenes[1]["narration"], "blocks": ["Vulnerable", "Patched", "Verified"]},
        {"title": "Masked SQL table", "narration": scenes[2]["narration"], "blocks": ["User ID", "Email", "Status"]},
    ])
    ids = [scene["visual_data"].get("plugin_renderer_id") for scene in scenes]
    assert ids == ["dynamic_architecture_diagram", "comparison_matrix", "table_transformation"]
    assert scenes[0]["visual_data"]["plugin_slots"]["edges"]
    assert scenes[1]["visual_data"]["plugin_slots"]["left"]["bullets"]
    assert scenes[2]["visual_data"]["plugin_slots"]["rows"]
    assert all(scene["visual_data"].get("visual_selection_reason") == "semantic_scene_planner" for scene in scenes)


def test_unseen_topic_uses_declared_scene_grammar_instead_of_topic_keywords():
    scenes = [{"visual_data": {}, "narration": "The glaze changes after the kiln reaches the target temperature."}]
    _apply_plan_to_scenes(scenes, [{
        "title": "Kiln transformation",
        "narration": scenes[0]["narration"],
        "scene_intent": "transformation",
        "visual_grammar": "comparison",
        "blocks": ["Raw glaze", "Heat", "Finished surface"],
    }])
    assert scenes[0]["visual_data"]["plugin_renderer_id"] == "comparison_matrix"
    assert scenes[0]["visual_data"]["scene_intent"] == "transformation"


def _plugin_scene():
    return {
        "visual_type": "topic_block",
        "duration": 3.0,
        "zoom_start": 1.0,
        "zoom_end": 1.0,
        "visual_data": {
            "plugin_renderer_id": "animated_beam_flow",
            "plugin_slots": {"title": "Plugin scene", "nodes": [], "edges": []},
            "layout": "pipeline",
            "palette": ["#070A12", "#111827", "#38BDF8", "#A855F7", "#22D3EE"],
            "icons": [],
        },
    }


def test_plugin_frame_is_composited_at_layer3_safe_zone(monkeypatch):
    monkeypatch.setattr(bridge, "render_plugin_frame", lambda *a, **kw: Image.new("RGBA", (960, 820), (220, 24, 36, 255)))
    renderer._static_scene_bg.cache_clear()
    result = renderer._topic_canvas(_plugin_scene(), 0.5, 1, 1, 1080, 1920).convert("RGB")
    assert result.size == (1080, 1920)
    assert result.getpixel((100, 500)) == (220, 24, 36)
    assert result.getpixel((20, 300)) != (220, 24, 36)


def test_plugin_error_falls_back_to_existing_card_path(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("test failure")

    monkeypatch.setattr(bridge, "render_plugin_frame", fail)
    renderer._static_scene_bg.cache_clear()
    result = renderer._topic_canvas(_plugin_scene(), 0.5, 1, 1, 360, 640)
    assert result.size == (360, 640)
