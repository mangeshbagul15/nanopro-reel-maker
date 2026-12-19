from pathlib import Path

from PIL import Image

from core.new_models import (
    render_glowing_timeline_chart,
    render_isometric_3d_card,
    render_network_graph,
    render_pie_donut_chart,
)
from core.new_nanopro_renderer import _topic_canvas


def _scene(mode, **visual_data):
    return {
        "scene_id": 1,
        "duration": 2.0,
        "visual_data": {
            "title": "Visual Model Test",
            "subtitle": "Deterministic renderer output",
            "visual_mode": mode,
            **visual_data,
        },
    }


def test_new_model_renderers_return_full_size_rgb_frames():
    size = (360, 640)
    pie = render_pie_donut_chart(_scene("pie_donut_chart", data=[{"label": "A", "value": 70}, {"label": "B", "value": 30}]), 18, 30, size)
    graph = render_network_graph(_scene("network_graph", nodes=[{"id": "a", "label": "API", "hub": True}, {"id": "b", "label": "DB"}], edges=[["a", "b"]]), 18, 30, size)
    iso = render_isometric_3d_card(_scene("isometric_3d_card", blocks=["Source", "Transform", "Ship"]), 18, 30, size)
    timeline = render_glowing_timeline_chart(_scene("glowing_timeline_chart", events=[{"label": "Plan", "value": 20}, {"label": "Ship", "value": 90}]), 18, 30, size)
    assert pie.size == size and pie.mode == "RGB"
    assert graph.size == size and graph.mode == "RGB"
    assert iso.size == size and iso.mode == "RGB"
    assert timeline.size == size and timeline.mode == "RGB"


def test_topic_canvas_dispatches_new_models_without_fallback():
    for mode, extra in (
        ("pie_donut_chart", {"data": [{"label": "A", "value": 60}, {"label": "B", "value": 40}]}),
        ("network_graph", {"nodes": [{"id": "a", "label": "API", "hub": True}, {"id": "b", "label": "DB"}], "edges": [["a", "b"]]}),
        ("isometric_3d_card", {"blocks": ["Source", "Transform", "Ship"]}),
        ("glowing_timeline_chart", {"events": [{"label": "Plan", "value": 20}, {"label": "Ship", "value": 90}]}),
    ):
        frame = _topic_canvas(_scene(mode, **extra), 0.6, 1, 1, 360, 640)
        assert isinstance(frame, Image.Image)
        assert frame.size == (360, 640)
        assert frame.mode in {"RGB", "RGBA"}


def test_six_advanced_models_dispatch_without_fallback():
    extras = {
        "terminal_typing": {"lines": ["$ deploy", "OK"]},
        "git_branch_flow": {"branches": [{"label": "main"}, {"label": "feature"}]},
        "data_pipeline_3d": {"stages": ["SOURCE", "PROCESS", "WAREHOUSE"]},
        "heatmap_grid": {"matrix": [[1, 5, 9], [2, 7, 4]]},
        "database_schema_3d": {"tables": [{"name": "USERS", "fields": ["id"]}, {"name": "ORDERS", "fields": ["user_id"]}]},
        "security_lock_matrix": {"rows": [{"label": "Admin", "read": True, "write": True, "pii": True}]},
    }
    for mode, extra in extras.items():
        frame = _topic_canvas(_scene(mode, **extra), 0.8, 1, 1, 360, 640)
        assert isinstance(frame, Image.Image)
        assert frame.size == (360, 640)
        assert frame.mode in {"RGB", "RGBA"}


def test_eight_3d_models_dispatch_without_fallback():
    extras = {
        "3d_pipeline_flow": {"stages": ["INGEST", "PROCESS", "SERVE"]},
        "3d_database_explorer": {"tables": [{"name": "USERS", "fields": ["id"]}]},
        "isometric_3d_architecture": {"layers": ["CLIENT", "API", "DATA"]},
        "holographic_terminal": {"lines": ["> deploy", "STATUS: ONLINE"]},
        "3d_security_command_center": {"alerts": ["THREAT", "IAM"]},
        "orbiting_3d_system": {"nodes": ["API", "AI", "DB"]},
        "3d_git_universe": {"branches": [{"label": "main"}, {"label": "feature"}]},
        "split_screen_3d_compare": {"left_title": "OLD", "right_title": "NEW"},
    }
    for mode, extra in extras.items():
        frame = _topic_canvas(_scene(mode, **extra), 0.8, 1, 1, 360, 640)
        assert isinstance(frame, Image.Image)
        assert frame.size == (360, 640)
        assert frame.mode in {"RGB", "RGBA"}


def test_3d_pipeline_flow_accepts_camera_and_lighting_controls():
    from core.new_models import render_3d_pipeline_flow

    scene = _scene(
        "3d_pipeline_flow",
        stages=["INGEST", "PROCESS", "SERVE"],
        camera_angle=32,
        lighting_intensity=1.6,
        lighting_angle=210,
    )
    frame = render_3d_pipeline_flow(scene, 18, 30, (360, 640))
    assert frame.size == (360, 640)
    assert frame.mode == "RGB"


def test_streamlit_dropdown_contains_new_models_and_labels():
    from core.visual_model_catalog import TIMELINE_VISUAL_MODEL_LABELS, TIMELINE_VISUAL_MODELS

    for mode in ("pie_donut_chart", "network_graph", "isometric_3d_card", "glowing_timeline_chart",
                 "terminal_typing", "git_branch_flow", "data_pipeline_3d", "heatmap_grid",
                 "database_schema_3d", "security_lock_matrix", "3d_pipeline_flow",
                 "3d_database_explorer", "isometric_3d_architecture", "holographic_terminal",
                 "3d_security_command_center", "orbiting_3d_system", "3d_git_universe",
                 "split_screen_3d_compare", "realtime_backpressure_river",
                 "incident_timeline_reconstruction", "privacy_redaction_pipeline",
                 "model_evaluation_rubric"):
        assert mode in TIMELINE_VISUAL_MODELS
        assert TIMELINE_VISUAL_MODEL_LABELS.get(mode)


def test_ai_director_source_contains_new_modes_in_schema_and_pool():
    source = (Path(__file__).resolve().parents[1] / "core" / "new_nanopro_flow.py").read_text(encoding="utf-8")
    assert '"pie_donut_chart"' in source
    assert '"network_graph"' in source
    assert "is_pie_donut" in source
    assert "is_network_graph" in source
    assert "is_isometric_3d" in source
    assert "is_glowing_timeline" in source
    for flag in ("is_terminal_typing", "is_git_branch_flow", "is_data_pipeline_3d", "is_heatmap_grid", "is_database_schema_3d", "is_security_lock_matrix", "is_3d_pipeline_flow", "is_3d_database_explorer", "is_isometric_3d_architecture", "is_holographic_terminal", "is_3d_security_command_center", "is_orbiting_3d_system", "is_3d_git_universe", "is_split_screen_3d_compare"):
        assert flag in source
