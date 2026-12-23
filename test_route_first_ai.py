"""Unit tests for Route-First -> AI Writes Final Engine pipeline & strict JS/Blender validation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.blender_engine import _validate_blender_script_reason, author_blender_script
from core.html25d_engines import (
    ALL_ENGINE_KEYS,
    apply_auto_mix_routing,
    author_active_engines_for_timeline,
    author_scene_engines_batch,
    enrich_timeline_engines,
    validate_engine_code,
)


def _valid_hljs_js(marker: str = "PROD SQL") -> str:
    return (
        "(function(){\n"
        f"  var label = {json.dumps(marker)};\n"
        "  var box;\n"
        "  window.__npHljsSetup = function(host, w, h) {\n"
        "    host.innerHTML = '';\n"
        "    box = document.createElement('div');\n"
        "    box.style.cssText = 'position:absolute;left:6%;right:6%;top:22%;color:#f8fafc;font:700 26px monospace;';\n"
        "    box.textContent = label;\n"
        "    host.appendChild(box);\n"
        "    window.__npHljs(0.55);\n"
        "  };\n"
        "  window.__npHljs = function(p) {\n"
        "    if (box) box.style.opacity = String(0.35 + 0.65 * p);\n"
        "  };\n"
        "})();"
    )


def test_strict_js_validator_blocks_unsafe_and_syntax_errors():
    ok, msg = validate_engine_code("hljs", _valid_hljs_js(), strict=True)
    assert ok, f"Expected valid JS, got: {msg}"

    # Too short
    assert not validate_engine_code("hljs", "window.__npHljs=function(){};", strict=True)[0]
    # Forbidden timer
    bad_raf = _valid_hljs_js() + "\nrequestAnimationFrame(function(){});"
    ok_r, msg_r = validate_engine_code("hljs", bad_raf, strict=True)
    assert not ok_r and "requestAnimationFrame" in msg_r
    # Forbidden external URL
    bad_url = _valid_hljs_js("https://evil.example/x.js")
    assert not validate_engine_code("hljs", bad_url, strict=True)[0]
    # Broken JS syntax (caught by node --check)
    bad_syn = _valid_hljs_js().replace("host.appendChild(box);", "host.appendChild(box;;")
    ok_s, msg_s = validate_engine_code("hljs", bad_syn, strict=True)
    assert not ok_s, "Expected syntax error to be rejected"


def test_author_batch_includes_director_cut_and_retries_once():
    sc = {
        "role": "content",
        "title": "UNDROP Recovery",
        "narration": "Run UNDROP TABLE to recover prod orders immediately.",
        "visual_data": {
            "title": "UNDROP Recovery",
            "blocks": ["UNDROP", "Metadata", "Restored"],
            "code_line": "UNDROP TABLE prod_orders;",
            "director_cut": "Split terminal showing 0 rows before UNDROP turning green 4.8M rows after.",
        },
        "html_card_data": {},
    }
    calls = []

    def fake_llm(prompt, temperature=0.25):
        calls.append(prompt)
        if len(calls) == 1:
            assert "Split terminal showing 0 rows before UNDROP" in prompt
            return json.dumps({"engines": {"hljs": _valid_hljs_js() + "\nrequestAnimationFrame(x);"}})
        assert "FIX PREVIOUS VALIDATION ERROR" in prompt
        assert "requestAnimationFrame" in prompt
        return json.dumps({"engines": {"hljs": _valid_hljs_js("UNDROP FIXED")}})

    res = author_scene_engines_batch(sc, "Snowflake DELETE", ["hljs"], fake_llm, idx=1, strict_validation=True)
    assert len(calls) == 2
    assert res["hljs"] == "ai"
    assert sc["html_card_data"]["engine_source_hljs"] == "ai"
    assert "UNDROP FIXED" in sc["html_card_data"]["hljs"]
    assert "engine_author_error_hljs" not in sc["html_card_data"]


def test_author_batch_honest_fallback_records_reason():
    sc = {"role": "content", "title": "Fail Case", "visual_data": {"title": "Fail Case"}, "html_card_data": {}}
    res = author_scene_engines_batch(
        sc, "Topic", ["hljs"], lambda *a, **kw: "not json at all", idx=0, strict_validation=True
    )
    assert res["hljs"] == "local_adapter"
    assert sc["html_card_data"]["engine_source_hljs"] == "local_adapter"
    assert sc["html_card_data"].get("engine_author_error_hljs")


def test_route_first_authors_exact_final_engine_and_preserves_ai_and_user():
    scenes = [
        {"role": "hook", "title": "Kafka Spike", "narration": "Lag exploded", "visual_data": {"title": "Kafka Spike", "director_cut": "Red spike alerting consumer lag"}},
        {"role": "content", "title": "Consumer Tuning SQL", "narration": "Tune fetch bytes", "visual_data": {"title": "Consumer Tuning SQL", "code_line": "ALTER CONFIG fetch.min.bytes=1024;"}},
        {"role": "content", "title": "Latency Benchmark", "narration": "Before vs after", "visual_data": {"title": "Latency Benchmark", "metrics": [{"label": "Before", "value": 800, "unit": "ms"}, {"label": "After", "value": 110, "unit": "ms"}]}},
        {"role": "summary", "title": "Kafka Checklist", "narration": "Monitor offsets", "visual_data": {"title": "Kafka Checklist"}},
    ]
    # STEP 1: Route FIRST
    apply_auto_mix_routing(scenes, "Apache Kafka Consumer Lag", blender_available=False)
    routed_keys = [s["html_card_data"]["active_engines"][0] for s in scenes]

    # Mark Scene 4 as user-edited to verify it is NEVER overwritten
    u_key = routed_keys[3]
    scenes[3]["html_card_data"][u_key] = "// user custom\n" + _valid_hljs_js("USER").replace("Hljs", u_key.title())
    scenes[3]["html_card_data"][f"engine_source_{u_key}"] = "user"
    scenes[3]["visual_data"][f"engine_source_{u_key}"] = "user"

    requested_keys = []

    def fake_llm(prompt, temperature=0.25):
        # Extract requested engine key from prompt REQUIRED ENGINES line
        for k in routed_keys:
            if f'- "{k}":' in prompt:
                requested_keys.append(k)
                spec_name = {"hljs": "Hljs", "typed": "Typed", "glsl": "Glsl", "magicui": "Magicui",
                             "autoanimate": "Autoanimate", "rough": "Rough", "echarts": "Echarts",
                             "d3": "D3", "chartjs": "Chartjs", "plotly": "Plotly", "tremor": "Tremor",
                             "oplot": "Oplot", "simpleicons": "Simpleicons", "skillicons": "Skillicons",
                             "lucide": "Lucide"}.get(k, k.title())
                js = (
                    "(function(){\n"
                    f"  var el; window.__np{spec_name}Setup = function(host, w, h) {{\n"
                    "    host.innerHTML = ''; el = document.createElement('div');\n"
                    f"    el.textContent = 'AI UNIQUE {k}'; el.style.cssText = 'position:absolute;top:24%;left:8%;color:#fff;font-size:28px;';\n"
                    f"    host.appendChild(el); window.__np{spec_name}(0.55);\n"
                    f"  }}; window.__np{spec_name} = function(p) {{ if (el) el.style.opacity = String(0.4 + 0.6*p); }};\n"
                    "})();"
                )
                return json.dumps({"engines": {k: js}})
        return "{}"

    # STEP 2: AI writes exact final routed engine for every non-user scene
    summary = author_active_engines_for_timeline(scenes, "Apache Kafka Consumer Lag", fake_llm, blender_available=False)
    assert summary["total"] == 4
    assert summary["user_count"] == 1
    assert summary["ai_count"] == 3
    assert summary["fallback_count"] == 0
    assert requested_keys == routed_keys[:3]

    # STEP 3: Filling idle tabs must NOT overwrite AI-authored or User-edited active engines!
    enrich_timeline_engines(scenes, "Apache Kafka Consumer Lag", llm_complete_fn=None, mode="all")
    for i in range(3):
        ek = routed_keys[i]
        assert scenes[i]["html_card_data"][f"engine_source_{ek}"] == "ai"
        assert f"AI UNIQUE {ek}" in scenes[i]["html_card_data"][ek]
    assert scenes[3]["html_card_data"][f"engine_source_{u_key}"] == "user"
    assert len([k for k in ALL_ENGINE_KEYS if scenes[0]["html_card_data"].get(k)]) == len(ALL_ENGINE_KEYS)


def test_blender_author_includes_director_cut_and_retries_once():
    sc = {
        "title": "3D Vault",
        "narration": "Encrypt data with AES-256 vault.",
        "visual_data": {"title": "3D Vault", "director_cut": "Crystal vault door locking with emerald shield glow."},
        "html_card_data": {},
    }
    ok_bad, reason_bad = _validate_blender_script_reason("import bpy\nscene.render.engine = 'BLENDER_EEVEE_NEXT'\n" + ("# x\n" * 50))
    assert not ok_bad and "BLENDER_EEVEE_NEXT" in reason_bad

    calls = []

    def fake_bl_llm(prompt, temperature=0.3):
        calls.append(prompt)
        if len(calls) == 1:
            assert "Crystal vault door locking" in prompt
            return json.dumps({"blender_py": "import bpy\n# bad engine\nscene.render.engine = 'BLENDER_EEVEE_NEXT'\n" + ("x=1\n" * 45)})
        assert "FIX PREVIOUS VALIDATION ERROR" in prompt
        return json.dumps({
            "blender_py": (
                "import bpy, os\n"
                "# custom ai vault 3d\n"
                "scene = bpy.context.scene\n"
                "scene.render.engine = 'BLENDER_EEVEE'\n"
                "scene.render.resolution_x = 540\n"
                "scene.render.resolution_y = 960\n"
                "print('NP_FRAME_DONE 1 1', flush=True)\n"
            )
        })

    code, src = author_blender_script(sc, "AES-256 Vault", llm_complete_fn=fake_bl_llm, idx=0, allow_raw_ai_bpy=True)
    assert len(calls) == 2
    assert src == "ai"
    assert "custom ai vault 3d" in code


def test_author_batch_escalates_on_empty_code_via_validator_and_prefer_strong():
    sc = {"role": "summary", "title": "Recap", "visual_data": {"title": "Recap"}, "html_card_data": {}}
    seen_strong = []

    def fake_llm(prompt, temperature=0.25, validator=None, prefer_strong=False):
        seen_strong.append(bool(prefer_strong))
        if not prefer_strong:
            empty_json = json.dumps({"engines": {"simpleicons": ""}})
            assert validator is not None and not validator(empty_json)
            return empty_json
        good_json = json.dumps({"engines": {"simpleicons": _valid_hljs_js("STACK AI").replace("Hljs", "Simpleicons")}})
        assert validator is not None and validator(good_json)
        return good_json

    res = author_scene_engines_batch(
        sc, "Kafka Recap", ["simpleicons"], fake_llm, idx=3, allow_local_fallback=False, strict_validation=True
    )
    assert seen_strong == [False, True]
    assert res["simpleicons"] == "ai"
    assert sc["html_card_data"]["engine_source_simpleicons"] == "ai"


def test_author_active_escalates_niche_engine_to_ai_before_ever_failing():
    scenes = [
        {
            "role": "summary",
            "title": "Stack Summary",
            "visual_data": {"title": "Stack Summary", "active_engines": ["simpleicons"]},
            "html_card_data": {"active_engines": ["simpleicons"]},
        }
    ]

    def fake_llm(prompt, temperature=0.25, validator=None, prefer_strong=False):
        if '- "simpleicons":' in prompt:
            return json.dumps({"engines": {"simpleicons": ""}})
        for alt, nm in (
            ("autoanimate", "Autoanimate"), ("rough", "Rough"), ("hljs", "Hljs"),
            ("typed", "Typed"), ("magicui", "Magicui"), ("d3", "D3"),
        ):
            if f'- "{alt}":' in prompt:
                return json.dumps({"engines": {alt: _valid_hljs_js(f"ESC {alt}").replace("Hljs", nm)}})
        return "{}"

    summary = author_active_engines_for_timeline(
        scenes, "Kafka Stack", fake_llm,
        allow_local_fallback=False, allow_engine_escalation=True,
    )
    assert summary["ai_count"] == 1
    assert summary["fallback_count"] == 0
    new_ek = scenes[0]["html_card_data"]["active_engines"][0]
    assert new_ek != "simpleicons"
    assert scenes[0]["html_card_data"][f"engine_source_{new_ek}"] == "ai"


def test_strict_mode_blocks_template_fallback_loudly():
    scenes = [
        {
            "role": "content",
            "title": "Offline Test",
            "visual_data": {"title": "Offline Test", "active_engines": ["hljs"]},
            "html_card_data": {"active_engines": ["hljs"]},
        }
    ]
    try:
        author_active_engines_for_timeline(
            scenes, "Offline", lambda *a, **kw: "broken",
            allow_local_fallback=False, allow_engine_escalation=True,
        )
        raise AssertionError("Expected RuntimeError when strict AI mode cannot author a scene")
    except RuntimeError as exc:
        assert "Strict 100% AI Visuals blocked template fallback" in str(exc)


def test_pipeline_strict_ai_guard_blocks_template_into_mp4():
    import core.new_nanopro_flow as _nf
    from webstudio.pipeline import render_reel

    orig_llm = _nf._llm_complete_raw_json
    _nf._llm_complete_raw_json = lambda *a, **kw: ""
    try:
        tl = {
            "topic": "Kafka Lag",
            "studio_renderer_mode": "advance_50",
            "require_ai_visuals": True,
            "scenes": [
                {
                    "role": "hook",
                    "title": "Lag Spike",
                    "duration": 3.0,
                    "visual_data": {"title": "Lag Spike", "active_engines": ["hljs"], "engine_source_hljs": "local_adapter", "hljs": "// template"},
                    "html_card_data": {"active_engines": ["hljs"], "engine_source_hljs": "local_adapter", "hljs": "// template"},
                }
            ],
        }
        try:
            render_reel(lambda **_kw: None, tl)
            raise AssertionError("Expected RuntimeError blocking template fallback MP4 render")
        except RuntimeError as exc:
            assert "Strict 100% AI Visuals blocked template fallback" in str(exc)
    finally:
        _nf._llm_complete_raw_json = orig_llm


def test_blender_heavy_mode_routes_75pct_or_more_and_keeps_code_and_metrics():
    scenes = [
        {"role": "hook", "title": "Prod Outage", "narration": "Outage hit."},
        {"role": "content", "title": "Architecture Flow", "narration": "Data flows through warehouse."},
        {"role": "content", "title": "SQL Query Fix", "narration": "Run UNDROP SQL query.", "visual_data": {"code_line": "UNDROP TABLE orders;"}},
        {"role": "content", "title": "Latency Benchmark", "narration": "Before vs after", "visual_data": {"metrics": [{"label": "Before", "value": 900, "unit": "ms"}, {"label": "After", "value": 110, "unit": "ms"}]}},
        {"role": "content", "title": "Security Shield", "narration": "Encrypt PII with AES-256."},
        {"role": "content", "title": "Governance Audit", "narration": "RBAC and audit trail."},
        {"role": "content", "title": "Monitoring Alerts", "narration": "Real-time anomaly alerts."},
        {"role": "summary", "title": "Golden Checklist", "narration": "Final recap rules."},
    ]
    res = apply_auto_mix_routing(scenes, "Warehouse Security", blender_available=True, blender_mode="heavy")
    assert res["blender_mode"] == "heavy"
    assert res["blender_scenes"] == 6, f"Expected 6/8 (75%) Blender scenes, got {res['blender_scenes']}"
    assert scenes[2]["html_card_data"]["active_engines"][0] in ("hljs", "typed")
    assert scenes[3]["html_card_data"]["active_engines"][0] in ("echarts", "d3", "chartjs", "plotly", "tremor", "oplot")
    assert scenes[0]["html_card_data"]["active_engines"] == ["blender_py"]
    assert scenes[7]["html_card_data"]["active_engines"] == ["blender_py"]


def test_blender_full_mode_routes_100pct_with_distinct_adjacent_layouts():
    scenes = [{"role": "hook" if i == 0 else ("summary" if i == 7 else "content"), "title": f"Step {i+1}", "narration": f"Detail {i+1}"} for i in range(8)]
    res = apply_auto_mix_routing(scenes, "Kafka Architecture", blender_available=True, blender_mode="full")
    assert res["blender_scenes"] == 8
    layouts = [s["blender_layout"] for s in scenes]
    for i in range(len(layouts) - 1):
        assert layouts[i] != layouts[i + 1], f"Adjacent duplicate Blender layout at {i}: {layouts}"


def test_blender_validator_blocks_removed_blender53_apis():
    pad = "# line\n" * 40
    for bad_snippet in (
        "scene.eevee.use_bloom = True",
        "scene.eevee.shadow_method = 'ESM'",
        "bsdf.inputs['Clearcoat'].default_value = 0.2",
        "bsdf.inputs['Specular'].default_value = 0.5",
        "bsdf.inputs['Subsurface'].default_value = 0.1",
    ):
        ok, _ = _validate_blender_script_reason(f"import bpy\n# render\n{bad_snippet}\n{pad}")
        assert not ok, f"Validator failed to block removed API: {bad_snippet}"


def test_blender_default_is_ai_directed_3d_studio():
    sc = {
        "role": "content",
        "title": "Snowflake Time Travel",
        "narration": "Recover dropped table instantly.",
        "visual_data": {"title": "Snowflake Time Travel", "blocks": ["A", "B", "C", "D"]},
        "html_card_data": {},
    }

    def fake_dir(prompt, temperature=0.45):
        return json.dumps({
            "blender_layout": "vs_split_3d",
            "blender_camera": "whip_pan",
            "accent": "#10b981",
            "secondary": "#f59e0b",
            "blocks": ["Time Travel", "90 Days", "Fail-safe", "7 Days"],
        })

    code, src = author_blender_script(sc, "Snowflake Recovery", llm_complete_fn=fake_dir, idx=2)
    assert src == "ai_directed_3d"
    assert sc["blender_layout"] == "vs_split_3d"
    assert sc["blender_camera"] == "whip_pan"
    assert "Time Travel" in code and "vs_split_3d" in code and "whip_pan" in code



