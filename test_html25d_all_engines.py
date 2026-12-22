"""Regression tests for NanoPro HTML 2.5D 45-engine pipeline."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.html25d_engines import (
    ALL_ENGINE_KEYS,
    CORE_ENGINE_KEYS,
    ENGINE_SPECS,
    EXTRA_ENGINE_KEYS,
    enrich_scene_engines,
    enrich_timeline_engines,
    generate_local_engine_code,
    select_recommended_engines,
)
import core.new_nanopro_flow as flow
import core.web_generative_engine as wge


def test_engine_registry_matches_renderer_and_flow():
    assert len(CORE_ENGINE_KEYS) == 4
    assert len(EXTRA_ENGINE_KEYS) == 41
    assert len(ALL_ENGINE_KEYS) == 45
    assert set(EXTRA_ENGINE_KEYS) == set(wge._EXTRA_ENGINE_SPECS.keys())
    assert set(EXTRA_ENGINE_KEYS) == set(flow._EXTRA_ENGINE_KEYS)
    for k in ALL_ENGINE_KEYS:
        assert k in ENGINE_SPECS


def test_all_45_generators_are_deterministic_and_follow_contracts():
    sc = {
        "role": "content",
        "title": "Kafka -> Spark -> Snowflake",
        "narration": "Streaming data moves from Kafka through Spark into Snowflake.",
        "visual_data": {
            "title": "Kafka -> Spark -> Snowflake",
            "blocks": ["Kafka", "Spark", "Snowflake", "BI"],
            "metrics": [{"label": "Speed", "value": 92, "unit": "%"}],
        },
    }
    for k in ALL_ENGINE_KEYS:
        code = generate_local_engine_code(k, sc, "Kafka Streaming Pipeline", idx=0)
        assert len(code) >= 80, f"{k} too short"
        assert "requestAnimationFrame" not in code, f"{k} must stay deterministic"
        assert "Date.now(" not in code, f"{k} must stay deterministic"
        assert "setTimeout(" not in code, f"{k} must stay deterministic"
        if k == "canvas":
            assert "__npCanvas" in code
        else:
            name = ENGINE_SPECS[k]["name"]
            assert f"__np{name}Setup" in code and f"__np{name}" in code


def test_sync_html_card_data_preserves_all_engines_and_provenance():
    scene = {
        "role": "content",
        "title": "AI Pipeline",
        "html_card_data": {},
    }
    vd = {
        "title": "AI Pipeline",
        "html": "<section>hi</section>",
        "css": ".x{}",
        "svg": "<svg></svg>",
        "d3": "window.__npD3Setup=function(){};window.__npD3=function(p){};",
        "ai_authored_d3": True,
        "engine_source_d3": "ai",
        "mermaid": "window.__npMermaidSetup=function(){};window.__npMermaid=function(p){};",
        "ai_authored_mermaid": True,
        "engine_source_mermaid": "local_adapter",
        "active_engines": ["d3", "mermaid"],
    }
    hcd = flow._sync_html_card_data(scene, vd, lottie_data={"layers": []})
    assert hcd["d3"] == vd["d3"]
    assert hcd["ai_authored_d3"] is True
    assert hcd["engine_source_d3"] == "ai"
    assert hcd["mermaid"] == vd["mermaid"]
    assert hcd["engine_source_mermaid"] == "local_adapter"
    assert hcd["active_engines"] == ["d3", "mermaid"]
    # Refreshing again with empty vd must NOT wipe previously saved engine code
    hcd2 = flow._sync_html_card_data(scene, {"title": "AI Pipeline", "html": "<section>hi2</section>", "css": ".x{}", "svg": "<svg></svg>"})
    assert hcd2["d3"] == vd["d3"]
    assert hcd2["mermaid"] == vd["mermaid"]
    assert hcd2["active_engines"] == ["d3", "mermaid"]


def test_enrich_scene_prefers_ai_and_fills_gaps_with_local_adapter():
    scene = {
        "role": "content",
        "title": "Latency Benchmark",
        "visual_data": {"title": "Latency Benchmark", "blocks": ["API", "Cache", "DB", "CDN"]},
    }

    def fake_llm(prompt, temperature=0.25):
        return json.dumps({
            "engines": {
                "d3": "window.__npD3Setup=function(host,w,h){host.innerHTML='ai_d3';};window.__npD3=function(p){};"
            }
        })

    outcomes = enrich_scene_engines(
        scene, "API Caching", llm_complete_fn=fake_llm, idx=0, target_keys=["d3", "echarts"], allow_local_fallback=True
    )
    assert outcomes["d3"] == "ai"
    assert outcomes["echarts"] == "local_adapter"
    assert scene["html_card_data"]["engine_source_d3"] == "ai"
    assert scene["html_card_data"]["engine_source_echarts"] == "local_adapter"
    assert "ai_d3" in scene["html_card_data"]["d3"]
    assert scene["visual_data"]["d3"] == scene["html_card_data"]["d3"]


def test_enrich_timeline_all_mode_populates_all_45_tabs():
    scenes = [
        {"role": "hook", "title": "Intro", "visual_data": {"title": "Intro", "blocks": ["A", "B", "C", "D"]}},
        {"role": "content", "title": "Flow", "visual_data": {"title": "Flow", "blocks": ["X", "Y", "Z", "W"]}},
    ]
    summary = enrich_timeline_engines(scenes, "Data Engineering", llm_complete_fn=None, mode="all")
    assert summary["scenes"] == 2
    for s in scenes:
        hcd = s["html_card_data"]
        missing = [k for k in ALL_ENGINE_KEYS if not str(hcd.get(k) or "").strip()]
        assert not missing, f"Missing engines: {missing}"
        assert 1 <= len(hcd["active_engines"]) <= 3


def test_theatre_shim_is_included_in_runtime():
    rt = wge._engine_runtime_js("theatre")
    assert "window.Theatre" in rt and "getProject" in rt


def test_recommended_engines_vary_by_topic():
    s_chart = {"role": "content", "title": "Latency Benchmark vs Cost", "visual_data": {"title": "Latency Benchmark vs Cost"}}
    s_graph = {"role": "content", "title": "Microservice Network Mesh Graph", "visual_data": {"title": "Microservice Network Mesh Graph"}}
    assert select_recommended_engines(s_chart, "SQL Performance", 1, 3) != select_recommended_engines(s_graph, "Kubernetes Mesh", 2, 3)
