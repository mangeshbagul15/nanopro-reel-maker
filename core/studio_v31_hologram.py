"""
Studio V31 — 2.5D Cyber Hologram Director (Phase 3: 110 Morphable Metaphors across 10 Pillars).

Zero-limit, domain-strict 2.5D isometric holographic reel engine covering 10 Pillars:
  SQL/DB, Python Internals, AI/RAG/Agents, ML/MLOps, Data Engineering, Cloud/K8s,
  System Design/Distributed, Algorithms/DSA, Cyber Security, and Universal Scenarios.

Built for fast deterministic 4K 60fps capture (`capture_studio_playwright_frames`) —
zero blur CSS filters, Whisper millisecond word-sync sliding karaoke, progressive
SVG motion/laser reveals, single-pass syntax highlighting, and domain-coherent defaults.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, GEMINI_API_KEY, GROQ_API_KEY, OUTPUT_DIR, VIDEO_FPS
from core.studio_v31_domain_map import (
    ALL_V31_ARCHETYPES,
    allowed_archetypes_for_domain,
    classify_topic_domain_style,
    domain_code_defaults,
    domain_default_payload,
    enforce_scene_coherence,
)
from core.studio_v31_brand_icons import render_brand_and_icon_archetype
from core.studio_v31_diagrams import render_diagram_archetype
from core.studio_v31_metaphors import render_phase2_archetype
from core.studio_v31_metaphors_ext import render_phase3_archetype
from core.studio_v31_topology_engines import render_topology_archetype
from core.studio_v31_ui_panels import render_callout_overlay, render_ui_panel_archetype
from core.tone_engine import get_tone_profile

HOLOGRAM_V31_MODE = "v31_cyber_hologram"
HOLOGRAM_V31_LABEL = "🌌 Studio V31 — 2.5D Cyber Hologram Director (1,040 Archetypes · 25 Pillars · Brand/ETL/SAP/ER/IDE)"

_ACCENT_HEX = {
    "cyan": "#22D3EE",
    "emerald": "#10B981",
    "amber": "#FBBF24",
    "rose": "#F43F5E",
    "purple": "#A855F7",
    "blue": "#38BDF8",
}

V31_ARCHETYPES: Tuple[str, ...] = ALL_V31_ARCHETYPES


def _classify_v31_domain_and_style(topic: str) -> Tuple[str, str]:
    return classify_topic_domain_style(topic)


def _extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    raw = re.sub(r"<think>[\s\S]*?</think>", "", str(text or ""), flags=re.IGNORECASE).strip()
    m = re.search(r"\{[\s\S]*\}", raw)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        try:
            obj = json.loads(m.group(0).replace("'", '"'))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None


def _select_top_topic_archetypes(topic: str, domain: str, allowed: Tuple[str, ...], limit: int = 24) -> List[str]:
    """Curate top ~24 topic-matched archetypes across visual categories so LLM never gets overwhelmed."""
    low = str(topic or "").lower()
    toks = {t for t in re.split(r"[^a-z0-9]+", low) if len(t) >= 3}
    scored: List[Tuple[int, int, str]] = []
    for idx, arch in enumerate(allowed):
        parts = set(arch.lower().split("_"))
        sc = len(parts & toks) * 12
        if arch.startswith(("de_etl", "brand_", "sap_", "arch_", "flow_", "er_", "sql_er", "ui_")):
            sc += 5
        if any(k in low for k in ("etl", "elt", "pipeline", "airflow", "extract", "load")) and "etl" in arch:
            sc += 18
        if any(k in low for k in ("code", "bug", "debug", "ide", "script", "python", "sql")) and arch.startswith("ui_"):
            sc += 14
        if any(k in low for k in ("sap", "abap", "hana", "erp")) and "sap" in arch:
            sc += 20
        if any(k in low for k in ("parquet", "column", "snowflake", "storage")) and ("parquet" in arch or "column" in arch):
            sc += 18
        if any(k in low for k in ("er ", "entity", "schema", "relationship", "table")) and ("er_" in arch or "_er_" in arch):
            sc += 18
        if any(k in low for k in ("aws", "vpc", "cloud", "region", "alb", "architecture")) and ("arch_" in arch or "cloud_" in arch):
            sc += 15
        scored.append((sc, -idx, arch))
    scored.sort(reverse=True)
    picked = [a for _, _, a in scored[:limit]]
    # Ensure at least one CTA/summary board is always available
    for c in ("arch_cheat_blueprint_board", "quiz_mascot_verdict", "sorted_trophy_board"):
        if c in allowed and c not in picked:
            picked.append(c)
    return picked[: limit + 2]


def _generate_v31_llm(
    topic: str,
    domain: str,
    teaching_style: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[List[Dict[str, Any]]]:
    from core.studio_v2_director import _language_rule, _scene_count_guidance
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "spatial_isometric")
    cta_note = (
        f"Final CTA must ask viewers to Comment '{cta_keyword.strip().upper()}'"
        if cta_style == "comment_keyword" and cta_keyword.strip()
        else ("Final CTA: Keep clean educational takeaway (no pushy CTA)" if cta_style == "clean_zero_cta" else "Final CTA: Crisp Save & Follow takeaway")
    )
    hook_note = (
        "Let the opening hook emerge naturally from the user's exact topic or scenario (do NOT invent unrelated 3AM outages unless the topic itself is an outage)."
        if hook_style in ("ai_auto", "", None)
        else f"Opening hook style requested: {hook_style}"
    )

    domain_allowed = allowed_archetypes_for_domain(domain, topic)
    focused = _select_top_topic_archetypes(topic, domain, domain_allowed, limit=24)
    arch_menu = ", ".join(focused)
    prompt = f"""You are the Studio V31 — 2.5D Cyber Hologram Director (1,040+ Archetypes across 25 Pillars).
Topic/Scenario: "{topic}"
Primary Domain: {domain} | Teaching Style: {teaching_style} | Audience: {audience_level}
{hook_note}
{cta_note}
Target Pacing (Zero hard scene limit — pick exact scenes needed for mastery): {sc_guide}
{lang_instr}

STAGE 0 — DEEPLY UNDERSTAND THE TOPIC & SCENARIO FIRST:
- Identify the EXACT technical concept, production scenario, bug, or architecture inside "{topic}".
- Build a tight, logical scene-by-scene teaching flow strictly focused on that topic — ZERO fluff, ZERO off-topic drama, ZERO generic templates.
- Every scene MUST advance the explanation step-by-step like @thetechypenguin / ByteByteGo.

CURATED TOPIC-MATCHED ARCHETYPES FOR THIS TOPIC (pick a DIFFERENT best-fit archetype for every scene — NEVER repeat!):
{arch_menu}

DIRECTOR, MOTION & SYNC RULES:
1. Visual accuracy is #1: EVERY `slabs`, `rows`, `code`, `formula`, `source_label`, `gate_label`, `left_label`, `right_label` MUST be strictly about "{topic}". NEVER leak generic placeholders or unrelated domain entities.
2. Synchronize visuals 1:1 to spoken narration: list `slabs` and `rows` in the EXACT sequential order your `narration` explains them.
3. Direct motion, camera & communication effects per scene via `visual_data`:
   - "archetype": pick best-fit unique archetype from allowed list above
   - "camera_motion": "push_in"|"pull_out"|"pan_focus"|"orbital_drift"|"punch_zoom"
   - "transition_fx": "iris_zoom"|"hologram_scan"|"cyber_wipe"|"depth_slide"
   - "morph_style": optional override ("comm_mesh"|"sequence_bus"|"ring_cycle"|"matrix"|"hierarchy_tree"|"concentric"|"gate_shield"|"split_compare"|"isometric_pipe")
   - "formula": crisp invariant/complexity takeaway line (<=44 chars)
   - "accent_color": "cyan"|"emerald"|"amber"|"rose"|"purple"|"blue"
   - "hud_pill": short uppercase badge (<=26 chars), "scene_kicker": (<=34 chars)
   - "headline_white": <=5 words, "headline_accent": <=3 words
   - "source_label", "gate_label", "left_label", "right_label": (<=22 chars)
   - "slabs": 4-5 concise step labels matching narration sequence (<=26 chars each); for Flowcharts: [InputStep, DecisionCondition, YesPath, NoPath]
   - "rows": 4-5 concrete items {{"id":"#1","k":"exact entity","v":"metric/result","status":"pass|drop|null","target":"left|right"}}
   - For Architecture Diagrams (`cloud_multi_region_architecture`/`arch_vpc_subnet_zones`/`arch_microservice_boundary_map`): include "boundaries": [{{"label":"Region 1"}},{{"label":"Region 2"}}], "service_nodes": [{{"label":"ALB","icon":"alb"}},...], "connectors": [{{"from":0,"to":4,"label":"TGW Peering"}}]
   - For ER Schemas (`sql_er_chen_diagram`/`sql_er_one_to_many_schema`/`de_lakehouse_entity_er_map`): include "entities": ["EMPLOYEE","DEPARTMENT","PROJECT","DEPENDENT"], "attributes": ["Emp_ID (PK)","Name","Salary",...], "relationships": [{{"label":"WORKS_FOR","left_card":"N","right_card":"1"}}]
   - For Developer/Cloud UI Panels (`ui_ide_editor_focus`, `ui_terminal_cli_runner`, `ui_sql_worksheet_grid`, `ui_cloud_console_dashboard`, `ui_diff_before_after_panel`, `ui_agent_trace_inspector`, `ui_focus_callout_spotlight`): set "active_line", "callout": {{"title":"FOCUS","detail":"1-line insight","line":3}}, "trap_wrong", "trap_right", "code", "output_lines", "rows"
   - "code": multi-line executable snippet for IDE/SQL/Agent JSON, "output_lines": 2-4 console output lines
   - "metrics": 3 short KPI strings, "quiz_q", "quiz_options" (3), "quiz_answer_idx" (0..2), "takeaway_points" (3), "footer_note": (<=52 chars)

Return STRICT JSON ONLY:
{{"scenes":[{{"role":"hook|problem|mechanism|proof|trap|cta","sfx_cue":"punch_impact|pop_snap|whoosh|alert_ping|success_chime","narration":"...","visual_data":{{...}}}}]}}"""

    raw = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw and GROQ_API_KEY:
        try:
            from groq import Groq
            gq = Groq(api_key=GROQ_API_KEY)
            res = gq.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.55,
                max_tokens=6000,
            )
            raw = str(res.choices[0].message.content or "").strip()
        except Exception:
            raw = ""
    obj = _extract_json_obj(raw)
    scenes = obj.get("scenes") if isinstance(obj, dict) else None
    if isinstance(scenes, list) and scenes:
        return [s for s in scenes if isinstance(s, dict) and str(s.get("narration") or "").strip()]
    return None


def _fallback_v31_scenes(topic: str, domain: str, style: str, watermark: str, cta: str) -> List[Dict[str, Any]]:
    words = [w for w in re.split(r"[^A-Za-z0-9_.+#-]+", str(topic or "")) if w and w.lower() not in {"the", "a", "an", "in", "of", "and", "or", "to", "for", "with"}]
    t0 = words[0] if words else "System"
    short = " ".join(words[:4]) or "Architecture"

    if domain == "sql":
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"रुको! {short} को आज 2.5D X-Ray में देखो — query लिखने और engine के चलाने में ज़मीन-आसमान का फ़र्क़ है!",
                "visual_data": {
                    "archetype": "hologram_stack_slabs", "accent_color": "cyan",
                    "hud_pill": "SQL ENGINE X-RAY", "scene_kicker": "EXECUTION PIPELINE",
                    "headline_white": f"{t0} Engine", "headline_accent": "Execution Order!",
                    "slabs": ["FROM (Scan Table)", "WHERE (Filter Rows)", "GROUP BY (Buckets)", "HAVING (Filter Groups)", "SELECT + ORDER BY"],
                    "metrics": ["STEP 1: FROM", "SELECT = LAST", "ZERO CONFUSION"],
                    "footer_note": "Query likhte upar ho — par engine runs bottom-up!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": "पहले Database Cylinder से rows निकलकर Glass Filter Wall से टकराती हैं — invalid rows यहीं drop!",
                "visual_data": {
                    "archetype": "glass_filter_gate", "accent_color": "emerald",
                    "hud_pill": "STAGE 1 • FILTER GATE", "scene_kicker": "ROW-LEVEL MAGNETIC FILTER",
                    "headline_white": "Glass Filter", "headline_accent": "Pass vs Drop!",
                    "source_label": "employees DB", "gate_label": "WHERE salary > 30000",
                    "rows": [
                        {"id": "#1", "k": "IT", "v": "55000", "status": "pass"},
                        {"id": "#2", "k": "SALES", "v": "48000", "status": "pass"},
                        {"id": "#3", "k": "HR", "v": "22000", "status": "drop"},
                        {"id": "#4", "k": "IT", "v": "64000", "status": "pass"},
                        {"id": "#5", "k": "OPS", "v": "19000", "status": "drop"},
                    ],
                    "metrics": ["5 SCANNED", "3 PASSED", "2 DISCARDED"],
                    "footer_note": "Invalid rows rejected BEFORE grouping!",
                },
            },
            {
                "role": "proof", "sfx_cue": "whoosh",
                "narration": "अब बची हुई rows curved light streams बनकर अपने department के 3D buckets में sort होती हैं!",
                "visual_data": {
                    "archetype": "magnetic_buckets", "accent_color": "purple",
                    "hud_pill": "STAGE 2 • BUCKETS", "scene_kicker": "MAGNETIC GROUPING",
                    "headline_white": "GROUP BY", "headline_accent": "3D Buckets!",
                    "left_label": "BUCKET: IT", "right_label": "BUCKET: SALES",
                    "rows": [
                        {"id": "#1", "k": "IT", "v": "5000", "status": "pass", "target": "left"},
                        {"id": "#2", "k": "IT", "v": "NULL", "status": "null", "target": "left"},
                        {"id": "#3", "k": "SALES", "v": "4000", "status": "pass", "target": "right"},
                        {"id": "#4", "k": "SALES", "v": "NULL", "status": "null", "target": "right"},
                    ],
                    "metrics": ["IT: 2 ROWS", "SALES: 2 ROWS", "NULL KEPT"],
                    "footer_note": "GROUP BY splits stream into isolated department buckets!",
                },
            },
            {
                "role": "trap", "sfx_cue": "alert_ping",
                "narration": "और यहीं interview trap आता है — laser scan में NULL values skip होने से पूरा count बदल जाता है!",
                "visual_data": {
                    "archetype": "dual_laser_xray", "accent_color": "rose",
                    "hud_pill": "INTERVIEW TRAP", "scene_kicker": "FULL ROW vs TARGET COLUMN",
                    "headline_white": "X-Ray Laser", "headline_accent": "NULL Trap!",
                    "left_label": "COUNT(*) • ALL ROWS", "right_label": "COUNT(col) • NON-NULL",
                    "rows": [
                        {"id": "#1", "k": "IT", "v": "5000", "status": "pass"},
                        {"id": "#2", "k": "IT", "v": "NULL", "status": "null"},
                        {"id": "#3", "k": "SALES", "v": "4000", "status": "pass"},
                        {"id": "#4", "k": "SALES", "v": "NULL", "status": "null"},
                    ],
                    "metrics": ["COUNT(*): 4", "COUNT(col): 2", "2 NULL SKIPPED"],
                    "footer_note": "Never confuse row existence with non-NULL column count!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"बस! {short} अब sorted leaderboard और cheat-sheet के साथ पक्का हो गया! {cta}",
                "visual_data": {
                    "archetype": "sorted_trophy_board", "accent_color": "amber",
                    "hud_pill": "FINAL VERDICT", "scene_kicker": "ORDER BY & TOP PICK",
                    "headline_white": "Sorted Result", "headline_accent": "Cracked!",
                    "rows": [
                        {"id": "01", "k": "IT DEPT", "v": "₹64,000", "status": "pass"},
                        {"id": "02", "k": "SALES", "v": "₹48,000", "status": "pass"},
                        {"id": "03", "k": "HR", "v": "FILTERED", "status": "drop"},
                    ],
                    "takeaway_points": ["FROM/WHERE runs first", "GROUP BY forms buckets", "SELECT + ORDER runs last"],
                    "footer_note": cta,
                },
            },
        ]

    if domain == "python":
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"Python में {short} अंदर कैसे चलता है? आज 2.5D Memory X-Ray में साफ दिखेगा!",
                "visual_data": {
                    "archetype": "py_stack_heap_towers", "accent_color": "cyan",
                    "hud_pill": "PYTHON INTERNALS", "scene_kicker": "STACK FRAMES -> HEAP OBJECTS",
                    "headline_white": f"{t0} Memory", "headline_accent": "Under The Hood!",
                    "left_label": "STACK FRAMES", "right_label": "HEAP OBJECTS",
                    "rows": [
                        {"id": "a", "k": "list [1, 2, 3]", "v": "0x7F01 • ref=2", "status": "pass"},
                        {"id": "b (alias)", "k": "list [1, 2, 3]", "v": "0x7F01 • shared!", "status": "pass"},
                        {"id": "c = copy()", "k": "list [1, 2, 3]", "v": "0x8A10 • ref=1", "status": "pass"},
                        {"id": "del tmp", "k": "PyObject free", "v": "GC • ref=0", "status": "drop"},
                    ],
                    "slabs": ["main() frame", "worker() frame", "a = [1, 2, 3]", "b = a (alias!)"],
                    "metrics": ["SHARED REF", "id(a) == id(b)", "O(1) POINTER"],
                    "footer_note": "Variables are labels pointing to Heap objects!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": "अंदर execution bottleneck देखो — threads एक ही lock gate पर queue लग जाते हैं!",
                "visual_data": {
                    "archetype": "py_gil_toll_bridge", "accent_color": "amber",
                    "hud_pill": "CONCURRENCY GATE", "scene_kicker": "GIL vs MULTIPROCESSING",
                    "headline_white": "Single Lock", "headline_accent": "vs Parallel!",
                    "left_label": "THREADS (1 GIL GATE)", "right_label": "PROCESSES (PARALLEL)",
                    "gate_label": "GIL MUTEX",
                    "rows": [
                        {"id": "T1", "k": "Thread-1 (I/O)", "v": "PASS ✓", "status": "pass"},
                        {"id": "T2", "k": "Thread-2 (CPU)", "v": "WAIT...", "status": "drop"},
                        {"id": "P1", "k": "Process-1", "v": "CORE 1 ✓", "status": "pass"},
                        {"id": "P2", "k": "Process-2", "v": "CORE 2 ✓", "status": "pass"},
                    ],
                    "metrics": ["1 CORE ACTIVE", "NO DEADLOCK", "CPU BOUND -> MP"],
                    "footer_note": "I/O bound -> asyncio | CPU bound -> multiprocessing!",
                },
            },
            {
                "role": "solution", "sfx_cue": "whoosh",
                "narration": "Live code देखो — clean pattern लगाते ही runtime और memory दोनों कंट्रोल में!",
                "visual_data": {
                    "archetype": "code_telemetry_hud", "accent_color": "emerald",
                    "hud_pill": "LIVE PYTHON LAB", "scene_kicker": "CLEAN PATTERN",
                    "headline_white": "Code + Live", "headline_accent": "Telemetry!",
                    "code": "async def fetch(task):\n    await asyncio.sleep(0.1)\n    return f'{task}: ok'\n\n# Non-blocking event loop\nresults = await asyncio.gather(fetch('A'), fetch('B'))",
                    "output_lines": [">>> asyncio.gather(A, B)", "A: ok | B: ok (0.10s total)"],
                    "metrics": ["NON-BLOCKING", "0.10s LATENCY", "SAFE SCOPE"],
                    "footer_note": "Event loop overlaps I/O wait cleanly!",
                },
            },
            {
                "role": "proof", "sfx_cue": "pop_snap",
                "narration": "Speed फर्क खुद देखो — sequential wait vs async pipeline!",
                "visual_data": {
                    "archetype": "logic_before_after_race", "accent_color": "cyan",
                    "hud_pill": "SPEED RACE", "scene_kicker": "NAIVE vs OPTIMIZED",
                    "headline_white": "Latency Race", "headline_accent": "10x Faster!",
                    "left_label": "Naive Sync Loop", "right_label": f"Optimized {t0}",
                    "rows": [{"id": "OLD", "k": "Sync", "v": "10.4s", "status": "drop"}, {"id": "NEW", "k": "Optimized", "v": "0.9s", "status": "pass"}],
                    "metrics": ["11.5x SPEEDUP", "-72% RAM", "PROD READY"],
                    "footer_note": "Smart architecture beats brute-force loops!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"Interview quick test! सही जवाब comment करो और यह 2.5D reel save रखो। {cta}",
                "visual_data": {
                    "archetype": "quiz_mascot_verdict", "accent_color": "purple",
                    "hud_pill": "QUIZ & TAKEAWAY", "scene_kicker": "TEST YOUR UNDERSTANDING",
                    "headline_white": "Quick Quiz", "headline_accent": "+ Cheat Sheet!",
                    "quiz_q": f"Best fix for CPU-bound work in {t0}?",
                    "quiz_options": ["Single Thread", "Multiprocessing Pool", "Sleep Loop"],
                    "quiz_answer_idx": 1,
                    "takeaway_points": ["Know Stack vs Heap refs", "Match tool to I/O vs CPU", "Measure latency always"],
                    "footer_note": cta,
                },
            },
        ]

    if domain == "ai":
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"{short} कैसे सोचता है और exact जवाब कैसे निकालता है? 2.5D Hologram में देखो!",
                "visual_data": {
                    "archetype": "ai_token_prism", "accent_color": "purple",
                    "hud_pill": "AI ENGINE X-RAY", "scene_kicker": "PROMPT -> TOKENS -> VECTORS",
                    "headline_white": f"{t0} Vector", "headline_accent": "Prism Flow!",
                    "slabs": ["Raw Query", "Tokenizer Chips", "[0.91, -0.24, 0.77]", "Semantic Space"],
                    "metrics": ["1536 DIMS", "COSINE SIM", "SUB-20ms"],
                    "footer_note": "Text turns into geometry before retrieval!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": "Query सिर्फ vector search नहीं करती — Hybrid Funnel में keyword + reranker दोनों मिलते हैं!",
                "visual_data": {
                    "archetype": "ai_rag_funnel", "accent_color": "cyan",
                    "hud_pill": "HYBRID RAG FUNNEL", "scene_kicker": "VECTOR + BM25 -> RERANKER",
                    "headline_white": "Hybrid Search", "headline_accent": "Zero Hallucination!",
                    "slabs": ["Vector Top-20", "BM25 Keyword", "Cross-Encoder Rerank", "Grounded Answer"],
                    "metrics": ["96% RECALL", "ZERO DRIFT", "CITATIONS ON"],
                    "footer_note": "Reranking cuts noise before LLM sees context!",
                },
            },
            {
                "role": "solution", "sfx_cue": "whoosh",
                "narration": "Agent loop में Thought → MCP Tool → Observation → Guardrail cycle continuously चलता है!",
                "visual_data": {
                    "archetype": "ai_react_agent_orbit", "accent_color": "emerald",
                    "hud_pill": "AGENTIC LOOP", "scene_kicker": "REACT + MCP TOOL ORBIT",
                    "headline_white": "Autonomous", "headline_accent": "Agent Orbit!",
                    "slabs": ["Thought & Plan", "MCP Tool Call", "Observation", "Policy Guardrail"],
                    "metrics": ["TOOL VERIFIED", "POLICY SAFE", "AUTO RETRY"],
                    "footer_note": "Agents verify real tool state instead of guessing!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"बस! {short} अब interview और production दोनों के लिए clear है। {cta}",
                "visual_data": {
                    "archetype": "quiz_mascot_verdict", "accent_color": "amber",
                    "hud_pill": "SAVE BLUEPRINT", "scene_kicker": "PRO VERDICT",
                    "headline_white": "Master Blueprint", "headline_accent": "Ready!",
                    "quiz_q": f"What stops hallucinations in {short}?",
                    "quiz_options": ["Higher Temperature", "Hybrid Retrieval + Citations", "Skipping Guardrails"],
                    "quiz_answer_idx": 1,
                    "takeaway_points": ["Embeddings encode meaning", "Rerank before generation", "Enforce tool guardrails"],
                    "footer_note": cta,
                },
            },
        ]

    # Algo / Security rich fallback arc
    if domain == "algo":
        is_sec = any(k in topic.lower() for k in ("jwt", "oauth", "auth", "zero trust", "security"))
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"Interview में {short} बार-बार पूछा जाता है — आज 2.5D X-Ray से logic हमेशा के लिए clear हो जाएगा!",
                "visual_data": {
                    "archetype": "sec_zero_trust_jwt_gateway" if is_sec else "algo_two_pointer_pincer",
                    "accent_color": "cyan",
                    "hud_pill": "ZERO-TRUST GATEWAY" if is_sec else "O(N) ALGO X-RAY",
                    "scene_kicker": "STEP-BY-STEP VISUAL MECHANISM",
                    "headline_white": f"{t0} Logic", "headline_accent": "Cracked Visually!",
                    "metrics": ["O(N) OPTIMAL", "O(1) SPACE", "INTERVIEW FAVORITE"],
                    "footer_note": "See pointers & checks converge in real time!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": "अंदर हर step और memory table कैसे भरती है — बिना रट्टा मारे visualize करो!",
                "visual_data": {
                    "archetype": "algo_bfs_dfs_wavefront" if any(k in topic.lower() for k in ("bfs", "dfs", "tree", "graph")) else "algo_dp_memo_grid",
                    "accent_color": "purple",
                    "hud_pill": "STATE TRANSITION", "scene_kicker": "SUBPROBLEM & WAVEFRONT",
                    "headline_white": "State & Path", "headline_accent": "Visualized!",
                    "metrics": ["NO RECOMPUTE", "CLEAN GRAPH", "EDGE SAFE"],
                    "footer_note": "Every transition builds cleanly on previous state!",
                },
            },
            {
                "role": "proof", "sfx_cue": "whoosh",
                "narration": "Brute force बनाम optimal approach का speed फर्क खुद देखो!",
                "visual_data": {
                    "archetype": "logic_before_after_race", "accent_color": "emerald",
                    "hud_pill": "COMPLEXITY RACE", "scene_kicker": "O(N²) vs OPTIMAL",
                    "headline_white": "Brute Force", "headline_accent": "vs Optimal!",
                    "left_label": "Naive Nested Loop", "right_label": f"Optimal {t0}",
                    "rows": [{"id": "OLD", "k": "O(N²)", "v": "12.8s TLE", "status": "drop"}, {"id": "NEW", "k": "Optimal", "v": "0.02s AC ✓", "status": "pass"}],
                    "metrics": ["600x FASTER", "PASSES 10^5", "ZERO TLE"],
                    "footer_note": "Optimal invariant eliminates redundant inner scans!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"यह complete 2.5D blueprint save करो — interview से पहले 30 सेकंड में revise होगा! {cta}",
                "visual_data": {
                    "archetype": "arch_cheat_blueprint_board", "accent_color": "amber",
                    "hud_pill": "CHEAT BLUEPRINT", "scene_kicker": "FINAL TAKEAWAY",
                    "headline_white": f"{t0} Mastered", "headline_accent": "— Save It!",
                    "slabs": [f"Core Pattern: {t0}", "Invariant Check First", "Avoid O(N²) Nested Loops", "Handle Empty/Boundary Edge"],
                    "takeaway_points": ["Visualize invariant before coding", "Verify time & space complexity", cta],
                    "footer_note": cta,
                },
            },
        ]

    if domain == "ml":
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"Model training में {short} क्यों फेल होता है? 2.5D Loss Landscape एक्स-रे में समझो!",
                "visual_data": {
                    "archetype": "ml_gradient_descent_valley", "accent_color": "cyan",
                    "hud_pill": "ML INTERNALS", "scene_kicker": "LOSS OPTIMIZATION PATH",
                    "headline_white": f"{t0} Inside", "headline_accent": "Training Loop!",
                    "metrics": ["CONVERGED ✓", "LOW VAL LOSS", "ZERO DIVERGENCE"],
                    "footer_note": "Watch weights step cleanly toward global minimum!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": "Overfitting और variance trap को regularization और balanced calibration कैसे रोकती है!",
                "visual_data": {
                    "archetype": "ml_bias_variance_dartboard", "accent_color": "purple",
                    "hud_pill": "BIAS vs VARIANCE", "scene_kicker": "GENERALIZATION CHECK",
                    "headline_white": "Generalize Not", "headline_accent": "Memorize!",
                    "metrics": ["L2 PENALTY", "CLEAN VAL", "STABLE FIT"],
                    "footer_note": "Sweet spot balances bias and variance!",
                },
            },
            {
                "role": "proof", "sfx_cue": "whoosh",
                "narration": "Production में FP16 और INT4 quantization memory को कैसे compress करती है देखो!",
                "visual_data": {
                    "archetype": "ml_quantization_fp16_int4_press", "accent_color": "emerald",
                    "hud_pill": "QUANTIZATION PRESS", "scene_kicker": "VRAM FOOTPRINT",
                    "headline_white": "4x Smaller", "headline_accent": "Same Accuracy!",
                    "metrics": ["70GB -> 18GB", "3x TOK/SEC", "PROD READY"],
                    "footer_note": "Quantize cleanly without dropping output quality!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"यह ML blueprint save करो और comment करो! {cta}",
                "visual_data": {
                    "archetype": "quiz_mascot_verdict", "accent_color": "amber",
                    "hud_pill": "ML VERDICT", "scene_kicker": "INTERVIEW CHECK",
                    "headline_white": f"{t0} Mastered", "headline_accent": "— Ready!",
                    "quiz_q": f"Best defense against overfitting in {t0}?",
                    "quiz_options": ["Zero validation split", "Regularization + Early Stop", "Memorize training rows"],
                    "quiz_answer_idx": 1,
                    "takeaway_points": ["Track train vs val gap", "Apply L2 / Dropout", "Monitor production drift"],
                    "footer_note": cta,
                },
            },
        ]

    if domain == "cloud":
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"Traffic अचानक 10x बढ़ा — {short} बिना downtime के कैसे scale होता है देखो!",
                "visual_data": {
                    "archetype": "cloud_k8s_pod_autoscale_hpa", "accent_color": "cyan",
                    "hud_pill": "KUBERNETES HPA", "scene_kicker": "AUTO-SCALE CLUSTER",
                    "headline_white": f"{t0} Auto", "headline_accent": "Scale Mesh!",
                    "metrics": ["2 -> 8 PODS", "ZERO 502", "CPU < 65%"],
                    "footer_note": "Healthy pods serve traffic while stale ones drain!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": "Canary rollout से पहले सिर्फ 10% traffic जाता है — verify होने पर 100% switch!",
                "visual_data": {
                    "archetype": "cloud_ci_cd_pipeline_conveyor", "accent_color": "emerald",
                    "hud_pill": "CI/CD CONVEYOR", "scene_kicker": "ZERO-DOWNTIME DEPLOY",
                    "headline_white": "Safe Canary", "headline_accent": "Ship Flow!",
                    "slabs": ["Build Container", "Trivy Sec Scan", "Canary 10%", "Full 100% Live ✓"],
                    "metrics": ["AUTO ROLLBACK", "SIGNED IMAGE", "SLA 99.99%"],
                    "footer_note": "Automated checks block broken deploys early!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"यह Cloud playbook save रखो! {cta}",
                "visual_data": {
                    "archetype": "arch_cheat_blueprint_board", "accent_color": "purple",
                    "hud_pill": "CLOUD CHEAT", "scene_kicker": "PRODUCTION READY",
                    "headline_white": f"{t0} Cloud", "headline_accent": "Blueprint!",
                    "slabs": ["Liveness & Readiness Probes", "Graceful SIGTERM Drain", "HPA CPU/Memory Guard", "Canary + Auto Rollback"],
                    "takeaway_points": ["Always isolate namespaces", "Use canary before 100%", cta],
                    "footer_note": cta,
                },
            },
        ]

    if domain == "security":
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"{short} में सिर्फ 1 चूक और पूरा API leak हो सकता है — Zero-Trust एक्स-रे देखो!",
                "visual_data": {
                    "archetype": "sec_zero_trust_jwt_gateway", "accent_color": "rose",
                    "hud_pill": "ZERO-TRUST GATEWAY", "scene_kicker": "CRYPTO VERIFICATION",
                    "headline_white": f"{t0} Security", "headline_accent": "Shield!",
                    "metrics": ["HMAC/RS256", "RBAC STRICT", "0 TRUST ASSUMED"],
                    "footer_note": "Verify signature, expiry & scope at every hop!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": "हर request encrypted TLS + mTLS handshake से verify होकर अंदर जाती है!",
                "visual_data": {
                    "archetype": "sec_tls_handshake_key_exchange", "accent_color": "cyan",
                    "hud_pill": "TLS / MTLS HANDSHAKE", "scene_kicker": "MUTUAL AUTH",
                    "headline_white": "Mutual Trust", "headline_accent": "Encrypted!",
                    "left_label": "CLIENT CERT", "right_label": "API GATEWAY",
                    "metrics": ["TLS 1.3", "PFS KEYS", "ZERO REPLAY"],
                    "footer_note": "Both endpoints verify identity cryptographically!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"यह security checklist save कर लो! {cta}",
                "visual_data": {
                    "archetype": "arch_cheat_blueprint_board", "accent_color": "emerald",
                    "hud_pill": "SECURITY CHECKLIST", "scene_kicker": "ZERO LEAKS",
                    "headline_white": "Lock Down", "headline_accent": "Every Hop!",
                    "slabs": ["Short-Lived Tokens + Rotate", "Parameterized SQL Queries", "Least-Privilege IAM Scope", "Encrypt In-Transit (mTLS)"],
                    "takeaway_points": ["Never trust raw input", "Verify signature + scope", cta],
                    "footer_note": cta,
                },
            },
        ]

    if domain in ("sap_erp", "brand_eco", "testing_qa", "mobile_edge"):
        dom_pack = domain_default_payload(domain, topic)
        arch_pair = {
            "sap_erp": ("sap_3tier_enterprise_stack", "sap_cds_view_pushdown_engine"),
            "brand_eco": ("brand_ai_cloud_ecosystem_grid", "de_etl_icon_pipeline"),
            "testing_qa": ("qa_test_pyramid_unit_int_e2e", "ui_terminal_cli_runner"),
            "mobile_edge": ("mob_react_native_jsi_bridge", "mob_offline_sqlite_crdt_sync"),
        }[domain]
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"{short} का असली production flow आज 2.5D Icon & Hologram X-Ray में देखो!",
                "visual_data": {
                    "archetype": arch_pair[0], "accent_color": "cyan",
                    "hud_pill": f"{domain.upper()} PRO", "scene_kicker": "LIVE ECOSYSTEM ARCHITECTURE",
                    "headline_white": f"{t0} Inside", "headline_accent": "The Stack!",
                    "left_label": dom_pack["left_label"], "right_label": dom_pack["right_label"],
                    "rows": dom_pack["rows"], "slabs": dom_pack["slabs"],
                    "metrics": ["CLEAN ARCH", "PROD VERIFIED", "ZERO LOCKS"],
                    "footer_note": f"{t0} end-to-end architecture!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": f"हर component — Source, Extract, Transform, Load — आपस में कैसे जुड़ा है देखो!",
                "visual_data": {
                    "archetype": arch_pair[1], "accent_color": "emerald",
                    "hud_pill": "CONNECTED FLOW", "scene_kicker": "COMPONENT CONNECTIONS",
                    "headline_white": "Connected", "headline_accent": "Pipeline!",
                    "left_label": dom_pack["left_label"], "right_label": dom_pack["right_label"],
                    "rows": dom_pack["rows"], "slabs": dom_pack["slabs"],
                    "metrics": ["CLEAN PIPES", "AUTO SYNC", "ZERO DATA LOSS"],
                    "footer_note": "Clean directional flows isolate every stage!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"यह complete architecture save कर लो! {cta}",
                "visual_data": {
                    "archetype": "arch_cheat_blueprint_board", "accent_color": "amber",
                    "hud_pill": "SAVE BLUEPRINT", "scene_kicker": "INTERVIEW READY",
                    "headline_white": f"{t0} Mastered", "headline_accent": "— Save It!",
                    "slabs": dom_pack["slabs"],
                    "takeaway_points": [dom_pack["slabs"][0], dom_pack["slabs"][-1], cta],
                    "footer_note": cta,
                },
            },
        ]

    if domain in ("frontend", "backend_api", "sre", "os_hw"):
        dom_pack = domain_default_payload(domain, topic)
        arch_pair = {
            "frontend": ("fe_critical_render_path_dom_cssom", "fe_react_fiber_reconciliation_tree"),
            "backend_api": ("api_rest_vs_graphql_vs_grpc_hub", "api_cqrs_command_query_split"),
            "sre": ("sre_opentelemetry_trace_spans", "sre_slo_error_budget_burn_gauge"),
            "os_hw": ("os_cpu_l1_l2_ram_cache_hierarchy", "os_zero_copy_sendfile_dma"),
        }[domain]
        return [
            {
                "role": "hook", "sfx_cue": "punch_impact",
                "narration": f"{short} अंदर से वास्तव में कैसे काम करता है? 2.5D Hologram एक्स-रे देखो!",
                "visual_data": {
                    "archetype": arch_pair[0], "accent_color": "cyan",
                    "hud_pill": f"{domain.upper()} X-RAY", "scene_kicker": "LIVE INTERNAL FLOW",
                    "headline_white": f"{t0} Inside", "headline_accent": "The Engine!",
                    "left_label": dom_pack["left_label"], "right_label": dom_pack["right_label"],
                    "rows": dom_pack["rows"], "slabs": dom_pack["slabs"],
                    "metrics": ["SUB-MS PATH", "ZERO WASTE", "PROD PROVEN"],
                    "footer_note": f"{t0} internal architecture step-by-step!",
                },
            },
            {
                "role": "mechanism", "sfx_cue": "pop_snap",
                "narration": f"हर packet और stage बिना bottleneck के सीधे optimal path चुनता है!",
                "visual_data": {
                    "archetype": arch_pair[1], "accent_color": "purple",
                    "hud_pill": "COMM & MOTION", "scene_kicker": "ARCHITECTURE TOPOLOGY",
                    "headline_white": "Smart Path", "headline_accent": "vs Bottleneck!",
                    "left_label": dom_pack["left_label"], "right_label": dom_pack["right_label"],
                    "rows": dom_pack["rows"], "slabs": dom_pack["slabs"],
                    "metrics": ["10x FASTER", "CLEAN BOUNDARY", "ZERO LOCKS"],
                    "footer_note": "Clean separation prevents cascading slowdowns!",
                },
            },
            {
                "role": "cta", "sfx_cue": "success_chime",
                "narration": f"यह blueprint save रखो! {cta}",
                "visual_data": {
                    "archetype": "arch_cheat_blueprint_board", "accent_color": "emerald",
                    "hud_pill": "MASTER BLUEPRINT", "scene_kicker": "SAVE & APPLY",
                    "headline_white": f"{t0} Mastered", "headline_accent": "— Ready!",
                    "slabs": dom_pack["slabs"],
                    "takeaway_points": [dom_pack["slabs"][0], dom_pack["slabs"][-1], cta],
                    "footer_note": cta,
                },
            },
        ]

    # Data Engineering / System Scenario default rich arc
    first_arch = "sys_3am_outage_radar" if style == "scenario" else "de_cdc_wal_stream"
    return [
        {
            "role": "hook", "sfx_cue": "punch_impact",
            "narration": f"रात 3 बजे {short} में अचानक system अटक जाए तो क्या होता है? असली architecture एक्स-रे देखो!",
            "visual_data": {
                "archetype": first_arch, "accent_color": "rose" if style == "scenario" else "cyan",
                "hud_pill": "P0 INCIDENT X-RAY" if style == "scenario" else "LIVE DATA STREAM",
                "scene_kicker": "LIVE PIPELINE TELEMETRY",
                "headline_white": f"{t0} Under", "headline_accent": "Pressure!",
                "slabs": ["WAL Log Capture", "Kafka Topic", "Stream Transform", "Lakehouse Sink"],
                "metrics": ["p99: 4.8s" if style == "scenario" else "SUB-SEC CDC", "ZERO LOCKS", "AUTO SCALE"],
                "footer_note": "Spot the bottleneck before production stalls!",
            },
        },
        {
            "role": "mechanism", "sfx_cue": "pop_snap",
            "narration": "Filter gate और circuit breaker गलत traffic को यहीं रोककर core database बचा लेते हैं!",
            "visual_data": {
                "archetype": "sys_circuit_breaker" if style == "scenario" else "de_partition_pruning",
                "accent_color": "amber",
                "hud_pill": "PROTECTION LAYER" if style == "scenario" else "PARTITION PRUNING",
                "scene_kicker": "SMART SKIP MECHANISM",
                "headline_white": "Breaker / Pruning", "headline_accent": "Saves Cost!",
                "slabs": ["P01 JAN", "P02 FEB", "P03 MAR ✓", "P04 APR ✓", "P05 MAY", "P06 JUN"],
                "metrics": ["85% SKIPPED", "0 CASCADES", "INSTANT RECOVERY"],
                "footer_note": "Read only what you need — skip the rest!",
            },
        },
        {
            "role": "solution", "sfx_cue": "whoosh",
            "narration": "अब डेटा Medallion tiers से गुजरकर clean, contract-verified gold layer में पहुँचता है!",
            "visual_data": {
                "archetype": "de_medallion_tiers", "accent_color": "emerald",
                "hud_pill": "MEDALLION PIPELINE", "scene_kicker": "BRONZE -> SILVER -> GOLD",
                "headline_white": "Bronze to", "headline_accent": "Gold Layer!",
                "slabs": ["BRONZE (Raw Stream)", "SILVER (Dedupe + Schema)", "GOLD (Aggregated BI)"],
                "metrics": ["SCHEMA SAFE", "IDEMPOTENT", "BI READY"],
                "footer_note": "Every tier adds strict data quality guarantees!",
            },
        },
        {
            "role": "proof", "sfx_cue": "pop_snap",
            "narration": "Difference साफ है — पुराना batch dump बनाम modern streaming pipeline!",
            "visual_data": {
                "archetype": "logic_before_after_race", "accent_color": "cyan",
                "hud_pill": "BEFORE vs AFTER", "scene_kicker": "LATENCY & COST IMPACT",
                "headline_white": "Pipeline Speed", "headline_accent": "20x Better!",
                "left_label": "Legacy Full Scan", "right_label": f"Modern {t0}",
                "rows": [{"id": "OLD", "k": "Full Dump", "v": "42 min", "status": "drop"}, {"id": "NEW", "k": "Pruned CDC", "v": "1.2 sec", "status": "pass"}],
                "metrics": ["20x FASTER", "-70% COMPUTE", "ZERO DOWNTIME"],
                "footer_note": "Zero-downtime pipelines scale effortlessly!",
            },
        },
        {
            "role": "cta", "sfx_cue": "success_chime",
            "narration": f"ये complete 2.5D architecture blueprint save कर लो! {cta}",
            "visual_data": {
                "archetype": "quiz_mascot_verdict", "accent_color": "purple",
                "hud_pill": "SAVE ARCHITECTURE", "scene_kicker": "INTERVIEW TAKEAWAY",
                "headline_white": f"{t0} Mastered", "headline_accent": "— Done!",
                "quiz_q": f"Key advantage of this {t0} pattern?",
                "quiz_options": ["Manual Cron Restarts", "Zero-Lock Isolation & Pruning", "Full Table Re-reads"],
                "quiz_answer_idx": 1,
                "takeaway_points": ["Isolate failures early", "Prune & contract-check data", "Monitor p99 latency"],
                "footer_note": cta,
            },
        },
    ]


def generate_v31_hologram_timeline(
    topic: str,
    mode_key: str = HOLOGRAM_V31_MODE,
    tone: str = "auto_2026_director",
    duration_mode: str = "auto",
    voice: str = "",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "working_dev",
    hook_style: str = "ai_auto",
    cta_style: str = "save_share",
    cta_keyword: str = "",
    show_mascot: str = "auto",
) -> Dict[str, Any]:
    """Generates zero-limit Studio V31 2.5D Cyber Hologram storyboard matched to topic & style."""
    wm_clean = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    domain, style = _classify_v31_domain_and_style(topic)
    cta = (
        f"Comment '{cta_keyword.strip().upper()}' 👇"
        if cta_style == "comment_keyword" and cta_keyword.strip()
        else "Save & follow for more!"
    )

    raw_scenes = _generate_v31_llm(
        topic, domain, style, tone, duration_mode, voice, wm_clean,
        audience_level, hook_style, cta_style, cta_keyword,
    )
    if not raw_scenes:
        raw_scenes = _fallback_v31_scenes(topic, domain, style, wm_clean, cta)

    raw_scenes = enforce_scene_coherence(raw_scenes, topic, domain, show_mascot=show_mascot, watermark=wm_clean)
    norm: List[Dict[str, Any]] = []
    for i, sc in enumerate(raw_scenes):
        nar = str(sc.get("narration") or "").strip()
        if not nar:
            continue
        role = str(sc.get("role") or ("hook" if i == 0 else ("cta" if i == len(raw_scenes) - 1 else "mechanism"))).lower().strip()
        vd = dict(sc.get("visual_data") or {})
        arch = str(vd.get("archetype") or "hologram_stack_slabs")
        vd["topic"] = topic
        vd["domain"] = domain
        vd["teaching_style"] = style
        vd["show_mascot"] = show_mascot
        acc_key = str(vd.get("accent_color") or "cyan")
        if acc_key not in _ACCENT_HEX:
            vd["accent_color"] = "cyan"

        out_item: Dict[str, Any] = {
            "scene_id": len(norm) + 1,
            "role": role,
            "scene_tone": str(sc.get("scene_tone") or get_tone_profile(tone, role=role, idx=i).get("key") or "auto_2026_director"),
            "sfx_cue": str(sc.get("sfx_cue") or ("punch_impact" if i == 0 else ("success_chime" if i == len(raw_scenes) - 1 else "pop_snap"))),
            "narration": nar,
            "visual_type": HOLOGRAM_V31_MODE,
            "routed_engine": f"Studio V31 • {arch}",
            "art_style": "v31_hologram_navy",
            "backdrop": "v31_cyber_grid",
            "transition": "smooth_fade",
            "text_fx": "clean_hud",
            "visual_data": vd,
            "actions": [],
            "_disable_actions_overlay": True,
            "_disable_camera_actions": True,
            "duration": max(4.2, min(11.5, 0.38 * len(nar.split()))),
        }
        if isinstance(sc.get("dialogue"), list) and sc.get("dialogue"):
            out_item["dialogue"] = sc["dialogue"]
        norm.append(out_item)

    if not norm:
        return generate_v31_hologram_timeline(topic, mode_key, tone, "short", voice, watermark, audience_level, hook_style, cta_style, cta_keyword, show_mascot)

    return {
        "topic": topic,
        "v2_engine": HOLOGRAM_V31_MODE,
        "domain": domain,
        "teaching_style": style,
        "art_style": "v31_hologram_navy",
        "header_brand": wm_clean,
        "scenes": norm,
    }


# ---------------------------------------------------------------------------
# 2.5D Cyber Hologram HTML5 / Isometric SVG Renderer (4K-fast zero-blur CSS)
# ---------------------------------------------------------------------------

def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


_V31_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100%;overflow:hidden;background:linear-gradient(172deg,#09172E 0%,#050C1B 58%,#020611 100%);
 color:#F8FAFC;font-family:"Nirmala UI","Segoe UI","Noto Sans Devanagari",system-ui,sans-serif}
.orb{position:absolute;border-radius:50%;pointer-events:none}
.orb.a{width:760px;height:760px;left:-220px;top:-190px;background:radial-gradient(circle,var(--accA) 0%,transparent 68%);opacity:.34}
.orb.b{width:680px;height:680px;right:-200px;bottom:-150px;background:radial-gradient(circle,rgba(168,85,247,.26) 0%,transparent 68%);opacity:.36}
.gridbg{position:absolute;inset:0;background-image:
 linear-gradient(rgba(56,189,248,.045) 1px,transparent 1px),
 linear-gradient(90deg,rgba(56,189,248,.045) 1px,transparent 1px);
 background-size:42px 42px;pointer-events:none}
.shell{position:absolute;inset:0;display:flex;flex-direction:column;padding:24px 36px 26px;gap:12px;z-index:2;overflow:hidden}
.toprow{display:flex;align-items:center;justify-content:center;gap:10px;flex-shrink:0}
.wmpill{font-size:20px;font-weight:800;letter-spacing:.4px;color:#F8FAFC;background:rgba(12,24,48,.88);border:1.6px solid rgba(56,189,248,.42);
 padding:7px 22px;border-radius:999px;white-space:nowrap}
.headblock{text-align:center;flex-shrink:0}
.headline{font-size:56px;font-weight:900;line-height:1.08;letter-spacing:-1px;color:#F8FAFC}
.headline em{font-style:normal;color:var(--acc)}
.arena-frame{flex:1 1 0;min-height:0;border-radius:26px;border:1.8px solid rgba(56,189,248,.34);
 background:linear-gradient(160deg,rgba(8,21,44,.90),rgba(4,10,24,.95));padding:18px;
 display:flex;flex-direction:column;justify-content:space-between;position:relative;overflow:hidden}
.stage-wrap{flex:1 1 0;min-height:0;position:relative;display:flex;flex-direction:column;overflow:hidden}
#v31-cam{flex:1 1 0;min-height:0;display:flex;flex-direction:column;position:relative;padding:8px;transform-origin:center center;will-change:transform,opacity}
.stage-svg-box{flex:1 1 0;min-height:0;display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden}
.stage-svg-box svg{width:100%;height:100%;display:block}
/* Code HUD specifics */
.ed{flex:1 1 0;min-height:0;background:#081222;border:1.8px solid #234066;border-radius:18px;display:flex;flex-direction:column;overflow:hidden}
.edbar{display:flex;justify-content:space-between;align-items:center;padding:11px 16px;background:#060D1A;border-bottom:1.5px solid #1E3556;font:800 18px Consolas,monospace;color:var(--acc)}
.edbody{flex:1 1 0;padding:18px 20px;font:600 24px/1.55 Consolas,monospace;color:#E2E8F0;white-space:pre-wrap;overflow:hidden}
.kw{color:#F472B6;font-weight:800}.fn{color:#38BDF8;font-weight:800}.st{color:#4ADE80}.nu{color:#FBBF24}.cm{color:#64748B}
.outbox{background:#05111A;border:1.8px solid rgba(16,185,129,.5);border-radius:16px;padding:14px 18px;font:700 22px/1.4 Consolas,monospace;color:#6EE7B7;flex-shrink:0}
/* Minimal Borderless Bottom Subtitle Line */
.kara-lite{flex-shrink:0;padding:8px 18px;text-align:center;min-height:54px;display:flex;align-items:center;justify-content:center}
#kara{font-size:26px;font-weight:800;line-height:1.3;color:#CBD5E1;text-shadow:0 2px 8px rgba(0,0,0,.85)}
#kara .kac{color:var(--acc);text-decoration:underline;text-underline-offset:5px;text-decoration-thickness:3px}
.mascot-badge{position:absolute;right:8px;bottom:6px;width:124px;height:138px;pointer-events:none;z-index:4}
[data-scan]{stroke-dasharray:14 8;stroke-linecap:round}
"""


def _hl_code_html(code: str) -> str:
    """Single-pass syntax highlighter in Python — 100% immune to HTML-attribute corruption."""
    tok_re = re.compile(
        r'(#[^\n]*|"(?:\\.|[^"])*"|\'(?:\\.|[^\'])*\'|'
        r'\b(?:def|class|import|from|return|if|else|elif|for|while|in|not|and|or|None|True|False|with|as|try|except|yield|async|await|SELECT|FROM|WHERE|GROUP|ORDER|BY|JOIN|LEFT|RIGHT|INNER|HAVING|LIMIT|WITH|AS|ON)\b|'
        r'\b\d+(?:\.\d+)?\b)'
    )
    out: List[str] = []
    last = 0
    for m in tok_re.finditer(code):
        if m.start() > last:
            out.append(_esc(code[last:m.start()]))
        t = m.group(0)
        if t.startswith("#"):
            cls = "cm"
        elif t.startswith(("'", '"')):
            cls = "st"
        elif t[0].isdigit():
            cls = "nu"
        else:
            cls = "kw"
        out.append(f'<span class="{cls}">{_esc(t)}</span>')
        last = m.end()
    if last < len(code):
        out.append(_esc(code[last:]))
    return "".join(out)


def _mascot_svg(acc: str) -> str:
    """Crisp vector Indian Tech Host avatar holding glowing pointer."""
    return (
        f'<div class="mascot-badge" data-rev="0.12">'
        f'<svg viewBox="0 0 140 160" width="124" height="138">'
        f'<circle cx="70" cy="46" r="26" fill="#D99B72" stroke="{acc}" stroke-width="2.5"/>'
        f'<path d="M44 42 C46 18, 94 18, 96 42 C90 28, 52 28, 44 42 Z" fill="#1E293B"/>'
        f'<circle cx="61" cy="46" r="3" fill="#0F172A"/><circle cx="79" cy="46" r="3" fill="#0F172A"/>'
        f'<path d="M62 57 Q70 63 78 57" fill="none" stroke="#7C2D12" stroke-width="2.5" stroke-linecap="round"/>'
        f'<path d="M36 135 C36 92, 104 92, 104 135 Z" fill="#1E40AF" stroke="{acc}" stroke-width="2.5"/>'
        f'<line x1="36" y1="108" x2="10" y2="74" stroke="#D99B72" stroke-width="7" stroke-linecap="round"/>'
        f'<line x1="10" y1="74" x2="2" y2="56" stroke="{acc}" stroke-width="4" stroke-linecap="round"/>'
        f'<circle cx="2" cy="56" r="5" fill="#FBBF24"/>'
        f'</svg></div>'
    )


_MORPH_TOPOLOGIES = frozenset({
    "comm_mesh", "sequence_bus", "ring_cycle", "matrix", "hierarchy_tree",
    "concentric", "gate_shield", "split_compare", "isometric_pipe",
})


def _render_archetype_stage_html(vd: Dict[str, Any], acc: str) -> str:
    arch = str(vd.get("archetype") or "hologram_stack_slabs")
    dom_str = str(vd.get("domain") or "system")
    topic_str = str(vd.get("topic") or "")
    dom_def = domain_default_payload(dom_str, topic_str)
    rows = vd.get("rows") or dom_def["rows"]
    slabs = [str(s) for s in (vd.get("slabs") or dom_def["slabs"])][:6]
    src_lbl = str(vd.get("source_label") or dom_def["source_label"])[:20]
    gate_lbl = str(vd.get("gate_label") or dom_def["gate_label"])[:24]
    l_lbl = str(vd.get("left_label") or dom_def["left_label"])[:22]
    r_lbl = str(vd.get("right_label") or dom_def["right_label"])[:22]

    # Interactive IDE / CLI / SQL Grid / Cloud Console / Diff / Agent Trace UI Workbench Panels
    ui_html = render_ui_panel_archetype(arch, vd, acc, _esc, _hl_code_html)
    if ui_html is not None:
        return ui_html

    # Canonical Architecture / Flowchart / ER Schema Diagram Engines
    diag_html = render_diagram_archetype(arch, vd, acc, _esc)
    if diag_html is not None:
        return diag_html

    # Clean Icon-Connected ETL Pipelines, Brand AI/Cloud Ecosystems, SAP 3-Tier & Parquet 3D Cubes
    brand_html = render_brand_and_icon_archetype(arch, vd, acc, _esc)
    if brand_html is not None:
        return brand_html

    # Dynamic Morph Override: allow any non-UI archetype to morph across the 9 canonical 2.5D topologies
    req_morph = str(vd.get("morph_style") or "").strip().lower()
    if req_morph in _MORPH_TOPOLOGIES:
        return render_topology_archetype(arch, vd, acc, _esc, l_lbl, r_lbl, gate_lbl)

    # Phase 2 Parameterized 2.5D Metaphor Families (32 specialized archetypes)
    phase2_html = render_phase2_archetype(arch, vd, acc, _esc, l_lbl, r_lbl, gate_lbl)
    if phase2_html is not None:
        return phase2_html

    # Phase 3 Parameterized 2.5D Metaphor Families (56 specialized archetypes -> 110 total)
    phase3_html = render_phase3_archetype(arch, vd, acc, _esc, l_lbl, r_lbl, gate_lbl)
    if phase3_html is not None:
        return phase3_html

    # 1. GLASS FILTER GATE (Image 7 inspired: Cylinder -> Angled Glass Wall -> Pass vs Red DISCARDED)
    if arch == "glass_filter_gate":
        beams = []
        for i, r in enumerate(rows[:5]):
            y = 190 + i * 105
            is_bad = str(r.get("status", "")).lower() in ("drop", "null", "fail")
            col = "#F43F5E" if is_bad else "#22D3EE"
            rev = f"{0.12 + i * 0.11:.2f}"
            lbl = _esc(f"{r.get('k','row')} • {r.get('v','')}")
            if is_bad:
                beams.append(
                    f'<g data-rev="{rev}">'
                    f'<line x1="255" y1="{y}" x2="495" y2="{y}" stroke="{col}" stroke-width="5" stroke-dasharray="10 7"/>'
                    f'<path d="M510 {y} Q520 {y+85} 480 {y+150}" fill="none" stroke="#F43F5E" stroke-width="4" stroke-dasharray="7 5"/>'
                    f'<rect x="370" y="{y+135}" width="220" height="44" rx="10" fill="rgba(244,63,94,0.22)" stroke="#F43F5E" stroke-width="2"/>'
                    f'<text x="480" y="{y+164}" text-anchor="middle" fill="#FDA4AF" font-size="20" font-weight="800" font-family="Consolas,monospace">⚠ DISCARDED</text>'
                    f'</g>'
                )
            else:
                beams.append(
                    f'<g data-rev="{rev}">'
                    f'<line x1="255" y1="{y}" x2="615" y2="{y}" stroke="{col}" stroke-width="6" data-scan="line"/>'
                    f'<circle cx="255" cy="{y}" r="7.5" fill="{col}" stroke="#FFF" stroke-width="1.6" data-pkt="255,{y},615,{y},{i*0.16:.2f}"/>'
                    f'<rect x="615" y="{y-24}" width="250" height="46" rx="11" fill="rgba(16,185,129,0.2)" stroke="#10B981" stroke-width="2"/>'
                    f'<text x="740" y="{y+6}" text-anchor="middle" fill="#A7F3D0" font-size="21" font-weight="800" font-family="Consolas,monospace">✓ {lbl}</text>'
                    f'</g>'
                )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 820">
            <!-- 3D Isometric DB Cylinder -->
            <g data-rev="0.04">
              <ellipse cx="145" cy="240" rx="100" ry="34" fill="#1D3B68" stroke="#38BDF8" stroke-width="3"/>
              <path d="M45 240 L45 500 A100 34 0 0 0 245 500 L245 240" fill="#0F2344" stroke="#38BDF8" stroke-width="3"/>
              <ellipse cx="145" cy="330" rx="100" ry="30" fill="none" stroke="rgba(56,189,248,0.45)" stroke-width="2"/>
              <ellipse cx="145" cy="415" rx="100" ry="30" fill="none" stroke="rgba(56,189,248,0.45)" stroke-width="2"/>
              <text x="145" y="185" text-anchor="middle" fill="#BAE6FD" font-size="24" font-weight="900" font-family="Consolas,monospace">{_esc(src_lbl)}</text>
            </g>
            <!-- Angled Isometric Glass Filter Wall -->
            <g data-rev="0.08">
              <polygon points="480,105 565,65 565,620 480,665" fill="rgba(168,85,247,0.18)" stroke="#A855F7" stroke-width="3.5"/>
              <rect x="385" y="42" width="290" height="48" rx="12" fill="#0F1D3B" stroke="#22D3EE" stroke-width="2.5"/>
              <text x="530" y="74" text-anchor="middle" fill="#67E8F9" font-size="22" font-weight="900" font-family="Consolas,monospace">{_esc(gate_lbl)}</text>
            </g>
            {''.join(beams)}
          </svg>
        </div>"""

    # 2. MAGNETIC 3D BUCKETS (Images 3 & 8 inspired: Rows -> Curved Particle Arcs -> 2 Isometric Translucent Buckets)
    if arch == "magnetic_buckets":
        left_r = [r for r in rows if str(r.get("target", "left")) == "left"][:3]
        right_r = [r for r in rows if str(r.get("target", "left")) != "left"][:3]
        if not left_r:
            left_r = rows[:2]
        if not right_r:
            right_r = rows[2:4]
        chips_top = "".join(
            f'<g data-rev="{0.06 + i * 0.06:.2f}">'
            f'<rect x="{50 + (i % 2) * 435}" y="{40 + (i // 2) * 76}" width="405" height="60" rx="12" fill="#0F2142" stroke="{("#A855F7" if r in right_r else "#22D3EE")}" stroke-width="2"/>'
            f'<text x="{252 + (i % 2) * 435}" y="{78 + (i // 2) * 76}" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="800" font-family="Consolas,monospace">{_esc(r.get("id",""))} • {_esc(r.get("k",""))} • {_esc(r.get("v",""))}</text>'
            f'</g>'
            for i, r in enumerate(rows[:4])
        )
        l_stack = "".join(
            f'<rect x="115" y="{555 - i * 56}" width="210" height="44" rx="8" fill="rgba(16,185,129,0.22)" stroke="#34D399" stroke-width="2" data-rev="{0.40 + i * 0.10:.2f}"/>'
            f'<text x="220" y="{584 - i * 56}" text-anchor="middle" fill="#D1FAE5" font-size="20" font-weight="800" font-family="Consolas,monospace" data-rev="{0.40 + i * 0.10:.2f}">{_esc(r.get("k",""))}: {_esc(r.get("v",""))}</text>'
            for i, r in enumerate(left_r)
        )
        r_stack = "".join(
            f'<rect x="615" y="{555 - i * 56}" width="210" height="44" rx="8" fill="rgba(244,63,94,0.20)" stroke="#FB7185" stroke-width="2" data-rev="{0.45 + i * 0.10:.2f}"/>'
            f'<text x="720" y="{584 - i * 56}" text-anchor="middle" fill="#FFE4E6" font-size="20" font-weight="800" font-family="Consolas,monospace" data-rev="{0.45 + i * 0.10:.2f}">{_esc(r.get("k",""))}: {_esc(r.get("v",""))}</text>'
            for i, r in enumerate(right_r)
        )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 820">
            {chips_top}
            <!-- Curved Trajectory Arcs -->
            <path d="M 330 210 C 260 300, 220 350, 220 430" fill="none" stroke="#22D3EE" stroke-width="5" stroke-dasharray="12 8" data-rev="0.22"/>
            <path d="M 610 210 C 680 300, 720 350, 720 430" fill="none" stroke="#A855F7" stroke-width="5" stroke-dasharray="12 8" data-rev="0.26"/>
            <!-- Left 3D Translucent Bucket -->
            <g data-rev="0.30">
              <path d="M85 450 L110 715 A110 34 0 0 0 330 715 L355 450 Z" fill="rgba(34,211,238,0.14)" stroke="#22D3EE" stroke-width="3.5"/>
              <ellipse cx="220" cy="450" rx="135" ry="34" fill="rgba(14,42,72,0.85)" stroke="#22D3EE" stroke-width="3.5"/>
              <rect x="118" y="645" width="204" height="48" rx="12" fill="#081A2E" stroke="#22D3EE" stroke-width="2.5"/>
              <text x="220" y="677" text-anchor="middle" fill="#67E8F9" font-size="22" font-weight="900" font-family="Consolas,monospace">{_esc(l_lbl)}</text>
            </g>
            <!-- Right 3D Translucent Bucket -->
            <g data-rev="0.34">
              <path d="M585 450 L610 715 A110 34 0 0 0 830 715 L855 450 Z" fill="rgba(168,85,247,0.14)" stroke="#A855F7" stroke-width="3.5"/>
              <ellipse cx="720" cy="450" rx="135" ry="34" fill="rgba(26,18,52,0.85)" stroke="#A855F7" stroke-width="3.5"/>
              <rect x="618" y="645" width="204" height="48" rx="12" fill="#180F30" stroke="#A855F7" stroke-width="2.5"/>
              <text x="720" y="677" text-anchor="middle" fill="#D8B4FE" font-size="22" font-weight="900" font-family="Consolas,monospace">{_esc(r_lbl)}</text>
            </g>
            {l_stack}{r_stack}
          </svg>
        </div>"""

    # 3. HOLOGRAM STACK SLABS (Images 9 & 10 inspired: Floating Beveled 2.5D Isometric Slabs)
    if arch in ("hologram_stack_slabs", "de_medallion_tiers", "ai_rag_funnel"):
        cols = ["#22D3EE", "#F43F5E", "#A855F7", "#38BDF8", "#10B981", "#FBBF24"]
        n = max(3, min(6, len(slabs)))
        step_y = min(116, 620 // n)
        start_y = max(48, (760 - n * step_y) // 2)
        slab_svg = []
        for i, lbl in enumerate(slabs[:n]):
            y0 = start_y + i * step_y
            c = cols[i % len(cols)]
            rev = f"{0.08 + i * 0.13:.2f}"
            conn = (
                f'<line x1="395" y1="{y0+88}" x2="395" y2="{y0+step_y}" stroke="{c}" stroke-width="3" stroke-dasharray="6 5"/>'
                if i < n - 1 else ""
            )
            slab_svg.append(
                f'<g data-rev="{rev}">'
                f'{conn}'
                f'<polygon points="62,{y0+74} 728,{y0+74} 714,{y0+90} 48,{y0+90}" fill="rgba(5,14,30,0.96)" stroke="{c}" stroke-width="2"/>'
                f'<polygon points="48,{y0+14} 62,{y0} 740,{y0} 728,{y0+74} 48,{y0+74}" fill="rgba(13,30,58,0.94)" stroke="{c}" stroke-width="3"/>'
                f'<circle cx="96" cy="{y0+37}" r="18" fill="{c}"/>'
                f'<text x="96" y="{y0+44}" text-anchor="middle" fill="#041020" font-size="20" font-weight="900" font-family="Consolas,monospace">{i+1}</text>'
                f'<text x="132" y="{y0+46}" fill="#F8FAFC" font-size="25" font-weight="900" font-family="Consolas,monospace">{_esc(lbl[:30])}</text>'
                f'<line x1="734" y1="{y0+38}" x2="770" y2="{y0+38}" stroke="{c}" stroke-width="2.5"/>'
                f'<rect x="770" y="{y0+17}" width="134" height="42" rx="10" fill="#0B1933" stroke="{c}" stroke-width="2.2"/>'
                f'<text x="837" y="{y0+44}" text-anchor="middle" fill="{c}" font-size="18" font-weight="900" font-family="Consolas,monospace">STEP 0{i+1}</text>'
                f'</g>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 820">{"".join(slab_svg)}</svg></div>'

    # 4. DUAL LASER X-RAY (Images 1, 3, 4 inspired: Split Chambers + Horizontal/Vertical Laser Beams + SKIP/KEEP)
    if arch == "dual_laser_xray":
        left_items = []
        right_items = []
        for i, r in enumerate(rows[:5]):
            y = 200 + i * 95
            is_null = str(r.get("status", "")).lower() in ("null", "drop", "fail")
            rev = f"{0.14 + i * 0.12:.2f}"
            left_items.append(
                f'<g data-rev="{rev}">'
                f'<rect x="40" y="{y}" width="390" height="72" rx="12" fill="rgba(16,185,129,0.16)" stroke="#34D399" stroke-width="2.2"/>'
                f'<text x="64" y="{y+44}" fill="#F8FAFC" font-size="22" font-weight="800" font-family="Consolas,monospace">{_esc(r.get("id",""))} {_esc(r.get("k",""))} | {_esc(r.get("v",""))}</text>'
                f'<rect x="335" y="{y+16}" width="78" height="40" rx="8" fill="#10B981"/><text x="374" y="{y+43}" text-anchor="middle" fill="#03150E" font-size="21" font-weight="900">+1</text>'
                f'</g>'
            )
            r_bg = "rgba(244,63,94,0.22)" if is_null else "rgba(16,185,129,0.16)"
            r_st = "#F43F5E" if is_null else "#A855F7"
            badge = "SKIP" if is_null else "+1"
            b_col = "#F43F5E" if is_null else "#10B981"
            right_items.append(
                f'<g data-rev="{rev}">'
                f'<rect x="510" y="{y}" width="390" height="72" rx="12" fill="{r_bg}" stroke="{r_st}" stroke-width="2.2"/>'
                f'<text x="534" y="{y+44}" fill="#F8FAFC" font-size="22" font-weight="800" font-family="Consolas,monospace">{_esc(r.get("v",""))}</text>'
                f'<rect x="802" y="{y+16}" width="84" height="40" rx="8" fill="{b_col}"/><text x="844" y="{y+43}" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900">{badge}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 820">
            <rect x="24" y="30" width="424" height="750" rx="20" fill="rgba(8,24,46,0.85)" stroke="#22D3EE" stroke-width="3"/>
            <text x="236" y="88" text-anchor="middle" fill="#22D3EE" font-size="26" font-weight="900" font-family="Consolas,monospace">{_esc(l_lbl)}</text>
            <rect x="492" y="30" width="424" height="750" rx="20" fill="rgba(22,12,46,0.85)" stroke="#A855F7" stroke-width="3"/>
            <text x="704" y="88" text-anchor="middle" fill="#D8B4FE" font-size="26" font-weight="900" font-family="Consolas,monospace">{_esc(r_lbl)}</text>
            {''.join(left_items)}{''.join(right_items)}
            <!-- Laser Beams -->
            <line x1="35" y1="360" x2="435" y2="360" stroke="#22D3EE" stroke-width="6" data-rev="0.35"/>
            <line x1="650" y1="130" x2="650" y2="700" stroke="#A855F7" stroke-width="6" data-rev="0.45"/>
          </svg>
        </div>"""

    # 5. SORTED TROPHY BOARD (Images 5 & 11 inspired: Output Rows + Golden Vertical ORDER BY Arrow + Trophy)
    if arch == "sorted_trophy_board":
        bar_svg = []
        for i, r in enumerate(rows[:5]):
            y = 80 + i * 96
            is_drop = str(r.get("status", "")).lower() in ("drop", "fail")
            col = "#F43F5E" if is_drop else ("#FBBF24" if i == 0 else "#22D3EE")
            bar_svg.append(
                f'<g data-rev="{0.10 + i * 0.11:.2f}">'
                f'<rect x="75" y="{y}" width="640" height="72" rx="14" fill="rgba(12,26,52,0.92)" stroke="{col}" stroke-width="2.6"/>'
                f'<text x="108" y="{y+45}" fill="{col}" font-size="24" font-weight="900" font-family="Consolas,monospace">#{i+1}  {_esc(r.get("k",""))}</text>'
                f'<text x="685" y="{y+45}" text-anchor="end" fill="#F8FAFC" font-size="25" font-weight="900" font-family="Consolas,monospace">{_esc(r.get("v",""))}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 820">
            <rect x="42" y="34" width="710" height="580" rx="24" fill="rgba(7,16,34,0.88)" stroke="#38BDF8" stroke-width="2.5"/>
            {''.join(bar_svg)}
            <!-- Golden Vertical Sort Arrow -->
            <g data-rev="0.30">
              <line x1="835" y1="90" x2="835" y2="555" stroke="#FBBF24" stroke-width="10" stroke-linecap="round"/>
              <polygon points="835,585 805,530 865,530" fill="#FBBF24"/>
              <text x="835" y="65" text-anchor="middle" fill="#FDE68A" font-size="22" font-weight="900" font-family="Consolas,monospace">SORT</text>
            </g>
            <!-- Trophy Verdict Badge -->
            <g data-rev="0.58">
              <circle cx="470" cy="705" r="78" fill="#172546" stroke="#FBBF24" stroke-width="4.5"/>
              <text x="470" y="725" text-anchor="middle" font-size="68">🏆</text>
            </g>
          </svg>
        </div>"""

    # 6. CODE + TELEMETRY HUD (Progressive line-by-line code & console execution reveal)
    if arch == "code_telemetry_hud":
        dom_c = domain_code_defaults(dom_str, topic_str)
        raw_lines = str(vd.get("code") or dom_c["code"]).splitlines()[:10]
        code_lines_html = "".join(
            f'<div data-rev="{0.06 + i * 0.06:.2f}">{_hl_code_html(ln) if ln.strip() else "&nbsp;"}</div>'
            for i, ln in enumerate(raw_lines)
        )
        out_raw = (vd.get("output_lines") or dom_c["output_lines"])[:4]
        out_html = "".join(
            f'<div data-rev="{0.46 + i * 0.10:.2f}">{_esc(l)}</div>'
            for i, l in enumerate(out_raw)
        )
        return f"""
        <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:14px">
          <div class="ed" data-rev="0.03">
            <div class="edbar"><span>● ● ●  {_esc(vd.get('filename') or dom_c['filename'])}</span><span>▶ LIVE TRACE</span></div>
            <div class="edbody">{code_lines_html}</div>
          </div>
          <div class="outbox" data-rev="0.42">{out_html}</div>
        </div>"""

    # 7. ORBITAL / NETWORK / LOOP / AGENT / ASYNCIO / RADAR METAPHORS
    if arch in ("py_event_loop_orbit", "ai_react_agent_orbit", "sys_3am_outage_radar"):
        nodes = slabs[:5] if len(slabs) >= 4 else ["Thought", "MCP Tool", "Observe", "Verify", "Answer"]
        is_radar = arch == "sys_3am_outage_radar"
        ring_col = "#F43F5E" if is_radar else acc
        node_svg = []
        import math
        for i, lbl in enumerate(nodes):
            ang = -math.pi / 2 + (2 * math.pi * i) / len(nodes)
            cx = 470 + int(255 * math.cos(ang))
            cy = 400 + int(245 * math.sin(ang))
            node_svg.append(
                f'<g data-rev="{0.10 + i * 0.12:.2f}">'
                f'<line x1="470" y1="400" x2="{cx}" y2="{cy}" stroke="{ring_col}" stroke-width="3" stroke-dasharray="9 6"/>'
                f'<rect x="{cx-125}" y="{cy-42}" width="250" height="84" rx="16" fill="#0B1C38" stroke="{ring_col}" stroke-width="3"/>'
                f'<text x="{cx}" y="{cy+8}" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{_esc(lbl[:18])}</text>'
                f'</g>'
            )
        center_lbl = "P0 ALERT!" if is_radar else ("EVENT LOOP" if arch == "py_event_loop_orbit" else "AGENT CORE")
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <circle cx="470" cy="400" r="255" fill="none" stroke="rgba(56,189,248,0.28)" stroke-width="3" stroke-dasharray="14 10"/>
            <circle cx="470" cy="400" r="145" fill="none" stroke="{ring_col}" stroke-width="2.5" opacity="0.45"/>
            {''.join(node_svg)}
            <circle cx="470" cy="400" r="95" fill="#08142C" stroke="{ring_col}" stroke-width="4" data-rev="0.04"/>
            <text x="470" y="408" text-anchor="middle" fill="{ring_col}" font-size="24" font-weight="900" font-family="Consolas,monospace">{center_lbl}</text>
          </svg>
        </div>"""

    # 8. QUIZ + MASCOT + VERDICT
    if arch == "quiz_mascot_verdict":
        q = _esc(vd.get("quiz_q") or "What matters most in production?")
        opts = [str(o) for o in (vd.get("quiz_options") or ["Guesswork", "Clean Architecture + Proof", "Manual Patches"])][:3]
        ans = int(vd.get("quiz_answer_idx") or 1)
        takes = [str(t) for t in (vd.get("takeaway_points") or ["Step 1 verified", "Zero-lock flow", "Production safe"])][:3]
        opt_html = "".join(
            f'<div data-rev="{0.15 + i * 0.12:.2f}" style="padding:18px 22px;border-radius:16px;font:800 24px Segoe UI,sans-serif;'
            f'background:{"rgba(16,185,129,0.22)" if i == ans else "rgba(11,23,44,0.92)"};'
            f'border:2.2px solid {"#10B981" if i == ans else "#25446E"};color:{"#A7F3D0" if i == ans else "#E2E8F0"}">'
            f'{chr(65+i)}) {_esc(o)} {"✓" if i == ans else ""}</div>'
            for i, o in enumerate(opts)
        )
        tk_html = "".join(
            f'<div style="font:700 22px Segoe UI,sans-serif;color:#BAE6FD" data-rev="{0.52 + i * 0.08:.2f}">✓ {_esc(t)}</div>'
            for i, t in enumerate(takes)
        )
        return f"""
        <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;justify-content:space-evenly;gap:14px">
          <div style="padding:20px 24px;border-radius:18px;background:rgba(12,26,52,0.94);border:2px solid {acc};font:900 28px/1.3 Segoe UI,sans-serif;color:#FFF" data-rev="0.06">{q}</div>
          <div style="display:flex;flex-direction:column;gap:12px">{opt_html}</div>
          <div style="padding:18px 22px;border-radius:16px;background:rgba(8,18,36,0.94);border:1.6px solid rgba(56,189,248,0.35);display:flex;flex-direction:column;gap:8px">{tk_html}</div>
        </div>"""

    # 9. UNIVERSAL 2.5D MULTI-BLOCK METAPHOR RENDERER FOR REMAINING 14 SPECIALIZED ARCHETYPES
    # (Covers: join_magnet_bridge, btree_index_seek, py_stack_heap_towers, py_gil_toll_bridge,
    #  ai_token_prism, de_cdc_wal_stream, de_partition_pruning, sys_circuit_breaker, sys_rate_limiter, logic_before_after_race)
    if arch == "de_partition_pruning":
        cubes = []
        for idx in range(12):
            r, c = divmod(idx, 4)
            x, y = 75 + c * 205, 130 + r * 195
            hit = idx in (2, 7)
            col = "#10B981" if hit else "#334155"
            fill = "rgba(16,185,129,0.25)" if hit else "rgba(15,23,42,0.75)"
            lbl = f"P{idx+1:02d} HIT ✓" if hit else f"P{idx+1:02d} SKIP"
            cubes.append(
                f'<g data-rev="{0.06 + idx * 0.04:.2f}">'
                f'<rect x="{x}" y="{y}" width="175" height="145" rx="16" fill="{fill}" stroke="{col}" stroke-width="3"/>'
                f'<text x="{x+87}" y="{y+82}" text-anchor="middle" fill="{("#A7F3D0" if hit else "#64748B")}" font-size="22" font-weight="900" font-family="Consolas,monospace">{lbl}</text>'
                f'</g>'
            )
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 780"><text x="470" y="65" text-anchor="middle" fill="{acc}" font-size="26" font-weight="900" font-family="Consolas,monospace">PREDICATE PRUNING LASER</text>{"".join(cubes)}</svg></div>'

    if arch == "logic_before_after_race":
        l_v = _esc(rows[0].get("v", "18.4s") if rows else "18.4s")
        r_v = _esc(rows[1].get("v", "0.4ms") if len(rows) > 1 else "0.4ms")
        return f"""
        <div style="flex:1 1 0;display:flex;flex-direction:column;justify-content:space-evenly;gap:22px">
          <div data-rev="0.12" style="padding:24px;border-radius:18px;background:rgba(244,63,94,0.14);border:2px solid #F43F5E">
            <div style="font:900 22px Consolas,monospace;color:#FDA4AF;margin-bottom:12px">✕ {_esc(l_lbl)}</div>
            <div style="height:44px;border-radius:12px;background:#1E1B2E;overflow:hidden"><div style="width:90%;height:100%;background:linear-gradient(90deg,#F43F5E,#FB7185)"></div></div>
            <div style="font:900 32px Consolas,monospace;color:#F43F5E;margin-top:10px">{l_v} (BOTTLENECK)</div>
          </div>
          <div data-rev="0.34" style="padding:24px;border-radius:18px;background:rgba(16,185,129,0.14);border:2px solid #10B981">
            <div style="font:900 22px Consolas,monospace;color:#A7F3D0;margin-bottom:12px">⚡ {_esc(r_lbl)}</div>
            <div style="height:44px;border-radius:12px;background:#0F2420;overflow:hidden"><div style="width:18%;height:100%;background:linear-gradient(90deg,#10B981,#34D399)"></div></div>
            <div style="font:900 32px Consolas,monospace;color:#34D399;margin-top:10px">{r_v} (OPTIMIZED ✓)</div>
          </div>
        </div>"""

    # 9A. PYTHON STACK <-> HEAP LASER POINTERS
    if arch == "py_stack_heap_towers":
        items = rows[:4] if rows else [{"id": "a", "k": "list[1,2]", "v": "0x7F01 • ref=2", "status": "pass"}]
        pair_svg = []
        for i, r in enumerate(items):
            y = 145 + i * 150
            is_bad = str(r.get("status", "")).lower() in ("drop", "fail", "gc")
            c = "#F43F5E" if is_bad else ("#22D3EE" if i % 2 == 0 else "#A855F7")
            rev = f"{0.12 + i * 0.14:.2f}"
            var_lbl = _esc(str(r.get("id") or r.get("k") or f"var_{i+1}")[:18])
            val_lbl = _esc(str(r.get("k") or "PyObject")[:18])
            meta_lbl = _esc(str(r.get("v") or "0x7F0A")[:20])
            pair_svg.append(
                f'<g data-rev="{rev}">'
                f'<rect x="52" y="{y}" width="295" height="96" rx="14" fill="#0D1F3F" stroke="#38BDF8" stroke-width="2.5"/>'
                f'<text x="200" y="{y+42}" text-anchor="middle" fill="#BAE6FD" font-size="22" font-weight="900" font-family="Consolas,monospace">{var_lbl}</text>'
                f'<text x="200" y="{y+74}" text-anchor="middle" fill="#64748B" font-size="17" font-weight="800" font-family="Consolas,monospace">STACK PTR</text>'
                f'<line x1="347" y1="{y+48}" x2="540" y2="{y+48}" stroke="{c}" stroke-width="5" stroke-dasharray="10 6"/>'
                f'<polygon points="555,{y+48} 534,{y+36} 534,{y+60}" fill="{c}"/>'
                f'<rect x="558" y="{y-4}" width="332" height="104" rx="20" fill="rgba(16,32,64,0.94)" stroke="{c}" stroke-width="3"/>'
                f'<text x="724" y="{y+38}" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{val_lbl}</text>'
                f'<text x="724" y="{y+74}" text-anchor="middle" fill="{c}" font-size="18" font-weight="800" font-family="Consolas,monospace">{meta_lbl}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="28" y="36" width="342" height="726" rx="22" fill="rgba(8,22,46,0.78)" stroke="#38BDF8" stroke-width="2.5"/>
            <text x="199" y="92" text-anchor="middle" fill="#38BDF8" font-size="25" font-weight="900" font-family="Consolas,monospace">{_esc(l_lbl or "STACK FRAMES")}</text>
            <rect x="536" y="36" width="376" height="726" rx="22" fill="rgba(22,12,48,0.78)" stroke="#A855F7" stroke-width="2.5"/>
            <text x="724" y="92" text-anchor="middle" fill="#D8B4FE" font-size="25" font-weight="900" font-family="Consolas,monospace">{_esc(r_lbl or "HEAP OBJECTS")}</text>
            {"".join(pair_svg)}
          </svg>
        </div>"""

    # 9B. CONCURRENCY GATE / GIL / CIRCUIT BREAKER / RATE LIMITER
    if arch in ("py_gil_toll_bridge", "sys_circuit_breaker", "sys_rate_limiter"):
        gate_title = _esc(gate_lbl or ("GIL LOCK" if arch == "py_gil_toll_bridge" else ("CIRCUIT GATE" if arch == "sys_circuit_breaker" else "TOKEN VALVE")))
        lane_svg = []
        for i, r in enumerate(rows[:4]):
            y = 145 + i * 150
            is_bad = str(r.get("status", "")).lower() in ("drop", "fail", "blocked", "wait")
            c = "#F43F5E" if is_bad else "#10B981"
            tag = _esc(str(r.get("k") or f"T-{i+1}")[:15])
            out_t = _esc(str(r.get("v") or ("WAIT" if is_bad else "PASS"))[:14])
            dash_attr = 'stroke-dasharray="9 6"' if is_bad else ""
            box_fill = "rgba(244,63,94,0.18)" if is_bad else "rgba(16,185,129,0.18)"
            rev = f"{0.10 + i * 0.13:.2f}"
            lane_svg.append(
                f'<g data-rev="{rev}">'
                f'<rect x="36" y="{y}" width="250" height="82" rx="14" fill="#0B1E3D" stroke="#38BDF8" stroke-width="2.5"/>'
                f'<text x="161" y="{y+50}" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{tag}</text>'
                f'<line x1="286" y1="{y+41}" x2="388" y2="{y+41}" stroke="#38BDF8" stroke-width="5"/>'
                f'<line x1="552" y1="{y+41}" x2="652" y2="{y+41}" stroke="{c}" stroke-width="5" {dash_attr}/>'
                f'<rect x="654" y="{y}" width="250" height="82" rx="14" fill="{box_fill}" stroke="{c}" stroke-width="2.5"/>'
                f'<text x="779" y="{y+50}" text-anchor="middle" fill="{c}" font-size="22" font-weight="900" font-family="Consolas,monospace">{out_t}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="161" y="88" text-anchor="middle" fill="#38BDF8" font-size="23" font-weight="900" font-family="Consolas,monospace">{_esc(l_lbl)}</text>
            <text x="779" y="88" text-anchor="middle" fill="#A7F3D0" font-size="23" font-weight="900" font-family="Consolas,monospace">{_esc(r_lbl)}</text>
            <g data-rev="0.06">
              <polygon points="390,110 550,110 550,700 390,700" fill="rgba(168,85,247,0.18)" stroke="#A855F7" stroke-width="3.5"/>
              <rect x="355" y="355" width="230" height="90" rx="16" fill="#180D36" stroke="{acc}" stroke-width="3"/>
              <text x="470" y="409" text-anchor="middle" fill="{acc}" font-size="22" font-weight="900" font-family="Consolas,monospace">{gate_title[:16]}</text>
            </g>
            {"".join(lane_svg)}
          </svg>
        </div>"""

    # 9C. BTREE INDEX SEEK & JOIN MAGNET BRIDGE
    if arch in ("btree_index_seek", "join_magnet_bridge"):
        bridge_svg = []
        for i, r in enumerate(rows[:4]):
            y = 145 + i * 150
            is_miss = str(r.get("status", "")).lower() in ("drop", "null", "miss")
            c = "#F43F5E" if is_miss else acc
            lk = _esc(str(r.get("k") or f"KEY {i+1}")[:18])
            rv = _esc(str(r.get("v") or ("MISS" if is_miss else "MATCH ✓"))[:18])
            dash_miss = 'stroke-dasharray="8 6"' if is_miss else ""
            icon_sym = "✕" if is_miss else "⚡"
            card_fill = "rgba(244,63,94,0.16)" if is_miss else "rgba(16,185,129,0.18)"
            rev = f"{0.10 + i * 0.13:.2f}"
            bridge_svg.append(
                f'<g data-rev="{rev}">'
                f'<rect x="44" y="{y}" width="310" height="86" rx="14" fill="#0D2144" stroke="#22D3EE" stroke-width="2.5"/>'
                f'<text x="199" y="{y+52}" text-anchor="middle" fill="#F8FAFC" font-size="22" font-weight="900" font-family="Consolas,monospace">{lk}</text>'
                f'<path d="M 354 {y+43} C 430 {y+43}, 510 {y+43}, 582 {y+43}" fill="none" stroke="{c}" stroke-width="5" {dash_miss}/>'
                f'<circle cx="470" cy="{y+43}" r="24" fill="#09162E" stroke="{c}" stroke-width="3"/>'
                f'<text x="470" y="{y+50}" text-anchor="middle" fill="{c}" font-size="18" font-weight="900">{icon_sym}</text>'
                f'<rect x="586" y="{y}" width="310" height="86" rx="14" fill="{card_fill}" stroke="{c}" stroke-width="2.5"/>'
                f'<text x="741" y="{y+52}" text-anchor="middle" fill="{c}" font-size="22" font-weight="900" font-family="Consolas,monospace">{rv}</text>'
                f'</g>'
            )
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <rect x="44" y="42" width="310" height="58" rx="12" fill="#091B36" stroke="#22D3EE" stroke-width="2.2"/>
            <text x="199" y="79" text-anchor="middle" fill="#67E8F9" font-size="22" font-weight="900" font-family="Consolas,monospace">{_esc(l_lbl)}</text>
            <rect x="586" y="42" width="310" height="58" rx="12" fill="#091B36" stroke="#A855F7" stroke-width="2.2"/>
            <text x="741" y="79" text-anchor="middle" fill="#D8B4FE" font-size="22" font-weight="900" font-family="Consolas,monospace">{_esc(r_lbl)}</text>
            {"".join(bridge_svg)}
          </svg>
        </div>"""

    # 9D. AI TOKEN PRISM & CDC WAL STREAM
    if arch in ("ai_token_prism", "de_cdc_wal_stream"):
        nodes = slabs[:4] if len(slabs) >= 3 else ["INGEST", "TRANSFORM", "VECTORIZE", "SINK"]
        cards = []
        for i, s in enumerate(nodes):
            y = 140 + i * 150
            c = "#22D3EE" if i % 2 == 0 else "#A855F7"
            cards.append(
                f'<g data-rev="{0.10 + i * 0.14:.2f}">'
                f'<rect x="48" y="{y}" width="265" height="84" rx="14" fill="#0B1F3F" stroke="#38BDF8" stroke-width="2.5"/>'
                f'<text x="180" y="{y+50}" text-anchor="middle" fill="#F8FAFC" font-size="18" font-weight="900" font-family="Consolas,monospace">{_esc(s[:22])}</text>'
                f'<line x1="313" y1="{y+42}" x2="405" y2="395" stroke="{c}" stroke-width="3.5" stroke-dasharray="8 6"/>'
                f'<line x1="535" y1="395" x2="625" y2="{y+42}" stroke="{c}" stroke-width="3.5"/>'
                f'<rect x="627" y="{y}" width="265" height="84" rx="14" fill="rgba(16,185,129,0.16)" stroke="#10B981" stroke-width="2.5"/>'
                f'<text x="759" y="{y+50}" text-anchor="middle" fill="#A7F3D0" font-size="18" font-weight="900" font-family="Consolas,monospace">{_esc(rows[i].get("v","OK") if i < len(rows) else f"OUT 0{i+1}")[:20]}</text>'
                f'</g>'
            )
        core_lbl = "TOKEN PRISM" if arch == "ai_token_prism" else "WAL BUS"
        return f"""
        <div class="stage-svg-box">
          <svg viewBox="0 0 940 800">
            <text x="180" y="86" text-anchor="middle" fill="#38BDF8" font-size="23" font-weight="900" font-family="Consolas,monospace">{_esc(l_lbl)}</text>
            <text x="759" y="86" text-anchor="middle" fill="#34D399" font-size="23" font-weight="900" font-family="Consolas,monospace">{_esc(r_lbl)}</text>
            {"".join(cards)}
            <g data-rev="0.06">
              <polygon points="470,285 555,395 470,505 385,395" fill="rgba(168,85,247,0.26)" stroke="{acc}" stroke-width="4"/>
              <text x="470" y="403" text-anchor="middle" fill="#FFF" font-size="20" font-weight="900" font-family="Consolas,monospace">{core_lbl}</text>
            </g>
          </svg>
        </div>"""

    # Dispatch remaining 112+ 2.5D morphable archetypes across 14 Tech Pillars via high-detail Topology Engines
    return render_topology_archetype(arch, vd, acc, _esc, l_lbl, r_lbl, gate_lbl)


def _build_word_timings(scene: Dict[str, Any], scene_words: Optional[List[Dict[str, Any]]] = None) -> Tuple[List[Dict[str, Any]], bool, List[float]]:
    """
    Build normalized [s, e] word intervals + clause beat anchors.
    Devanagari/Hinglish Whisper Hybrid Mapper: ALWAYS preserves original crisp narration words
    while anchoring their timings onto Whisper's actual [start..end] speech intervals!
    """
    sc_start = float(scene.get("start_time", 0.0))
    dur = max(1.4, float(scene.get("duration", 5.0)))
    raw_words = [w for w in re.split(r"\s+", str(scene.get("narration") or "").strip()) if w]

    parsed: List[Dict[str, Any]] = []
    if scene_words and isinstance(scene_words, list):
        for sw in scene_words:
            if not isinstance(sw, dict):
                continue
            w_txt = str(sw.get("word") or sw.get("text") or "").strip()
            if not w_txt:
                continue
            s_rel = max(0.0, min(1.0, (float(sw.get("start", sc_start)) - sc_start) / dur))
            e_rel = max(s_rel + 0.01, min(1.0, (float(sw.get("end", sc_start + dur)) - sc_start) / dur))
            parsed.append({"w": w_txt, "s": s_rel, "e": e_rel})

    out: List[Dict[str, Any]] = []
    has_whisper = False
    if parsed and raw_words:
        has_whisper = True
        if len(raw_words) == len(parsed):
            # 1:1 count match -> preserve original Devanagari/Hinglish word spelling with exact Whisper timing!
            for rw, pw in zip(raw_words, parsed):
                out.append({"w": _esc(rw), "s": round(pw["s"], 4), "e": round(pw["e"], 4)})
        else:
            # Cross-script Devanagari <-> Romanized mismatch: interpolate cumulative char weights across Whisper word spans
            weights = [max(2, len(w)) for w in raw_words]
            tot_w = float(sum(weights))
            acc_w = 0.0
            n_p = len(parsed)
            for rw, wt in zip(raw_words, weights):
                f0 = acc_w / tot_w
                acc_w += wt
                f1 = acc_w / tot_w
                p_i0 = min(n_p - 1, int(f0 * n_p))
                p_i1 = min(n_p - 1, max(p_i0, int((f1 - 1e-6) * n_p)))
                s_rel = parsed[p_i0]["s"]
                e_rel = max(s_rel + 0.01, parsed[p_i1]["e"])
                out.append({"w": _esc(rw), "s": round(s_rel, 4), "e": round(e_rel, 4)})
    elif parsed:
        has_whisper = True
        out = [{"w": _esc(pw["w"]), "s": round(pw["s"], 4), "e": round(pw["e"], 4)} for pw in parsed]
    elif raw_words:
        weights = [max(2, len(w)) for w in raw_words]
        tot_w = float(sum(weights))
        acc_w = 0.0
        for w, wt in zip(raw_words, weights):
            s_rel = 0.03 + 0.92 * (acc_w / tot_w)
            acc_w += wt
            e_rel = 0.03 + 0.92 * (acc_w / tot_w)
            out.append({"w": _esc(w), "s": round(s_rel, 4), "e": round(e_rel, 4)})

    # Extract spoken clause beat anchors from punctuation boundaries for exact [data-rev] step pacing
    clauses: List[float] = [out[0]["s"] if out else 0.04]
    for i, item in enumerate(out):
        if i > 0 and i < len(out) - 1 and re.search(r"[.,!?;—|-]$", raw_words[i] if i < len(raw_words) else item["w"]):
            clauses.append(round(item["e"], 4))
    return out, has_whisper, clauses[:6]


def _build_v31_html(
    scene: Dict[str, Any],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
    scene_words: Optional[List[Dict[str, Any]]] = None,
) -> str:
    vd = dict(scene.get("visual_data") or {})
    prof = get_tone_profile(tone, scene_tone=scene.get("scene_tone"), role=str(scene.get("role") or ""))
    acc_key = str(vd.get("accent_color") or prof.get("accent_key") or "cyan")
    acc = _ACCENT_HEX.get(acc_key, "#22D3EE")

    wm = _esc(vd.get("watermark") or DEFAULT_WATERMARK)
    hud = _esc(vd.get("hud_pill") or "STUDIO V31 • HOLOGRAM")
    kicker = _esc(vd.get("scene_kicker") or "2.5D CYBER ARCHITECTURE")
    hw = _esc(vd.get("headline_white") or "System")
    ha = _esc(vd.get("headline_accent") or "X-Ray!")
    foot = _esc(vd.get("footer_note") or "Clean architecture verified")

    idx = int(vd.get("_scene_idx", max(0, int(scene.get("scene_id", 1)) - 1)))
    tot = max(1, int(vd.get("_total_scenes", 5)))
    segs = "".join(f'<div class="seg {"done" if i < idx else ("act" if i == idx else "")}"></div>' for i in range(tot))

    metrics = [str(m) for m in (vd.get("metrics") or ["2.5D X-RAY", "4K READY", "ZERO HARDCODE"])][:3]
    kpi_html = "".join(f'<div class="kpi"><b>{_esc(m)}</b><span>TELEMETRY 0{i+1}</span></div>' for i, m in enumerate(metrics))

    show_mascot_mode = str(vd.get("show_mascot") or "auto").lower()
    want_mascot = (show_mascot_mode == "always") or (
        show_mascot_mode == "auto" and (str(scene.get("role") or "") in ("hook", "cta") or vd.get("archetype") == "quiz_mascot_verdict")
    )
    mascot_html = _mascot_svg(acc) if want_mascot else ""

    stage_inner = _render_archetype_stage_html(vd, acc)
    word_timings, has_whisper, clause_anchors = _build_word_timings(scene, scene_words=scene_words)
    cam_mode = "orbital_drift" if str(vd.get("archetype") or "").startswith("ui_") else str(vd.get("camera_motion") or "push_in")
    # Keep UI workbench panels subtle-scale so chrome headers & callouts never clip during zoom
    is_ui_panel = str(vd.get("archetype") or "").startswith("ui_")
    trans_fx = str(vd.get("transition_fx") or "iris_zoom")
    hide_subs = bool(vd.get("_hide_internal_subs", False))
    kara_block = "" if hide_subs else "<div class='kara-lite'><div id='kara'></div></div>"

    js = f"""
(function(){{
const ACC = {json.dumps(acc)};
document.documentElement.style.setProperty('--acc', ACC);
document.documentElement.style.setProperty('--accA', ACC + '55');
const WORD_TIMINGS = {json.dumps(word_timings, ensure_ascii=False)};
const HAS_WHISPER = {json.dumps(has_whisper)};
const CLAUSE_ANCHORS = {json.dumps(clause_anchors)};
const CAM_MODE = {json.dumps(cam_mode)};
const IS_UI = {json.dumps(is_ui_panel)};
const TRANS_FX = {json.dumps(trans_fx)};
const camEl = document.getElementById('v31-cam');
const kar = document.getElementById('kara');
const PAGE_SIZE = 12;
let renderedPage = -1;
function renderKaraPage(pageIdx) {{
  if (!kar || !WORD_TIMINGS.length) return;
  const start = pageIdx * PAGE_SIZE;
  const end = Math.min(WORD_TIMINGS.length, start + PAGE_SIZE);
  kar.innerHTML = WORD_TIMINGS.slice(start, end)
    .map((wt, k) => '<span data-wi="' + (start + k) + '">' + wt.w + '</span>')
    .join(' ');
  renderedPage = pageIdx;
}}
if (kar && WORD_TIMINGS.length) renderKaraPage(0);

// Auto-align sequential [data-rev] items to actual Whisper speech progress curve when words exist
const revNodes = Array.from(document.querySelectorAll('[data-rev]'));
const spanRatio = WORD_TIMINGS.length ? (WORD_TIMINGS[WORD_TIMINGS.length - 1].e - WORD_TIMINGS[0].s) : 0.85;

window.__setStudioProgress = function(wp, lp) {{
  const W = Math.max(0, Math.min(1, Number(wp)||0));
  const L = Math.max(0, Math.min(1, Number(lp)||0));
  const p = HAS_WHISPER ? (L >= 0.92 ? Math.max(W, L) : Math.max(W, L * 0.25)) : Math.max(W, L);

  // 1. Entry transition + continuous cinematic zoom/pan camera rig (strictly inside stage, zero HUD clipping)
  if (camEl) {{
    const entry = Math.max(0, Math.min(1, L / 0.14));
    let sc = 1.0, tx = 0, ty = 0;
    if (IS_UI) {{ sc = 1.0 + 0.014 * L; tx = 0; ty = 0; }}
    else if (CAM_MODE === 'pull_out') sc = 1.05 - 0.05 * L;
    else if (CAM_MODE === 'pan_focus') {{ sc = 1.035; tx = -12 + 24 * L; }}
    else if (CAM_MODE === 'orbital_drift') {{ sc = 1.02 + 0.018 * Math.sin(L * Math.PI); tx = 8 * Math.sin(L * 3.14); ty = 6 * Math.cos(L * 3.14); }}
    else if (CAM_MODE === 'punch_zoom') sc = L < 0.2 ? 1.0 + 0.05 * (L / 0.2) : 1.05 - 0.035 * ((L - 0.2) / 0.8);
    else sc = 1.0 + 0.042 * L;

    if (TRANS_FX === 'depth_slide' && entry < 1) ty += (1 - entry) * 22;
    else if (TRANS_FX === 'iris_zoom' && entry < 1) sc *= (0.94 + 0.06 * entry);
    if (TRANS_FX === 'cyber_wipe' && entry < 1) {{
      const insetB = ((1 - entry) * 35).toFixed(1);
      camEl.style.clipPath = 'inset(0 0 ' + insetB + '% 0)';
    }} else {{
      camEl.style.clipPath = 'none';
    }}
    camEl.style.opacity = entry < 1 ? (0.35 + 0.65 * entry).toFixed(3) : '1';
    camEl.style.transform = 'translate3d(' + tx.toFixed(1) + 'px,' + ty.toFixed(1) + 'px,0) scale(' + sc.toFixed(4) + ')';
  }}

  // 2. Whisper & clause-paced progressive reveal with micro-elevation
  revNodes.forEach((el, idx) => {{
    const baseD = Number(el.dataset.rev || 0);
    const clauseD = (HAS_WHISPER && CLAUSE_ANCHORS.length > 1 && idx < CLAUSE_ANCHORS.length) ? CLAUSE_ANCHORS[idx] : baseD;
    const blended = HAS_WHISPER ? (baseD * 0.65 + clauseD * 0.35) : baseD;
    const d = WORD_TIMINGS.length ? Math.min(0.84, blended * Math.max(0.78, spanRatio)) : blended;
    const f = Math.max(0, Math.min(1, (p - d + 0.08) / 0.14));
    el.style.opacity = f.toFixed(3);
    if (el.tagName !== 'g' && el.tagName !== 'rect' && el.tagName !== 'line' && el.tagName !== 'circle' && el.tagName !== 'polygon' && el.tagName !== 'path') {{
      const ty = ((1 - f) * 10).toFixed(1);
      el.style.transform = 'translateY(' + ty + 'px)';
    }}
  }});

  // 3. Dynamic SVG bar growth
  document.querySelectorAll('[data-bar]').forEach(el => {{
    const targetW = Number(el.dataset.bar || 0);
    if (targetW > 0) {{
      const d = Number(el.closest('[data-rev]')?.dataset?.rev || 0.05);
      const frac = Math.max(0.05, Math.min(1, (p - d + 0.04) / 0.24));
      el.setAttribute('width', (targetW * frac).toFixed(1));
    }}
  }});

  // 4. Animated laser dash sweep + traveling communication packets
  document.querySelectorAll('[data-scan]').forEach(el => {{
    el.style.strokeDashoffset = (-(L * 220)).toFixed(1);
  }});
  document.querySelectorAll('[data-pkt]').forEach(pkt => {{
    const pts = String(pkt.dataset.pkt || '').split(',').map(Number);
    if (pts.length >= 4) {{
      const ph = pts.length >= 5 ? pts[4] : 0;
      const t = ((L * 1.9 + ph) % 1.0);
      pkt.setAttribute('cx', (pts[0] + (pts[2] - pts[0]) * t).toFixed(1));
      pkt.setAttribute('cy', (pts[1] + (pts[3] - pts[1]) * t).toFixed(1));
      pkt.setAttribute('opacity', L > 0.08 ? '0.96' : '0');
    }}
  }});

  // 5. Millisecond-synced sliding multi-page Whisper karaoke
  if (kar && WORD_TIMINGS.length) {{
    const syncT = HAS_WHISPER ? L : W;
    let hi = WORD_TIMINGS.findIndex(wt => syncT >= wt.s && syncT <= wt.e);
    if (hi < 0) {{
      hi = syncT >= WORD_TIMINGS[WORD_TIMINGS.length - 1].e
        ? WORD_TIMINGS.length - 1
        : Math.max(0, Math.min(WORD_TIMINGS.length - 1, Math.floor(W * WORD_TIMINGS.length)));
    }}
    const needPage = Math.floor(hi / PAGE_SIZE);
    if (needPage !== renderedPage) renderKaraPage(needPage);
    const sp = kar.querySelectorAll('span');
    sp.forEach(s => {{
      const wi = Number(s.dataset.wi || 0);
      s.className = wi === hi ? 'kac' : '';
      s.style.opacity = wi <= hi ? '1' : '0.42';
    }});
  }}
  document.querySelectorAll('.wave i').forEach((b, i) => {{
    const h = 10 + Math.round(22 * Math.abs(Math.sin(L * 18 + i * 0.9)));
    b.style.height = h + 'px';
  }});
}};
window.__setStudioProgress(0.15, 0.15);
}})();
"""
    return (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'/><style>{_V31_CSS}</style></head>"
        f"<body style='width:{width}px;height:{height}px'>"
        "<div class='orb a'></div><div class='orb b'></div><div class='gridbg'></div>"
        "<div class='shell'>"
        f"<div class='toprow'><span class='wmpill'>{wm}</span></div>"
        f"<div class='headblock'><div class='headline'>{hw} <em>{ha}</em></div></div>"
        "<div class='arena-frame'>"
        f"<div class='stage-wrap'><div id='v31-cam'>{stage_inner}</div>{mascot_html}</div>"
        "</div>"
        f"{kara_block}"
        "</div>"
        f"<script>{js}</script></body></html>"
    )


def render_v31_hologram_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
) -> Path:
    """Renders FPS frames for Studio V31 via the shared deterministic Chromium CDP pipeline."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    duration = max(1.4, float(scene.get("duration", 5.0)))
    total_frames = max(18, int(round(duration * max(15, int(fps or VIDEO_FPS)))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        try:
            old.unlink()
        except Exception:
            pass

    html_doc = _build_v31_html(scene, w, h, tone=tone, scene_words=scene_words)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="wp_lp",
    ):
        return out_dir

    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (7, 17, 36))
    dr = ImageDraw.Draw(img)
    dr.text((64, 120), f"{vd.get('headline_white','')} {vd.get('headline_accent','')}", fill=(34, 211, 238))
    ext = "png" if str(frame_ext or "jpg").lower() == "png" else "jpg"
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.{ext}")
    return out_dir
