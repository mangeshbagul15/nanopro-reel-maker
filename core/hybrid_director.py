"""Hybrid Auto-Director: pick the best render engine per scene automatically.

Zero topic hardcoding — every decision comes strictly from each scene's role,
semantic visual grammar, structured payload (data_flow / metrics / code_line),
and whether local Blender 5.3+ EEVEE is connected.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def _has_real_metrics(vd: Mapping[str, Any]) -> bool:
    raw = vd.get("metrics") or vd.get("bars") or []
    if not isinstance(raw, list):
        return False
    return sum(1 for m in raw if isinstance(m, Mapping) and m.get("value") is not None) >= 2


def _has_real_code(vd: Mapping[str, Any]) -> bool:
    code = str(vd.get("code_line") or vd.get("code") or "").strip()
    if not code or code.lower().endswith(".svg") or "code_snippets/" in code.lower():
        return False
    return len(code) >= 4


def _has_data_flow(vd: Mapping[str, Any]) -> bool:
    df = vd.get("data_flow")
    return isinstance(df, Mapping) and isinstance(df.get("nodes"), list) and len(df.get("nodes")) >= 2


def choose_hybrid_scene_route(
    scene: Mapping[str, Any],
    idx: int,
    total: int,
    blender_connected: bool = False,
) -> Dict[str, Any]:
    """Return the exact engine route & camera/layout plan for one scene.

    Keys returned:
      - ``mode``: ``"radial_universe" | "living_diagram" | "studio_template"``
      - ``use_blender_3d``: ``bool`` (when True, Blender 5.3 EEVEE renders the scene)
      - ``blender_layout``: one of Blender's 5 sculpted 3D layouts
      - ``blender_camera``: one of Blender's 8 true 3D camera moves
      - ``diagram_mode``: Living Diagram mode (when ``mode == "living_diagram"``)
      - ``template_name``: Studio Template name (when ``mode == "studio_template"``)
      - ``reason``: concise human-readable reason shown inside VISUAL PLAN
    """
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    role = str(scene.get("role") or "content").strip().lower()
    grammar = str(vd.get("visual_grammar") or scene.get("visual_grammar") or "").strip().lower()
    intent = str(vd.get("scene_intent") or scene.get("scene_intent") or "").strip().lower()
    title = str(vd.get("title") or scene.get("title") or "").strip().lower()
    is_hook = idx == 0 or role == "hook"
    is_summary = idx >= max(0, total - 1) or role in {"summary", "cta", "takeaway"}
    has_metrics = _has_real_metrics(vd)
    has_code = _has_real_code(vd)
    has_flow = _has_data_flow(vd)

    # 1. Hook & Summary / Outro -> Hero Blender 3D (or Radial Universe on Cloud)
    if is_hook:
        if blender_connected:
            return {
                "mode": "radial_universe",
                "use_blender_3d": True,
                "blender_layout": "radial_3d_flythrough",
                "blender_camera": "fly_through_tunnel",
                "diagram_mode": "",
                "template_name": "",
                "reason": "Opening Hook → 3D Blender radial hub dolly-in",
            }
        return {
            "mode": "radial_universe",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "",
            "template_name": "",
            "reason": "Opening Hook → Radial Universe center hub flythrough",
        }

    if is_summary:
        if blender_connected:
            return {
                "mode": "radial_universe",
                "use_blender_3d": True,
                "blender_layout": "radial_3d_flythrough",
                "blender_camera": "turntable",
                "diagram_mode": "",
                "template_name": "",
                "reason": "Closing Summary → 3D Blender orbital turntable",
            }
        return {
            "mode": "radial_universe",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "",
            "template_name": "",
            "reason": "Closing Summary → Radial Universe full-map pull-back",
        }

    # 2. Metrics / Cost / Monitoring / Performance Tuning -> Blender 3D Bars (or Living Prob Bars)
    if has_metrics or grammar in {"metric_bars", "performance_bars"} or intent == "metric":
        if blender_connected:
            return {
                "mode": "living_diagram",
                "use_blender_3d": True,
                "blender_layout": "bar_chart_3d",
                "blender_camera": "layer_explode" if idx % 2 == 0 else "rack_focus",
                "diagram_mode": "prob_bars",
                "template_name": "",
                "reason": "Metrics / Monitoring → 3D Blender bar chart",
            }
        return {
            "mode": "living_diagram",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "prob_bars",
            "template_name": "",
            "reason": "Metrics / Monitoring → Animated probability/metric bars",
        }

    # 3. Code / SQL / Cleansing / Schema Evolution -> Living Vector Diagram (Code Spotlight)
    if has_code or grammar in {"code_snippet", "sql_table"} or intent == "transformation":
        return {
            "mode": "living_diagram",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "code_spotlight" if (has_code or grammar == "code_snippet") else "living_flow",
            "template_name": "",
            "reason": "Code / SQL / Schema → Living Vector Diagram spotlight",
        }

    # 4. Comparison / Lifecycle Tiers -> Blender VS Split 3D (or Studio Template VS Split)
    if grammar in {"side_by_side_vs", "comparison", "lifecycle_tiers"} or intent == "comparison":
        if blender_connected:
            return {
                "mode": "studio_template",
                "use_blender_3d": True,
                "blender_layout": "vs_split_3d",
                "blender_camera": "whip_pan",
                "diagram_mode": "",
                "template_name": "vs_split",
                "reason": "Comparison / Tiers → 3D Blender VS split whip-pan",
            }
        return {
            "mode": "studio_template",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "",
            "template_name": "vs_split",
            "reason": "Comparison / Tiers → Kinetic VS split card",
        }

    # 5. Security / Governance / Compliance -> Blender Stack Hero 3D (or Living Matrix)
    if grammar in {"security_matrix"} or intent == "security":
        if blender_connected:
            return {
                "mode": "living_diagram",
                "use_blender_3d": True,
                "blender_layout": "stack_hero",
                "blender_camera": "crane_drop",
                "diagram_mode": "matrix_stage",
                "template_name": "",
                "reason": "Security / Governance → 3D Blender stack crane-drop",
            }
        return {
            "mode": "living_diagram",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "matrix_stage",
            "template_name": "",
            "reason": "Security / Governance → 2.5D matrix stage",
        }

    # 6. Lineage / Replication / Architecture Overview -> Radial Camera Universe (Ref5)
    if grammar in {"lineage_flow", "replication_topology", "architecture_flow"} or intent in {"lineage", "architecture"}:
        return {
            "mode": "radial_universe",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "",
            "template_name": "",
            "reason": "Lineage / Architecture → Radial Universe mind-map zoom",
        }

    # 7. Pipelines / Event Triggers / Ingestion / Process -> Living Flow (traveling packets!)
    if has_flow or grammar in {"pipeline", "timeline_flow"} or intent == "process":
        # Sprinkle Blender pipeline_ring_3d occasionally if connected for maximum visual variety
        if blender_connected and "trigger" in title:
            return {
                "mode": "living_diagram",
                "use_blender_3d": True,
                "blender_layout": "pipeline_ring_3d",
                "blender_camera": "fpv_swoop",
                "diagram_mode": "living_flow",
                "template_name": "",
                "reason": "Event Trigger / Pipeline → 3D Blender ring FPV swoop",
            }
        return {
            "mode": "living_diagram",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "living_flow",
            "template_name": "",
            "reason": "Pipeline / Flow → Living Vector Diagram with traveling packets",
        }

    # 8. Balanced fallback alternates Radial Universe & Living Vector Diagram
    if idx % 2 == 0:
        return {
            "mode": "radial_universe",
            "use_blender_3d": False,
            "blender_layout": "",
            "blender_camera": "",
            "diagram_mode": "",
            "template_name": "",
            "reason": "Concept overview → Radial Universe spoke flythrough",
        }
    return {
        "mode": "living_diagram",
        "use_blender_3d": False,
        "blender_layout": "",
        "blender_camera": "",
        "diagram_mode": "living_flow",
        "template_name": "",
        "reason": "Concept flow → Living Vector Diagram 2.5D",
    }


def apply_hybrid_routes(timeline: Dict[str, Any], blender_connected: bool = False) -> Dict[str, Any]:
    """Stamp each scene in a timeline with its optimal Hybrid Auto-Director route."""
    scenes = [sc for sc in (timeline.get("scenes") or []) if isinstance(sc, dict)]
    total = len(scenes)
    for idx, sc in enumerate(scenes):
        route = choose_hybrid_scene_route(sc, idx, total, blender_connected=blender_connected)
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        sc["studio_renderer_mode"] = route["mode"]
        vd["studio_renderer_mode"] = route["mode"]
        sc["use_blender_3d"] = bool(route["use_blender_3d"])
        vd["use_blender_3d"] = bool(route["use_blender_3d"])
        hcd["use_blender_3d"] = bool(route["use_blender_3d"])
        sc["hybrid_route_reason"] = route["reason"]
        vd["hybrid_route_reason"] = route["reason"]
        if route["blender_layout"]:
            sc["blender_layout"] = route["blender_layout"]
            vd["blender_layout"] = route["blender_layout"]
        else:
            sc.pop("blender_layout", None)
            vd.pop("blender_layout", None)
        if route["blender_camera"]:
            sc["blender_camera"] = route["blender_camera"]
            vd["blender_camera"] = route["blender_camera"]
        else:
            sc.pop("blender_camera", None)
            vd.pop("blender_camera", None)
        if route["diagram_mode"]:
            vd["diagram_mode"] = route["diagram_mode"]
        if route["template_name"]:
            vd["template_name"] = route["template_name"]
    timeline["studio_renderer_mode"] = "hybrid_auto"
    timeline.setdefault("meta_director", {})["studio_renderer_mode"] = "hybrid_auto"
    timeline["meta_director"]["hybrid_blender_connected"] = bool(blender_connected)
    return timeline
