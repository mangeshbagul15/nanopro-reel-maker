import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw
from core.new_nanopro_renderer import _camera_focus_crop, _topic_canvas, _voice_beat_index


def test_voice_beats_follow_matched_word_timestamps():
    scene = {
        "start_time": 4.0,
        "choreography": {"triggers": [{"keyword": "query"}, {"keyword": "index"}, {"keyword": "result"}]},
    }
    words = [
        {"word": "Query", "start": 4.1},
        {"word": "uses", "start": 4.4},
        {"word": "index", "start": 5.0},
        {"word": "and", "start": 5.5},
        {"word": "result", "start": 6.0},
    ]
    assert _voice_beat_index(scene, words, 0.2, 3.0) == 0
    assert _voice_beat_index(scene, words, 1.1, 3.0) == 1
    assert _voice_beat_index(scene, words, 2.2, 3.0) == 2
    assert _voice_beat_index(scene, [], 2.5, 3.0) == 3


def test_camera_pan_zoom_keeps_image_size_and_safe_zones():
    image = Image.new("RGB", (240, 426), (12, 24, 36))
    scene = {"focus_coordinates": {"x": 0.9, "y": 0.1}, "zoom_start": 1.0, "zoom_end": 1.08}
    moved = _camera_focus_crop(image, scene, 0.5)
    assert moved.size == image.size
    assert moved.getpixel((2, 2)) == image.getpixel((2, 2))
    assert moved.getpixel((2, 420)) == image.getpixel((2, 420))


def test_database_topic_renders_distinct_voice_active_scene():
    scene = {
        "visual_type": "topic_block",
        "visual_data": {
            "domain": "databases", "topic": "SQL index lookup and query plan",
            "title": "Index Lookup", "subtitle": "Query plan",
            "blocks": [{"label": "Query"}, {"label": "Index"}, {"label": "Matched row"}, {"label": "Result"}],
            "layout": "pipeline", "palette": ["#070A12", "#111827", "#38BDF8", "#A855F7", "#22D3EE"],
        },
        "focus_coordinates": {"x": .55, "y": .4}, "zoom_start": 1.0, "zoom_end": 1.08,
    }
    scene_a = dict(scene, _voice_beat_index=0)
    scene_b = dict(scene, _voice_beat_index=3)
    a = _topic_canvas(scene_a, .25, 1, 5, 270, 480)
    b = _topic_canvas(scene_b, .75, 1, 5, 270, 480)
    assert a.size == (270, 480)
    assert b.size == (270, 480)
    assert a.tobytes() != b.tobytes()


def test_topic_canvas_applies_the_selected_motion_profile(monkeypatch):
    import core.new_nanopro_renderer as renderer

    applied = []

    def record_motion(img, profile, accents, progress, scene_idx, width, height):
        applied.append((profile, progress, scene_idx, width, height))
        return img

    monkeypatch.setattr(renderer, "_apply_scene_motion", record_motion)
    scene = {
        "visual_type": "topic_block",
        "visual_data": {
            "title": "Motion check",
            "blocks": [{"label": "Source"}, {"label": "Flow"}],
            "layout": "pipeline",
            "palette": ["#070A12", "#111827", "#38BDF8", "#A855F7", "#22D3EE"],
            "motion_profile": "flow",
        },
    }
    image = renderer._topic_canvas(scene, 0.4, 2, 12, 270, 480)
    assert image.size == (270, 480)
    assert applied == [("flow", 0.4, 2, 270, 480)]


def test_topic_canvas_renders_manifest_layers_and_voice_synced_caption(monkeypatch):
    import core.new_nanopro_renderer as renderer

    rasterized = []

    def fake_raster(path, width, height, tint=None, strip_text=False):
        rasterized.append((str(path), strip_text))
        return Image.new("RGBA", (width, height), (80, 120, 160, 190))

    monkeypatch.setattr(renderer, "_raster_svg", fake_raster)
    renderer._static_scene_bg.cache_clear()
    icon_paths = [f"icons/scene-icon-{idx}.svg" for idx in range(4)]
    scene = {
        "visual_type": "topic_block",
        "narration": "The voice moves from the source to the verified result.",
        "beats": [
            {"focus_id": "Source", "trigger_text": "Source enters the pipeline", "callout_text": "Source"},
            {"focus_id": "Verified", "trigger_text": "Result is verified", "callout_text": "Verified"},
        ],
        "_voice_beat_index": 0,
        "visual_data": {
            "title": "Voice-aligned assets",
            "subtitle": "Scene-specific visuals",
            "blocks": [{"label": "Source"}, {"label": "Transform"}, {"label": "Verified"}, {"label": "Result"}],
            "layout": "hero_alert_card",
            "palette": ["#070A12", "#111827", "#38BDF8", "#A855F7", "#22D3EE"],
            "background": "backgrounds/scene-bg.svg",
            "motion": "motion/scene-motion.svg",
            "scene_visual": "flow_nodes_edges/scene-graph.svg",
            "caption_ui": "captions_ui/scene-caption.svg",
            "icons": icon_paths,
        },
    }
    first = renderer._topic_canvas(scene, .3, 1, 2, 270, 480)
    second_scene = dict(scene, _voice_beat_index=1)
    second = renderer._topic_canvas(second_scene, .3, 1, 2, 270, 480)

    rendered_paths = [path for path, _ in rasterized]
    assert first.size == second.size == (270, 480)
    assert "backgrounds/scene-bg.svg" in rendered_paths
    assert "motion/scene-motion.svg" in rendered_paths
    assert "flow_nodes_edges/scene-graph.svg" in rendered_paths
    assert "captions_ui/scene-caption.svg" in rendered_paths
    assert all(rendered_paths.count(path) == 2 for path in icon_paths)
    assert first.crop((0, 395, 270, 445)).tobytes() != second.crop((0, 395, 270, 445)).tobytes()


def test_enlarged_text_fitting_respects_pixel_width_and_box_height():
    import core.new_nanopro_renderer as renderer

    draw = ImageDraw.Draw(Image.new("RGB", (220, 48)))
    font_factory = lambda size, bold=False: renderer._font(renderer._scaled_font_size(size), bold)
    lines, fitted_font, line_height, raw_size = renderer._fit_text_block(
        draw, font_factory, "Persistent consumer lag checkpoint", 28, 200, 48, 2, 1.65
    )

    assert renderer._scaled_font_size(22) == 36
    assert fitted_font.size == renderer._scaled_font_size(raw_size)
    assert len(lines) * line_height <= 48
    assert all(draw.textlength(line, font=fitted_font) <= 200 for line in lines)

    direct_font = renderer._font(renderer._scaled_font_size(18), True)
    clipped = renderer._fit_pixels(draw, "An exceptionally long direct label", direct_font, 110, 120)
    assert clipped
    assert draw.textlength(clipped, font=direct_font) <= 110


def test_structured_beats_scale_with_scene_duration_and_align_to_words():
    from core.new_nanopro_flow import align_scene_beats, structured_scene_beats
    from core.new_nanopro_renderer import _voice_beat_index

    base = {
        "start_time": 10.0,
        "audio_duration_sec": 12.0,
        "duration": 12.0,
        "narration": "Source flows through transform and result is verified.",
        "visual_data": {"blocks": [{"label": "Source"}, {"label": "Transform"}, {"label": "Result"}, {"label": "Verified"}]},
    }
    assert len(structured_scene_beats({**base, "duration": 6.5, "audio_duration_sec": 6.5})) == 2
    assert len(structured_scene_beats({**base, "duration": 7.0, "audio_duration_sec": 7.0})) == 3
    beats = align_scene_beats(base, [
        {"word": "Source", "start": 10.1},
        {"word": "Transform", "start": 13.0},
        {"word": "Result", "start": 17.0},
        {"word": "Verified", "start": 20.5},
    ])
    assert len(beats) == 4
    assert beats[1]["start_sec"] == 3.0
    assert beats[2]["start_sec"] == 7.0
    assert _voice_beat_index({**base, "beats": beats}, [], 7.2, 12.0) == 2
    assert all(b["start_sec"] <= b["end_sec"] for b in beats)


