"""
Studio V10 — Mega Tech World Pro renderer.

A production-grade, 100% additive Studio engine: one continuous 2.5D isometric
"enterprise city" (1400x1400 world space) rendered into a 9:16 vertical viewport
through a single unified camera rig (x, y, zoom, tilt, shake) — zero hard cuts.

Eight interconnected districts are connected by multi-lane roads, fiber-optic
conduits and animated data pipelines, with continuous ambient world life
(vehicles following road waypoints, glowing data packets, blinking server LEDs,
idle-breathing engineers). Zoom-in opens roofs/walls in place (dollhouse
cutaway); zoom-out returns smoothly to the living world.

Everything is drawn procedurally via Canvas 2D / vector math — zero external
stock photos, zero watermarks, 100% copyright-safe.

Driven by `window.__setStudioProgress(linP, wordP)` (voice-synced, arg_order="lp_wp").

This module is isolated: it never imports from / mutates any other Studio engine.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, OUTPUT_DIR, VIDEO_FPS
from core.tone_engine import get_tone_profile

# ---------------------------------------------------------------------------
# Palette (identical dark "Snowflake-inspired" studio palette — kept consistent)
# ---------------------------------------------------------------------------
_ACCENT_HEX = {
    "cyan": "#38BDF8",
    "slate": "#94A3B8",
    "blue": "#60A5FA",
    "indigo": "#818CF8",
    "emerald": "#34D399",
    "green": "#34D399",
    "violet": "#A855F7",
    "purple": "#A855F7",
    "amber": "#F59E0B",
    "orange": "#FB923C",
    "rose": "#F43F5E",
    "danger": "#F43F5E",
}

# ---------------------------------------------------------------------------
# 10 scene modes (choreography engine)
# ---------------------------------------------------------------------------
_VALID_MODES = {
    "world_overview",
    "cutaway_arrival",
    "deep_ide",
    "source_ingest",
    "cloud_process",
    "warehouse_sql",
    "dag_orchestrate",
    "failure_replay",
    "arch_recap",
    "verdict_out",
}


def _tone_mega_motion(tone: str, role: str, scene_tone: Optional[str]) -> Dict[str, float]:
    """Maps Script Tone -> traffic / packet / pulse speed (voice-sync feel)."""
    prof = get_tone_profile(tone, scene_tone=scene_tone, role=role)
    t_key = prof.get("key", "warm_mentor_hi")
    if t_key in ("fireship_octane", "youth_friend_turbo", "cage_match_vs", "myth_buster_contrarian"):
        return {"traffic": 1.25, "packet": 1.4, "pulse": 1.28}
    if t_key in ("war_story_postmortem", "dramatic_performance", "bigtech_reverse_engineer"):
        return {"traffic": 1.04, "packet": 1.07, "pulse": 1.04}
    return {"traffic": 1.0, "packet": 1.0, "pulse": 1.0}


# ---------------------------------------------------------------------------
# World blueprint defaults (8 districts in a 1400x1400 world space)
# ---------------------------------------------------------------------------
_DEF_DISTRICTS: List[Dict[str, Any]] = [
    {"id": "dev", "name": "DEV & APP HUB", "icon": "⌨", "x": 300, "y": 300, "color": "cyan"},
    {"id": "core", "name": "CORE BANKING OLTP", "icon": "🏦", "x": 760, "y": 240, "color": "blue"},
    {"id": "cloud", "name": "AWS CLOUD", "icon": "☁", "x": 1160, "y": 380, "color": "amber"},
    {"id": "wh", "name": "SNOWFLAKE WAREHOUSE", "icon": "❄", "x": 1120, "y": 850, "color": "cyan"},
    {"id": "af", "name": "AIRFLOW ORCHESTRATION", "icon": "🔀", "x": 700, "y": 880, "color": "emerald"},
    {"id": "ai", "name": "AI AGENTS & RAG", "icon": "🧠", "x": 300, "y": 820, "color": "violet"},
    {"id": "sec", "name": "INFOSEC FORTRESS", "icon": "🛡", "x": 250, "y": 1160, "color": "rose"},
    {"id": "infra", "name": "INFRA & OBSERVABILITY", "icon": "📈", "x": 740, "y": 1160, "color": "slate"},
]

# Extra city ring-roads (beyond the topic route) for a living city feel
_DEF_EXTRA_ROADS: List[List[str]] = [
    ["dev", "ai"], ["ai", "sec"], ["sec", "infra"], ["infra", "wh"],
    ["wh", "af"], ["af", "ai"], ["core", "cloud"], ["dev", "core"],
]

_DEF_ROUTE = ["dev", "core", "cloud", "wh", "af", "infra"]

_DEF_CODE = [
    "# pipeline.py — vibe build",
    "import pandas as pd",
    "df = pd.read_csv('source.csv', chunksize=50000)",
    "clean = df.dropna().astype({'amt': 'float'})",
    "clean.to_parquet('s3://curated/orders/')",
    "print('rows loaded ✓')",
]

_DEF_S3 = [
    {"name": "RAW", "pct": 0.92, "color": "slate"},
    {"name": "PROCESSED", "pct": 0.66, "color": "blue"},
    {"name": "CURATED", "pct": 0.86, "color": "emerald"},
]

_DEF_DAG = [
    {"name": "extract", "state": "success", "dur": "2m"},
    {"name": "transform", "state": "running", "dur": "5m"},
    {"name": "load", "state": "queued", "dur": "--"},
    {"name": "dbt_build", "state": "success", "dur": "3m"},
    {"name": "notify", "state": "queued", "dur": "--"},
]

_DEF_TIERS = [
    {"name": "L0 RAW", "sub": "landing tables", "color": "slate"},
    {"name": "L1 CURATED", "sub": "dedup + typed", "color": "blue"},
    {"name": "L2 DIM/REPORT", "sub": "star schema", "color": "cyan"},
]

_DEF_SOURCE = {"name": "CORE OLTP", "sub": "Oracle · Finacle", "delta": "52 GB / day", "window": "SOD · BOD · EOD"}

_DEF_FAILURE = {
    "title": "MemoryError · 2GB CSV",
    "detail": "single-node load OOM",
    "fix": "chunk + Parquet + partition",
    "fix_detail": "memory-safe · 4x faster",
}

_DEF_TRADEOFF = [
    {"label": "Cost", "left": 0.72, "right": 0.40},
    {"label": "Latency", "left": 0.34, "right": 0.90},
    {"label": "Simplicity", "left": 0.86, "right": 0.42},
]

_DEF_METRICS = [["8", "DISTRICTS"], ["35GB", "DAILY"], ["99.9%", "UPTIME"]]

_DEF_KPIS: Dict[str, List[List[str]]] = {
    "world_overview": [["Districts", "8"], ["Route", "live"], ["World", "1.4k²"]],
    "cutaway_arrival": [["Zone", "DEV"], ["Zoom", "1.85x"], ["Mode", "cutaway"]],
    "deep_ide": [["File", "pipeline.py"], ["Lines", "6"], ["Run", "green"]],
    "source_ingest": [["Source", "OLTP"], ["Delta", "52GB/d"], ["Pipe", "DMS"]],
    "cloud_process": [["Buckets", "3"], ["Workers", "Glue"], ["Guard", "IAM"]],
    "warehouse_sql": [["Tiers", "L0→L2"], ["Model", "star"], ["Rows", "highlight"]],
    "dag_orchestrate": [["Tasks", "5"], ["State", "DAG"], ["Heartbeat", "ok"]],
    "failure_replay": [["Fault", "OOM"], ["Fix", "chunk"], ["Speed", "4x"]],
    "arch_recap": [["Cost", "vs"], ["Latency", "vs"], ["Pick", "balanced"]],
    "verdict_out": [["Uptime", "99.9%"], ["Daily", "35GB"], ["Level", "shipped"]],
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _as_list(val: Any, default: List[Any]) -> List[Any]:
    out = [dict(d) for d in val if isinstance(d, dict)] if isinstance(val, list) else []
    return out if out else [dict(d) for d in default]


def _str_list(val: Any, default: List[str]) -> List[str]:
    out = [str(s) for s in val if str(s).strip()] if isinstance(val, list) else []
    return out if out else list(default)


def _merge_dict(base: Dict[str, Any], val: Any) -> Dict[str, Any]:
    out = dict(base)
    if isinstance(val, dict):
        for k in out:
            if k in val and val[k] not in (None, ""):
                out[k] = val[k]
    return out


# ---------------------------------------------------------------------------
# WorldBlueprintCompiler — topic/script keyword -> active districts & content
# ---------------------------------------------------------------------------
class WorldBlueprintCompiler:
    """Parses a topic/script + scene narration to auto-select the active districts,
    code snippet, schemas, DAG tasks and the failure-replay scenario."""

    DISTRICT_KEYWORDS: Dict[str, tuple] = {
        "dev": ("python", "app", "code", "react", "frontend", "api", "developer", "vibe", "cursor", "ide", "script"),
        "core": ("oltp", "banking", "bank", "oracle", "finacle", "postgres", "cdc", "dms", "core banking", "source", "sod", "bod", "eod"),
        "cloud": ("aws", "s3", "lambda", "glue", "iam", "vpc", "cloud", "serverless", "bucket", "dms"),
        "wh": ("snowflake", "warehouse", "fact", "dimension", "l1", "l2", "star schema", "model", "sql", "report"),
        "af": ("airflow", "dag", "scheduler", "orchestration", "kafka", "stream", "pipeline", "etl", "batch", "task"),
        "ai": ("ai", "agent", "rag", "vector", "llm", "mcp", "neural", "embedding"),
        "sec": ("security", "pii", "aml", "compliance", "encryption", "soc", "governance", "ctr", "str", "crilc"),
        "infra": ("infra", "kubernetes", "observability", "grafana", "latency", "load balancer", "network", "pagerduty", "throughput"),
    }

    def __init__(self, topic: str, narration: str = ""):
        self.topic = str(topic or "")
        self.narration = str(narration or "")

    def active_districts(self) -> List[str]:
        low = f" {self.topic.lower()} {self.narration.lower()} "
        picked = [d["id"] for d in _DEF_DISTRICTS if any(k in low for k in self.DISTRICT_KEYWORDS.get(d["id"], ()))]
        if len(picked) < 3:
            picked = list(_DEF_ROUTE)
        # keep canonical order
        order = [d["id"] for d in _DEF_DISTRICTS]
        return [d for d in order if d in picked]

    def compile(self) -> Dict[str, Any]:
        active = self.active_districts()
        # Route follows the natural pipeline order when the classic flow is active
        route = [d for d in _DEF_ROUTE if d in active] or list(active)
        return {"active": active, "route": route}


# ---------------------------------------------------------------------------
# HTML assembly
# ---------------------------------------------------------------------------
def _build_mega_world_html(
    scene: Dict[str, Any],
    prev_scene: Optional[Dict[str, Any]],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    mode = str(vd.get("scene_mode") or "world_overview").strip()
    if mode not in _VALID_MODES:
        mode = "world_overview"

    accent_hex = _ACCENT_HEX.get(str(vd.get("accent_color") or "cyan"), "#38BDF8")
    motion = _tone_mega_motion(tone, str(scene.get("role") or ""), scene.get("scene_tone"))
    sc = min(width, height) / 1080.0

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )

    # ---- blueprint compilation (explicit vd wins, else keyword compile) -----
    comp = WorldBlueprintCompiler(str(scene.get("narration") or ""), str(scene.get("narration") or "")).compile()
    districts_raw = vd.get("districts")
    explicit_active = _str_list(vd.get("active_districts"), [])
    explicit_route = _str_list(vd.get("route"), [])

    districts: List[Dict[str, Any]] = []
    for d in _DEF_DISTRICTS:
        dd = dict(d)
        if isinstance(districts_raw, list) and districts_raw:
            for ov in districts_raw:
                if isinstance(ov, dict) and ov.get("id") == d["id"]:
                    dd.update({k: v for k, v in ov.items() if k in ("name", "icon", "x", "y", "color")})
        active_list = explicit_active or comp["active"]
        dd["active"] = d["id"] in active_list
        districts.append(dd)

    route = explicit_route or comp["route"]
    # extra ambient city roads
    roads: List[List[str]] = []
    for i in range(len(route) - 1):
        roads.append([route[i], route[i + 1]])
    for e in _DEF_EXTRA_ROADS:
        if e not in roads and e[::-1] not in roads:
            roads.append(e)

    code_lines = _str_list(vd.get("code_lines"), _DEF_CODE)
    s3 = _as_list(vd.get("s3_buckets"), _DEF_S3)
    dag = _as_list(vd.get("dag_tasks"), _DEF_DAG)
    tiers = _as_list(vd.get("tiers"), _DEF_TIERS)
    source = _merge_dict(_DEF_SOURCE, vd.get("source"))
    failure = _merge_dict(_DEF_FAILURE, vd.get("failure"))
    tradeoff = _as_list(vd.get("tradeoff"), _DEF_TRADEOFF)

    metrics_raw = vd.get("metrics")
    metrics = (
        [list(m) for m in metrics_raw if isinstance(m, (list, tuple))]
        if isinstance(metrics_raw, list) and metrics_raw
        else [list(m) for m in _DEF_METRICS]
    )

    kpis_raw = vd.get("kpis")
    kpis = (
        [list(k) for k in kpis_raw]
        if isinstance(kpis_raw, list) and kpis_raw
        else [list(k) for k in _DEF_KPIS.get(mode, [["Districts", "8"], ["Route", "live"], ["World", "2.5D"]])]
    )

    cta = dict(vd.get("cta") or {})

    state_json = json.dumps(
        {
            "mode": mode,
            "accent": accent_hex,
            "motion": motion,
            "districts": districts,
            "roads": roads,
            "route": route,
            "codeLines": code_lines,
            "s3": s3,
            "dag": dag,
            "tiers": tiers,
            "source": source,
            "failure": failure,
            "tradeoff": tradeoff,
            "metrics": metrics,
            "seed": abs(hash(str(scene.get("narration", "")) + mode)) % 9973,
        },
        ensure_ascii=False,
    )

    zone_pill = html.escape(str(vd.get("hud_pill") or "MEGA TECH WORLD"))
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))
    question = html.escape(str(vd.get("question") or ""))
    caption = html.escape(str(vd.get("caption") or scene.get("narration") or ""))

    option_a = html.escape(str(cta.get("option_a") or "✅ Optimized"))
    option_b = html.escape(str(cta.get("option_b") or "❌ Naive"))
    footer_note = html.escape(str(cta.get("footer_note") or "Save this architecture!"))
    cta_label_a = html.escape(str(cta.get("label_a") or "AFTER"))
    cta_label_b = html.escape(str(cta.get("label_b") or "BEFORE"))

    kpi_html = "".join(
        f'<div class="kpi"><span class="k">{html.escape(str(kk[0]))}</span>'
        f'<span class="v">{html.escape(str(kk[1] if len(kk) > 1 else ""))}</span></div>'
        for kk in kpis
    )

    repl = {
        "%%W%%": str(width),
        "%%H%%": str(height),
        "%%SC%%": f"{sc:.3f}",
        "%%ACCENT%%": accent_hex,
        "%%WM%%": wm_html,
        "%%PILL%%": zone_pill,
        "%%HW%%": h_white,
        "%%HA%%": h_accent,
        "%%QUESTION%%": question,
        "%%CAPTION%%": caption,
        "%%KPIS%%": kpi_html,
        "%%OPT_A%%": option_a,
        "%%OPT_B%%": option_b,
        "%%CTA_LA%%": cta_label_a,
        "%%CTA_LB%%": cta_label_b,
        "%%CTA_NOTE%%": footer_note,
        "%%STATE%%": state_json,
    }
    tmpl = _TEMPLATE
    for k, v in repl.items():
        tmpl = tmpl.replace(k, v)
    return tmpl


_TEMPLATE = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --sc: %%SC%%;
    --bg0: #070B14;
    --bg1: #0B1120;
    --ink: #E8EEF9;
    --muted: #8A9AB5;
    --accent: %%ACCENT%%;
  }
  html, body {
    width: %%W%%px; height: %%H%%px; overflow: hidden;
    background: radial-gradient(circle at 50% 30%, rgba(56,189,248,0.10) 0%, var(--bg1) 46%, var(--bg0) 100%);
    color: var(--ink);
    font-family: "Nirmala UI", "Segoe UI", "Noto Sans Devanagari", "Apple Color Emoji", system-ui, sans-serif;
  }
  #stage { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 2; }

  .hud {
    position: absolute; top: 0; left: 0; width: 100%; z-index: 6;
    padding: calc(34px * var(--sc)) calc(50px * var(--sc)) calc(22px * var(--sc));
    display: flex; flex-direction: column; align-items: center; text-align: center;
    background: linear-gradient(180deg, rgba(5,8,20,0.96) 0%, rgba(7,12,28,0.78) 70%, rgba(7,12,28,0.0) 100%);
  }
  .hud-top { width: 100%; display: flex; align-items: center; justify-content: space-between; margin-bottom: calc(10px * var(--sc)); }
  .wm-pill {
    padding: calc(7px * var(--sc)) calc(18px * var(--sc)); border-radius: 999px;
    background: rgba(15,23,42,0.85); border: 1.5px solid rgba(148,163,184,0.30);
    font-size: calc(21px * var(--sc)); font-weight: 800; color: var(--ink);
  }
  .wm-pill .at { color: #FB923C; }
  .telemetry {
    display: inline-flex; align-items: center; gap: calc(7px * var(--sc));
    padding: calc(6px * var(--sc)) calc(15px * var(--sc)); border-radius: 999px;
    background: rgba(9,17,40,0.72); border: 1.4px solid rgba(52,211,153,0.45);
    font-size: calc(17px * var(--sc)); font-weight: 800; color: #34D399;
    font-family: "Cascadia Code", "Consolas", monospace; font-variant-numeric: tabular-nums;
  }
  .telemetry .live { width: calc(9px * var(--sc)); height: calc(9px * var(--sc)); border-radius: 50%; background: #34D399; box-shadow: 0 0 12px #34D399; animation: blink 1.4s infinite; }
  @keyframes blink { 0%,100% { opacity: 1; } 50% { opacity: 0.25; } }
  .crumb {
    display: inline-flex; align-items: center; gap: calc(9px * var(--sc));
    padding: calc(7px * var(--sc)) calc(20px * var(--sc)); border-radius: 999px;
    background: rgba(9,17,40,0.72); border: 1.6px solid var(--accent);
    font-size: calc(19px * var(--sc)); font-weight: 900; letter-spacing: calc(2.2px * var(--sc)); color: var(--accent);
  }
  .crumb .dot { width: calc(10px * var(--sc)); height: calc(10px * var(--sc)); border-radius: 50%; background: var(--accent); box-shadow: 0 0 14px var(--accent); }
  .headline {
    font-size: calc(52px * var(--sc)); font-weight: 900; line-height: 1.1;
    color: #FFFFFF; text-shadow: 0 6px 26px rgba(0,0,0,0.66); max-width: calc(950px * var(--sc));
  }
  .headline .acc { color: var(--accent); }
  .question {
    margin-top: calc(9px * var(--sc)); font-size: calc(25px * var(--sc)); font-weight: 700;
    color: #C7D5EA; max-width: calc(900px * var(--sc)); line-height: 1.3;
  }
  .kpis { display: flex; gap: calc(11px * var(--sc)); margin-top: calc(14px * var(--sc)); flex-wrap: wrap; justify-content: center; }
  .kpi {
    display: inline-flex; align-items: center; gap: calc(8px * var(--sc));
    padding: calc(7px * var(--sc)) calc(15px * var(--sc)); border-radius: calc(14px * var(--sc));
    background: rgba(11,18,38,0.92); border: 1.6px solid rgba(148,163,184,0.24);
    font-size: calc(20px * var(--sc)); font-weight: 800; color: var(--ink);
  }
  .kpi .k { color: var(--muted); font-weight: 700; }
  .kpi .v { font-family: "Cascadia Code", "Consolas", monospace; font-variant-numeric: tabular-nums; color: var(--accent); }

  .safe-bottom {
    position: absolute; left: 0; bottom: 0; width: 100%; z-index: 6;
    padding: calc(24px * var(--sc)) calc(56px * var(--sc)) calc(42px * var(--sc));
    display: flex; flex-direction: column; align-items: center; gap: calc(14px * var(--sc));
    background: linear-gradient(0deg, rgba(5,8,20,0.96) 0%, rgba(7,12,28,0.78) 60%, rgba(7,12,28,0.0) 100%);
  }
  .caption-wrap { width: 100%; text-align: center; }
  .caption {
    font-size: calc(34px * var(--sc)); font-weight: 800; line-height: 1.34; color: #F1F6FF;
    text-shadow: 0 4px 18px rgba(0,0,0,0.72); min-height: calc(46px * var(--sc));
  }
  .cap-track { margin-top: calc(11px * var(--sc)); width: 100%; height: calc(6px * var(--sc)); border-radius: 999px; background: rgba(148,163,184,0.18); overflow: hidden; }
  .cap-bar { height: 100%; width: 0%; border-radius: 999px; background: linear-gradient(90deg, var(--accent), #34D399); }
  .cta-row { display: none; gap: calc(18px * var(--sc)); width: 100%; justify-content: center; }
  .cta-row.on { display: flex; }
  .cta-btn {
    flex: 1; padding: calc(18px * var(--sc)) calc(22px * var(--sc)); border-radius: calc(18px * var(--sc));
    background: rgba(11,18,38,0.94); border: 2.2px solid rgba(148,163,184,0.36);
    display: flex; flex-direction: column; align-items: center; gap: calc(6px * var(--sc));
    font-size: calc(27px * var(--sc)); font-weight: 900; color: var(--ink);
  }
  .cta-btn .lab { font-size: calc(18px * var(--sc)); letter-spacing: calc(2px * var(--sc)); color: var(--muted); font-weight: 800; }
  .cta-btn.b { border-color: #F43F5E; box-shadow: 0 0 30px rgba(244,63,94,0.26); }
  .cta-btn.a { border-color: #34D399; box-shadow: 0 0 30px rgba(52,211,153,0.30); }
  .cta-note { font-size: calc(23px * var(--sc)); font-weight: 800; color: #FACC15; }
</style>
</head>
<body>
  <canvas id="stage" width="%%W%%" height="%%H%%"></canvas>

  <div class="hud">
    <div class="hud-top">
      <div class="wm-pill">%%WM%%</div>
      <div class="telemetry"><span class="live"></span><span id="tel">2.5D · LIVE</span></div>
    </div>
    <div class="crumb"><span class="dot"></span>%%PILL%%</div>
    <div class="headline" style="margin-top:calc(12px * var(--sc))">%%HW%% <span class="acc">%%HA%%</span></div>
    <div class="question">%%QUESTION%%</div>
    <div class="kpis">%%KPIS%%</div>
  </div>

  <div class="safe-bottom">
    <div class="cta-row" id="ctaRow">
      <div class="cta-btn b"><span class="lab">%%CTA_LB%%</span>%%OPT_B%%</div>
      <div class="cta-btn a"><span class="lab">%%CTA_LA%%</span>%%OPT_A%%</div>
    </div>
    <div class="caption-wrap">
      <div class="caption" id="captionText">%%CAPTION%%</div>
      <div class="cap-track"><div class="cap-bar" id="capBar"></div></div>
    </div>
  </div>

<script>
  const STATE = %%STATE%%;
  const W = %%W%%, H = %%H%%, SC = %%SC%%;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');

  const COLORS = {
    cyan:    { top: '#0E3A50', left: '#0A2635', right: '#08202C', line: '#38BDF8', glow: 'rgba(56,189,248,0.55)' },
    blue:    { top: '#0E2A52', left: '#0A1E3C', right: '#081830', line: '#60A5FA', glow: 'rgba(96,165,250,0.55)' },
    indigo:  { top: '#1B1E4A', left: '#141738', right: '#101330', line: '#818CF8', glow: 'rgba(129,140,248,0.55)' },
    slate:   { top: '#232B3A', left: '#181F2B', right: '#141A24', line: '#94A3B8', glow: 'rgba(148,163,184,0.40)' },
    emerald: { top: '#0A3A2C', left: '#072A20', right: '#052218', line: '#34D399', glow: 'rgba(52,211,153,0.55)' },
    green:   { top: '#0A3A2C', left: '#072A20', right: '#052218', line: '#34D399', glow: 'rgba(52,211,153,0.55)' },
    violet:  { top: '#25123F', left: '#1B0D2E', right: '#160A26', line: '#A855F7', glow: 'rgba(168,85,247,0.58)' },
    purple:  { top: '#25123F', left: '#1B0D2E', right: '#160A26', line: '#A855F7', glow: 'rgba(168,85,247,0.58)' },
    amber:   { top: '#3A2A08', left: '#2A1F05', right: '#221904', line: '#F59E0B', glow: 'rgba(245,158,11,0.55)' },
    orange:  { top: '#3A2008', left: '#2A1605', right: '#221204', line: '#FB923C', glow: 'rgba(251,146,60,0.55)' },
    rose:    { top: '#3A0F1C', left: '#2A0A14', right: '#220810', line: '#F43F5E', glow: 'rgba(244,63,94,0.60)' },
    danger:  { top: '#3A0F1C', left: '#2A0A14', right: '#220810', line: '#F43F5E', glow: 'rgba(244,63,94,0.60)' },
  };
  function C(k) { return COLORS[k] || COLORS.cyan; }
  function clamp01(v) { return Math.max(0, Math.min(1, Number(v) || 0)); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function smooth(t) { t = clamp01(t); return t * t * (3 - 2 * t); }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function easeOut(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }
  function easeInOutCubic(t) { t = clamp01(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
  function ahex(hex, a) {
    const h = String(hex || '#38BDF8').replace('#', '');
    const r = parseInt(h.substring(0, 2), 16), g = parseInt(h.substring(2, 4), 16), b = parseInt(h.substring(4, 6), 16);
    return 'rgba(' + r + ',' + g + ',' + b + ',' + a + ')';
  }
  function rng(seed) {
    let s = (Number(seed) || 7) % 2147483647;
    if (s <= 0) s += 2147483646;
    return function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
  }
  function pulse(t) { return 0.5 + 0.5 * Math.sin(t * Math.PI * 2); }

  // ---- base geometry (9:16 safe zones) ----
  const BASE_W = W / SC, BASE_H = H / SC;
  const SAFE_TOP = BASE_H * 0.135, SAFE_BOT = BASE_H * 0.825;
  const SAFE_L = BASE_W * 0.055, SAFE_R = BASE_W * 0.880;
  const FOCUS_X = (SAFE_L + SAFE_R) / 2;
  const FOCUS_Y = (SAFE_TOP + SAFE_BOT) / 2 + BASE_H * 0.01;
  const ISO_HZ = 0.62;             // building height factor in iso screen space
  const K = 1.16;                  // base iso scale

  // ---- districts + roads from state ----
  const DISTRICTS = STATE.districts || [];
  const D_BY_ID = {};
  DISTRICTS.forEach(function (d) { D_BY_ID[d.id] = d; });
  const WORLD_CX = 700, WORLD_CY = 700;

  function camX() { return CAM.x; }
  function isoPt(wx, wy) {
    const ix = (wx - wy) * 0.5;
    const iy = (wx + wy) * 0.25;
    const cix = (CAM.x - CAM.y) * 0.5;
    const ciy = (CAM.x + CAM.y) * 0.25;
    const s = K * CAM.zoom;
    return { x: FOCUS_X + (ix - cix) * s, y: FOCUS_Y + (iy - ciy) * s };
  }
  function proj(wx, wy, wz) {
    const p = isoPt(wx, wy);
    return { x: p.x, y: p.y - (wz || 0) * ISO_HZ * K * CAM.zoom };
  }

  // Camera rig
  const CAM = { x: WORLD_CX, y: WORLD_CY, zoom: 1.0, tilt: 1.0, sx: 0, sy: 0 };

  // ---- 2.5D primitives ----
  function poly(pts, fill, stroke, alpha, glow) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = 18 * SC; }
    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
    ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.4 * SC; ctx.stroke(); }
    ctx.restore();
  }
  function isoBox(wx, wy, f, hgt, baseZ, col, alpha, glow) {
    const c = C(col);
    const bz = baseZ || 0;
    // bottom corners
    const p1 = proj(wx - f, wy - f, bz), p2 = proj(wx + f, wy - f, bz);
    const p3 = proj(wx + f, wy + f, bz), p4 = proj(wx - f, wy + f, bz);
    // top corners
    const tz = bz + hgt;
    const t1 = proj(wx - f, wy - f, tz), t2 = proj(wx + f, wy - f, tz);
    const t3 = proj(wx + f, wy + f, tz), t4 = proj(wx - f, wy + f, tz);
    // ground shadow
    ctx.save();
    ctx.globalAlpha = (alpha === undefined ? 1 : alpha) * 0.28;
    ctx.fillStyle = 'rgba(0,0,0,0.55)';
    ctx.beginPath();
    ctx.moveTo(p1.x, p1.y + 4 * SC); ctx.lineTo(p2.x + 5 * SC, p2.y + 4 * SC);
    ctx.lineTo(p3.x, p3.y + 4 * SC); ctx.lineTo(p4.x - 5 * SC, p4.y + 4 * SC);
    ctx.closePath(); ctx.fill();
    ctx.restore();
    // left face
    poly([p4, p3, t3, t4], c.left, ahex(c.line, 0.55), alpha);
    // right face
    poly([p2, p3, t3, t2], c.right, ahex(c.line, 0.55), alpha);
    // top face
    poly([t1, t2, t3, t4], c.top, c.line, alpha, glow ? c.glow : null);
  }
  function isoFloor(wx, wy, f, col, alpha, lineCol) {
    const a = proj(wx - f, wy - f, 0), b = proj(wx + f, wy - f, 0);
    const c2 = proj(wx + f, wy + f, 0), d = proj(wx - f, wy + f, 0);
    poly([a, b, c2, d], ahex(C(col).line, 0.06), lineCol || ahex(C(col).line, 0.45), alpha);
  }
  function txt(s, x, y, size, color, weight, align, alpha, ls) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.fillStyle = color || '#E8EEF9';
    ctx.textAlign = align || 'center';
    ctx.textBaseline = 'middle';
    ctx.font = (weight || 700) + ' ' + Math.round(size * SC) + 'px "Segoe UI","Noto Sans Devanagari","Apple Color Emoji",system-ui,sans-serif';
    if (ls && ('letterSpacing' in ctx)) ctx.letterSpacing = (ls * SC) + 'px';
    ctx.fillText(String(s), x, y);
    if (ls && ('letterSpacing' in ctx)) ctx.letterSpacing = '0px';
    ctx.restore();
  }
  function glowDot(x, y, r, col, alpha) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.shadowColor = col; ctx.shadowBlur = 18 * SC;
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }
  function rr(x, y, w, h, r) {
    r = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }
  function card(x, y, w, h, stroke, fill, alpha, focus, glow, rad) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = 26 * SC; }
    ctx.fillStyle = fill || 'rgba(11,17,32,0.86)';
    ctx.strokeStyle = stroke || 'rgba(148,163,184,0.22)';
    ctx.lineWidth = (focus ? 3 : 1.8) * SC;
    rr(x, y, w, h, (rad || 20) * SC); ctx.fill(); ctx.stroke();
    ctx.restore();
  }
  function chip(x, y, w, h, label, stroke, textCol, alpha, focus) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.fillStyle = 'rgba(11,18,38,0.88)';
    ctx.strokeStyle = stroke || 'rgba(148,163,184,0.28)';
    ctx.lineWidth = (focus ? 2.4 : 1.6) * SC;
    rr(x, y, w, h, h / 2); ctx.fill(); ctx.stroke();
    ctx.restore();
    txt(label, x + w / 2, y + h / 2 + 1, 21, textCol || '#E8EEF9', 800, 'center', alpha);
  }
  function hbar(x, y, w, h, frac, col, alpha, glow) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.fillStyle = 'rgba(148,163,184,0.16)';
    rr(x, y, w, h, h / 2); ctx.fill();
    if (glow) { ctx.shadowColor = col; ctx.shadowBlur = 16 * SC; }
    ctx.fillStyle = col;
    rr(x, y, Math.max(h, w * clamp01(frac)), h, h / 2); ctx.fill();
    ctx.restore();
  }
  function arrowSeg(x1, y1, x2, y2, col, wdt, alpha, dash, sz0) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = wdt * SC; ctx.lineCap = 'round';
    if (dash) ctx.setLineDash([9 * SC, 8 * SC]);
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    ctx.setLineDash([]);
    const ang = Math.atan2(y2 - y1, x2 - x1), sz = (sz0 || 12) * SC;
    ctx.beginPath(); ctx.moveTo(x2, y2);
    ctx.lineTo(x2 - sz * Math.cos(ang - 0.42), y2 - sz * Math.sin(ang - 0.42));
    ctx.lineTo(x2 - sz * Math.cos(ang + 0.42), y2 - sz * Math.sin(ang + 0.42));
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  function squiggle(x1, y1, x2, y2, amp, col, wdt, alpha, phase) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.strokeStyle = col; ctx.lineWidth = wdt * SC; ctx.lineCap = 'round';
    const n = 24, dx = (x2 - x1) / n, dy = (y2 - y1) / n;
    const nx = -(y2 - y1), ny = (x2 - x1), nl = Math.hypot(nx, ny) || 1;
    ctx.beginPath();
    for (let i = 0; i <= n; i++) {
      const t = i / n;
      const off = Math.sin(t * Math.PI * 4 + (phase || 0)) * amp * SC;
      const px = x1 + dx * i + (nx / nl) * off;
      const py = y1 + dy * i + (ny / nl) * off;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.stroke();
    ctx.restore();
  }

  // ---- ambient world life (vehicles + packets) ----
  const ARAND = rng(STATE.seed || 21);
  const ROADS = STATE.roads || [];
  const VEHICLES = [];
  for (let i = 0; i < Math.min(16, Math.max(6, ROADS.length * 2)); i++) {
    VEHICLES.push({
      road: i % Math.max(1, ROADS.length),
      t: ARAND(), spd: 0.05 + ARAND() * 0.08,
      col: ['cyan', 'amber', 'emerald', 'violet', 'blue'][Math.floor(ARAND() * 5)],
      dir: ARAND() > 0.5 ? 1 : -1,
    });
  }
  const PACKETS = [];
  const ROUTE = STATE.route || [];
  for (let i = 0; i < Math.max(4, ROUTE.length); i++) {
    PACKETS.push({ seg: i % Math.max(1, ROUTE.length - 1), t: ARAND(), spd: 0.16 + ARAND() * 0.16 });
  }
  function districtPt(id) { const d = D_BY_ID[id]; return d ? { x: d.x, y: d.y } : { x: WORLD_CX, y: WORLD_CY }; }

  function roadBetween(idA, idB) {
    const a = districtPt(idA), b = districtPt(idB);
    const pa = isoPt(a.x, a.y), pb = isoPt(b.x, b.y);
    return { pa: pa, pb: pb };
  }
  function drawRoads(lp, dim) {
    const m = STATE.motion || { packet: 1 };
    ROADS.forEach(function (e) {
      const idA = e[0], idB = e[1];
      if (!D_BY_ID[idA] || !D_BY_ID[idB]) return;
      const r = roadBetween(idA, idB);
      const onRoute = false;
      ctx.save();
      ctx.globalAlpha = (dim ? 0.30 : 1) * 0.9;
      ctx.strokeStyle = 'rgba(148,163,184,0.28)';
      ctx.lineWidth = 9 * SC * clamp(CAM.zoom, 0.6, 1.6);
      ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(r.pa.x, r.pa.y); ctx.lineTo(r.pb.x, r.pb.y); ctx.stroke();
      ctx.strokeStyle = 'rgba(56,189,248,0.20)';
      ctx.lineWidth = 3 * SC * clamp(CAM.zoom, 0.6, 1.6);
      ctx.setLineDash([14 * SC, 12 * SC]);
      ctx.lineDashOffset = -(lp * 60 * m.packet);
      ctx.beginPath(); ctx.moveTo(r.pa.x, r.pa.y); ctx.lineTo(r.pb.x, r.pb.y); ctx.stroke();
      ctx.restore();
    });
  }
  function drawVehicles(lp, dim) {
    const m = STATE.motion || { traffic: 1 };
    VEHICLES.forEach(function (v, i) {
      if (!ROADS.length) return;
      const e = ROADS[v.road % ROADS.length];
      if (!e || !D_BY_ID[e[0]] || !D_BY_ID[e[1]]) return;
      const a = districtPt(e[0]), b = districtPt(e[1]);
      let t = (v.t + lp * v.spd * m.traffic * 6) % 1;
      const wx = lerp(a.x, b.x, t), wy = lerp(a.y, b.y, t);
      const p = isoPt(wx, wy);
      const col = C(v.col).line;
      ctx.save();
      ctx.globalAlpha = dim ? 0.4 : 0.95;
      ctx.fillStyle = ahex(col, 0.85);
      ctx.shadowColor = col; ctx.shadowBlur = 10 * SC;
      rr(p.x - 6 * SC, p.y - 5 * SC, 12 * SC, 8 * SC, 3 * SC); ctx.fill();
      ctx.restore();
    });
  }
  function drawPackets(lp, highlightRoute, dim) {
    const m = STATE.motion || { packet: 1 };
    if (ROUTE.length < 2) return;
    PACKETS.forEach(function (pk) {
      const iA = ROUTE[pk.seg % ROUTE.length];
      const iB = ROUTE[(pk.seg + 1) % ROUTE.length];
      if (!D_BY_ID[iA] || !D_BY_ID[iB]) return;
      const a = districtPt(iA), b = districtPt(iB);
      const t = (pk.t + lp * pk.spd * m.packet * 2) % 1;
      const wx = lerp(a.x, b.x, t), wy = lerp(a.y, b.y, t);
      const p = isoPt(wx, wy);
      glowDot(p.x, p.y - 6 * SC, 6 * SC, highlightRoute ? '#FFFFFF' : STATE.accent, (dim ? 0.5 : 0.95) * (0.55 + 0.45 * pulse(lp * 5 + pk.seg)));
    });
  }
  function drawWorld(lp, opts) {
    opts = opts || {};
    const dimA = opts.dim ? 0.34 : 1;
    drawRoads(lp, opts.dim);
    // district floors first (back-to-front by iso y)
    const order = DISTRICTS.slice().sort(function (a, b) { return (a.x + a.y) - (b.x + b.y); });
    order.forEach(function (d) {
      const act = d.active !== false;
      const a = (act ? dimA : dimA * 0.7);
      const c = C(d.color);
      isoFloor(d.x, d.y, 150, d.color, a, ahex(c.line, act ? 0.55 : 0.22));
    });
    order.forEach(function (d) {
      drawDistrict(d, lp, opts);
    });
    drawPackets(lp, true, opts.dim);
    drawVehicles(lp, opts.dim);
  }

  function drawDistrict(d, lp, opts) {
    const act = d.active !== false;
    const a = (act ? (opts.dim ? 0.34 : 1) : (opts.dim ? 0.24 : 0.72));
    const c = C(d.color);
    const focusId = opts.focus;
    const isFocus = focusId && focusId === d.id;
    // base platform
    isoBox(d.x, d.y, 150, 22, 0, d.color, a, isFocus || act);
    // buildings cluster (deterministic per district)
    const R = rng((d.x * 7 + d.y * 13) % 9973 + 3);
    const bl = [
      [0, 0, 54, 210], [-66, -50, 40, 150], [62, -46, 44, 168],
      [-58, 56, 42, 132], [64, 58, 38, 150],
    ];
    const cutaway = isFocus && opts.cutaway;
    bl.forEach(function (b, bi) {
      let hgt = b[3];
      if (cutaway && bi === 0) hgt = 14;   // roof peeled -> low interior
      isoBox(d.x + b[0], d.y + b[1], b[2], hgt, 22, d.color, a * (cutaway && bi === 0 ? 0.9 : 1), false);
      // windows / LEDs
      const p = proj(d.x + b[0], d.y + b[1], 22 + hgt);
      const lit = (bi % 2 === 0);
      ctx.save();
      ctx.globalAlpha = a * (0.5 + 0.5 * pulse(lp * 3 + bi));
      ctx.fillStyle = lit ? c.line : ahex(c.line, 0.5);
      ctx.fillRect(p.x - 5 * SC, p.y - 3 * SC, 10 * SC, 6 * SC);
      ctx.restore();
    });
    if (cutaway && isFocus) drawInterior(d, lp, a);
    // label
    const lp2 = isoPt(d.x, d.y);
    const labY = lp2.y + 74 * SC;
    chip(lp2.x - 150 * SC, labY, 300 * SC, 56 * SC,
      (d.icon || '') + ' ' + (d.name || d.id),
      act ? c.line : 'rgba(148,163,184,0.35)',
      act ? c.line : '#94A3B8', a * (isFocus ? 1 : 0.9), isFocus);
  }

  function drawInterior(d, lp, a) {
    // dollhouse cutaway floor grid + props
    const base = proj(d.x, d.y, 22);
    ctx.save();
    ctx.globalAlpha = a;
    const g = ctx.createRadialGradient(base.x, base.y, 8 * SC, base.x, base.y, 150 * SC);
    g.addColorStop(0, ahex(C(d.color).line, 0.22));
    g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(base.x, base.y, 150 * SC, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
    // desks (small iso boxes) with monitors
    const spots = [[-70, 20], [-20, 34], [34, 24], [72, -6]];
    spots.forEach(function (s, i) {
      const p = proj(d.x + s[0], d.y + s[1], 22);
      isoBox(d.x + s[0], d.y + s[1], 22, 16, 22, 'slate', a, false);
      // monitor
      ctx.save();
      ctx.globalAlpha = a;
      ctx.fillStyle = ahex(C('cyan').line, 0.85);
      ctx.shadowColor = C('cyan').line; ctx.shadowBlur = 9 * SC;
      ctx.fillRect(p.x - 16 * SC, p.y - 40 * SC, 32 * SC, 20 * SC);
      ctx.restore();
      // engineer head bobbing
      const bob = Math.sin(lp * 3 + i) * 1.5 * SC;
      glowDot(p.x + 20 * SC, p.y - 6 * SC + bob, 5 * SC, ahex(C('amber').line, 0.9), a);
    });
  }

  // ---------------------------------------------------------------- MODES
  const MODE_CAM = {
    world_overview:   { focus: null, z0: 1.02, z1: 1.10, pan: true },
    cutaway_arrival:  { focus: 'dev', z0: 0.95, z1: 2.05 },
    deep_ide:         { focus: 'dev', z0: 1.80, z1: 2.95 },
    source_ingest:    { focus: 'core', z0: 2.05, z1: 1.70 },
    cloud_process:    { focus: 'cloud', z0: 1.80, z1: 2.25 },
    warehouse_sql:    { focus: 'wh', z0: 2.10, z1: 2.55 },
    dag_orchestrate:  { focus: 'af', z0: 2.35, z1: 1.95 },
    failure_replay:   { focus: 'af', z0: 2.20, z1: 2.20 },
    arch_recap:       { focus: null, z0: 2.05, z1: 1.15, pan: true },
    verdict_out:      { focus: null, z0: 1.35, z1: 1.02, pan: true },
  };
  function focusPoint(mode) {
    const cfg = MODE_CAM[mode] || MODE_CAM.world_overview;
    if (cfg.focus && D_BY_ID[cfg.focus]) return districtPt(cfg.focus);
    return { x: WORLD_CX, y: WORLD_CY };
  }
  function updateCam(mode, lp) {
    const cfg = MODE_CAM[mode] || MODE_CAM.world_overview;
    const fp = focusPoint(mode);
    let tx = fp.x, ty = fp.y;
    if (cfg.pan) {
      // slow drift across the route
      const route = ROUTE.length ? ROUTE : DISTRICTS.map(function (d) { return d.id; });
      const seg = route.length > 1 ? lp * (route.length - 1) : 0;
      const i0 = Math.floor(seg), i1 = Math.min(route.length - 1, i0 + 1);
      const fr = seg - i0;
      const a = districtPt(route[i0]), b = districtPt(route[i1]);
      tx = lerp(a.x, b.x, fr); ty = lerp(a.y, b.y, fr);
    }
    const e = easeInOutCubic(lp);
    CAM.x = lerp(CAM.x, tx, 0.14 + 0.10 * (1 - e));
    CAM.y = lerp(CAM.y, ty, 0.14 + 0.10 * (1 - e));
    CAM.zoom = lerp(cfg.z0, cfg.z1, e);
    // shake for failure beat
    if (mode === 'failure_replay') {
      const sh = clamp01((lp - 0.12) / 0.14) * (1 - clamp01((lp - 0.72) / 0.20)) * 7 * SC;
      CAM.sx = Math.sin(lp * 42) * sh;
      CAM.sy = Math.cos(lp * 39) * sh;
    } else {
      CAM.sx *= 0.8; CAM.sy *= 0.8;
    }
  }

  const PRAND = rng(STATE.seed || 13);
  const PARTICLES = [];
  for (let i = 0; i < 40; i++) {
    PARTICLES.push({ x: PRAND() * BASE_W, y: SAFE_TOP + PRAND() * (SAFE_BOT - SAFE_TOP), r: 1 + PRAND() * 2.2, s: 0.3 + PRAND() * 0.9, o: 0.12 + PRAND() * 0.4 });
  }
  function drawFX(lp) {
    const m = STATE.motion || { packet: 1 };
    for (let i = 0; i < PARTICLES.length; i++) {
      const p = PARTICLES[i];
      const y = SAFE_TOP + (((p.y - SAFE_TOP) + lp * 34 * p.s) % (SAFE_BOT - SAFE_TOP));
      const x = p.x + Math.sin(lp * 2 + i) * 10;
      ctx.save();
      ctx.globalAlpha = p.o * (0.6 + 0.4 * Math.sin(lp * 6 + i));
      ctx.fillStyle = STATE.accent;
      ctx.beginPath(); ctx.arc(x, y, p.r * SC, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }
    const bx = (lp * (1.4 * m.packet)) % 1;
    const gx = lerp(-120, BASE_W + 120, bx);
    const g = ctx.createLinearGradient(gx - 150, 0, gx + 150, 0);
    g.addColorStop(0, 'rgba(56,189,248,0)');
    g.addColorStop(0.5, ahex(STATE.accent, 0.09));
    g.addColorStop(1, 'rgba(56,189,248,0)');
    ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, SAFE_TOP - 40, BASE_W, (SAFE_BOT - SAFE_TOP) + 80); ctx.restore();
  }
  function drawWipe(lp) {
    const p = clamp01(lp / 0.24);
    if (p >= 1) return;
    const x = lerp(-BASE_W * 0.35, BASE_W * 1.2, easeOut(p));
    const g = ctx.createLinearGradient(x - 170, 0, x + 170, BASE_H);
    g.addColorStop(0, 'rgba(56,189,248,0)');
    g.addColorStop(0.5, ahex(STATE.accent, 0.30 * (1 - p)));
    g.addColorStop(1, 'rgba(56,189,248,0)');
    ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, 0, BASE_W, BASE_H); ctx.restore();
  }

  // glowing pipeline portrait guide rail (keeps the world readable in 9:16)
  function drawRouteGlow(lp) {
    if (ROUTE.length < 2) return;
    ctx.save();
    ctx.lineWidth = 5 * SC * clamp(CAM.zoom, 0.7, 1.8);
    ctx.strokeStyle = ahex(STATE.accent, 0.55);
    ctx.shadowColor = STATE.accent; ctx.shadowBlur = 22 * SC;
    ctx.setLineDash([18 * SC, 14 * SC]);
    ctx.lineDashOffset = -(lp * 90);
    ctx.beginPath();
    ROUTE.forEach(function (id, i) {
      const d = D_BY_ID[id]; if (!d) return;
      const p = proj(d.x, d.y, 30);
      if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y);
    });
    ctx.stroke(); ctx.restore();
  }

  // ============ MODE: world_overview ============
  function modeWorldOverview(lp, wp) {
    drawWorld(lp, { dim: false });
    drawRouteGlow(lp);
    const rv = clamp01((lp - 0.06) / 0.35);
    chip(CXm() - 250 * SC, SAFE_TOP + 8 * SC, 500 * SC, 58 * SC, '🌐 8-DISTRICT ENTERPRISE WORLD · LIVE ROUTE', STATE.accent, STATE.accent, rv, true);
    txt('wide pan · route illuminate · ambient traffic alive', CXm(), SAFE_BOT - 46 * SC, 24, '#8A9AB5', 700, 'center', clamp01((lp - 0.6) / 0.3));
  }

  // ============ MODE: cutaway_arrival ============
  function modeCutawayArrival(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'dev', cutaway: lp > 0.42 });
    // peeled roof plate floating aside
    const d = D_BY_ID['dev'] || DISTRICTS[0];
    if (d) {
      const p = proj(d.x, d.y, 22);
      const pr = clamp01((lp - 0.40) / 0.30);
      ctx.save(); ctx.globalAlpha = pr * 0.9;
      ctx.translate(p.x + 130 * SC * easeOut(pr), p.y - 150 * SC * easeOut(pr));
      isoFloor(0, 0, 54, 'cyan', pr, ahex(C('cyan').line, 0.7));
      ctx.restore();
      chip(p.x - 180 * SC, p.y + 96 * SC, 360 * SC, 58 * SC, '🏠 roof peeled · interior open', C('cyan').line, C('cyan').line, pr, true);
    }
    const rv = clamp01((lp - 0.1) / 0.4);
    chip(CXm() - 240 * SC, SAFE_TOP + 8 * SC, 480 * SC, 56 * SC, '🔎 in-place cutaway · no scene cut', C('emerald').line, C('emerald').line, rv, true);
  }

  // ============ MODE: deep_ide ============
  function modeDeepIde(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'dev', cutaway: true });
    const w = CWm() * 0.90, x = CXm() - w / 2, y = SAFE_TOP + 60 * SC, h = (SAFE_BOT - SAFE_TOP) * 0.74;
    const rv = clamp01((lp - 0.04) / 0.30);
    card(x, y, w, h, C('cyan').line, 'rgba(7,12,24,0.94)', rv, true, C('cyan').glow, 22);
    // titlebar
    ctx.save(); ctx.globalAlpha = rv; ctx.fillStyle = 'rgba(148,163,184,0.12)';
    rr(x, y, w, 48 * SC, 20); ctx.fill();
    glowDot(x + 26 * SC, y + 24 * SC, 7 * SC, '#F43F5E', rv);
    glowDot(x + 50 * SC, y + 24 * SC, 7 * SC, '#F59E0B', rv);
    glowDot(x + 74 * SC, y + 24 * SC, 7 * SC, '#34D399', rv);
    ctx.restore();
    txt('pipeline.py — Cursor', x + w / 2, y + 24 * SC, 21, '#8A9AB5', 800, 'center', rv);
    // code area
    const lines = STATE.codeLines || [];
    const n = Math.max(1, lines.length);
    const revealed = Math.floor(clamp01((lp - 0.20) / 0.45) * n);
    const lh = (h - 120 * SC) / n;
    txt('1', x + 26 * SC, y + 78 * SC, 18, '#4B5A72', 700, 'right', rv);
    lines.forEach(function (ln, i) {
      const on = i < revealed;
      const yy = y + 78 * SC + i * lh;
      drawCodeLine(ln, x + 54 * SC, yy, 24, on ? 1 : 0.28);
      txt(String(i + 1), x + 26 * SC, yy, 18, i < revealed ? '#4B5A72' : 'rgba(75,90,114,0.4)', 700, 'right', rv);
    });
    // blinking cursor
    const cy = y + 78 * SC + Math.max(0, revealed - 1) * lh;
    if (pulse(lp * 4) > 0.4 && revealed > 0) txt('▍', x + 60 * SC + 12 * (lines[Math.max(0, revealed - 1)] || '').length * SC, cy, 24, C('cyan').line, 800, 'left', rv);
    // autocomplete tooltip
    const ta = clamp01((lp - 0.55) / 0.2);
    if (ta > 0.05) {
      card(x + w - 340 * SC, y + 120 * SC, 300 * SC, 96 * SC, C('violet').line, 'rgba(27,13,46,0.95)', ta, false, C('violet').glow, 12);
      txt('⟡ read_csv(…, chunksize=)', x + w - 320 * SC, y + 152 * SC, 22, '#E9D5FF', 700, 'left', ta);
      txt('↳ memory-safe streaming', x + w - 320 * SC, y + 188 * SC, 20, C('violet').line, 700, 'left', ta);
    }
    // live output drawer
    const da = clamp01((lp - 0.72) / 0.2);
    if (da > 0.05) {
      card(x, y + h - 150 * SC, w, 130 * SC, C('emerald').line, 'rgba(5,32,24,0.94)', da, false, C('emerald').glow, 16);
      txt('▸ LIVE OUTPUT', x + 30 * SC, y + h - 116 * SC, 22, C('emerald').line, 900, 'left', da, 1);
      txt('$ python pipeline.py', x + 30 * SC, y + h - 78 * SC, 24, '#C7D5EA', 700, 'left', da);
      txt('✓ 1,240,000 rows loaded · 28s', x + 30 * SC, y + h - 42 * SC, 24, C('emerald').line, 800, 'left', da);
    }
  }
  function drawCodeLine(ln, x, y, size, alpha) {
    const toks = String(ln).split(' ');
    let cx0 = x;
    toks.forEach(function (t, i) {
      let col = '#C7D5EA', wt = 600;
      if (String(ln).trim().startsWith('#')) { col = '#5B6B85'; }
      else if (/^(import|from|def|class|return|for|if|else|print|with|as)$/.test(t)) { col = C('violet').line; wt = 800; }
      else if (/^(pd|df|clean|s3)/.test(t)) { col = C('cyan').line; }
      else if (/['"].*['"]/.test(t) || /\.(csv|parquet|py)/.test(t)) { col = C('emerald').line; }
      else if (/^[\d.]+$/.test(t)) { col = C('amber').line; }
      txt(t, cx0, y, size, col, wt, 'left', alpha);
      cx0 += (t.length + 1) * size * 0.56 * SC;
    });
  }

  // ============ MODE: source_ingest ============
  function modeSourceIngest(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'core' });
    const d = D_BY_ID['core'] || { x: WORLD_CX, y: WORLD_CY, color: 'blue' };
    const p = proj(d.x, d.y, 22);
    const z = clamp(CAM.zoom, 0.6, 2.6);
    const rv = clamp01((lp - 0.05) / 0.32);
    // DB cylinders
    for (let i = 0; i < 3; i++) {
      dbCylinder(p.x - 60 * SC * z + i * 60 * SC * z, p.y + 20 * SC * z, 26 * SC * z, 60 * SC * z, 'blue', rv * (0.6 + 0.4 * pulse(lp * 2 + i)));
    }
    // CDC delta log stream
    const sa = clamp01((lp - 0.35) / 0.25);
    squiggle(p.x - 100 * SC * z, p.y - 80 * SC * z, p.x + 120 * SC * z, p.y - 120 * SC * z, 16, ahex(C('amber').line, 0.6), 2.4, sa, lp * 8);
    arrowSeg(p.x - 120 * SC * z, p.y + 120 * SC * z, p.x + 180 * SC * z, p.y + 60 * SC * z, C('cyan').line, 4, sa, true, 15);
    // labels
    const sr = STATE.source || {};
    card(CXm() - 280 * SC, SAFE_TOP + 8 * SC, 560 * SC, 112 * SC, C('blue').line, 'rgba(9,17,40,0.9)', rv, true, C('blue').glow, 18);
    txt('🏦 ' + (sr.name || 'CORE OLTP'), CXm() - 250 * SC, SAFE_TOP + 44 * SC, 26, '#EAF1FB', 900, 'left', rv);
    txt((sr.sub || '') + ' · ' + (sr.window || ''), CXm() - 250 * SC, SAFE_TOP + 82 * SC, 22, '#8A9AB5', 700, 'left', rv);
    chip(CXm() + 40 * SC, SAFE_TOP + 40 * SC, 210 * SC, 50 * SC, 'Δ ' + (sr.delta || '52 GB/day'), C('amber').line, C('amber').line, rv, true);
    txt('AWS DMS replication pipe · CDC delta stream', CXm(), SAFE_BOT - 44 * SC, 24, '#8A9AB5', 700, 'center', clamp01((lp - 0.55) / 0.3));
  }
  function dbCylinder(x, y, rx, h, col, alpha) {
    const c = C(col);
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.fillStyle = c.left; ctx.strokeStyle = c.line; ctx.lineWidth = 2 * SC;
    ctx.beginPath(); ctx.ellipse(x, y, rx, rx * 0.4, 0, 0, Math.PI); ctx.lineTo(x - rx, y - h); ctx.ellipse(x, y - h, rx, rx * 0.4, 0, Math.PI, 0, true); ctx.closePath();
    ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(x, y - h, rx, rx * 0.4, 0, 0, Math.PI * 2);
    ctx.fillStyle = c.top; ctx.fill(); ctx.stroke();
    for (let i = 1; i <= 2; i++) {
      ctx.beginPath(); ctx.ellipse(x, y - h + i * h / 3, rx, rx * 0.4, 0, 0, Math.PI); ctx.stroke();
    }
    ctx.restore();
  }

  // ============ MODE: cloud_process ============
  function modeCloudProcess(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'cloud' });
    const d = D_BY_ID['cloud'] || { x: WORLD_CX, y: WORLD_CY, color: 'amber' };
    const p = proj(d.x, d.y, 22);
    const z = clamp(CAM.zoom, 0.6, 2.6);
    // VPC perimeter fence (diamond)
    const rv = clamp01((lp - 0.05) / 0.3);
    isoFloor(d.x, d.y, 210, 'amber', rv, ahex(C('amber').line, 0.5));
    // S3 buckets
    const s3 = STATE.s3 || [];
    s3.forEach(function (b, i) {
      const a = clamp01((lp - (0.18 + i * 0.12)) / 0.22);
      const bx = p.x - 130 * SC * z + i * 130 * SC * z, by = p.y + 40 * SC * z;
      isoBox(d.x - 90 + i * 90, d.y + 40, 34, 40, 22, b.color || 'emerald', a, true);
      txt(b.name || '', bx, by + 70 * SC * z, 20, C(b.color || 'emerald').line, 800, 'center', a);
      hbar(bx - 46 * SC * z, by + 84 * SC * z, 92 * SC * z, 8 * SC * z, b.pct || 0.7, C(b.color || 'emerald').line, a, true);
    });
    // Lambda / Glue workers + IAM shield
    const wa = clamp01((lp - 0.45) / 0.25);
    txt('λ Lambda', p.x - 120 * SC * z, p.y - 120 * SC * z, 22, C('orange').line, 800, 'center', wa);
    txt('✦ Glue', p.x + 10 * SC * z, p.y - 150 * SC * z, 22, C('amber').line, 800, 'center', wa);
    ctx.save(); ctx.globalAlpha = wa;
    ctx.strokeStyle = C('cyan').line; ctx.fillStyle = ahex(C('cyan').line, 0.18); ctx.lineWidth = 3 * SC;
    ctx.beginPath(); ctx.moveTo(p.x + 110 * SC * z, p.y - 190 * SC * z);
    ctx.lineTo(p.x + 138 * SC * z, p.y - 205 * SC * z); ctx.lineTo(p.x + 166 * SC * z, p.y - 190 * SC * z);
    ctx.lineTo(p.x + 166 * SC * z, p.y - 150 * SC * z); ctx.lineTo(p.x + 138 * SC * z, p.y - 128 * SC * z);
    ctx.lineTo(p.x + 110 * SC * z, p.y - 150 * SC * z); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore();
    txt('IAM', p.x + 138 * SC * z, p.y - 165 * SC * z, 18, C('cyan').line, 900, 'center', wa);
    chip(CXm() - 230 * SC, SAFE_TOP + 8 * SC, 460 * SC, 56 * SC, '☁ AWS CLOUD · VPC · S3 · GLUE', C('amber').line, C('amber').line, rv, true);
    txt('raw → processed → curated · IAM guards every hop', CXm(), SAFE_BOT - 44 * SC, 24, '#8A9AB5', 700, 'center', clamp01((lp - 0.6) / 0.3));
  }

  // ============ MODE: warehouse_sql ============
  function modeWarehouseSql(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'wh' });
    const d = D_BY_ID['wh'] || { x: WORLD_CX, y: WORLD_CY, color: 'cyan' };
    const p = proj(d.x, d.y, 22);
    const z = clamp(CAM.zoom, 0.6, 2.6);
    const rv = clamp01((lp - 0.05) / 0.3);
    // tiers towers
    const tiers = STATE.tiers || [];
    tiers.forEach(function (t, i) {
      const a = clamp01((lp - (0.14 + i * 0.14)) / 0.24);
      isoBox(d.x - 130 + i * 130, d.y - 30, 42, 110 + i * 30, 22, t.color || 'cyan', a, true);
      const tp = proj(d.x - 130 + i * 130, d.y - 30, 22 + 110 + i * 30);
      txt(t.name || '', tp.x, tp.y - 26 * SC, 21, C(t.color || 'cyan').line, 900, 'center', a);
      txt(t.sub || '', tp.x, tp.y - 4 * SC, 17, '#8A9AB5', 700, 'center', a);
      if (i < tiers.length - 1) arrowSeg(tp.x + 52 * SC, tp.y + 12 * SC, tp.x + 108 * SC, tp.y + 12 * SC, C('amber').line, 3, a, true, 12);
    });
    // star-schema blocks
    const fa = clamp01((lp - 0.5) / 0.25);
    const fxp = p.x + 120 * SC * z, fyp = p.y + 130 * SC * z;
    isoBox(d.x + 120, d.y + 130, 32, 26, 22, 'amber', fa, true); txt('FACT', fxp, fyp - 40 * SC * z, 18, C('amber').line, 900, 'center', fa);
    [[-64, -40], [64, -40], [-64, 60], [64, 60]].forEach(function (o) {
      isoBox(d.x + 120 + o[0], d.y + 130 + o[1], 22, 18, 22, 'cyan', fa, false);
    });
    txt('dim_date · dim_customer · dim_product', fxp, fyp + 52 * SC * z, 18, C('cyan').line, 700, 'center', fa);
    // SQL result grid
    const ga = clamp01((lp - 0.68) / 0.22);
    if (ga > 0.05) {
      const gw = CWm() * 0.86, gx = CXm() - gw / 2, gy = SAFE_BOT - 250 * SC;
      card(gx, gy, gw, 200 * SC, C('emerald').line, 'rgba(7,12,24,0.94)', ga, false, C('emerald').glow, 16);
      txt('▸ SELECT * FROM l2.orders_daily LIMIT 4', gx + 26 * SC, gy + 36 * SC, 22, '#C7D5EA', 700, 'left', ga);
      const rows = [['1001', 'Mumbai', '₹4,200'], ['1002', 'Pune', '₹1,850'], ['1003', 'Delhi', '₹7,600'], ['1004', 'Chennai', '₹2,300']];
      rows.forEach(function (r, i) {
        const ry = gy + 76 * SC + i * 32 * SC;
        const hl = (i === 1);
        if (hl) { ctx.save(); ctx.globalAlpha = ga * 0.45; ctx.fillStyle = C('emerald').line; rr(gx + 20 * SC, ry - 12 * SC, gw - 40 * SC, 26 * SC, 8); ctx.fill(); ctx.restore(); }
        txt(r[0], gx + 40 * SC, ry, 20, hl ? '#DBFBE9' : '#94A3B8', 700, 'left', ga);
        txt(r[1], gx + 220 * SC, ry, 20, hl ? '#DBFBE9' : '#94A3B8', 700, 'left', ga);
        txt(r[2], gx + 430 * SC, ry, 20, hl ? C('emerald').line : '#94A3B8', 800, 'left', ga);
      });
    }
    chip(CXm() - 250 * SC, SAFE_TOP + 8 * SC, 500 * SC, 56 * SC, '❄ SNOWFLAKE · L0 → L1 → L2 · STAR SCHEMA', C('cyan').line, C('cyan').line, rv, true);
  }

  // ============ MODE: dag_orchestrate ============
  function modeDagOrchestrate(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'af' });
    const dag = STATE.dag || [];
    const n = Math.max(1, dag.length);
    const w = CWm() * 0.90, x = CXm() - w / 2, y = SAFE_TOP + 90 * SC, h = (SAFE_BOT - SAFE_TOP) * 0.62;
    const rv = clamp01((lp - 0.04) / 0.28);
    card(x, y, w, h, C('emerald').line, 'rgba(7,12,24,0.94)', rv, true, C('emerald').glow, 20);
    txt('🔀 AIRFLOW DAG · daily_pipeline', x + 30 * SC, y + 34 * SC, 24, C('emerald').line, 900, 'left', rv, 1);
    // scheduler heartbeat
    glowDot(x + w - 40 * SC, y + 34 * SC, 9 * SC, C('emerald').line, rv * (0.4 + 0.6 * pulse(lp * 3)));
    const rowY = y + 110 * SC, rowH = (h - 150 * SC) / n;
    const bx = x + 110 * SC;
    dag.forEach(function (t, i) {
      const a = clamp01((lp - (0.16 + i * 0.12)) / 0.24);
      const ty = rowY + i * rowH;
      const st = t.state || 'queued';
      const col = st === 'success' ? 'emerald' : (st === 'running' ? 'amber' : 'slate');
      if (i > 0) arrowSeg(bx, ty - rowH + 22 * SC, bx, ty - 14 * SC, ahex(C(col).line, 0.7), 2.6, a, false, 11);
      glowDot(bx, ty, (st === 'running' ? 15 : 11) * SC, C(col).line, a * (st === 'running' ? 0.6 + 0.4 * pulse(lp * 5) : 1));
      card(bx + 40 * SC, ty - 26 * SC, w - 260 * SC, 52 * SC, C(col).line, 'rgba(9,17,40,0.85)', a, st === 'running', st === 'running' ? C(col).glow : null, 12);
      txt(t.name || '', bx + 64 * SC, ty - 4 * SC, 22, '#EAF1FB', 800, 'left', a);
      txt(st, bx + 64 * SC, ty + 20 * SC, 17, C(col).line, 700, 'left', a);
      txt((t.dur || '--') + ' · ' + st, x + w - 40 * SC, ty, 20, C(col).line, 800, 'right', a);
    });
    chip(CXm() - 240 * SC, SAFE_TOP + 8 * SC, 480 * SC, 54 * SC, 'queued → running → success · live durations', STATE.accent, STATE.accent, rv, true);
  }

  // ============ MODE: failure_replay ============
  function modeFailureReplay(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'af' });
    const f = STATE.failure || {};
    const w = CWm() * 0.90, x = CXm() - w / 2, y = SAFE_TOP + 70 * SC, h = (SAFE_BOT - SAFE_TOP) * 0.66;
    const broken = lp < 0.5;
    const acc = broken ? 'rose' : 'emerald';
    const rv = clamp01((lp - 0.03) / 0.25);
    card(x, y, w, h, C(acc).line, broken ? 'rgba(37,8,16,0.94)' : 'rgba(5,32,24,0.94)', rv, true, C(acc).glow, 20);
    txt(broken ? '❌ PRODUCTION FAILURE' : '✅ RECOVERED IN PLACE', x + 30 * SC, y + 36 * SC, 26, C(acc).line, 900, 'left', rv, 1);
    // failing node
    const nx = x + w / 2, ny = y + 150 * SC;
    const sh = broken ? Math.sin(lp * 50) * 4 * SC : 0;
    glowDot(nx + sh, ny, 34 * SC, C(acc).line, rv * (0.5 + 0.5 * pulse(lp * 6)));
    txt(broken ? '⚠' : '✓', nx + sh, ny, 40, '#FFFFFF', 900, 'center', rv);
    // error / fix text
    txt(f.title || 'MemoryError', nx, ny + 74 * SC, 30, C(acc).line, 900, 'center', rv);
    txt(broken ? (f.detail || '') : (f.fix_detail || ''), nx, ny + 112 * SC, 23, '#C7D5EA', 700, 'center', rv);
    // before -> after bars
    const tr = clamp01((lp - 0.5) / 0.3);
    if (tr > 0.02) {
      arrowSeg(nx, ny + 150 * SC, nx, ny + 200 * SC, C('amber').line, 4, tr, false, 16);
      chip(nx - 240 * SC, y + h - 96 * SC, 480 * SC, 60 * SC, '🔧 FIX: ' + (f.fix || ''), C('emerald').line, C('emerald').line, tr, true);
    }
    // rose -> emerald squiggle crossing
    if (broken) squiggle(x + 60 * SC, y + h - 60 * SC, x + w - 60 * SC, y + h - 60 * SC, 20, ahex(C('rose').line, 0.55), 2.4, rv, lp * 8);
    chip(CXm() - 200 * SC, SAFE_TOP + 8 * SC, 400 * SC, 54 * SC, broken ? '🔴 bottleneck live' : '🟢 recovered', C(acc).line, C(acc).line, rv, true);
  }

  // ============ MODE: arch_recap ============
  function modeArchRecap(lp, wp) {
    drawWorld(lp, { dim: false });
    drawRouteGlow(lp);
    const tr = STATE.tradeoff || [];
    const rv = clamp01((lp - 0.35) / 0.3);
    const w = CWm() * 0.9, x = CXm() - w / 2, y = SAFE_BOT - 300 * SC;
    card(x, y, w, 250 * SC, STATE.accent, 'rgba(9,17,40,0.94)', rv, true, ahex(STATE.accent, 0.5), 20);
    txt('⚖️ TRADE-OFF · COST vs LATENCY', x + 30 * SC, y + 36 * SC, 24, STATE.accent, 900, 'left', rv, 1);
    tr.forEach(function (row, i) {
      const ry = y + 92 * SC + i * 48 * SC;
      txt(row.label || '', x + 30 * SC, ry, 22, '#C7D5EA', 700, 'left', rv);
      hbar(x + 210 * SC, ry - 8 * SC, w * 0.30, 14 * SC, row.left, 'rgba(148,163,184,0.85)', rv, false);
      hbar(x + 210 * SC + w * 0.34, ry - 8 * SC, w * 0.30, 14 * SC, row.right, STATE.accent, rv, true);
    });
    chip(CXm() - 250 * SC, SAFE_TOP + 8 * SC, 500 * SC, 54 * SC, 'multi-district recap · pick balanced', STATE.accent, STATE.accent, rv, true);
  }

  // ============ MODE: verdict_out ============
  function modeVerdictOut(lp, wp) {
    drawWorld(lp, { dim: !(lp > 0.5) });
    drawRouteGlow(lp);
    const vv = clamp01((lp - 0.35) / 0.3);
    const bw = CWm() * 0.9, bx = CXm() - bw / 2, by = SAFE_BOT - 300 * SC;
    ctx.save();
    ctx.globalAlpha = vv;
    ctx.shadowColor = C('emerald').glow; ctx.shadowBlur = 40 * SC;
    ctx.fillStyle = ahex(C('emerald').line, 0.16); ctx.strokeStyle = C('emerald').line; ctx.lineWidth = 4 * SC;
    rr(bx, by, bw, 150 * SC, 22); ctx.fill(); ctx.stroke();
    ctx.restore();
    txt('🏁 FINAL VERDICT', CXm(), by + 48 * SC, 30, C('emerald').line, 900, 'center', vv, 2);
    txt('8-district world · live pipelines · shipped', CXm(), by + 100 * SC, 26, '#EAF1FB', 800, 'center', vv);
   const metrics = STATE.metrics || [];
    const mw = CWm() * 0.28, mg = CWm() * 0.05;
    metrics.slice(0, 3).forEach(function (m, i) {
      const mxx = CXm() - (mw * 1.5 + mg) + i * (mw + mg);
      const a2 = clamp01((lp - (0.6 + i * 0.07)) / 0.2);
      card(mxx, SAFE_TOP + 8 * SC + i * 0, mw, 108 * SC, 'rgba(148,163,184,0.24)', 'rgba(9,17,40,0.86)', a2, false, null, 16);
      txt(m[0], mxx + mw / 2, SAFE_TOP + 48 * SC, 40, '#FFFFFF', 900, 'center', a2);
      txt(m[1], mxx + mw / 2, SAFE_TOP + 90 * SC, 19, '#8A9AB5', 800, 'center', a2, 1);
    });
  }

  // ---- HUD: radar minimap + telemetry ----
  function drawMinimap() {
    const size = 150 * SC, mx = SAFE_R + 0 - size - 14 * SC, my = SAFE_TOP + 8 * SC;
    const rad = size / 2, mcx = mx + rad, mcy = my + rad;
    ctx.save();
    ctx.globalAlpha = 0.92;
    ctx.fillStyle = 'rgba(7,12,24,0.82)';
    rr(mx, my, size, size, 16); ctx.fill();
    ctx.strokeStyle = ahex(STATE.accent, 0.5); ctx.lineWidth = 2 * SC; ctx.stroke();
    // sweep
    const sw = (progressLP * 1.4) % 1;
    const ang = sw * Math.PI * 2;
    const g = ctx.createLinearGradient(mcx, mcy, mcx + Math.cos(ang) * rad, mcy + Math.sin(ang) * rad);
    g.addColorStop(0, ahex(STATE.accent, 0.0)); g.addColorStop(1, ahex(STATE.accent, 0.35));
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.moveTo(mcx, mcy); ctx.arc(mcx, mcy, rad - 6 * SC, ang - 0.6, ang + 0.6); ctx.closePath(); ctx.fill();
    // dots
    const minX = 220, maxX = 1200, minY = 200, maxY = 1200;
    DISTRICTS.forEach(function (d) {
      const px = mx + 14 * SC + ((d.x - minX) / (maxX - minX)) * (size - 28 * SC);
      const py = my + 14 * SC + ((d.y - minY) / (maxY - minY)) * (size - 28 * SC);
      glowDot(px, py, (d.active !== false ? 4.4 : 2.6) * SC, C(d.color).line, d.active !== false ? 0.95 : 0.4);
    });
    // camera marker
    const cx = mx + 14 * SC + ((clamp(CAM.x, minX, maxX) - minX) / (maxX - minX)) * (size - 28 * SC);
    const cy = my + 14 * SC + ((clamp(CAM.y, minY, maxY) - minY) / (maxY - minY)) * (size - 28 * SC);
    ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2 * SC;
    ctx.beginPath(); ctx.arc(cx, cy, 7 * SC, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
    txt('RADAR', mx + 8 * SC, my + size + 14 * SC, 16, '#8A9AB5', 800, 'left', 0.9, 2);
  }

  function CXm() { return (SAFE_L + SAFE_R) / 2; }
  function CWm() { return SAFE_R - SAFE_L; }

  let progressLP = 0, progressWP = 0;
  function draw() {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const lp = progressLP, wp = progressWP;
    const m = STATE.mode;
    updateCam(m, lp);
    ctx.save();
    ctx.scale(SC, SC);
    const introA = smooth(clamp01(lp / 0.10));
    const outroA = 1 - smooth(clamp01((lp - 0.90) / 0.10));
    ctx.globalAlpha = Math.min(introA, outroA);
    ctx.translate(CAM.sx, CAM.sy);
    drawFX(lp);
    if (m === 'world_overview') modeWorldOverview(lp, wp);
    else if (m === 'cutaway_arrival') modeCutawayArrival(lp, wp);
    else if (m === 'deep_ide') modeDeepIde(lp, wp);
    else if (m === 'source_ingest') modeSourceIngest(lp, wp);
    else if (m === 'cloud_process') modeCloudProcess(lp, wp);
    else if (m === 'warehouse_sql') modeWarehouseSql(lp, wp);
    else if (m === 'dag_orchestrate') modeDagOrchestrate(lp, wp);
    else if (m === 'failure_replay') modeFailureReplay(lp, wp);
    else if (m === 'arch_recap') modeArchRecap(lp, wp);
    else modeVerdictOut(lp, wp);
    drawMinimap();
    ctx.restore();
    drawWipe(lp);
    // letterbox vignette top/bottom
    ctx.save();
    const vg = ctx.createLinearGradient(0, 0, 0, SAFE_TOP + 60 * SC);
    vg.addColorStop(0, 'rgba(5,8,20,0.40)'); vg.addColorStop(0.2, 'rgba(5,8,20,0)');
    ctx.fillStyle = vg; ctx.fillRect(0, 0, BASE_W, SAFE_TOP + 60 * SC);
    ctx.restore();
  }

  window.__setStudioProgress = function (lp, wp) {
    progressLP = clamp01(lp);
    progressWP = clamp01(wp !== undefined ? wp : lp);
    const cap = document.getElementById('captionText');
    const cf = clamp01((progressWP - 0.05) / 0.30);
    cap.style.opacity = (0.15 + 0.85 * cf).toFixed(3);
    document.getElementById('capBar').style.width = (progressWP * 100).toFixed(1) + '%';
    const ctaRow = document.getElementById('ctaRow');
    if (STATE.mode === 'verdict_out') {
      ctaRow.classList.add('on');
      ctaRow.style.opacity = clamp01((progressWP - 0.40) / 0.25).toFixed(3);
    } else {
      ctaRow.classList.remove('on');
    }
    draw();
  };
  window.__setStudioProgress(0.0, 0.0);
</script>
</body>
</html>"""


def render_v10_mega_world_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    prev_scene: Optional[Dict[str, Any]] = None,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
) -> Path:
    """Renders continuous Studio V10 "Mega Tech World Pro" 2.5D frames+HUD for a scene."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    duration = max(1.2, float(scene.get("duration", 4.5)))
    total_frames = max(18, int(round(duration * max(15, int(fps or VIDEO_FPS)))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        try:
            old.unlink()
        except Exception:
            pass

    html_doc = _build_mega_world_html(scene, prev_scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames

    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="lp_wp",
    ):
        return out_dir

    # Graceful headless Pillow fallback (identical contract to other Studio engines)
    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (7, 11, 20))
    draw = ImageDraw.Draw(img)
    draw.text((70, 130), f"{vd.get('headline_white', '')} {vd.get('headline_accent', '')}", fill=(232, 238, 249))
    draw.rectangle([60, 300, w - 60, 700], outline=(56, 189, 248), width=3)
    draw.text((80, 330), "Mega Tech World: Dev -> OLTP -> Cloud -> Warehouse -> Airflow", fill=(147, 163, 183))
    draw.rectangle([60, 730, w - 60, 1130], outline=(52, 211, 153), width=3)
    draw.text((80, 760), "2.5D isometric districts · in-place cutaway · ambient traffic", fill=(110, 231, 183))
    draw.text((80, 1180), "Failure -> in-place recovery (OOM -> chunk + Parquet)", fill=(252, 165, 165))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir
