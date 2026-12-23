"""Unit tests for core.ai_creator_suite (Hook Scorer, Pronunciation Fixer, Pacing Cuts, Vision QA, Cover Thumbnail)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.ai_creator_suite import (
    apply_broll_cuts_to_frame_dir,
    build_ai_pronunciation_map,
    critique_scene_frame_with_vision,
    extract_tricky_tech_terms,
    generate_cover_thumbnail,
    plan_pacing_broll_cuts,
    score_and_select_best_hook,
)
from core.voice import _normalize_hinglish_for_hindi_tts, set_dynamic_pronunciations


def test_hook_scorer_ranks_and_selects_highest_retention_hook():
    def fake_llm(prompt, temperature=0.55):
        return json.dumps({
            "hooks": [
                {"text": "Aaj Snowflake Time Travel samajhte hain.", "angle": "Curiosity", "retention_score": 6.4, "reason": "Safe", "cover_headline": "TIME TRAVEL"},
                {"text": "Ek galat DELETE ne prod ki 10M rows uda di!", "angle": "Disaster", "retention_score": 9.3, "reason": "Strong pain", "cover_headline": "10M ROWS GONE?"},
                {"text": "Backup ke bina bhi data wapas aa sakta hai.", "angle": "Myth-Buster", "retention_score": 8.1, "reason": "Solid gap", "cover_headline": "NO BACKUP FIX"},
            ]
        })

    res = score_and_select_best_hook("Snowflake DELETE Recovery", "Old hook", llm_complete_fn=fake_llm)
    assert res["source"] == "ai"
    assert res["winner"]["retention_score"] == 9.3
    assert res["winner"]["cover_headline"] == "10M ROWS GONE?"
    assert len(res["options"]) == 3


def test_pronunciation_map_registers_and_normalizes_for_hindi_tts():
    scenes = [{"title": "K8s CrashLoopBackOff", "narration": "Aaj CrashLoopBackOff aur Parquet compression fix karte hain."}]
    terms = extract_tricky_tech_terms(scenes, "Kubernetes CrashLoopBackOff")
    assert any(t.lower() == "crashloopbackoff" for t in terms)
    assert any(t.lower() == "parquet" for t in terms)

    def fake_llm(prompt, temperature=0.1):
        return json.dumps({"pronunciations": {"CrashLoopBackOff": "क्रैश लूप बैक ऑफ़", "Parquet": "पारके"}})

    pm = build_ai_pronunciation_map(scenes, "Kubernetes", llm_complete_fn=fake_llm)
    assert pm["CrashLoopBackOff"] == "क्रैश लूप बैक ऑफ़"
    set_dynamic_pronunciations(pm)
    try:
        spoken = _normalize_hinglish_for_hindi_tts("Aaj CrashLoopBackOff aur Parquet samjho.")
        assert "क्रैश लूप बैक ऑफ़" in spoken
        assert "पारके" in spoken
    finally:
        set_dynamic_pronunciations({})


def test_pacing_broll_cuts_splits_long_scenes_and_zooms_frames():
    scenes = [
        {"title": "Short Hook", "duration": 3.2, "narration": "Fast hook."},
        {"title": "Long SQL Scene", "duration": 7.6, "narration": "Detailed UNDROP query.", "visual_data": {"code_line": "UNDROP TABLE orders;"}},
    ]
    info = plan_pacing_broll_cuts(scenes, "Snowflake", min_cut_sec=6.0, llm_complete_fn=None)
    assert info["cuts_added"] == 1
    assert info["scenes"] == [2]
    assert "pacing_cuts" not in scenes[0]
    assert len(scenes[1]["pacing_cuts"]) == 2
    assert scenes[1]["pacing_cuts"][1]["focus"] == "code"

    with tempfile.TemporaryDirectory() as td:
        fdir = Path(td)
        for i in range(10):
            im = Image.new("RGB", (360, 640), (10, 15, 30))
            dr = ImageDraw.Draw(im)
            dr.rectangle((60, 200, 300, 420), fill=(56, 189, 248))
            im.save(fdir / f"frame_{i:04d}.jpg", quality=90)
        before_bytes = (fdir / "frame_0009.jpg").read_bytes()
        changed = apply_broll_cuts_to_frame_dir(fdir, scenes[1]["pacing_cuts"])
        assert changed >= 4
        assert (fdir / "frame_0009.jpg").read_bytes() != before_bytes


def test_vision_qa_catches_blank_frame_and_accepts_rich_frame():
    with tempfile.TemporaryDirectory() as td:
        blank_p = Path(td) / "blank.jpg"
        Image.new("RGB", (360, 640), (5, 8, 17)).save(blank_p)
        qa_b = critique_scene_frame_with_vision(blank_p, {"title": "Empty"}, "Topic", api_key="")
        assert not qa_b["ok"] and qa_b["score"] <= 30

        rich_p = Path(td) / "rich.jpg"
        im = Image.new("RGB", (360, 640), (7, 11, 22))
        dr = ImageDraw.Draw(im)
        dr.rounded_rectangle((40, 140, 320, 460), radius=24, fill=(20, 45, 90), outline=(56, 189, 248), width=4)
        dr.ellipse((110, 230, 250, 370), fill=(168, 85, 247))
        im.save(rich_p)
        qa_r = critique_scene_frame_with_vision(rich_p, {"title": "Rich"}, "Topic", api_key="")
        assert qa_r["ok"] and qa_r["score"] >= 70


def test_generate_cover_thumbnail_outputs_crisp_1080x1920_jpeg():
    with tempfile.TemporaryDirectory() as td:
        hero = Path(td) / "hero.jpg"
        out = Path(td) / "cover.jpg"
        im = Image.new("RGB", (540, 960), (9, 14, 28))
        ImageDraw.Draw(im).rounded_rectangle((80, 260, 460, 700), radius=30, fill=(30, 58, 138), outline=(56, 189, 248), width=6)
        im.save(hero)
        res = generate_cover_thumbnail(hero, out, "Snowflake DELETE Recovery", hook_headline="10M ROWS WIPED?", badge_text="SNOWFLAKE 3D", accent_hex="#f43f5e", watermark="@MangeshDataAI")
        assert res.is_file() and res.stat().st_size > 15000
        with Image.open(res) as cov:
            assert cov.size == (1080, 1920)


def test_validator_blocks_static_raster_images_in_video_scenes():
    from core.html25d_engines import validate_engine_code

    base = (
        "(function(){var d; window.__npHljsSetup=function(h,w,ht){if(!h)return;h.innerHTML='';"
        "d=document.createElement('div');d.textContent='SQL';d.style.cssText='color:#fff;font-size:24px;';"
        "h.appendChild(d);window.__npHljs(0.5);};window.__npHljs=function(p){if(d)d.style.opacity=String(p);};})();"
    )
    assert validate_engine_code("hljs", base, strict=True)[0]
    for bad in (
        base.replace("'SQL'", "'<img src=\"x.png\">'"),
        base.replace("'SQL'", "'data:image/png;base64,AAA'"),
        base + "\nvar _i = new Image();",
    ):
        ok, msg = validate_engine_code("hljs", bad, strict=True)
        assert not ok and "image" in msg.lower(), f"Failed to block static image: {bad}"


def test_emotional_mood_palette_shifts_hook_solution_summary():
    from core.ai_creator_suite import apply_emotional_mood_palette

    scenes = [
        {"role": "hook", "title": "Prod Table Deleted!", "narration": "Someone wiped orders.", "visual_data": {}},
        {"role": "content", "title": "Partition Lag Spike", "narration": "Slow consumer bottleneck.", "visual_data": {}},
        {"role": "content", "title": "UNDROP Instant Fix", "narration": "Restore table safely.", "visual_data": {}},
        {"role": "summary", "title": "Golden Checklist", "narration": "Remember these rules.", "visual_data": {}},
    ]
    moods = apply_emotional_mood_palette(scenes, "Snowflake Recovery")
    assert moods == ["TENSION", "FRICTION", "SOLUTION", "AUTHORITY"]
    # Every scene has a distinct accent color matching its emotional arc!
    accents = [s["visual_data"]["accent"] for s in scenes]
    assert len(set(accents)) == 4


def test_motion_choreography_assigns_distinct_physics_curves():
    from core.ai_creator_suite import apply_emotional_mood_palette, assign_motion_choreography

    scenes = [
        {"role": "hook", "title": "Crash Alert", "narration": "Outage!", "visual_data": {}},
        {"role": "content", "title": "SQL Query Fix", "narration": "Fix query.", "visual_data": {"code_line": "UNDROP TABLE t;"}},
        {"role": "content", "title": "Pipeline Flow", "narration": "Data streams.", "visual_data": {}},
        {"role": "summary", "title": "Recap", "narration": "Stay safe.", "visual_data": {}},
    ]
    apply_emotional_mood_palette(scenes, "Topic")
    curves = assign_motion_choreography(scenes)
    assert curves == ["spring_snap", "crisp_step", "fluid_bezier", "settle_glide"]
    assert "cubic-bezier" in scenes[0]["motion_curve"]["bezier"]


def test_code_diff_animator_builds_before_after_morph():
    from core.ai_creator_suite import detect_and_build_code_diff

    scenes = [
        {"title": "Buggy DELETE", "narration": "No WHERE clause!", "visual_data": {"code_line": "DELETE FROM prod_orders;"}},
        {"title": "Heavy SELECT", "narration": "Slow scan.", "visual_data": {"code_line": "SELECT * FROM events;"}},
    ]
    n = detect_and_build_code_diff(scenes, "SQL Safety", llm_complete_fn=None)
    assert n == 2
    assert "WHERE" in scenes[0]["visual_data"]["code_diff"]["after"]
    assert "SELECT *" in scenes[1]["visual_data"]["code_diff"]["before"]
    assert "SELECT id" in scenes[1]["visual_data"]["code_diff"]["after"]


def test_word_trigger_map_uses_exact_whisper_timestamps():
    from core.ai_creator_suite import build_word_trigger_map

    scenes = [
        {
            "start_time": 10.0, "end_time": 14.0, "duration": 4.0,
            "narration": "Always check WHERE and run UNDROP fast.",
            "visual_data": {"title": "Recovery", "blocks": ["WHERE", "UNDROP"]},
        }
    ]
    words = [
        {"word": "Always", "start": 10.2},
        {"word": "WHERE", "start": 11.0},
        {"word": "UNDROP", "start": 13.0},
    ]
    cnt = build_word_trigger_map(scenes, word_timestamps=words)
    assert cnt == 2
    trigs = scenes[0]["visual_data"]["word_triggers"]
    assert trigs[0]["word"].upper() == "WHERE" and abs(trigs[0]["p"] - 0.25) < 0.01 and trigs[0]["source"] == "whisper"
    assert trigs[1]["word"].upper() == "UNDROP" and abs(trigs[1]["p"] - 0.75) < 0.01


def test_visual_topology_fx_never_repeats_across_scenes_or_videos():
    from core.ai_creator_suite import assign_visual_topology_and_fx

    def _make_scenes():
        return [
            {"role": "hook", "title": "Kafka Lag Outage", "narration": "Consumer lag spiked.", "visual_data": {"title": "Kafka Lag Outage"}},
            {"role": "content", "title": "Partition Architecture", "narration": "Brokers and layers.", "visual_data": {"title": "Partition Architecture"}},
            {"role": "content", "title": "Fix SQL Offset", "narration": "Tune SQL query.", "visual_data": {"title": "Fix SQL Offset", "code_line": "SELECT * FROM offsets;"}},
            {"role": "content", "title": "Before vs After", "narration": "Compare speed.", "visual_data": {"title": "Before vs After", "metrics": [{"label": "Before", "value": 900, "unit": "ms"}, {"label": "After", "value": 80, "unit": "ms"}]}},
            {"role": "content", "title": "Stream Flow Pipeline", "narration": "ETL DAG lineage.", "visual_data": {"title": "Stream Flow Pipeline"}},
            {"role": "content", "title": "Security RBAC Shield", "narration": "Encrypt PII data.", "visual_data": {"title": "Security RBAC Shield"}},
            {"role": "content", "title": "Retry Config", "narration": "Timeout backoff.", "visual_data": {"title": "Retry Config"}},
            {"role": "summary", "title": "Golden Checklist", "narration": "Final stack recap.", "visual_data": {"title": "Golden Checklist"}},
        ]

    s1 = _make_scenes()
    p1 = assign_visual_topology_and_fx(s1, "Apache Kafka Consumer Lag", variation_seed=0)
    topos1 = [x["topology"] for x in p1]
    assert len(set(topos1)) == 8, f"Expected 8 unique topologies, got {topos1}"
    for key in ("entry_transition", "visual_effect", "motion_style"):
        vals = [x[key] for x in p1]
        for i in range(len(vals) - 1):
            assert vals[i] != vals[i + 1], f"Adjacent duplicate {key}: {vals}"
    assert any("pipe" in o.lower() or "packet" in o.lower() or "partition" in o.lower() for o in p1[0]["svg_objects"])

    # Different video / variation must produce a genuinely different sequence
    s2 = _make_scenes()
    p2 = assign_visual_topology_and_fx(s2, "Kubernetes Pod CrashLoopBackOff", variation_seed=2)
    assert [x["topology"] for x in p2] != topos1 or [x["entry_transition"] for x in p2] != [x["entry_transition"] for x in p1]


def test_html_harness_includes_transitions_fx_and_anti_duplicate_css():
    from core.web_generative_engine import _wrap_custom_html

    doc = _wrap_custom_html(
        '<div class="scene"><h1 class="title">Test</h1></div>',
        540, 960,
        extra_codes={"autoanimate": "window.__npAutoanimateSetup=function(){};window.__npAutoanimate=function(){};"},
        entry_transition="wipe_up_blur",
        visual_effect="spotlight_beam",
        word_triggers=[{"word": "RBAC", "p": 0.4}],
    )
    assert "window.__npApplyTransition" in doc
    assert "window.__npDrawPath" in doc
    assert "window.__npEase" in doc
    assert "window.__npWordPulse" in doc
    assert ".np-engine-layer h1{display:none!important;}" in doc
    assert "[data-nanopro-d3-host]>svg" in doc
    assert "[data-nanopro-vis-host] svg:not([data-full-svg]):not(.recharts-surface)" in doc
    assert "[data-nanopro-vis-host]>svg" not in doc
    assert "wipe_up_blur" in doc and "spotlight_beam" in doc



