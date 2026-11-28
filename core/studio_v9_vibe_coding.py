"""
Studio V9 — Vibe Coding Step-by-Step Studio renderer.

A single continuous 9:16 (or 16:9) dark "vibe coding" control-room storyboard engine:
  Idea -> Prompt -> Cursor / Claude / GitHub -> Blueprint & PRD -> Generate -> Test -> Ship.

Richer than earlier studio engines: per-scene camera zoom-in / zoom-out, entrance + exit
transitions, parallax drift, particles, scan beams, motion trails and many more objects.

Driven by `window.__setStudioProgress(linP, wordP)` (voice-synced, arg_order="lp_wp").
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
    "slate": "#94A3B8",
    "blue": "#60A5FA",
    "emerald": "#10B981",
    "green": "#10B981",
    "violet": "#A855F7",
    "purple": "#A855F7",
    "amber": "#F59E0B",
    "orange": "#FB923C",
    "rose": "#EF4444",
    "danger": "#EF4444",
}

_VALID_MODES = {
    "hero_hook",
    "prompt_flow",
    "blueprint_prd",
    "tool_stack",
    "step_timeline",
    "checkpoint_tree",
    "spaghetti_trap",
    "context_files",
    "debug_compare",
    "vibe_vs_traditional",
    "rules_checklist",
    "before_after",
    "verdict_cta",
}


def _tone_vibe_motion(tone: str, role: str, scene_tone: Optional[str]) -> Dict[str, float]:
    """Maps Script Tone to sweep + scan + pulse speed (voice-sync feel)."""
    prof = get_tone_profile(tone, scene_tone=scene_tone, role=role)
    t_key = prof.get("key", "warm_mentor_hi")
    if t_key in ("fireship_octane", "youth_friend_turbo", "cage_match_vs", "myth_buster_contrarian"):
        return {"sweep": 1.22, "scan": 1.34, "pulse": 1.26}
    if t_key in ("war_story_postmortem", "dramatic_performance", "bigtech_reverse_engineer"):
        return {"sweep": 1.05, "scan": 1.08, "pulse": 1.05}
    return {"sweep": 1.0, "scan": 1.0, "pulse": 1.0}


# ---------------------------------------------------------------------------
# Reference defaults (also double as the deterministic fallback blueprint)
# ---------------------------------------------------------------------------
_DEF_PROMPTS = [
    {"label": "PRD likho", "sub": "scope + features"},
    {"label": "Blueprint banao", "sub": "files + flow"},
    {"label": "Phir code maango", "sub": "small steps"},
]

_DEF_TOOLS = [
    {"name": "Cursor", "sub": "AI IDE · inline edit", "color": "cyan"},
    {"name": "Claude Code", "sub": "CLI agent · repo-wide", "color": "violet"},
    {"name": "GitHub", "sub": "checkpoints · PRs", "color": "slate"},
]

_DEF_STEPS = [
    {"label": "Idea", "sub": "1 min"},
    {"label": "Prompt", "sub": "3 min"},
    {"label": "Generate", "sub": "6 min"},
    {"label": "Test", "sub": "3 min"},
    {"label": "Ship", "sub": "2 min"},
]

_DEF_CHECKPOINTS = [
    {"label": "init", "color": "slate"},
    {"label": "prd.md", "color": "cyan"},
    {"label": "feat/auth", "color": "blue"},
    {"label": "fix/bug", "color": "amber"},
    {"label": "release", "color": "emerald"},
]

_DEF_BUGS = [
    {"label": "New Bug #1"},
    {"label": "New Bug #2"},
    {"label": "New Bug #3"},
]

_DEF_CONTEXT_FILES = [
    {"name": ".cursorrules", "lines": ["stack: Next.js + TS", "style: clean + tests", "never: rm -rf"]},
    {"name": "CLAUDE.md", "lines": ["run: pnpm dev", "tone: concise", "rules: small prompts"]},
]

_DEF_COMPARE = [
    {"label": "Speed", "old": 0.30, "new": 0.95},
    {"label": "Safety", "old": 0.85, "new": 0.55},
    {"label": "Cost", "old": 0.35, "new": 0.80},
    {"label": "Prod scale", "old": 0.90, "new": 0.60},
]

_DEF_RULES = [
    "Pehle blueprint & PRD",
    "Small prompts rakho",
    "Git checkpoint har step",
    "Context file (.cursorrules)",
    "Root-cause prompt, error paste nahi",
]

_DEF_BEFORE = ["1 file, 500 lines", "no tests", "hidden side-effects", "breaks on change"]
_DEF_AFTER = ["modules split", "tests cover", "pure functions", "safe to change"]

_DEF_METRICS = [["15m", "IDEA→APP"], ["1", "PROMPT CHAIN"], ["0", "SPAGHETTI"]]

_DEF_KPIS: Dict[str, List[List[str]]] = {
    "hero_hook": [["Prompt", "→ App"], ["Time", "15m"], ["Code", "AI"]],
    "prompt_flow": [["Steps", "3"], ["Prompts", "small"], ["Loop", "fast"]],
    "blueprint_prd": [["PRD", "1"], ["Blueprint", "files"], ["Code", "after"]],
    "tool_stack": [["Tools", "3"], ["IDE", "Cursor"], ["Agent", "Claude"]],
    "step_timeline": [["Total", "15m"], ["Steps", "5"], ["Flow", "linear"]],
    "checkpoint_tree": [["Commits", "5"], ["Branches", "2"], ["Undo", "safe"]],
    "spaghetti_trap": [["Fix", "1"], ["New", "+3"], ["Guard", "git"]],
    "context_files": [["Files", "2"], ["Style", "taught"], ["Rules", "hard"]],
    "debug_compare": [["Mode", "root-cause"], ["Noise", "low"], ["Fix", "real"]],
    "vibe_vs_traditional": [["Vibe", "speed"], ["Trad", "safety"], ["Prod", "both"]],
    "rules_checklist": [["Rules", "5"], ["Done", "all"], ["Habit", "formed"]],
    "before_after": [["Before", "mess"], ["After", "clean"], ["Change", "safe"]],
    "verdict_cta": [["Idea→App", "15m"], ["Spaghetti", "0"], ["Level", "shipped"]],
}


def _as_list(val: Any, default: List[Any]) -> List[Any]:
    out = [d for d in val if isinstance(d, dict)] if isinstance(val, list) else []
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


def _build_vibe_coding_html(
    scene: Dict[str, Any],
    prev_scene: Optional[Dict[str, Any]],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    mode = str(vd.get("scene_mode") or "hero_hook").strip()
    if mode not in _VALID_MODES:
        mode = "hero_hook"

    accent_hex = _ACCENT_HEX.get(str(vd.get("accent_color") or "cyan"), "#38BDF8")
    motion = _tone_vibe_motion(tone, str(scene.get("role") or ""), scene.get("scene_tone"))
    sc = min(width, height) / 1080.0
    is_wide = width > height

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )

    prompt_cards = _as_list(vd.get("prompt_cards"), _DEF_PROMPTS)
    tools = _as_list(vd.get("tools"), _DEF_TOOLS)
    steps = _as_list(vd.get("steps"), _DEF_STEPS)
    checkpoints = _as_list(vd.get("checkpoints"), _DEF_CHECKPOINTS)
    bugs = _as_list(vd.get("bugs"), _DEF_BUGS)
    context_files = _as_list(vd.get("context_files"), _DEF_CONTEXT_FILES)
    compare = _as_list(vd.get("compare"), _DEF_COMPARE)
    rules = _str_list(vd.get("rules"), _DEF_RULES)
    before_items = _str_list(vd.get("before_items"), _DEF_BEFORE)
    after_items = _str_list(vd.get("after_items"), _DEF_AFTER)
    metrics = [list(m) for m in (vd.get("metrics") or _DEF_METRICS) if isinstance(m, (list, tuple))]

    kpis_raw = vd.get("kpis")
    kpis = (
        [list(k) for k in kpis_raw]
        if isinstance(kpis_raw, list) and kpis_raw
        else [list(k) for k in _DEF_KPIS.get(mode, [["Idea→App", "15m"], ["Prompts", "small"], ["Git", "checkpoint"]])]
    )

    cta = dict(vd.get("cta") or {})

    state_json = json.dumps(
        {
            "mode": mode,
            "accent": accent_hex,
            "motion": motion,
            "promptCards": prompt_cards,
            "tools": tools,
            "steps": steps,
            "checkpoints": checkpoints,
            "bugs": bugs,
            "contextFiles": context_files,
            "compare": compare,
            "rules": rules,
            "beforeItems": before_items,
            "afterItems": after_items,
            "metrics": metrics,
            "seed": abs(hash(str(scene.get("narration", "")) + mode)) % 9973,
        },
        ensure_ascii=False,
    )

    hud_pill = html.escape(str(vd.get("hud_pill") or scene.get("role", "VIBE CODING").upper()))
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))
    question = html.escape(str(vd.get("question") or ""))
    caption = html.escape(str(vd.get("caption") or scene.get("narration") or ""))

    option_a = html.escape(str(cta.get("option_a") or "✅ Vibe Coding"))
    option_b = html.escape(str(cta.get("option_b") or "❌ Spaghetti"))
    footer_note = html.escape(str(cta.get("footer_note") or "Save this before your next build!"))
    cta_label_a = html.escape(str(cta.get("label_a") or "FLOW"))
    cta_label_b = html.escape(str(cta.get("label_b") or "TRAP"))

    kpi_html = "".join(
        f'<div class="kpi"><span class="k">{html.escape(str(kk[0]))}</span>'
        f'<span class="v">{html.escape(str(kk[1] if len(kk) > 1 else ""))}</span></div>'
        for kk in kpis
    )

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
    --bg1: #0C1220;
    --ink: #E8EEF9;
    --muted: #8A9AB5;
    --accent: %%ACCENT%%;
  }
  html, body {
    width: %%W%%px; height: %%H%%px; overflow: hidden;
    background: radial-gradient(circle at 50% 6%, rgba(56,189,248,0.12) 0%, var(--bg1) 44%, var(--bg0) 100%);
    color: var(--ink);
    font-family: "Nirmala UI", "Segoe UI", "Noto Sans Devanagari", "Apple Color Emoji", system-ui, sans-serif;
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
    slate:   { fill: '#1B2230', stroke: '#94A3B8', glow: 'rgba(148,163,184,0.40)' },
    emerald: { fill: '#062A21', stroke: '#10B981', glow: 'rgba(16,185,129,0.55)' },
    green:   { fill: '#062A21', stroke: '#10B981', glow: 'rgba(16,185,129,0.55)' },
    violet:  { fill: '#1B1036', stroke: '#A855F7', glow: 'rgba(168,85,247,0.58)' },
    purple:  { fill: '#1B1036', stroke: '#A855F7', glow: 'rgba(168,85,247,0.58)' },
    amber:   { fill: '#2A1F05', stroke: '#F59E0B', glow: 'rgba(245,158,11,0.55)' },
    orange:  { fill: '#2A1605', stroke: '#FB923C', glow: 'rgba(251,146,60,0.55)' },
    rose:    { fill: '#2A0D13', stroke: '#EF4444', glow: 'rgba(239,68,68,0.60)' },
    danger:  { fill: '#2A0D13', stroke: '#EF4444', glow: 'rgba(239,68,68,0.60)' },
  };
  function C(k) { return COLORS[k] || COLORS.cyan; }
  function clamp01(v) { return Math.max(0, Math.min(1, Number(v) || 0)); }
  function smooth(t) { t = clamp01(t); return t * t * (3 - 2 * t); }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function easeOut(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }
  function easeInOut(t) { t = clamp01(t); return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }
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

  const BASE_W = 1080, BASE_H = H / SC;
  const PAD_X = Math.round(BASE_W * 0.075);
  const L = PAD_X, R = BASE_W - PAD_X, CW = R - L, CX = BASE_W / 2;
  const TOP = Math.round(BASE_H * 0.205), BOT = Math.round(BASE_H * 0.79);
  const STG_H = BOT - TOP;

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
    ctx.fillStyle = fill || 'rgba(148,163,184,0.055)';
    ctx.strokeStyle = stroke || 'rgba(148,163,184,0.20)';
    ctx.lineWidth = (focus ? 3 : 1.8) * SC;
    rr(x, y, w, h, (rad || 22) * SC); ctx.fill(); ctx.stroke();
    ctx.restore();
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
    ctx.shadowColor = col; ctx.shadowBlur = 20 * SC;
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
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
    const n = 26, dx = (x2 - x1) / n, dy = (y2 - y1) / n;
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
  function chip(x, y, w, h, label, stroke, textCol, alpha, focus) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.fillStyle = 'rgba(11,18,38,0.86)';
    ctx.strokeStyle = stroke || 'rgba(148,163,184,0.28)';
    ctx.lineWidth = (focus ? 2.4 : 1.6) * SC;
    rr(x, y, w, h, h / 2); ctx.fill(); ctx.stroke();
    ctx.restore();
    txt(label, x + w / 2, y + h / 2 + 1, 22, textCol || '#E8EEF9', 800, 'center', alpha);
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

  // ---- particles (parallax starfield) ----
  const PRAND = rng(STATE.seed || 13);
  const PARTICLES = [];
  for (let i = 0; i < 46; i++) {
    PARTICLES.push({ x: PRAND() * BASE_W, y: TOP + PRAND() * STG_H, r: 1.2 + PRAND() * 2.4, s: 0.3 + PRAND() * 0.9, o: 0.15 + PRAND() * 0.5 });
  }

  let progressLP = 0, progressWP = 0;
  function rv(a, b) { return clamp01((progressLP - a) / (b - a)); }
  function rvw(a, b) { return clamp01((progressWP - a) / (b - a)); }

  // ---- camera: per-mode zoom in / zoom out + drift + micro-rotation ----
  const ZOOM_OUT_MODES = { step_timeline: 1, hero_hook: 1, before_after: 1, verdict_cta: 1, spaghetti_trap: 1 };
  function computeCam(mode, lp) {
    const m = STATE.motion || { sweep: 1, scan: 1, pulse: 1 };
    let z;
    if (ZOOM_OUT_MODES[mode]) z = lerp(1.13, 1.0, easeOut(clamp01(lp / (0.34 / m.sweep))));
    else z = lerp(1.0, 1.055, smooth(lp * m.sweep));
    const push = smooth(clamp01((lp - 0.80) / 0.20));
    z *= (1 + 0.055 * push);
    const dx = Math.sin(lp * 1.7 * m.sweep) * 8;
    const dy = Math.cos(lp * 1.35 * m.sweep) * 6;
    const rot = Math.sin(lp * 1.1 * m.sweep) * 0.007;
    return { zoom: z, dx: dx, dy: dy, rot: rot };
  }

  function drawFX(lp) {
    // parallax particles
    const m = STATE.motion || { scan: 1 };
    for (let i = 0; i < PARTICLES.length; i++) {
      const p = PARTICLES[i];
      const y = TOP + (((p.y - TOP) + lp * 40 * p.s) % STG_H);
      const x = p.x + Math.sin(lp * 2 + i) * 12;
      ctx.save();
      ctx.globalAlpha = p.o * (0.6 + 0.4 * Math.sin(lp * 6 + i));
      ctx.fillStyle = STATE.accent;
      ctx.beginPath(); ctx.arc(x, y, p.r * SC, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }
    // scan beam
    const bx = (lp * (1.6 * m.scan)) % 1;
    const gx = lerp(-120, BASE_W + 120, bx);
    const g = ctx.createLinearGradient(gx - 150, 0, gx + 150, 0);
    g.addColorStop(0, 'rgba(56,189,248,0)');
    g.addColorStop(0.5, ahex(STATE.accent, 0.10));
    g.addColorStop(1, 'rgba(56,189,248,0)');
    ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, TOP - 40, BASE_W, STG_H + 80); ctx.restore();
  }

  function drawWipe(lp) {
    const p = clamp01(lp / 0.26);
    if (p >= 1) return;
    const x = lerp(-BASE_W * 0.35, BASE_W * 1.2, easeOut(p));
    const g = ctx.createLinearGradient(x - 170, 0, x + 170, BASE_H);
    g.addColorStop(0, 'rgba(56,189,248,0)');
    g.addColorStop(0.5, ahex(STATE.accent, 0.30 * (1 - p)));
    g.addColorStop(1, 'rgba(56,189,248,0)');
    ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, 0, BASE_W, BASE_H); ctx.restore();
  }

  // ---------------------------------------------------------------- MODES
  // ================= hero_hook =================
  function modeHeroHook(lp, wp) {
    const cw = CW * 0.44;
    const lx = L, rx = R - cw;
    const cyy = TOP + STG_H * 0.50;
    // PROMPT box
    const ap = rv(0.05, 0.35);
    card(lx, cyy - 210 * SC, cw, 420 * SC, C('cyan').stroke, 'rgba(9,17,40,0.85)', ap, true, C('cyan').glow, 24);
    txt('💬 PROMPT', lx + 34 * SC, cyy - 160 * SC, 26, C('cyan').stroke, 900, 'left', ap, 2);
    const typed = 'Make a todo app:';
    const n1 = Math.floor(clamp01((lp - 0.12) / 0.16) * typed.length);
    txt(typed.substring(0, n1), lx + 34 * SC, cyy - 96 * SC, 30, '#EAF1FB', 800, 'left', rv(0.1, 0.3));
    txt('• blueprint pehle', lx + 34 * SC, cyy - 26 * SC, 26, '#94A3B8', 700, 'left', rv(0.25, 0.45));
    txt('• phir code', lx + 34 * SC, cyy + 26 * SC, 26, '#94A3B8', 700, 'left', rv(0.35, 0.55));
    if (pulse(lp * 3) > 0.4) txt('▍', lx + 34 * SC + n1 * 15 * SC, cyy - 96 * SC, 30, C('cyan').stroke, 800, 'left', rv(0.12, 0.2));
    // APP window
    const ap2 = rv(0.3, 0.6);
    card(rx, cyy - 210 * SC, cw, 420 * SC, C('emerald').stroke, 'rgba(9,17,40,0.85)', ap2, true, C('emerald').glow, 24);
    ctx.save(); ctx.globalAlpha = ap2;
    ctx.fillStyle = 'rgba(148,163,184,0.14)';
    rr(rx, cyy - 210 * SC, cw, 46 * SC, 20); ctx.fill();
    glowDot(rx + 26 * SC, cyy - 187 * SC, 7 * SC, '#EF4444', ap2);
    glowDot(rx + 50 * SC, cyy - 187 * SC, 7 * SC, '#F59E0B', ap2);
    glowDot(rx + 74 * SC, cyy - 187 * SC, 7 * SC, '#10B981', ap2);
    ctx.restore();
    txt('✅ WORKING APP', rx + cw / 2, cyy - 187 * SC, 22, C('emerald').stroke, 800, 'center', ap2, 1);
    for (let i = 0; i < 4; i++) {
      const ra = rv(0.4 + i * 0.08, 0.65 + i * 0.08);
      card(rx + 30 * SC, cyy - 130 * SC + i * 68 * SC, cw - 60 * SC, 52 * SC, 'rgba(148,163,184,0.18)', 'rgba(148,163,184,0.05)', ra, false, null, 12);
      hbar(rx + 48 * SC, cyy - 118 * SC + i * 68 * SC, cw - 96 * SC, 12 * SC, 0.5 + 0.12 * i, C('emerald').stroke, ra, false);
    }
    // flying arrow + trail
    const ax1 = lx + cw + 24 * SC, ax2 = rx - 24 * SC;
    const t = clamp01((lp - 0.3) / 0.3);
    arrowSeg(ax1, cyy, lerp(ax1, ax2, easeOut(t)), cyy, C('amber').stroke, 4, rv(0.2, 0.4), t < 1, 16);
    // floating chips
    const chips = [['Blueprint', 'cyan'], ['Cursor', 'violet'], ['Claude', 'blue'], ['.cursorrules', 'amber']];
    chips.forEach(function (c, i) {
      const ca = rv(0.45 + i * 0.06, 0.68 + i * 0.06);
      const fx = lerp(L + 60 * SC + i * 210 * SC, L + 110 * SC + i * 200 * SC, smooth(lp));
      const fy = TOP + 40 * SC + Math.sin(lp * 4 + i) * 14 * SC;
      chip(fx, fy, 176 * SC, 52 * SC, c[i % 2 === 0 ? 0 : 0].toString(), C(c[1]).stroke, C(c[1]).stroke, ca, i === 0);
    });
  }

  // ================= prompt_flow =================
  function modePromptFlow(lp, wp) {
    const items = STATE.promptCards;
    const n = Math.max(1, items.length);
    const bw = (CW - (n - 1) * 60 * SC) / n;
    const y0 = TOP + STG_H * 0.18;
    items.forEach(function (it, i) {
      const x = L + i * (bw + 60 * SC);
      const ap = rv(0.06 + i * 0.14, 0.34 + i * 0.14);
      const focus = (i === n - 1);
      card(x, y0, bw, 300 * SC, focus ? C('cyan').stroke : 'rgba(148,163,184,0.24)', 'rgba(9,17,40,0.82)', ap, focus, focus ? C('cyan').glow : null, 22);
      txt('STEP ' + (i + 1), x + 28 * SC, y0 + 44 * SC, 22, '#8A9AB5', 800, 'left', ap, 2);
      txt(it.label || '', x + 28 * SC, y0 + 110 * SC, 30, '#EAF1FB', 900, 'left', ap);
      txt(it.sub || '', x + 28 * SC, y0 + 158 * SC, 24, focus ? C('cyan').stroke : '#8A9AB5', 700, 'left', ap);
      // spawning code chip
      const sa = rv(0.4 + i * 0.12, 0.62 + i * 0.12);
      card(x + 28 * SC, y0 + 200 * SC, bw - 56 * SC, 64 * SC, C('emerald').stroke, 'rgba(6,42,33,0.6)', sa, false, null, 12);
      txt('</> ' + (i + 1) + ' file', x + bw / 2, y0 + 232 * SC, 24, C('emerald').stroke, 800, 'center', sa);
      if (i < n - 1) arrowSeg(x + bw + 12 * SC, y0 + 150 * SC, x + bw + 48 * SC, y0 + 150 * SC, C('amber').stroke, 3.4, rv(0.3 + i * 0.12, 0.5 + i * 0.12), true, 13);
    });
    // flowing tokens along a rail
    const ry = y0 + 380 * SC;
    hbar(L, ry, CW, 10 * SC, 1, 'rgba(148,163,184,0.18)', rv(0.5, 0.6), false);
    for (let i = 0; i < 7; i++) {
      const tx = L + CW * clamp01(((lp * 1.4 + i / 7) % 1));
      glowDot(tx, ry + 5 * SC, 8 * SC, STATE.accent, rv(0.55, 0.7) * (0.5 + 0.5 * pulse(lp * 4 + i)));
    }
    txt('chhote prompts · har step alag · git checkpoint', CX, BOT - 70 * SC, 26, '#8A9AB5', 700, 'center', rv(0.65, 0.85));
  }

  // ================= blueprint_prd =================
  function modeBlueprintPrd(lp, wp) {
    const docs = [
      { label: '📄 PRD', sub: 'scope · features · users', color: 'blue' },
      { label: '📐 Blueprint', sub: 'files · flow · data', color: 'violet' },
      { label: '⌨️ Code', sub: 'small AI prompts', color: 'cyan' },
    ];
    const ch = 200 * SC, gap = 74 * SC;
    const total = docs.length * ch + (docs.length - 1) * gap;
    const y0 = TOP + (STG_H - total) / 2;
    const bw = CW * 0.66, x = CX - bw / 2;
    docs.forEach(function (d, i) {
      const y = y0 + i * (ch + gap);
      const ap = rv(0.08 + i * 0.16, 0.36 + i * 0.16);
      const focus = (i === docs.length - 1);
      card(x, y, bw, ch, focus ? C('cyan').stroke : C(d.color).stroke, 'rgba(9,17,40,0.84)', ap, focus, focus ? C('cyan').glow : null, 22);
      txt(d.label, x + 40 * SC, y + ch / 2 - 22 * SC, 40, '#EAF1FB', 900, 'left', ap);
      txt(d.sub, x + 40 * SC, y + ch / 2 + 34 * SC, 26, focus ? C('cyan').stroke : '#8A9AB5', 700, 'left', ap);
      // doc lines
      for (let k = 0; k < 3; k++) {
        hbar(x + bw - 240 * SC, y + 56 * SC + k * 30 * SC, 180 * SC, 10 * SC, 0.9 - k * 0.2, ahex(C(d.color).stroke, 0.6), ap, false);
      }
      if (i < docs.length - 1) arrowSeg(CX, y + ch + 12 * SC, CX, y + ch + gap - 12 * SC, C('amber').stroke, 4, rv(0.2 + i * 0.16, 0.42 + i * 0.16), false, 15);
    });
    txt('rule: PRD → Blueprint → Code', CX, BOT - 70 * SC, 27, C('cyan').stroke, 800, 'center', rv(0.7, 0.9), 1);
  }

  // ================= tool_stack =================
  function modeToolStack(lp, wp) {
    const items = STATE.tools;
    const n = Math.max(1, items.length);
    const bw = (CW - (n - 1) * 40 * SC) / n;
    const y0 = TOP + STG_H * 0.16, bh = STG_H * 0.60;
    items.forEach(function (t, i) {
      const x = L + i * (bw + 40 * SC);
      const ap = rv(0.06 + i * 0.16, 0.34 + i * 0.16);
      const c = C(t.color);
      const hov = smooth(clamp01((lp - (0.4 + i * 0.15)) / 0.2));
      const lift = hov * 16 * SC;
      card(x, y0 - lift, bw, bh, c.stroke, 'rgba(9,17,40,0.84)', ap, hov > 0.5, hov > 0.5 ? c.glow : null, 24);
      const cx0 = x + bw / 2;
      glowDot(cx0, y0 + 120 * SC - lift, 46 * SC, c.stroke, 0.28 * ap);
      txt('</>', cx0, y0 + 120 * SC - lift, 46, c.stroke, 900, 'center', ap);
      txt(t.name || '', cx0, y0 + 226 * SC - lift, 36, '#EAF1FB', 900, 'center', ap);
      txt(t.sub || '', cx0, y0 + 282 * SC - lift, 24, '#8A9AB5', 700, 'center', ap);
      for (let k = 0; k < 2; k++) {
        glowDot(x + 40 * SC, y0 + 356 * SC + k * 44 * SC - lift, 6 * SC, c.stroke, rv(0.4 + i * 0.12 + k * 0.05, 0.6 + i * 0.12) * 0.9);
        txt(k === 0 ? 'fast build' : 'safe edits', x + 66 * SC, y0 + 356 * SC + k * 44 * SC - lift, 23, '#C7D5EA', 700, 'left', rv(0.4 + i * 0.12 + k * 0.05, 0.6 + i * 0.12));
      }
    });
    txt('IDE + agent + git = zero-to-live', CX, BOT - 70 * SC, 26, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
  }

  // ================= step_timeline =================
  function modeStepTimeline(lp, wp) {
    const steps = STATE.steps;
    const n = Math.max(1, steps.length);
    const y = TOP + STG_H * 0.46;
    const x0 = L + 60 * SC, x1 = R - 60 * SC;
    const span = x1 - x0;
    // rail
    hbar(x0, y - 7 * SC, span, 14 * SC, 1, 'rgba(148,163,184,0.20)', rv(0.05, 0.2), false);
    hbar(x0, y - 7 * SC, span, 14 * SC, easeOut(clamp01(lp * 1.1)), ahex(STATE.accent, 0.7), rv(0.05, 0.2), true);
    steps.forEach(function (s, i) {
      const x = x0 + span * (i / Math.max(1, n - 1));
      const ap = rv(0.06 + i * 0.13, 0.32 + i * 0.13);
      const up = (i % 2 === 0);
      glowDot(x, y, 22 * SC, STATE.accent, ap);
      txt(s.label || '', x, y + (up ? -90 : 92) * SC, 32, '#EAF1FB', 900, 'center', ap);
      txt(s.sub || '', x, y + (up ? -50 : 132) * SC, 24, '#8A9AB5', 700, 'center', ap);
      ctx.save(); ctx.globalAlpha = ap * 0.6;
      ctx.strokeStyle = ahex(STATE.accent, 0.5); ctx.lineWidth = 2 * SC;
      ctx.beginPath(); ctx.moveTo(x, y + (up ? -20 : 20) * SC); ctx.lineTo(x, y + (up ? -66 : 66) * SC); ctx.stroke();
      ctx.restore();
    });
    // travelling dot
    const tp = clamp01(lp * 1.15);
    glowDot(lerp(x0, x1, tp), y, 14 * SC, '#FFFFFF', rv(0.1, 0.2));
    chip(CX - 130 * SC, TOP + 20 * SC, 260 * SC, 62 * SC, '⏱ IDEA → APP 15 MIN', C('amber').stroke, C('amber').stroke, rv(0.3, 0.5), true);
    txt('idea → prompt → generate → test → ship', CX, BOT - 70 * SC, 26, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
  }

  // ================= checkpoint_tree =================
  function modeCheckpointTree(lp, wp) {
    const cps = STATE.checkpoints;
    const n = Math.max(1, cps.length);
    const bx = L + 220 * SC;
    const y0 = TOP + 90 * SC, rowH = (STG_H - 200 * SC) / n;
    // main branch rail
    ctx.save();
    ctx.strokeStyle = 'rgba(148,163,184,0.35)'; ctx.lineWidth = 5 * SC; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(bx, y0 - 40 * SC); ctx.lineTo(bx, y0 + (n - 1) * rowH + 40 * SC); ctx.stroke();
    ctx.restore();
    cps.forEach(function (cp, i) {
      const y = y0 + i * rowH;
      const ap = rv(0.06 + i * 0.14, 0.32 + i * 0.14);
      const c = C(cp.color);
      glowDot(bx, y, 16 * SC, c.stroke, ap);
      toastBranch(cp, bx, y, ap, i);
      // branch curve to the right card
      const cardX = bx + 150 * SC, cardW = R - cardX;
      card(cardX, y - 44 * SC, cardW, 88 * SC, c.stroke, 'rgba(9,17,40,0.84)', ap, i === 0, i === 0 ? c.glow : null, 16);
      txt('commit: ' + (cp.label || ''), cardX + 30 * SC, y - 8 * SC, 28, '#EAF1FB', 800, 'left', ap);
      txt(i === 0 ? 'safety snapshot' : 'checkpoint', cardX + 30 * SC, y + 26 * SC, 22, '#8A9AB5', 700, 'left', ap);
      if (i > 0) {
        ctx.save(); ctx.globalAlpha = ap * 0.7;
        ctx.strokeStyle = ahex(c.stroke, 0.8); ctx.lineWidth = 2.4 * SC; ctx.setLineDash([8 * SC, 7 * SC]);
        ctx.beginPath(); ctx.moveTo(bx + 12 * SC, y); ctx.bezierCurveTo(bx + 70 * SC, y, cardX - 60 * SC, y - 30 * SC, cardX, y - 12 * SC); ctx.stroke();
        ctx.restore();
      }
    });
    chip(L, TOP + 20 * SC, 300 * SC, 60 * SC, '⎇ git checkpoint', C('emerald').stroke, C('emerald').stroke, rv(0.3, 0.5), true);
    txt('har step pe commit → safe undo', CX, BOT - 70 * SC, 26, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
  }
  function toastBranch(cp, bx, y, ap, i) {
    txt((cp.label || '').toString(), bx - 30 * SC, y, 24, '#EAF1FB', 800, 'right', ap);
  }

  // ================= spaghetti_trap =================
  function modeSpaghettiTrap(lp, wp) {
    const shake = clamp01((lp - 0.5) / 0.2) * 6 * SC;
    const jx = Math.sin(lp * 40) * shake, jy = Math.cos(lp * 37) * shake;
    const cxx = CX;
    const topY = TOP + STG_H * 0.16;
    // fix node
    card(cxx - 200 * SC, topY + jy, 400 * SC, 110 * SC, 'rgba(148,163,184,0.30)', 'rgba(9,17,40,0.86)', rv(0.06, 0.3), false, null, 20);
    txt('🔧 "1 bug fix karo"', cxx, topY + 55 * SC + jy, 32, '#EAF1FB', 900, 'center', rv(0.06, 0.3));
    // tangle behind
    squiggle(cxx, topY + 120 * SC, cxx - 260 * SC, topY + 400 * SC, 26, ahex(C('rose').stroke, 0.5), 2.4, rv(0.2, 0.5), lp * 8);
    squiggle(cxx, topY + 120 * SC, cxx, topY + 400 * SC, 30, ahex(C('rose').stroke, 0.5), 2.4, rv(0.24, 0.54), lp * 8 + 1);
    squiggle(cxx, topY + 120 * SC, cxx + 260 * SC, topY + 400 * SC, 26, ahex(C('rose').stroke, 0.5), 2.4, rv(0.28, 0.58), lp * 8 + 2);
    // arrows to bugs
    const bugY = TOP + STG_H * 0.70;
    const xs = [cxx - 280 * SC, cxx, cxx + 280 * SC];
    const bugs = STATE.bugs.slice(0, 3);
    while (bugs.length < 3) bugs.push({ label: 'New Bug' });
    bugs.forEach(function (b, i) {
      const ap = rv(0.4 + i * 0.12, 0.62 + i * 0.12);
      arrowSeg(cxx, topY + 120 * SC, xs[i], bugY - 46 * SC, C('rose').stroke, 3.4, ap, false, 14);
      card(xs[i] - 150 * SC, bugY, 300 * SC, 96 * SC, C('rose').stroke, 'rgba(42,13,19,0.82)', ap, true, C('rose').glow, 18);
      txt('🐛 ' + (b.label || 'New Bug'), xs[i], bugY + 48 * SC, 28, '#FCA5A5', 900, 'center', ap);
    });
    chip(CX - 190 * SC, BOT - 130 * SC, 380 * SC, 64 * SC, '⚠ No checkpoint + bade prompts', C('rose').stroke, '#FCA5A5', rv(0.7, 0.9), true);
  }

  // ================= context_files =================
  function modeContextFiles(lp, wp) {
    const files = STATE.contextFiles.slice(0, 2);
    const bw = (CW - 60 * SC) / 2, y0 = TOP + STG_H * 0.18, bh = STG_H * 0.56;
    files.forEach(function (f, i) {
      const x = L + i * (bw + 60 * SC);
      const ap = rv(0.08 + i * 0.16, 0.36 + i * 0.16);
      const c = i === 0 ? C('cyan') : C('violet');
      card(x, y0, bw, bh, c.stroke, 'rgba(9,17,40,0.86)', ap, i === 0, i === 0 ? c.glow : null, 22);
      txt(f.name || '', x + 34 * SC, y0 + 54 * SC, 34, '#EAF1FB', 900, 'left', ap);
      const lines = (f.lines || []).slice(0, 5);
      lines.forEach(function (ln, k) {
        const la = rv(0.3 + i * 0.14 + k * 0.06, 0.5 + i * 0.14 + k * 0.06);
        txt('› ' + ln, x + 40 * SC, y0 + 130 * SC + k * 56 * SC, 26, k === 0 ? c.stroke : '#C7D5EA', 700, 'left', la);
      });
    });
    // scanner beam across the files
    const sx = lerp(L, R, (lp * 1.8) % 1);
    const g = ctx.createLinearGradient(sx - 60 * SC, 0, sx + 60 * SC, 0);
    g.addColorStop(0, 'rgba(56,189,248,0)'); g.addColorStop(0.5, ahex(STATE.accent, 0.35)); g.addColorStop(1, 'rgba(56,189,248,0)');
    ctx.save(); ctx.fillStyle = g; ctx.fillRect(sx - 60 * SC, y0, 120 * SC, bh); ctx.restore();
    txt('AI ko tumhara style + rules sikhao', CX, BOT - 70 * SC, 26, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
  }

  // ================= debug_compare =================
  function modeDebugCompare(lp, wp) {
    const half = CW * 0.47, gap = CW * 0.06;
    const lx = L, rx = R - half, y0 = TOP + STG_H * 0.14, bh = STG_H * 0.66;
    // left: error paste
    card(lx, y0, half, bh, C('rose').stroke, 'rgba(42,13,19,0.55)', rv(0.08, 0.32), false, null, 22);
    txt('❌ Error paste', lx + 30 * SC, y0 + 54 * SC, 30, '#FCA5A5', 900, 'left', rv(0.08, 0.3));
    for (let k = 0; k < 6; k++) {
      const la = rv(0.2 + k * 0.05, 0.4 + k * 0.05);
      txt('Traceback line ' + (k + 1) + ' ...', lx + 30 * SC, y0 + 130 * SC + k * 52 * SC, 22, ahex('#EF4444', 0.85), 600, 'left', la);
    }
    // right: root cause
    card(rx, y0, half, bh, C('emerald').stroke, 'rgba(6,42,33,0.5)', rv(0.14, 0.4), true, C('emerald').glow, 22);
    txt('✅ Root-cause prompt', rx + 30 * SC, y0 + 54 * SC, 30, C('emerald').stroke, 900, 'left', rv(0.14, 0.38));
    const steps = ['kya expected tha?', 'kya actual hua?', 'kaunse file/line?', 'root cause fix karo'];
    steps.forEach(function (s, k) {
      const la = rv(0.34 + k * 0.1, 0.56 + k * 0.1);
      glowDot(rx + 44 * SC, y0 + 140 * SC + k * 74 * SC, 9 * SC, C('emerald').stroke, la);
      txt(s, rx + 74 * SC, y0 + 140 * SC + k * 74 * SC, 26, '#DBFBE9', 700, 'left', la);
    });
    arrowSeg(lx + half + 8 * SC, y0 + bh / 2, rx - 8 * SC, y0 + bh / 2, C('amber').stroke, 4, rv(0.4, 0.6), false, 16);
    txt('symptom → cause → real fix', CX, BOT - 70 * SC, 26, '#8A9AB5', 700, 'center', rv(0.7, 0.9));
  }

  // ================= vibe_vs_traditional =================
  function modeVibeVsTraditional(lp, wp) {
    const rows = STATE.compare;
    const half = CW * 0.45, gap = CW * 0.10;
    const lx = L, rx = R - half;
    const y0 = TOP + STG_H * 0.16, rowH = (STG_H * 0.64) / Math.max(1, rows.length);
    txt('VIBE CODING', lx + half / 2, y0 - 46 * SC, 30, C('cyan').stroke, 900, 'center', rv(0.06, 0.24));
    txt('TRADITIONAL', rx + half / 2, y0 - 46 * SC, 30, '#94A3B8', 900, 'center', rv(0.06, 0.24));
    rows.forEach(function (row, i) {
      const y = y0 + i * rowH;
      const ap = rv(0.1 + i * 0.1, 0.32 + i * 0.1);
      card(lx, y, half, rowH - 18 * SC, C('cyan').stroke, 'rgba(9,17,40,0.7)', ap, false, null, 16);
      txt(row.label || '', lx + 24 * SC, y + 26 * SC, 24, '#C7D5EA', 700, 'left', ap);
      hbar(lx + 24 * SC, y + (rowH - 18 * SC) - 34 * SC, half - 48 * SC, 14 * SC, row.new, C('cyan').stroke, ap, true);
      card(rx, y, half, rowH - 18 * SC, 'rgba(148,163,184,0.26)', 'rgba(9,17,40,0.7)', ap, false, null, 16);
      txt(row.label || '', rx + 24 * SC, y + 26 * SC, 24, '#C7D5EA', 700, 'left', ap);
      hbar(rx + 24 * SC, y + (rowH - 18 * SC) - 34 * SC, half - 48 * SC, 14 * SC, row.old, 'rgba(148,163,184,0.75)', ap, false);
    });
    chip(CX - 230 * SC, BOT - 130 * SC, 460 * SC, 62 * SC, '🛡 production me vibe + discipline', C('emerald').stroke, C('emerald').stroke, rv(0.7, 0.9), true);
  }

  // ================= rules_checklist =================
  function modeRulesChecklist(lp, wp) {
    const rules = STATE.rules.slice(0, 5);
    const bw = CW * 0.82, x = CX - bw / 2;
    const y0 = TOP + STG_H * 0.12, rowH = (STG_H * 0.70) / Math.max(1, rules.length);
    card(x, y0 - 24 * SC, bw, rules.length * rowH + 84 * SC, 'rgba(148,163,184,0.24)', 'rgba(9,17,40,0.7)', rv(0.05, 0.25), false, null, 24);
    txt('VIBE CODING RULES', x + 36 * SC, y0 + 4 * SC, 28, C('cyan').stroke, 900, 'left', rv(0.05, 0.22), 2);
    rules.forEach(function (r, i) {
      const y = y0 + 60 * SC + i * rowH;
      const ap = rv(0.1 + i * 0.14, 0.32 + i * 0.14);
      const tick = rv(0.34 + i * 0.13, 0.5 + i * 0.13);
      card(x + 30 * SC, y - 22 * SC, 44 * SC, 44 * SC, C('emerald').stroke, 'rgba(6,42,33,0.5)', ap, false, null, 10);
      if (tick > 0.2) txt('✓', x + 52 * SC, y, 30, C('emerald').stroke, 900, 'center', tick);
      txt(r, x + 100 * SC, y, 28, '#EAF1FB', 700, 'left', ap);
    });
    txt('habit banao · phir vibe coding safe hai', CX, BOT - 70 * SC, 26, '#8A9AB5', 700, 'center', rv(0.72, 0.9));
  }

  // ================= before_after =================
  function modeBeforeAfter(lp, wp) {
    const half = CW * 0.44, gap = CW * 0.12;
    const lx = L, rx = R - half, y0 = TOP + STG_H * 0.16, bh = STG_H * 0.64;
    txt('SPAGHETTI', lx + half / 2, y0 - 46 * SC, 30, C('rose').stroke, 900, 'center', rv(0.06, 0.24));
    txt('CLEAN', rx + half / 2, y0 - 46 * SC, 30, C('emerald').stroke, 900, 'center', rv(0.06, 0.24));
    card(lx, y0, half, bh, C('rose').stroke, 'rgba(42,13,19,0.5)', rv(0.08, 0.3), false, null, 22);
    squiggle(lx + 40 * SC, y0 + 60 * SC, lx + half - 40 * SC, y0 + bh - 60 * SC, 30, ahex('#EF4444', 0.6), 2.4, rv(0.15, 0.5), lp * 7);
    STATE.beforeItems.slice(0, 4).forEach(function (s, i) {
      txt('✕ ' + s, lx + 40 * SC, y0 + 120 * SC + i * 62 * SC, 24, '#FCA5A5', 700, 'left', rv(0.3 + i * 0.08, 0.5 + i * 0.08));
    });
    card(rx, y0, half, bh, C('emerald').stroke, 'rgba(6,42,33,0.5)', rv(0.2, 0.44), true, C('emerald').glow, 22);
    STATE.afterItems.slice(0, 4).forEach(function (s, i) {
      const ap = rv(0.36 + i * 0.1, 0.56 + i * 0.1);
      card(rx + 30 * SC, y0 + 90 * SC + i * 62 * SC, half - 60 * SC, 50 * SC, C('emerald').stroke, 'rgba(6,42,33,0.4)', ap, false, null, 12);
      txt('✓ ' + s, rx + 50 * SC, y0 + 115 * SC + i * 62 * SC, 24, '#DBFBE9', 700, 'left', ap);
    });
    arrowSeg(lx + half + 6 * SC, y0 + bh / 2, rx - 6 * SC, y0 + bh / 2, C('amber').stroke, 5, rv(0.44, 0.64), false, 18);
    chip(CX - 130 * SC, BOT - 130 * SC, 260 * SC, 62 * SC, '♻ refactor', C('amber').stroke, C('amber').stroke, rv(0.7, 0.9), true);
  }

  // ================= verdict_cta =================
  function modeVerdict(lp, wp) {
    const cy = TOP + STG_H * 0.28, RR = 150 * SC;
    const ap = rv(0.08, 0.38);
    ctx.save();
    ctx.globalAlpha = ap;
    ctx.shadowColor = C('emerald').glow; ctx.shadowBlur = 44 * SC;
    ctx.fillStyle = ahex(C('emerald').stroke, 0.14); ctx.strokeStyle = C('emerald').stroke; ctx.lineWidth = 6 * SC;
    ctx.beginPath(); ctx.arc(CX, cy, RR, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.restore();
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
    txt('IDEA → WORKING APP · 15 MIN', CX, cy + RR + 60 * SC, 30, C('emerald').stroke, 900, 'center', rv(0.45, 0.68), 1);
    const metrics = STATE.metrics.slice(0, 3);
    const mw = CW * 0.30, mg = CW * 0.05;
    metrics.forEach(function (m, i) {
      const x = L + i * (mw + mg);
      const a2 = rv(0.55 + i * 0.08, 0.75 + i * 0.08);
      card(x, BOT - 230 * SC, mw, 150 * SC, 'rgba(148,163,184,0.24)', 'rgba(9,17,40,0.7)', a2, false, null, 18);
      txt(m[0], x + mw / 2, BOT - 175 * SC, 52, '#FFFFFF', 900, 'center', a2);
      txt(m[1], x + mw / 2, BOT - 120 * SC, 22, '#8A9AB5', 800, 'center', a2, 2);
    });
  }

  function draw() {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const lp = progressLP, wp = progressWP;
    const m = STATE.mode;
    ctx.save();
    ctx.scale(SC, SC);
    const introA = smooth(clamp01(lp / 0.10));
    const outroA = 1 - smooth(clamp01((lp - 0.90) / 0.10));
    ctx.globalAlpha = Math.min(introA, outroA);
    const cam = computeCam(m, lp);
    ctx.save();
    ctx.translate(CX, BASE_H / 2);
    ctx.scale(cam.zoom, cam.zoom);
    ctx.rotate(cam.rot);
    ctx.translate(-CX, -BASE_H / 2);
    ctx.translate(cam.dx, cam.dy);
    drawFX(lp);
    if (m === 'hero_hook') modeHeroHook(lp, wp);
    else if (m === 'prompt_flow') modePromptFlow(lp, wp);
    else if (m === 'blueprint_prd') modeBlueprintPrd(lp, wp);
    else if (m === 'tool_stack') modeToolStack(lp, wp);
    else if (m === 'step_timeline') modeStepTimeline(lp, wp);
    else if (m === 'checkpoint_tree') modeCheckpointTree(lp, wp);
    else if (m === 'spaghetti_trap') modeSpaghettiTrap(lp, wp);
    else if (m === 'context_files') modeContextFiles(lp, wp);
    else if (m === 'debug_compare') modeDebugCompare(lp, wp);
    else if (m === 'vibe_vs_traditional') modeVibeVsTraditional(lp, wp);
    else if (m === 'rules_checklist') modeRulesChecklist(lp, wp);
    else if (m === 'before_after') modeBeforeAfter(lp, wp);
    else modeVerdict(lp, wp);
    ctx.restore();
    drawWipe(lp);
    // top + bottom letterbox vignette
    ctx.save();
    const vg = ctx.createLinearGradient(0, 0, 0, BOT + 40 * SC);
    vg.addColorStop(0, 'rgba(5,8,20,0.35)'); vg.addColorStop(0.18, 'rgba(5,8,20,0)');
    ctx.fillStyle = vg; ctx.fillRect(0, 0, BASE_W, TOP + 60 * SC);
    ctx.restore();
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


def render_v9_vibe_coding_scene_frames(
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
    """Renders continuous Studio V9 "Vibe Coding Step-by-Step" frames + HUD for a scene."""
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

    html_doc = _build_vibe_coding_html(scene, prev_scene, w, h, tone=tone)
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
    draw.text((70, 130), f"{vd.get('headline_white', '')} {vd.get('headline_accent', '')}", fill=(232, 238, 249))
    draw.rectangle([60, 300, w - 60, 700], outline=(56, 189, 248), width=3)
    draw.text((80, 330), "Vibe Coding: PRD -> Blueprint -> Code", fill=(147, 163, 183))
    draw.rectangle([60, 730, w - 60, 1130], outline=(16, 185, 129), width=3)
    draw.text((80, 760), "Idea -> Prompt -> Cursor / Claude / GitHub -> Ship (15 min)", fill=(110, 231, 183))
    draw.text((80, 1180), "Spaghetti trap: git checkpoint + small prompts", fill=(252, 165, 165))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir
