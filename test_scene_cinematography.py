import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image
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
    assert moved.getpixel((2, 2)) == image.getpixel((2, 2))  # top header region is untouched
    assert moved.getpixel((2, 420)) == image.getpixel((2, 420))  # bottom/caption region is untouched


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
