"""
Studio V2 AI Director — Isolated from Classic NanoPro (zero interference with core/director.py).

Produces two flagship 2026 visual reel architectures:
1. `v2_vector_storyboard` (GyanaHut Style):
   Unified dark navy stage + top segmented story progress bar + clean progressive SVG widgets
   (chat dialogue, score meter + stamp, incremental icon cards, spaghetti red curves -> glowing hub,
    paired real-world analogy tree, split takeaway, and branded follow card).
2. `v2_spatial_isometric` (@thetechypenguin Style):
   Persistent 2.5D Isometric Architecture World (`world_nodes`, `world_edges`, `world_zones`)
   built progressively scene-by-scene with smooth camera pan/zoom (`focus_node_ids`, `node_overrides`)
   and a sleek colored-border Glassy Top HUD Card.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple

from core.config import DEFAULT_WATERMARK, GEMINI_API_KEY, GROQ_API_KEY
from core.studio_pro_engines import (
    STUDIO_PRO_KEYS,
    generate_studio_pro_timeline,
)
from core.studio_2026_cinema import (
    CINEMA_2026_MODE_OPTIONS,
    CINEMA_2026_MODES,
    generate_cinema_2026_timeline,
)
from core.studio_sql_poster_4k import (
    SQL_POSTER_4K_MODE,
    SQL_POSTER_4K_OPTION,
    generate_sql_poster_4k_timeline,
)
from core.studio_python_poster_4k import (
    PYTHON_POSTER_4K_MODE,
    PYTHON_POSTER_4K_OPTION,
    generate_python_poster_4k_timeline,
)
from core.studio_mock_interview_4k import (
    MOCK_INTERVIEW_4K_MODE,
    MOCK_INTERVIEW_4K_OPTION,
    generate_mock_interview_4k_timeline,
)
from core.tone_engine import (
    ensure_dual_dialogue_for_scene,
    get_tone_directive,
    get_tone_profile,
    is_dual_tone,
)
from core.mood_voice_engine import assign_mood_arc

STUDIO_V2_MODE_OPTIONS = [
    ("classic_nanopro", "🧠 Classic NanoPro Studio (All 1,221 Engines + 24 Specialist Modes — Untouched)"),
    ("v2_auto", "⚡ Studio V2 Auto-Director (Smart Picks: Vector / Isometric / V3 IDE / V4 Whiteboard / V5 Data Center)"),
    ("v2_vector_storyboard", "📐 Studio V2 — Clean Vector Storyboard (GyanaHut Style · Progressive SVG + Paired Analogy)"),
    ("v2_spatial_isometric", "🌐 Studio V2 — Spatial Isometric World (@thetechypenguin Style · 2.5D Map + Camera Fly + Top HUD)"),
    ("v3_live_ide", "🖥️ Studio V3 — Live IDE & SQL/Python Simulator (Code Highlight · Click Ripple · Callout · Live Output Drawer)"),
    ("v4_blueprint_whiteboard", "✏️ Studio V4 — Blueprint Whiteboard Studio (25 Pillars · 1,040 Archetypes · Live Pen · Icons · Marker SFX)"),
    ("v5_datacenter_park", "🏢 Studio V5 — Enterprise Data Center & IT Park (Campus → Dept → Engineer Fly-In)"),
    ("v6_agent_loop", "🔄 Studio V6 — LLM vs AI Agent Loop (Failure → Reflection → Recovery · Live Memory & Cost Meter)"),
    ("v7_cost_room", "💰 Studio V7 — Agent Cost & Latency Control Room (Live Cost Meter · Token Stack · Call Ledger · Latency Waterfall)"),
    ("v8_batch_cycle", "🏦 Studio V8 — SOD·BOD·EOD Batch Cycle Control Room (BFSI · Batch Window Countdown · Dependency DAG · Critical Path · Reconciliation)"),
    ("v9_vibe_coding", "🚀 Studio V9 — Vibe Coding Step-by-Step Studio (Idea→Prompt→Cursor/Claude→Blueprint→Ship · Camera Zoom-In/Out · Scene Transitions · Motion & Particles)"),
    ("v10_mega_world_pro", "🚀 Studio V10 — Mega Tech World Pro (8-District 2.5D Enterprise World · In-Place Cutaway · Unified Camera Rig · Ambient Traffic, Fiber & Data Pipelines)"),
    ("v11_security_supplychain", "🛡️ Studio V11 — Supply-Chain & Cyber Incident World (5-Zone 2.5D Infra · Token Theft → SOC Containment → Data Audit · In-Place Consoles · Threat Radar)"),
    ("v12_radial_canvas", "🕸️ Studio V12 — Radial Agent & Pipeline Canvas (Central Hub · Dashed Orbital Rings · 6 Numbered Nodes 01–06 · Floating Mini-Cards · Word-Highlighted Captions)"),
    ("v17_sql_groupby_xray", "🧬 Studio V17 — SQL GROUP BY & NULL X-Ray Arena (9:16 Vertical · Bucket Grouping + COUNT(*) vs COUNT(col) Race)"),
    ("v18_sql_xray_hub", "🧬 Studio V18 — SQL X-Ray Hub (9:16 Vertical · JOIN Trap + Window Ranks + Index Seek — 3-in-1 SQL Deep Dive)"),
    ("v19_sql_cte_subquery", "🧬 Studio V19 — SQL CTE vs SUBQUERY X-Ray Hub (9:16 Vertical · WITH Clause Power vs Nested Query Trap)"),
    ("v29_sql_interview_pack", "🗄️ Studio SQL Interview Pack — Theory + Live Query Editor (Auto-detects 15 SQL Topics)"),
    ("v30_topic_ai_lab", "🧪 Studio V30 — AI Topic Lab (Zero-Hardcode · Any Topic/Scenario · Full FX: Camera Zoom, Live Code Lab, Alerts, Quiz, Cheat-Sheet)"),
    ("v31_cyber_hologram", "🌌 Studio V31 — 2.5D Cyber Hologram Director (1,040 Archetypes · 25 Pillars · Brand/ETL/SAP/ER/IDE)"),
    ("v32_official_console", "🌐 Studio V32 — Official Console & UI Walkthrough (AWS · Snowflake · Airflow · Oracle · Antigravity)"),
    *CINEMA_2026_MODE_OPTIONS,
    SQL_POSTER_4K_OPTION,
    PYTHON_POSTER_4K_OPTION,
    MOCK_INTERVIEW_4K_OPTION,
]


def is_studio_v2_mode(mode_key: str) -> bool:
    mk = str(mode_key or "").strip()
    return mk in (
        "v2_auto",
        "v2_vector_storyboard",
        "v2_spatial_isometric",
        "v3_live_ide",
        "v4_blueprint_whiteboard",
        "v5_datacenter_park",
        "v6_agent_loop",
        "v7_cost_room",
        "v8_batch_cycle",
        "v9_vibe_coding",
        "v10_mega_world_pro",
        "v11_security_supplychain",
        "v12_radial_canvas",
        "v29_sql_interview_pack",
        "v30_topic_ai_lab",
        "v31_cyber_hologram",
        "v32_official_console",
        "v5_live_ide",
        "v7_blueprint_whiteboard",
    ) or mk in STUDIO_PRO_KEYS or mk in CINEMA_2026_MODES or mk in (SQL_POSTER_4K_MODE, PYTHON_POSTER_4K_MODE, MOCK_INTERVIEW_4K_MODE)


def resolve_v2_sub_engine(topic: str, mode_key: str, duration_mode: str = "auto") -> str:
    """Routes `v2_auto` cleanly between `vector_storyboard`, `spatial_isometric`, `live_ide`, `blueprint_whiteboard`, `datacenter_park`, and Studio V17–V28."""
    mk = str(mode_key or "v2_auto").strip()
    if mk in STUDIO_PRO_KEYS:
        return mk
    if mk == "v2_vector_storyboard":
        return "vector_storyboard"
    if mk == "v2_spatial_isometric":
        return "spatial_isometric"
    if mk in ("v3_live_ide", "v5_live_ide"):
        return "live_ide"
    if mk in ("v4_blueprint_whiteboard", "v7_blueprint_whiteboard"):
        return "blueprint_whiteboard"
    if mk == "v5_datacenter_park":
        return "datacenter_park"
    if mk == "v6_agent_loop":
        return "agent_loop"
    if mk == "v7_cost_room":
        return "cost_room"
    if mk == "v8_batch_cycle":
        return "batch_cycle"
    if mk == "v9_vibe_coding":
        return "vibe_coding"
    if mk == "v10_mega_world_pro":
        return "mega_world_pro"
    if mk == "v11_security_supplychain":
        return "security_supplychain"
    if mk == "v12_radial_canvas":
        return "radial_canvas"
    if mk == "v29_sql_interview_pack":
        return "sql_interview_pack"
    if mk == "v30_topic_ai_lab":
        return "topic_ai_lab"
    if mk == "v31_cyber_hologram":
        return "cyber_hologram"
    if mk == "v32_official_console":
        return "official_console"
    if mk in CINEMA_2026_MODES:
        return mk
    if mk in (SQL_POSTER_4K_MODE, PYTHON_POSTER_4K_MODE, MOCK_INTERVIEW_4K_MODE):
        return mk

    low = f" {str(topic or '').lower()} "
    radial_kw = (
        "radial", "radial canvas", "radial pipeline", "6 step", "6-step", "six step",
        "orbital", "hub and spoke", "hub & spoke", "numbered steps", "agent pipeline",
        "pipeline canvas", "automation pipeline", "6 agents", "agent workflow",
        "agentic workflow", "step by step pipeline", "6 node", "radial agent",
    )
    if any(k in low for k in radial_kw):
        return "radial_canvas"
    sec_kw = (
        "github breach", "token theft", "supply chain", "supply-chain", "cyber incident",
        "soc", "devsecops", "zero trust", "zero-trust", "signing key", "key rotation",
        "token rotation", "stolen token", "ghp_", "infosec", "security incident",
        "attacker", "api rate spike", "project granite", "code fortress", "data vault",
        "unauthorized repo", "ai-assisted scan",
    )
    if any(k in low for k in sec_kw):
        return "security_supplychain"

    mega_kw = (
        "mega tech world", "mega world", "tech world", "enterprise world", "2.5d world",
        "isometric world", "city simulation", "digital twin", "smart city", "tech city",
        "data pipeline world", "enterprise architecture world", "mega architecture",
    )
    if any(k in low for k in mega_kw):
        return "mega_world_pro"

    vibe_kw = (
        "vibe coding", "vibe code", "vibe-code", "vibecoding", "cursor", "cursorrules",
        "claude code", "claude.md", "ai se app", "prompt se app", "coding with ai",
        "vibe coder", "prompt to app", "ai app builder",
    )
    if any(k in low for k in vibe_kw):
        return "vibe_coding"

    dc_kw = (
        "data center", "datacenter", "it park", "port opening", "url whitelist",
        "group policy", "gpo", "active directory", "mcs", "managed cloud",
        "is team", "infra team", "audit team", "it news", "ai hack",
    )
    if any(k in low for k in dc_kw):
        return "datacenter_park"

    low = f" {str(topic or '').lower()} "
    ide_kw = (
        "sql", "select ", "join", "dense_rank", "window function", "cte", "query", "n+1",
        "orm", "python", "asyncio", "gil", "pandas", "dataframe", "pytorch", "code",
        "debug", "ide", "traceback", "exception", "decorator", "generator", "index scan",
    )
    if any(k in low for k in ide_kw):
        return "live_ide"

    wb_kw = (
        "whiteboard", "excalidraw", "bytebytego", "rate limit", "consistent hash",
        "cap theorem", "url shortener", "webhook", "oauth", "jwt", "circuit breaker",
        "pub/sub", "fanout", "system design",
    )
    if any(k in low for k in wb_kw):
        return "blueprint_whiteboard"

    agent_kw = (
        "ai agent", "llm agent", "autonomous", "agent loop", "agentic", "react pattern",
        "reasoning loop", "self-correct", "self-correcting", "reflection", "tool calling",
        "tool-call", "function calling", "multi-step reasoning", "chain of thought",
        "llm vs agent", "simple llm", "agent kaise", "agent kya",
    )
    if any(k in low for k in agent_kw):
        return "agent_loop"

    batch_kw = (
        "sod", "bod", "eod", "batch window", "batch cycle", "batch processing",
        "business date", "business-date", "day close", "day-close", "control-m",
        "controlm", "autosys", "nightly batch", "overnight batch", "batch job",
        "batch jobs", "dependency dag", "critical path", "reconciliation",
    )
    if any(k in low for k in batch_kw):
        return "batch_cycle"

    iso_kw = (
        "blue-green", "blue green", "canary", "deployment", "devops", "ci/cd", "cicd",
        "kubernetes", "k8s", "docker", "kafka", "flink", "spark", "snowflake", "lakehouse",
        "load balancer", "microservice", "architecture", "pipeline", "etl", "cdc", "debezium",
        "redis", "cache", "sharding", "replication", "failover", "disaster recovery", "rag",
        "agent", "aws", "azure", "gcp", "terraform", "distributed", "queue",
    )
    if any(k in low for k in iso_kw) or str(duration_mode).lower() == "deep_dive":
        return "spatial_isometric"

    cost_kw = (
        "token bloat", "token cost", "llm bill", "llm cost", "reduce cost",
        "cost reduce", "api bill", "cheap llm", "token kharch", "cost kaise",
    )
    if any(k in low for k in cost_kw):
        return "cost_room"
    return "vector_storyboard"


def _extract_json_block(text: str) -> Optional[Dict[str, Any]]:
    raw = str(text or "").strip()
    if not raw:
        return None
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw).strip()
    try:
        return json.loads(raw)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", raw)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
    return None


def _language_rule(voice: str, topic: str, tone: str = "") -> str:
    v = str(voice or "").lower()
    if "mr-in" in v or "marathi" in topic.lower():
        base = (
            "Narration Language: Natural conversational Marathi + English technical terms mixed naturally "
            "(spoken Devanagari Marathi like 'तुम्ही', 'मग', 'समजा', and keep English tech terms in Latin e.g. 'MCP', 'Load Balancer', 'CI/CD'). "
            "On-screen HUD titles/labels: crisp concise Roman Hinglish/Marathi OR Devanagari + English tech keywords (max 4-6 words per heading)."
        )
    elif "hi-in" in v or "|hinglish" in v or "|hi" in v or "hindi" in topic.lower() or "hinglish" in topic.lower():
        base = (
            "Narration Language: Natural conversational Hinglish (Devanagari Hindi grammar or crisp Roman Hinglish + English technical nouns cleanly spelled in Latin so Edge-TTS reads smoothly, e.g. 'interviewer', 'production', 'Blue-Green deployment', 'Redis'). "
            "On-screen HUD titles/labels: punchy short Hindi/Roman-Hinglish + English tech words (e.g. 'Build sirf ek baar.', 'हर बार अलग integration')."
        )
    else:
        base = (
            "Narration Language: Crisp conversational Creator English (punchy short sentences, high retention, zero fluff). "
            "On-screen HUD titles/labels: short 3-6 word impactful English headlines."
        )
    if str(tone or "").startswith("indian_boy_"):
        base += (
            f"\n{get_tone_directive(tone)}\n"
            "INDIAN HINDI STYLE MANDATE: Sound 100% like an authentic young Indian creator speaking Hindi/Hinglish (e.g. 'अरे रुको ज़रा...', 'सोचो...', 'सीधी सी बात है बॉस...'). "
            "Insert crisp `...` breath pauses before key architecture steps, keep EVERY line tight with zero extra filler words, and close the final CTA scene with a memorable classic finisher that touches the heart!"
        )
    if v.startswith("dual:") or is_dual_tone(tone):
        base += (
            "\nDUAL VOICE DIALOGUE MANDATE: The user selected a 2-speaker Female + Male Dual Voice Pair! "
            "For EVERY scene, include `\"dialogue\": [{\"speaker\": \"female\", \"text\": \"curious builder question/reaction\"}, {\"speaker\": \"male\", \"text\": \"mentor technical explanation\"}]` "
            "(2 to 3 crisp alternating turns, zero `Female:`/`Male:` prefixes inside text) AND set `\"narration\"` to their clean space-joined transcript."
        )
    return base


def _scene_count_guidance(duration_mode: str, sub_engine: str) -> str:
    dm = str(duration_mode or "auto").lower()
    if dm == "short":
        return "6 to 8 tight scenes (~35-50s total)"
    if dm == "standard":
        return "8 to 11 clear scenes (~55-85s total)"
    if dm == "deep_dive":
        return "11 to 16 comprehensive walkthrough scenes (~95-150s total)"
    if sub_engine == "spatial_isometric":
        return "9 to 14 scenes (covering Hook -> Live Baseline -> Build -> Provision -> Test -> Switch -> Edge Cases/State -> Rollback/Cost/DB -> Poll CTA, NO artificial time cap)"
    if sub_engine == "live_ide":
        return "7 to 10 punchy coding scenes (Hook Bug -> Naive Query/Loop -> Live Run Traceback/Slow Plan -> Exact Line Fix -> Fast Execution Output -> Benchmark Proof -> CTA)"
    if sub_engine == "blueprint_whiteboard":
        return "7 to 11 clear whiteboard scenes (Hook Dilemma -> Naive Sketch Flaw -> Core Blueprint Architecture -> Data Flow & Edge Case -> Trade-Off Sticky Summary -> CTA)"
    if sub_engine == "agent_loop":
        return "6 to 10 cognitive-loop scenes (Hook Split -> Simple LLM dead-end -> Agent Goal/Plan -> Tool Call Failure -> Reflection/Retry -> Loop #2 Recovery Verified -> Verdict -> Poll CTA)"
    if sub_engine == "cost_room":
        return "9 to 12 control-room scenes (Cost Hook -> Token Bloat Anatomy -> Call Ledger -> Anti-Pattern Scan -> Naive vs Optimized Compare -> Fix Cache -> Fix Summarize -> Fix Route/Early Exit -> Latency Waterfall -> Savings Verdict -> CTA)"
    if sub_engine == "batch_cycle":
        return "12 to 15 batch-cycle control-room scenes (Batch Window Hook -> SOD/BOD/EOD Clock Anatomy -> Business Date vs Calendar Date -> Dependency DAG Topology -> Critical Path -> Triggers & Recurring Schedules -> Data Lineage Gate -> SLA Window -> Failure Anatomy -> Recovery Playbook -> Reconciliation -> Orchestrator Compare -> Batch Waterfall Gantt -> Verdict/CTA)"
    if sub_engine == "vibe_coding":
        return "12 to 15 punchy vibe-coding scenes (Hook: prompt -> working app -> Prompt Flow PRD/Blueprint/Code -> Blueprint & PRD Gate -> Tool Stack -> Step-by-Step Timeline -> Git Checkpoint Tree -> Spaghetti Trap -> Context Files (.cursorrules/CLAUDE.md) -> Root-Cause Debug Compare -> Vibe vs Traditional -> Rules Checklist -> Before/After Refactor -> Verdict + CTA)"
    if sub_engine == "mega_world_pro":
        return "8 to 10 continuous 2.5D mega-world scenes (World Overview & Route -> In-Place Cutaway Arrival -> Deep IDE/Query Execution -> Source Ingestion & CDC/Batch Sync -> Cloud Processing & Storage -> Warehouse Modeling & SQL Grid -> DAG Orchestration & Dependency Flow -> In-Place Failure-to-Recovery Replay -> Multi-District Architecture Recap & Trade-Off -> Final Verdict & World Zoom-Out)"
    if sub_engine == "security_supplychain":
        return "8 continuous 2.5D cyber-world scenes (Hook & Perimeter Overview -> Token Theft Vector (Workstation Cutaway) -> Unauthorized Repo Access & AI-Assisted Scan -> Anomaly Detection & SOC Alert -> Project Granite Containment Lock (Revoke/Rotate/Pause) -> Supply-Chain Build Integrity Gate -> Customer Data Isolation Audit -> DevSecOps Takeaways & Zoom-Out Verdict)"
    if sub_engine == "radial_canvas":
        return "8 radial-canvas scenes (Intro Overview & 100% Automated pill -> Node 01 Discovery -> Node 02 Analysis -> Node 03 Generation -> Node 04 Editing -> Node 05 Approval -> Node 06 Auto-Publish -> Outro Pull-Back Summary & CTA)"
    return "8 to 11 crisp storyboard scenes (Interview Hook -> Misconception Meter -> Problem Scenario -> Spaghetti vs Clean Hub -> Paired Real-World Analogy -> Takeaway -> Follow CTA)"


def _sanitize_whiteboard_nodes(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Enforces clean spacing inside the 1000x1000 blueprint canvas so marker boxes never overlap."""
    import math
    clean = [dict(n) for n in (nodes or []) if isinstance(n, dict)]
    if not clean:
        return clean
    for idx_n, n in enumerate(clean):
        n["x"] = float(n.get("x", 240 + (idx_n % 3) * 260))
        n["y"] = float(n.get("y", 260 + (idx_n // 3) * 280))
        n["w"] = float(n.get("w", 230))
        n["h"] = float(n.get("h", 110))
    if len(clean) >= 2:
        min_dist = 255.0
        for _ in range(12):
            moved = False
            for i in range(len(clean)):
                for j in range(i + 1, len(clean)):
                    dx = clean[j]["x"] - clean[i]["x"]
                    dy = clean[j]["y"] - clean[i]["y"]
                    d = math.hypot(dx, dy)
                    if d < min_dist:
                        if d < 1e-3:
                            dx, dy, d = 1.0, 0.7, 1.22
                        push = (min_dist - d) * 0.55
                        ux, uy = dx / d, dy / d
                        clean[i]["x"] = max(145.0, min(855.0, clean[i]["x"] - ux * push))
                        clean[i]["y"] = max(145.0, min(855.0, clean[i]["y"] - uy * push))
                        clean[j]["x"] = max(145.0, min(855.0, clean[j]["x"] + ux * push))
                        clean[j]["y"] = max(145.0, min(855.0, clean[j]["y"] + uy * push))
                        moved = True
            if not moved:
                break
    for n in clean:
        n["x"] = round(max(135.0, min(865.0, n["x"])))
        n["y"] = round(max(135.0, min(865.0, n["y"])))
    return clean


def _sanitize_isometric_world_spec(world_spec: Dict[str, Any]) -> Dict[str, Any]:
    """Enforces minimum spatial separation (>= 310 iso units) between nodes so 3D shapes & labels never collide."""
    import math
    ws = dict(world_spec or {})
    nodes = [dict(n) for n in (ws.get("nodes") or []) if isinstance(n, dict)]
    if len(nodes) >= 2:
        for idx_n, n in enumerate(nodes):
            n["x"] = float(n.get("x", 240 + (idx_n % 3) * 330))
            n["y"] = float(n.get("y", 280 + (idx_n // 3) * 330))
        min_dist = 315.0
        for _ in range(14):
            moved = False
            for i in range(len(nodes)):
                for j in range(i + 1, len(nodes)):
                    dx = nodes[j]["x"] - nodes[i]["x"]
                    dy = nodes[j]["y"] - nodes[i]["y"]
                    d = math.hypot(dx, dy)
                    if d < min_dist:
                        if d < 1e-3:
                            dx, dy, d = 1.0, 0.7, 1.22
                        push = (min_dist - d) * 0.55
                        ux, uy = dx / d, dy / d
                        nodes[i]["x"] = max(160.0, min(1320.0, nodes[i]["x"] - ux * push))
                        nodes[i]["y"] = max(180.0, min(1320.0, nodes[i]["y"] - uy * push))
                        nodes[j]["x"] = max(160.0, min(1320.0, nodes[j]["x"] + ux * push))
                        nodes[j]["y"] = max(180.0, min(1320.0, nodes[j]["y"] + uy * push))
                        moved = True
            if not moved:
                break
        for n in nodes:
            n["x"] = round(n["x"])
            n["y"] = round(n["y"])
    ws["nodes"] = nodes
    return ws


_V3_DEFAULT_SQL_SEED = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, email TEXT, tier TEXT);
INSERT INTO users VALUES
  (104, 'Aarav', 'aarav@data.ai', 'PRO'),
  (219, 'Diya', 'diya@data.ai', 'PRO'),
  (308, 'Kabir', 'kabir@data.ai', 'FREE');
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, user_id INTEGER, email TEXT, total REAL, status TEXT, created_at TEXT);
INSERT INTO orders VALUES
  (1, 104, 'aarav@data.ai', 940, 'PAID', '2026-02-10'),
  (2, 219, 'diya@data.ai', 780, 'PAID', '2026-02-14'),
  (3, 308, 'kabir@data.ai', 620, 'PENDING', '2026-03-01');
CREATE TABLE IF NOT EXISTS employees (id INTEGER PRIMARY KEY, name TEXT, dept TEXT, salary INTEGER);
INSERT INTO employees VALUES
  (1, 'Riya', 'Data', 145000),
  (2, 'Arjun', 'Data', 130000),
  (3, 'Meera', 'ML', 155000),
  (4, 'Vikram', 'ML', 155000),
  (5, 'Neha', 'Platform', 122000);
CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL, stock INTEGER);
INSERT INTO products VALUES
  (1, 'GPU Node', 'Infra', 1200, 14),
  (2, 'SSD NVMe', 'Storage', 320, 45),
  (3, 'Cache Tier', 'Infra', 480, 22);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, user_id INTEGER, event_type TEXT, latency_ms INTEGER, created_at TEXT);
INSERT INTO events VALUES
  (1, 104, 'checkout', 42, '2026-03-01'),
  (2, 219, 'search', 18, '2026-03-02'),
  (3, 308, 'checkout', 95, '2026-03-03');
"""

_V3_FORBIDDEN_AST_CALLS = {"eval", "exec", "compile", "open", "input", "breakpoint"}
_V3_ALLOWED_PY_IMPORTS = {"math", "collections", "itertools", "functools", "time", "json", "re", "statistics", "heapq", "typing", "dataclasses"}
_V3_FORBIDDEN_IMPORTS = {"os", "sys", "subprocess", "socket", "shutil", "pathlib", "http", "urllib", "requests", "ctypes"}


def _is_safe_python_ast(code: str) -> bool:
    """Validates snippet AST so sandbox runs only pure-Python + allowed safe stdlib modules."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top_mod = str(alias.name).split(".")[0]
                if top_mod in _V3_FORBIDDEN_IMPORTS or top_mod not in _V3_ALLOWED_PY_IMPORTS:
                    return False
        elif isinstance(node, ast.ImportFrom):
            top_mod = str(node.module or "").split(".")[0]
            if top_mod in _V3_FORBIDDEN_IMPORTS or top_mod not in _V3_ALLOWED_PY_IMPORTS:
                return False
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in _V3_FORBIDDEN_AST_CALLS or node.func.id == "__import__":
                return False
        elif isinstance(node, ast.Attribute) and str(node.attr).startswith("__"):
            return False
    return True


def _translate_sql_to_sqlite(sql_text: str) -> str:
    """Normalizes common Postgres/Snowflake/MySQL idioms cleanly for in-memory SQLite execution."""
    out = str(sql_text or "")
    out = re.sub(r"\bILIKE\b", "LIKE", out, flags=re.I)
    out = re.sub(r"\b(?:BIG)?SERIAL\b", "INTEGER", out, flags=re.I)
    out = re.sub(r"\bVARCHAR\s*\(\d+\)", "TEXT", out, flags=re.I)
    out = re.sub(r"\bBOOLEAN\b", "INTEGER", out, flags=re.I)
    out = re.sub(r"::\s*(?:int|integer|bigint|float|numeric|text|varchar|date)\b", "", out, flags=re.I)
    out = re.sub(r"\b(?:NOW|GETDATE)\s*\(\)", "'2026-03-15 12:00:00'", out, flags=re.I)
    out = re.sub(r"\bCURRENT_DATE\b", "'2026-03-15'", out, flags=re.I)
    out = re.sub(r"\bTRUE\b", "1", out, flags=re.I)
    out = re.sub(r"\bFALSE\b", "0", out, flags=re.I)
    return out


def _execute_v3_sandbox(vd: Dict[str, Any], role: str) -> None:
    """Runs real SQLite / AST-safe Python execution on Studio V3 scenes to verify outputs."""
    lang = str(vd.get("language") or "python").lower()
    code_lines = [str(x) for x in (vd.get("code_lines") or [])]
    drawer = dict(vd.get("output_drawer") or {})
    code_str = "\n".join(code_lines).strip()
    if not code_str:
        return

    if lang == "sql":
        setup_sql = vd.get("setup_sql")
        if isinstance(setup_sql, list):
            setup_sql = "\n".join(str(s) for s in setup_sql)
        setup_sql = _translate_sql_to_sqlite(str(setup_sql or "").strip())
        if not setup_sql:
            setup_sql = _V3_DEFAULT_SQL_SEED
        else:
            setup_sql = _V3_DEFAULT_SQL_SEED + "\n" + setup_sql
        if drawer.get("mode") == "terminal" and role in ("hook", "misconception", "problem") and not vd.get("force_sandbox_sql"):
            return
        try:
            conn = sqlite3.connect(":memory:")
            conn.executescript(setup_sql)
            cleaned_lines = [
                ln for ln in code_lines
                if not re.match(r"^\s*(SET|ANALYZE|EXPLAIN|CREATE\s+INDEX\s+CONCURRENTLY)\b", ln.strip(), re.I)
            ]
            query_sql = _translate_sql_to_sqlite("\n".join(cleaned_lines).strip())
            if not re.search(r"\b(SELECT|WITH)\b", query_sql, re.I):
                conn.close()
                return
            t0 = time.perf_counter()
            cur = conn.execute(query_sql)
            rows = cur.fetchall()
            dt_ms = max(0.15, (time.perf_counter() - t0) * 1000.0)
            if cur.description:
                headers = [str(d[0]) for d in cur.description][:6]
                fmt_rows: List[List[str]] = []
                for row in rows[:12]:
                    fmt_row: List[str] = []
                    for val in row[:len(headers)]:
                        if isinstance(val, float):
                            fmt_row.append(f"{val:,.2f}".rstrip("0").rstrip("."))
                        elif val is None:
                            fmt_row.append("NULL")
                        else:
                            fmt_row.append(str(val)[:28])
                    fmt_rows.append(fmt_row)
                drawer["mode"] = "sql_table"
                drawer.setdefault("title", "SQLITE SANDBOX RESULT")
                drawer["metric"] = f"{len(rows)} row{'s' if len(rows) != 1 else ''} · {dt_ms:.2f}ms ✓"
                drawer["metric_color"] = drawer.get("metric_color") or "emerald"
                drawer["table"] = {"headers": headers, "rows": fmt_rows}
                vd["output_drawer"] = drawer
                vd["_sandbox_verified"] = True
            conn.close()
        except Exception as exc:
            if role in ("hook", "misconception", "problem") and not drawer.get("lines"):
                drawer["mode"] = "terminal"
                drawer["title"] = "SQL ENGINE ERROR"
                drawer["metric"] = "Execution Error ✗"
                drawer["metric_color"] = "rose"
                drawer["lines"] = [f"$ sqlite3 query.sql", f"✗ {type(exc).__name__}: {str(exc)[:58]}"]
                vd["output_drawer"] = drawer
        return

    if lang == "python":
        setup_py = vd.get("setup_py")
        if isinstance(setup_py, list):
            setup_py = "\n".join(str(s) for s in setup_py)
        full_src = (str(setup_py or "").strip() + "\n" + code_str).strip()
        if not full_src or not _is_safe_python_ast(full_src):
            return

        def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
            top = str(name).split(".")[0]
            if top not in _V3_ALLOWED_PY_IMPORTS:
                raise ImportError(f"Blocked sandbox import: {top}")
            return __import__(name, globals, locals, fromlist, level)

        safe_builtins = {
            "__import__": _safe_import,
            "abs": abs, "all": all, "any": any, "bool": bool, "chr": chr, "dict": dict,
            "divmod": divmod, "enumerate": enumerate, "filter": filter, "float": float,
            "format": format, "int": int, "isinstance": isinstance, "iter": iter,
            "len": len, "list": list, "map": map, "max": max, "min": min, "next": next,
            "ord": ord, "pow": pow, "print": print, "range": range, "reversed": reversed,
            "round": round, "set": set, "sorted": sorted, "str": str, "sum": sum,
            "tuple": tuple, "type": type, "zip": zip,
            "Exception": Exception, "ValueError": ValueError, "TypeError": TypeError,
            "KeyError": KeyError, "AssertionError": AssertionError, "StopIteration": StopIteration,
            "ZeroDivisionError": ZeroDivisionError,
        }
        ns: Dict[str, Any] = {"__builtins__": safe_builtins}
        buf = io.StringIO()
        try:
            t0 = time.perf_counter()
            with contextlib.redirect_stdout(buf):
                exec(compile(full_src, "<studio_v3_sandbox>", "exec"), ns, ns)
            dt_ms = max(0.10, (time.perf_counter() - t0) * 1000.0)
            out_lines = [ln.strip() for ln in buf.getvalue().splitlines() if ln.strip()]
            if out_lines and drawer.get("mode", "terminal") == "terminal":
                fname = str(vd.get("file_name") or "script.py")
                drawer["lines"] = [f"$ python {fname}"] + [f"✓ {ln}" if not ln.startswith(("✓", "✗", "→", "$")) else ln for ln in out_lines[:10]]
                if "✓" not in str(drawer.get("metric") or ""):
                    drawer["metric"] = f"exit 0 · {dt_ms:.1f}ms ✓"
                vd["output_drawer"] = drawer
                vd["_sandbox_verified"] = True
        except Exception as exc:
            if role in ("hook", "misconception", "problem") and not drawer.get("lines"):
                fname = str(vd.get("file_name") or "script.py")
                drawer["mode"] = "terminal"
                drawer["title"] = "PYTHON RUNTIME TRACE"
                drawer["metric"] = f"{type(exc).__name__} ✗"
                drawer["metric_color"] = "rose"
                drawer["lines"] = [f"$ python {fname}", f"✗ {type(exc).__name__}: {str(exc)[:56]}"]
                vd["output_drawer"] = drawer


def _ensure_v3_theory_fields(vd: Dict[str, Any], role: str, nar: str, short_top: str) -> None:
    """Guarantees every Studio V3 IDE scene pairs live code with crisp Theory + Rule bullets."""
    lang = str(vd.get("language") or "python").upper()
    callout = dict(vd.get("callout") or {})
    t_title = str(vd.get("theory_title") or "").strip()
    t_pts = [str(p).strip() for p in (vd.get("theory_points") or []) if str(p).strip()][:2]
    if not t_title:
        t_title = {
            "hook": f"{lang} Bottleneck in {short_top}",
            "misconception": f"How {lang} Evaluates This Under the Hood",
            "problem": f"Why {short_top} Breaks at Scale",
            "solution": f"Optimal {lang} Pattern & Execution Flow",
            "edge_case": "Production Guardrails & Edge Cases",
            "proof": "Verified Complexity & Latency Gain",
            "cta": f"Core {lang} Rule for {short_top}",
        }.get(role, f"{short_top} — {lang} Mechanism")[:64]
    if not t_pts:
        c_txt = str(callout.get("text") or "").strip()
        first_pt = c_txt if c_txt else f"Inspects line-by-line {lang} execution behavior on live sample data."
        second_pt = {
            "hook": "Hidden anti-pattern multiplies CPU/I-O work as data scales.",
            "misconception": "Syntax write order often differs from engine execution order.",
            "problem": "Full scan or redundant calls block throughput under concurrency.",
            "solution": "Single-pass indexing or batched evaluation cuts overhead dramatically.",
            "edge_case": "Chunking + safe bounds protect memory & lock pools in production.",
            "proof": "Verified directly inside sandbox execution against benchmark inputs.",
            "cta": "Apply this rule consistently in code reviews & system design.",
        }.get(role, (nar[:88] if nar else "Matches real production runtime behavior."))
        t_pts = [first_pt[:90], second_pt[:90]]
    vd["theory_title"] = t_title[:72]
    vd["theory_points"] = t_pts[:2]


def _normalize_v2_scenes(
    scenes: List[Dict[str, Any]],
    tone: str,
    watermark: str,
    sub_engine: str,
    topic: str = "",
) -> List[Dict[str, Any]]:
    norm: List[Dict[str, Any]] = []
    valid_roles = {"hook", "misconception", "scenario", "problem", "solution", "analogy", "proof", "edge_case", "tradeoff", "cta"}
    short_top = " ".join(str(topic or "this architecture").strip().split()[:6])
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        nar = str(sc.get("narration") or "").strip()
        if not nar:
            continue
        role = str(sc.get("role") or ("hook" if i == 0 else ("cta" if i == len(scenes) - 1 else "solution"))).lower().strip()
        if role not in valid_roles:
            role = "solution"
        sc_tone = str(sc.get("scene_tone") or get_tone_profile(tone, role=role, idx=i).get("key") or "warm_mentor_hi")
        vd = dict(sc.get("visual_data") or {})
        vd["watermark"] = watermark

        if sub_engine == "spatial_isometric":
            sm = str(vd.get("scene_mode") or "world_cam").strip()
            if sm == "hook_chat":
                vd.setdefault("chat_channel", "meet · architecture-interview")
                vd.setdefault("question_sender", "INTERVIEWER")
                if not str(vd.get("question_text") or "").strip():
                    vd["question_text"] = f'"{nar[:130]}"'
                if not str(vd.get("bad_answer") or "").strip():
                    vd["bad_answer"] = f'"Manual cron scripts se {short_top} dump kar denge..."'
                vd.setdefault("stamp", "REJECTED ✗")
            elif sm == "split_compare":
                if not isinstance(vd.get("left_card"), dict) or not vd["left_card"].get("title"):
                    vd["left_card"] = {"title": "MANUAL BATCH", "sub": "Cron & Downtime", "color": "rose"}
                if not isinstance(vd.get("right_card"), dict) or not vd["right_card"].get("title"):
                    vd["right_card"] = {"title": "AUTO CDC FLOW", "sub": "Zero Data Loss", "color": "emerald"}
            elif sm == "cta_poll":
                vd.setdefault("option_a", "⚡ Automated CDC")
                vd.setdefault("option_b", "🕰️ Nightly Cron")
                vd.setdefault("footer_note", "Save & follow for production architectures!")
            else:
                if not str(vd.get("card_title") or "").strip():
                    vd["card_title"] = str(vd.get("hud_pill") or role.upper())
        elif sub_engine == "live_ide":
            lang = str(vd.get("language") or ("sql" if "sql" in topic.lower() else "python")).lower()
            vd["language"] = lang if lang in ("python", "sql", "bash") else "python"
            vd.setdefault("file_name", "query.sql" if vd["language"] == "sql" else "app.py")
            if not isinstance(vd.get("code_lines"), list) or not vd["code_lines"]:
                vd["code_lines"] = [f"# {short_top}", "result = run_optimized()"]
            if not isinstance(vd.get("callout"), dict):
                vd["callout"] = {"title": "INSIGHT", "text": nar[:85], "line": 1, "color": "amber"}
            if not isinstance(vd.get("output_drawer"), dict):
                vd["output_drawer"] = {"mode": "terminal", "title": "LIVE OUTPUT", "metric": "OK", "lines": ["$ run", "✓ Done"]}
            _execute_v3_sandbox(vd, role)
            _ensure_v3_theory_fields(vd, role, nar, short_top)
        elif sub_engine == "blueprint_whiteboard":
            vd["diagram_nodes"] = _sanitize_whiteboard_nodes(list(vd.get("diagram_nodes") or []))
            if not vd["diagram_nodes"]:
                vd["diagram_nodes"] = [
                    {"id": "n1", "kind": "cloud", "icon": "network", "step": 1, "label": "Client", "sublabel": "Request", "x": 230, "y": 460, "color": "cyan"},
                    {"id": "n2", "kind": "cylinder", "icon": "sql", "step": 2, "label": short_top[:18], "sublabel": "Core Layer", "x": 760, "y": 460, "color": "emerald"},
                ]
                vd["diagram_edges"] = [{"from": "n1", "to": "n2", "label": "flow", "color": "amber"}]
            vd["diagram_edges"] = [e for e in (vd.get("diagram_edges") or []) if isinstance(e, dict)]
            # Preserve & clean optional top_board (code/formula blueprint card + highlighter + speech cloud)
            if isinstance(vd.get("top_board"), dict):
                tb = dict(vd["top_board"])
                tb["title"] = str(tb.get("title") or short_top).strip()[:52]
                tb["lines"] = [str(l).strip()[:64] for l in (tb.get("lines") or []) if str(l).strip()][:5]
                tb["highlights"] = [str(h).strip()[:24] for h in (tb.get("highlights") or []) if str(h).strip()][:6]
                if tb.get("cloud_note"):
                    tb["cloud_note"] = str(tb["cloud_note"]).strip()[:48]
                vd["top_board"] = tb
            raw_st = vd.get("sticky_notes")
            clean_st: List[Dict[str, Any]] = []
            if isinstance(raw_st, dict):
                raw_st = [raw_st]
            if isinstance(raw_st, list):
                for item in raw_st:
                    if isinstance(item, dict) and (item.get("text") or item.get("title")):
                        clean_st.append(item)
                    elif isinstance(item, str) and item.strip():
                        clean_st.append({"title": "KEY INSIGHT", "text": item.strip()[:72], "color": "amber"})
            elif isinstance(raw_st, str) and raw_st.strip():
                clean_st.append({"title": "KEY INSIGHT", "text": raw_st.strip()[:72], "color": "amber"})
            vd["sticky_notes"] = clean_st
            vd["blueprint_zones"] = []
            # Ensure authentic V4 whiteboard SFX cues when AI didn't pin one
            if not str(sc.get("sfx_cue") or "").strip():
                vd["_v4_sfx_hint"] = (
                    "punch_impact" if role == "hook"
                    else ("success_chime" if role == "cta" else ("sticky_pop" if clean_st and i % 2 == 1 else "marker_scribble"))
                )
        elif sub_engine == "agent_loop":
            sm = str(vd.get("scene_mode") or "agent_loop").strip()
            if sm not in ("split_intro", "llm_only", "agent_loop", "verdict", "cta"):
                sm = "agent_loop"
            vd["scene_mode"] = sm
            if not str(vd.get("caption") or "").strip():
                vd["caption"] = nar[:120]
            if sm == "split_intro" and not str(vd.get("question") or "").strip():
                vd["question"] = f"Simple LLM vs AI Agent — {short_top} मध्ये फरक काय?"
            if not isinstance(vd.get("left_lane"), dict):
                vd["left_lane"] = {}
            if not isinstance(vd.get("right_lane"), dict):
                vd["right_lane"] = {}
            if sm == "cta":
                if not isinstance(vd.get("cta"), dict):
                    vd["cta"] = {}
                vd["cta"].setdefault("label_b", "STEP #1")
                vd["cta"].setdefault("label_a", "STEP #2")
                vd["cta"].setdefault("option_b", "➡️ Simple LLM")
                vd["cta"].setdefault("option_a", "🔄 Autonomous Agent")
                vd["cta"].setdefault("footer_note", "Save this for your next system design!")
        elif sub_engine == "cost_room":
            sm = str(vd.get("scene_mode") or "cost_hook").strip()
            if sm not in (
                "cost_hook", "token_bloat_anatomy", "call_bloat_ledger", "anti_pattern_scan",
                "cost_compare", "fix_caching", "fix_summarize", "fix_route_earlyexit",
                "latency_waterfall", "verdict_savings", "cta",
            ):
                sm = "cost_hook"
            vd["scene_mode"] = sm
            if not str(vd.get("caption") or "").strip():
                vd["caption"] = nar[:120]
            if sm == "cost_hook" and not str(vd.get("question") or "").strip():
                vd["question"] = f"AI Agent cost इतना ज़्यादा क्यों? — {short_top} का bill कैसे कम करें?"
            if sm == "cta":
                if not isinstance(vd.get("cta"), dict):
                    vd["cta"] = {}
                vd["cta"].setdefault("label_b", "BEFORE")
                vd["cta"].setdefault("label_a", "AFTER")
                vd["cta"].setdefault("option_b", "❌ Naive Agent")
                vd["cta"].setdefault("option_a", "✅ Optimized Agent")
                vd["cta"].setdefault("footer_note", "Save this before your next LLM bill!")
        elif sub_engine == "batch_cycle":
            sm = str(vd.get("scene_mode") or "cycle_hook").strip()
            if sm not in (
                "cycle_hook", "clock_anatomy", "business_date", "dag_topology", "critical_path",
                "triggers", "dependency_gate", "sla_window", "failure_anatomy", "recovery_playbook",
                "reconciliation", "orchestrator_compare", "batch_waterfall", "verdict_cta", "cta",
            ):
                sm = "cycle_hook"
            vd["scene_mode"] = sm
            if not str(vd.get("caption") or "").strip():
                vd["caption"] = nar[:120]
            if sm == "cycle_hook" and not str(vd.get("question") or "").strip():
                vd["question"] = f"Nightly batch itna bada kyun? — {short_top} ka SOD/BOD/EOD kaise chalta hai?"
            if sm in ("verdict_cta", "cta"):
                if not isinstance(vd.get("cta"), dict):
                    vd["cta"] = {}
                vd["cta"].setdefault("label_b", "BEFORE")
                vd["cta"].setdefault("label_a", "AFTER")
                vd["cta"].setdefault("option_b", "❌ Legacy Cron")
                vd["cta"].setdefault("option_a", "✅ Optimized DAG")
                vd["cta"].setdefault("footer_note", "Save this before your next nightly batch!")
        elif sub_engine == "vibe_coding":
            sm = str(vd.get("scene_mode") or "hero_hook").strip()
            if sm not in (
                "hero_hook", "prompt_flow", "blueprint_prd", "tool_stack", "step_timeline",
                "checkpoint_tree", "spaghetti_trap", "context_files", "debug_compare",
                "vibe_vs_traditional", "rules_checklist", "before_after", "verdict_cta",
            ):
                sm = "hero_hook"
            vd["scene_mode"] = sm
            if not str(vd.get("caption") or "").strip():
                vd["caption"] = nar[:120]
            if sm == "hero_hook" and not str(vd.get("question") or "").strip():
                vd["question"] = f"Vibe coding kya hai? — {short_top} sirf prompt se app ban jaati hai?"
            if sm == "verdict_cta":
                if not isinstance(vd.get("cta"), dict):
                    vd["cta"] = {}
                vd["cta"].setdefault("label_b", "TRAP")
                vd["cta"].setdefault("label_a", "FLOW")
                vd["cta"].setdefault("option_b", "❌ Spaghetti")
                vd["cta"].setdefault("option_a", "✅ Vibe Coding")
                vd["cta"].setdefault("footer_note", "Save this before your next build!")
        elif sub_engine == "mega_world_pro":
            sm = str(vd.get("scene_mode") or "world_overview").strip()
            if sm not in (
                "world_overview", "cutaway_arrival", "deep_ide", "source_ingest", "cloud_process",
                "warehouse_sql", "dag_orchestrate", "failure_replay", "arch_recap", "verdict_out",
            ):
                sm = "world_overview"
            vd["scene_mode"] = sm
            if not str(vd.get("caption") or "").strip():
                vd["caption"] = nar[:120]
            if sm == "world_overview" and not str(vd.get("question") or "").strip():
                vd["question"] = f"Ek hi 2.5D world me poori enterprise architecture — {short_top} end-to-end kaise chalti hai?"
            if sm == "verdict_out":
                if not isinstance(vd.get("cta"), dict):
                    vd["cta"] = {}
                vd["cta"].setdefault("label_b", "NAIVE")
                vd["cta"].setdefault("label_a", "OPTIMIZED")
                vd["cta"].setdefault("option_b", "❌ Single-node")
                vd["cta"].setdefault("option_a", "✅ Distributed World")
                vd["cta"].setdefault("footer_note", "Save this architecture before your next build!")
        elif sub_engine == "security_supplychain":
            sm = str(vd.get("scene_mode") or "perimeter_overview").strip()
            if sm not in (
                "perimeter_overview", "token_theft", "repo_scan", "soc_alert", "granite_lock",
                "build_gate", "data_audit", "devsecops_verdict",
            ):
                sm = "perimeter_overview"
            vd["scene_mode"] = sm
            if not str(vd.get("caption") or "").strip():
                vd["caption"] = nar[:120]
            if sm == "perimeter_overview" and not str(vd.get("question") or "").strip():
                vd["question"] = f"Ek hi 2.5D cyber world me breach se recovery tak — {short_top} SOC kaise contain karta hai?"
            if sm == "devsecops_verdict":
                if not isinstance(vd.get("cta"), dict):
                    vd["cta"] = {}
                vd["cta"].setdefault("label_b", "EXPOSED")
                vd["cta"].setdefault("label_a", "SECURED")
                vd["cta"].setdefault("option_b", "❌ Long-Lived PAT")
                vd["cta"].setdefault("option_a", "✅ Zero-Trust CI/CD")
                vd["cta"].setdefault("footer_note", "Save this before your next build!")
        elif sub_engine == "radial_canvas":
            sm = str(vd.get("scene_mode") or "radial_intro").strip()
            if sm not in (
                "radial_intro", "node_discover", "node_analyze", "node_generate",
                "node_edit", "node_approve", "node_publish", "radial_outro",
            ):
                sm = "radial_intro"
            vd["scene_mode"] = sm
            if not str(vd.get("caption") or "").strip():
                vd["caption"] = nar[:120]
            if sm == "radial_intro" and not str(vd.get("question") or "").strip():
                vd["question"] = f"Ek hi radial canvas me 6-step automated pipeline — {short_top} kaise end-to-end chalti hai?"
            if sm == "radial_outro":
                if not isinstance(vd.get("cta"), dict):
                    vd["cta"] = {}
                vd["cta"].setdefault("label_b", "MANUAL")
                vd["cta"].setdefault("label_a", "AUTOPILOT")
                vd["cta"].setdefault("option_b", "❌ Manual Grind")
                vd["cta"].setdefault("option_a", "✅ Fully Automated")
                vd["cta"].setdefault("footer_note", "Save this pipeline before your next build!")

        _engine_labels = {
            "vector_storyboard": ("v2_vector_storyboard", "Studio V2 (Vector Storyboard)"),
            "spatial_isometric": ("v2_spatial_isometric", "Studio V2 (Spatial Isometric World)"),
            "live_ide": ("v3_live_ide", "Studio V3 (Live IDE & SQL/Python Simulator)"),
            "blueprint_whiteboard": ("v4_blueprint_whiteboard", "Studio V4 (Blueprint Whiteboard Studio)"),
            "agent_loop": ("v6_agent_loop", "Studio V6 (LLM vs AI Agent Loop)"),
            "cost_room": ("v7_cost_room", "Studio V7 (Agent Cost & Latency Control Room)"),
            "batch_cycle": ("v8_batch_cycle", "Studio V8 (SOD·BOD·EOD Batch Cycle Control Room)"),
            "vibe_coding": ("v9_vibe_coding", "Studio V9 (Vibe Coding Step-by-Step Studio)"),
            "mega_world_pro": ("v10_mega_world_pro", "Studio V10 (Mega Tech World Pro)"),
            "security_supplychain": ("v11_security_supplychain", "Studio V11 (Supply-Chain & Cyber Incident World)"),
            "radial_canvas": ("v12_radial_canvas", "Studio V12 (Radial Agent & Pipeline Canvas)"),
            "official_console": ("v32_official_console", "Studio V32 (Official Console Walkthrough)"),
        }
        v_type_out, r_eng_out = _engine_labels.get(sub_engine, (f"v2_{sub_engine}", f"Studio ({sub_engine})"))

        out_item = {
            "scene_id": i + 1,
            "role": role,
            "scene_tone": sc_tone,
            "sfx_cue": str(sc.get("sfx_cue") or vd.pop("_v4_sfx_hint", "") or ("punch_impact" if i == 0 else ("alert_ping" if "error" in role or "problem" in role else "pop_snap"))),
            "narration": nar,
            "visual_type": v_type_out,
            "routed_engine": r_eng_out,
            "art_style": "v2_midnight_navy",
            "backdrop": "v2_clean_canvas",
            "transition": "smooth_fade",
            "text_fx": "clean_hud",
            "visual_data": vd,
            "actions": [],
            "_disable_actions_overlay": True,
            "_disable_camera_actions": True,
        }
        if isinstance(sc.get("dialogue"), list) and sc.get("dialogue"):
            out_item["dialogue"] = sc["dialogue"]
        norm.append(out_item)
    return norm


# ---------------------------------------------------------------------------
# Offline / Fallback Deterministic High-Craft Blueprints (Never Fails)
# ---------------------------------------------------------------------------
def _v2_cta_btn(cta_style: str, cta_keyword: str) -> str:
    return f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "+ Follow करो"


def _v2_follow_cta_scene(watermark: str, cta_style: str, cta_keyword: str, pills: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "role": "cta",
        "sfx_cue": "success_chime",
        "narration": "ऐसे ही practical SQL और coding concepts के लिए चैनल को अभी follow करो और video save कर लो.",
        "visual_data": {
            "tag_pill": "FOLLOW",
            "headline_white": "practical SQL +",
            "headline_accent": "CODING concepts",
            "accent_color": "cyan",
            "widget_type": "follow_cta",
            "pills": pills or ["SQL", "Python", "Interview", "Practical"],
            "handle_title": watermark,
            "handle_sub": "Tech & Engineering, आसान भाषा में",
            "cta_button": _v2_cta_btn(cta_style, cta_keyword),
        },
    }


def _v2_vector_pack(topic: str, watermark: str, category: str, scenes: List[Dict[str, Any]], tone: str) -> Dict[str, Any]:
    return {
        "topic": topic,
        "v2_engine": "vector_storyboard",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or "NANOPRO TECH").lstrip("@").upper(),
        "category_tag": category,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "vector_storyboard"),
    }


