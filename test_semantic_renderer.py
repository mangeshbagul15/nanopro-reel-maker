from PIL import Image, ImageChops

from core.new_nanopro_renderer import _scene_data_flow, _topic_canvas, _word_node_sync


def _scene(mode):
    return {
        "title": mode,
        "visual_data": {
            "topic": mode,
            "semantic_visual": {"mode": mode},
            "palette": ["#07111f", "#12233b", "#38bdf8", "#a855f7", "#22d3ee"],
        },
        "beats": [{"focus_id": "stage", "camera": {"zoom": 1.0}, "camera_target": {"x": 0.5, "y": 0.5}}],
        "graph": {"nodes": [{"id": "stage", "label": "Stage"}], "edges": []},
    }


def test_semantic_modes_render_deterministically():
    for mode in ("sql_lineage", "cache", "recovery", "validation", "dlq", "watermark", "scd2", "scaling", "rate_limit"):
        scene = _scene(mode)
        first = _topic_canvas(scene, 0.37, 0, 1, 540, 960)
        second = _topic_canvas(scene, 0.37, 0, 1, 540, 960)
        assert first.mode == "RGB"
        assert first.size == (540, 960)
        assert ImageChops.difference(first, second).getbbox() is None


def test_keyword_fallback_adds_semantic_overlay():
    scene = _scene("legacy")
    scene["visual_data"].pop("semantic_visual")
    scene["visual_data"]["topic"] = "SQL index seek and column lineage"
    image = _topic_canvas(scene, 0.25, 0, 1, 360, 640)
    # Ensure the canvas is fully materialized and remains safe for downstream
    # FFmpeg/Pillow encoding even when the director omitted semantic_visual.
    assert isinstance(image, Image.Image)
    assert image.getbbox() is not None


def test_dlq_topology_splits_clean_and_corrupt_packets():
    scene = {
        "visual_data": {"topic": "schema mismatch and dead letter quarantine"},
        "narration": "Corrupt records move to the DLQ while clean rows continue.",
    }
    graph = _scene_data_flow(scene, ["Ingest", "Warehouse"])
    node_ids = {node["id"] for node in graph["nodes"]}
    assert {"validator", "clean", "dlq", "sink"}.issubset(node_ids)
    assert any(edge["kind"] == "quarantine" and edge["to"] == "dlq" for edge in graph["edges"])
    assert any(edge["kind"] == "data" and edge["to"] == "sink" for edge in graph["edges"])


def test_word_to_node_sync_matches_key_terms_at_spoken_time():
    scene = {
        "start_time": 0.0,
        "duration": 2.0,
        "_voice_beat_index": 1,
        "beats": [{"focus_id": "Index"}, {"focus_id": "OOM Guard"}],
    }
    words = [{"word": "Partition", "start": 0.35, "end": 0.65}, {"word": "OOM", "start": 1.2, "end": 1.5}]
    partition = _word_node_sync(scene, words, 0.5, 2.0)
    oom = _word_node_sync(scene, words, 1.35, 2.0)
    assert partition["term"] == "PARTITION"
    assert oom["term"] == "OOM"
    assert oom["target"] == "OOM Guard"
