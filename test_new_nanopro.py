import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.new_nanopro_flow import (
    SCENE_LAYOUT_ARCHETYPES, _plan_scene_count, _valid_scene_plan_response, dynamic_flow_labels,
    enrich_scene_metadata, generate_new_timeline, route_scene_layout,
    new_export_quality_options, normalize_word_timestamps, rebuild_audio_timeline,
    risk_alerts, validate_new_timeline, variation_seed,
)


def test_short_form_scene_count_uses_more_visual_beats():
    simple = "One simple topic"
    rich = "Distributed Lakehouse architecture, CDC ingestion, schema evolution, partitioning, latency optimization and compliance audit"
    assert 6 <= _plan_scene_count(simple, "", "auto") <= 10
    assert 8 <= _plan_scene_count(rich, "", "auto") <= 10
    assert _plan_scene_count(simple, "", "auto") < _plan_scene_count(rich, "", "auto")
    assert 6 <= _plan_scene_count(simple, "", "short") <= 9
    assert 7 <= _plan_scene_count(simple, "", "standard") <= 11
    assert 9 <= _plan_scene_count(simple, "", "deep_dive") <= 13


def test_duration_options_default_to_ai_decides_and_match_engine_bounds():
    from core.new_nanopro_flow import (
        _PACE_WINDOWS, _SCENE_BOUNDS, duration_mode_hint, duration_mode_options,
    )

    options = duration_mode_options()
    assert options[0][0] == "ai", "AI Decides must lead the Duration dropdown (it is the default)"
    labels = dict(options)
    for key in ("auto", "smooth", "short", "standard", "deep_dive"):
        lo, hi = _SCENE_BOUNDS[key]
        low_s, high_s, _ = _PACE_WINDOWS[key]
        assert f"{lo}–{hi} Scenes · {low_s:.0f}–{high_s:.0f}s" in labels[key]
    assert "setting" in duration_mode_hint("ai")


def test_auto_studio_picks_return_valid_engine_values():
    from core.caption_focus_engine import CAPTION_STYLE_OPTIONS
    from core.new_nanopro_flow import AI_STUDIO_SENTINEL, auto_studio_picks

    caption_keys = {k for k, _ in CAPTION_STYLE_OPTIONS}
    bgm_keys = {"lofi_cyber", "dark_cyber_suspense", "upbeat_electro_pulse", "none"}
    voice_modes = {"👨 Male", "👩 Female", "🗣️ Dual Pair", "All"}
    assert AI_STUDIO_SENTINEL.startswith("🤖")
    for topic in (
        "Apache Kafka Real-Time Streaming Pipeline for E-commerce Orders",
        "Simple beginner guide to CSS",
        "Neon cybersecurity breach attack demo",
        "My story of learning SQL",
    ):
        picks = auto_studio_picks(topic, "")
        assert picks["caption_style"] in caption_keys
        assert picks["bgm_style"] in bgm_keys
        assert picks["hero_theme"] in {"auto", "light", "neon_cyberpunk"}
        assert picks["voice_mode"] in voice_modes


def test_ai_scene_response_requires_valid_json_and_exact_scene_count():
    response = json.dumps({"scenes": [
        {"title": "Hook", "narration": "Protect customer records."},
        {"title": "Masking", "narration": "Hide sensitive fields."},
    ]})
    assert _valid_scene_plan_response(response, 2)
    assert not _valid_scene_plan_response(response, 3)
    assert not _valid_scene_plan_response("Here is the JSON: not actually JSON", 2)
    assert not _valid_scene_plan_response('{"scenes":[{"title":"Missing narration"}]}', 1)


def test_ai_duration_uses_provider_scene_count_and_narration_runtime(monkeypatch):
    import core.new_nanopro_flow as flow

    response = json.dumps({"scenes": [
        {"title": f"Topic step {i}", "narration": f"Explain topic step {i} clearly."}
        for i in range(12)
    ]})
    monkeypatch.setattr(flow, "_llm_complete", lambda _prompt: response)

    plan = flow._llm_plan_scenes("A complex topic", 9, "ai", "en-US-AriaNeural")
    assert plan and len(plan) == 12

    scenes = [{"role": "content", "narration": "".join(["Explain this detailed technical concept clearly. "] * 5)} for _ in range(8)]
    total = flow._allocate_scene_durations(scenes, "ai")
    assert total > 42.0
    assert round(sum(scene["duration"] for scene in scenes), 3) == total
    faster_scenes = [{"role": "content", "narration": scene["narration"]} for scene in scenes]
    faster_total = flow._allocate_scene_durations(faster_scenes, "ai", speech_rate_pct=25)
    assert faster_total < total