def _fallback_vector_sql_execution_order(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Topic-accurate Clean Vector Storyboard: SQL written order vs engine execution order."""
    scenes = [
        {
            "role": "hook", "sfx_cue": "punch_impact",
            "narration": "अगर interviewer पूछे कि SQL query likhne ka order और engine chalane ka order एक ही है क्या, तो सोचकर जवाब देना.",
            "visual_data": {
                "tag_pill": "INTERVIEW QUESTION", "headline_white": "SQL likhte", "headline_accent": "ek order, चलता दूसरा",
                "accent_color": "amber", "widget_type": "chat_dialogue",
                "messages": [
                    {"sender": "HR", "text": "SELECT से शुरू करते हो — तो engine भी SELECT से चलाता है?", "color": "cyan", "delay_p": 0.08},
                    {"sender": "YOU", "text": "हाँ... जो लिखा है वही order होगा ना?", "color": "amber", "delay_p": 0.52},
                ],
            },
        },
        {
            "role": "misconception", "sfx_cue": "alert_ping",
            "narration": "यहीं सबसे बड़ा myth है — query जैसी लिखी जाती है, engine वैसे नहीं चलाता.",
            "visual_data": {
                "tag_pill": "BADA MYTH", "headline_white": "Likha order =", "headline_accent": "Chalne ka order ✗",
                "accent_color": "cyan", "widget_type": "meter_verdict",
                "highlight_eyebrow": "ASSUMPTION", "highlight_text": "Written order = Execution order",
                "dialogue_sender": "HR", "dialogue_text": '"ये तो बिलकुल अलग होता है..."',
                "bars": [
                    {"label": "Likha hua order", "pct": 100, "color": "rose", "right_label": "LIKHA"},
                    {"label": "Asli engine order", "pct": 0, "color": "emerald", "right_label": "CHALTA"},
                ],
                "stamp": "MYTH ✗",
            },
        },
        {
            "role": "solution", "sfx_cue": "success_chime",
            "narration": "Engine ka order हमेशा tables से शुरू होकर, rows और groups filter करके, सबसे आखिर में SELECT करता है.",
            "visual_data": {
                "tag_pill": "ASLI ENGINE ORDER", "headline_white": "Engine ka", "headline_accent": "step-by-step order",
                "accent_color": "cyan", "widget_type": "progressive_cards",
                "hero_icon": "server", "hero_label": "Query Engine",
                "cards": [
                    {"icon": "db", "text": "FROM + JOIN — pehle tables load"},
                    {"icon": "file", "text": "WHERE — individual rows filter"},
                    {"icon": "git", "text": "GROUP BY + HAVING — groups banao, filter"},
                    {"icon": "code", "text": "SELECT + ORDER BY + LIMIT — sabse aakhir"},
                ],
                "footer_pill": "FROM पहले · SELECT सबसे आखिर",
            },
        },
        {
            "role": "proof", "sfx_cue": "pop_snap",
            "narration": "यही सबसे तेज़ जवाब है — जो लिखते हैं और जो engine चलाता है, दोनों अलग order हैं.",
            "visual_data": {
                "tag_pill": "YAAD RAKHO", "headline_white": "लिखा vs", "headline_accent": "चलाया✗",
                "accent_color": "amber", "widget_type": "split_verdict",
                "left_col": {"title": "जो तुम लिखते हो", "body": "SELECT, FROM, WHERE, GROUP BY, HAVING", "status": "cross"},
                "right_col": {"title": "जो engine चलाता है", "body": "FROM, WHERE, GROUP BY, HAVING, SELECT, ORDER BY, LIMIT", "status": "check"},
                "equation_line": "Likha ≠ Chalaya", "footer_pill": "Interview me yahi poochte hain",
            },
        },
        _v2_follow_cta_scene(watermark, cta_style, cta_keyword, ["SQL", "Interview", "Execution Order", "Practical"]),
    ]
    return _v2_vector_pack(topic, watermark, "SQL · CORE", scenes, tone)


def _fallback_vector_sql_where_having(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Topic-accurate Clean Vector Storyboard: WHERE (rows) vs HAVING (groups)."""
    scenes = [
        {
            "role": "hook", "sfx_cue": "punch_impact",
            "narration": "WHERE और HAVING में क्या फर्क है — ये सवाल interview में सबसे ज़्यादा फँसाता है.",
            "visual_data": {
                "tag_pill": "INTERVIEW TRAP", "headline_white": "WHERE vs HAVING", "headline_accent": "farak kya hai?",
                "accent_color": "amber", "widget_type": "chat_dialogue",
                "messages": [
                    {"sender": "HR", "text": "WHERE और HAVING — दोनों filter ही करते हैं ना?", "color": "cyan", "delay_p": 0.08},
                    {"sender": "YOU", "text": "हाँ... कोई बड़ा farak तो नहीं?", "color": "amber", "delay_p": 0.52},
                ],
            },
        },
        {
            "role": "misconception", "sfx_cue": "alert_ping",
            "narration": "बड़ा myth — लगता है दोनों एक ही हैं, लेकिन एक rows पे चलता है और दूसरा groups पे.",
            "visual_data": {
                "tag_pill": "COMMON TRAP", "headline_white": "WHERE = HAVING", "headline_accent": "समझना ✗",
                "accent_color": "cyan", "widget_type": "meter_verdict",
                "highlight_eyebrow": "MYTH", "highlight_text": "WHERE aur HAVING same hain",
                "dialogue_sender": "HR", "dialogue_text": '"यहीं तो trap है..."',
                "bars": [
                    {"label": "Same lagta hai", "pct": 95, "color": "rose", "right_label": "GALAT"},
                    {"label": "Asli farak", "pct": 5, "color": "emerald", "right_label": "ROWS vs GROUPS"},
                ],
                "stamp": "TRAP ✗",
            },
        },
        {
            "role": "problem", "sfx_cue": "pop_snap",
            "narration": "WHERE हर single row पे चलता है — GROUP BY से पहले. HAVING groups पे चलता है — GROUP BY के बाद.",
            "visual_data": {
                "tag_pill": "STAGE KA FARAK", "headline_white": "Ek rows पे,", "headline_accent": "doosra groups पे",
                "accent_color": "amber", "widget_type": "progressive_cards",
                "hero_icon": "file", "hero_label": "Filter Stages",
                "cards": [
                    {"icon": "file", "text": "WHERE — GROUP BY से PEHLE"},
                    {"icon": "git", "text": "HAVING — GROUP BY के BAAD"},
                    {"icon": "db", "text": "WHERE — single rows पे"},
                    {"icon": "cpu", "text": "HAVING — COUNT / AVG / SUM पे"},
                ],
                "footer_pill": "WHERE rows · HAVING groups",
            },
        },
        {
            "role": "solution", "sfx_cue": "success_chime",
            "narration": "सबसे clean जवाब — WHERE rows filter करता है, HAVING groups filter करता है.",
            "visual_data": {
                "tag_pill": "SAHI TARIKA", "headline_white": "WHERE rows,", "headline_accent": "HAVING groups",
                "accent_color": "cyan", "widget_type": "split_verdict",
                "left_col": {"title": "WHERE — ROWS", "body": "GROUP BY se PEHLE · aggregate allowed nahi (ERROR 1111)", "status": "cross"},
                "right_col": {"title": "HAVING — GROUPS", "body": "GROUP BY ke BAAD · AVG / SUM / COUNT allowed", "status": "check"},
                "equation_line": "WHERE rows ≠ HAVING groups", "footer_pill": "Bas yahi ek farak hai",
            },
        },
        _v2_follow_cta_scene(watermark, cta_style, cta_keyword, ["SQL", "Interview", "WHERE/HAVING", "Practical"]),
    ]
    return _v2_vector_pack(topic, watermark, "SQL · INTERVIEW", scenes, tone)


def _fallback_vector_python_loop_control(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Topic-accurate Clean Vector Storyboard: Python break vs continue vs pass."""
    scenes = [
        {
            "role": "hook", "sfx_cue": "punch_impact",
            "narration": "break, continue और pass — तीनों loop में आते हैं, लेकिन तीनों का काम बिलकुल अलग है.",
            "visual_data": {
                "tag_pill": "PYTHON BASICS", "headline_white": "break · continue", "headline_accent": "· pass ka farak",
                "accent_color": "amber", "widget_type": "chat_dialogue",
                "messages": [
                    {"sender": "HR", "text": "break, continue, pass — तीनों loop रोक देते हैं ना?", "color": "cyan", "delay_p": 0.08},
                    {"sender": "YOU", "text": "हाँ... तीनों एक जैसे ही लगते हैं?", "color": "amber", "delay_p": 0.52},
                ],
            },
        },
        {
            "role": "misconception", "sfx_cue": "alert_ping",
            "narration": "यहीं गलती होती है — तीनों को एक समझ लेना. असल में तीनों का काम अलग है.",
            "visual_data": {
                "tag_pill": "COMMON MYTH", "headline_white": "Teeno", "headline_accent": "same hain ✗",
                "accent_color": "cyan", "widget_type": "meter_verdict",
                "highlight_eyebrow": "MYTH", "highlight_text": "break = continue = pass",
                "dialogue_sender": "HR", "dialogue_text": '"तीनों का काम अलग-अलग है..."',
                "bars": [
                    {"label": "Same lagte hain", "pct": 90, "color": "rose", "right_label": "GALAT"},
                    {"label": "Asli farak", "pct": 10, "color": "emerald", "right_label": "ALAG-ALAG"},
                ],
                "stamp": "GALAT ✗",
            },
        },
        {
            "role": "solution", "sfx_cue": "success_chime",
            "narration": "break loop से बाहर निकलता है, continue current iteration skip करता है, और pass कुछ नहीं करता.",
            "visual_data": {
                "tag_pill": "3 KEYWORDS · 1 LOOK", "headline_white": "Teeno ka", "headline_accent": "alag kaam",
                "accent_color": "cyan", "widget_type": "progressive_cards",
                "hero_icon": "code", "hero_label": "Loop Control",
                "cards": [
                    {"icon": "plug", "text": "break — loop se turant BAHAR"},
                    {"icon": "git", "text": "continue — ye iteration skip, next pe"},
                    {"icon": "file", "text": "pass — kuch nahi karta (placeholder)"},
                ],
                "footer_pill": "break bahar · continue aage · pass chup",
            },
        },
        {
            "role": "analogy", "sfx_cue": "pop_snap",
            "narration": "एक ही loop में तीनों का रोल अलग — यही एक picture में याद रखो.",
            "visual_data": {
                "tag_pill": "SAME LOOP · 3 ROLES", "headline_white": "Ek loop,", "headline_accent": "teen kaam",
                "accent_color": "amber", "widget_type": "analogy_tree",
                "top_node": {"icon": "cpu", "label": "for loop"},
                "hub_label": "Loop Control", "hub_color": "amber",
                "branches": [
                    {"icon": "plug", "label": "break → exit", "color": "rose", "check": True},
                    {"icon": "git", "label": "continue → next", "color": "cyan", "check": True},
                    {"icon": "file", "label": "pass → no-op", "color": "emerald", "check": True},
                ],
                "equation_line": "break out · continue on · pass through",
                "footer_pill": "Interview me yahi poochte hain",
            },
        },
        _v2_follow_cta_scene(watermark, cta_style, cta_keyword, ["Python", "Loop Control", "Basics", "Practical"]),
    ]
    return _v2_vector_pack(topic, watermark, "PYTHON · BASICS", scenes, tone)


def _fallback_vector_storyboard(topic: str, watermark: str, tone: str, hook_style: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    t_low = str(topic or "").lower()
    # Exact topic fallbacks so the Vector Storyboard never shows off-topic (MCP) sketches.
    if "having" in t_low and ("where" in t_low or "vs" in t_low):
        return _fallback_vector_sql_where_having(topic, watermark, tone, cta_style, cta_keyword)
    _sql_keys = ("sql", "select", "query", "database", "join", "group by", "order by")
    if any(k in t_low for k in _sql_keys) and ("execution order" in t_low or "chalata" in t_low or "chalta" in t_low or "likhte" in t_low):
        return _fallback_vector_sql_execution_order(topic, watermark, tone, cta_style, cta_keyword)
    if ("break" in t_low and "continue" in t_low) or "loop control" in t_low:
        return _fallback_vector_python_loop_control(topic, watermark, tone, cta_style, cta_keyword)

    clean_topic = (topic.strip() or "MCP (Model Context Protocol)")[:54]
    raw_words = re.sub(r"[^A-Za-z0-9_+ ]", "", clean_topic).strip().split()
    short_title = (raw_words[0] if (raw_words and raw_words[0].isupper() and len(raw_words[0]) <= 8) else " ".join(raw_words[:3])) or "Core Concept"
    cta_btn = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "+ Follow करो"

    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": f"अगर interviewer तुमसे पूछे कि {short_title} क्या है, तो सिर्फ एक रटी हुई line बोलकर चुप मत हो जाना.",
            "visual_data": {
                "tag_pill": "INTERVIEW QUESTION",
                "headline_white": f"{short_title} क्या है?",
                "headline_accent": "सिर्फ नाम मत बोलो",
                "accent_color": "amber",
                "widget_type": "chat_dialogue",
                "messages": [
                    {"sender": "HR", "text": f"{short_title} कैसे काम करता है?", "color": "cyan", "delay_p": 0.08},
                    {"sender": "YOU", "text": f"{short_title} एक technical term है...", "color": "amber", "delay_p": 0.50},
                ],
            },
        },
        {
            "role": "misconception",
            "sfx_cue": "alert_ping",
            "narration": "क्योंकि इससे interviewer को तुरंत पता चल जाता है कि तुमने definition रट ली है, concept समझा नहीं है.",
            "visual_data": {
                "tag_pill": "INTERVIEWER KO PATA",
                "headline_white": "रटी हुई",
                "headline_accent": "definition = ✗",
                "accent_color": "cyan",
                "widget_type": "meter_verdict",
                "highlight_eyebrow": "COPY-PASTE DEFINITION",
                "highlight_text": clean_topic,
                "dialogue_sender": "HR",
                "dialogue_text": '"इसने तो रट लिया है..."',
                "bars": [
                    {"label": "याद (memory)", "pct": 95, "color": "emerald", "right_label": ""},
                    {"label": "समझ (understanding)", "pct": 5, "color": "rose", "right_label": "0%"},
                ],
                "stamp": "रटा ✗",
            },
        },
        {
            "role": "scenario",
            "sfx_cue": "pop_snap",
            "narration": f"मान लो तुम एक real production system बना रहे हो, जिसे अलग-अलग data sources, live APIs और tools से जोड़ना है.",
            "visual_data": {
                "tag_pill": "REAL SYSTEM",
                "headline_white": "मान लो एक",
                "headline_accent": "Production App है",
                "accent_color": "amber",
                "widget_type": "progressive_cards",
                "hero_icon": "robot",
                "hero_label": "Production System",
                "cards": [
                    {"icon": "file", "text": "Files & Docs पढ़े"},
                    {"icon": "db", "text": "Database से live data निकाले"},
                    {"icon": "git", "text": "APIs व external tools चलाए"},
                ],
                "footer_pill": "3 काम, 3 अलग-अलग sources",
            },
        },
        {
            "role": "problem",
            "sfx_cue": "alert_ping",
            "narration": "तो बिना सही architecture के हर एक integration के लिए अलग custom glue code लिखना और संभालना पड़ता है.",
            "visual_data": {
                "tag_pill": "PROBLEM → SOLUTION",
                "headline_white": "हर बार अलग",
                "headline_accent": "integration ✗",
                "accent_color": "amber",
                "widget_type": "spaghetti_wires",
                "left_node": {"icon": "robot", "label": "App"},
                "right_nodes": [
                    {"icon": "file", "label": "Files", "color": "cyan", "wire_tag": "custom code 1"},
                    {"icon": "db", "label": "Database", "color": "amber", "wire_tag": "custom code 2"},
                    {"icon": "git", "label": "External API", "color": "emerald", "wire_tag": "custom code 3"},
                ],
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": f"यहीं पर {short_title} एक clean standard layer बनकर बीच में आता है, जो हर tool को एक ही protocol से जोड़ता है.",
            "visual_data": {
                "tag_pill": "CORE ARCHITECTURE",
                "headline_white": f"{short_title} = STANDARD",
                "headline_accent": "UNIFIED LAYER",
                "accent_color": "cyan",
                "widget_type": "hub_radiate",
                "left_node": {"icon": "robot", "label": "Core App"},
                "hub_label": short_title[:12].upper(),
                "hub_sub": "standard protocol",
                "right_nodes": [
                    {"icon": "file", "label": "Files", "color": "cyan"},
                    {"icon": "db", "label": "Database", "color": "amber"},
                    {"icon": "git", "label": "Git / CI", "color": "emerald"},
                    {"icon": "plug", "label": "APIs", "color": "purple"},
                ],
                "equation_line": "Application ⇄ Unified Standard Layer ⇄ Tools",
                "footer_pill": "connect करने का clean तरीका",
            },
        },
        {
            "role": "analogy",
            "sfx_cue": "pop_snap",
            "narration": "इसे ऐसे समझो जैसे USB अकेले एक port से keyboard, pen drive और phone सबको connect कर देता है.",
            "visual_data": {
                "tag_pill": "ANALOGY · USB",
                "headline_white": "जैसे USB",
                "headline_accent": "सबके लिए एक port",
                "accent_color": "amber",
                "widget_type": "analogy_tree",
                "top_node": {"icon": "monitor", "label": "Computer"},
                "hub_label": "USB",
                "hub_color": "cyan",
                "branches": [
                    {"icon": "keyboard", "label": "Keyboard", "color": "cyan", "check": True},
                    {"icon": "usb", "label": "Pen drive", "color": "amber", "check": True},
                    {"icon": "phone", "label": "Phone", "color": "emerald", "check": True},
                ],
                "equation_line": "",
                "footer_pill": "",
            },
        },
        {
            "role": "analogy",
            "sfx_cue": "success_chime",
            "narration": f"बिल्कुल वैसे ही {short_title} पूरे system के लिए एक universal port की तरह काम करता है.",
            "visual_data": {
                "tag_pill": f"SAME IDEA · {short_title[:12].upper()}",
                "headline_white": f"वैसे ही {short_title}",
                "headline_accent": "System का एक port",
                "accent_color": "cyan",
                "widget_type": "analogy_tree",
                "top_node": {"icon": "robot", "label": "Core System"},
                "hub_label": short_title[:12].upper(),
                "hub_color": "amber",
                "branches": [
                    {"icon": "file", "label": "Files", "color": "cyan", "check": True},
                    {"icon": "db", "label": "Database", "color": "amber", "check": True},
                    {"icon": "git", "label": "APIs", "color": "emerald", "check": True},
                ],
                "equation_line": "Clean universal standard communication",
                "footer_pill": "सबकी भाषा एक",
            },
        },
        {
            "role": "proof",
            "sfx_cue": "pop_snap",
            "narration": "यही असली फर्क है सिर्फ definition रटने में और system architecture गहराई से समझने में.",
            "visual_data": {
                "tag_pill": "यही फर्क है",
                "headline_white": "रटना vs",
                "headline_accent": "समझना",
                "accent_color": "amber",
                "widget_type": "split_verdict",
                "left_col": {"title": "याद करना", "body": f"{short_title} की लाइन", "status": "cross"},
                "right_col": {"title": "समझना", "body": "USB जैसा एक Universal Standard", "status": "check"},
                "equation_line": "याद ≠ समझ",
                "footer_pill": "Concept समझो, definition नहीं",
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": "ऐसे ही practical system design और coding concepts के लिए चैनल को अभी follow और video को save कर लो.",
            "visual_data": {
                "tag_pill": "FOLLOW",
                "headline_white": "practical TECH +",
                "headline_accent": "SYSTEM concepts",
                "accent_color": "cyan",
                "widget_type": "follow_cta",
                "pills": ["System Design", "Coding", "Architecture", "Practical"],
                "handle_title": watermark,
                "handle_sub": "Tech & Engineering, आसान भाषा में",
                "cta_button": cta_btn,
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "vector_storyboard",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or "NANOPRO TECH").lstrip("@").upper(),
        "category_tag": "TECH · ARCHITECTURE",
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "vector_storyboard"),
    }


def _fallback_spatial_isometric(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    clean_topic = (topic.strip() or "Blue-Green Zero-Downtime Deployment")[:54]
    short_title = " ".join(clean_topic.split()[:4])
    cta_sub = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Share with a friend!"

    world_spec = {
        "nodes": [
            {"id": "cicd", "kind": "factory_cube", "label": "CI/CD", "sublabel": "BUILD ONCE", "x": 210, "y": 320, "color": "amber"},
            {"id": "lb", "kind": "balancer_bar", "label": "LOAD BALANCER", "sublabel": "TRAFFIC ROUTER", "x": 360, "y": 870, "color": "purple"},
            {"id": "blue", "kind": "server_cluster", "label": "BLUE · V1.0", "sublabel": "LIVE PRODUCTION", "x": 580, "y": 840, "color": "blue", "version": "V1.0"},
            {"id": "green", "kind": "server_cluster", "label": "GREEN · V2.0", "sublabel": "NEW BUILD", "x": 640, "y": 480, "color": "emerald", "version": "V2.0"},
            {"id": "gate", "kind": "test_gate", "label": "INTERNAL-TEST URL", "sublabel": "APPROVED", "x": 450, "y": 570, "color": "amber"},
            {"id": "redis", "kind": "cylinder_store", "label": "REDIS", "sublabel": "SESSIONS", "x": 910, "y": 600, "color": "rose"},
            {"id": "db", "kind": "cylinder_store", "label": "DATABASE", "sublabel": "SHARED", "x": 920, "y": 890, "color": "purple", "schema_pills": ["id", "v2_col"]},
        ],
        "edges": [
            {"id": "e_cicd_green", "from": "cicd", "to": "green", "color": "amber", "style": "packets"},
            {"id": "e_lb_blue", "from": "lb", "to": "blue", "color": "cyan", "style": "packets"},
            {"id": "e_lb_green", "from": "lb", "to": "green", "color": "emerald", "style": "packets"},
            {"id": "e_blue_redis", "from": "blue", "to": "redis", "color": "rose", "style": "dashed"},
            {"id": "e_green_redis", "from": "green", "to": "redis", "color": "emerald", "style": "dashed"},
            {"id": "e_redis_db", "from": "redis", "to": "db", "color": "purple", "style": "dashed"},
        ],
        "zones": [
            {"label": "INFRASTRUCTURE AS CODE", "x": 470, "y": 390, "w": 360, "h": 260, "color": "emerald"},
            {"label": "PRODUCTION", "x": 410, "y": 720, "w": 390, "h": 260, "color": "cyan"},
        ],
    }

    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": f"Interviewer ने पूछा: {short_title} में बिना 1 second downtime के नया version कैसे deploy करोगे?",
            "visual_data": {
                "scene_mode": "hook_chat",
                "hud_pill": "SYSTEM INTERVIEW",
                "headline_white": "Zero downtime",
                "headline_accent": "deploy?",
                "accent_color": "cyan",
                "chat_channel": "meet · system-interview",
                "question_sender": "INTERVIEWER",
                "question_text": f'"{clean_topic} बिना 1 second downtime के कैसे करोगे?"',
                "bad_answer": '"रात 2 बजे deploy कर देंगे, तब traffic कम होता है"',
                "stamp": "REJECTED ✗",
                "stamp_delay_p": 0.65,
            },
        },
        {
            "role": "solution",
            "sfx_cue": "pop_snap",
            "narration": "सही जवाब है — दो समानांतर environments और instant traffic routing, ताकि एक version live रहे और दूसरा चुपचाप तैयार हो.",
            "visual_data": {
                "scene_mode": "split_compare",
                "hud_pill": "DEPLOYMENT STRATEGY",
                "headline_white": "Zero-Downtime",
                "headline_accent": "Architecture.",
                "accent_color": "cyan",
                "left_card": {"title": "BLUE", "sub": "Live Traffic v1.0", "color": "blue"},
                "right_card": {"title": "GREEN", "sub": "Staging / New v2.0", "color": "emerald"},
            },
        },
        {
            "role": "scenario",
            "sfx_cue": "pop_snap",
            "narration": "अभी सारा real user traffic Load Balancer से होकर Blue v1.0 servers पर चल रहा है.",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "LIVE BASELINE",
                "headline_white": "Abhi live:",
                "headline_accent": "Blue.",
                "accent_color": "cyan",
                "card_eyebrow": "BLUE ENVIRONMENT",
                "card_title": "Blue · v1.0",
                "card_bullets": ["User traffic → Load Balancer → Blue Servers"],
                "focus_node_ids": ["lb", "blue"],
                "active_edge_ids": ["e_lb_blue"],
                "node_overrides": {
                    "cicd": {"visible": False},
                    "green": {"visible": False},
                    "gate": {"visible": False},
                    "redis": {"visible": False},
                    "db": {"visible": False},
                    "blue": {"visible": True, "badge": "● LIVE"},
                },
            },
        },
        {
            "role": "solution",
            "sfx_cue": "whoosh",
            "narration": "सबसे पहले CI/CD Pipeline नया version सिर्फ एक बार build करता है और वही single artifact आगे बढ़ता है.",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "CI / CD",
                "headline_white": "Build",
                "headline_accent": "sirf ek baar.",
                "accent_color": "amber",
                "card_eyebrow": "CI/CD PIPELINE",
                "card_title": "Artifact · v2.0",
                "card_bullets": ["Immutable single build pushed forward"],
                "focus_node_ids": ["cicd"],
                "active_edge_ids": [],
                "node_overrides": {
                    "cicd": {"visible": True},
                    "green": {"visible": False},
                    "gate": {"visible": False},
                    "redis": {"visible": False},
                    "db": {"visible": False},
                    "blue": {"visible": True, "badge": "● LIVE"},
                },
            },
        },
        {
            "role": "solution",
            "sfx_cue": "pop_snap",
            "narration": "अब Infrastructure as Code से बिल्कुल वैसा ही Green v2.0 cluster बनता है, और users अभी भी Blue पर ही आराम से काम कर रहे हैं.",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "GREEN ENVIRONMENT",
                "headline_white": "Ye hai",
                "headline_accent": "Green.",
                "accent_color": "emerald",
                "card_eyebrow": "SAME ENVIRONMENT · IAC",
                "card_title": "Green · v2.0",
                "card_bullets": ["Same servers + same config", "Real users still safe on Blue"],
                "focus_node_ids": ["cicd", "green"],
                "active_edge_ids": ["e_cicd_green"],
                "node_overrides": {
                    "cicd": {"visible": True},
                    "green": {"visible": True},
                    "gate": {"visible": False},
                    "redis": {"visible": False},
                    "db": {"visible": False},
                    "blue": {"visible": True, "badge": "● LIVE"},
                },
            },
        },
        {
            "role": "proof",
            "sfx_cue": "success_chime",
            "narration": "Green को public करने से पहले internal test URL पर automated health checks और smoke tests चलते हैं.",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "TESTING GATE",
                "headline_white": "Pehle",
                "headline_accent": "testing.",
                "accent_color": "emerald",
                "card_eyebrow": "HEALTH CHECKS · SMOKE TESTS",
                "card_title": "Internal test URL",
                "card_bullets": ["✓ health checks · ✓ smoke tests", "✓ manual approval passed"],
                "focus_node_ids": ["gate", "green"],
                "active_edge_ids": ["e_cicd_green"],
                "node_overrides": {
                    "cicd": {"visible": True},
                    "green": {"visible": True, "checks": True},
                    "gate": {"visible": True, "badge": "APPROVED"},
                    "redis": {"visible": False},
                    "db": {"visible": False},
                    "blue": {"visible": True, "badge": "● LIVE"},
                },
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "सब पास होने के बाद Load Balancer एक झटके में 100% traffic Blue से Green पर switch कर देता है!",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "TRAFFIC SWITCH",
                "headline_white": "Blue →",
                "headline_accent": "Green.",
                "accent_color": "emerald",
                "card_eyebrow": "LOAD BALANCER",
                "card_title": "Switch · ek hi baar mein",
                "card_bullets": ["100% live traffic → Green v2.0 ⚡"],
                "focus_node_ids": ["lb", "green", "blue"],
                "active_edge_ids": ["e_lb_green"],
                "node_overrides": {
                    "cicd": {"visible": True},
                    "green": {"visible": True, "checks": True, "badge": "● LIVE"},
                    "gate": {"visible": True, "badge": "APPROVED"},
                    "redis": {"visible": True},
                    "db": {"visible": False},
                    "blue": {"visible": True, "badge": "STANDBY"},
                },
            },
        },
        {
            "role": "edge_case",
            "sfx_cue": "pop_snap",
            "narration": "Users log out भी नहीं होते, क्योंकि उनके sessions server memory में नहीं बल्कि Redis जैसे shared store में safe रहते हैं.",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "SHARED SESSIONS",
                "headline_white": "Users",
                "headline_accent": "logout nahi.",
                "accent_color": "rose",
                "card_eyebrow": "SHARED SESSION STORE",
                "card_title": "Redis · not server memory",
                "card_bullets": ["✓ Logged in · ✓ Session & cart safe"],
                "focus_node_ids": ["redis", "green"],
                "active_edge_ids": ["e_green_redis"],
                "node_overrides": {
                    "cicd": {"visible": True},
                    "green": {"visible": True, "checks": True, "badge": "● LIVE"},
                    "gate": {"visible": True, "badge": "APPROVED"},
                    "redis": {"visible": True, "badge": "CART SAFE"},
                    "db": {"visible": False},
                    "blue": {"visible": True, "badge": "STANDBY"},
                },
            },
        },
        {
            "role": "edge_case",
            "sfx_cue": "alert_ping",
            "narration": "और अगर Green में कोई bug निकले, तो Blue पहले से चालू है — तुरंत 1 second में rollback हो जाता है!",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "INSTANT ROLLBACK",
                "headline_white": "Bug? Wapas",
                "headline_accent": "Blue pe!",
                "accent_color": "amber",
                "card_eyebrow": "ZERO-DOWNTIME RECOVERY",
                "card_title": "Blue ready on standby",
                "card_bullets": ["Latency spike → 1-click rollback to Blue"],
                "focus_node_ids": ["green", "blue", "lb"],
                "active_edge_ids": ["e_lb_blue"],
                "node_overrides": {
                    "cicd": {"visible": True},
                    "green": {"visible": True, "bug": True},
                    "gate": {"visible": True, "badge": "APPROVED"},
                    "redis": {"visible": True},
                    "db": {"visible": True},
                    "blue": {"visible": True, "badge": "● ROLLBACK LIVE"},
                },
            },
        },
        {
            "role": "tradeoff",
            "sfx_cue": "pop_snap",
            "narration": "असली trade-off ये है कि database दोनों share करते हैं, इसलिए schema changes हमेशा backward compatible रखने होते हैं.",
            "visual_data": {
                "scene_mode": "world_cam",
                "hud_pill": "TRADE-OFF · DB",
                "headline_white": "Shared",
                "headline_accent": "database.",
                "accent_color": "purple",
                "card_eyebrow": "EXPAND AND CONTRACT",
                "card_title": "Backward compatible changes",
                "card_bullets": ["Add new column first, drop old later"],
                "focus_node_ids": ["db", "redis"],
                "active_edge_ids": ["e_redis_db"],
                "node_overrides": {
                    "cicd": {"visible": True},
                    "green": {"visible": True, "checks": True, "badge": "● LIVE"},
                    "gate": {"visible": True, "badge": "APPROVED"},
                    "redis": {"visible": True},
                    "db": {"visible": True},
                    "blue": {"visible": True, "badge": "STANDBY"},
                },
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": "तुम्हारी company में deployment कैसे होता है? Comment में बताओ और इस reel को save करो!",
            "visual_data": {
                "scene_mode": "cta_poll",
                "hud_pill": "COMMENT KARO",
                "headline_white": "Tumhari team mein",
                "headline_accent": "kaise deploy?",
                "accent_color": "cyan",
                "option_a": "🔵 Blue-Green",
                "option_b": "🌙 Raat 2 baje",
                "footer_note": cta_sub,
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "spatial_isometric",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or "@nanopro").strip(),
        "world_spec": world_spec,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "spatial_isometric"),
    }


def _generate_v2_vector_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "vector_storyboard")
    cta_instr = (
        f"Final CTA button label MUST trigger Comment Keyword '{cta_keyword.strip().upper()}'."
        if cta_style == "comment_keyword" and cta_keyword.strip()
        else "Final CTA encourages Follow / Save."
    )

    prompt = f"""You are a viral technical explainer storyboard director (GyanaHut Tech style).
Design ONE clean, unified Vector Storyboard Reel JSON for topic: "{topic}"
Audience depth: {audience_level} | Hook style: {hook_style} | {cta_instr}
Target Pacing: {sc_guide}
{lang_instr}

CRITICAL DESIGN PHILOSOPHY (ZERO RANDOM LAYOUTS):
Every scene shares ONE dark navy stage card (`#0B1228`), top 10-segment story bar, pill tag, and punchy 2-line bilingual title (`headline_white` + `headline_accent`).
Inside each scene's `visual_data`, choose the most fitting `widget_type` from ONLY these 8 clean purpose-built widgets:
1. "chat_dialogue": `messages`: [{{"sender": "HR"|"YOU"|"DEV", "text": "...", "color": "cyan"|"amber"|"rose", "delay_p": 0.1..0.6}}], optional `stamp` (e.g. "REJECTED ✗")
2. "meter_verdict": `highlight_eyebrow`, `highlight_text`, `dialogue_sender`, `dialogue_text`, `bars`: [{{"label": "...", "pct": 0..100, "color": "emerald"|"rose", "right_label": "..."}}], `stamp`
3. "progressive_cards": `hero_icon` ("robot"|"server"|"db"|"code"|"cloud"|"api"|"shield"|"brain"), `hero_label`, `cards`: [{{"icon": "file"|"db"|"git"|"plug"|"cpu"|"shield"|"globe", "text": "short 3-5 words"}}] (2-4 cards revealing 1-by-1 with voice!), optional `footer_pill`
4. "spaghetti_wires": `left_node`: {{"icon":"robot"|"server"|"app", "label":"..."}}, `right_nodes`: [3-4 items {{"icon":"file"|"db"|"git"|"plug", "label":"...", "color":"cyan"|"amber"|"emerald"|"purple", "wire_tag":"custom code 1"}}]
5. "hub_radiate": `left_node`: {{"icon":"robot"|"app", "label":"..."}}, `hub_label` (max 10 chars e.g. "MCP"), `hub_sub` ("standard protocol"), `right_nodes`: [3-4 items {{"icon":"...", "label":"...", "color":"..."}}], `equation_line`, `footer_pill`
6. "analogy_tree": PAIR TWO CONSECUTIVE SCENES! Scene N uses a real-world analogy (e.g. Computer -> USB -> Keyboard/Pen drive/Phone) and Scene N+1 uses the EXACT SAME `analogy_tree` geometry mapped to the tech topic (e.g. AI App -> MCP -> Files/DB/GitHub)! Keys: `top_node`: {{"icon":"monitor"|"robot"|"server", "label":"..."}}, `hub_label`, `hub_color` ("cyan"|"amber"|"emerald"), `branches`: [3 items {{"icon":"keyboard"|"usb"|"phone"|"file"|"db"|"git"|"plug", "label":"...", "color":"cyan"|"amber"|"emerald", "check": true}}], `equation_line`, `footer_pill`
7. "split_verdict": `left_col`: {{"title":"...", "body":"...", "status":"cross"}}, `right_col`: {{"title":"...", "body":"...", "status":"check"}}, `equation_line`, `footer_pill`
8. "follow_cta": `pills`: [4 short words], `handle_title`: "{watermark}", `handle_sub`: "short tagline", `cta_button`: "+ Follow" or keyword CTA

Every `headline_white` and `headline_accent` MUST be max 2-4 crisp words. Keep text short and legible!
Return STRICT JSON:
{{
  "header_brand": "{(watermark or 'TECH').lstrip('@').upper()[:22]}",
  "category_tag": "AI · ENGINEERING",
  "scenes": [
    {{
      "scene_id": 1,
      "role": "hook|misconception|scenario|problem|solution|analogy|proof|cta",
      "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh",
      "narration": "spoken sentence matching this scene's widget cues",
      "visual_data": {{
        "tag_pill": "INTERVIEW QUESTION",
        "headline_white": "white part",
        "headline_accent": "colored part",
        "accent_color": "amber|cyan|emerald|rose",
        "widget_type": "...",
        ...widget keys...
      }}
    }}
  ]
}}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=20,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "vector_storyboard")
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "vector_storyboard",
        "art_style": "v2_midnight_navy",
        "header_brand": str(parsed.get("header_brand") or watermark.lstrip("@").upper()),
        "category_tag": str(parsed.get("category_tag") or "TECH · ARCHITECTURE"),
        "scenes": norm,
    }


def _generate_v2_isometric_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "spatial_isometric")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Share with a developer!"

    prompt = f"""You are @thetechypenguin style 2.5D Spatial Isometric Technical Explainer Director.
Design ONE continuous 2.5D Isometric Architecture World + Camera-Fly Storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style}
Target Scenes: {sc_guide}
{lang_instr}

ARCHITECTURE PARADIGM (CRITICAL FOR ZERO VISUAL COLLISION!):
1. First, define `world_spec` — a SINGLE continuous 1400x1400 virtual isometric map containing `nodes` (5 to 8 nodes spaced AT LEAST 320 units apart on the grid, e.g. `(220,260)`, `(580,260)`, `(940,260)`, `(580,620)`, `(940,620)`, `(940,960)`, `(580,960)` so NO 3D shapes or badges EVER overlap!), `edges` connecting them, and `zones`.
   - IMPORTANT FOR MULTI-LAYER DATA PIPELINES (e.g. L0 Raw / L1 Harmonized / L2 Curated, Bronze/Silver/Gold): create SEPARATE distinct nodes for major stages (e.g. `sf_l0` cylinder, `sf_l1` cluster/cylinder, `sf_l2` cylinder OR separate nodes spaced >=320 units apart) so the camera actually FLIES from L0 -> L1 -> L2 -> Reports/Alerts!
Allowed `kind` for nodes:
  - "factory_cube" (Producer / CI/CD / AWS DMS / Ingest / Reports & Alerts Engine)
  - "balancer_bar" (Load Balancer / API Gateway / Airflow & Lambda Orchestrator / Router)
  - "server_cluster" (3 isometric server racks — e.g. Transform Workers / dbt / Compute Cluster)
  - "cylinder_store" (Database / S3 Bucket / Redis / Snowflake L0/L1/L2 — supports optional `"schema_pills": ["tag1","tag2"]`)
  - "test_gate" (Approval / Health-Check / Data Quality Gate Archway)
Allowed node `color`: "blue", "emerald", "amber", "purple", "rose", "cyan".
2. Next, design `scenes` with STRICT mode-specific keys AND concise headlines (`headline_white` max 2-3 words, `headline_accent` max 2-3 words — NEVER exceed 28 chars combined!):
  - `"hook_chat"` (Scene 1): MUST include `"chat_channel"`, `"question_sender": "INTERVIEWER"`, `"question_text"` (the exact sharp scenario question), `"bad_answer"` (the common naive mistake), `"stamp": "REJECTED ✗"`.
  - `"split_compare"` (Optional Scene 2): MUST include `"left_card": {{"title":"...","sub":"...","color":"rose"|"blue"}}`, `"right_card": {{"title":"...","sub":"...","color":"emerald"|"cyan"}}`.
  - `"world_cam"` (Core Walkthrough Scenes): MUST include `"focus_node_ids"` (1 to 2 node IDs per scene for smooth pan/zoom), `"active_edge_ids"`, `"node_overrides"` (`{{"node_id": {{"visible": true/false, "badge": "● LIVE"|"CDC SYNC"|"● ACTIVE"|"L1 CLEAN", "checks": true/false, "bug": true/false}}}}`), `"card_eyebrow"`, `"card_title"` (max 5 words), `"card_bullets"` (max 2 short bullets!).
  - `"cta_poll"` (Final Scene): MUST include `"option_a"`, `"option_b"`, `"footer_note": "{cta_note}".

Return STRICT JSON:
{{
  "world_spec": {{
    "nodes": [{{"id":"n1","kind":"cylinder_store","label":"Oracle DB","sublabel":"Banking OLTP","x":220,"y":260,"color":"amber"}}],
    "edges": [{{"id":"e1","from":"n1","to":"n2","color":"cyan","style":"packets"}}],
    "zones": [{{"label":"AWS INGESTION","x":420,"y":150,"w":460,"h":300,"color":"cyan"}}]
  }},
  "scenes": [
    {{
      "scene_id": 1,
      "role": "hook|solution|scenario|proof|edge_case|tradeoff|cta",
      "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh",
      "narration": "...",
      "visual_data": {{
        "scene_mode": "hook_chat|split_compare|world_cam|cta_poll",
        "hud_pill": "SYSTEM INTERVIEW",
        "headline_white": "Zero Downtime",
        "headline_accent": "Pipeline?",
        "accent_color": "cyan|emerald|amber|rose|purple"
      }}
    }}
  ]
}}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    ws = (parsed or {}).get("world_spec") or {}
    if not parsed or not isinstance(ws.get("nodes"), list) or len(ws["nodes"]) < 3 or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "spatial_isometric", topic=topic)
    if len(norm) < 4:
        return None
    ws_clean = _sanitize_isometric_world_spec(ws)
    return {
        "topic": topic,
        "v2_engine": "spatial_isometric",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "world_spec": ws_clean,
        "scenes": norm,
    }


def _fallback_ide_sql_execution_order(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """SQL-aware Live IDE: written order vs engine execution order."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this SQL tip!"
    scenes = [
        {
            "role": "misconception",
            "sfx_cue": "punch_impact",
            "narration": "Query tum upar se likhte ho, par SQL engine use neeche se chalata hai — yahi 90% logon ka confusion hai!",
            "visual_data": {
                "hud_pill": "SQL ORDER GOLMAAL", "headline_white": "Upar se likha,",
                "headline_accent": "neeche se chala!", "accent_color": "rose",
                "language": "sql", "file_name": "written_order.sql", "tab_secondary": "engine.log",
                "code_lines": [
                    "SELECT status, COUNT(*) AS n   -- likha SABSE PEHLE",
                    "FROM orders                    -- chalta 1st",
                    "WHERE created_at > '2026-01-01' -- chalta 2nd",
                    "GROUP BY status                -- chalta 3rd",
                    "LIMIT 5;                       -- chalta SABSE LAST",
                ],
                "focus_lines": [1], "line_status": "error", "diff_marks": {},
                "ide_steps": [{"line": 1, "p": 0.12, "click": True}, {"target": "run_btn", "p": 0.52, "click": True}],
                "callout": {"title": "⚠️ ORDER TRAP", "text": "SELECT pehle likha, par chalta SABSE BAAD!", "line": 1, "color": "rose", "delay_p": 0.22},
                "output_drawer": {
                    "mode": "terminal", "title": "ENGINE EXECUTION TRACE", "metric": "7 steps · 1.4ms", "metric_color": "emerald",
                    "open_p": 0.46,
                    "lines": ["→ FROM orders (load table)", "→ WHERE created_at > ... (filter rows)", "→ ...SELECT sabse aakhir me project karta hai"],
                },
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "Engine ka asli order ye hai — FROM pehle table load karta hai, aur SELECT columns sabse aakhir me chunta hai.",
            "visual_data": {
                "hud_pill": "ASLI ENGINE ORDER", "headline_white": "FROM se", "headline_accent": "SELECT tak",
                "accent_color": "cyan", "language": "sql", "file_name": "execution_order.sql", "tab_secondary": "schema.sql",
                "code_lines": [
                    "SELECT status, COUNT(*) AS n   -- 4. project + aggregate",
                    "FROM orders                    -- 1. load the table",
                    "WHERE created_at > '2026-01-01' -- 2. filter rows",
                    "GROUP BY status                -- 3. bucket rows",
                    "HAVING COUNT(*) > 100          -- 5. filter groups",
                    "ORDER BY n DESC                -- 6. sort",
                    "LIMIT 5;                       -- 7. cut to N",
                ],
                "focus_lines": [3, 5], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 3, "p": 0.10, "click": True}, {"line": 5, "p": 0.34, "click": True}, {"target": "run_btn", "p": 0.62, "click": True}],
                "callout": {"title": "↳ ENGINE KA ORDER", "text": "FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT", "line": 5, "color": "amber", "delay_p": 0.16},
                "output_drawer": {
                    "mode": "sql_table", "title": "QUERY RESULT SET", "metric": "3 rows · 1.4ms", "metric_color": "emerald", "open_p": 0.44,
                    "table": {"headers": ["status", "n"], "rows": [["PAID", "1842"], ["PENDING", "611"], ["FAILED", "204"]]},
                },
            },
        },
        {
            "role": "proof",
            "sfx_cue": "whoosh",
            "narration": "Interview me 'query kaise chalti hai' poocha jaye to yahi order bolo — FROM se shuru, SELECT sabse aakhir.",
            "visual_data": {
                "hud_pill": "INTERVIEW ANSWER", "headline_white": "Ye order", "headline_accent": "yaad rakho",
                "accent_color": "emerald", "language": "sql", "file_name": "order_cheatsheet.sql", "tab_secondary": "notes.md",
                "code_lines": [
                    "FROM + JOIN   -- 1. row source",
                    "WHERE         -- 2. filter rows",
                    "GROUP BY      -- 3. make buckets",
                    "HAVING        -- 4. filter groups",
                    "SELECT        -- 5. pick columns",
                    "ORDER BY      -- 6. sort rows",
                    "LIMIT         -- 7. cut to N",
                ],
                "focus_lines": [1, 5], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 1, "p": 0.12, "click": True}, {"line": 5, "p": 0.44, "click": True}, {"target": "run_btn", "p": 0.68, "click": True}],
                "callout": {"title": "✅ INTERVIEW GOLD", "text": "FROM first → SELECT last. Yehi order ratlo.", "line": 5, "color": "emerald", "delay_p": 0.18},
                "output_drawer": {
                    "mode": "terminal", "title": "ONE-LINE RECAP", "metric": "memorize this", "metric_color": "emerald", "open_p": 0.46,
                    "lines": ["FROM → WHERE → GROUP BY", "→ HAVING → SELECT → ORDER BY → LIMIT"],
                },
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"SELECT pehle likha jata hai par SABSE BAAD chalta hai — yahi SQL execution order hai. {cta_note}",
            "visual_data": {
                "hud_pill": "7-STEP CHECKLIST", "headline_white": "SELECT last,", "headline_accent": "FROM pehle.",
                "accent_color": "amber", "language": "sql", "file_name": "checklist.sql", "tab_secondary": "readme.md",
                "code_lines": [
                    "-- SQL Execution Order (engine ka):",
                    "1. FROM + JOIN    -- pehle table load",
                    "2. WHERE          -- rows filter",
                    "3. GROUP BY       -- buckets banao",
                    "4. HAVING         -- groups filter",
                    "5. SELECT         -- columns SABSE AAKE",
                    "6. ORDER BY + LIMIT  -- sort & cut",
                ],
                "focus_lines": [5], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 5, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                "callout": {"title": "💾 SAVE THIS", "text": "FROM first, SELECT last — hamesha.", "line": 5, "color": "amber", "delay_p": 0.20},
                "output_drawer": {
                    "mode": "terminal", "title": "SAVE FOR REVISION", "metric": "1 rule", "metric_color": "amber", "open_p": 0.44,
                    "lines": ["✓ Likhne ka order ≠ chalne ka order", "✓ Engine: FROM se SELECT tak"],
                },
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_sql_where_having(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """SQL-aware Live IDE: the classic WHERE (rows) vs HAVING (groups) interview trap."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this SQL tip!"
    scenes = [
        {
            "role": "misconception",
            "sfx_cue": "punch_impact",
            "narration": "WHERE aur HAVING dekhne me same lagte hain — par interview me 99% log yahin fas jaate hain!",
            "visual_data": {
                "hud_pill": "THE INTERVIEW TRAP", "headline_white": "WHERE vs HAVING —",
                "headline_accent": "same nahi hai!", "accent_color": "rose",
                "language": "sql", "file_name": "where_vs_having.sql", "tab_secondary": "trap.sql",
                "code_lines": [
                    "SELECT dept, AVG(salary) AS avg_pay",
                    "FROM employees",
                    "WHERE AVG(salary) > 90000   -- ❌ ERROR!",
                    "GROUP BY dept;",
                ],
                "focus_lines": [3], "line_status": "error", "diff_marks": {"3": "-"},
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.50, "click": True}],
                "callout": {"title": "⚠️ INTERVIEW TRAP", "text": "WHERE me aggregate (AVG / COUNT) nahi chalta!", "line": 3, "color": "rose", "delay_p": 0.22},
                "output_drawer": {
                    "mode": "terminal", "title": "QUERY ERROR", "metric": "ERROR 1111", "metric_color": "rose", "open_p": 0.46,
                    "lines": ["✗ ERROR: aggregate functions not allowed in WHERE", "✗ Hint: aggregate filter ke liye HAVING use karo"],
                },
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "Rule simple hai — WHERE ROWS ko GROUP BY se pehle filter karta hai, aur HAVING GROUPS ko GROUP BY ke baad.",
            "visual_data": {
                "hud_pill": "ROWS vs GROUPS", "headline_white": "WHERE = rows,", "headline_accent": "HAVING = groups.",
                "accent_color": "cyan", "language": "sql", "file_name": "where_vs_having_fix.sql", "tab_secondary": "schema.sql",
                "code_lines": [
                    "SELECT dept, AVG(salary) AS avg_pay  -- 4. project",
                    "FROM employees                       -- 1. load",
                    "WHERE salary > 50000                 -- 2. filter ROWS",
                    "GROUP BY dept                        -- 3. bucket",
                    "HAVING AVG(salary) > 90000           -- 5. filter GROUPS",
                    "ORDER BY avg_pay DESC;               -- 6. sort",
                ],
                "focus_lines": [3, 5], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 3, "p": 0.12, "click": True}, {"line": 5, "p": 0.40, "click": True}, {"target": "run_btn", "p": 0.66, "click": True}],
                "callout": {"title": "↳ KEY RULE", "text": "WHERE pehle (rows) · HAVING baad me (groups)", "line": 5, "color": "emerald", "delay_p": 0.16},
                "output_drawer": {
                    "mode": "sql_table", "title": "QUERY RESULT SET", "metric": "3 rows · 2.1ms", "metric_color": "emerald", "open_p": 0.44,
                    "table": {"headers": ["dept", "avg_pay"], "rows": [["Engineering", "128400"], ["Finance", "104900"], ["Design", "96800"]]},
                },
            },
        },
        {
            "role": "proof",
            "sfx_cue": "whoosh",
            "narration": "Dekho — 'salary > 50k' WHERE me (row filter), aur 'AVG(salary) > 90k' HAVING me (group filter).",
            "visual_data": {
                "hud_pill": "SAHI TARIKA", "headline_white": "Row filter WHERE,", "headline_accent": "aggregate HAVING.",
                "accent_color": "emerald", "language": "sql", "file_name": "correct_usage.sql", "tab_secondary": "notes.md",
                "code_lines": [
                    "SELECT dept, AVG(salary) AS avg_pay",
                    "FROM employees",
                    "WHERE salary > 50000        -- row level ✅",
                    "GROUP BY dept               -- buckets banao",
                    "HAVING AVG(salary) > 90000  -- group level ✅",
                ],
                "focus_lines": [3, 5], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"line": 5, "p": 0.46, "click": True}, {"target": "run_btn", "p": 0.70, "click": True}],
                "callout": {"title": "✅ YAAD RAKHO", "text": "Aggregate (COUNT / AVG / SUM) filter = HAVING only!", "line": 5, "color": "emerald", "delay_p": 0.18},
                "output_drawer": {
                    "mode": "terminal", "title": "FILTER TRACE", "metric": "2 stages", "metric_color": "emerald", "open_p": 0.46,
                    "lines": ["✓ WHERE: 1200 rows → 480 rows", "✓ HAVING: 12 groups → 3 groups"],
                },
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"Bas itna yaad rakho — WHERE rows, HAVING groups. {cta_note}",
            "visual_data": {
                "hud_pill": "1-LINE ANSWER", "headline_white": "WHERE rows,", "headline_accent": "HAVING groups.",
                "accent_color": "amber", "language": "sql", "file_name": "answer.sql", "tab_secondary": "readme.md",
                "code_lines": [
                    "-- Rule: WHERE vs HAVING",
                    "SELECT dept, AVG(salary) AS avg_pay",
                    "FROM employees",
                    "WHERE salary > 50000        -- ROWS",
                    "GROUP BY dept",
                    "HAVING AVG(salary) > 90000  -- GROUPS",
                    "ORDER BY avg_pay DESC;",
                ],
                "focus_lines": [6], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 6, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                "callout": {"title": "💾 SAVE THIS", "text": "WHERE = rows · HAVING = groups. Bas yahi.", "line": 6, "color": "amber", "delay_p": 0.20},
                "output_drawer": {
                    "mode": "terminal", "title": "SAVE FOR REVISION", "metric": "1 rule", "metric_color": "amber", "open_p": 0.44,
                    "lines": ["✓ WHERE = row filter (before GROUP BY)", "✓ HAVING = group filter (after GROUP BY)"],
                },
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_python_loop_control(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Python-aware Live IDE: break vs continue vs pass (loop control ka asli farak)."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this Python tip!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": "break, continue aur pass — teeno loop ke andar dikhte hain, par kaam bilkul alag karte hain!",
            "visual_data": {
                "hud_pill": "LOOP CONTROL · LIVE IDE", "headline_white": "break vs continue",
                "headline_accent": "vs pass", "accent_color": "cyan",
                "language": "python", "file_name": "loop_control.py", "tab_secondary": "main.py",
                "code_lines": [
                    "for n in range(1, 6):",
                    "    if n == 3:",
                    "        pass        # do nothing (placeholder)",
                    "    elif n == 4:",
                    "        continue    # skip this iteration",
                    "    elif n == 5:",
                    "        break       # exit the loop now",
                    "    print(n)        # prints 1 2 3",
                ],
                "focus_lines": [3, 5, 7], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 3, "p": 0.08, "click": True}, {"line": 5, "p": 0.30, "click": True}, {"line": 7, "p": 0.52, "click": True}, {"target": "run_btn", "p": 0.74, "click": True}],
                "callout": {"title": "💡 ASLI FARAK", "text": "pass = no-op · continue = skip · break = loop band", "line": 7, "color": "amber", "delay_p": 0.16},
                "output_drawer": {
                    "mode": "terminal", "title": "TERMINAL OUTPUT", "metric": "exit 0 · 6ms", "metric_color": "emerald", "open_p": 0.46,
                    "lines": ["$ python loop_control.py", "1", "2", "3", "-> n=4 skip (continue) · n=5 stop (break)"],
                },
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "Ek line me: pass kuch nahi karta, continue current iteration chhodi deta hai, aur break poora loop band kar deta hai.",
            "visual_data": {
                "hud_pill": "3 KEYWORDS · 1 LOOK", "headline_white": "Kya", "headline_accent": "karta hai?",
                "accent_color": "emerald", "language": "python", "file_name": "cheatsheet.py", "tab_secondary": "notes.md",
                "code_lines": [
                    "for n in range(1, 6):",
                    "    if n == 3: pass       # kuch nahi karta",
                    "    if n == 4: continue   # ye iteration skip",
                    "    if n == 5: break      # loop poora band",
                    "    print(n)              # 1 2 3 print hua",
                ],
                "focus_lines": [2, 3, 4], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 2, "p": 0.12, "click": True}, {"line": 3, "p": 0.34, "click": True}, {"line": 4, "p": 0.56, "click": True}],
                "callout": {"title": "↳ RATLO", "text": "pass = nothing · continue = skip · break = exit", "line": 3, "color": "emerald", "delay_p": 0.18},
                "output_drawer": {
                    "mode": "terminal", "title": "STEP-BY-STEP OUTPUT", "metric": "n=1..5", "metric_color": "emerald", "open_p": 0.44,
                    "lines": ["n=1 print 1", "n=2 print 2", "n=3 pass → print 3", "n=4 continue → skip", "n=5 break → loop end"],
                },
            },
        },
        {
            "role": "edge_case",
            "sfx_cue": "pop_snap",
            "narration": "Sabse bada misconception: log pass ko 'skip' samajhte hain — par pass sirf ek placeholder hai, kuch skip nahi karta!",
            "visual_data": {
                "hud_pill": "⚠️ COMMON MYTH", "headline_white": "pass ≠ continue!",
                "headline_accent": "pass = no-op", "accent_color": "rose",
                "language": "python", "file_name": "myth_buster.py", "tab_secondary": "tests.py",
                "code_lines": [
                    "def todo():",
                    "    pass            # placeholder: baad me likhenge",
                    "",
                    "# loop ke andar pass literal no-op hai:",
                    "for x in items:",
                    "    pass            # x ko skip NAHI karta",
                ],
                "focus_lines": [2, 6], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"line": 6, "p": 0.46, "click": True}, {"target": "run_btn", "p": 0.70, "click": True}],
                "callout": {"title": "🚨 MYTH BUSTED", "text": "skip chahiye to continue, pass nahi!", "line": 6, "color": "rose", "delay_p": 0.18},
                "output_drawer": {
                    "mode": "terminal", "title": "PYTHON SHELL", "metric": "valid · no-op", "metric_color": "emerald", "open_p": 0.46,
                    "lines": ["✓ Function todo() defined", "✓ pass → valid but does NOTHING", "→ skip ke liye continue use karo"],
                },
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"break loop band, continue iteration skip, pass no-op — ab kabhi confuse nahi honge! {cta_note}",
            "visual_data": {
                "hud_pill": "1-LINE SUMMARY", "headline_white": "break · continue", "headline_accent": "· pass",
                "accent_color": "amber", "language": "python", "file_name": "summary.py", "tab_secondary": "readme.md",
                "code_lines": [
                    "# Loop Control — ek nazar me:",
                    "for n in range(1, 6):",
                    "    if n == 3: pass      # no-op",
                    "    if n == 4: continue  # skip",
                    "    if n == 5: break     # exit",
                    "    print(n)             # 1 2 3",
                ],
                "focus_lines": [3, 4, 5], "line_status": "active", "diff_marks": {},
                "ide_steps": [{"line": 4, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                "callout": {"title": "💾 SAVE THIS", "text": "break out · continue on · pass through", "line": 4, "color": "amber", "delay_p": 0.20},
                "output_drawer": {
                    "mode": "terminal", "title": "SAVE FOR REVISION", "metric": "3 rules", "metric_color": "amber", "open_p": 0.44,
                    "lines": ["✓ break = exit loop", "✓ continue = skip iteration", "✓ pass = do nothing"],
                },
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_sql_window(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """SQL Window Functions (ROW_NUMBER vs RANK vs DENSE_RANK) with live SQLite verification."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this SQL Window cheat!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": "SQL interview में GROUP BY लगाने से row details गायब हो जाती हैं — वहीं Window Function हर row को intact रखकर rank देता है!",
            "visual_data": {
                "headline_white": "RANK vs",
                "headline_accent": "DENSE_RANK()",
                "accent_color": "cyan",
                "language": "sql",
                "file_name": "window_ranks.sql",
                "tab_secondary": "employees.sql",
                "theory_title": "How OVER(PARTITION BY ...) Handles Ties",
                "theory_points": [
                    "GROUP BY collapses rows; OVER() preserves every row with partition context",
                    "RANK() skips gaps on ties (1,1,3); DENSE_RANK() stays contiguous (1,1,2)",
                ],
                "code_lines": [
                    "SELECT name, dept, salary,",
                    "  RANK() OVER (ORDER BY salary DESC) AS rnk,",
                    "  DENSE_RANK() OVER (ORDER BY salary DESC) AS drnk",
                    "FROM employees",
                    "ORDER BY salary DESC, name LIMIT 4;",
                ],
                "focus_lines": [2, 3],
                "line_status": "active",
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.44, "click": True}],
                "callout": {"title": "💡 TIE BEHAVIOR", "text": "Notice Meera & Vikram both earn 155000!", "line": 3, "color": "amber", "delay_p": 0.22},
                "output_drawer": {"mode": "sql_table", "title": "SQLITE SANDBOX RESULT", "metric": "running...", "metric_color": "emerald", "open_p": 0.46},
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "जब हर department के Top earners निकालने हों, बस PARTITION BY dept जोड़ो और outer CTE में WHERE drnk = 1 लगाओ.",
            "visual_data": {
                "headline_white": "Top Salary",
                "headline_accent": "Per Dept!",
                "accent_color": "emerald",
                "language": "sql",
                "file_name": "top_per_dept.sql",
                "tab_secondary": "employees.sql",
                "theory_title": "CTE + PARTITION BY Pattern",
                "theory_points": [
                    "PARTITION BY splits sorting into isolated per-department windows",
                    "Window functions execute after WHERE/GROUP BY, so filter via CTE",
                ],
                "code_lines": [
                    "WITH ranked AS (",
                    "  SELECT dept, name, salary,",
                    "    DENSE_RANK() OVER (PARTITION BY dept ORDER BY salary DESC) AS r",
                    "  FROM employees",
                    ") SELECT dept, name, salary FROM ranked WHERE r = 1;",
                ],
                "focus_lines": [3, 5],
                "line_status": "active",
                "diff_marks": {"3": "+"},
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.42, "click": True}],
                "callout": {"title": "⚡ PARTITION KEY", "text": "Each dept gets its own #1 ranked winner!", "line": 3, "color": "emerald", "delay_p": 0.22},
                "output_drawer": {"mode": "sql_table", "title": "SQLITE SANDBOX RESULT", "metric": "running...", "metric_color": "emerald", "open_p": 0.44},
                "footer_pill": cta_note,
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"Ties allow करके top N चाहिए तो DENSE_RANK(), strictly unique numbering चाहिए तो ROW_NUMBER() — {cta_note}",
            "visual_data": {
                "headline_white": "Pick Right",
                "headline_accent": "Window Fn.",
                "accent_color": "amber",
                "language": "sql",
                "file_name": "compare_windows.sql",
                "tab_secondary": "notes.md",
                "theory_title": "Window Function Selection Rule",
                "theory_points": [
                    "ROW_NUMBER() -> unique 1,2,3 (deduplication / pagination)",
                    "DENSE_RANK() -> rank tiers 1,1,2 (Top-N salaries / leaderboards)",
                ],
                "code_lines": [
                    "SELECT name, salary,",
                    "  ROW_NUMBER() OVER (ORDER BY salary DESC) AS row_n,",
                    "  DENSE_RANK() OVER (ORDER BY salary DESC) AS dense_n",
                    "FROM employees LIMIT 4;",
                ],
                "focus_lines": [2, 3],
                "line_status": "active",
                "ide_steps": [{"line": 2, "p": 0.15, "click": True}, {"target": "run_btn", "p": 0.42, "click": True}],
                "callout": {"title": "🎯 INTERVIEW RULE", "text": "Deduplicate -> ROW_NUMBER · Top-K -> DENSE_RANK", "line": 2, "color": "amber", "delay_p": 0.20},
                "output_drawer": {"mode": "sql_table", "title": "SQLITE SANDBOX RESULT", "metric": "running...", "metric_color": "emerald", "open_p": 0.44},
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_python_patterns(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Python core patterns (decorators / generators / async / closure) executed live in sandbox."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this Python pattern!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": f"{topic[:36]} में सबसे बड़ी गलती mutable state या eager memory load करना है — देखो real execution trace!",
            "visual_data": {
                "headline_white": "Eager List vs",
                "headline_accent": "Generator.",
                "accent_color": "rose",
                "language": "python",
                "file_name": "memory_trap.py",
                "tab_secondary": "profiler.log",
                "theory_title": "Why Eager Lists Spike RAM",
                "theory_points": [
                    "[x*x for x in range(N)] allocates all N integers in RAM upfront",
                    "Every item stays resident until the full list goes out of scope",
                ],
                "code_lines": [
                    "nums = [x * x for x in range(10000)]  # full list in RAM",
                    "top_3 = nums[:3]",
                    "print('list len:', len(nums), 'first3:', top_3)",
                ],
                "focus_lines": [1],
                "line_status": "error",
                "diff_marks": {"1": "-"},
                "ide_steps": [{"line": 1, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.44, "click": True}],
                "callout": {"title": "⚠️ RAM WASTE", "text": "Allocated 10,000 items just to read 3!", "line": 1, "color": "rose", "delay_p": 0.22},
                "output_drawer": {"mode": "terminal", "title": "PYTHON SANDBOX TRACE", "metric": "87 KB allocated", "metric_color": "rose", "open_p": 0.46, "lines": []},
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "Generator expression या `yield` use करने से values lazily एक-एक करके compute होती हैं — RAM usage practically zero!",
            "visual_data": {
                "headline_white": "Lazy Yield",
                "headline_accent": "O(1) Memory!",
                "accent_color": "emerald",
                "language": "python",
                "file_name": "lazy_stream.py",
                "tab_secondary": "test_stream.py",
                "theory_title": "Lazy Evaluation with Generators",
                "theory_points": [
                    "yield suspends function stack frame between calls without storing sequence",
                    "Consumes O(1) memory whether stream has 10 rows or 100M rows",
                ],
                "code_lines": [
                    "def squares(n):",
                    "    for x in range(n):",
                    "        yield x * x  # computed on demand",
                    "gen = squares(10000)",
                    "print('next3:', [next(gen), next(gen), next(gen)])",
                ],
                "focus_lines": [3, 4],
                "line_status": "active",
                "diff_marks": {"3": "+"},
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.42, "click": True}],
                "callout": {"title": "⚡ O(1) RAM", "text": "Only 1 frame paused in memory!", "line": 3, "color": "emerald", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "PYTHON SANDBOX TRACE", "metric": "O(1) Memory ⚡", "metric_color": "emerald", "open_p": 0.44, "lines": []},
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"Pipeline streams और ETL loops में हमेशा generators चुनो — clean code + constant RAM! {cta_note}",
            "visual_data": {
                "headline_white": "Stream More,",
                "headline_accent": "Alloc Less!",
                "accent_color": "cyan",
                "language": "python",
                "file_name": "pipeline_gen.py",
                "tab_secondary": "bench.py",
                "theory_title": "When to Use List vs Generator",
                "theory_points": [
                    "Use Generator for single-pass pipelines, streaming files, and large ETL",
                    "Use List only when random indexing (arr[i]) or len() is needed",
                ],
                "code_lines": [
                    "stream = (x * 2 for x in [10, 20, 30, 40])",
                    "total = sum(stream)  # zero intermediate list!",
                    "print('stream sum:', total)",
                ],
                "focus_lines": [1, 2],
                "line_status": "active",
                "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.42, "click": True}],
                "callout": {"title": "💡 PYTHON PRO RULE", "text": "Parentheses () = lazy stream · [] = eager RAM", "line": 1, "color": "amber", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "PYTHON SANDBOX TRACE", "metric": "Zero-Copy Sum ✓", "metric_color": "emerald", "open_p": 0.44, "lines": []},
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_python_cache_decorator(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Python @lru_cache / Decorator / Mutable Default trap — executed live in sandbox."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this Python tip!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": "बिना caching के recursive function या repeated API lookup एक ही input पर सैकड़ों बार calculate होता है — live count देखो!",
            "visual_data": {
                "headline_white": "Uncached Call",
                "headline_accent": "Explosion!",
                "accent_color": "rose",
                "language": "python",
                "file_name": "slow_fib.py",
                "tab_secondary": "trace.log",
                "theory_title": "Redundant Recomputation Problem",
                "theory_points": [
                    "Naive recursion recomputes overlapping subtrees exponentially O(2^N)",
                    "fib(10) executes 177 redundant calls instead of just 11",
                ],
                "code_lines": [
                    "calls = 0",
                    "def fib(n):",
                    "    global calls; calls += 1",
                    "    return n if n < 2 else fib(n-1)+fib(n-2)",
                    "print('ans:', fib(10), 'calls:', calls)",
                ],
                "focus_lines": [4],
                "line_status": "error",
                "diff_marks": {"4": "-"},
                "ide_steps": [{"line": 4, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                "callout": {"title": "⚠️ 177 CALLS!", "text": "Same subproblems recalculated again!", "line": 4, "color": "rose", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "PYTHON SANDBOX TRACE", "metric": "177 calls ✗", "metric_color": "rose", "open_p": 0.50, "lines": []},
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "सिर्फ ऊपर `@lru_cache` decorator लगाओ — Python hash map में results memoize करके 177 calls को सीधा 11 कर देता है!",
            "visual_data": {
                "headline_white": "One Line",
                "headline_accent": "@lru_cache Fix!",
                "accent_color": "emerald",
                "language": "python",
                "file_name": "fast_cache.py",
                "tab_secondary": "cache_stats.log",
                "theory_title": "Memoization via functools.lru_cache",
                "theory_points": [
                    "Decorator wraps function arguments in an O(1) dictionary key",
                    "Repeated inputs hit RAM cache instantly instead of recalculating",
                ],
                "code_lines": [
                    "from functools import lru_cache",
                    "calls = 0",
                    "@lru_cache(maxsize=None)",
                    "def fib(n):",
                    "    global calls; calls += 1",
                    "    return n if n < 2 else fib(n-1)+fib(n-2)",
                    "print('ans:', fib(10), 'calls:', calls)",
                ],
                "focus_lines": [3],
                "line_status": "active",
                "diff_marks": {"3": "+"},
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                "callout": {"title": "⚡ 16x FEWER CALLS", "text": "177 calls dropped to 11 O(N) calls!", "line": 3, "color": "emerald", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "PYTHON SANDBOX TRACE", "metric": "11 calls ⚡ ✓", "metric_color": "emerald", "open_p": 0.48, "lines": []},
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"Production में `@lru_cache(maxsize=1024)` लगाओ ताकि memory bounded रहे और latency drop हो! {cta_note}",
            "visual_data": {
                "headline_white": "Bound Cache",
                "headline_accent": "In Prod!",
                "accent_color": "cyan",
                "language": "python",
                "file_name": "cache_info.py",
                "tab_secondary": "metrics.json",
                "theory_title": "Bounded Cache Prevents Memory Leaks",
                "theory_points": [
                    "maxsize=128 evicts Least Recently Used keys automatically",
                    "cache_info() exposes exact hits vs misses telemetry",
                ],
                "code_lines": [
                    "from functools import lru_cache",
                    "@lru_cache(maxsize=128)",
                    "def sq(x): return x * x",
                    "_ = [sq(4), sq(4), sq(5)]",
                    "print(sq.cache_info())",
                ],
                "focus_lines": [2, 5],
                "line_status": "active",
                "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                "callout": {"title": "💡 PRODUCTION RULE", "text": "Always set maxsize to cap RAM usage!", "line": 2, "color": "amber", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "CACHE TELEMETRY", "metric": "hits & misses ✓", "metric_color": "emerald", "open_p": 0.48, "lines": []},
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_algo_window_limiter(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Sliding Window / HashMap Two-Sum / Token Bucket Rate Limiter executed live."""
    low = str(topic or "").lower()
    is_limiter = any(k in low for k in ("rate limit", "token bucket", "throttle", "gateway"))
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this pattern!"
    if is_limiter:
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "punch_impact",
                "narration": "बिना Rate Limiter के एक burst bot तुम्हारे API में सेकंडों में 10,000 requests भेजकर backend को गिरा देता है!",
                "visual_data": {
                    "headline_white": "Unprotected",
                    "headline_accent": "API Flood!",
                    "accent_color": "rose",
                    "language": "python",
                    "file_name": "no_limit.py",
                    "tab_secondary": "traffic.log",
                    "theory_title": "Why Unbounded Requests Crash DBs",
                    "theory_points": [
                        "Every request opens DB connection without burst quota checks",
                        "5 concurrent spike requests exceed budget = HTTP 503 outage",
                    ],
                    "code_lines": [
                        "reqs = ['u1'] * 5",
                        "served = [r for r in reqs]  # 0 checks!",
                        "print('allowed:', len(served), '/ limit 3')",
                    ],
                    "focus_lines": [2],
                    "line_status": "error",
                    "diff_marks": {"2": "-"},
                    "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                    "callout": {"title": "🚨 OVERLOAD!", "text": "Allowed 5/3 requests — pool choked!", "line": 2, "color": "rose", "delay_p": 0.20},
                    "output_drawer": {"mode": "terminal", "title": "GATEWAY TRACE", "metric": "Over Limit ✗", "metric_color": "rose", "open_p": 0.50, "lines": []},
                },
            },
            {
                "role": "solution",
                "sfx_cue": "success_chime",
                "narration": "Token Bucket में हर user के पास fixed tokens होते हैं — bucket खाली होते ही extra requests पर 429 वापस जाता है!",
                "visual_data": {
                    "headline_white": "Token Bucket",
                    "headline_accent": "O(1) Guard!",
                    "accent_color": "emerald",
                    "language": "python",
                    "file_name": "token_bucket.py",
                    "tab_secondary": "gateway.py",
                    "theory_title": "Token Bucket Burst-Safe Algorithm",
                    "theory_points": [
                        "Capacity caps max burst; tokens refill at fixed rate per second",
                        "Extra requests get HTTP 429 fast without hitting primary DB",
                    ],
                    "code_lines": [
                        "tokens = 3",
                        "out = []",
                        "for req in [1, 2, 3, 4, 5]:",
                        "    if tokens > 0:",
                        "        tokens -= 1; out.append('200')",
                        "    else: out.append('429')",
                        "print(' '.join(out))",
                    ],
                    "focus_lines": [4, 5],
                    "line_status": "active",
                    "diff_marks": {"4": "+"},
                    "ide_steps": [{"line": 4, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                    "callout": {"title": "⚡ BURST GUARD", "text": "First 3 pass (200), burst rejected (429)!", "line": 4, "color": "emerald", "delay_p": 0.20},
                    "output_drawer": {"mode": "terminal", "title": "SANDBOX RESULT", "metric": "Protected 200/429 ✓", "metric_color": "emerald", "open_p": 0.48, "lines": []},
                    "footer_pill": cta_note,
                },
            },
        ]
    else:
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "punch_impact",
                "narration": "Array पर nested `for` loop चलाने से हर pair बार-बार जुड़ता है — `O(N^2)` interview में TLE दे देता है!",
                "visual_data": {
                    "headline_white": "O(N^2) Nested",
                    "headline_accent": "Time Limit!",
                    "accent_color": "rose",
                    "language": "python",
                    "file_name": "slow_window.py",
                    "tab_secondary": "bench.log",
                    "theory_title": "Why Brute-Force Loops Fail Scale",
                    "theory_points": [
                        "Re-summing slice sum(nums[i:i+k]) repeats k-1 additions every shift",
                        "100k items with k=10k costs 1 billion operations",
                    ],
                    "code_lines": [
                        "nums, k = [2, 5, 1, 8, 2, 9], 3",
                        "best = max(sum(nums[i:i+k])",
                        "           for i in range(len(nums)-k+1))",
                        "print('max_win:', best, 'ops: O(N*k)')",
                    ],
                    "focus_lines": [2],
                    "line_status": "error",
                    "diff_marks": {"2": "-"},
                    "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                    "callout": {"title": "⚠️ REPEATED SUM", "text": "Slice sum recalculates full window!", "line": 2, "color": "rose", "delay_p": 0.20},
                    "output_drawer": {"mode": "terminal", "title": "SANDBOX TRACE", "metric": "O(N*k) Slow ✗", "metric_color": "rose", "open_p": 0.50, "lines": []},
                },
            },
            {
                "role": "solution",
                "sfx_cue": "success_chime",
                "narration": "Sliding Window में सिर्फ नया element जोड़ो और पुराना घटाओ — पूरा answer single pass `O(N)` में आता है!",
                "visual_data": {
                    "headline_white": "Sliding Window",
                    "headline_accent": "Single O(N)!",
                    "accent_color": "emerald",
                    "language": "python",
                    "file_name": "fast_window.py",
                    "tab_secondary": "bench.log",
                    "theory_title": "Incremental Sliding Window Formula",
                    "theory_points": [
                        "win += nums[i] - nums[i-k] updates window sum in O(1) constant steps",
                        "Same exact answer 19 in just 1 linear pass!",
                    ],
                    "code_lines": [
                        "nums, k = [2, 5, 1, 8, 2, 9], 3",
                        "win = best = sum(nums[:k])",
                        "for i in range(k, len(nums)):",
                        "    win += nums[i] - nums[i - k]",
                        "    best = max(best, win)",
                        "print('max_win:', best, 'ops: O(N)')",
                    ],
                    "focus_lines": [4],
                    "line_status": "active",
                    "diff_marks": {"4": "+"},
                    "ide_steps": [{"line": 4, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                    "callout": {"title": "⚡ O(1) UPDATE", "text": "Add incoming right, drop leaving left!", "line": 4, "color": "emerald", "delay_p": 0.20},
                    "output_drawer": {"mode": "terminal", "title": "PYTHON SANDBOX TRACE", "metric": "O(N) Verified ⚡ ✓", "metric_color": "emerald", "open_p": 0.48, "lines": []},
                    "footer_pill": cta_note,
                },
            },
        ]
    # Expand cleanly to 3 scenes
    scenes.append({
        "role": "cta",
        "sfx_cue": "success_chime",
        "narration": f"ये pattern interview coding rounds और production APIs में हमेशा काम आता है — {cta_note}",
        "visual_data": dict(scenes[-1]["visual_data"], footer_pill=cta_note),
    })
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_ai_rag_cosine(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """AI / RAG Vector Similarity / Top-K Retrieval — real math executed live in sandbox."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this RAG pattern!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": "LLM से बिना retrieval पूछे तो model confidently hallucinate करता है — पहले top-K vector search देखो!",
            "visual_data": {
                "headline_white": "No Context =",
                "headline_accent": "Hallucination!",
                "accent_color": "rose",
                "language": "python",
                "file_name": "raw_prompt.py",
                "tab_secondary": "eval.log",
                "theory_title": "Why Un-grounded Prompts Fail",
                "theory_points": [
                    "Parametric weights lack private company policies & latest facts",
                    "Passing 0 retrieved chunks yields unverified guesswork",
                ],
                "code_lines": [
                    "query = 'refund window days'",
                    "docs = []  # 0 retrieved chunks!",
                    "print('grounded:', len(docs) > 0)",
                ],
                "focus_lines": [2],
                "line_status": "error",
                "diff_marks": {"2": "-"},
                "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                "callout": {"title": "🚨 ZERO GROUNDING", "text": "No retrieved doc context attached!", "line": 2, "color": "rose", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "RAG EVAL TRACE", "metric": "Grounded: False ✗", "metric_color": "rose", "open_p": 0.50, "lines": []},
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "Cosine Similarity से query vector को top matching chunks से score करो — और सबसे exact chunk LLM context में भेजो!",
            "visual_data": {
                "headline_white": "Cosine Top-K",
                "headline_accent": "RAG Search!",
                "accent_color": "emerald",
                "language": "python",
                "file_name": "vector_rag.py",
                "tab_secondary": "chunks.json",
                "theory_title": "Cosine Similarity Vector Ranking",
                "theory_points": [
                    "Measures angle alignment dot(q, v)/(|q|*|v|) between embeddings",
                    "Selects highest similarity document chunk before LLM generation",
                ],
                "code_lines": [
                    "import math",
                    "def cos(a, b):",
                    "    d = sum(x*y for x, y in zip(a, b))",
                    "    na = math.sqrt(sum(x*x for x in a))",
                    "    nb = math.sqrt(sum(y*y for y in b))",
                    "    return round(d / (na * nb), 3)",
                    "print('sim_refund:', cos([1,0.9],[0.95,0.88]))",
                ],
                "focus_lines": [3, 6],
                "line_status": "active",
                "diff_marks": {"6": "+"},
                "ide_steps": [{"line": 6, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                "callout": {"title": "⚡ VECTOR MATCH", "text": "Real dot-product similarity computed!", "line": 6, "color": "emerald", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "SANDBOX RESULT", "metric": "Exact Match ✓", "metric_color": "emerald", "open_p": 0.50, "lines": []},
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"Hybrid search + threshold filter से RAG hallucination near-zero होता है — {cta_note}",
            "visual_data": {
                "headline_white": "Filter By",
                "headline_accent": "Min Score!",
                "accent_color": "cyan",
                "language": "python",
                "file_name": "rag_guard.py",
                "tab_secondary": "eval.log",
                "theory_title": "Similarity Threshold Guardrail",
                "theory_points": [
                    "Drop irrelevant chunks with similarity < 0.75 to avoid noise",
                    "Keeps prompt tokens compact and citations verifiable",
                ],
                "code_lines": [
                    "scores = [('refund_doc', 0.99), ('faq', 0.42)]",
                    "kept = [k for k, s in scores if s >= 0.75]",
                    "print('cited_docs:', kept)",
                ],
                "focus_lines": [2],
                "line_status": "active",
                "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                "callout": {"title": "🎯 RAG GUARD", "text": "Only high-similarity docs reach LLM!", "line": 2, "color": "amber", "delay_p": 0.20},
                "output_drawer": {"mode": "terminal", "title": "SANDBOX RESULT", "metric": "100% Grounded ✓", "metric_color": "emerald", "open_p": 0.48, "lines": []},
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_ide_sql_null_join_cte(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """SQL NULL / COALESCE / CTE / LEFT JOIN traps verified on real SQLite tables."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this SQL tip!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": "SQL में NULL के साथ `= NULL` लिखने पर एक भी row match नहीं होती — 3-valued logic देखो!",
            "visual_data": {
                "headline_white": "= NULL Returns",
                "headline_accent": "Zero Rows!",
                "accent_color": "rose",
                "language": "sql",
                "file_name": "null_trap.sql",
                "tab_secondary": "tickets.sql",
                "theory_title": "SQL Three-Valued Logic (NULL != NULL)",
                "theory_points": [
                    "In SQL, NULL means UNKNOWN — any comparison with = returns UNKNOWN",
                    "Use IS NULL or COALESCE(col, default) to handle missing data",
                ],
                "setup_sql": "CREATE TABLE tickets(id INT, owner TEXT, fee INT); INSERT INTO tickets VALUES (1,'Riya',50),(2,NULL,100),(3,NULL,75);",
                "code_lines": [
                    "SELECT id, owner, fee",
                    "FROM tickets",
                    "WHERE owner = NULL;  -- ❌ UNKNOWN!",
                ],
                "focus_lines": [3],
                "line_status": "error",
                "diff_marks": {"3": "-"},
                "force_sandbox_sql": True,
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                "callout": {"title": "⚠️ 0 ROWS TRAP!", "text": "= NULL never matches; must use IS NULL!", "line": 3, "color": "rose", "delay_p": 0.20},
                "output_drawer": {"mode": "sql_table", "title": "SQLITE SANDBOX RESULT", "metric": "0 rows ✗", "metric_color": "rose", "open_p": 0.50},
            },
        },
        {
            "role": "solution",
            "sfx_cue": "success_chime",
            "narration": "`IS NULL` और `COALESCE` use करते ही साफ़-सुथरा missing owner और default fallback आ जाता है!",
            "visual_data": {
                "headline_white": "IS NULL +",
                "headline_accent": "COALESCE()",
                "accent_color": "emerald",
                "language": "sql",
                "file_name": "null_fixed.sql",
                "tab_secondary": "tickets.sql",
                "theory_title": "Clean NULL Handling with COALESCE",
                "theory_points": [
                    "IS NULL accurately matches rows missing an assigned owner",
                    "COALESCE(owner, 'UNASSIGNED') replaces NULL safely in output",
                ],
                "setup_sql": "CREATE TABLE tickets(id INT, owner TEXT, fee INT); INSERT INTO tickets VALUES (1,'Riya',50),(2,NULL,100),(3,NULL,75);",
                "code_lines": [
                    "SELECT id,",
                    "  COALESCE(owner, 'UNASSIGNED') AS owner,",
                    "  fee",
                    "FROM tickets",
                    "WHERE owner IS NULL;",
                ],
                "focus_lines": [2, 5],
                "line_status": "active",
                "diff_marks": {"5": "+"},
                "ide_steps": [{"line": 2, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                "callout": {"title": "⚡ EXACT MATCH", "text": "2 unassigned tickets recovered cleanly!", "line": 5, "color": "emerald", "delay_p": 0.20},
                "output_drawer": {"mode": "sql_table", "title": "SQLITE SANDBOX RESULT", "metric": "verified", "metric_color": "emerald", "open_p": 0.50},
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"COUNT(*) vs COUNT(col) भी NULL ignore करता है — हमेशा COALESCE से data clean रखो! {cta_note}",
            "visual_data": {
                "headline_white": "COUNT(*) vs",
                "headline_accent": "COUNT(col)",
                "accent_color": "cyan",
                "language": "sql",
                "file_name": "count_nulls.sql",
                "tab_secondary": "tickets.sql",
                "theory_title": "Why COUNT(col) Skips NULL Rows",
                "theory_points": [
                    "COUNT(*) counts every row regardless of NULL fields",
                    "COUNT(owner) skips NULLs (returns 1 instead of 3 here)",
                ],
                "setup_sql": "CREATE TABLE tickets(id INT, owner TEXT, fee INT); INSERT INTO tickets VALUES (1,'Riya',50),(2,NULL,100),(3,NULL,75);",
                "code_lines": [
                    "SELECT",
                    "  COUNT(*) AS total_rows,",
                    "  COUNT(owner) AS assigned_rows",
                    "FROM tickets;",
                ],
                "focus_lines": [2, 3],
                "line_status": "active",
                "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                "callout": {"title": "💡 SQL INTERVIEW GEM", "text": "COUNT(*) = 3 · COUNT(owner) = 1!", "line": 3, "color": "amber", "delay_p": 0.20},
                "output_drawer": {"mode": "sql_table", "title": "SQLITE SANDBOX RESULT", "metric": "verified", "metric_color": "emerald", "open_p": 0.48},
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic, "v2_engine": "live_ide", "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


def _fallback_live_ide(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    clean_topic = (topic.strip() or "SQL JOIN & N+1 Query Optimization")[:54]
    low = clean_topic.lower()
    is_sql = any(k in low for k in ("sql", "join", "dense_rank", "rank", "window", "cte", "query", "select", "index", "snowflake", "partition", "null", "coalesce"))
    # Topic-accurate IDE scenes across SQL, Python, Algorithms, Backend & AI topics!
    if "having" in low and ("where" in low or "vs" in low):
        return _fallback_ide_sql_where_having(topic, watermark, tone, cta_style, cta_keyword)
    if is_sql and ("execution order" in low or "chalata" in low or "chalta" in low or "likhte" in low):
        return _fallback_ide_sql_execution_order(topic, watermark, tone, cta_style, cta_keyword)
    if is_sql and any(k in low for k in ("window", "rank", "dense_rank", "row_number", "partition", "top n")):
        return _fallback_ide_sql_window(topic, watermark, tone, cta_style, cta_keyword)
    if is_sql and any(k in low for k in ("null", "coalesce", "count(*)", "left join", "cte", "dedup")):
        return _fallback_ide_sql_null_join_cte(topic, watermark, tone, cta_style, cta_keyword)
    if ("break" in low and "continue" in low) or "loop control" in low:
        return _fallback_ide_python_loop_control(topic, watermark, tone, cta_style, cta_keyword)
    if not is_sql and any(k in low for k in ("lru", "cache", "memo", "decorator", "fib", "recursion")):
        return _fallback_ide_python_cache_decorator(topic, watermark, tone, cta_style, cta_keyword)
    if not is_sql and any(k in low for k in ("sliding window", "two pointer", "two sum", "hashmap", "rate limit", "token bucket", "throttle", "complexity")):
        return _fallback_ide_algo_window_limiter(topic, watermark, tone, cta_style, cta_keyword)
    if not is_sql and any(k in low for k in ("rag", "embedding", "vector", "cosine", "similarity", "llm", "agent")):
        return _fallback_ide_ai_rag_cosine(topic, watermark, tone, cta_style, cta_keyword)
    if not is_sql and any(k in low for k in ("generator", "yield", "comprehension", "memory", "lazy", "stream")):
        return _fallback_ide_python_patterns(topic, watermark, tone, cta_style, cta_keyword)
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this code pattern!"

    if is_sql:
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "punch_impact",
                "narration": f"ये SQL query production में दिखती innocent है, लेकिन {clean_topic[:28]} पर database को 10x slow कर देती है.",
                "visual_data": {
                    "hud_pill": "SQL CODE AUDIT",
                    "headline_white": "Slow Query",
                    "headline_accent": "Exposed.",
                    "accent_color": "rose",
                    "language": "sql",
                    "file_name": "analytics_slow.sql",
                    "tab_secondary": "explain_plan.log",
                    "code_lines": [
                        "SELECT u.id, u.name, o.total",
                        "FROM users u",
                        "JOIN orders o",
                        "  ON LOWER(o.email) = LOWER(u.email)  -- ❌ breaks index",
                        "WHERE o.created_at >= '2026-01-01'",
                        "ORDER BY o.total DESC LIMIT 50;",
                    ],
                    "focus_lines": [4],
                    "line_status": "error",
                    "diff_marks": {"4": "-"},
                    "ide_steps": [{"line": 4, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.45, "click": True}],
                    "callout": {"title": "⚠️ INDEX BYPASS", "text": "Function LOWER() breaks B-Tree index!", "line": 4, "color": "rose", "delay_p": 0.22},
                    "output_drawer": {
                        "mode": "terminal",
                        "title": "EXPLAIN ANALYZE",
                        "metric": "Seq Scan · 1,840ms",
                        "metric_color": "rose",
                        "open_p": 0.48,
                        "lines": [
                            "Seq Scan on orders (cost=0.00..482910.00)",
                            "✗ Dropped Index idx_orders_email -> full table scan!",
                            "✗ Execution Time: 1,840 ms (DB CPU 92%)",
                        ],
                    },
                },
            },
            {
                "role": "solution",
                "sfx_cue": "success_chime",
                "narration": "एक छोटा fix: indexed column पर functional wrapper हटाकर direct indexed key या expression index use करो.",
                "visual_data": {
                    "hud_pill": "LIVE IDE FIX",
                    "headline_white": "Indexed",
                    "headline_accent": "Join Fix.",
                    "accent_color": "emerald",
                    "language": "sql",
                    "file_name": "analytics_fast.sql",
                    "tab_secondary": "explain_plan.log",
                    "code_lines": [
                        "SELECT u.id, u.name, o.total,",
                        "       DENSE_RANK() OVER (ORDER BY o.total DESC) AS rnk",
                        "FROM users u",
                        "INNER JOIN orders o ON o.user_id = u.id",
                        "WHERE o.created_at >= '2026-01-01';",
                    ],
                    "focus_lines": [2, 4],
                    "line_status": "active",
                    "diff_marks": {"4": "+"},
                    "ide_steps": [{"line": 4, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.40, "click": True}],
                    "callout": {"title": "⚡ INDEX SEEK", "text": "Direct FK join + single-pass window rank", "line": 4, "color": "emerald", "delay_p": 0.20},
                    "output_drawer": {
                        "mode": "sql_table",
                        "title": "LIVE QUERY RESULT",
                        "metric": "3 rows · 1.2ms ⚡",
                        "metric_color": "emerald",
                        "open_p": 0.44,
                        "table": {
                            "headers": ["id", "name", "total", "rnk"],
                            "rows": [["104", "Aarav", "$940", "1"], ["219", "Diya", "$780", "2"], ["308", "Kabir", "$620", "3"]],
                        },
                    },
                },
            },
            {
                "role": "cta",
                "sfx_cue": "success_chime",
                "narration": f"1,840ms से सीधा 1.2ms! Next time query slow हो तो पहले EXPLAIN plan देखो — {cta_note}",
                "visual_data": {
                    "hud_pill": "BENCHMARK PROOF",
                    "headline_white": "1,500x",
                    "headline_accent": "Faster Query!",
                    "accent_color": "cyan",
                    "language": "sql",
                    "file_name": "benchmark.sql",
                    "tab_secondary": "results.csv",
                    "code_lines": [
                        "-- Before: LOWER() -> Seq Scan (1,840 ms)",
                        "SELECT u.id, u.name, o.total",
                        "FROM users u",
                        "JOIN orders o ON o.user_id = u.id  -- ✅ index seek",
                        "WHERE o.created_at >= '2026-01-01'",
                        "ORDER BY o.total DESC LIMIT 50;  -- 1.2 ms",
                    ],
                    "focus_lines": [4],
                    "line_status": "active",
                    "ide_steps": [{"line": 4, "p": 0.15, "click": True}, {"target": "run_btn", "p": 0.42, "click": True}],
                    "callout": {"title": "🚀 VERIFIED", "text": "Always inspect Index Scan vs Seq Scan!", "line": 4, "color": "cyan", "delay_p": 0.20},
                    "output_drawer": {
                        "mode": "terminal",
                        "title": "FINAL BENCHMARK",
                        "metric": "99.9% Latency Drop",
                        "metric_color": "emerald",
                        "open_p": 0.44,
                        "lines": [
                            "✓ Before: 1,840.0 ms (Full Table Scan)",
                            "✓ After :     1.2 ms (B-Tree Index Seek)",
                        ],
                    },
                    "footer_pill": cta_note,
                },
            },
        ]
    else:
        _n1_setup = (
            "class _U:\n  def __init__(self,i): self.id=i\n"
            "class _DB:\n  query_count=0\n"
            "  def fetch_users(self): self.query_count+=1; return [_U(i) for i in range(100)]\n"
            "  def fetch_orders(self,uid): self.query_count+=1; return [uid]\n"
            "  def fetch_batch(self,ids): self.query_count+=1; return {i:[i] for i in ids}\n"
            "db=_DB()\n"
        )
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "punch_impact",
                "narration": f"Line 3 को ध्यान से देखो — ये Python loop {clean_topic[:28]} में DB को 101 queries से choke कर रहा है!",
                "visual_data": {
                    "headline_white": "Look at",
                    "headline_accent": "Line 3 Trap!",
                    "accent_color": "rose",
                    "language": "python",
                    "file_name": "n_plus_1.py",
                    "tab_secondary": "profiler.log",
                    "theory_title": "N+1 Query Loop Anti-Pattern",
                    "theory_points": [
                        "Fetching inside a for-loop fires 1 extra SQL query per user row",
                        "100 users = 101 DB roundtrips instead of 2",
                    ],
                    "setup_py": _n1_setup,
                    "code_lines": [
                        "users = db.fetch_users()  # 1",
                        "for u in users:",
                        "    db.fetch_orders(u.id) # +100 ❌",
                        "print('queries:', db.query_count)",
                    ],
                    "focus_lines": [2, 3],
                    "line_status": "error",
                    "diff_marks": {"3": "-"},
                    "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.48, "click": True}],
                    "callout": {"title": "🚨 N+1 QUERY LEAK", "text": "Loop fires 101 separate DB roundtrips!", "line": 3, "color": "rose", "delay_p": 0.20},
                    "output_drawer": {"mode": "terminal", "title": "PROFILER TRACE", "metric": "101 queries ✗", "metric_color": "rose", "open_p": 0.50, "lines": []},
                },
            },
            {
                "role": "solution",
                "sfx_cue": "success_chime",
                "narration": "Fix super clean है: loop के अंदर query चलाने की बजाय single batch IN clause या eager JOIN use करो.",
                "visual_data": {
                    "headline_white": "Single Batch",
                    "headline_accent": "2 Queries Only!",
                    "accent_color": "emerald",
                    "language": "python",
                    "file_name": "batch_fix.py",
                    "tab_secondary": "profiler.log",
                    "theory_title": "Prefetch / Batch IN Optimization",
                    "theory_points": [
                        "Collect all user IDs first and fetch all orders in 1 batch query",
                        "Total queries stay O(1) constant = 2 regardless of user count",
                    ],
                    "setup_py": _n1_setup,
                    "code_lines": [
                        "users = db.fetch_users()   # 1",
                        "ids = [u.id for u in users]",
                        "orders = db.fetch_batch(ids) # +1",
                        "print('queries:', db.query_count)",
                    ],
                    "focus_lines": [3],
                    "line_status": "active",
                    "diff_marks": {"3": "+"},
                    "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                    "callout": {"title": "⚡ 2 QUERIES TOTAL", "text": "101 queries collapsed to just 2!", "line": 3, "color": "emerald", "delay_p": 0.20},
                    "output_drawer": {"mode": "terminal", "title": "PROFILER TRACE", "metric": "2 queries ⚡ ✓", "metric_color": "emerald", "open_p": 0.48, "lines": []},
                },
            },
            {
                "role": "cta",
                "sfx_cue": "success_chime",
                "narration": f"Production PR review में loop के अंदर DB call हमेशा flag करो — {cta_note}",
                "visual_data": {
                    "headline_white": "101 Queries →",
                    "headline_accent": "2 Queries ⚡",
                    "accent_color": "cyan",
                    "language": "python",
                    "file_name": "guard.py",
                    "tab_secondary": "assert.py",
                    "theory_title": "PR Review Rule: Zero DB Calls in Loops",
                    "theory_points": [
                        "Never invoke ORM lazy-load or DB RPC inside loop bodies",
                        "Add query_count assert guards in unit tests",
                    ],
                    "setup_py": _n1_setup,
                    "code_lines": [
                        "ids = [u.id for u in db.fetch_users()]",
                        "batch = db.fetch_batch(ids)",
                        "assert db.query_count <= 2",
                        "print('verified:', db.query_count, 'OK')",
                    ],
                    "focus_lines": [3],
                    "line_status": "active",
                    "ide_steps": [{"line": 3, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.46, "click": True}],
                    "callout": {"title": "💡 PRO RULE", "text": "Always assert query_count <= 2 in tests!", "line": 3, "color": "amber", "delay_p": 0.20},
                    "output_drawer": {"mode": "terminal", "title": "TEST ASSERTION", "metric": "PASS ✓", "metric_color": "emerald", "open_p": 0.48, "lines": []},
                    "footer_pill": cta_note,
                },
            },
        ]

    # Expand to 6 cohesive scenes by adding scenario/edge_case/proof beats cleanly when needed
    if len(scenes) < 6:
        extra_mid = {
            "role": "edge_case",
            "sfx_cue": "pop_snap",
            "narration": "साथ ही memory spike रोकने के लिए batch chunks (size=500) और connection timeout guard जरूर लगाओ.",
            "visual_data": {
                "hud_pill": "PRODUCTION GUARD",
                "headline_white": "Chunking +",
                "headline_accent": "Safe Guard.",
                "accent_color": "amber",
                "language": "sql" if is_sql else "python",
                "file_name": "guard.sql" if is_sql else "guard.py",
                "tab_secondary": "tests.py",
                "code_lines": (
                    [
                        "-- Production guards:",
                        "SET statement_timeout = '500ms';",
                        "SET work_mem = '32MB';",
                        "CREATE INDEX CONCURRENTLY idx_orders_uid",
                        "  ON orders (user_id, created_at);",
                        "ANALYZE orders;  -- refresh planner stats",
                    ]
                    if is_sql else
                    [
                        "# Chunk to avoid huge IN-lists:",
                        "CHUNK = 500",
                        "for batch in chunked(user_ids, size=CHUNK):",
                        "    rows = db.fetch_orders_batch(batch)",
                        "    orders_map.update(rows)",
                        "assert db.pool.healthy()  # no exhausted pool",
                    ]
                ),
                "focus_lines": [3, 4],
                "line_status": "active",
                "ide_steps": [{"line": 4, "p": 0.14, "click": True}, {"target": "run_btn", "p": 0.42, "click": True}],
                "callout": {"title": "🛡️ ZERO LOCKING", "text": "Prevents huge IN-lists & locks", "line": 4, "color": "amber", "delay_p": 0.22},
                "output_drawer": {
                    "mode": "terminal",
                    "title": "TEST SUITE",
                    "metric": "All 12 checks PASS",
                    "metric_color": "emerald",
                    "open_p": 0.45,
                    "lines": ["✓ No table locks detected", "✓ Memory bounded under 32MB"],
                },
            },
        }
        scenes.insert(2, extra_mid)

    return {
        "topic": topic,
        "v2_engine": "live_ide",
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "live_ide", topic=topic),
    }


_SQL_WB_HINTS = (
    "sql", "where vs having", "having", "group by", "order by",
    "execution order", "sql query", "database query", "select query",
)


def _is_sql_whiteboard_topic(topic: str) -> bool:
    """True when the topic is about SQL so the whiteboard fallback draws a SQL flow
    (query execution order / WHERE vs HAVING) instead of a generic system-design sketch."""
    t = str(topic or "").lower()
    return any(h in t for h in _SQL_WB_HINTS)


def _fallback_wb_sql_execution_order(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """SQL-aware Blueprint Whiteboard: 'written order vs engine execution order' pipeline."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this blueprint!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": "Query tum upar se likhte ho, par SQL engine use neeche se chalata hai — yahi 90% logon ka confusion hai!",
            "visual_data": {
                "hud_pill": "SQL ORDER CONFUSION",
                "headline_white": "Upar se likha,",
                "headline_accent": "neeche se chala!",
                "accent_color": "rose",
                "diagram_nodes": [
                    {"id": "w1", "kind": "box", "label": "SELECT", "sublabel": "likha sabse pehle", "x": 250, "y": 220, "w": 250, "h": 115, "color": "rose", "dp": 0.06},
                    {"id": "w2", "kind": "box", "label": "FROM", "sublabel": "chalta sabse pehle!", "x": 610, "y": 220, "w": 250, "h": 115, "color": "emerald", "dp": 0.20},
                    {"id": "w3", "kind": "diamond", "label": "WHERE", "sublabel": "chalta doosra", "x": 430, "y": 570, "w": 250, "h": 130, "color": "amber", "dp": 0.36},
                ],
                "diagram_edges": [
                    {"from": "w2", "to": "w3", "label": "actual order", "color": "emerald", "dp": 0.30},
                    {"from": "w1", "to": "w3", "label": "??", "color": "rose", "dashed": True, "dp": 0.42},
                ],
                "sticky_notes": [
                    {"title": "⚠️ ORDER GOLMAAL", "text": "Likhne ka order = chalne ka order NAHI!", "color": "rose", "dp": 0.34},
                ],
            },
        },
        {
            "role": "solution",
            "sfx_cue": "marker_scribble",
            "narration": "Engine ka asli order ye hai — FROM pehle table load karta hai, aur SELECT columns sabse aakhir me chunta hai.",
            "visual_data": {
                "headline_white": "Asli order:",
                "headline_accent": "FROM se SELECT tak",
                "accent_color": "cyan",
                "top_board": {
                    "title": "SQL EXECUTION ORDER — KAISE RUN HOTA HAI?",
                    "lines": [
                        "SELECT dept, SUM(total)",
                        "FROM orders  WHERE status = 'paid'",
                        "GROUP BY dept  ORDER BY 2 DESC LIMIT 2;",
                    ],
                    "highlights": ["SELECT", "SUM", "WHERE"],
                    "cloud_note": "1. LIKHTE KAISE HAIN",
                },
                "diagram_nodes": [
                    {"id": "f", "kind": "cylinder", "icon": "postgres", "step": 1, "label": "FROM", "sublabel": "orders Table", "x": 200, "y": 190, "color": "cyan", "dp": 0.05},
                    {"id": "w", "kind": "trash", "icon": "filter", "step": 2, "label": "WHERE", "sublabel": "Drop pending rows", "x": 500, "y": 190, "color": "amber", "dp": 0.14},
                    {"id": "g", "kind": "bucket", "step": 3, "label": "GROUP BY", "sublabel": "IT | SALES buckets", "x": 800, "y": 190, "color": "purple", "dp": 0.24},
                    {"id": "h", "kind": "diamond", "step": 4, "label": "HAVING", "sublabel": "SUM(total) filter", "x": 780, "y": 530, "color": "rose", "dp": 0.34},
                    {"id": "s", "kind": "box", "step": 5, "label": "SELECT", "sublabel": "Runs near LAST!", "x": 490, "y": 530, "color": "emerald", "dp": 0.46},
                    {"id": "o", "kind": "box", "step": 6, "label": "ORDER + LIMIT", "sublabel": "Top 2 Winner 🏆", "x": 200, "y": 530, "color": "amber", "dp": 0.56},
                ],
                "diagram_edges": [
                    {"from": "f", "to": "w", "label": "1. Load", "color": "cyan", "dp": 0.12},
                    {"from": "w", "to": "g", "label": "2. Paid only", "color": "amber", "dashed": True, "dp": 0.22},
                    {"from": "g", "to": "h", "label": "3. Group", "color": "purple", "dp": 0.32},
                    {"from": "h", "to": "s", "label": "4. Pick", "color": "emerald", "dp": 0.42},
                    {"from": "s", "to": "o", "label": "5. Sort", "color": "amber", "dp": 0.52},
                ],
                "sticky_notes": [
                    {"title": "⚠️ INTERVIEW TRAP", "text": "SELECT hum upar likhte hain par engine use aakhir mein chalata hai!", "color": "amber", "dp": 0.48},
                ],
            },
        },
        {
            "role": "proof",
            "sfx_cue": "whoosh",
            "narration": "Interview me poocha jaye 'query kaise chalti hai' — to yahi order bolo: FROM se shuru, GROUP BY ke baad HAVING, aur SELECT sabse aakhir.",
            "visual_data": {
                "hud_pill": "INTERVIEW ANSWER",
                "headline_white": "Ye order",
                "headline_accent": "yaad rakho",
                "accent_color": "emerald",
                "diagram_nodes": [
                    {"id": "a", "kind": "box", "label": "FROM + JOIN", "sublabel": "row source", "x": 250, "y": 230, "w": 270, "h": 115, "color": "cyan", "dp": 0.06},
                    {"id": "b", "kind": "diamond", "label": "WHERE", "sublabel": "row filter", "x": 630, "y": 230, "w": 230, "h": 130, "color": "amber", "dp": 0.20},
                    {"id": "c", "kind": "box", "label": "GROUP BY · HAVING", "sublabel": "group filter", "x": 440, "y": 570, "w": 340, "h": 120, "color": "purple", "dp": 0.36},
                ],
                "diagram_edges": [
                    {"from": "a", "to": "b", "label": "next", "color": "cyan", "dp": 0.16},
                    {"from": "b", "to": "c", "label": "next", "color": "purple", "dp": 0.32},
                ],
                "sticky_notes": [
                    {"title": "✅ INTERVIEW GOLD", "text": "FROM → WHERE → GROUP BY → HAVING → SELECT", "color": "emerald", "dp": 0.34},
                ],
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"SELECT pehle likha jata hai par SABSE BAAD chalta hai — yahi SQL execution order hai. {cta_note}",
            "visual_data": {
                "hud_pill": "7-STEP CHECKLIST",
                "headline_white": "SELECT last,",
                "headline_accent": "FROM pehle.",
                "accent_color": "amber",
                "diagram_nodes": [
                    {"id": "c1", "kind": "box", "label": "1 · FROM", "sublabel": "load rows", "x": 250, "y": 230, "w": 225, "h": 115, "color": "cyan", "dp": 0.08},
                    {"id": "c2", "kind": "diamond", "label": "GROUP BY", "sublabel": "make buckets", "x": 630, "y": 230, "w": 235, "h": 130, "color": "purple", "dp": 0.24},
                    {"id": "c3", "kind": "box", "label": "SELECT", "sublabel": "last step!", "x": 440, "y": 570, "w": 240, "h": 115, "color": "emerald", "dp": 0.40},
                ],
                "diagram_edges": [
                    {"from": "c1", "to": "c2", "label": "then", "color": "purple", "dp": 0.20},
                    {"from": "c2", "to": "c3", "label": "finally", "color": "emerald", "dp": 0.36},
                ],
                "sticky_notes": [
                    {"title": "💾 SAVE THIS", "text": "FROM first · SELECT last", "color": "amber", "dp": 0.42},
                ],
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "blueprint_whiteboard",
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "blueprint_whiteboard", topic=topic),
    }


def _fallback_wb_sql_where_having(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """SQL-aware Blueprint Whiteboard: the classic WHERE (rows) vs HAVING (groups) trap."""
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this blueprint!"
    scenes = [
        {
            "role": "hook",
            "sfx_cue": "punch_impact",
            "narration": "WHERE aur HAVING dekhne me same lagte hain — par interview me 99% log yahin fas jaate hain!",
            "visual_data": {
                "hud_pill": "THE COMMON TRAP",
                "headline_white": "WHERE vs HAVING —",
                "headline_accent": "same nahi hai!",
                "accent_color": "rose",
                "diagram_nodes": [
                    {"id": "h1", "kind": "box", "label": "WHERE", "sublabel": "rows pe chalta", "x": 250, "y": 230, "w": 230, "h": 115, "color": "cyan", "dp": 0.06},
                    {"id": "h2", "kind": "box", "label": "HAVING", "sublabel": "groups pe chalta", "x": 640, "y": 230, "w": 235, "h": 115, "color": "amber", "dp": 0.20},
                    {"id": "h3", "kind": "diamond", "label": "WHERE AVG() > ?", "sublabel": "ye ERROR deta hai!", "x": 445, "y": 570, "w": 350, "h": 135, "color": "rose", "dp": 0.36},
                ],
                "diagram_edges": [
                    {"from": "h1", "to": "h3", "label": "galat jagah", "color": "rose", "dp": 0.30},
                    {"from": "h2", "to": "h3", "label": "yahi sahi", "color": "emerald", "dashed": True, "dp": 0.42},
                ],
                "sticky_notes": [
                    {"title": "⚠️ INTERVIEW TRAP", "text": "WHERE me COUNT/AVG nahi chalta!", "color": "rose", "dp": 0.34},
                ],
            },
        },
        {
            "role": "solution",
            "sfx_cue": "pop_snap",
            "narration": "Rule simple hai — WHERE ROWS ko filter karta hai GROUP BY se pehle, aur HAVING GROUPS ko filter karta hai GROUP BY ke baad.",
            "visual_data": {
                "hud_pill": "ROW STAGE vs GROUP STAGE",
                "headline_white": "WHERE = rows,",
                "headline_accent": "HAVING = groups.",
                "accent_color": "cyan",
                "diagram_nodes": [
                    {"id": "r", "kind": "box", "label": "Rows", "sublabel": "raw table", "x": 250, "y": 220, "w": 210, "h": 110, "color": "blue", "dp": 0.06},
                    {"id": "w", "kind": "diamond", "label": "WHERE", "sublabel": "row filter ✅", "x": 610, "y": 220, "w": 220, "h": 130, "color": "cyan", "dp": 0.20},
                    {"id": "g", "kind": "cylinder", "label": "GROUPS", "sublabel": "GROUP BY result", "x": 250, "y": 550, "w": 235, "h": 120, "color": "purple", "dp": 0.36},
                    {"id": "h", "kind": "diamond", "label": "HAVING", "sublabel": "group filter ✅", "x": 610, "y": 550, "w": 220, "h": 130, "color": "amber", "dp": 0.50},
                ],
                "diagram_edges": [
                    {"from": "r", "to": "w", "label": "filter rows", "color": "cyan", "dp": 0.16},
                    {"from": "w", "to": "g", "label": "then group", "color": "purple", "dp": 0.30},
                    {"from": "g", "to": "h", "label": "filter groups", "color": "amber", "dp": 0.44},
                ],
                "sticky_notes": [
                    {"title": "📌 KEY RULE", "text": "WHERE pehle (rows) · HAVING baad me (groups)", "color": "amber", "dp": 0.46},
                ],
            },
        },
        {
            "role": "proof",
            "sfx_cue": "whoosh",
            "narration": "Dekho — 'salary > 50k' WHERE me, aur 'AVG(salary) > 90k' HAVING me. Aggregate filter hamesha HAVING me jaata hai.",
            "visual_data": {
                "hud_pill": "SAHI TARIKA",
                "headline_white": "Row filter WHERE,",
                "headline_accent": "aggregate HAVING.",
                "accent_color": "emerald",
                "diagram_nodes": [
                    {"id": "a", "kind": "box", "label": "WHERE salary > 50k", "sublabel": "row level", "x": 250, "y": 240, "w": 300, "h": 115, "color": "cyan", "dp": 0.06},
                    {"id": "b", "kind": "cylinder", "label": "GROUP BY dept", "sublabel": "buckets banao", "x": 640, "y": 240, "w": 280, "h": 120, "color": "purple", "dp": 0.22},
                    {"id": "c", "kind": "box", "label": "HAVING AVG > 90k", "sublabel": "group level", "x": 445, "y": 570, "w": 300, "h": 115, "color": "amber", "dp": 0.40},
                ],
                "diagram_edges": [
                    {"from": "a", "to": "b", "label": "rows pass", "color": "cyan", "dp": 0.18},
                    {"from": "b", "to": "c", "label": "groups filter", "color": "amber", "dp": 0.36},
                ],
                "sticky_notes": [
                    {"title": "✅ YAAD RAKHO", "text": "Aggregate (COUNT / AVG / SUM) = HAVING only!", "color": "emerald", "dp": 0.38},
                ],
            },
        },
        {
            "role": "cta",
            "sfx_cue": "success_chime",
            "narration": f"Bas itna yaad rakho — WHERE rows, HAVING groups. {cta_note}",
            "visual_data": {
                "hud_pill": "1-LINE ANSWER",
                "headline_white": "WHERE rows,",
                "headline_accent": "HAVING groups.",
                "accent_color": "amber",
                "diagram_nodes": [
                    {"id": "c1", "kind": "box", "label": "1 · WHERE", "sublabel": "filter ROWS", "x": 250, "y": 240, "w": 240, "h": 115, "color": "cyan", "dp": 0.08},
                    {"id": "c2", "kind": "cylinder", "label": "2 · GROUP BY", "sublabel": "make GROUPS", "x": 640, "y": 240, "w": 260, "h": 120, "color": "purple", "dp": 0.24},
                    {"id": "c3", "kind": "box", "label": "3 · HAVING", "sublabel": "filter GROUPS", "x": 445, "y": 570, "w": 260, "h": 115, "color": "amber", "dp": 0.40},
                ],
                "diagram_edges": [
                    {"from": "c1", "to": "c2", "label": "then", "color": "purple", "dp": 0.20},
                    {"from": "c2", "to": "c3", "label": "then", "color": "amber", "dp": 0.36},
                ],
                "sticky_notes": [
                    {"title": "💾 SAVE THIS", "text": "WHERE = rows · HAVING = groups", "color": "amber", "dp": 0.42},
                ],
                "footer_pill": cta_note,
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "blueprint_whiteboard",
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "blueprint_whiteboard", topic=topic),
    }


def _wb_topology_nodes_and_edges(
    arch: str,
    domain: str,
    topic: str,
    role: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """Builds topic-unique sketchy nodes, edges, icons & top_board tailored to any of the 25 Pillars & 1,040 Archetypes."""
    from core.studio_v31_catalog_220 import infer_topology_spec
    from core.studio_v31_domain_map import domain_default_payload

    spec = infer_topology_spec(arch)
    topo = spec.get("topology", "flow")
    dom_def = domain_default_payload(domain, topic)
    slabs = list(dom_def.get("slabs") or [])
    short_top = " ".join(str(topic or "Architecture").strip().split()[:4])

    _DOMAIN_ICONS = {
        "sql": ("postgres", "sql", "parquet", "redis"),
        "python": ("python", "fastapi", "redis", "pytest"),
        "ai": ("openai", "rag", "llm", "python"),
        "ml": ("pytorch", "ml", "cpu", "prometheus"),
        "de": ("kafka", "spark", "snowflake", "airflow"),
        "cloud": ("aws", "kubernetes", "docker", "terraform"),
        "system": ("nginx", "redis", "kafka", "postgres"),
        "algo": ("python", "cpu", "search", "emoji_trophy"),
        "security": ("shield", "lock", "aws_iam", "prometheus"),
        "frontend": ("react", "nextjs", "cloudflare", "playwright"),
        "backend_api": ("fastapi", "graphql", "redis", "postgres"),
        "sre": ("prometheus", "grafana", "docker", "kubernetes"),
        "os_hw": ("linux", "cpu", "hard_drive", "network"),
        "sap_erp": ("sap", "postgres", "api", "cloud"),
        "brand_eco": ("claude", "openai", "gemini", "snowflake"),
        "testing_qa": ("playwright", "pytest", "selenium", "grafana"),
        "mobile_edge": ("android", "apple", "cloud", "lock"),
        "devops_cicd": ("git", "docker", "kubernetes", "argocd"),
        "blockchain_web3": ("lock", "shield", "network", "sql"),
        "fintech_bfsi": ("bank", "lock", "kafka", "postgres"),
        "streaming_rt": ("kafka", "flink", "clickhouse", "redis"),
        "data_gov_mesh": ("snowflake", "dbt", "shield", "bigquery"),
        "networking": ("router", "nginx", "shield", "cloud"),
        "robotics_iot": ("cpu", "network", "cloud", "robot"),
    }
    ic0, ic1, ic2, ic3 = _DOMAIN_ICONS.get(domain, ("cloud", "server", "workflow", "sql"))

    def _slab_name(idx_s: int, fallback_s: str) -> Tuple[str, str]:
        if idx_s < len(slabs) and isinstance(slabs[idx_s], dict):
            return str(slabs[idx_s].get("name") or fallback_s)[:20], str(slabs[idx_s].get("sub") or "")[:24]
        return fallback_s[:20], ""

    l0, s0 = _slab_name(0, dom_def.get("source_label", "Ingress"))
    l1, s1 = _slab_name(1, dom_def.get("gate_label", "Core Engine"))
    l2, s2 = _slab_name(2, dom_def.get("left_label", "State Store"))
    l3, s3 = _slab_name(3, dom_def.get("right_label", "Verified Output"))

    arch_nice = arch.replace("_", " ").title()[:46]
    if any(k in topo for k in ("hub", "mesh", "ring", "star", "bus", "sequence")):
        nodes = [
            {"id": "n1", "kind": "cloud", "icon": ic0, "step": 1, "label": l0, "sublabel": s0 or "Ingress", "x": 220, "y": 195, "color": "cyan", "dp": 0.06},
            {"id": "n2", "kind": "shield" if domain in ("security", "fintech_bfsi", "cloud") else "diamond", "icon": ic1, "step": 2, "label": l1, "sublabel": s1 or "Verify Hub", "x": 760, "y": 240, "color": "amber", "dp": 0.20},
            {"id": "n3", "kind": "server", "icon": ic2, "step": 3, "label": l2, "sublabel": s2 or "Worker", "x": 240, "y": 545, "color": "purple", "dp": 0.34},
            {"id": "n4", "kind": "cylinder", "icon": ic3, "step": 4, "label": l3, "sublabel": s3 or "Committed", "x": 770, "y": 650, "color": "emerald", "dp": 0.48},
        ]
        edges = [
            {"from": "n1", "to": "n2", "label": "verify", "color": "cyan", "dp": 0.14},
            {"from": "n2", "to": "n3", "label": "dispatch", "color": "purple", "dashed": True, "dp": 0.28},
            {"from": "n2", "to": "n4", "label": "commit ✓", "color": "emerald", "dp": 0.42},
        ]
    elif any(k in topo for k in ("split", "race", "scale")):
        nodes = [
            {"id": "n1", "kind": "cloud", "icon": ic0, "step": 1, "label": short_top[:18], "sublabel": "Incoming Load", "x": 490, "y": 175, "color": "white", "dp": 0.06},
            {"id": "n2", "kind": "trash", "step": 2, "label": dom_def.get("left_label", "Naive Path")[:18], "sublabel": "High Latency ✗", "x": 240, "y": 590, "color": "rose", "dp": 0.22},
            {"id": "n3", "kind": "lock", "icon": ic2, "step": 3, "label": dom_def.get("right_label", "Fast Path")[:18], "sublabel": "Zero Lock ✓", "x": 760, "y": 590, "color": "emerald", "dp": 0.38},
        ]
        edges = [
            {"from": "n1", "to": "n2", "label": "slow path", "color": "rose", "dashed": True, "dp": 0.16},
            {"from": "n1", "to": "n3", "label": "fast path ✓", "color": "emerald", "dp": 0.32},
        ]
    elif any(k in topo for k in ("stack", "tree", "grid", "pipe", "pyramid", "layers")):
        nodes = [
            {"id": "n1", "kind": "bucket", "icon": ic0, "step": 1, "label": l0, "sublabel": s0 or "Stage 1 · Ingest", "x": 220, "y": 185, "color": "amber", "dp": 0.05},
            {"id": "n2", "kind": "queue", "icon": ic1, "step": 2, "label": l1, "sublabel": s1 or "Stage 2 · Process", "x": 750, "y": 250, "color": "cyan", "dp": 0.20},
            {"id": "n3", "kind": "server", "icon": ic2, "step": 3, "label": l2, "sublabel": s2 or "Stage 3 · Compute", "x": 240, "y": 560, "color": "purple", "dp": 0.35},
            {"id": "n4", "kind": "cylinder", "icon": ic3, "step": 4, "label": l3, "sublabel": s3 or "Stage 4 · Sink", "x": 770, "y": 650, "color": "emerald", "dp": 0.50},
        ]
        edges = [
            {"from": "n1", "to": "n2", "label": "stream", "color": "cyan", "dp": 0.15},
            {"from": "n2", "to": "n3", "label": "transform", "color": "purple", "dp": 0.30},
            {"from": "n3", "to": "n4", "label": "materialize", "color": "emerald", "dp": 0.44},
        ]
    elif any(k in topo for k in ("loop", "funnel", "orbit", "cycle")):
        nodes = [
            {"id": "n1", "kind": "box", "icon": ic0, "step": 1, "label": l0, "sublabel": s0 or "Plan & Embed", "x": 240, "y": 195, "color": "cyan", "dp": 0.06},
            {"id": "n2", "kind": "diamond", "icon": ic1, "step": 2, "label": l1, "sublabel": s1 or "Rerank / Eval", "x": 760, "y": 250, "color": "amber", "dp": 0.22},
            {"id": "n3", "kind": "shield", "icon": ic2, "step": 3, "label": l2, "sublabel": s2 or "Guard Output", "x": 500, "y": 620, "color": "emerald", "dp": 0.38},
        ]
        edges = [
            {"from": "n1", "to": "n2", "label": "retrieve", "color": "cyan", "dp": 0.16},
            {"from": "n2", "to": "n3", "label": "verify", "color": "emerald", "dp": 0.30},
            {"from": "n3", "to": "n1", "label": "reflect loop", "color": "amber", "dashed": True, "dp": 0.44},
        ]
    else:
        nodes = [
            {"id": "n1", "kind": "cloud", "icon": ic0, "step": 1, "label": l0, "sublabel": s0 or "Source", "x": 220, "y": 195, "color": "cyan", "dp": 0.05},
            {"id": "n2", "kind": "queue", "icon": ic1, "step": 2, "label": l1, "sublabel": s1 or "Buffer", "x": 520, "y": 410, "color": "amber", "dp": 0.20},
            {"id": "n3", "kind": "cylinder", "icon": ic3, "step": 3, "label": l2, "sublabel": s2 or "Store", "x": 790, "y": 640, "color": "emerald", "dp": 0.36},
        ]
        edges = [
            {"from": "n1", "to": "n2", "label": "ingest", "color": "cyan", "dp": 0.14},
            {"from": "n2", "to": "n3", "label": "commit ✓", "color": "emerald", "dp": 0.30},
        ]

    top_board = {
        "title": f"{short_top.upper()} · {domain.upper()}",
        "lines": [
            f"Archetype : {arch_nice}",
            f"Pipeline  : {l0} -> {l1}",
            f"Verified  : {l2} | {l3}",
        ],
        "highlights": [l0.split()[0], l1.split()[0], domain.upper()],
        "cloud_note": f"{topo.upper()} TOPOLOGY",
    }
    return nodes, edges, top_board


def _fallback_blueprint_whiteboard(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    # SQL topics get a topic-accurate SQL flow instead of generic boxes.
    if _is_sql_whiteboard_topic(topic):
        t_low = str(topic or "").lower()
        if "having" in t_low and ("where" in t_low or "vs" in t_low):
            return _fallback_wb_sql_where_having(topic, watermark, tone, cta_style, cta_keyword)
        return _fallback_wb_sql_execution_order(topic, watermark, tone, cta_style, cta_keyword)

    from core.studio_v31_domain_map import allowed_archetypes_for_domain, score_topic_pillars

    clean_topic = (topic.strip() or "Distributed Rate Limiter & Kafka Streaming")[:64]
    short_title = " ".join(clean_topic.split()[:4]) or "System"
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this blueprint!"

    ranked_pillars = score_topic_pillars(clean_topic)
    primary_domain = ranked_pillars[0][0] if ranked_pillars else "system"
    candidate_archs = allowed_archetypes_for_domain(primary_domain, clean_topic)
    picked_archs: List[str] = []
    for cand in candidate_archs:
        if cand not in picked_archs:
            picked_archs.append(cand)
        if len(picked_archs) >= 4:
            break
    while len(picked_archs) < 4:
        picked_archs.append(f"arch_stage_{len(picked_archs) + 1}")

    _short_hw = " ".join(clean_topic.split()[:2]) or primary_domain.upper()
    _arch_hl = " ".join(picked_archs[1].replace("_", " ").title().split()[:3])
    scene_specs = [
        ("hook", "punch_impact", "rose", f"बिना सही {short_title} architecture के load आने पर system bottleneck हो जाता है — देखो क्यों!", f"{_short_hw}:", "Naive Bottleneck!"),
        ("solution", "marker_scribble", "cyan", f"{primary_domain.upper()} blueprint में {picked_archs[1].replace('_', ' ')} pattern traffic और state को cleanly isolate करता है.", f"{_short_hw} ·", _arch_hl),
        ("analogy", "sticky_pop", "emerald", "हर layer अपने boundary व queue buffer के अंदर scale होती है — zero cascading failure!", "Isolated Layers,", "Zero Lock!"),
        ("cta", "success_chime", "amber", f"यही {short_title} blueprint interviews और production reviews में सबसे ज्यादा काम आता है — {cta_note}", "Master Blueprint:", "Production Ready!"),
    ]
    scenes: List[Dict[str, Any]] = []
    for idx_s, (role_s, sfx_s, acc_col, nar_s, hw, ha) in enumerate(scene_specs):
        arch_s = picked_archs[idx_s]
        nodes_s, edges_s, tb_s = _wb_topology_nodes_and_edges(arch_s, primary_domain, clean_topic, role_s)
        _st_note_text = (
            f"Isolate {short_title[:24]} tiers to stop cascading lockups!"
            if idx_s == 0 else
            (f"Uses {arch_s.replace('_', ' ')} inside {primary_domain.upper()} pillar!"
             if idx_s == 1 else
             f"Keep {nodes_s[-1]['label']} decoupled via async buffer.")
        )
        vd_s: Dict[str, Any] = {
            "archetype": arch_s,
            "pillar": primary_domain,
            "headline_white": hw,
            "headline_accent": ha,
            "accent_color": acc_col,
            "top_board": tb_s,
            "diagram_nodes": nodes_s,
            "diagram_edges": edges_s,
            "sticky_notes": [
                {
                    "title": f"📌 {primary_domain.upper()} RULE",
                    "text": _st_note_text[:72],
                    "color": "rose" if idx_s == 0 else ("mint" if idx_s == 2 else "amber"),
                    "dp": 0.42,
                }
            ],
        }
        if role_s == "cta":
            vd_s["footer_pill"] = cta_note
        scenes.append({"role": role_s, "sfx_cue": sfx_s, "narration": nar_s, "visual_data": vd_s})

    return {
        "topic": topic,
        "v2_engine": "blueprint_whiteboard",
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "blueprint_whiteboard", topic=topic),
    }


def _generate_v3_ide_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    from core.studio_v31_domain_map import score_topic_pillars

    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "live_ide")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this code tip!"
    primary_pillar = (score_topic_pillars(topic)[0][0] if score_topic_pillars(topic) else "python").upper()

    prompt = f"""You are Studio V3 Live IDE & SQL/Python Simulator Director.
Design ONE cohesive Theory + Live Code explainer reel JSON strictly tailored to topic: "{topic}" (Domain: {primary_pillar})
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

STRICT ACCURACY & READABILITY RULES (NON-NEGOTIABLE):
1. ZERO generic/unrelated code! Every table name, variable name, sample row, and assertion MUST directly demonstrate "{topic}".
2. KEEP CODE BIG & READABLE ON MOBILE: 4 to 6 short crisp lines ONLY, max 38 characters per line! Break long SQL/Python clauses cleanly across multiple lines.
3. 100% REAL EXECUTABLE SANDBOX CODE (our backend runs your code in Python 3.12 / SQLite 3!):
   - If `language == "sql"`: ALWAYS supply SQLite-compatible `setup_sql` (`CREATE TABLE ...; INSERT INTO ...`) with 3-5 realistic rows matching "{topic}", so `code_lines` executes live and outputs REAL table rows! Never invent fake output numbers!
   - If `language == "python"`: ALWAYS write standalone runnable pure-Python (using built-ins or `math`, `collections`, `functools`, `itertools`, `json`, `re`, `heapq`, `statistics`) OR define small realistic test fixtures inside `setup_py` so `code_lines` executes with `print(...)` and produces REAL terminal output! NEVER call undefined `db.fetch_*()` without defining a mock class/dict in `setup_py`!
4. DIRECTOR & NARRATION SYNC: Order `narration` so the first half explains `theory_points` + the focused line (`focus_lines`), and the second half uses action/result words (`run`, `output`, `result`, `rows`, `ms`, `fast`) when the cursor clicks `run_btn` and reveals the output drawer!

For EVERY scene's `visual_data`, provide:
- `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"emerald"|"amber"|"rose")
- `language`: "python" or "sql"
- `file_name`: e.g. "query.sql" or "app.py", `tab_secondary`
- `theory_title`: concise 4-7 word concept rule heading
- `theory_points`: exactly 2 crisp bullets (<75 chars each) explaining WHY & HOW under the hood
- `setup_sql`: (for SQL) runnable SQLite DDL+INSERT matching "{topic}"
- `setup_py`: (for Python) runnable minimal test fixture setup if needed
- `code_lines`: 4 to 6 crisp lines (<=38 chars each!)
- `focus_lines`: [1-based line numbers] highlighted & zoomed in during narration
- `line_status`: "error" for bug/slow/trap scenes, "active" for fix/proof scenes
- `diff_marks`: optional {{"2": "-", "3": "+"}}
- `ide_steps`: [{{"line": 2, "p": 0.14, "click": true}}, {{"target": "run_btn", "p": 0.48, "click": true}}]
- `callout`: {{"title": "⚠️ BUG"|"⚡ FIX"|"💡 RULE", "text": "crisp <50 char note", "line": 2, "color": "rose"|"emerald"|"amber", "delay_p": 0.20}}
- `output_drawer`: EITHER
  {{"mode": "sql_table", "title": "SQLITE SANDBOX RESULT", "metric": "running...", "metric_color": "emerald", "open_p": 0.50, "table": {{"headers": [...], "rows": [[...]]}}}}
  OR
  {{"mode": "terminal", "title": "PYTHON SANDBOX TRACE", "metric": "exit 0", "metric_color": "rose"|"emerald", "open_p": 0.50, "lines": ["$ ...", "✓ ..."]}}

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|problem|solution|edge_case|proof|cta", "sfx_cue": "punch_impact|key_tick|alert_ping|success_chime", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.35,
                timeout=20,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 3:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "live_ide", topic=topic)
    if len(norm) < 3:
        return None
    return {
        "topic": topic,
        "v2_engine": "live_ide",
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": norm,
    }


def _generate_v4_whiteboard_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    from core.studio_v31_domain_map import allowed_archetypes_for_domain, score_topic_pillars

    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "blueprint_whiteboard")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this blueprint!"

    ranked_pillars = score_topic_pillars(topic)
    primary_domain = ranked_pillars[0][0] if ranked_pillars else "system"
    candidate_archs = allowed_archetypes_for_domain(primary_domain, topic)[:28]

    prompt = f"""You are Studio V4 Blueprint Whiteboard Director (ByteByteGo / Excalidraw Dark Blueprint Paper Studio with ALL 25 Engineering Pillars & 1,040 Unique Archetypes).
Design ONE visually distinct, hand-drawn marker whiteboard reel JSON strictly matched to topic: "{topic}"
Detected Primary Pillar (out of 25): {primary_domain}
Recommended Unique Archetypes (from our 1,040 catalog — pick a DIFFERENT archetype per scene so visuals NEVER repeat identically!): {", ".join(candidate_archs)}
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

VISUAL DIVERSITY & BYTEBYTEGO WHITEBOARD RULES:
1. NEVER reuse the same 3 generic boxes across scenes or topics! Vary node `kind`, layout positions (x: 180..820, y: 170..640 spaced >=240 units apart), real internet `icon` queries (Iconify automatically fetches free SVG logos from the web — e.g. `"postgres"`, `"kafka"`, `"redis"`, `"kubernetes"`, `"docker"`, `"pytorch"`, `"openai"`, `"aws_s3"`, `"python"`, `"shield"`, `"lock"`, `"snowflake"`, `"spark"`, `"nginx"`, `"graphql"`), and `top_board` content!
2. Use all 10 Sketchy Shapes across `diagram_nodes.kind`: `"box"`, `"cylinder"`, `"bucket"`, `"cloud"`, `"server"`, `"lock"`, `"shield"`, `"trash"`, `"diamond"`, `"queue"`.
3. Include a crisp `top_board` on key explanation/code/architecture scenes:
   `{{"title": "short spec/query heading", "lines": ["2-3 clean lines of SQL/code/formula for {topic}"], "highlights": ["KEYWORD1", "KEYWORD2"], "cloud_note": "short speech-cloud bubble note"}}`
4. Use tactile whiteboard SFX cues on `sfx_cue`: `"marker_scribble"` (marker drawing box/arrow), `"sticky_pop"` (sticky note / cloud pop), `"punch_impact"`, `"alert_ping"`, `"success_chime"`.

For EVERY scene's `visual_data`, provide:
- `archetype`: distinct archetype name from the catalog above
- `pillar`: "{primary_domain}"
- `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"emerald"|"amber"|"rose"|"purple")
- Optional `top_board` (for SQL, code, formula, or system spec with highlighter keywords + `cloud_note`)
- `diagram_nodes`: 3 to 6 sketchy nodes: {{"id":"n1","kind":"cloud|server|cylinder|bucket|lock|shield|trash|diamond|queue|box","icon":"free-iconify-name","step":1,"label":"short name (max 18 chars)","sublabel":"concise detail (max 22 chars)","x":220,"y":220,"color":"cyan|emerald|amber|rose|purple","dp":0.06..0.55}}
- `diagram_edges`: 2 to 5 animated arrows: {{"from":"n1","to":"n2","label":"short tag (max 14 chars)","color":"cyan|amber|emerald|rose","dashed":false,"dp":0.16..0.65}}
- `sticky_notes`: 1 tilted red-pinned sticky callout bubble: {{"title":"📌 KEY RULE","text":"short 5-9 word insight","color":"amber|rose|mint","dp":0.42..0.7}}
- Optional `footer_pill` on the CTA scene.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|problem|solution|analogy|proof|cta", "sfx_cue": "punch_impact|marker_scribble|sticky_pop|alert_ping|success_chime", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=20,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 3:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "blueprint_whiteboard", topic=topic)
    if len(norm) < 3:
        return None
    return {
        "topic": topic,
        "v2_engine": "blueprint_whiteboard",
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": norm,
    }


def _build_dc_narration(
    kind: str,
    dept_name: str,
    spec_title: str,
    topic: str,
    voice: str,
    cta_note: str = "",
) -> str:
    v = str(voice or "").lower()
    t_low = str(topic or "").lower()
    short_top = " ".join(str(topic or "").strip().split()[:6])
    if "mr-in" in v or "marathi" in t_low:
        if kind == "fast_intro":
            return f"Data Center मधल्या {dept_name} मधल्या {spec_title} कडे बघा — {short_top} थेट ३ सेकंदात सुरू करूया!"
        if kind == "campus":
            return f"चला आज आपल्या Enterprise Data Center मध्ये जाऊया आणि थेट {dept_name} department मध्ये entry करूया."
        if kind == "desk":
            return f"इथे आपल्या {spec_title} यांच्या workstation वर बघूया की {short_top} हे काम प्रत्यक्षात कसं चालतं!"
        return f"अशा प्रकारे {dept_name} मधील {spec_title} काम करतात — {cta_note}"
    if "hi-in" in v or "hindi" in t_low or "hinglish" in t_low:
        if kind == "fast_intro":
            return f"Data Center के {dept_name} में {spec_title} के desk पर चलते हैं — आइए {short_top} सीधे शुरू करते हैं!"
        if kind == "campus":
            return f"चलो आज Enterprise Data Center के अंदर चलकर सीधे {dept_name} department में fly करते हैं."
        if kind == "desk":
            return f"ये हैं हमारे {spec_title} — आइए समझते हैं इस desk पर {short_top} का काम असल में कैसे होता है!"
        return f"इसी तरह {dept_name} के {spec_title} काम करते हैं — {cta_note}"
    if kind == "fast_intro":
        return f"Flying straight into our Data Center's {dept_name} desk ({spec_title}) — let's break down {short_top}!"
    if kind == "campus":
        return f"Welcome inside our Enterprise Data Center — let's fly straight into the {dept_name} department."
    if kind == "desk":
        return f"Meet our {spec_title} at their console — let's trace step by step how {short_top} works in production!"
    return f"And that is how the {spec_title} in {dept_name} runs production — {cta_note}"


def _generate_v5_datacenter_hybrid(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
    dc_travel_mode: str = "auto",
) -> Dict[str, Any]:
    """
    Fast Option B Hybrid Cinema Hand-off for Studio V5 Data Center & IT Park:
      Scene 1: Fast 1-scene Campus -> Dept -> Engineer Desk arrival (`campus_to_desk`)
      Scenes 2..N-1: Immediate Main Topic Deep-Dive (V3 Live IDE / V4 Blueprint Whiteboard / V2 Spatial Isometric)
      Scene N: Data Center Campus Zoom-Out + CTA
    """
    from core.studio_v5_datacenter import match_datacenter_specialist

    match = match_datacenter_specialist(topic, preferred_travel=dc_travel_mode)
    dept = match["department"]
    spec = match["specialist"]
    travel = match["travel_mode"]
    handoff = spec.get("handoff", "blueprint_whiteboard")
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Comment next department!"

    # Generate deep-dive body scenes using the matched specialist engine
    if handoff == "live_ide":
        inner_tl = _generate_v3_ide_llm(topic, tone, duration_mode, voice, watermark, audience_level, hook_style, cta_style, cta_keyword)
        if inner_tl is None:
            inner_tl = _fallback_live_ide(topic, watermark, tone, cta_style, cta_keyword)
    elif handoff == "spatial_isometric":
        inner_tl = _generate_v2_isometric_llm(topic, tone, duration_mode, voice, watermark, audience_level, hook_style, cta_style, cta_keyword)
        if inner_tl is None:
            inner_tl = _fallback_spatial_isometric(topic, watermark, tone, cta_style, cta_keyword)
    else:
        inner_tl = _generate_v4_whiteboard_llm(topic, tone, duration_mode, voice, watermark, audience_level, hook_style, cta_style, cta_keyword)
        if inner_tl is None:
            inner_tl = _fallback_blueprint_whiteboard(topic, watermark, tone, cta_style, cta_keyword)

    inner_scenes = list(inner_tl.get("scenes") or [])
    # Skip only generic chat interview hooks (`hook_chat`) & trailing CTA; keep real problem hooks so content starts at Scene 2!
    start_i = 1 if (inner_scenes and (inner_scenes[0].get("visual_data") or {}).get("scene_mode") == "hook_chat") else 0
    if len(inner_scenes) - start_i >= 3:
        body_scenes = inner_scenes[start_i:-1]
    else:
        body_scenes = inner_scenes[start_i:]

    fast_txt = _build_dc_narration("fast_intro", dept["full"], spec["title"], topic, voice, cta_note=cta_note)

    sc_intro = {
        "scene_id": 1,
        "role": "hook",
        "scene_tone": get_tone_profile(tone, role="hook", idx=0).get("key") or "auto_2026_director",
        "sfx_cue": "whoosh",
        "narration": fast_txt,
        "visual_type": "v5_datacenter_park",
        "routed_engine": f"Studio V5 Fast Fly-In ({travel.title()} → {spec['short']})",
        "art_style": "v2_midnight_navy",
        "backdrop": "v2_clean_canvas",
        "transition": "smooth_fade",
        "text_fx": "clean_hud",
        "visual_data": {
            "dc_mode": "campus_to_desk",
            "travel_mode": travel,
            "department": dept,
            "specialist": spec,
            "departments": match.get("departments"),
            "specialists": match.get("specialists"),
            "engineer_x": match["engineer_x"],
            "engineer_y": match["engineer_y"],
            "hud_pill": f"DATA CENTER · {dept['name']}",
            "headline_white": spec["short"],
            "headline_accent": "Live Desk.",
            "accent_color": dept["color"],
            "dialogue_text": fast_txt[:135],
            "watermark": watermark,
        },
        "actions": [],
        "_disable_actions_overlay": True,
        "_disable_camera_actions": True,
    }

    sc_outro = {
        "scene_id": 99,
        "role": "cta",
        "scene_tone": get_tone_profile(tone, role="cta", idx=len(body_scenes) + 1).get("key") or "whiteboard_analogy",
        "sfx_cue": "success_chime",
        "narration": _build_dc_narration("outro", dept["full"], spec["title"], topic, voice, cta_note=cta_note),
        "visual_type": "v5_datacenter_park",
        "routed_engine": "Studio V5 Data Center Zoom-Out",
        "art_style": "v2_midnight_navy",
        "backdrop": "v2_clean_canvas",
        "transition": "smooth_fade",
        "text_fx": "clean_hud",
        "visual_data": {
            "dc_mode": "campus_outro",
            "travel_mode": travel,
            "department": dept,
            "specialist": spec,
            "departments": match.get("departments"),
            "specialists": match.get("specialists"),
            "engineer_x": match["engineer_x"],
            "engineer_y": match["engineer_y"],
            "hud_pill": "IT PARK TOUR",
            "headline_white": "Complete",
            "headline_accent": f"{dept['name']}!",
            "accent_color": dept["color"],
            "option_a": f"{dept['icon']} {dept['name']}",
            "option_b": "🤖 AI / Data / Cloud",
            "footer_note": cta_note,
            "watermark": watermark,
        },
        "actions": [],
        "_disable_actions_overlay": True,
        "_disable_camera_actions": True,
    }

    combined = [sc_intro] + body_scenes + [sc_outro]
    for idx_c, sc in enumerate(combined, start=1):
        sc["scene_id"] = idx_c

    out_tl: Dict[str, Any] = {
        "topic": topic,
        "v2_engine": "datacenter_park",
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": combined,
    }
    if inner_tl.get("world_spec"):
        out_tl["world_spec"] = inner_tl["world_spec"]
    return out_tl


def _generate_v6_agent_loop_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "agent_loop")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this for your next system design!"

    prompt = f"""You are a Studio V6 "Cognitive Loop" Technical Explainer Director (Simple LLM vs Autonomous Agent).
Design ONE continuous 9:16 dark Snowflake-style storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

PARADIGM (CRITICAL): Contrast a LEFT linear pipeline "Simple LLM" (Prompt -> LLM -> Answer, single pass, dead-end) against a RIGHT cyclic "Autonomous Agent" state loop (Goal -> Reason/Plan -> Tool Call -> Observe -> Final Output) with a curved feedback arc from Observe back to Reason/Plan.
Show a visible FAILURE -> DIAGNOSIS -> SELF-CORRECTION beat: on Loop #1 the Tool Call fails (e.g. "429 Rate Limit"), the agent REFLECTS ("Missing filter -> Adjusting query"), then Loop #2 recovers to a verified Final Output.
Do NOT use infrastructure nodes (no factory_cube / balancer_bar / server_cluster / cylinder_store). Keep it purely cognitive/execution loop.

For EVERY scene's `visual_data` provide:
- `scene_mode`: "split_intro" | "llm_only" | "agent_loop" | "verdict" | "cta"
- `hud_pill`, `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"emerald"|"violet"|"amber")
- `question` (only for split_intro, a short hook question), `caption` (one crisp narration line, <=120 chars)
- `left_lane`: {{"title":"Simple LLM","sub":"Linear Pipeline","nodes":[{{"label":"Prompt","color":"cyan"}},{{"label":"LLM","color":"cyan"}},{{"label":"Answer","color":"slate"}}],"counter":"Calls: 1 · Memory: None · Loop: 0/0"}}
- `right_lane`: {{"title":"Autonomous Agent","sub":"Cyclic State Loop","nodes":[{{"label":"Goal","color":"emerald"}},{{"label":"Reason / Plan","color":"violet"}},{{"label":"Tool Call","color":"amber"}},{{"label":"Observe","color":"cyan"}},{{"label":"Final Output","color":"emerald"}}],"tool":"SQL"|"Search"|"API","fail_reason":"429 Rate Limit","reflect_text":"Missing filter -> Adjusting query","recovery_note":"Retrying with fallback","memory_label":"Memory: 2 items · +140 tok","max_calls":3}}
- `cta` (ONLY for the final "cta" scene): {{"label_b":"STEP #1","label_a":"STEP #2","option_b":"➡️ Simple LLM","option_a":"🔄 Autonomous Agent","footer_note":"{cta_note}"}}
Node labels MUST stay 1-3 words. Put full sentences only in `question` / `caption` / narration.

Scene arc: Scene 1 split_intro (hook question, balanced split) -> 1-2 llm_only scenes (linear dead-end) -> 1-3 agent_loop scenes (loop with failure + reflection + recovery) -> verdict (side-by-side payoff) -> final cta.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|misconception|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "agent_loop", topic=topic)
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "agent_loop",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": norm,
    }


def _fallback_agent_loop(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Deterministic 25s sample timeline (5 scenes) — never fails, doubles as the reference blueprint."""
    clean_topic = (topic.strip() or "Simple LLM vs Autonomous Agent")[:54]
    short = " ".join(clean_topic.split()[:5])
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this for your next system design!"

    left_lane = {
        "title": "Simple LLM",
        "sub": "Linear Pipeline",
        "nodes": [
            {"label": "Prompt", "color": "cyan"},
            {"label": "LLM", "color": "cyan"},
            {"label": "Answer", "color": "slate"},
        ],
        "counter": "Calls: 1 · Memory: None · Loop: 0/0",
    }
    right_lane = {
        "title": "Autonomous Agent",
        "sub": "Cyclic State Loop",
        "nodes": [
            {"label": "Goal", "color": "emerald"},
            {"label": "Reason / Plan", "color": "violet"},
            {"label": "Tool Call", "color": "amber"},
            {"label": "Observe", "color": "cyan"},
            {"label": "Final Output", "color": "emerald"},
        ],
        "tool": "SQL",
        "fail_reason": "429 Rate Limit",
        "reflect_text": "Missing filter → Adjusting query",
        "recovery_note": "Retrying with fallback",
        "memory_label": "Memory: 2 items · +140 tok",
        "max_calls": 3,
    }

    scenes = [
        {
            "role": "hook",
            "duration": 4.5,
            "sfx_cue": "punch_impact",
            "narration": f"Simple LLM आणि AI Agent — दोन्ही AI आहेत, पण {short} मध्ये फरक काय? चला सोप्या भाषेत समजून घेऊ.",
            "visual_data": {
                "scene_mode": "split_intro",
                "hud_pill": "AI AGENT vs LLM",
                "headline_white": "Simple LLM vs",
                "headline_accent": "AI Agent?",
                "accent_color": "cyan",
                "question": "Simple LLM vs AI Agent — फरक काय?",
                "caption": "दोन्ही AI आहेत, पण एक फक्त बोलतो, दुसरा काम करतो.",
                "left_lane": left_lane,
                "right_lane": right_lane,
            },
        },
        {
            "role": "misconception",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Simple LLM एकच pass करतो: प्रश्न दिला, उत्तर मिळालं, संपलं. चूक झाली तरी तो थांबतो — पुन्हा प्रयत्न नाही.",
            "visual_data": {
                "scene_mode": "llm_only",
                "hud_pill": "SIMPLE LLM",
                "headline_white": "फक्त एकच",
                "headline_accent": "Pass.",
                "accent_color": "cyan",
                "caption": "Prompt → LLM → Answer. बस. चूक झाली तरी dead-end.",
                "left_lane": left_lane,
                "right_lane": right_lane,
            },
        },
        {
            "role": "solution",
            "duration": 9.0,
            "sfx_cue": "alert_ping",
            "narration": "AI Agent मात्र loop करतो: goal घेतो, plan करतो, tool call करतो, result observe करतो आणि चूक आढळली तर स्वतः दुरुस्त करून पुन्हा प्रयत्न करतो.",
            "visual_data": {
                "scene_mode": "agent_loop",
                "hud_pill": "AUTONOMOUS AGENT",
                "headline_white": "Loop करून",
                "headline_accent": "Sudharta.",
                "accent_color": "violet",
                "caption": "Loop #1 fail → reflect → Loop #2 verified output.",
                "left_lane": left_lane,
                "right_lane": right_lane,
            },
        },
        {
            "role": "proof",
            "duration": 4.0,
            "sfx_cue": "success_chime",
            "narration": "म्हणून फरक साफ आहे — Simple LLM फक्त बोलतो, पण Agent सुधारून काम पूर्ण करतो.",
            "visual_data": {
                "scene_mode": "verdict",
                "hud_pill": "VERDICT",
                "headline_white": "LLM बोलतो,",
                "headline_accent": "Agent करतो.",
                "accent_color": "emerald",
                "caption": "LLM = Bolto · Agent = Karun Dakhavto & Sudharato.",
                "left_lane": left_lane,
                "right_lane": right_lane,
            },
        },
        {
            "role": "cta",
            "duration": 2.5,
            "sfx_cue": "whoosh",
            "narration": f"तुमच्या project साठी काय निवडाल? {cta_note}",
            "visual_data": {
                "scene_mode": "cta",
                "hud_pill": "YOUR CALL",
                "headline_white": "तुम्ही काय",
                "headline_accent": "निवडाल?",
                "accent_color": "amber",
                "caption": "तुमचा अनुभव comment मध्ये सांगा!",
                "left_lane": left_lane,
                "right_lane": right_lane,
                "cta": {
                    "label_b": "STEP #1",
                    "label_a": "STEP #2",
                    "option_b": "➡️ Simple LLM",
                    "option_a": "🔄 Autonomous Agent",
                    "footer_note": cta_note,
                },
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "agent_loop",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "agent_loop", topic=topic),
    }


def _generate_v7_cost_room_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "cost_room")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next LLM bill!"

    prompt = f"""You are a Studio V7 "Agent Cost & Latency Control Room" Director (observability / FinOps for AI agents).
Design ONE continuous 9:16 dark "control room" storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

PARADIGM (CRITICAL): Treat the AI agent as a metered service. Show a NAIVE agent (expensive + slow) vs an OPTIMIZED agent (cheap + fast) using a live cost meter, a token stack breakdown, a per-call ledger, a latency waterfall, and concrete optimization levers (prompt caching, history summarization, model routing + early exit).
Reference KPI (use these exact numbers unless the topic implies otherwise): Naive = $0.84/req, 8.2s, 6 LLM calls, 26.4k tok. Optimized = $0.24/req, 2.9s, 3 calls, 8.1k tok. Savings: -72% cost, -64% latency, 90% cache hit.
Do NOT draw architecture molecule/graph nodes. This is a FINANCE/OBSERVABILITY HUD, not a network diagram.

Allowed `scene_mode` values (pick per scene): "cost_hook" | "token_bloat_anatomy" | "call_bloat_ledger" | "anti_pattern_scan" | "cost_compare" | "fix_caching" | "fix_summarize" | "fix_route_earlyexit" | "latency_waterfall" | "verdict_savings" | "cta".

For EVERY scene's `visual_data` provide:
- `scene_mode`, `hud_pill`, `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"emerald"|"violet"|"amber"|"rose")
- `question` (only cost_hook), `caption` (one crisp narration line, <=120 chars)
- `naive`: {{"label":"NAIVE AGENT","cost":0.84,"cost_label":"$0.84","latency":8.2,"lat_label":"8.2s","calls":6,"tokens":"26.4k"}}
- `opt`: {{"label":"OPTIMIZED AGENT","cost":0.24,"cost_label":"$0.24","latency":2.9,"lat_label":"2.9s","calls":3,"tokens":"8.1k"}}
- `token_stack`: list of {{"label":"Chat History","tok":3200,"color":"amber"}}, {{"label":"System Prompt","tok":2200,"color":"violet"}}, {{"label":"Tool Schemas","tok":1800,"color":"cyan"}}, {{"label":"Few-Shot Examples","tok":1400,"color":"blue"}}, {{"label":"Actual Task","tok":240,"color":"emerald"}}
- `ledger`: list of {{"call":"#1","model":"GPT-4o","purpose":"Plan task","tok":"3.1k","cost":"$0.14","lat":"1.1s"}} (6 rows naive)
- `anti_patterns`: list of {{"title":"Full history har call","detail":"Same 8k context resend"}} (4 items)
- `waterfall`: list of {{"label":"TTFT","ms":480,"color":"cyan"}}, Tool Calls 1620/amber, Model Runs 3400/violet, Retries 2100/rose, Network 220/blue
- `lever`: ONLY for fix_* scenes: {{"title":"Prompt Caching","saving":"-58% cost","how":"...","from_label":"$0.14 / req","from_v":1.0,"to_label":"$0.06 / req","to_v":0.42,"color":"emerald"}}
- `savings`: {{"cost":"-72%","latency":"-64%","cache":"90%"}}
- `cta` (ONLY final cta scene): {{"label_b":"BEFORE","label_a":"AFTER","option_b":"❌ Naive Agent","option_a":"✅ Optimized Agent","footer_note":"{cta_note}"}}
Node/table labels MUST stay short. Put full sentences only in `question` / `caption` / narration.

Scene arc: cost_hook (split hero) -> token_bloat_anatomy -> call_bloat_ledger -> anti_pattern_scan -> cost_compare -> fix_caching -> fix_summarize -> fix_route_earlyexit -> latency_waterfall -> verdict_savings -> final cta.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|misconception|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "cost_room", topic=topic)
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "cost_room",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": norm,
    }


def _fallback_cost_room(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Deterministic 10-scene Cost & Latency Control Room timeline — never fails, doubles as the reference blueprint."""
    clean_topic = (topic.strip() or "AI Agent Cost & Latency")[:54]
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next LLM bill!"

    naive = {"label": "NAIVE AGENT", "cost": 0.84, "cost_label": "$0.84", "latency": 8.2, "lat_label": "8.2s", "calls": 6, "tokens": "26.4k"}
    opt = {"label": "OPTIMIZED AGENT", "cost": 0.24, "cost_label": "$0.24", "latency": 2.9, "lat_label": "2.9s", "calls": 3, "tokens": "8.1k"}
    token_stack = [
        {"label": "Chat History", "tok": 3200, "color": "amber"},
        {"label": "System Prompt", "tok": 2200, "color": "violet"},
        {"label": "Tool Schemas", "tok": 1800, "color": "cyan"},
        {"label": "Few-Shot Examples", "tok": 1400, "color": "blue"},
        {"label": "Actual Task", "tok": 240, "color": "emerald"},
    ]
    ledger = [
        {"call": "#1", "model": "GPT-4o", "purpose": "Plan task", "tok": "3.1k", "cost": "$0.14", "lat": "1.1s"},
        {"call": "#2", "model": "GPT-4o", "purpose": "Pick tool", "tok": "2.8k", "cost": "$0.12", "lat": "1.4s"},
        {"call": "#3", "model": "GPT-4o", "purpose": "Run tool", "tok": "2.2k", "cost": "$0.10", "lat": "0.9s"},
        {"call": "#4", "model": "GPT-4o", "purpose": "Self-critique", "tok": "3.6k", "cost": "$0.16", "lat": "1.3s"},
        {"call": "#5", "model": "GPT-4o", "purpose": "Retry (no fix)", "tok": "4.1k", "cost": "$0.18", "lat": "1.6s"},
        {"call": "#6", "model": "GPT-4o", "purpose": "Re-format", "tok": "2.0k", "cost": "$0.09", "lat": "0.7s"},
    ]
    anti = [
        {"title": "Full history हर call", "detail": "Same 8k context हर LLM call में resend"},
        {"title": "Over-powered model", "detail": "छोटे काम के लिए भी GPT-4o"},
        {"title": "Blind retry loop", "detail": "Fail होने पर बिना reason retry"},
        {"title": "No early exit", "detail": "Answer मिलने पर भी agent चलता रहा"},
    ]
    waterfall = [
        {"label": "TTFT", "ms": 480, "color": "cyan"},
        {"label": "Tool Calls", "ms": 1620, "color": "amber"},
        {"label": "Model Runs", "ms": 3400, "color": "violet"},
        {"label": "Retries", "ms": 2100, "color": "rose"},
        {"label": "Network", "ms": 220, "color": "blue"},
    ]
    savings = {"cost": "-72%", "latency": "-64%", "cache": "90%"}

    scenes = [
        {
            "role": "hook",
            "duration": 4.5,
            "sfx_cue": "punch_impact",
            "narration": "AI Agent का bill इतना ज़्यादा क्यों आता है? ना machine slow, ना infra — problem है token bloat और extra LLM calls. चलो meter पर देखते हैं.",
            "visual_data": {
                "scene_mode": "cost_hook",
                "hud_pill": "COST & LATENCY",
                "headline_white": "Agent bill",
                "headline_accent": "क्यों भारी?",
                "accent_color": "cyan",
                "question": f"AI Agent cost इतना ज़्यादा क्यों? — {clean_topic}",
                "caption": "Naive $0.84/req · 8.2s · 6 calls 😰",
                "naive": naive, "opt": opt,
            },
        },
        {
            "role": "misconception",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "99% tokens वही हैं जो हर call में फिर-फिर भेजे जाते हैं — chat history, system prompt, tool schemas. असली काम? बस 240 tokens.",
            "visual_data": {
                "scene_mode": "token_bloat_anatomy",
                "hud_pill": "TOKEN STACK",
                "headline_white": "90% tokens",
                "headline_accent": "सिर्फ़ waste",
                "accent_color": "amber",
                "caption": "History 3.2k + System 2.2k + Tools 1.8k … task बस 240 tok.",
                "token_stack": token_stack,
            },
        },
        {
            "role": "problem",
            "duration": 5.5,
            "sfx_cue": "alert_ping",
            "narration": "हर step पर एक नया LLM call. Plan, tool pick, critique, retry, format — 6 calls × full context = cost आसमान पर.",
            "visual_data": {
                "scene_mode": "call_bloat_ledger",
                "hud_pill": "CALL LEDGER",
                "headline_white": "6 calls",
                "headline_accent": "एक request में",
                "accent_color": "rose",
                "caption": "Call Ledger: #1→#6, हर call full context के साथ।",
                "ledger": ledger,
            },
        },
        {
            "role": "problem",
            "duration": 4.5,
            "sfx_cue": "alert_ping",
            "narration": "Anti-patterns जो bill बढ़ाते हैं: full history हर call, over-powered model, blind retry, और early exit का न होना।",
            "visual_data": {
                "scene_mode": "anti_pattern_scan",
                "hud_pill": "ANTI-PATTERNS",
                "headline_white": "Bill बढ़ाने",
                "headline_accent": "वाले patterns",
                "accent_color": "rose",
                "caption": "Scanner: 4 wasteful patterns flag किए गए।",
                "anti_patterns": anti,
            },
        },
        {
            "role": "proof",
            "duration": 4.5,
            "sfx_cue": "pop_snap",
            "narration": "Optimize करने पर क्या होता है? Cost, latency और calls — तीनों आधे से भी कम। Side-by-side देखो.",
            "visual_data": {
                "scene_mode": "cost_compare",
                "hud_pill": "NAIVE vs OPT",
                "headline_white": "आधे से",
                "headline_accent": "भी कम",
                "accent_color": "emerald",
                "caption": "Cost −72% · Latency −64% · Calls −50%",
                "naive": naive, "opt": opt,
            },
        },
        {
            "role": "solution",
            "duration": 4.5,
            "sfx_cue": "success_chime",
            "narration": "Fix #1 — Prompt Caching. Static prefix को cache करो, हर call पर सिर्फ़ बदला हुआ हिस्सा भेजो।",
            "visual_data": {
                "scene_mode": "fix_caching",
                "hud_pill": "FIX 01 · CACHING",
                "headline_white": "Cached prefix",
                "headline_accent": "सस्ता",
                "accent_color": "emerald",
                "caption": "$0.14 → $0.06 per request (cache hit).",
                "lever": {"title": "Prompt Caching", "saving": "-58% cost", "how": "System prompt + tool schemas cache karo — har call pe sirf delta bhejo.", "from_label": "$0.14 / req", "from_v": 1.0, "to_label": "$0.06 / req", "to_v": 0.42, "color": "emerald"},
            },
        },
        {
            "role": "solution",
            "duration": 4.5,
            "sfx_cue": "success_chime",
            "narration": "Fix #2 — History Summarization. पुरानी chat को एक छोटी summary में squash करो, context repeat बंद।",
            "visual_data": {
                "scene_mode": "fix_summarize",
                "hud_pill": "FIX 02 · SUMMARIZE",
                "headline_white": "History को",
                "headline_accent": "छोटा करो",
                "accent_color": "cyan",
                "caption": "History 3.2k → 0.9k tokens (-40%).",
                "lever": {"title": "History Summarization", "saving": "-40% tokens", "how": "Purani chat ko 1 short summary me squash karo — context repeat khatam.", "from_label": "History 3.2k tok", "from_v": 1.0, "to_label": "Summary 0.9k tok", "to_v": 0.28, "color": "cyan"},
            },
        },
        {
            "role": "solution",
            "duration": 4.5,
            "sfx_cue": "success_chime",
            "narration": "Fix #3 — Model Routing + Early Exit. आसान step छोटे model से, और जवाब मिलते ही loop बंद।",
            "visual_data": {
                "scene_mode": "fix_route_earlyexit",
                "hud_pill": "FIX 03 · ROUTING",
                "headline_white": "छोटा model +",
                "headline_accent": "Early exit",
                "accent_color": "violet",
                "caption": "6 calls (GPT-4o) → 3 calls (mini).",
                "lever": {"title": "Model Routing + Early Exit", "saving": "-52% calls", "how": "Easy step → chhota model; answer milte hi loop band karo.", "from_label": "6 calls · GPT-4o", "from_v": 1.0, "to_label": "3 calls · mini", "to_v": 0.5, "color": "violet"},
            },
        },
        {
            "role": "proof",
            "duration": 4.5,
            "sfx_cue": "pop_snap",
            "narration": "Latency कहाँ जाती है? TTFT, tool calls, model runs, retries — waterfall में साफ़ दिखता है सबसे बड़ा culprit retries हैं.",
            "visual_data": {
                "scene_mode": "latency_waterfall",
                "hud_pill": "LATENCY WATERFALL",
                "headline_white": "Time कहाँ",
                "headline_accent": "जाता है?",
                "accent_color": "cyan",
                "caption": "8.2s breakdown — retries सबसे भारी।",
                "waterfall": waterfall,
            },
        },
        {
            "role": "cta",
            "duration": 3.5,
            "sfx_cue": "whoosh",
            "narration": f"तीनों fix लगाते हो तो bill $0.84 से $0.24 — 72% कम! अपने agent में caching, summary और routing आज ही करो. {cta_note}",
            "visual_data": {
                "scene_mode": "cta",
                "hud_pill": "VERDICT · SAVINGS",
                "headline_white": "72% cost",
                "headline_accent": "बचाओ",
                "accent_color": "emerald",
                "caption": "Cache 90% hit · History squash · Early exit.",
                "naive": naive, "opt": opt,
                "savings": savings,
                "cta": {"label_b": "BEFORE", "label_a": "AFTER", "option_b": "❌ Naive Agent", "option_a": "✅ Optimized Agent", "footer_note": cta_note},
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "cost_room",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "cost_room", topic=topic),
    }


def _generate_v8_batch_cycle_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "batch_cycle")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next nightly batch!"

    prompt = f"""You are a Studio V8 "SOD·BOD·EOD Batch Cycle Control Room" Director (BFSI / banking data-engineering).
Design ONE continuous 9:16 dark "batch control room" storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

PARADIGM (CRITICAL): Treat the nightly batch as a control room. Show the BATCH WINDOW countdown (22:00 -> 06:00), SOD/BOD/EOD clock anatomy, business-date vs calendar-date, a DEPENDENCY DAG topology (jobs -> tasks), the CRITICAL PATH vs SLACK, trigger types (time/file/event), a data-lineage gate, the SLA window, failure anatomy, a recovery playbook (retry + backoff + idempotency + backfill), reconciliation (matched vs breaks), orchestrator compare (legacy cron vs modern DAG), and a batch waterfall Gantt.
Reference KPI (use these exact numbers unless the topic implies otherwise): Window 22:00->06:00 = 480min. Critical path 5h20m (320min), slack 2h40m (160min). Jobs ~6,000. Naive failure risk "1 in 4" -> Optimized "0". Streams 6 -> 24. Lineage: Trade 12.4M -> Positions 1.2M -> Valuation 1.2M -> PnL 1.2M -> GL Post 48k. Reconciliation matched 1,198,402 / breaks 3 / 99.999%.
Do NOT draw a generic server/network diagram. This is a BATCH SCHEDULING + DAG control room.

Allowed `scene_mode` values (pick per scene): "cycle_hook" | "clock_anatomy" | "business_date" | "dag_topology" | "critical_path" | "triggers" | "dependency_gate" | "sla_window" | "failure_anatomy" | "recovery_playbook" | "reconciliation" | "orchestrator_compare" | "batch_waterfall" | "verdict_cta".

For EVERY scene's `visual_data` provide:
- `scene_mode`, `hud_pill`, `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"slate"|"blue"|"emerald"|"violet"|"amber"|"rose")
- `question` (only cycle_hook), `caption` (one crisp narration line, <=120 chars)
- `window`: {{"start":"22:00","end":"06:00","mins":480}}
- `path`: {{"mins":320,"label":"5h 20m"}} | `slack`: {{"mins":160,"label":"2h 40m"}}
- `jobs`:"6,000", `naive_risk`:"1 in 4", `opt_risk`:"0", `streams`:"6 → 24"
- `dag_nodes`: list of {{"id":"extract","label":"Extract","sub":"feeds","x":90,"y":440,"w":170}} (9 nodes; ids: extract, stage, reference, trade, positions, valuation, report, pnl, glpost)
- `dag_edges`: list of {{["extract","stage"]}} pairs (11 edges) and `critical`: ["trade","positions","valuation","glpost"]
- `lineage`: list of {{"label":"Trade","count":"12.4M","color":"blue"}} (Trade 12.4M -> GL Post 48k)
- `triggers`: list of {{"icon":"T","label":"Time / Cron","sub":"next fire 22:00:00","color":"cyan","on":true}} (Time/File/Event)
- `failures`: list of {{"label":"Late MT file","sev":0.90,"color":"rose"}} (6 items)
- `backoff`: [1,2,4,8,16]
- `recon`: {{"matched":"1,198,402","breaks":"3","pct":"99.999%"}}
- `compare`: list of {{"label":"shell chaining","old":0.20,"new":0.95}} (4 rows)
- `gantt`: list of {{"label":"Extract","x":2,"w":26,"color":"blue","crit":false}} (6 bars)
- `kpis`: list of [["Window","480m"],["Jobs","6,000"],["Open","06:00"]]
- `cta` (ONLY final verdict/cta scene): {{"label_b":"BEFORE","label_a":"AFTER","option_b":"❌ Legacy Cron","option_a":"✅ Optimized DAG","footer_note":"{cta_note}"}}
Node/table labels MUST stay short. Put full sentences only in `question` / `caption` / narration.

Scene arc: cycle_hook (split hero + countdown) -> clock_anatomy -> business_date -> dag_topology -> critical_path -> triggers -> dependency_gate -> sla_window -> failure_anatomy -> recovery_playbook -> reconciliation -> orchestrator_compare -> batch_waterfall -> verdict_cta.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|misconception|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "batch_cycle", topic=topic)
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "batch_cycle",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": norm,
    }


def _fallback_batch_cycle(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Deterministic 14-scene SOD·BOD·EOD Batch Cycle Control Room timeline — never fails, doubles as the reference blueprint."""
    clean_topic = (topic.strip() or "SOD, BOD Aur EOD Batch Processing Cycles")[:54]
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next nightly batch!"

    window = {"start": "22:00", "end": "06:00", "mins": 480}
    path = {"mins": 320, "label": "5h 20m"}
    slack = {"mins": 160, "label": "2h 40m"}
    dag_nodes = [
        {"id": "extract", "label": "Extract", "sub": "feeds", "x": 90, "y": 440, "w": 170},
        {"id": "stage", "label": "Stage", "sub": "files", "x": 455, "y": 440, "w": 170},
        {"id": "reference", "label": "Reference", "sub": "prices", "x": 820, "y": 440, "w": 170},
        {"id": "trade", "label": "Trade", "sub": "capture", "x": 90, "y": 730, "w": 170},
        {"id": "positions", "label": "Positions", "sub": "netting", "x": 455, "y": 730, "w": 170},
        {"id": "valuation", "label": "Valuation", "sub": "marks", "x": 820, "y": 730, "w": 170},
        {"id": "report", "label": "Report", "sub": "BD scope", "x": 90, "y": 1020, "w": 170},
        {"id": "pnl", "label": "PnL", "sub": "attrib", "x": 455, "y": 1020, "w": 170},
        {"id": "glpost", "label": "GL Post", "sub": "ledger", "x": 820, "y": 1020, "w": 170},
    ]
    dag_edges = [
        ["extract", "stage"], ["extract", "trade"], ["stage", "reference"],
        ["trade", "positions"], ["positions", "reference"], ["positions", "valuation"],
        ["positions", "pnl"], ["valuation", "glpost"], ["pnl", "glpost"],
        ["trade", "report"], ["report", "pnl"],
    ]
    critical = ["trade", "positions", "valuation", "glpost"]
    lineage = [
        {"label": "Trade", "count": "12.4M", "color": "blue"},
        {"label": "Positions", "count": "1.2M", "color": "cyan"},
        {"label": "Valuation", "count": "1.2M", "color": "violet"},
        {"label": "PnL", "count": "1.2M", "color": "amber"},
        {"label": "GL Post", "count": "48k", "color": "emerald"},
    ]
    triggers = [
        {"icon": "T", "label": "Time / Cron", "sub": "next fire 22:00:00", "color": "cyan", "on": True},
        {"icon": "F", "label": "File Sensor", "sub": "waiting · MT feed", "color": "amber", "on": False},
        {"icon": "E", "label": "Event", "sub": "upstream success", "color": "violet", "on": False},
    ]
    failures = [
        {"label": "Late MT file", "sev": 0.90, "color": "rose"},
        {"label": "Stuck sensor", "sev": 0.80, "color": "rose"},
        {"label": "Straggler task", "sev": 0.60, "color": "amber"},
        {"label": "DB contention", "sev": 0.50, "color": "amber"},
        {"label": "Non-idempotent rerun", "sev": 0.70, "color": "violet"},
        {"label": "No timeout guard", "sev": 0.45, "color": "amber"},
    ]
    backoff = [1, 2, 4, 8, 16]
    recon = {"matched": "1,198,402", "breaks": "3", "pct": "99.999%"}
    compare = [
        {"label": "shell chaining", "old": 0.20, "new": 0.95},
        {"label": "declared deps", "old": 0.25, "new": 0.90},
        {"label": "auto-retry", "old": 0.20, "new": 0.90},
        {"label": "backfill by date", "old": 0.15, "new": 0.85},
    ]
    gantt = [
        {"label": "Extract", "x": 2, "w": 26, "color": "blue", "crit": False},
        {"label": "Stage", "x": 12, "w": 22, "color": "cyan", "crit": False},
        {"label": "Valuation", "x": 32, "w": 30, "color": "violet", "crit": True},
        {"label": "PnL", "x": 50, "w": 22, "color": "amber", "crit": False},
        {"label": "GL Post", "x": 60, "w": 24, "color": "emerald", "crit": True},
        {"label": "Report", "x": 72, "w": 26, "color": "slate", "crit": False},
    ]

    scenes = [
        {
            "role": "hook",
            "duration": 4.5,
            "sfx_cue": "punch_impact",
            "narration": "Raat 10 baje se subah 6 baje tak chalne wala nightly batch — bank ka poora day close isi window me hota hai. SOD, BOD aur EOD kaise chalte hain, chalo control room se dekhte hain.",
            "visual_data": {
                "scene_mode": "cycle_hook",
                "hud_pill": "BATCH WINDOW · LIVE",
                "headline_white": "Nightly batch",
                "headline_accent": "ka control room",
                "accent_color": "cyan",
                "question": f"Nightly batch itna bada kyun? — {clean_topic}",
                "caption": "Window 22:00 → 06:00 · 480 min · ~6,000 jobs",
                "window": window, "path": path, "slack": slack,
                "jobs": "6,000", "naive_risk": "1 in 4", "opt_risk": "0", "streams": "6 → 24",
            },
        },
        {
            "role": "misconception",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "EOD sirf ek job nahi — ek chain hai. EOD day ka data close karta hai, SOD naya din open karta hai, aur BOD business ke liye books taiyaar karta hai.",
            "visual_data": {
                "scene_mode": "clock_anatomy",
                "hud_pill": "SOD · BOD · EOD",
                "headline_white": "Teen cycle",
                "headline_accent": "ek din me",
                "accent_color": "violet",
                "caption": "EOD 22:00 · SOD/BOD 06:00 · 24h cycle",
                "window": window, "path": path,
            },
        },
        {
            "role": "misconception",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Sabse bada confusion — business date aur calendar date ka. Cut-off ke baad ka data next business date pe jaata hai, calendar date pe nahi.",
            "visual_data": {
                "scene_mode": "business_date",
                "hud_pill": "BUSINESS DATE",
                "headline_white": "Business date ≠",
                "headline_accent": "calendar date",
                "accent_color": "amber",
                "caption": "BD 06-14 · CD 06-13 · cut-off 21:45",
                "window": window,
            },
        },
        {
            "role": "problem",
            "duration": 5.5,
            "sfx_cue": "alert_ping",
            "narration": "6,000 jobs randomly nahi chalte — ek dependency DAG me hain. Extract se Trade, Trade se Positions, Positions se Valuation, aur phir GL Post.",
            "visual_data": {
                "scene_mode": "dag_topology",
                "hud_pill": "DEPENDENCY DAG",
                "headline_white": "6,000 jobs",
                "headline_accent": "ek order me",
                "accent_color": "cyan",
                "caption": "DAG: Extract → Trade → Positions → Valuation → GL",
                "dag_nodes": dag_nodes, "dag_edges": dag_edges, "critical": critical,
                "jobs": "6,000",
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Poora DAG ek saath nahi chalta. Sabse lamba chain — critical path — 5 ghante 20 minute leta hai. Baaki jobs ke paas 2h 40m ka slack hota hai.",
            "visual_data": {
                "scene_mode": "critical_path",
                "hud_pill": "CRITICAL PATH",
                "headline_white": "5h 20m",
                "headline_accent": "longest chain",
                "accent_color": "rose",
                "caption": "Critical path 320m · slack 160m",
                "path": path, "slack": slack,
                "dag_nodes": dag_nodes, "dag_edges": dag_edges, "critical": critical,
            },
        },
        {
            "role": "problem",
            "duration": 5.0,
            "sfx_cue": "alert_ping",
            "narration": "Job kab chale — teen tarah ke triggers: time ya cron, file sensor jaise MT file aa jaaye, ya upstream event success. Inhi ke bina batch start nahi hota.",
            "visual_data": {
                "scene_mode": "triggers",
                "hud_pill": "TRIGGERS",
                "headline_white": "Time · File",
                "headline_accent": "· Event",
                "accent_color": "violet",
                "caption": "Cron fire 22:00 · file sensor waiting · event on upstream",
                "triggers": triggers,
            },
        },
        {
            "role": "problem",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Data lineage mein ek gate — Trade 12.4M records se shuru, Positions, Valuation, PnL se hokar GL Post me sirf 48,000 postings banti hain.",
            "visual_data": {
                "scene_mode": "dependency_gate",
                "hud_pill": "LINEAGE GATE",
                "headline_white": "12.4M →",
                "headline_accent": "48k GL",
                "accent_color": "blue",
                "caption": "Trade 12.4M → GL Post 48k",
                "lineage": lineage,
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "SLA window 480 minute ki hai, critical path 320 minute leta hai — matlab 67% window use hoti hai. Agar ye number 100% paar kare, batch breach.",
            "visual_data": {
                "scene_mode": "sla_window",
                "hud_pill": "SLA WINDOW",
                "headline_white": "67% window",
                "headline_accent": "used",
                "accent_color": "amber",
                "caption": "Window 480m · path 320m · 67% used",
                "window": window, "path": path, "slack": slack,
            },
        },
        {
            "role": "problem",
            "duration": 5.0,
            "sfx_cue": "alert_ping",
            "narration": "Batch fail kyun hota hai? Late MT file, stuck sensor, straggler task, DB contention — aur sabse khatarnak, non-idempotent rerun jo double post kar deta hai.",
            "visual_data": {
                "scene_mode": "failure_anatomy",
                "hud_pill": "FAILURE MODES",
                "headline_white": "6 common",
                "headline_accent": "failures",
                "accent_color": "rose",
                "caption": "Top risk: late MT file · risk HIGH",
                "failures": failures,
            },
        },
        {
            "role": "solution",
            "duration": 5.5,
            "sfx_cue": "success_chime",
            "narration": "Recovery playbook: smart retry with exponential backoff 1 se 16 minute, idempotency key taaqi double post na ho, aur business-date backfill se sirf ek din dobara chale.",
            "visual_data": {
                "scene_mode": "recovery_playbook",
                "hud_pill": "RECOVERY PLAYBOOK",
                "headline_white": "Retry + backoff",
                "headline_accent": "+ idempotency",
                "accent_color": "emerald",
                "caption": "Backoff 1→16m · 3 retries · idem keys",
                "backoff": backoff, "failures": failures,
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Batch ke baad reconciliation — 1,198,402 records matched, sirf 3 breaks. 99.999% accuracy, aur wahi 3 breaks human review ke liye flag.",
            "visual_data": {
                "scene_mode": "reconciliation",
                "hud_pill": "RECONCILIATION",
                "headline_white": "99.999%",
                "headline_accent": "matched",
                "accent_color": "emerald",
                "caption": "Matched 1,198,402 · breaks 3 · 99.999%",
                "recon": recon,
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Purana tareeka — shell scripts chain — 1 in 4 baar fail. Naya DAG orchestrator declared dependencies ke saath 0 breaches deta hai.",
            "visual_data": {
                "scene_mode": "orchestrator_compare",
                "hud_pill": "CRON vs DAG",
                "headline_white": "1 in 4 →",
                "headline_accent": "zero breach",
                "accent_color": "cyan",
                "caption": "Legacy cron vs modern DAG · 4 wins",
                "compare": compare, "naive_risk": "1 in 4", "opt_risk": "0", "streams": "6 → 24",
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Poori batch window ek waterfall — Extract se Stage, Valuation, PnL, GL Post, Report. Critical bars red me dikhte hain, overlap se time bachta hai.",
            "visual_data": {
                "scene_mode": "batch_waterfall",
                "hud_pill": "BATCH WATERFALL",
                "headline_white": "Window ka",
                "headline_accent": "poora map",
                "accent_color": "violet",
                "caption": "6 jobs · window 480m · overlap parallel",
                "gantt": gantt, "window": window, "jobs": "6,000",
            },
        },
        {
            "role": "cta",
            "duration": 3.8,
            "sfx_cue": "whoosh",
            "narration": f"Toh SOD, BOD aur EOD sirf jobs nahi — ek disciplined control room hai. Legacy cron chhodo, declared DAG, retry aur backfill apnao. {cta_note}",
            "visual_data": {
                "scene_mode": "verdict_cta",
                "hud_pill": "VERDICT · BATCH",
                "headline_white": "Zero breach",
                "headline_accent": "batch window",
                "accent_color": "emerald",
                "caption": "Path 320m · breach 0 · streams 6 → 24",
                "path": path, "slack": slack, "window": window,
                "naive_risk": "1 in 4", "opt_risk": "0", "streams": "6 → 24", "jobs": "6,000",
                "cta": {"label_b": "BEFORE", "label_a": "AFTER", "option_b": "❌ Legacy Cron", "option_a": "✅ Optimized DAG", "footer_note": cta_note},
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "batch_cycle",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "batch_cycle", topic=topic),
    }


def _generate_v9_vibe_coding_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "vibe_coding")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next build!"

    prompt = f"""You are a Studio V9 "Vibe Coding Step-by-Step Studio" Director.
Design ONE continuous 9:16 dark "vibe coding control room" storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

PARADIGM (CRITICAL): Vibe coding = prompt se app banane ka disciplined process — NOT chaos.
Show: idea -> prompt -> AI IDE (Cursor) / agent (Claude Code) / git (GitHub) -> blueprint & PRD pehle ->
generate in small steps -> test -> ship. Then show the TRAP (spaghetti + missing git checkpoint -> bugs multiply),
the guard-rails (context files .cursorrules/CLAUDE.md, root-cause debug prompt, rules checklist),
a vibe-vs-traditional comparison, a before/after refactor, and a final verdict CTA.
Reference KPIs (use unless topic implies otherwise): Idea->App 15 min. Prompt chain small steps. Spaghetti = 0 if git checkpoints + small prompts used.

Allowed `scene_mode` values (pick per scene): "hero_hook" | "prompt_flow" | "blueprint_prd" | "tool_stack" | "step_timeline" | "checkpoint_tree" | "spaghetti_trap" | "context_files" | "debug_compare" | "vibe_vs_traditional" | "rules_checklist" | "before_after" | "verdict_cta".

For EVERY scene's `visual_data` provide:
- `scene_mode`, `hud_pill`, `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"slate"|"blue"|"emerald"|"violet"|"amber"|"rose")
- `question` (only hero_hook), `caption` (one crisp narration line, <=120 chars)
- `prompt_cards`: list of {{"label":"PRD likho","sub":"scope + features"}} (only prompt_flow; 3 items)
- `tools`: list of {{"name":"Cursor","sub":"AI IDE · inline edit","color":"cyan"}} (only tool_stack; 3 items)
- `steps`: list of {{"label":"Idea","sub":"1 min"}} (only step_timeline; 5 items)
- `checkpoints`: list of {{"label":"init","color":"slate"}} (only checkpoint_tree; 5 items)
- `bugs`: list of {{"label":"New Bug #1"}} (only spaghetti_trap; 3 items)
- `context_files`: list of {{"name":".cursorrules","lines":["stack: Next.js + TS","style: clean + tests","never: rm -rf"]}} (only context_files; 2 items)
- `compare`: list of {{"label":"Speed","old":0.30,"new":0.95}} (only vibe_vs_traditional; 4 rows)
- `rules`: list of strings (only rules_checklist; 5 items)
- `before_items` / `after_items`: list of strings (only before_after; 4 each)
- `metrics`: list of [["15m","IDEA→APP"],["1","PROMPT CHAIN"],["0","SPAGHETTI"]] (only verdict_cta; 3 items)
- `cta` (ONLY verdict_cta): {{"label_b":"TRAP","label_a":"FLOW","option_b":"❌ Spaghetti","option_a":"✅ Vibe Coding","footer_note":"{cta_note}"}}
Card labels MUST stay short. Put full sentences only in `question` / `caption` / narration.

Scene arc: hero_hook -> prompt_flow -> blueprint_prd -> tool_stack -> step_timeline -> checkpoint_tree -> spaghetti_trap -> context_files -> debug_compare -> vibe_vs_traditional -> rules_checklist -> before_after -> verdict_cta.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|misconception|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "vibe_coding", topic=topic)
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "vibe_coding",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": norm,
    }


def _fallback_vibe_coding(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Deterministic 13-scene Vibe Coding Step-by-Step Studio timeline — never fails, doubles as the reference blueprint."""
    clean_topic = (topic.strip() or "Vibe Coding Step-by-Step")[:54]
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next build!"

    prompt_cards = [
        {"label": "PRD likho", "sub": "scope + features"},
        {"label": "Blueprint banao", "sub": "files + flow"},
        {"label": "Phir code maango", "sub": "small steps"},
    ]
    tools = [
        {"name": "Cursor", "sub": "AI IDE · inline edit", "color": "cyan"},
        {"name": "Claude Code", "sub": "CLI agent · repo-wide", "color": "violet"},
        {"name": "GitHub", "sub": "checkpoints · PRs", "color": "slate"},
    ]
    steps = [
        {"label": "Idea", "sub": "1 min"},
        {"label": "Prompt", "sub": "3 min"},
        {"label": "Generate", "sub": "6 min"},
        {"label": "Test", "sub": "3 min"},
        {"label": "Ship", "sub": "2 min"},
    ]
    checkpoints = [
        {"label": "init", "color": "slate"},
        {"label": "prd.md", "color": "cyan"},
        {"label": "feat/auth", "color": "blue"},
        {"label": "fix/bug", "color": "amber"},
        {"label": "release", "color": "emerald"},
    ]
    bugs = [{"label": "New Bug #1"}, {"label": "New Bug #2"}, {"label": "New Bug #3"}]
    context_files = [
        {"name": ".cursorrules", "lines": ["stack: Next.js + TS", "style: clean + tests", "never: rm -rf"]},
        {"name": "CLAUDE.md", "lines": ["run: pnpm dev", "tone: concise", "rules: small prompts"]},
    ]
    compare = [
        {"label": "Speed", "old": 0.30, "new": 0.95},
        {"label": "Safety", "old": 0.85, "new": 0.55},
        {"label": "Cost", "old": 0.35, "new": 0.80},
        {"label": "Prod scale", "old": 0.90, "new": 0.60},
    ]
    rules = [
        "Pehle blueprint & PRD",
        "Small prompts rakho",
        "Git checkpoint har step",
        "Context file (.cursorrules)",
        "Root-cause prompt, error paste nahi",
    ]
    before_items = ["1 file, 500 lines", "no tests", "hidden side-effects", "breaks on change"]
    after_items = ["modules split", "tests cover", "pure functions", "safe to change"]
    metrics = [["15m", "IDEA→APP"], ["1", "PROMPT CHAIN"], ["0", "SPAGHETTI"]]

    scenes = [
        {
            "role": "hook",
            "duration": 4.6,
            "sfx_cue": "punch_impact",
            "narration": "Sirf prompt likha — aur 15 minute me ek working app ban gayi. Ye hai vibe coding. Par rukna, sirf prompt maarna kaafi nahi — ek disciplined step-by-step process chahiye.",
            "visual_data": {
                "scene_mode": "hero_hook",
                "hud_pill": "VIBE CODING · LIVE",
                "headline_white": "Prompt se",
                "headline_accent": "working app",
                "accent_color": "cyan",
                "question": f"Vibe coding kya hai? — {clean_topic} sirf prompt se app ban jaati hai?",
                "caption": "Idea → App · 15 min · AI likhta hai, tum direct karte ho",
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Vibe coding ka real flow ye hai: pehle PRD likho, phir blueprint banao, aur phir chhote chhote prompts me code maango. Bade prompt se spaghetti banti hai.",
            "visual_data": {
                "scene_mode": "prompt_flow",
                "hud_pill": "PROMPT FLOW",
                "headline_white": "Teen step",
                "headline_accent": "prompt chain",
                "accent_color": "cyan",
                "caption": "PRD → Blueprint → Code · chhote prompts",
                "prompt_cards": prompt_cards,
            },
        },
        {
            "role": "misconception",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Sabse bada rule — code se pehle PRD aur blueprint. Pehle scope, features aur files tay karo, tabhi AI sahi code dega.",
            "visual_data": {
                "scene_mode": "blueprint_prd",
                "hud_pill": "PRD → BLUEPRINT",
                "headline_white": "Code se",
                "headline_accent": "pehle socho",
                "accent_color": "violet",
                "caption": "rule: PRD → Blueprint → Code",
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Tool stack simple rakho: Cursor editing ke liye, Claude Code repo-wide agent ke liye, aur GitHub checkpoints ke liye. IDE plus agent plus git — zero to live.",
            "visual_data": {
                "scene_mode": "tool_stack",
                "hud_pill": "TOOL STACK",
                "headline_white": "Cursor · Claude",
                "headline_accent": "· GitHub",
                "accent_color": "cyan",
                "caption": "IDE + agent + git = zero-to-live",
                "tools": tools,
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Poori journey sirf 15 minute: idea, prompt, generate, test, ship. Har step chhota, har step verifiable.",
            "visual_data": {
                "scene_mode": "step_timeline",
                "hud_pill": "STEP-BY-STEP",
                "headline_white": "Idea → Ship",
                "headline_accent": "15 min",
                "accent_color": "amber",
                "caption": "Idea → Prompt → Generate → Test → Ship",
                "steps": steps,
            },
        },
        {
            "role": "solution",
            "duration": 5.2,
            "sfx_cue": "success_chime",
            "narration": "Har step pe git checkpoint lagao — init, prd, feature, fix, release. Agar AI kuch todh de, tum safe undo kar sakte ho.",
            "visual_data": {
                "scene_mode": "checkpoint_tree",
                "hud_pill": "GIT CHECKPOINTS",
                "headline_white": "Har step",
                "headline_accent": "ek commit",
                "accent_color": "emerald",
                "caption": "init → prd → feat → fix → release",
                "checkpoints": checkpoints,
            },
        },
        {
            "role": "problem",
            "duration": 5.2,
            "sfx_cue": "alert_ping",
            "narration": "Aur yahi trap hai: ek bug fix karne bologe, AI teen naye bugs bana dega — kyunki koi git checkpoint nahi aur prompts bade the.",
            "visual_data": {
                "scene_mode": "spaghetti_trap",
                "hud_pill": "SPAGHETTI TRAP",
                "headline_white": "1 bug →",
                "headline_accent": "+3 naye bugs",
                "accent_color": "rose",
                "caption": "No checkpoint + bade prompts = spaghetti",
                "bugs": bugs,
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Guard rail ke liye context file banao — .cursorrules aur CLAUDE.md. Isme stack, style aur hard rules likho, taaki AI tumhara tarika follow kare.",
            "visual_data": {
                "scene_mode": "context_files",
                "hud_pill": "CONTEXT FILES",
                "headline_white": "AI ko",
                "headline_accent": "style sikhao",
                "accent_color": "violet",
                "caption": ".cursorrules + CLAUDE.md = taught rules",
                "context_files": context_files,
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Debug karte waqt poora traceback paste na karo. Root cause pucho: kya expected tha, kya hua, kaunsi file aur line — phir asli fix milta hai.",
            "visual_data": {
                "scene_mode": "debug_compare",
                "hud_pill": "ROOT-CAUSE DEBUG",
                "headline_white": "Error paste",
                "headline_accent": "vs root cause",
                "accent_color": "emerald",
                "caption": "symptom → cause → real fix",
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Vibe coding speed deta hai, traditional approach safety deta hai. Production me dono chahiye — vibe ke saath discipline.",
            "visual_data": {
                "scene_mode": "vibe_vs_traditional",
                "hud_pill": "VIBE vs TRADITIONAL",
                "headline_white": "Speed vs",
                "headline_accent": "safety",
                "accent_color": "cyan",
                "caption": "production me vibe + discipline",
                "compare": compare,
            },
        },
        {
            "role": "solution",
            "duration": 5.2,
            "sfx_cue": "success_chime",
            "narration": "Ye paanch rules yaad rakho: pehle blueprint, chhote prompts, git checkpoint har step, context file, aur root-cause prompt. Habit banao, phir vibe coding safe hai.",
            "visual_data": {
                "scene_mode": "rules_checklist",
                "hud_pill": "RULES CHECKLIST",
                "headline_white": "5 rules",
                "headline_accent": "safe vibe",
                "accent_color": "emerald",
                "caption": "habit banao · phir vibe coding safe hai",
                "rules": rules,
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Before: ek hi file me 500 lines, no tests, hidden side-effects. After: modules split, tests cover, pure functions — change karna safe ho gaya.",
            "visual_data": {
                "scene_mode": "before_after",
                "hud_pill": "BEFORE → AFTER",
                "headline_white": "Spaghetti se",
                "headline_accent": "clean code",
                "accent_color": "amber",
                "caption": "refactor: modular · tested · safe",
                "before_items": before_items,
                "after_items": after_items,
            },
        },
        {
            "role": "cta",
            "duration": 4.0,
            "sfx_cue": "whoosh",
            "narration": f"Toh vibe coding ka matlab random nahi — ek disciplined step-by-step process hai. Blueprint, chhote prompts, git checkpoints aur context files apnao. {cta_note}",
            "visual_data": {
                "scene_mode": "verdict_cta",
                "hud_pill": "VERDICT · VIBE",
                "headline_white": "Idea → App",
                "headline_accent": "15 min",
                "accent_color": "emerald",
                "caption": "Idea→App 15m · spaghetti 0 · level: shipped",
                "metrics": metrics,
                "cta": {"label_b": "TRAP", "label_a": "FLOW", "option_b": "❌ Spaghetti", "option_a": "✅ Vibe Coding", "footer_note": cta_note},
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "vibe_coding",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "vibe_coding", topic=topic),
    }


def _generate_v10_mega_world_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "mega_world_pro")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this architecture before your next build!"

    prompt = f"""You are a Studio V10 "Mega Tech World Pro" Director — a 2.5D isometric enterprise-city simulation engine.
Design ONE continuous 9:16 mega-world storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

PARADIGM (CRITICAL): ONE unified 2.5D isometric world (8 interconnected districts: Dev Hub, Core Banking OLTP,
AWS Cloud, Snowflake Warehouse, Airflow Orchestration, AI Agents & RAG, InfoSec Fortress, Infra & Observability).
The camera flies smoothly between districts — never hard cuts; zoom-in opens roofs/walls in place (dollhouse cutaway),
zoom-out returns to the living world (ambient traffic, glowing data packets, blinking server LEDs).

Allowed `scene_mode` values (pick per scene, in this order):
"world_overview" | "cutaway_arrival" | "deep_ide" | "source_ingest" | "cloud_process" | "warehouse_sql" | "dag_orchestrate" | "failure_replay" | "arch_recap" | "verdict_out".

For EVERY scene's `visual_data` provide:
- `scene_mode`, `hud_pill`, `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"slate"|"blue"|"indigo"|"emerald"|"violet"|"amber"|"rose")
- `question` (only world_overview), `caption` (one crisp narration line, <=120 chars)
- `code_lines`: list of short code strings (only deep_ide; 5-6 lines)
- `s3_buckets`: list of {{"name":"RAW","pct":0.9,"color":"slate"}} (only cloud_process; 3 items)
- `dag_tasks`: list of {{"name":"extract","state":"success|running|queued","dur":"2m"}} (only dag_orchestrate; 4-6 items)
- `tiers`: list of {{"name":"L0 RAW","sub":"landing tables","color":"slate"}} (only warehouse_sql; 3 items)
- `source`: {{"name":"CORE OLTP","sub":"Oracle · Finacle","delta":"52 GB / day","window":"SOD · BOD · EOD"}} (only source_ingest)
- `failure`: {{"title":"MemoryError · 2GB CSV","detail":"single-node load OOM","fix":"chunk + Parquet + partition","fix_detail":"memory-safe · 4x faster"}} (only failure_replay)
- `tradeoff`: list of {{"label":"Cost","left":0.72,"right":0.40}} (only arch_recap; 3 rows)
- `metrics`: list of [["8","DISTRICTS"],["35GB","DAILY"],["99.9%","UPTIME"]] (only verdict_out; 3 items)
- `cta` (ONLY verdict_out): {{"label_b":"NAIVE","label_a":"OPTIMIZED","option_b":"❌ Single-node","option_a":"✅ Distributed World","footer_note":"{cta_note}"}}
Card labels MUST stay short. Put full sentences only in `question` / `caption` / narration.

Scene arc: world_overview -> cutaway_arrival -> deep_ide -> source_ingest -> cloud_process -> warehouse_sql -> dag_orchestrate -> failure_replay -> arch_recap -> verdict_out.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|misconception|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "mega_world_pro", topic=topic)
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "mega_world_pro",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": norm,
    }


def _fallback_mega_world_pro(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Deterministic 10-scene Studio V10 Mega Tech World Pro timeline — never fails, doubles as reference blueprint."""
    clean_topic = (topic.strip() or "Mega Tech World Pro")[:54]
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this architecture before your next build!"

    code_lines = [
        "# pipeline.py — end-to-end world",
        "import pandas as pd",
        "df = pd.read_csv('source.csv', chunksize=50000)",
        "clean = df.dropna().astype({'amt': 'float'})",
        "clean.to_parquet('s3://curated/orders/')",
        "print('rows loaded ✓')",
    ]
    s3_buckets = [
        {"name": "RAW", "pct": 0.92, "color": "slate"},
        {"name": "PROCESSED", "pct": 0.66, "color": "blue"},
        {"name": "CURATED", "pct": 0.86, "color": "emerald"},
    ]
    dag_tasks = [
        {"name": "extract", "state": "success", "dur": "2m"},
        {"name": "transform", "state": "running", "dur": "5m"},
        {"name": "load", "state": "queued", "dur": "--"},
        {"name": "dbt_build", "state": "success", "dur": "3m"},
        {"name": "notify", "state": "queued", "dur": "--"},
    ]
    tiers = [
        {"name": "L0 RAW", "sub": "landing tables", "color": "slate"},
        {"name": "L1 CURATED", "sub": "dedup + typed", "color": "blue"},
        {"name": "L2 DIM/REPORT", "sub": "star schema", "color": "cyan"},
    ]
    source = {"name": "CORE OLTP", "sub": "Oracle · Finacle", "delta": "52 GB / day", "window": "SOD · BOD · EOD"}
    failure = {"title": "MemoryError · 2GB CSV", "detail": "single-node load OOM", "fix": "chunk + Parquet + partition", "fix_detail": "memory-safe · 4x faster"}
    tradeoff = [
        {"label": "Cost", "left": 0.72, "right": 0.40},
        {"label": "Latency", "left": 0.34, "right": 0.90},
        {"label": "Simplicity", "left": 0.86, "right": 0.42},
    ]
    metrics = [["8", "DISTRICTS"], ["35GB", "DAILY"], ["99.9%", "UPTIME"]]

    scenes = [
        {
            "role": "hook",
            "duration": 5.0,
            "sfx_cue": "punch_impact",
            "narration": "Ek hi 2.5D world me poori enterprise architecture chalti hai — developers, core banking, cloud, warehouse, orchestration aur observability. Chalo live route dekhte hain.",
            "visual_data": {
                "scene_mode": "world_overview",
                "hud_pill": "MEGA TECH WORLD · LIVE",
                "headline_white": "Ek world",
                "headline_accent": "poori architecture",
                "accent_color": "cyan",
                "question": f"Ek hi 2.5D world me poori enterprise architecture — {clean_topic} end-to-end kaise chalti hai?",
                "caption": "8 districts · live route · ambient traffic alive",
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Camera smooth tarike se dev hub pe aata hai aur building ki chhat khud khul jaati hai — bina scene cut ke, andar ka kaam live dikhta hai.",
            "visual_data": {
                "scene_mode": "cutaway_arrival",
                "hud_pill": "IN-PLACE CUTAWAY",
                "headline_white": "Chhat khulti",
                "headline_accent": "andar ka kaam",
                "accent_color": "cyan",
                "caption": "roof peel · interior open · no scene cut",
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Deep zoom karte hi engineer ke monitor pe live code likhta hai — syntax highlight, blinking cursor, autocomplete aur live output drawer.",
            "visual_data": {
                "scene_mode": "deep_ide",
                "hud_pill": "DEEP IDE",
                "headline_white": "Live code",
                "headline_accent": "line-by-line",
                "accent_color": "cyan",
                "caption": "read_csv chunksize · memory-safe streaming",
                "code_lines": code_lines,
            },
        },
        {
            "role": "problem",
            "duration": 5.0,
            "sfx_cue": "alert_ping",
            "narration": "Ab data pipe core banking tak jaati hai. Yahan se CDC delta aur nightly batch window me data nikalta hai — din bhar 50 GB se zyada ka delta.",
            "visual_data": {
                "scene_mode": "source_ingest",
                "hud_pill": "SOURCE INGEST · CDC",
                "headline_white": "OLTP se",
                "headline_accent": "delta stream",
                "accent_color": "blue",
                "caption": "core OLTP · DMS replication · SOD/BOD/EOD",
                "source": source,
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Phir cloud district — VPC fence ke andar S3 buckets raw se processed aur curated tak, Glue aur Lambda workers transform karte hain, IAM har hop guard karta hai.",
            "visual_data": {
                "scene_mode": "cloud_process",
                "hud_pill": "AWS CLOUD DISTRICT",
                "headline_white": "Cloud me",
                "headline_accent": "process + store",
                "accent_color": "amber",
                "caption": "raw → processed → curated · IAM guarded",
                "s3_buckets": s3_buckets,
            },
        },
        {
            "role": "proof",
            "duration": 5.2,
            "sfx_cue": "success_chime",
            "narration": "Snowflake warehouse me L0 raw se L1 curated aur L2 dimensional tak data model hota hai — star schema ke fact aur dimension blocks, aur live SQL result grid.",
            "visual_data": {
                "scene_mode": "warehouse_sql",
                "hud_pill": "SNOWFLAKE WAREHOUSE",
                "headline_white": "L0 → L2",
                "headline_accent": "star schema",
                "accent_color": "cyan",
                "caption": "raw → curated → dimensional · SQL grid",
                "tiers": tiers,
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Poore pipeline ko Airflow orchestrate karta hai — har task queued se running aur success tak, live duration badges ke saath, aur scheduler heartbeat.",
            "visual_data": {
                "scene_mode": "dag_orchestrate",
                "hud_pill": "AIRFLOW DAG",
                "headline_white": "Queued →",
                "headline_accent": "success",
                "accent_color": "emerald",
                "caption": "dependency flow · live durations · heartbeat",
                "dag_tasks": dag_tasks,
            },
        },
        {
            "role": "problem",
            "duration": 5.4,
            "sfx_cue": "alert_ping",
            "narration": "Aur ab asli problem: single node pe 2 GB CSV load karne se MemoryError aa jaata hai. Par fix bhi usi scene me — chunking, Parquet aur partitioning se memory-safe aur 4x fast.",
            "visual_data": {
                "scene_mode": "failure_replay",
                "hud_pill": "FAILURE → RECOVERY",
                "headline_white": "OOM se",
                "headline_accent": "recovered",
                "accent_color": "rose",
                "caption": "in-place fix: chunk + Parquet + partition",
                "failure": failure,
            },
        },
        {
            "role": "tradeoff",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Wapas pull-back karte hain. Saare districts ek doosre se juda hua ek hi living system hain — aur yahan trade-off clear hai: cost, latency aur simplicity.",
            "visual_data": {
                "scene_mode": "arch_recap",
                "hud_pill": "MULTI-DISTRICT RECAP",
                "headline_white": "Sab juda",
                "headline_accent": "hua hua",
                "accent_color": "cyan",
                "caption": "cost vs latency vs simplicity",
                "tradeoff": tradeoff,
            },
        },
        {
            "role": "cta",
            "duration": 4.4,
            "sfx_cue": "whoosh",
            "narration": f"Toh yahi hai mega tech world — ek hi 2.5D world me dev se banking, cloud, warehouse, orchestration aur infra tak. {cta_note}",
            "visual_data": {
                "scene_mode": "verdict_out",
                "hud_pill": "FINAL VERDICT",
                "headline_white": "8 districts",
                "headline_accent": "shipped",
                "accent_color": "emerald",
                "caption": "8 districts · 35GB/day · 99.9% uptime",
                "metrics": metrics,
                "cta": {"label_b": "NAIVE", "label_a": "OPTIMIZED", "option_b": "❌ Single-node", "option_a": "✅ Distributed World", "footer_note": cta_note},
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "mega_world_pro",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "mega_world_pro", topic=topic),
    }


def _generate_v11_security_supplychain_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "security_supplychain")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next build!"

    prompt = f"""You are a Studio V11 "Supply-Chain & Cyber Incident World" Director — a 2.5D cyber-infrastructure simulation engine.
Design ONE continuous 9:16 cyber-world storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

PARADIGM (CRITICAL): ONE unified 2.5D world (5 zones: Employee Workstation & Credential Vault,
Enterprise GitHub & Source Code Fortress, Attacker AI-Assisted Automation Node (external, dark-crimson),
SOC Incident Response War Room "Project Granite", Customer Production & Business Data Vault).
The camera flies smoothly between zones — never hard cuts; zoom-in opens walls in place (dollhouse cutaway).
The incident phases progress BREACH -> CONTAINMENT -> AUDIT across the 8 scenes.

Allowed `scene_mode` values (pick per scene, in this EXACT order):
"perimeter_overview" | "token_theft" | "repo_scan" | "soc_alert" | "granite_lock" | "build_gate" | "data_audit" | "devsecops_verdict".

For EVERY scene's `visual_data` provide:
- `scene_mode`, `phase` ("BREACH"|"CONTAINMENT"|"AUDIT"), `hud_pill`, `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"slate"|"blue"|"indigo"|"emerald"|"violet"|"amber"|"orange"|"rose")
- `question` (only perimeter_overview), `caption` (one crisp narration line, <=120 chars)
- `token`: {{"label":"GitHub Auth Token","masked":"ghp_****4f2a","scope":"repo:internal-core","state":"compromised"}} (only token_theft / granite_lock)
- `repos`: list of {{"name":"main","state":"clean|scan|modified","diff":"+12 / -4"}} (only repo_scan; 3 items)
- `alerts`: list of {{"name":"API rate spike 340%","sev":"critical|high|med"}} (only soc_alert; 3-4 items)
- `containment`: list of {{"step":"REVOKE stolen GitHub tokens","detail":"all PAT + SSH keys"}} (only granite_lock; 3 items: REVOKE, ROTATE, PAUSE)
- `gate`: {{"name":"Signed Build Verification","verified":true,"detail":"checksum + provenance OK","blocked":"tampered code blocked"}} (only build_gate)
- `audit`: list of {{"label":"Unauthorized Customer Data Access","value":"0","ok":true}} (only data_audit; 3 items)
- `verdict`: list of {{"title":"Short-Lived Tokens","sub":"OIDC · 15-min TTL"}} (only devsecops_verdict; 3 items)
- `metrics`: list of [["0","BREACHES"],["100%","SIGNED"],["0","DATA LEAKS"]] (only devsecops_verdict; 3 items)
- `cta` (ONLY devsecops_verdict): {{"label_b":"EXPOSED","label_a":"SECURED","option_b":"❌ Long-Lived PAT","option_a":"✅ Zero-Trust CI/CD","footer_note":"{cta_note}"}}
Card labels MUST stay short. Put full sentences only in `question` / `caption` / narration.

Scene arc: perimeter_overview -> token_theft -> repo_scan -> soc_alert -> granite_lock -> build_gate -> data_audit -> devsecops_verdict.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "security_supplychain", topic=topic)
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "security_supplychain",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": norm,
    }


def _fallback_security_supplychain(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Deterministic 8-scene Studio V11 Supply-Chain & Cyber Incident World timeline — never fails."""
    clean_topic = (topic.strip() or "GitHub Supply-Chain Incident")[:54]
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this before your next build!"

    token = {"label": "GitHub Auth Token", "masked": "ghp_****4f2a", "scope": "repo:internal-core", "state": "compromised"}
    repos = [
        {"name": "main", "state": "clean", "diff": "+0 / -0"},
        {"name": "release", "state": "scan", "diff": "+12 / -4"},
        {"name": "internal-core", "state": "modified", "diff": "+8 / -9"},
    ]
    alerts = [
        {"name": "API rate spike 340%", "sev": "high"},
        {"name": "Token replay · off-hours", "sev": "critical"},
        {"name": "Repo write burst", "sev": "high"},
        {"name": "CI queue anomaly", "sev": "med"},
    ]
    containment = [
        {"step": "REVOKE stolen GitHub tokens", "detail": "all PAT + SSH keys"},
        {"step": "ROTATE signing keys", "detail": "old → revoked · new → active"},
        {"step": "PAUSE dev/build pipelines", "detail": "CI/CD freeze locks engaged"},
    ]
    gate = {"name": "Signed Build Verification", "verified": True, "detail": "checksum + provenance OK", "blocked": "tampered code blocked"}
    audit = [
        {"label": "Unauthorized Customer Data Access", "value": "0", "ok": True},
        {"label": "Clean Release Binaries", "value": "100%", "ok": True},
        {"label": "Segmented Cluster Isolation", "value": "4/4", "ok": True},
    ]
    verdict = [
        {"title": "Short-Lived Tokens", "sub": "OIDC · 15-min TTL"},
        {"title": "Signing-Key Rotation", "sub": "auto-rotate daily"},
        {"title": "Zero-Trust CI/CD", "sub": "signed artefacts only"},
    ]
    metrics = [["0", "BREACHES"], ["100%", "SIGNED"], ["0", "DATA LEAKS"]]

    scenes = [
        {
            "role": "hook",
            "duration": 5.0,
            "sfx_cue": "punch_impact",
            "narration": "Ek hi 2.5D cyber world me breach se recovery tak sab kuch live dikhta hai — workstation, GitHub source fortress, attacker node, SOC war room aur customer data vault. Chalo perimeter dekhte hain.",
            "visual_data": {
                "scene_mode": "perimeter_overview",
                "phase": "BREACH",
                "hud_pill": "PERIMETER · BREACH",
                "headline_white": "Ek world",
                "headline_accent": "cyber incident",
                "accent_color": "cyan",
                "question": f"Ek hi 2.5D cyber world me breach se recovery tak — {clean_topic} SOC kaise contain karta hai?",
                "caption": "5 zones · normal commits loud → crimson threat pulse at attacker node",
            },
        },
        {
            "role": "problem",
            "duration": 5.0,
            "sfx_cue": "alert_ping",
            "narration": "Pehla vector: workstation ke credential vault se ek GitHub auth token chori ho jata hai aur bahar attacker node tak exfiltrate ho jata hai.",
            "visual_data": {
                "scene_mode": "token_theft",
                "phase": "BREACH",
                "hud_pill": "TOKEN THEFT · BREACH",
                "headline_white": "Token chori",
                "headline_accent": "exfiltration",
                "accent_color": "rose",
                "caption": "compromised GitHub PAT glows crimson · exfiltrates to attacker node",
                "token": token,
            },
        },
        {
            "role": "problem",
            "duration": 5.2,
            "sfx_cue": "alert_ping",
            "narration": "Ab stolen token ko source fortress me replay kiya jata hai — ek AI-assisted scanner repos index karta hai, source trees clone karta hai aur unauthorized diff modifications try karta hai.",
            "visual_data": {
                "scene_mode": "repo_scan",
                "phase": "BREACH",
                "hud_pill": "REPO SCAN · BREACH",
                "headline_white": "Unauthorized",
                "headline_accent": "repo access",
                "accent_color": "orange",
                "caption": "AI scanner beam indexes repos · clone + diff modification attempt",
                "repos": repos,
            },
        },
        {
            "role": "problem",
            "duration": 5.0,
            "sfx_cue": "alert_ping",
            "narration": "Off-hours me API rate spike aur token replay detect hota hai — SOC war room me crimson alerts fire hote hain, camera me halka micro-shake.",
            "visual_data": {
                "scene_mode": "soc_alert",
                "phase": "CONTAINMENT",
                "hud_pill": "SOC ALERT · CONTAINMENT",
                "headline_white": "Anomaly",
                "headline_accent": "detected",
                "accent_color": "rose",
                "caption": "off-hours API spike + token replay · crimson SOC telemetry",
                "alerts": alerts,
            },
        },
        {
            "role": "solution",
            "duration": 5.4,
            "sfx_cue": "pop_snap",
            "narration": "Project Granite engage hota hai — ek hi scene me SOC console khulta hai aur teen rapid defenses chalti hain: stolen tokens revoke, signing keys rotate aur build pipelines pause.",
            "visual_data": {
                "scene_mode": "granite_lock",
                "phase": "CONTAINMENT",
                "hud_pill": "PROJECT GRANITE · LOCK",
                "headline_white": "Containment",
                "headline_accent": "in place",
                "accent_color": "amber",
                "caption": "revoke → rotate → pause · old key revoked · CI/CD frozen",
                "containment": containment,
                "token": token,
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "success_chime",
            "narration": "Supply-chain gate pe signed build verification tampered ya unverified code ko customer software update channel me jaane se block kar deta hai.",
            "visual_data": {
                "scene_mode": "build_gate",
                "phase": "CONTAINMENT",
                "hud_pill": "BUILD INTEGRITY GATE",
                "headline_white": "Signed build",
                "headline_accent": "verified only",
                "accent_color": "emerald",
                "caption": "checksum + provenance verified · tampered code blocked",
                "gate": gate,
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "success_chime",
            "narration": "Ab customer data vault ka isolation audit — emerald scan confirm karta hai ki zero unauthorized customer data access hua aur release binaries clean hain.",
            "visual_data": {
                "scene_mode": "data_audit",
                "phase": "AUDIT",
                "hud_pill": "CUSTOMER DATA AUDIT",
                "headline_white": "Zero data",
                "headline_accent": "leakage",
                "accent_color": "emerald",
                "caption": "0 unauthorized access · clean release binaries · 4/4 clusters",
                "audit": audit,
            },
        },
        {
            "role": "cta",
            "duration": 4.6,
            "sfx_cue": "whoosh",
            "narration": f"Toh yahi DevSecOps verdict hai — short-lived tokens, automatic signing-key rotation aur zero-trust CI/CD. {cta_note}",
            "visual_data": {
                "scene_mode": "devsecops_verdict",
                "phase": "AUDIT",
                "hud_pill": "DEVSECOPS VERDICT",
                "headline_white": "Zero-trust",
                "headline_accent": "shipped",
                "accent_color": "emerald",
                "caption": "short-lived tokens · key rotation · zero-trust CI/CD",
                "verdict": verdict,
                "metrics": metrics,
                "cta": {"label_b": "EXPOSED", "label_a": "SECURED", "option_b": "❌ Long-Lived PAT", "option_a": "✅ Zero-Trust CI/CD", "footer_note": cta_note},
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "security_supplychain",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "security_supplychain", topic=topic),
    }


def _generate_v12_radial_canvas_llm(
    topic: str,
    tone: str,
    duration_mode: str,
    voice: str,
    watermark: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "radial_canvas")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this pipeline before your next build!"

    prompt = f"""You are a Studio V12 "Radial Agent & Pipeline Canvas" Director — a single-canvas radial node engine.
Design ONE continuous 9:16 radial-canvas storyboard JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

PARADIGM (CRITICAL): ONE unified dark canvas with a central hub and 6 numbered orbital nodes.
The camera pans & zooms smoothly from node to node — never hard cuts; contextual floating
mini-cards pop in beside the active node. Nodes are always the same 6-step radial structure.

Allowed `scene_mode` values (pick per scene, in this EXACT order):
"radial_intro" | "node_discover" | "node_analyze" | "node_generate" | "node_edit" | "node_approve" | "node_publish" | "radial_outro".

The 6 nodes are FIXED (ids: discover, analyze, generate, edit, approve, publish) — colors:
discover=blue, analyze=amber, generate=purple, edit=pink, approve=emerald, publish=red.

For EVERY scene's `visual_data` provide:
- `scene_mode`, `hud_pill`, `headline_white` (max 3 words), `headline_accent` (max 3 words), `accent_color` ("cyan"|"slate"|"blue"|"indigo"|"emerald"|"violet"|"amber"|"orange"|"rose"|"pink")
- `question` (only radial_intro), `caption` (one crisp narration line, <=120 chars)
- `hub` (only radial_intro): {{"title":"AI Hub","sub":"Data & AI Core"}} (adapt title to the topic)
- `nodes` (optional, any scene): list of {{"id":"discover","title":"Discovery","sub":"Ingestion · Research"}} to adapt labels to the topic
- `cards` (only on node_* scenes): {{"<node_id>": <mini-card>}} where mini-card is one of:
    checklist: {{"type":"checklist","title":"Ranked Sources","rows":[["Repo signals",true],["Docs & issues",false],["Community Q&A",false]]}}
    spark: {{"type":"spark","title":"Trend & Profile","label":"+38%","series":[3,5,4,7,6,9,8,11,12]}}
    worker: {{"type":"worker","title":"Generation Engine","worker":"AI Worker","batch":"12 items generated"}}
    tracks: {{"type":"tracks","title":"Pipeline Edit","tracks":["Cuts + SFX","Captions","PRO EDIT"]}}
    review: {{"type":"review","title":"Quality Gate","state":"Approve","note":"auto-validated"}}
    publish: {{"type":"publish","title":"Multi-Target Sync","targets":["YouTube","Shorts","Instagram"]}}
- `verdict` (only radial_outro): list of {{"title":"Discover → Research","sub":"auto source scan"}} (3 items)
- `metrics` (only radial_outro): list of [["6","AGENTS"],["24/7","AUTOMATED"],["0","MANUAL STEPS"]] (3 items)
- `cta` (ONLY radial_outro): {{"label_b":"MANUAL","label_a":"AUTOPILOT","option_b":"❌ Manual Grind","option_a":"✅ Fully Automated","footer_note":"{cta_note}"}}
Card labels MUST stay short. Put full sentences only in `question` / `caption` / narration.

Scene arc: radial_intro -> node_discover -> node_analyze -> node_generate -> node_edit -> node_approve -> node_publish -> radial_outro.

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|problem|solution|proof|cta", "sfx_cue": "punch_impact|pop_snap|alert_ping|success_chime|whoosh", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if not parsed or not isinstance(parsed.get("scenes"), list) or len(parsed["scenes"]) < 4:
        return None
    norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "radial_canvas", topic=topic)
    if len(norm) < 4:
        return None
    return {
        "topic": topic,
        "v2_engine": "radial_canvas",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": norm,
    }


def _fallback_radial_canvas(topic: str, watermark: str, tone: str, cta_style: str, cta_keyword: str) -> Dict[str, Any]:
    """Deterministic 8-scene Studio V12 Radial Agent & Pipeline Canvas timeline — never fails."""
    clean_topic = (topic.strip() or "Automated Agent Pipeline")[:54]
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this pipeline before your next build!"

    nodes = [
        {"id": "discover", "title": "Discovery", "sub": "Ingestion · Research"},
        {"id": "analyze", "title": "Analysis", "sub": "Profiling · Schema"},
        {"id": "generate", "title": "Generation", "sub": "Transform · Compute"},
        {"id": "edit", "title": "Editing", "sub": "Enrichment · Polish"},
        {"id": "approve", "title": "Approval", "sub": "Validation · Quality"},
        {"id": "publish", "title": "Auto-Publish", "sub": "Delivery · Sync"},
    ]
    c_discover = {"type": "checklist", "title": "Ranked Sources",
                  "rows": [["Repo signals", True], ["Docs & issues", False], ["Community Q&A", False]]}
    c_analyze = {"type": "spark", "title": "Trend & Profile", "label": "+38%",
                 "series": [3, 5, 4, 7, 6, 9, 8, 11, 12]}
    c_generate = {"type": "worker", "title": "Generation Engine", "worker": "AI Worker",
                  "batch": "12 items generated"}
    c_edit = {"type": "tracks", "title": "Pipeline Edit", "tracks": ["Cuts + SFX", "Captions", "PRO EDIT"]}
    c_approve = {"type": "review", "title": "Quality Gate", "state": "Approve", "note": "auto-validated"}
    c_publish = {"type": "publish", "title": "Multi-Target Sync", "targets": ["YouTube", "Shorts", "Instagram"]}
    verdict = [
        {"title": "Discover → Research", "sub": "auto source scan"},
        {"title": "Generate → Validate", "sub": "batch compute + gate"},
        {"title": "Publish → Sync", "sub": "multi-target delivery"},
    ]
    metrics = [["6", "AGENTS"], ["24/7", "AUTOMATED"], ["0", "MANUAL STEPS"]]
    hub = {"title": "AI Hub", "sub": "Data & AI Core"}

    scenes = [
        {
            "role": "hook",
            "duration": 5.0,
            "sfx_cue": "punch_impact",
            "narration": "Ek hi radial canvas me poora automated pipeline — central hub ke around 6 numbered nodes: discovery, analysis, generation, editing, approval aur auto-publish. Chalo ek ek step dekhte hain.",
            "visual_data": {
                "scene_mode": "radial_intro",
                "hud_pill": "RADIAL PIPELINE · AUTO",
                "headline_white": "6-step",
                "headline_accent": "automated pipeline",
                "accent_color": "cyan",
                "question": f"Ek hi radial canvas me 6-step automated pipeline — {clean_topic} kaise end-to-end chalti hai?",
                "caption": "central hub · dashed orbital rings · 6 numbered nodes 01–06",
                "nodes": nodes,
                "hub": hub,
            },
        },
        {
            "role": "problem",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Node 01 Discovery — agent automatically sources aur rank karta hai saare inputs, repos signals se lekar docs aur community Q&A tak.",
            "visual_data": {
                "scene_mode": "node_discover",
                "hud_pill": "01 · DISCOVERY",
                "headline_white": "Node 01",
                "headline_accent": "discovery",
                "accent_color": "blue",
                "caption": "agent scans & ranks every source before anything runs",
                "nodes": nodes,
                "cards": {"discover": c_discover},
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Node 02 Analysis — data ka profile, schema aur trend check hota hai, aur ek chhota sparkline batata hai ki pattern badh raha hai ya nahi.",
            "visual_data": {
                "scene_mode": "node_analyze",
                "hud_pill": "02 · ANALYSIS",
                "headline_white": "Node 02",
                "headline_accent": "analysis",
                "accent_color": "amber",
                "caption": "profiling · schema check · live trend sparkline",
                "nodes": nodes,
                "cards": {"analyze": c_analyze},
            },
        },
        {
            "role": "solution",
            "duration": 5.2,
            "sfx_cue": "pop_snap",
            "narration": "Node 03 Generation — compute engine parallel me items generate karta hai aur ek batch counter live update karta rehta hai.",
            "visual_data": {
                "scene_mode": "node_generate",
                "hud_pill": "03 · GENERATION",
                "headline_white": "Node 03",
                "headline_accent": "generation",
                "accent_color": "violet",
                "caption": "parallel compute · batch engine fans out the work",
                "nodes": nodes,
                "cards": {"generate": c_generate},
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "pop_snap",
            "narration": "Node 04 Editing — pipeline polish stage: cuts plus SFX, captions aur pro edit, sab layered timeline me ek saath enrich hote hain.",
            "visual_data": {
                "scene_mode": "node_edit",
                "hud_pill": "04 · EDITING",
                "headline_white": "Node 04",
                "headline_accent": "editing",
                "accent_color": "rose",
                "caption": "multi-track polish · cuts + SFX · captions · pro edit",
                "nodes": nodes,
                "cards": {"edit": c_edit},
            },
        },
        {
            "role": "proof",
            "duration": 5.0,
            "sfx_cue": "success_chime",
            "narration": "Node 05 Approval — quality gate automatically validate karta hai aur ek Approve state ke saath aage badhne deta hai ya Edit pe roak deta hai.",
            "visual_data": {
                "scene_mode": "node_approve",
                "hud_pill": "05 · APPROVAL",
                "headline_white": "Node 05",
                "headline_accent": "quality gate",
                "accent_color": "emerald",
                "caption": "auto-validation gate · approve or send back to edit",
                "nodes": nodes,
                "cards": {"approve": c_approve},
            },
        },
        {
            "role": "solution",
            "duration": 5.0,
            "sfx_cue": "success_chime",
            "narration": "Node 06 Auto-Publish — ek hi click me saare targets pe sync ho jata hai: YouTube, Shorts aur Instagram, sab live checkmarks ke saath.",
            "visual_data": {
                "scene_mode": "node_publish",
                "hud_pill": "06 · AUTO-PUBLISH",
                "headline_white": "Node 06",
                "headline_accent": "auto-publish",
                "accent_color": "rose",
                "caption": "multi-target sync · YouTube · Shorts · Instagram",
                "nodes": nodes,
                "cards": {"publish": c_publish},
            },
        },
        {
            "role": "cta",
            "duration": 4.6,
            "sfx_cue": "whoosh",
            "narration": f"Toh yahi hai end-to-end radial automation — 6 agents, 24/7 automated aur zero manual steps. {cta_note}",
            "visual_data": {
                "scene_mode": "radial_outro",
                "hud_pill": "RADIAL PIPELINE · VERDICT",
                "headline_white": "Fully",
                "headline_accent": "automated",
                "accent_color": "emerald",
                "caption": "6 agents · 24/7 automated · 0 manual steps",
                "nodes": nodes,
                "verdict": verdict,
                "metrics": metrics,
                "cta": {"label_b": "MANUAL", "label_a": "AUTOPILOT", "option_b": "❌ Manual Grind", "option_a": "✅ Fully Automated", "footer_note": cta_note},
            },
        },
    ]
    return {
        "topic": topic,
        "v2_engine": "radial_canvas",
        "art_style": "v2_midnight_navy",
        "header_brand": (watermark or DEFAULT_WATERMARK).strip(),
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "radial_canvas", topic=topic),
    }


def generate_v2_timeline(
    topic: str,
    v2_mode: str = "v2_auto",
    tone: str = "warm_mentor_hi",
    duration_mode: str = "auto",
    voice: str = "",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "mid_senior",
    hook_style: str = "auto",
    cta_style: str = "save_share",
    cta_keyword: str = "",
    dc_travel_mode: str = "auto",
    mood_arc: str = "",
    allow_secret_whisper: bool = True,
    show_mascot: str = "auto",
) -> Dict[str, Any]:
    """Entry point for Studio V2 / V3 / V4 / V5 Storyboard Directors (isolated from classic NanoPro)."""
    wm_clean = str(watermark or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    sub = resolve_v2_sub_engine(topic, v2_mode, duration_mode=duration_mode)
    if sub in STUDIO_PRO_KEYS:
        tl = generate_studio_pro_timeline(
            topic,
            sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
        )
    elif sub == "datacenter_park":
        tl = _generate_v5_datacenter_hybrid(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
            dc_travel_mode=dc_travel_mode,
        )
    elif sub == "spatial_isometric":
        tl = _generate_v2_isometric_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_spatial_isometric(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "live_ide":
        tl = _generate_v3_ide_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_live_ide(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "blueprint_whiteboard":
        tl = _generate_v4_whiteboard_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_blueprint_whiteboard(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "agent_loop":
        tl = _generate_v6_agent_loop_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_agent_loop(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "cost_room":
        tl = _generate_v7_cost_room_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_cost_room(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "batch_cycle":
        tl = _generate_v8_batch_cycle_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_batch_cycle(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "vibe_coding":
        tl = _generate_v9_vibe_coding_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_vibe_coding(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "mega_world_pro":
        tl = _generate_v10_mega_world_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_mega_world_pro(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "security_supplychain":
        tl = _generate_v11_security_supplychain_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_security_supplychain(topic, wm_clean, tone, cta_style, cta_keyword)
    elif sub == "sql_interview_pack":
        from core.studio_sql_interview import generate_sql_interview_timeline
        tl = generate_sql_interview_timeline(
            topic,
            mode_key=sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
        )
    elif sub == "topic_ai_lab":
        from core.studio_topic_ai_lab import generate_topic_lab_timeline
        tl = generate_topic_lab_timeline(
            topic,
            mode_key=sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
            detail_mode="standard",
        )
    elif sub == "cyber_hologram":
        from core.studio_v31_hologram import generate_v31_hologram_timeline
        tl = generate_v31_hologram_timeline(
            topic,
            mode_key=sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
            show_mascot=show_mascot,
        )
    elif sub == "official_console":
        from core.studio_v32_console import generate_v32_console_timeline
        tl = generate_v32_console_timeline(
            topic,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
        )
    elif sub in CINEMA_2026_MODES:
        tl = generate_cinema_2026_timeline(
            topic,
            mode_key=sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
        )
    elif sub == SQL_POSTER_4K_MODE:
        tl = generate_sql_poster_4k_timeline(
            topic,
            mode_key=sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
        )
    elif sub == PYTHON_POSTER_4K_MODE:
        tl = generate_python_poster_4k_timeline(
            topic,
            mode_key=sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
        )
    elif sub == MOCK_INTERVIEW_4K_MODE:
        tl = generate_mock_interview_4k_timeline(
            topic,
            mode_key=sub,
            tone=tone,
            duration_mode=duration_mode,
            voice=voice,
            watermark=wm_clean,
            audience_level=audience_level,
            hook_style=hook_style,
            cta_style=cta_style,
            cta_keyword=cta_keyword,
            mood_arc=mood_arc,
            allow_secret_whisper=allow_secret_whisper,
        )
    elif sub == "radial_canvas":
        tl = _generate_v12_radial_canvas_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_radial_canvas(topic, wm_clean, tone, cta_style, cta_keyword)
    else:
        tl = _generate_v2_vector_llm(
            topic, tone, duration_mode, voice, wm_clean,
            audience_level, hook_style, cta_style, cta_keyword,
        )
        if tl is None:
            tl = _fallback_vector_storyboard(topic, wm_clean, tone, hook_style, cta_style, cta_keyword)

    # Propagate global metadata onto every scene cleanly so parallel scene rendering is self-contained
    ws = tl.get("world_spec")
    scenes_out = tl.get("scenes", [])
    tot = len(scenes_out)
    want_dual = is_dual_tone(tone) or str(voice or "").startswith("dual:")
    for idx, sc in enumerate(scenes_out):
        if sc.get("visual_type") != MOCK_INTERVIEW_4K_MODE and (want_dual or is_dual_tone(sc.get("scene_tone")) or (isinstance(sc.get("dialogue"), list) and len(sc.get("dialogue") or []) >= 1)):
            ensure_dual_dialogue_for_scene(sc, topic, idx, tot, voice=voice, tone=tone)
        vd = sc.setdefault("visual_data", {})
        vd["watermark"] = wm_clean
        if sc.get("visual_type") == "v5_datacenter_park" and sc.get("narration"):
            vd["dialogue_text"] = str(sc["narration"])[:135]
        if vd.get("widget_type") == "follow_cta":
            vd["handle_title"] = wm_clean
        vd.setdefault("_scene_idx", idx)
        vd.setdefault("_total_scenes", tot)
        if ws and "world_spec" not in vd:
            vd["world_spec"] = ws

    # Dynamic emotional mood tagging for every Studio engine (V2..V12 + Pro) — preserves
    # any AI-provided mood, otherwise assigns a deterministic role/position based arc.
    if mood_arc:
        assign_mood_arc(tl, mood_arc, allow_secret_whisper)
    return tl