def test_failure_and_parallel_flow_graphs_render_deterministically():
    from core.new_nanopro_renderer import _scene_data_flow, _topic_canvas

    failure_scene = {
        "narration": "On failure retry then use the safe fallback route.",
        "visual_data": {"topic": "Failure retry fallback dead-letter flow", "blocks": [{"label": "Source"}, {"label": "Transform"}, {"label": "Sink"}]},
    }
    graph = _scene_data_flow(failure_scene, ["Source", "Transform", "Sink"])
    kinds = {edge["kind"] for edge in graph["edges"]}
    assert {"retry", "fallback", "dead_letter"}.issubset(kinds)

    scene = {
        "visual_type": "topic_block",
        "narration": "Parallel branches fan out and join.",
        "visual_data": {
            "topic": "Parallel fan-out data pipeline",
            "title": "Branch and Join",
            "subtitle": "Concurrent paths",
            "domain": "data_engineering",
            "layout": "pipeline",
            "blocks": [{"label": "Source"}, {"label": "Branch A"}, {"label": "Branch B"}, {"label": "Join"}],
            "palette": ["#070A12", "#111827", "#38BDF8", "#A855F7", "#22D3EE"],
        },
        "beats": [{"focus_id": "source", "callout_text": "Source", "camera_target": {"x": .35, "y": .45}}],
        "_voice_beat_index": 0,
        "focus_coordinates": {"x": .5, "y": .45},
        "zoom_start": 1.0,
        "zoom_end": 1.08,
    }
    a = _topic_canvas(scene, .42, 1, 4, 270, 480)
    b = _topic_canvas(scene, .42, 1, 4, 270, 480)
    c = _topic_canvas(scene, .72, 1, 4, 270, 480)
    assert a.tobytes() == b.tobytes()
    assert a.tobytes() != c.tobytes()


def test_focal_spotlight_does_not_dim_header_or_caption_zones():
    from core.new_nanopro_renderer import _apply_focal_spotlight

    base = Image.new("RGB", (240, 426), (180, 180, 180))
    result = _apply_focal_spotlight(base, {"x": .5, "y": .48}, 240, 426)
    assert result.getpixel((20, 15)) == base.getpixel((20, 15))
    assert result.getpixel((20, 410)) == base.getpixel((20, 410))
    assert result.getpixel((2, 215)) < base.getpixel((2, 215))
    assert result.getpixel((120, 205)) == base.getpixel((120, 205))


def test_director_graph_schema_deduplicates_nodes_and_accepts_parallel_edges():
    import json
    import core.new_nanopro_flow as flow

    payload = {"scenes": [{
        "title": "Parallel transform", "narration": "Events split and join.",
        "blocks": ["Source", "Branch A", "Branch B", "Join"],
        "data_flow": {
            "nodes": [
                {"id": "source", "label": "Source", "column": 0},
                {"id": "source", "label": "Duplicate source", "column": 0},
                {"id": "a", "label": "Branch A", "column": 1},
                {"id": "join", "label": "Join", "column": 2},
            ],
            "edges": [
                {"from": "source", "to": "a", "kind": "fan_out"},
                {"from": "a", "to": "join", "kind": "fan_in"},
            ],
        },
    }]}
    original = flow._llm_complete
    flow._llm_complete = lambda _prompt: json.dumps(payload)
    try:
        plan = flow._llm_plan_scenes("parallel events", 1, "short", "en-US-AriaNeural")
    finally:
        flow._llm_complete = original
    graph = plan[0]["data_flow"]
    assert len(graph["nodes"]) == 3
    assert len({node["id"] for node in graph["nodes"]}) == 3
    assert {edge["kind"] for edge in graph["edges"]} == {"fan_out", "fan_in"}


def test_sfx_ticks_follow_aligned_substep_times():
    from core.tone_engine import collect_sfx_timeline

    scene = {
        "start_time": 2.0,
        "duration": 6.0,
        "role": "content",
        "scene_tone": "neutral",
        "beats": [{"start_sec": 0.0}, {"start_sec": 2.0}, {"start_sec": 4.0}],
    }
    events = collect_sfx_timeline([scene], word_timestamps=[
        {"word": "begin", "start": 2.0},
        {"word": "middle", "start": 4.0},
        {"word": "end", "start": 6.0},
    ])
    ticks = [event["time"] for event in events if event["sfx"] == "ui_tick"]
    assert ticks == [4.015, 6.015]
