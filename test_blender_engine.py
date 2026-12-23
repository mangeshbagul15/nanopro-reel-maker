"""Unit tests for local Blender 5.3 (bpy) detection, authoring & cancellation."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.blender_engine import (
    _validate_blender_script,
    author_blender_script,
    detect_blender,
    generate_local_blender_script,
)
import core.new_nanopro_flow as flow


def test_detect_blender_returns_live_schema():
    info = detect_blender(force_refresh=True)
    for key in ("available", "path", "version", "engine", "detail", "checked_at"):
        assert key in info
    assert isinstance(info["available"], bool)


def test_local_blender_script_is_valid_python_and_blender53_safe():
    sc = {
        "title": "Kafka -> Spark -> Snowflake",
        "visual_data": {
            "title": "Kafka -> Spark -> Snowflake",
            "blocks": ["Kafka", "Spark", "Snowflake", "BI"],
            "accent": "#38bdf8",
        },
    }
    code = generate_local_blender_script(sc, "Kafka Streaming Pipeline", 0)
    ast.parse(code)
    assert "BLENDER_EEVEE" in code
    assert "BLENDER_EEVEE_NEXT" not in code
    assert "NP_FRAME_DONE" in code
    assert _validate_blender_script(code) is True


def test_author_blender_script_prefers_ai_and_falls_back():
    sc = {"title": "AI RAG Pipeline", "visual_data": {"title": "AI RAG Pipeline", "blocks": ["Docs", "Embed", "Vector"]}}

    def fake_ai(prompt, temperature=0.25):
        assert "AI RAG Pipeline" in prompt
        assert "SYNCED STUDIO SETTINGS" in prompt
        return json.dumps({
            "blender_py": (
                "import bpy, os\n# custom ai script for rag pipeline\n"
                "scene = bpy.context.scene\nscene.render.engine = 'BLENDER_EEVEE'\n"
                "scene.render.resolution_x = 540\nscene.render.resolution_y = 960\nprint('render ready')\n"
            )
        })

    code, src = author_blender_script(
        sc, "AI RAG", settings_ctx={"duration_mode": "ai", "language": "Hindi"}, llm_complete_fn=fake_ai, idx=0, allow_raw_ai_bpy=True
    )
    assert src == "ai"
    assert "custom ai script" in code
    assert sc["html_card_data"]["engine_source_blender_py"] == "ai"

    sc2 = {"title": "Fallback Test", "visual_data": {"title": "Fallback Test"}}
    code2, src2 = author_blender_script(sc2, "Fallback", llm_complete_fn=lambda *a, **kw: "bad json", idx=1, allow_raw_ai_bpy=True)
    assert src2 == "local_adapter"
    assert _validate_blender_script(code2)


def test_sync_html_card_data_preserves_blender_py():
    scene = {"role": "content", "title": "S1", "html_card_data": {}}
    vd = {
        "title": "S1",
        "html": "<section>ok</section>",
        "css": ".a{}",
        "svg": "<svg></svg>",
        "blender_py": "import bpy\n# keep me\n",
        "ai_authored_blender_py": True,
        "engine_source_blender_py": "ai",
        "active_engines": ["blender_py"],
    }
    hcd = flow._sync_html_card_data(scene, vd)
    assert hcd["blender_py"] == vd["blender_py"]
    assert hcd["engine_source_blender_py"] == "ai"
    assert "blender_py" in hcd["active_engines"]


def test_auto_mix_routing_assigns_creator_formula():
    from core.html25d_engines import apply_auto_mix_routing

    chart_set = {"echarts", "d3", "chartjs", "plotly", "tremor", "oplot"}
    scenes = [
        {"role": "hook", "title": "Kafka Hook", "narration": "Intro hook"},
        {"role": "content", "title": "SQL Query Fix", "narration": "Write SQL query code"},
        {
            "role": "content",
            "title": "Speed vs Cost Benchmark",
            "narration": "Compare latency metric",
            "visual_data": {
                "metrics": [
                    {"label": "Before", "value": 800, "unit": "ms"},
                    {"label": "After", "value": 120, "unit": "ms"},
                ]
            },
        },
        {"role": "content", "title": "Kafka Spark Architecture Pipeline", "narration": "Data pipeline flow"},
        {"role": "summary", "title": "Recap Stack", "narration": "Final takeaway"},
    ]
    res = apply_auto_mix_routing(scenes, "Kafka SQL Pipeline", blender_available=True, max_blender_scenes=2)
    assert res["blender_scenes"] == 2
    assert scenes[0]["html_card_data"]["active_engines"] == ["blender_py"]
    assert scenes[1]["html_card_data"]["active_engines"][0] in ("hljs", "typed", "magicui", "autoanimate", "rough")
    assert scenes[2]["html_card_data"]["active_engines"][0] in chart_set
    assert scenes[3]["html_card_data"]["active_engines"] == ["blender_py"]
    assert scenes[4]["html_card_data"]["active_engines"][0] in ("simpleicons", "skillicons", "lucide", "glsl")

    # Strict numeric gate: same benchmark title WITHOUT numeric metrics must never get a chart engine
    scenes_nometrics = [dict(s, visual_data={}, html_card_data={}) for s in scenes]
    apply_auto_mix_routing(scenes_nometrics, "Kafka SQL Pipeline", blender_available=False, max_blender_scenes=2)
    assert scenes_nometrics[2]["html_card_data"]["active_engines"][0] not in chart_set

    # Cloud fallback (blender unavailable) must never assign blender_py
    scenes_cloud = [dict(s, visual_data=dict(s.get("visual_data") or {}), html_card_data={}) for s in scenes]
    res_cloud = apply_auto_mix_routing(scenes_cloud, "Kafka SQL Pipeline", blender_available=False, max_blender_scenes=2)
    assert res_cloud["blender_scenes"] == 0
    assert "blender_py" not in scenes_cloud[0]["html_card_data"]["active_engines"]
