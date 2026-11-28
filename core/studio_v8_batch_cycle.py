"""
Studio V8 — SOD·BOD·EOD Batch Cycle Control Room Renderer.

A BFSI / banking "nightly batch" control-room engine for the topic:
"SOD, BOD Aur EOD Batch Processing Cycles Kaise Chalte Hain?"
(EOD close -> overnight batch window -> SOD/BOD business-date roll -> market open)

Signature components (9:16 vertical, full-motion, deterministic):
  - Batch Window Countdown : 22:00 -> 06:00 (480 min) hero ring with live sweep
  - Business Clock Dial    : 24h dial with EOD / SOD-BOD / intraday markers
  - Business Date vs Calendar Date + cut-off timeline
  - Dependency DAG Topology: 9-node job graph with curved edges + critical path glow
  - Triggers               : time / file sensor / event toggles + recurring schedules
  - Data Lineage           : Trade -> Positions -> Valuation -> PnL -> GL (with row spark)
  - SLA Window             : 480 min window vs 320 min critical path + slack gauge
  - Failure Anatomy        : impact of late file / stuck sensor / straggler / rerun
  - Recovery Playbook      : exponential backoff + checkpoint + idempotency
  - Reconciliation         : control totals + breaks + 99.999% match donut
  - Orchestrator Compare   : legacy cron vs modern declared-DAG
  - Batch Waterfall (Gantt) : overlapping jobs with glowing critical bars

Driven by `window.__setStudioProgress(linP, wordP)` (voice-synced, arg_order="lp_wp").
14-scene arc: cycle_hook -> clock_anatomy -> business_date -> dag_topology -> critical_path ->
triggers -> dependency_gate -> sla_window -> failure_anatomy -> recovery_playbook ->
reconciliation -> orchestrator_compare -> batch_waterfall -> verdict_cta.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, OUTPUT_DIR, VIDEO_FPS
from core.tone_engine import get_tone_profile

_ACCENT_HEX = {
    "cyan": "#38BDF8",
    "slate": "#64748B",
    "blue": "#60A5FA",
    "emerald": "#10B981",
    "violet": "#A855F7",
    "purple": "#A855F7",
    "amber": "#F59E0B",
    "rose": "#EF4444",
    "danger": "#EF4444",
}

_VALID_MODES = {
    "cycle_hook",
    "clock_anatomy",
    "business_date",
    "dag_topology",
    "critical_path",
    "triggers",
    "dependency_gate",
    "sla_window",
    "failure_anatomy",
    "recovery_playbook",
    "reconciliation",
    "orchestrator_compare",
    "batch_waterfall",
    "verdict_cta",
}


def _tone_batch_motion(tone: str, role: str, scene_tone: Optional[str]) -> Dict[str, float]:
    """Maps Script Tone to clock sweep + scan speed (voice-sync feel)."""
    prof = get_tone_profile(tone, scene_tone=scene_tone, role=role)
    t_key = prof.get("key", "whiteboard_analogy")
    if t_key in ("fireship_octane", "youth_friend_turbo", "cage_match_vs", "myth_buster_contrarian"):
        return {"sweep": 1.15, "scan": 1.28, "pulse": 1.22}
    if t_key in ("war_story_postmortem", "dramatic_performance", "bigtech_reverse_engineer"):
        return {"sweep": 1.04, "scan": 1.06, "pulse": 1.04}
    return {"sweep": 1.0, "scan": 1.0, "pulse": 1.0}


_DEF_WINDOW = {"start": "22:00", "end": "06:00", "mins": 480}
_DEF_PATH = {"mins": 320, "label": "5h 20m"}
_DEF_SLACK = {"mins": 160, "label": "2h 40m"}

_DEF_DAG_NODES = [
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
_DEF_DAG_EDGES = [
    ["extract", "stage"], ["extract", "trade"], ["stage", "reference"],
    ["trade", "positions"], ["positions", "reference"], ["positions", "valuation"],
    ["positions", "pnl"], ["valuation", "glpost"], ["pnl", "glpost"],
    ["trade", "report"], ["report", "pnl"],
]
_DEF_CRITICAL = ["trade", "positions", "valuation", "glpost"]

_DEF_LINEAGE = [
    {"label": "Trade", "count": "12.4M", "color": "blue"},
    {"label": "Positions", "count": "1.2M", "color": "cyan"},
    {"label": "Valuation", "count": "1.2M", "color": "violet"},
    {"label": "PnL", "count": "1.2M", "color": "amber"},
    {"label": "GL Post", "count": "48k", "color": "emerald"},
]

_DEF_TRIGGERS = [
    {"icon": "T", "label": "Time / Cron", "sub": "next fire 22:00:00", "color": "cyan", "on": True},
    {"icon": "F", "label": "File Sensor", "sub": "waiting · MT feed", "color": "amber", "on": False},
    {"icon": "E", "label": "Event", "sub": "upstream success", "color": "violet", "on": False},
]

_DEF_FAILURES = [
    {"label": "Late MT file", "sev": 0.90, "color": "rose"},
    {"label": "Stuck sensor", "sev": 0.80, "color": "rose"},
    {"label": "Straggler task", "sev": 0.60, "color": "amber"},
    {"label": "DB contention", "sev": 0.50, "color": "amber"},
    {"label": "Non-idempotent rerun", "sev": 0.70, "color": "violet"},
    {"label": "No timeout guard", "sev": 0.45, "color": "amber"},
]

_DEF_BACKOFF = [1, 2, 4, 8, 16]

_DEF_RECON = {"matched": "1,198,402", "breaks": "3", "pct": "99.999%"}

_DEF_COMPARE = [
    {"label": "shell chaining", "old": 0.20, "new": 0.95},
    {"label": "declared deps", "old": 0.25, "new": 0.90},
    {"label": "auto-retry", "old": 0.20, "new": 0.90},
    {"label": "backfill by date", "old": 0.15, "new": 0.85},
]

_DEF_GANTT = [
    {"label": "Extract", "x": 2, "w": 26, "color": "blue", "crit": False},
    {"label": "Stage", "x": 12, "w": 22, "color": "cyan", "crit": False},
    {"label": "Valuation", "x": 32, "w": 30, "color": "violet", "crit": True},
    {"label": "PnL", "x": 50, "w": 22, "color": "amber", "crit": False},
    {"label": "GL Post", "x": 60, "w": 24, "color": "emerald", "crit": True},
    {"label": "Report", "x": 72, "w": 26, "color": "slate", "crit": False},
]

_DEF_KPIS: Dict[str, List[List[str]]] = {
    "cycle_hook": [["Window", "480m"], ["Jobs", "6,000"], ["Open", "06:00"]],
    "clock_anatomy": [["EOD", "22:00"], ["SOD/BOD", "06:00"], ["Cycle", "24h"]],
    "business_date": [["BD", "06-14"], ["CD", "06-13"], ["Cut-off", "21:45"]],
    "dag_topology": [["Jobs", "6,000"], ["Order", "DAG"], ["Edges", "11"]],
    "critical_path": [["Path", "320m"], ["Slack", "160m"], ["Longest", "5h20"]],
    "triggers": [["Cron", "TIME"], ["Sensor", "FILE"], ["Event", "UP"]],
    "dependency_gate": [["Stages", "5"], ["Trades", "12.4M"], ["GL", "48k"]],
    "sla_window": [["Window", "480m"], ["Path", "320m"], ["Used", "67%"]],
    "failure_anatomy": [["Modes", "6"], ["Top", "MT file"], ["Risk", "HIGH"]],
    "recovery_playbook": [["Backoff", "1-16m"], ["Retries", "3"], ["Keys", "idem"]],
    "reconciliation": [["Matched", "1.19M"], ["Breaks", "3"], ["Scope", "BD"]],
    "orchestrator_compare": [["Old", "CRON"], ["New", "DAG"], ["Wins", "4"]],
    "batch_waterfall": [["Jobs", "6"], ["Window", "480m"], ["Overlap", "YES"]],
    "verdict_cta": [["Path", "320m"], ["Breach", "0"], ["Streams", "24"]],
}


def _as_list(val: Any, default: List[Any]) -> List[Any]:
    out = [d for d in val if isinstance(d, dict)] if isinstance(val, list) else []
    return out if out else [dict(d) if isinstance(d, dict) else d for d in default]


def _merge_dict(base: Dict[str, Any], val: Any) -> Dict[str, Any]:
    out = dict(base)
    if isinstance(val, dict):
        for k in out:
            if k in val and val[k] not in (None, ""):
                out[k] = val[k]
    return out


def _build_batch_cycle_html(
    scene: Dict[str, Any],
    prev_scene: Optional[Dict[str, Any]],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    mode = str(vd.get("scene_mode") or "cycle_hook").strip()
    if mode not in _VALID_MODES:
        mode = "cycle_hook"

    accent_hex = _ACCENT_HEX.get(str(vd.get("accent_color") or "cyan"), "#38BDF8")
    motion = _tone_batch_motion(tone, str(scene.get("role") or ""), scene.get("scene_tone"))
    sc = min(width, height) / 1080.0
    is_wide = width > height

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )

    window = _merge_dict(_DEF_WINDOW, vd.get("window"))
    path = _merge_dict(_DEF_PATH, vd.get("path"))
    slack = _merge_dict(_DEF_SLACK, vd.get("slack"))
    recon = _merge_dict(_DEF_RECON, vd.get("recon"))

    dag_nodes = _as_list(vd.get("dag_nodes"), _DEF_DAG_NODES)
    dag_edges = [e for e in (vd.get("dag_edges") or _DEF_DAG_EDGES) if isinstance(e, (list, tuple)) and len(e) == 2]
    if not dag_edges:
        dag_edges = list(_DEF_DAG_EDGES)
    critical = [str(x) for x in (vd.get("critical") or _DEF_CRITICAL)]
    lineage = _as_list(vd.get("lineage"), _DEF_LINEAGE)
    triggers = _as_list(vd.get("triggers"), _DEF_TRIGGERS)
    failures = _as_list(vd.get("failures"), _DEF_FAILURES)
    backoff = vd.get("backoff") if isinstance(vd.get("backoff"), list) and vd.get("backoff") else list(_DEF_BACKOFF)
    compare = _as_list(vd.get("compare"), _DEF_COMPARE)
    gantt = _as_list(vd.get("gantt"), _DEF_GANTT)

    kpis_raw = vd.get("kpis")
    kpis = [list(k) for k in kpis_raw] if isinstance(kpis_raw, list) and kpis_raw else [list(k) for k in _DEF_KPIS.get(mode, [["Window", "480m"], ["Path", "320m"], ["Jobs", "6,000"]])]

    cta = dict(vd.get("cta") or {})

    state_json = json.dumps({
        "mode": mode,
        "accent": accent_hex,
        "motion": motion,
        "window": window,
        "path": path,
        "slack": slack,
        "jobs": str(vd.get("jobs") or "6,000"),
        "naiveRisk": str(vd.get("naive_risk") or "1 in 4"),
        "optRisk": str(vd.get("opt_risk") or "0"),
        "streams": str(vd.get("streams") or "6 → 24"),
        "dagNodes": dag_nodes,
        "dagEdges": dag_edges,
        "critical": critical,
        "lineage": lineage,
        "triggers": triggers,
        "failures": failures,
        "backoff": backoff,
        "recon": recon,
        "compare": compare,
        "gantt": gantt,
    }, ensure_ascii=False)

    hud_pill = html.escape(str(vd.get("hud_pill") or scene.get("role", "BATCH CYCLE").upper()))
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))
    question = html.escape(str(vd.get("question") or ""))
    caption = html.escape(str(vd.get("caption") or scene.get("narration") or ""))

    option_a = html.escape(str(cta.get("option_a") or "✅ Optimized DAG"))
    option_b = html.escape(str(cta.get("option_b") or "❌ Legacy Cron"))
    footer_note = html.escape(str(cta.get("footer_note") or "Save this before your next batch window!"))
    cta_label_a = html.escape(str(cta.get("label_a") or "BEFORE"))
    cta_label_b = html.escape(str(cta.get("label_b") or "AFTER"))

    kpi_html = "".join(
        f'<div class="kpi"><span class="k">{html.escape(str(kk[0]))}</span>'
        f'<span class="v">{html.escape(str(kk[1] if len(kk) > 1 else ""))}</span></div>'
        for kk in kpis
    )

    tmpl = _TEMPLATE
    repl = {
        "%%W%%": str(width),
        "%%H%%": str(height),
        "%%SC%%": ("1.0" if not is_wide else f"{sc:.3f}"),
        "%%ACCENT%%": accent_hex,
        "%%WM%%": wm_html,
        "%%PILL%%": hud_pill,
        "%%HW%%": h_white,
        "%%HA%%": h_accent,
        "%%QUESTION%%": question,
        "%%CAPTION%%": caption,
        "%%KPIS%%": kpi_html,
        "%%OPT_A%%": option_a,
        "%%OPT_B%%": option_b,
        "%%CTA_NOTE%%": footer_note,
        "%%CTA_LA%%": cta_label_a,
        "%%CTA_LB%%": cta_label_b,
        "%%STATE%%": state_json,
    }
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
    --bg1: #0C1220;
    --ink: #E8EEF9;
    --muted: #8A9AB5;
    --accent: %%ACCENT%%;
  }
  html, body {
    width: %%W%%px; height: %%H%%px; overflow: hidden;
    background: radial-gradient(circle at 50% 8%, rgba(56,189,248,0.10) 0%, var(--bg1) 46%, var(--bg0) 100%);
    color: var(--ink);
    font-family: "Nirmala UI", "Segoe UI", "Noto Sans Devanagari", system-ui, sans-serif;
  }
  .grid-bg {
    position: absolute; inset: 0; opacity: 0.10;
    background-image:
      linear-gradient(rgba(148,163,184,0.30) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148,163,184,0.30) 1px, transparent 1px);
    background-size: calc(48px * var(--sc)) calc(48px * var(--sc));
  }
  #stage { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 2; }

  .hud {
    position: absolute; top: 0; left: 0; width: 100%; z-index: 6;
    padding: calc(40px * var(--sc)) calc(54px * var(--sc)) calc(26px * var(--sc));
    display: flex; flex-direction: column; align-items: center; text-align: center;
    background: linear-gradient(180deg, rgba(5,8,20,0.96) 0%, rgba(7,12,28,0.80) 68%, rgba(7,12,28,0.0) 100%);
  }
  .hud-top { width: 100%; display: flex; align-items: center; justify-content: space-between; margin-bottom: calc(12px * var(--sc)); }
  .wm-pill {
    padding: calc(8px * var(--sc)) calc(20px * var(--sc)); border-radius: 999px;
    background: rgba(15,23,42,0.85); border: 1.5px solid rgba(148,163,184,0.30);
    font-size: calc(23px * var(--sc)); font-weight: 800; color: var(--ink);
  }
  .wm-pill .at { color: #FB923C; }
  .hud-pill {
    display: inline-flex; align-items: center; gap: calc(9px * var(--sc));
    padding: calc(7px * var(--sc)) calc(20px * var(--sc)); border-radius: 999px;
    background: rgba(9,17,40,0.72); border: 1.6px solid var(--accent);
    font-size: calc(20px * var(--sc)); font-weight: 900; letter-spacing: calc(2.4px * var(--sc)); color: var(--accent);
  }
  .hud-pill .dot { width: calc(10px * var(--sc)); height: calc(10px * var(--sc)); border-radius: 50%; background: var(--accent); box-shadow: 0 0 14px var(--accent); }
  .headline {
    font-size: calc(53px * var(--sc)); font-weight: 900; line-height: 1.1;
    color: #FFFFFF; text-shadow: 0 6px 26px rgba(0,0,0,0.66); max-width: calc(960px * var(--sc));
  }
  .headline .acc { color: var(--accent); }
  .question {
    margin-top: calc(10px * var(--sc)); font-size: calc(26px * var(--sc)); font-weight: 700;
    color: #C7D5EA; max-width: calc(900px * var(--sc)); line-height: 1.3;
  }
  .kpis { display: flex; gap: calc(12px * var(--sc)); margin-top: calc(16px * var(--sc)); flex-wrap: wrap; justify-content: center; }
  .kpi {
    display: inline-flex; align-items: center; gap: calc(8px * var(--sc));
    padding: calc(7px * var(--sc)) calc(16px * var(--sc)); border-radius: calc(14px * var(--sc));
    background: rgba(11,18,38,0.92); border: 1.6px solid rgba(148,163,184,0.24);
    font-size: calc(21px * var(--sc)); font-weight: 800; color: var(--ink);
  }
  .kpi .k { color: var(--muted); font-weight: 700; }
  .kpi .v { font-family: "Cascadia Code", "Consolas", monospace; font-variant-numeric: tabular-nums; color: var(--accent); }

  .safe-bottom {
    position: absolute; left: 0; bottom: 0; width: 100%; z-index: 6;
    padding: calc(26px * var(--sc)) calc(60px * var(--sc)) calc(44px * var(--sc));
    display: flex; flex-direction: column; align-items: center; gap: calc(16px * var(--sc));
    background: linear-gradient(0deg, rgba(5,8,20,0.96) 0%, rgba(7,12,28,0.80) 62%, rgba(7,12,28,0.0) 100%);
  }
  .caption-wrap { width: 100%; text-align: center; }
  .caption {
    font-size: calc(35px * var(--sc)); font-weight: 800; line-height: 1.34; color: #F1F6FF;
    text-shadow: 0 4px 18px rgba(0,0,0,0.72); min-height: calc(46px * var(--sc));
  }
  .cap-track { margin-top: calc(12px * var(--sc)); width: 100%; height: calc(6px * var(--sc)); border-radius: 999px; background: rgba(148,163,184,0.18); overflow: hidden; }
  .cap-bar { height: 100%; width: 0%; border-radius: 999px; background: linear-gradient(90deg, var(--accent), #10B981); }
  .cta-row { display: none; gap: calc(20px * var(--sc)); width: 100%; justify-content: center; }
  .cta-row.on { display: flex; }
  .cta-btn {
    flex: 1; padding: calc(20px * var(--sc)) calc(24px * var(--sc)); border-radius: calc(18px * var(--sc));
    background: rgba(11,18,38,0.94); border: 2.2px solid rgba(148,163,184,0.36);
    display: flex; flex-direction: column; align-items: center; gap: calc(6px * var(--sc));
    font-size: calc(28px * var(--sc)); font-weight: 900; color: var(--ink);
  }
  .cta-btn .lab { font-size: calc(19px * var(--sc)); letter-spacing: calc(2px * var(--sc)); color: var(--muted); font-weight: 800; }
  .cta-btn.b { border-color: #EF4444; box-shadow: 0 0 30px rgba(239,68,68,0.26); }
  .cta-btn.a { border-color: #10B981; box-shadow: 0 0 30px rgba(16,185,129,0.30); }
  .cta-note { font-size: calc(24px * var(--sc)); font-weight: 800; color: #FACC15; }
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <canvas id="stage" width="%%W%%" height="%%H%%"></canvas>

  <div class="hud">
    <div class="hud-top">
      <div class="wm-pill">%%WM%%</div>
      <div class="hud-pill"><span class="dot"></span>%%PILL%%</div>
    </div>
    <div class="headline">%%HW%% <span class="acc">%%HA%%</span></div>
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
    cyan:    { fill: '#0B2A3A', stroke: '#38BDF8', glow: 'rgba(56,189,248,0.55)' },
    blue:    { fill: '#0B1E3A', stroke: '#60A5FA', glow: 'rgba(96,165,250,0.55)' },
    slate:   { fill: '#1B2230', stroke: '#64748B', glow: 'rgba(100,116,139,0.40)' },
    emerald: { fill: '#062A21', stroke: '#10B981', glow: 'rgba(16,185,129,0.55)' },
    violet:  { fill: '#1B1036', stroke: '#A855F7', glow: 'rgba(168,85,247,0.58)' },
    amber:   { fill: '#2A1F05', stroke: '#F59E0B', glow: 'rgba(245,158,11,0.55)' },
    rose:    { fill: '#2A0D13', stroke: '#EF4444', glow: 'rgba(239,68,68,0.60)' },
    danger:  { fill: '#2A0D13', stroke: '#EF4444', glow: 'rgba(239,68,68,0.60)' },
  };
  function C(k) { return COLORS[k] || COLORS.cyan; }
  function clamp01(v) { return Math.max(0, Math.min(1, Number(v) || 0)); }
  function smooth(t) { t = clamp01(t); return t * t * (3 - 2 * t); }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function easeOut(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }
  function ahex(hex, a) {
    const h = String(hex || '#38BDF8').replace('#', '');
    const r = parseInt(h.substring(0, 2), 16), g = parseInt(h.substring(2, 4), 16), b = parseInt(h.substring(4, 6), 16);
    return 'rgba(' + r + ',' + g + ',' + b + ',' + a + ')';
  }

  const BASE_W = 1080, BASE_H = H / SC;
  const PAD_X = Math.round(BASE_W * 0.075);
  const L = PAD_X, R = BASE_W - PAD_X, CW = R - L, CX = BASE_W / 2;
  const TOP = Math.round(BASE_H * 0.205), BOT = Math.round(BASE_H * 0.79);
  const STG_H = BOT - TOP;

  function rr(x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }
  function card(x, y, w, h, stroke, fill, alpha) {
    ctx.save();
    if (alpha !== undefined) ctx.globalAlpha = alpha;
    ctx.fillStyle = fill || 'rgba(148,163,184,0.05)';
    ctx.strokeStyle = stroke || 'rgba(148,163,184,0.18)';
    ctx.lineWidth = 2 * SC;
    rr(x, y, w, h, 22 * SC);
    ctx.fill(); ctx.stroke();
    ctx.restore();
  }
  function txt(s, x, y, size, color, weight, align, alpha, ls) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.fillStyle = color || '#E8EEF9';
    ctx.textAlign = align || 'center';
    ctx.textBaseline = 'middle';
    ctx.font = (weight || 700) + ' ' + Math.round(size * SC) + 'px "Segoe UI","Noto Sans Devanagari",system-ui,sans-serif';
    if (ls && ('letterSpacing' in ctx)) ctx.letterSpacing = (ls * SC) + 'px';
    ctx.fillText(String(s), x, y);
    if (ls && ('letterSpacing' in ctx)) ctx.letterSpacing = '0px';
    ctx.restore();
  }
  function glowDot(x, y, r, col, alpha) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.shadowColor = col; ctx.shadowBlur = 20 * SC;
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }
  function arcSeg(cx, cy, r, a1, a2, col, wdt, alpha) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.strokeStyle = col; ctx.lineWidth = wdt * SC; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.arc(cx, cy, r, a1, a2); ctx.stroke();
    ctx.restore();
  }
  function arrowSeg(x1, y1, x2, y2, col, wdt, alpha, dash) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = wdt * SC; ctx.lineCap = 'round';
    if (dash) ctx.setLineDash([8 * SC, 7 * SC]);
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    ctx.setLineDash([]);
    const ang = Math.atan2(y2 - y1, x2 - x1), sz = 11 * SC;
    ctx.beginPath(); ctx.moveTo(x2, y2);
    ctx.lineTo(x2 - sz * Math.cos(ang - 0.42), y2 - sz * Math.sin(ang - 0.42));
    ctx.lineTo(x2 - sz * Math.cos(ang + 0.42), y2 - sz * Math.sin(ang + 0.42));
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  function nodeBox(n, color, focus, alpha) {
    const c = C(color);
    const h = 112;
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    if (focus) { ctx.shadowColor = c.glow; ctx.shadowBlur = 30 * SC; }
    ctx.fillStyle = focus ? ahex(c.stroke, 0.16) : 'rgba(148,163,184,0.055)';
    ctx.strokeStyle = focus ? c.stroke : 'rgba(148,163,184,0.22)';
    ctx.lineWidth = (focus ? 3 : 1.8) * SC;
    rr(n.x, n.y, n.w, h, 20 * SC); ctx.fill(); ctx.stroke();
    ctx.restore();
    txt(n.label, n.x + n.w / 2, n.y + (n.sub ? 44 : 56), 30, '#EAF1FB', 800, 'center', alpha);
    if (n.sub) txt(n.sub, n.x + n.w / 2, n.y + 78, 21, focus ? c.stroke : '#8A9AB5', 700, 'center', alpha);
  }
  function edgePts(a, b) {
    a.cx = a.x + a.w / 2; a.cy = a.y + 56; b.cx = b.x + b.w / 2; b.cy = b.y + 56;
    const dx = b.cx - a.cx, dy = b.cy - a.cy;
    const adx = Math.abs(dx) || 0.001, ady = Math.abs(dy) || 0.001;
    let sx, sy, ex, ey;
    if (adx * 112 > ady * a.w) {
      const s = Math.sign(dx) || 1;
      sx = a.cx + s * a.w / 2; sy = a.cy + dy * (Math.abs(sx - a.cx) / adx);
      ex = b.cx - s * b.w / 2; ey = b.cy - dy * (Math.abs(b.cx - ex) / adx);
    } else {
      const s = Math.sign(dy) || 1;
      sy = a.cy + s * 56; sx = a.cx + dx * (Math.abs(sy - a.cy) / ady);
      ey = b.cy - s * 56; ex = b.cx - dx * (Math.abs(b.cy - ey) / ady);
    }
    return { sx: sx, sy: sy, ex: ex, ey: ey };
  }
  function popup(x, y, w, title, val, color, ax, ay, alpha) {
    const c = C(color), h = 96;
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.strokeStyle = c.stroke; ctx.lineWidth = 1.6 * SC;
    ctx.setLineDash([7 * SC, 7 * SC]);
    const tx = (ax > x + w) ? x + w : (ax < x ? x : x + w / 2);
    const ty = (ay < y) ? y : y + h;
    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(tx, ty); ctx.stroke();
    ctx.setLineDash([]);
    ctx.shadowColor = c.glow; ctx.shadowBlur = 22 * SC;
    ctx.fillStyle = 'rgba(8,13,26,0.96)'; ctx.strokeStyle = c.stroke; ctx.lineWidth = 2 * SC;
    rr(x, y, w, h, 18 * SC); ctx.fill(); ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = c.stroke;
    rr(x, y, 8 * SC, h, 4 * SC); ctx.fill();
    ctx.restore();
    txt(title, x + 28 * SC, y + 34 * SC, 22, '#8A9AB5', 800, 'left', alpha, 1.5);
    txt(val, x + 28 * SC, y + 68 * SC, 30, '#FFFFFF', 900, 'left', alpha);
  }
  function gauge(cx, cy, r, pct, color, label, val, alpha) {
    const c = C(color);
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.lineWidth = 22 * SC; ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgba(148,163,184,0.16)';
    ctx.beginPath(); ctx.arc(cx, cy, r, Math.PI * 0.75, Math.PI * 2.25); ctx.stroke();
    ctx.strokeStyle = c.stroke; ctx.shadowColor = c.glow; ctx.shadowBlur = 24 * SC;
    ctx.beginPath(); ctx.arc(cx, cy, r, Math.PI * 0.75, Math.PI * 0.75 + Math.PI * 1.5 * clamp01(pct)); ctx.stroke();
    ctx.restore();
    txt(val, cx, cy - 6 * SC, 46, '#FFFFFF', 900, 'center', alpha);
    txt(label, cx, cy + 30 * SC, 20, '#8A9AB5', 800, 'center', alpha, 2);
  }
  function donut(cx, cy, r, segs, label, val, alpha) {
    const tot = segs.reduce(function (s, x) { return s + x.v; }, 0) || 1;
    let a = -Math.PI / 2;
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.lineWidth = 30 * SC;
    ctx.strokeStyle = 'rgba(148,163,184,0.14)';
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
    for (let i = 0; i < segs.length; i++) {
      const frac = segs[i].v / tot;
      const a2 = a + Math.PI * 2 * frac;
      const c = C(segs[i].color);
      ctx.strokeStyle = c.stroke; ctx.shadowColor = c.glow; ctx.shadowBlur = 20 * SC;
      ctx.beginPath(); ctx.arc(cx, cy, r, a, a2); ctx.stroke();
      a = a2;
    }
    ctx.restore();
    txt(val, cx, cy - 4 * SC, 42, '#FFFFFF', 900, 'center', alpha);
    txt(label, cx, cy + 34 * SC, 19, '#8A9AB5', 800, 'center', alpha, 1.5);
  }
  function spark(x, y, w, h, vals, color, alpha) {
    if (!vals.length) return;
    const mx = Math.max.apply(null, vals), mn = Math.min.apply(null, vals), rg = (mx - mn) || 1;
    const c = C(color);
    const pts = vals.map(function (v, i) {
      return [x + i * w / Math.max(1, vals.length - 1), y + h - (v - mn) / rg * h];
    });
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.beginPath(); ctx.moveTo(pts[0][0], y + h);
    pts.forEach(function (p) { ctx.lineTo(p[0], p[1]); });
    ctx.lineTo(pts[pts.length - 1][0], y + h); ctx.closePath();
    ctx.fillStyle = ahex(c.stroke, 0.14); ctx.fill();
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
    pts.forEach(function (p) { ctx.lineTo(p[0], p[1]); });
    ctx.strokeStyle = c.stroke; ctx.lineWidth = 3 * SC; ctx.lineJoin = 'round';
    ctx.shadowColor = c.glow; ctx.shadowBlur = 16 * SC; ctx.stroke();
    ctx.restore();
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
  function pulse(t) { return 0.5 + 0.5 * Math.sin(t * Math.PI * 2); }

  let progressLP = 0, progressWP = 0;
  function rv(a, b) { return clamp01((progressLP - a) / (b - a)); }
  function rvw(a, b) { return clamp01((progressWP - a) / (b - a)); }

  // ================= MODE: cycle_hook =================
  function modeCycleHook(lp, wp) {
    const cx = CX, cy = TOP + STG_H * 0.40, rr2 = Math.min(CW * 0.30, STG_H * 0.26);
    ctx.save(); ctx.lineWidth = 34 * SC; ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgba(148,163,184,0.14)';
    ctx.beginPath(); ctx.arc(cx, cy, rr2, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
    const sw = smooth(lp * 1.1);
    arcSeg(cx, cy, rr2, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * sw, C('danger').stroke, 34, 1);
    // tick beacons
    for (let i = 0; i < 60; i++) {
      const a = -Math.PI / 2 + i / 60 * Math.PI * 2;
      const r1 = rr2 + 30 * SC, r2 = rr2 + (i % 5 === 0 ? 46 : 34) * SC;
      arcSeg(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1, 0.1, a, a + 0.001, 'rgba(148,163,184,0.30)', 3, 1);
      ctx.save();
      ctx.strokeStyle = (i / 60) < sw ? C('danger').stroke : 'rgba(148,163,184,0.30)';
      ctx.lineWidth = 3 * SC;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
      ctx.lineTo(cx + Math.cos(a) * r2, cy + Math.sin(a) * r2);
      ctx.stroke(); ctx.restore();
    }
    txt('22:00', cx, cy - 20 * SC, 110, '#FFFFFF', 900);
    txt('EOD TRIGGER', cx, cy + 44 * SC, 26, '#8A9AB5', 800, 'center', 1, 4);
    txt('T-' + Math.round(480 * (1 - sw)) + ' min', cx, cy + 88 * SC, 26, C('danger').stroke, 800);
    // alert beacons
    glowDot(cx + rr2 + 120 * SC, cy - 150 * SC, 8 * SC, C('danger').stroke, 0.7 + 0.3 * pulse(lp * 2));
    glowDot(cx - rr2 - 130 * SC, cy - 130 * SC, 6 * SC, C('amber').stroke, 0.6 + 0.4 * pulse(lp * 2 + 0.3));
    glowDot(cx + rr2 + 90 * SC, cy + 120 * SC, 6 * SC, C('danger').stroke, 0.6 + 0.4 * pulse(lp * 2 + 0.6));
    txt(STATE.jobs + ' JOBS · ONE FAIL = TRADING BLOCKED', cx, TOP + STG_H * 0.82, 28, '#FCA5A5', 900, 'center', rv(0.4, 0.7), 1);
    popup(L, BOT - 150 * SC, 300 * SC, 'WINDOW', STATE.window.start + '–' + STATE.window.end + ' · ' + STATE.window.mins + 'm', 'cyan', L + 120 * SC, BOT - 170 * SC, rv(0.45, 0.72));
    popup(R - 300 * SC, BOT - 150 * SC, 300 * SC, 'BREACH RISK', STATE.naiveRisk + ' nights', 'danger', R - 150 * SC, BOT - 170 * SC, rv(0.55, 0.8));
  }

  // ================= MODE: clock_anatomy =================
  function modeClock(lp, wp) {
    const cx = CX, cy = TOP + STG_H * 0.42, RR = Math.min(CW * 0.34, STG_H * 0.30);
    arcSeg(cx, cy, RR, 0, Math.PI * 2, 'rgba(148,163,184,0.20)', 4, 1);
    for (let h = 0; h < 24; h++) {
      const a = h / 24 * Math.PI * 2 - Math.PI / 2;
      const r1 = RR - (h % 6 === 0 ? 34 * SC : 20 * SC);
      arcSeg(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1, 0.01, a, a + 0.001, 'rgba(148,163,184,0.45)', h % 6 === 0 ? 6 : 3, 1);
      ctx.save();
      ctx.strokeStyle = 'rgba(148,163,184,0.45)';
      ctx.lineWidth = (h % 6 === 0 ? 6 : 3) * SC;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
      ctx.lineTo(cx + Math.cos(a) * RR, cy + Math.sin(a) * RR);
      ctx.stroke(); ctx.restore();
    }
    function pt(hr, r) { const a = hr / 24 * Math.PI * 2 - Math.PI / 2; return [cx + Math.cos(a) * r, cy + Math.sin(a) * r]; }
    const a22 = 22 / 24 * Math.PI * 2 - Math.PI / 2, a6 = 6 / 24 * Math.PI * 2 - Math.PI / 2;
    arcSeg(cx, cy, RR, a6, a22, C('cyan').stroke, 16, 0.85 * rv(0.15, 0.5));
    const markers = [[22, 'EOD', 'danger'], [6, 'SOD/BOD', 'emerald'], [2, 'batch', 'violet']];
    markers.forEach(function (mk, i) {
      const p = pt(mk[0], RR);
      const ap = rv(0.3 + i * 0.12, 0.55 + i * 0.12);
      if (ap <= 0) return;
      glowDot(p[0], p[1], 12 * SC, C(mk[2]).stroke, ap);
      const lp2 = pt(mk[0], RR - 96 * SC);
      txt(mk[1], lp2[0], lp2[1], 26, '#EAF1FB', 800, 'center', ap);
    });
    // rotating hand
    const aNow = (-Math.PI / 2) + (lp * 2 * Math.PI) % (Math.PI * 2);
    arrowSeg(cx, cy, cx + Math.cos(aNow) * (RR - 40 * SC), cy + Math.sin(aNow) * (RR - 40 * SC), '#EAF1FB', 5, 0.9);
    glowDot(cx, cy, 12 * SC, C('cyan').stroke, 1);
    txt('24H', cx, cy - 14 * SC, 40, '#FFFFFF', 900);
    txt('BUSINESS CLOCK', cx, cy + 26 * SC, 20, '#8A9AB5', 800, 'center', 1, 4);
    popup(R - 280 * SC, BOT - 140 * SC, 270 * SC, 'BD ROLLS', 'at SOD / BOD', 'emerald', R - 120 * SC, BOT - 160 * SC, rv(0.6, 0.85));
  }

  // ================= MODE: business_date =================
  function modeBusinessDate(lp, wp) {
    const cy0 = TOP + STG_H * 0.14, cw = CW * 0.40, ch = STG_H * 0.30;
    card(L, cy0, cw, ch, C('cyan').stroke, 'rgba(11,26,40,0.7)', rv(0.05, 0.3));
    txt('BD', L + cw / 2, cy0 + ch * 0.30, 60, C('cyan').stroke, 900, 'center', rv(0.05, 0.3));
    txt('2024-06-14', L + cw / 2, cy0 + ch * 0.58, 40, '#EAF1FB', 800, 'center', rv(0.12, 0.36));
    txt('new business day', L + cw / 2, cy0 + ch * 0.82, 24, '#8A9AB5', 700, 'center', rv(0.18, 0.42));
    card(R - cw, cy0, cw, ch, 'rgba(148,163,184,0.30)', 'rgba(148,163,184,0.05)', rv(0.15, 0.4));
    txt('CD', R - cw / 2, cy0 + ch * 0.30, 60, '#94A3B8', 900, 'center', rv(0.15, 0.4));
    txt('2024-06-13', R - cw / 2, cy0 + ch * 0.58, 40, '#EAF1FB', 800, 'center', rv(0.2, 0.45));
    txt('calendar date', R - cw / 2, cy0 + ch * 0.82, 24, '#8A9AB5', 700, 'center', rv(0.25, 0.5));
    arrowSeg(L + cw + 20 * SC, cy0 + ch / 2, R - cw - 20 * SC, cy0 + ch / 2, C('emerald').stroke, 5, rv(0.4, 0.7));
    txt('roll', CX, cy0 + ch / 2 - 34 * SC, 26, C('emerald').stroke, 800, 'center', rv(0.4, 0.7));
    // cut-off timeline
    const ty = TOP + STG_H * 0.62, tw = CW;
    card(L, ty, tw, 130 * SC, 'rgba(148,163,184,0.22)', 'rgba(148,163,184,0.05)', rv(0.5, 0.72));
    ctx.save();
    ctx.fillStyle = 'rgba(148,163,184,0.20)';
    rr(L + 40 * SC, ty + 62 * SC, tw - 80 * SC, 12 * SC, 6 * SC); ctx.fill();
    const fr = rv(0.55, 0.9);
    ctx.fillStyle = ahex(C('amber').stroke, 0.72);
    rr(L + 40 * SC, ty + 62 * SC, (tw - 80 * SC) * 0.86 * fr, 12 * SC, 6 * SC); ctx.fill();
    ctx.restore();
    glowDot(L + 40 * SC + (tw - 80 * SC) * 0.86, ty + 68 * SC, 11 * SC, C('amber').stroke, rv(0.7, 0.95));
    txt('18:00', L + 44 * SC, ty + 34 * SC, 22, '#8A9AB5', 700, 'left');
    txt('cut-off 21:45', R - 44 * SC, ty + 34 * SC, 24, C('amber').stroke, 800, 'right');
    popup(L, BOT - 130 * SC, 300 * SC, 'LATE FILE', 'delays the whole chain', 'danger', L + 130 * SC, BOT - 150 * SC, rv(0.75, 0.95));
  }

  // ================= DAG shared =================
  function drawDag(highlight, lp) {
    const NM = {};
    STATE.dagNodes.forEach(function (n) { NM[n.id] = n; });
    const critSet = {};
    STATE.critical.forEach(function (id) { critSet[id] = true; });
    STATE.dagEdges.forEach(function (e) {
      const a = NM[e[0]], b = NM[e[1]];
      if (!a || !b) return;
      const p = edgePts(a, b);
      const hot = highlight && critSet[e[0]] && critSet[e[1]];
      arrowSeg(p.sx, p.sy, p.ex, p.ey, hot ? C('emerald').stroke : 'rgba(148,163,184,0.55)', hot ? 5 : 2.4, (highlight && !hot) ? 0.28 : 1);
    });
    STATE.dagNodes.forEach(function (n) {
      const hot = highlight && critSet[n.id];
      const dim = highlight && !hot;
      nodeBox(n, hot ? 'emerald' : 'cyan', hot, dim ? 0.34 : 1);
    });
  }

  // ================= MODE: dag_topology =================
  function modeDag(lp, wp) {
    drawDag(false, lp);
    // fan-out popup near extract
    const nm = STATE.dagNodes[0];
    popup(R - 300 * SC, TOP + 10 * SC, 290 * SC, 'FAN-OUT', '1 → 3 dependencies', 'cyan', nm.x + nm.w, nm.y + 40 * SC, rv(0.4, 0.7));
    // hover cursor on Positions
    const hp = rv(0.5, 0.85);
    if (hp > 0) {
      const hn = STATE.dagNodes[4];
      const mx = hn.x + hn.w * 0.62, my = hn.y + 96 * SC;
      ctx.save();
      ctx.globalAlpha = hp;
      ctx.fillStyle = '#FFFFFF'; ctx.strokeStyle = '#0A0F1C'; ctx.lineWidth = 2 * SC;
      ctx.beginPath();
      ctx.moveTo(mx, my); ctx.lineTo(mx, my + 34 * SC); ctx.lineTo(mx + 9 * SC, my + 25 * SC);
      ctx.lineTo(mx + 17 * SC, my + 40 * SC); ctx.lineTo(mx + 24 * SC, my + 36 * SC);
      ctx.lineTo(mx + 16 * SC, my + 21 * SC); ctx.lineTo(mx + 26 * SC, my + 20 * SC);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.restore();
    }
  }

  // ================= MODE: critical_path =================
  function modeCriticalPath(lp, wp) {
    drawDag(true, lp);
    popup(L, TOP + 10 * SC, 300 * SC, 'CRITICAL PATH', STATE.path.label + ' (' + STATE.path.mins + 'm)', 'emerald', L + 160 * SC, TOP + 120 * SC, rv(0.45, 0.72));
    txt('Trade → Positions → Valuation → GL Post', CX, BOT - 70 * SC, 30, C('emerald').stroke, 800, 'center', rv(0.55, 0.85));
  }

  // ================= MODE: triggers =================
  function modeTriggers(lp, wp) {
    const rowH = STG_H * 0.20, gap = STG_H * 0.045;
    STATE.triggers.forEach(function (t, i) {
      const y = TOP + i * (rowH + gap);
      const ap = rv(0.08 + i * 0.14, 0.34 + i * 0.14);
      const c = C(t.color);
      card(L, y, CW, rowH, i === 0 ? c.stroke : 'rgba(148,163,184,0.22)', 'rgba(148,163,184,0.05)', ap);
      ctx.save(); ctx.globalAlpha = ap; ctx.fillStyle = c.stroke; rr(L, y, 10 * SC, rowH, 5 * SC); ctx.fill(); ctx.restore();
      ctx.save();
      ctx.globalAlpha = ap;
      ctx.fillStyle = ahex(c.stroke, 0.16); ctx.strokeStyle = c.stroke; ctx.lineWidth = 2.4 * SC;
      ctx.beginPath(); ctx.arc(L + 84 * SC, y + rowH / 2, 40 * SC, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.restore();
      txt(t.icon, L + 84 * SC, y + rowH / 2, 38, c.stroke, 900, 'center', ap);
      txt(t.label, L + 160 * SC, y + rowH * 0.38, 36, '#EAF1FB', 800, 'left', ap);
      txt(t.sub, L + 160 * SC, y + rowH * 0.66, 24, '#8A9AB5', 700, 'left', ap);
      // toggle
      const on = t.on || (i === 0);
      const txx = R - 160 * SC, tyy = y + rowH / 2;
      ctx.save();
      ctx.globalAlpha = ap;
      ctx.fillStyle = on ? ahex(C('emerald').stroke, 0.28) : 'rgba(148,163,184,0.12)';
      ctx.strokeStyle = on ? C('emerald').stroke : 'rgba(148,163,184,0.3)';
      ctx.lineWidth = 2 * SC;
      rr(txx, tyy - 22 * SC, 96 * SC, 44 * SC, 22 * SC); ctx.fill(); ctx.stroke();
      ctx.fillStyle = on ? C('emerald').stroke : '#94A3B8';
      ctx.beginPath(); ctx.arc(txx + (on ? 74 : 22) * SC, tyy, 16 * SC, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    });
    // recurring chip
    const ry = BOT - 92 * SC;
    ctx.save();
    ctx.fillStyle = ahex(C('cyan').stroke, 0.16); ctx.strokeStyle = C('cyan').stroke; ctx.lineWidth = 2.4 * SC;
    rr(CX - 210 * SC, ry, 420 * SC, 62 * SC, 31 * SC); ctx.fill(); ctx.stroke();
    ctx.restore();
    txt('🔁  recurring · daily at 22:00', CX, ry + 31 * SC, 26, C('cyan').stroke, 800, 'center', rv(0.7, 0.92));
  }

  // ================= MODE: dependency_gate =================
  function modeDependencyGate(lp, wp) {
    const cells = STATE.lineage;
    const n = cells.length, gap = 26 * SC, w = (CW - gap * (n - 1)) / n, y = TOP + STG_H * 0.16, h = 220 * SC;
    cells.forEach(function (it, i) {
      const x = L + i * (w + gap);
      const ap = rv(0.06 + i * 0.10, 0.28 + i * 0.10);
      const c = C(it.color);
      card(x, y, w, h, c.stroke, 'rgba(148,163,184,0.05)', ap);
      txt(it.label, x + w / 2, y + 70 * SC, 30, '#EAF1FB', 800, 'center', ap);
      txt(it.count, x + w / 2, y + 130 * SC, 36, c.stroke, 900, 'center', ap);
      glowDot(x + w / 2, y + 176 * SC, 8 * SC, c.stroke, ap);
      if (i < n - 1) arrowSeg(x + w + 2 * SC, y + h / 2, x + w + gap - 2 * SC, y + h / 2, 'rgba(148,163,184,0.6)', 3, ap);
    });
    // row-count spark
    const sy = y + h + STG_H * 0.10;
    card(L, sy, CW, STG_H * 0.22, 'rgba(148,163,184,0.2)', 'rgba(148,163,184,0.04)', rv(0.55, 0.78));
    spark(L + 40 * SC, sy + 40 * SC, CW - 80 * SC, STG_H * 0.13, [12.4, 1.2, 1.2, 1.2, 1.2, 0.048], 'emerald', rv(0.6, 0.9));
    txt('rows shrink as they aggregate downstream', CX, sy + STG_H * 0.195, 24, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
    popup(R - 300 * SC, TOP + 6 * SC, 290 * SC, 'STAGE GATE', 'slow gate = chain slips', 'amber', R - 150 * SC, y, rv(0.5, 0.75));
  }

  // ================= MODE: sla_window =================
  function modeSlaWindow(lp, wp) {
    const bw = CW * 0.66;
    let y = TOP + STG_H * 0.14;
    txt('BATCH WINDOW · 22:00 → 06:00', CX, y - 46 * SC, 28, '#8A9AB5', 800, 'center', 1, 2);
    // window bar
    card(L, y, bw, 96 * SC, C('cyan').stroke, 'rgba(148,163,184,0.05)', rv(0.05, 0.3));
    hbar(L + 18 * SC, y + 34 * SC, bw - 36 * SC, 28 * SC, rv(0.1, 0.55), C('cyan').stroke, 1, false);
    txt(STATE.window.mins + ' min WINDOW', L + bw / 2, y + 48 * SC, 30, '#FFFFFF', 800, 'center', rv(0.05, 0.3));
    // gauge
    gauge(R - 150 * SC, TOP + STG_H * 0.30, 130 * SC, 0.67, 'amber', 'USED', '67%', rv(0.3, 0.6));
    // path bar
    y += 150 * SC;
    const pathFrac = STATE.path.mins / STATE.window.mins;
    card(L, y, bw, 96 * SC, C('emerald').stroke, 'rgba(148,163,184,0.05)', rv(0.35, 0.6));
    hbar(L + 18 * SC, y + 34 * SC, bw - 36 * SC, 28 * SC, pathFrac * rv(0.4, 0.8), C('emerald').stroke, 1, true);
    txt('critical path ' + STATE.path.mins + 'm', L + bw * 0.34, y + 48 * SC, 28, '#EAF1FB', 800, 'center', rv(0.4, 0.65));
    // slack bar
    y += 130 * SC;
    const slackFrac = STATE.slack.mins / STATE.window.mins;
    card(L, y, bw, 84 * SC, C('amber').stroke, 'rgba(148,163,184,0.05)', rv(0.55, 0.78));
    hbar(L + 18 * SC, y + 30 * SC, bw - 36 * SC, 24 * SC, slackFrac * rv(0.6, 0.9), C('amber').stroke, 1, false);
    txt('slack ' + STATE.slack.mins + 'm', L + bw * 0.16, y + 42 * SC, 26, C('amber').stroke, 800, 'center', rv(0.6, 0.82));
    txt('if path > window → market-open SLA breach', CX, BOT - 90 * SC, 28, C('danger').stroke, 800, 'center', rv(0.8, 0.95));
  }

  // ================= MODE: failure_anatomy =================
  function modeFailure(lp, wp) {
    const n = STATE.failures.length, rowH = (STG_H * 0.82) / n;
    const bx = L + 340 * SC, bw = R - bx - 80 * SC;
    STATE.failures.forEach(function (f, i) {
      const y = TOP + i * rowH + rowH / 2;
      const ap = rv(0.06 + i * 0.09, 0.28 + i * 0.09);
      txt(f.label, L, y, 30, '#EAF1FB', 700, 'left', ap);
      hbar(bx, y - 16 * SC, bw, 32 * SC, f.sev * ap, C(f.color).stroke, 1, true);
      txt(String(Math.round(f.sev * 10)), R - 20 * SC, y, 26, C(f.color).stroke, 800, 'right', ap);
    });
    popup(L, BOT - 120 * SC, 320 * SC, 'TOP BREAKER', 'late upstream file', 'danger', L + 150 * SC, BOT - 150 * SC, rv(0.75, 0.95));
  }

  // ================= MODE: recovery_playbook =================
  function modeRecovery(lp, wp) {
    const n = STATE.backoff.length;
    const x0 = L + 70 * SC, x1 = R - 70 * SC, y0 = BOT - 240 * SC, y1 = TOP + STG_H * 0.28;
    ctx.save();
    ctx.strokeStyle = 'rgba(148,163,184,0.25)'; ctx.lineWidth = 2 * SC;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y0); ctx.stroke();
    ctx.restore();
    const pts = [];
    for (let i = 0; i < n; i++) {
      const px = x0 + (x1 - x0) * i / (n - 1);
      const py = y0 - (y0 - y1) * (i / (n - 1));
      pts.push([px, py]);
    }
    // draw progressively
    const seg = clamp01(lp * 1.1) * (n - 1);
    ctx.save();
    ctx.strokeStyle = C('cyan').stroke; ctx.lineWidth = 5 * SC; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.shadowColor = C('cyan').glow; ctx.shadowBlur = 18 * SC;
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < n; i++) {
      if (i <= seg) { ctx.lineTo(pts[i][0], pts[i][1]); }
      else if (i - 1 < seg) {
        const tt = seg - (i - 1);
        ctx.lineTo(lerp(pts[i - 1][0], pts[i][0], tt), lerp(pts[i - 1][1], pts[i][1], tt));
      }
    }
    ctx.stroke(); ctx.restore();
    pts.forEach(function (p, i) {
      const ap = rv(0.1 + i * 0.13, 0.32 + i * 0.13);
      if (ap <= 0) return;
      glowDot(p[0], p[1], 12 * SC, C('cyan').stroke, ap);
      txt(STATE.backoff[i] + 'm', p[0], p[1] - 34 * SC, 26, '#EAF1FB', 800, 'center', ap);
    });
    txt('attempt timeline: 1m → 2m → 4m → 8m → 16m', CX, BOT - 150 * SC, 24, '#8A9AB5', 700, 'center', rv(0.6, 0.85));
    popup(L, TOP + 4 * SC, 300 * SC, 'GUARD', 'idempotency key', 'violet', L + 150 * SC, TOP + 90 * SC, rv(0.4, 0.65));
    popup(R - 300 * SC, TOP + 4 * SC, 300 * SC, 'RESTART', 'from checkpoint', 'emerald', R - 150 * SC, TOP + 90 * SC, rv(0.5, 0.75));
  }

  // ================= MODE: reconciliation =================
  function modeReconciliation(lp, wp) {
    donut(L + 250 * SC, TOP + STG_H * 0.34, 200 * SC, [{ v: 998, color: 'emerald' }, { v: 2, color: 'rose' }], 'MATCHED', STATE.recon.pct, rv(0.1, 0.5));
    const cx0 = R - 400 * SC;
    card(cx0, TOP + STG_H * 0.12, 400 * SC, 180 * SC, C('emerald').stroke, 'rgba(148,163,184,0.05)', rv(0.2, 0.45));
    txt('CONTROL TOTAL', cx0 + 30 * SC, TOP + STG_H * 0.12 + 50 * SC, 22, '#8A9AB5', 800, 'left');
    txt(STATE.recon.matched, cx0 + 30 * SC, TOP + STG_H * 0.12 + 110 * SC, 48, C('emerald').stroke, 900, 'left');
    card(cx0, TOP + STG_H * 0.30, 400 * SC, 180 * SC, C('danger').stroke, 'rgba(148,163,184,0.05)', rv(0.35, 0.6));
    txt('BREAKS OPEN', cx0 + 30 * SC, TOP + STG_H * 0.30 + 50 * SC, 22, '#8A9AB5', 800, 'left');
    txt(STATE.recon.breaks, cx0 + 30 * SC, TOP + STG_H * 0.30 + 110 * SC, 48, C('danger').stroke, 900, 'left');
    txt('positions vs custodian · GL vs sub-ledger', CX, BOT - 200 * SC, 26, '#8A9AB5', 700, 'center', rv(0.55, 0.8));
    popup(L, BOT - 120 * SC, 320 * SC, 'SIGN-OFF', 'blocked until 0 breaks', 'danger', L + 160 * SC, BOT - 150 * SC, rv(0.7, 0.92));
  }

  // ================= MODE: orchestrator_compare =================
  function modeCompare(lp, wp) {
    const half = CW * 0.47, gap = CW * 0.06;
    const lx = L, rx = R - half;
    const y0 = TOP + STG_H * 0.16, rowH = (STG_H * 0.66) / 4;
    txt('LEGACY CRON', lx + half / 2, y0 - 44 * SC, 28, '#94A3B8', 900, 'center');
    txt('MODERN DAG', rx + half / 2, y0 - 44 * SC, 28, C('cyan').stroke, 900, 'center');
    STATE.compare.forEach(function (row, i) {
      const y = y0 + i * rowH;
      const ap = rv(0.06 + i * 0.12, 0.3 + i * 0.12);
      card(lx, y, half, rowH - 18 * SC, 'rgba(148,163,184,0.2)', 'rgba(148,163,184,0.05)', ap);
      txt('✕', lx + 34 * SC, y + (rowH - 18 * SC) / 2, 34, C('danger').stroke, 900);
      txt(row.label, lx + 76 * SC, y + (rowH - 18 * SC) / 2 - 14 * SC, 26, '#94A3B8', 700, 'left', ap);
      hbar(lx + 76 * SC, y + (rowH - 18 * SC) / 2 + 16 * SC, half - 110 * SC, 14 * SC, row.old * ap, C('danger').stroke, 1, false);
      card(rx, y, half, rowH - 18 * SC, C('cyan').stroke, 'rgba(148,163,184,0.05)', ap);
      txt('✓', rx + 34 * SC, y + (rowH - 18 * SC) / 2, 34, C('emerald').stroke, 900);
      txt(row.label, rx + 76 * SC, y + (rowH - 18 * SC) / 2 - 14 * SC, 26, '#EAF1FB', 700, 'left', ap);
      hbar(rx + 76 * SC, y + (rowH - 18 * SC) / 2 + 16 * SC, half - 110 * SC, 14 * SC, row.new * ap, C('emerald').stroke, 1, false);
    });
    txt('orchestrator decides restart-ability & window fit', CX, BOT - 80 * SC, 26, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
  }

  // ================= MODE: batch_waterfall =================
  function modeWaterfall(lp, wp) {
    const bars = STATE.gantt;
    const ax = L + 240 * SC, aw = R - ax - 40 * SC;
    const y0 = TOP + STG_H * 0.12, rowH = (STG_H * 0.80) / bars.length;
    ctx.save();
    ctx.strokeStyle = 'rgba(148,163,184,0.25)'; ctx.lineWidth = 2 * SC;
    ctx.beginPath(); ctx.moveTo(ax, y0 - 20 * SC); ctx.lineTo(ax, y0 + bars.length * rowH); ctx.stroke();
    ctx.restore();
    txt('22:00', ax, y0 - 44 * SC, 22, '#8A9AB5', 700, 'left');
    txt('06:00', ax + aw, y0 - 44 * SC, 22, '#8A9AB5', 700, 'right');
    bars.forEach(function (b, i) {
      const y = y0 + i * rowH + 14 * SC;
      const ap = rv(0.06 + i * 0.10, 0.3 + i * 0.10);
      const c = C(b.color);
      txt(b.label, L, y + 30 * SC, 27, '#EAF1FB', 700, 'left', ap);
      const x = ax + aw * (b.x / 100), w = aw * (b.w / 100) * ap;
      ctx.save();
      ctx.globalAlpha = ap;
      if (b.crit) { ctx.shadowColor = c.glow; ctx.shadowBlur = 24 * SC; }
      ctx.fillStyle = ahex(c.stroke, 0.32); ctx.strokeStyle = c.stroke; ctx.lineWidth = (b.crit ? 3 : 1.8) * SC;
      rr(x, y, w, 58 * SC, 14 * SC); ctx.fill(); ctx.stroke();
      ctx.restore();
    });
    txt('overlap keeps the window short · critical bars glow', CX, BOT - 70 * SC, 25, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
  }

  // ================= MODE: verdict_cta =================
  function modeVerdict(lp, wp) {
    const cy = TOP + STG_H * 0.30, RR = 150 * SC;
    const ap = rv(0.08, 0.4);
    ctx.save();
    ctx.globalAlpha = ap;
    ctx.shadowColor = C('emerald').glow; ctx.shadowBlur = 40 * SC;
    ctx.fillStyle = ahex(C('emerald').stroke, 0.14); ctx.strokeStyle = C('emerald').stroke; ctx.lineWidth = 6 * SC;
    ctx.beginPath(); ctx.arc(CX, cy, RR, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.restore();
    // check mark
    ctx.save();
    ctx.globalAlpha = ap;
    ctx.strokeStyle = C('emerald').stroke; ctx.lineWidth = 20 * SC; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    const ck = clamp01((lp - 0.3) / 0.25);
    ctx.beginPath();
    ctx.moveTo(CX - 66 * SC, cy + 4 * SC);
    ctx.lineTo(lerp(CX - 66 * SC, CX - 16 * SC, ck), lerp(cy + 4 * SC, cy + 52 * SC, ck));
    if (ck > 0.5) {
      const c2 = clamp01((ck - 0.5) / 0.5);
      ctx.lineTo(lerp(CX - 16 * SC, CX + 72 * SC, c2), lerp(cy + 52 * SC, cy - 46 * SC, c2));
    }
    ctx.stroke(); ctx.restore();
    txt('SLA GREEN · WINDOW CLOSED ON TIME', CX, cy + RR + 60 * SC, 30, C('emerald').stroke, 900, 'center', rv(0.45, 0.7), 1);
    const metrics = [['320m', 'PATH'], ['0', 'BREACH'], ['24', 'STREAMS']];
    const mw = CW * 0.30, mg = CW * 0.05;
    metrics.forEach(function (m, i) {
      const x = L + i * (mw + mg);
      const a2 = rv(0.55 + i * 0.08, 0.75 + i * 0.08);
      card(x, BOT - 220 * SC, mw, 150 * SC, 'rgba(148,163,184,0.24)', 'rgba(148,163,184,0.05)', a2);
      txt(m[0], x + mw / 2, BOT - 165 * SC, 52, '#FFFFFF', 900, 'center', a2);
      txt(m[1], x + mw / 2, BOT - 110 * SC, 22, '#8A9AB5', 800, 'center', a2, 2);
    });
  }

  function draw() {
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.restore();
    ctx.save();
    ctx.scale(SC, SC);
    const lp = progressLP, wp = progressWP;
    const m = STATE.mode;
    if (m === 'cycle_hook') modeCycleHook(lp, wp);
    else if (m === 'clock_anatomy') modeClock(lp, wp);
    else if (m === 'business_date') modeBusinessDate(lp, wp);
    else if (m === 'dag_topology') modeDag(lp, wp);
    else if (m === 'critical_path') modeCriticalPath(lp, wp);
    else if (m === 'triggers') modeTriggers(lp, wp);
    else if (m === 'dependency_gate') modeDependencyGate(lp, wp);
    else if (m === 'sla_window') modeSlaWindow(lp, wp);
    else if (m === 'failure_anatomy') modeFailure(lp, wp);
    else if (m === 'recovery_playbook') modeRecovery(lp, wp);
    else if (m === 'reconciliation') modeReconciliation(lp, wp);
    else if (m === 'orchestrator_compare') modeCompare(lp, wp);
    else if (m === 'batch_waterfall') modeWaterfall(lp, wp);
    else modeVerdict(lp, wp);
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
    if (STATE.mode === 'verdict_cta') {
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


def render_v8_batch_cycle_scene_frames(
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
    """Renders continuous SOD·BOD·EOD Batch Cycle Control Room frames + HUD for a Studio V8 scene."""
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

    html_doc = _build_batch_cycle_html(scene, prev_scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="lp_wp",
    ):
        return out_dir

    # Graceful headless Pillow fallback
    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (7, 11, 20))
    draw = ImageDraw.Draw(img)
    draw.text((70, 130), f"{vd.get('headline_white','')} {vd.get('headline_accent','')}", fill=(232, 238, 249))
    draw.rectangle([60, 300, w - 60, 700], outline=(56, 189, 248), width=3)
    draw.text((80, 330), "Batch window 22:00 -> 06:00  ·  480 min", fill=(147, 163, 183))
    draw.rectangle([60, 730, w - 60, 1130], outline=(16, 185, 129), width=3)
    draw.text((80, 760), "Critical path 320 min  ·  Slack 160 min  ·  ~6,000 jobs", fill=(110, 231, 183))
    draw.text((80, 1180), "Naive 1-in-4 breach -> Optimized 0 breach", fill=(252, 165, 165))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir
