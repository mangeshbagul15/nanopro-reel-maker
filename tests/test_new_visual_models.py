from pathlib import Path

from PIL import Image

from core.new_models import render_network_graph, render_pie_donut_chart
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
    assert pie.size == size and pie.mode == "RGB"
    assert graph.size == size and graph.mode == "RGB"


def test_topic_canvas_dispatches_new_models_without_fallback():
    for mode, extra in (
        ("pie_donut_chart", {"data": [{"label": "A", "value": 60}, {"label": "B", "value": 40}]}),
        ("network_graph", {"nodes": [{"id": "a", "label": "API", "hub": True}, {"id": "b", "label": "DB"}], "edges": [["a", "b"]]}),
    ):
        frame = _topic_canvas(_scene(mode, **extra), 0.6, 1, 1, 360, 640)
        assert isinstance(frame, Image.Image)
        assert frame.size == (360, 640)
        assert frame.mode in {"RGB", "RGBA"}


def test_streamlit_dropdown_contains_new_models_and_labels():
    source = (Path(__file__).resolve().parents[1] / "studio_v24.py").read_text(encoding="utf-8")
    assert '"pie_donut_chart"' in source
    assert '"network_graph"' in source
    assert '"Pie / Donut Chart"' in source
    assert '"Network Graph"' in source


def test_ai_director_source_contains_new_modes_in_schema_and_pool():
    source = (Path(__file__).resolve().parents[1] / "core" / "new_nanopro_flow.py").read_text(encoding="utf-8")
    assert '"pie_donut_chart"' in source
    assert '"network_graph"' in source
    assert "is_pie_donut" in source
    assert "is_network_graph" in source