def test_llm_complete_retries_until_a_provider_returns_scene_json(monkeypatch):
    from types import ModuleType, SimpleNamespace
    import core.new_nanopro_flow as flow

    fake_config = ModuleType("core.config")
    fake_config.GEMINI_API_KEY = "gemini-test-key"
    fake_config.GROQ_API_KEY = "groq-test-key"
    monkeypatch.setitem(sys.modules, "core.config", fake_config)

    class FakeGeminiModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(text="I cannot format this response as JSON.")

    fake_genai = ModuleType("google.genai")
    fake_genai.Client = lambda **_kwargs: SimpleNamespace(models=FakeGeminiModels())
    fake_google = ModuleType("google")
    fake_google.genai = fake_genai
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)

    calls = []
    valid = json.dumps({"scenes": [
        {"title": "Hook", "narration": "Protect customer data."},
        {"title": "Mask", "narration": "Hide personal identifiers."},
    ]})

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(kwargs)
            content = "not JSON" if kwargs["model"].endswith("120b") else valid
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    fake_groq = ModuleType("groq")
    fake_groq.Groq = lambda **_kwargs: SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    monkeypatch.setitem(sys.modules, "groq", fake_groq)

    prompt = 'Write EXACTLY 2 scenes for "PII masking".'
    response = flow._llm_complete(prompt)
    assert response == valid
    assert len(calls) == 2
    assert all(call["response_format"] == {"type": "json_object"} for call in calls)
    assert flow.get_ai_director_status() == "groq:openai/gpt-oss-20b"


def test_twelve_scene_layouts_never_repeat():
    used = set()
    layouts = []
    for index in range(12):
        role = "hook" if index == 0 else ("summary" if index == 11 else "content")
        layout = route_scene_layout(
            index,
            12,
            role=role,
            stage=f"scene {index} log flow comparison",
            used_layouts=used,
        )
        layouts.append(layout)
        used.add(layout)
    assert len(layouts) == 12
    assert len(set(layouts)) == 12
    assert len(SCENE_LAYOUT_ARCHETYPES) >= 12


def test_new_quality_labels_are_short_and_deduped_by_resolution_fps():
    options = [("auto_hardware", "long auto"), ("4k_60fps_ultra", "long 4k60"), ("4k_30fps_ultra", "long 4k30"), ("1080p_60fps_png", "long 1080p60"), ("1080p_60fps_lossless", "duplicate 1080p60"), ("1080p_30fps_fast", "long 1080p30")]
    profiles = {"auto_hardware": {}, "4k_60fps_ultra": {"res_scale": 2, "fps": 60}, "4k_30fps_ultra": {"res_scale": 2, "fps": 30}, "1080p_60fps_png": {"res_scale": 1, "fps": 60}, "1080p_60fps_lossless": {"res_scale": 1, "fps": 60}, "1080p_30fps_fast": {"res_scale": 1, "fps": 30}}
    opts = new_export_quality_options(options, profiles)
    labels = [label for _, label in opts]
    assert len(labels) == len(set(labels))
    assert sum("1080p · 60 FPS" == label for label in labels) == 1
    assert labels[0].startswith("Auto (RTX 1080p 60fps / Cloud 30fps)")
    assert all(len(label) < 70 for label in labels)


def test_timestamps_are_monotonic_and_inside_scene_bounds():
    scenes = [{"scene_id": 1, "start_time": 0, "end_time": 2}, {"scene_id": 2, "start_time": 2, "end_time": 4}]
    words = [{"word": "a", "start": 0.2, "end": 1.2}, {"word": "b", "start": 0.8, "end": 2.8}, {"word": "c", "start": 3.9, "end": 5}]
    got = normalize_word_timestamps(words, scenes)
    assert all(w["start"] < w["end"] for w in got)
    assert all(a["end"] <= b["start"] + 1e-6 for a, b in zip(got, got[1:]))
    assert got[-1]["end"] <= 4


def test_audio_timeline_is_sequential_and_measured():
    scenes = rebuild_audio_timeline([{"scene_id": 1, "duration": 2}, {"scene_id": 2, "duration": 3}], 4.5)
    assert scenes[0]["start_time"] == 0
    assert scenes[0]["end_time"] <= scenes[1]["start_time"]
    assert scenes[-1]["end_time"] == 4.5
    assert all("audio_duration_sec" in s for s in scenes)


def test_flow_labels_and_seeds_follow_scene_data():
    scene = {"scene_id": 1, "visual_type": "architecture_flow", "visual_data": {"nodes": [{"label": "API"}, {"label": "DB"}], "edges": [{"label": "reads"}]}}
    assert dynamic_flow_labels(scene) == ["API", "DB", "reads"]
    assert variation_seed(scene, 1) != variation_seed(dict(scene, scene_id=2), 2)
    enriched = enrich_scene_metadata(scene, 1)
    assert enriched["canvas_metadata"]["format_ratio"] == "9:16"
    assert enriched["edge_labels"] == ["API", "DB", "reads"]


def test_risk_alerts_are_risk_only():
    clean = {"visual_data": {"nodes": [{"label": "A"}]}}
    risky = {"risk_alert": "overflow", "visual_data": {"nodes": [{"label": str(i)} for i in range(12)]}}
    assert risk_alerts(clean) == []
    assert risk_alerts(risky)


def test_new_timeline_is_strictly_topic_matched_and_legacy_free():
    timeline = generate_new_timeline("Data Engineering SQL pipeline with latency risk")
    validate_new_timeline(timeline)
    assert timeline["meta_director"]["engine_style"] == "auto_topic_matched"
    assert all(scene["routed_engine"] == "Auto (Topic-Matched)" for scene in timeline["scenes"])
    assert all(scene["visual_type"] == "topic_block" for scene in timeline["scenes"])
    assert any("Data" in str(scene["visual_data"]) or "SQL" in str(scene["visual_data"]) for scene in timeline["scenes"])
    layouts = [scene["visual_data"]["layout"] for scene in timeline["scenes"]]
    assert len(layouts) == len(set(layouts))
    assert 6 <= len(timeline["scenes"]) <= 10
    for key in ("background", "motion", "caption_ui", "scene_visual"):
        paths = [scene["visual_data"].get(key) for scene in timeline["scenes"]]
        assert None not in paths
        assert len(paths) == len(set(paths))
    visual_categories = {scene["visual_data"].get("scene_visual_category") for scene in timeline["scenes"]}
    assert len(visual_categories) >= 6
    icon_paths = [path for scene in timeline["scenes"] for path in scene["visual_data"].get("icons", [])]
    assert all(len(scene["visual_data"].get("icons", [])) == 4 for scene in timeline["scenes"])
    assert len(icon_paths) == len(set(icon_paths))
    assert all(scene["visual_data"].get("motion_profile") for scene in timeline["scenes"])


def test_new_timeline_rejects_legacy_engine_markers():
    timeline = generate_new_timeline("stream processing")
    timeline["meta_director"]["engine_style"] = "Studio V41"
    try:
        validate_new_timeline(timeline)
    except ValueError as exc:
        assert "legacy" in str(exc).lower() or "dynamic engine" in str(exc).lower()
    else:
        raise AssertionError("legacy engine marker was not rejected")


def test_auto_narration_prompt_is_conversational_and_uses_short_spoken_lines(monkeypatch):
    import core.new_nanopro_flow as flow

    prompts = []
    valid = json.dumps({"scenes": [{
        "title": "Index lookup", "subtitle": "A faster path to the row",
        "blocks": ["Query", "Index", "Matched row"],
        "narration": "इंडेक्स क्वेरीला पटकन योग्य रेकॉर्डपर्यंत पोहोचवतो.",
        "narration_hinglish": "Index query la patkan yogya record paryant pohachavto.",
    }]})
    monkeypatch.setattr(flow, "_llm_complete", lambda prompt: (prompts.append(prompt) or valid))

    plan = flow._llm_plan_scenes("SQL index lookup", 1, "auto", "mr-IN-AarohiNeural")

    assert plan and prompts
    prompt = prompts[0].lower()
    assert "5–9 words" in prompt
    assert "teleprompter" in prompt
    assert "do not read the title, blocks, or code aloud verbatim" in prompt
    assert "trigger_text must quote a short phrase" in prompt
    assert "topic scope lock" in prompt
    assert "go deeper rather than broader" in prompt


def test_short_form_rejects_overlong_ai_narration_and_fallback_templates_are_compact(monkeypatch):
    import core.new_nanopro_flow as flow

    verbose = json.dumps({"scenes": [{
        "title": "Query lookup",
        "narration": "This is a much longer written explanation that keeps listing every label instead of sounding like natural speech.",
    }]})
    monkeypatch.setattr(flow, "_llm_complete", lambda _prompt: verbose)
    assert flow._llm_plan_scenes("SQL index lookup", 1, "short", "en-US-AriaNeural") is None

    for lang in ("en", "hi", "mr"):
        line = flow._narrate_beat("mechanism", lang, "Kafka consumer flow", "Streaming", "consumer group", "partition offset")
        assert len(line.split()) <= 14
    assert "Under the hood" not in flow._narrate_beat("mechanism", "en", "topic", "domain", "input", "output")


def test_smooth_preset_updated_duration_bounds_and_multi_field_beats():
    import core.new_nanopro_flow as flow

    rich = "Distributed Lakehouse architecture, CDC ingestion, schema evolution, partitioning, latency optimization and compliance audit"
    assert 6 <= flow._plan_scene_count("SQL index lookup", "", "smooth") <= 9
    assert 7 <= flow._plan_scene_count(rich, "", "standard") <= 11
    assert 9 <= flow._plan_scene_count(rich, "", "deep_dive") <= 13

    smooth_tl = flow.generate_new_timeline(
        "SQL index lookup", duration_mode="smooth", voice="hi-IN-MadhurNeural", format_ratio="9:16"
    )
    assert 6 <= len(smooth_tl["scenes"]) <= 9
    assert 25.0 <= smooth_tl["total_duration_sec"] <= 44.5
    assert smooth_tl["meta_director"]["duration_mode"] == "smooth"

    # A short 3.2s scene with 3 or 4 blocks must produce >= 3 progressive beats (not capped at 2).
    scene_3 = {
        "duration": 3.2,
        "narration": "Pehle root node, phir left aur right leaf check hota hai.",
        "visual_data": {
            "title": "B-Tree Seek",
            "blocks": [{"label": "Root"}, {"label": "Left"}, {"label": "Right"}],
        },
    }
    beats_3 = flow.structured_scene_beats(scene_3)
    assert len(beats_3) >= 3
    scene_4 = {
        "duration": 3.2,
        "visual_data": {
            "title": "4-Stage Pipeline",
            "blocks": [{"label": "Ingest"}, {"label": "Mask"}, {"label": "Enrich"}, {"label": "Gold"}],
        },
    }
    beats_4 = flow.structured_scene_beats(scene_4)
    assert len(beats_4) >= 4


def test_html25d_plan_is_compact_and_all_scenes_keep_html_renderer(monkeypatch):
    import re
    import core.new_nanopro_flow as flow

    captured = {}

    def fake_complete(prompt, temperature=0.2):
        captured["prompt"] = prompt
        match = re.search(r"Write EXACTLY\s+(\d+)\s+scenes", prompt, re.IGNORECASE)
        assert match
        count = int(match.group(1))
        response = {"scenes": [
            {
                "title": f"AI Scene {i + 1}",
                "subtitle": "Topic-specific scene",
                "blocks": [f"Point {i + 1}", "Mechanism", "Outcome"],
                "narration": f"AI-authored narration for scene {i + 1}.",
                "narration_hinglish": f"AI-authored narration for scene {i + 1}.",
            }
            for i in range(count)
        ]}
        flow._set_ai_director_status("gemini:test-model")
        return json.dumps(response)

    monkeypatch.setattr(flow, "_llm_complete", fake_complete)
    timeline = flow.generate_new_timeline(
        "SQL query planning",
        duration_mode="standard",
        viral_context={"html25d_mode": "html25d"},
    )

    assert timeline["scenes"]
    assert "visual_data.html" not in captured["prompt"]
    assert "complete standalone HTML" not in captured["prompt"]
    for scene in timeline["scenes"]:
        visual = scene["visual_data"]
        assert visual["visual_mode"] == "html25d"
        assert visual["renderer_mode"] == "html25d"
        assert all(visual.get(key) for key in ("html", "css", "svg"))
        assert "AI-authored narration" in scene["narration"]
    card_html, card_css, card_svg = flow._build_html25d_card(
        "A long SQL heading that must wrap inside the vertical frame",
        "content", ["Rows", "Groups", "Aggregates"], "#38bdf8", "Responsive test",
    )
    # Topic-driven scene on a pure-black stage: no shared card panel and no
    # fixed chrome (badge / eyebrow / code panel), but text still wraps safely.
    assert "background:#000000" in card_html
    assert "overflow-wrap:anywhere" in card_html
    assert "class='scene'" in card_html
    assert "__setStudioProgress" in card_html
    assert "class='card'" not in card_html
    assert "code-panel" not in card_html
    assert "eyebrow" not in card_html and "badge" not in card_html
    # Decorative vector artifacts sit on black, never the old navy card fill.
    assert "#0b1629" not in card_svg


def test_smooth_clamps_overlong_llm_scene_plan_to_9(monkeypatch):
    import core.new_nanopro_flow as flow

    fake_18 = {
        "scenes": [
            {
                "title": f"Step {i+1}",
                "subtitle": f"Concept {i+1}",
                "blocks": [f"A{i}", f"B{i}", f"C{i}"],
                "narration": f"Yeh step {i+1} pipeline ko fast banata hai.",
                "narration_hinglish": f"Yeh step {i+1} pipeline ko fast banata hai.",
            }
            for i in range(18)
        ]
    }
    monkeypatch.setattr(flow, "_llm_plan_scenes", lambda *_a, **_kw: fake_18["scenes"])
    tl = flow.generate_new_timeline(
        "Distributed Lakehouse architecture with CDC ingestion",
        duration_mode="smooth",
        voice="hi-IN-MadhurNeural",
        format_ratio="9:16",
    )
    assert 6 <= len(tl["scenes"]) <= 9
    assert 25.0 <= tl["total_duration_sec"] <= 44.5
    assert all(len(sc["beats"]) >= 3 for sc in tl["scenes"])


def test_meaning_matched_visuals_star_snowflake_never_use_terminal_or_fake_venn():
    import core.new_nanopro_flow as flow

    scenes = [
        {"scene_id": 1, "role": "hook", "narration": "Data warehouse design karte samay confusion hota hai.", "visual_data": {"layout": "hero_alert_card", "archetype": "hero_alert_card", "title": "Schema Choice", "blocks": [{"label": "DW"}, {"label": "Query"}, {"label": "Design"}]}},
        {"scene_id": 2, "role": "content", "narration": "Star schema mein ek central fact table aur direct dimensions hote hain.", "visual_data": {"layout": "step_timeline_card", "archetype": "step_timeline_card", "title": "Star Schema Structure", "blocks": [{"label": "Fact Table"}, {"label": "Dim Date"}, {"label": "Dim Product"}]}},
        {"scene_id": 3, "role": "content", "narration": "Snowflake schema mein dimensions ko sub-dimensions mein normalize karte hain.", "visual_data": {"layout": "layers", "archetype": "layers", "title": "Snowflake Structure", "blocks": [{"label": "Fact"}, {"label": "Dim"}, {"label": "Sub-Dim"}]}},
        {"scene_id": 4, "role": "content", "narration": "Snowflake mein joins badhte hain toh query performance slow hota hai.", "visual_data": {"layout": "compare", "archetype": "compare", "visual_mode": "venn", "title": "Joins Performance", "blocks": [{"label": "Star Fast"}, {"label": "Snowflake Joins"}]}},
        {"scene_id": 5, "role": "content", "narration": "Reporting vs storage balance ke liye Snowflake ya Star chuno.", "visual_data": {"layout": "terminal_log_view", "archetype": "terminal_log_view", "title": "Reporting vs Storage", "blocks": [{"label": "Star Reporting"}, {"label": "Snowflake Storage"}, {"label": "Use Case"}]}},
        {"scene_id": 6, "role": "summary", "narration": "Apne use case par focus karo.", "visual_data": {"layout": "cta_summary_card", "archetype": "cta_summary_card", "title": "Summary", "blocks": [{"label": "Star BI"}, {"label": "Snowflake Storage"}]}},
    ]
    flow._resolve_meaning_visuals(scenes)
    assert scenes[1]["visual_data"].get("visual_mode") == "star_hub"
    assert scenes[2]["visual_data"].get("visual_mode") == "normalized_chain"
    assert scenes[3]["visual_data"].get("visual_mode") in {"metric_bars", "side_by_side_vs"}
    assert scenes[3]["visual_data"].get("visual_mode") != "venn"
    assert scenes[4]["visual_data"]["layout"] != "terminal_log_view"
    assert scenes[4]["visual_data"].get("visual_mode") == "side_by_side_vs"


def test_resolve_meaning_visuals_blocks_stray_llm_picks_and_infers_transfer_and_alerts():
    import core.new_nanopro_flow as flow

    scenes = [
        {"scene_id": 1, "role": "hook", "narration": "Hook line", "visual_data": {"layout": "hero_alert_card", "archetype": "hero_alert_card", "title": "Intro"}},
        # Bogus sql_table on performance scene with zero SQL row-scan cues
        {"scene_id": 2, "role": "content", "narration": "Star schema query speed aur performance fast hoti hai", "visual_data": {"layout": "layers", "archetype": "layers", "visual_mode": "sql_table", "title": "Star Speed"}},
        # Bogus tree on Snowflake normalization scene
        {"scene_id": 3, "role": "content", "narration": "Snowflake schema mein sub-dimensions normalize hote hain", "visual_data": {"layout": "hub", "archetype": "hub", "visual_mode": "tree", "title": "Snowflake Layers"}},
        # Bogus mistake_diff on neutral comparison strategy
        {"scene_id": 4, "role": "content", "narration": "Star vs Snowflake reporting aur storage balance compare karo", "visual_data": {"layout": "compare", "archetype": "compare", "visual_mode": "mistake_diff", "title": "Schema Tradeoff"}},
        # File transfer + schema drift alert scene
        {"scene_id": 5, "role": "content", "narration": "S3 bucket se Parquet file Snowflake warehouse mein transfer aur sync hoti hai while schema drift check chalta hai", "visual_data": {"layout": "pipeline", "archetype": "pipeline", "title": "File Ingestion & Drift Guard", "blocks": [{"label": "S3 Bucket"}, {"label": "Drift Check"}, {"label": "Snowflake"}]}},
        {"scene_id": 6, "role": "summary", "narration": "Summary takeaway", "visual_data": {"layout": "cta_summary_card", "archetype": "cta_summary_card", "title": "Done"}},
    ]
    flow._resolve_meaning_visuals(scenes)
    assert scenes[1]["visual_data"].get("visual_mode") == "metric_bars"
    assert scenes[2]["visual_data"].get("visual_mode") == "normalized_chain"
    assert scenes[3]["visual_data"].get("visual_mode") == "side_by_side_vs"
    assert scenes[4]["visual_data"].get("visual_mode") == "file_transfer"
    assert isinstance(scenes[4]["visual_data"].get("alert_popup"), dict)
    assert scenes[4]["visual_data"]["alert_popup"]["level"] == "warn"


def test_resolve_meaning_visuals_infers_laptop_demo_and_page_scroll():
    import core.new_nanopro_flow as flow

    scenes = [
        {"scene_id": 1, "role": "hook", "narration": "Hook", "visual_data": {"layout": "hero_alert_card", "archetype": "hero_alert_card", "title": "Intro"}},
        {"scene_id": 2, "role": "content", "narration": "Live browser dashboard demo par RUN PIPELINE click karo", "visual_data": {"layout": "pipeline", "archetype": "pipeline", "title": "Live Demo"}},
        {"scene_id": 3, "role": "content", "narration": "Ab config section ko scroll viewport mein inspect karo", "visual_data": {"layout": "layers", "archetype": "layers", "title": "Config Walkthrough"}},
        {"scene_id": 4, "role": "summary", "narration": "Done", "visual_data": {"layout": "cta_summary_card", "archetype": "cta_summary_card", "title": "Done"}},
    ]
    flow._resolve_meaning_visuals(scenes)
    assert scenes[1]["visual_data"].get("visual_mode") == "laptop_demo"
    assert scenes[2]["visual_data"].get("visual_mode") == "page_scroll"


def test_creator_delivery_presets_and_preview_voice_sample(monkeypatch, tmp_path=None):
    from types import SimpleNamespace
    import core.voice as cv
    import tempfile

    for k in ("punchy_creator", "casual_story", "rapid_hype", "calm_explainer"):
        assert k in cv.CREATOR_DELIVERY_PRESETS
        assert "rate_pct" in cv.CREATOR_DELIVERY_PRESETS[k]
        assert "pitch_hz" in cv.CREATOR_DELIVERY_PRESETS[k]

    captured = {}

    async def fake_save(text, voice, out_path, rate="+0%", pitch="+0Hz", **_kw):
        captured["voice"] = voice
        captured["text"] = text
        captured["rate"] = rate
        captured["pitch"] = pitch
        Path(out_path).write_bytes(b"ID3_FAKE_MP3" * 120)
        return True

    def fake_run(cmd, **_kw):
        out_file = Path(cmd[-1])
        captured["ffmpeg_cmd"] = cmd
        out_file.write_bytes(b"ID3_EQ_MP3" * 120)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(cv, "_edge_tts_save_with_retry", fake_save)
    monkeypatch.setattr(cv, "_trim_tts_edge_silence", lambda *_a, **_kw: None)
    monkeypatch.setattr(cv.subprocess, "run", fake_run)
    tmp_dir = Path(tempfile.mkdtemp(prefix="np_vtest_"))
    monkeypatch.setattr(cv, "VOICE_CACHE_DIR", tmp_dir)

    res = cv.preview_edge_voice_sample(
        "Editors ye 5 Claude tricks chupa rahe hain",
        voice="hi-IN-MadhurNeural",
        rate="+17%",
        pitch="+3Hz",
        vocal_eq=True,
    )
    assert res is not None and res.exists()
    assert captured["voice"] == "hi-IN-MadhurNeural"
    assert captured["rate"] == "+17%"
    assert captured["pitch"] == "+3Hz"
    assert any("equalizer=f=3200" in str(a) for a in captured.get("ffmpeg_cmd", []))


def test_scene_storyboard_and_9_layer_timeline_editor_helpers():
    import ast
    from html import escape
    from webstudio.pipeline import scene_storyboard

    tl = {
        "scenes": [
            {
                "scene_id": 1,
                "role": "hook",
                "start_time": 0.0,
                "end_time": 2.4,
                "duration": 2.4,
                "narration": "Editors ye tricks chupa rahe hain",
                "sfx_cue": "punch_impact",
                "camera_zoom": "zoom_in",
                "visual_data": {
                    "title": "Secret Hook",
                    "layout": "hero_alert_card",
                    "visual_mode": "laptop_demo",
                    "alert_badge": "VIRAL HOOK",
                    "background": "assets/backgrounds/dark_grid.svg",
                    "motion": "assets/3d_motion/pulse.svg",
                    "icons": ["assets/icons/ai.svg"],
                },
            },
            {
                "scene_id": 2,
                "role": "summary",
                "start_time": 2.4,
                "end_time": 5.0,
                "duration": 2.6,
                "narration": "Isse aapka workflow 3x fast hoga",
                "sfx_cue": "success_chime",
                "camera_zoom": "zoom_out",
                "visual_data": {
                    "title": "3x Speedup",
                    "layout": "cta_summary_card",
                    "visual_mode": "before_after_slider",
                },
            },
        ]
    }
    rows = scene_storyboard(tl)
    assert len(rows) == 2
    assert rows[0]["visual_mode"] == "laptop_demo"
    assert rows[0]["camera_zoom"] == "zoom_in"
    assert rows[0]["alert_badge"] == "VIRAL HOOK"

    src = (Path(__file__).resolve().parent / "studio_v24.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    ns = {
        "Any": object, "Dict": dict, "List": list, "Optional": object, "Tuple": tuple,
        "escape": escape, "scene_storyboard": scene_storyboard,
    }
    target_assigns = {"TIMELINE_LANES", "TIMELINE_VISUAL_MODELS", "TIMELINE_SFX_CUES", "CREATOR_HOOK_PRESETS"}
    target_funcs = {"esc", "trunc", "_stem", "_rebalance_timeline_rows", "timeline_html"}
    wanted_nodes = [
        node for node in tree.body
        if (isinstance(node, ast.FunctionDef) and node.name in target_funcs)
        or (isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) in target_assigns)
        or (isinstance(node, ast.Assign) and any(getattr(t, "id", None) in target_assigns for t in node.targets))
    ]
    mod = ast.Module(body=wanted_nodes, type_ignores=[])
    exec(compile(mod, "studio_v24_helpers", "exec"), ns)

    assert len(ns["TIMELINE_LANES"]) == 9
    empty_html = ns["timeline_html"]([])
    assert "Blueprint Empty" in empty_html
    assert "np-timeline-scroll" in empty_html

    pop_html = ns["timeline_html"](rows)
    assert pop_html.count('<div class="np-lane">') == 9
    assert "laptop_demo" in pop_html
    assert "Zoom In" in pop_html
    assert "6w" in pop_html

    rebal = ns["_rebalance_timeline_rows"](tl)
    assert rebal["total_duration_sec"] == 5.0
    assert rebal["scenes"][1]["start_time"] == 2.4
    assert rebal["scenes"][1]["end_time"] == 5.0


def test_llm_complete_falls_back_to_claude_and_preserves_runtime_keys(monkeypatch):
    from types import ModuleType, SimpleNamespace
    import core.config as cfg
    import core.new_nanopro_flow as flow

    monkeypatch.setattr(cfg, "GEMINI_API_KEY", "")
    monkeypatch.setattr(cfg, "GROQ_API_KEY", "")
    monkeypatch.setattr(cfg, "CLAUDE_API_KEY", "sk-ant-primary")
    monkeypatch.setattr(cfg, "CLAUDE_API_KEY_1", "sk-ant-backup")
    monkeypatch.setattr(cfg, "OPENROUTER_API_KEY", "")
    monkeypatch.setattr(cfg, "MISTRAL_API_KEY", "")

    valid_json = json.dumps({"scenes": [
        {"title": "Hook", "narration": "Claude generated hook line."},
        {"title": "Fix", "narration": "Claude generated solution line."},
    ]})
    seen_keys = []

    def fake_post(url, headers=None, **_kw):
        seen_keys.append((url, (headers or {}).get("x-api-key")))
        if (headers or {}).get("x-api-key") == "sk-ant-primary":
            return SimpleNamespace(status_code=400, json=lambda: {})
        return SimpleNamespace(status_code=200, json=lambda: {"content": [{"type": "text", "text": f"```json\n{valid_json}\n```"}]})

    fake_requests = ModuleType("requests")
    fake_requests.post = fake_post
    monkeypatch.setitem(sys.modules, "requests", fake_requests)

    out = flow._llm_complete("Write EXACTLY 2 scenes.")
    assert flow._valid_scene_plan_response(out, 2)
    assert flow.get_ai_director_status().startswith("claude:")
    assert any(k == "sk-ant-backup" for _, k in seen_keys)

    cfg.set_runtime_keys("g1", "q1", claude="c1", claude_1="c2", openrouter="o1", mistral="m1")
    assert cfg.GEMINI_API_KEY == "g1"
    assert cfg.GROQ_API_KEY == "q1"
    assert cfg.CLAUDE_API_KEY == "c1"
    assert cfg.CLAUDE_API_KEY_1 == "c2"
    assert cfg.OPENROUTER_API_KEY == "o1"
    assert cfg.MISTRAL_API_KEY == "m1"


def test_same_topic_three_runs_generate_distinct_cards_and_assets(monkeypatch):
    import tempfile
    import core.new_nanopro_flow as flow

    tmp_hist = Path(tempfile.mkdtemp(prefix="np_var_")) / "topic_variation_history.json"
    monkeypatch.setattr(flow, "_variation_history_path", lambda: tmp_hist)
    monkeypatch.setattr(flow, "_MEMORY_VARIATION_HISTORY", {})
    # Mock LLM offline cleanly to ensure even fallback planner varies every run
    monkeypatch.setattr(flow, "_llm_plan_scenes", lambda *_a, **_kw: None)

    topic = "Apache Kafka Real-Time Streaming Pipeline for E-commerce Orders"
    runs = [
        flow.generate_new_timeline(topic, duration_mode="smooth", variation_run=None)
        for _ in range(3)
    ]
    assert [r["meta_director"]["variation_run"] for r in runs] == [1, 2, 3]
    assert len({r["render_seed"] for r in runs}) == 3

    mode_seqs = [
        tuple((sc.get("visual_data") or {}).get("visual_mode") or (sc.get("visual_data") or {}).get("layout") for sc in r["scenes"])
        for r in runs
    ]
    assert len(set(mode_seqs)) == 3, f"Expected 3 distinct card sequences, got: {mode_seqs}"

    bg_seqs = [
        tuple((sc.get("visual_data") or {}).get("background") for sc in r["scenes"])
        for r in runs
    ]
    assert len(set(bg_seqs)) == 3, "Background assets should vary across repeated runs on same topic"

    # Zero consecutive identical content visual_mode inside the same reel
    for seq in mode_seqs:
        mid = [m for m in seq[1:-1] if m]
        assert all(a != b for a, b in zip(mid, mid[1:])), f"Consecutive duplicate card inside reel: {mid}"


def test_twelve_new_modern_cards_render_cleanly():
    import hashlib
    import core.new_nanopro_renderer as ren

    modes = (
        "mobile_app_mockup",
        "chat_thread",
        "pr_diff_card",
        "mcq_quiz_card",
        "prompt_agent_card",
        "kpi_glass_card",
        "notification_stack",
        "iam_security_matrix",
        "api_request_card",
        "roadmap_timeline",
        "flashcard_flip",
        "scoreboard_leaderboard",
    )
    hashes = set()
    for idx, vm in enumerate(modes, 1):
        sc = {
            "scene_id": idx,
            "role": "content",
            "duration": 1.0,
            "start_time": 0.0,
            "end_time": 1.0,
            "narration": f"Testing modern card {vm} cleanly.",
            "visual_data": {
                "title": vm.replace("_", " ").title(),
                "subtitle": "Modern interactive full canvas card",
                "layout": "pipeline",
                "archetype": "pipeline",
                "visual_mode": vm,
                "domain": "data_engineering",
                "blocks": [
                    {"label": "Kafka Stream"},
                    {"label": "Spark Job"},
                    {"label": "Snowflake Gold"},
                    {"label": "Audit Passed"},
                ],
                "icons": [],
            },
        }
        frames = ren.render_new_scene_frames(sc, idx, total_scenes=len(modes), fps=2, res_scale=0.5)
        assert frames and frames[0].exists(), f"No frame rendered for {vm}"
        hashes.add(hashlib.md5(frames[0].read_bytes()).hexdigest())
    assert len(hashes) == len(modes), "Each new modern card must render a distinct image"

