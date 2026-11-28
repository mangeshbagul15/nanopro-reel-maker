"""
Studio V12 — Radial Agent & Pipeline Canvas renderer.

A production-grade, 100% additive Studio engine: ONE continuous dark 2D canvas
(#05070D / #0B1120) that renders a central AI Core hub wrapped by a horizontal
snake pipeline of six numbered node cards (01–06) flowing left→right on the
top row, down the right side, then right→left on the bottom row. The camera
pans & zooms (easeInOutCubic) onto each active node while contextual floating
mini-cards pop in beside it — zero hard cuts, zero slide swaps.

Structure (Intro + 6 Step Focus Beats + Outro Pull-Back = 8 scenes):
  radial_intro -> node_discover -> node_analyze -> node_generate -> node_edit
  -> node_approve -> node_publish -> radial_outro

Everything (hub, dashed rings, node cards, connectors, mini-cards, radar
minimap, step counter, header, word-highlighted caption, @badge) is drawn
procedurally via Canvas 2D vector math — zero external stock photos, zero
watermarks, zero trademarked logos, 100% copyright-safe / monetization-safe.

Driven by `window.__setStudioProgress(linP, wordP)` (voice-synced, arg_order="lp_wp").

This module is isolated: it never imports from / mutates any other Studio engine.
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, OUTPUT_DIR, VIDEO_FPS
from core.tone_engine import get_tone_profile

# ---------------------------------------------------------------------------
# Palette (same dark studio palette — kept consistent with V2–V11)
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
    "pink": "#EC4899",
    "crimson": "#F43F5E",
    "danger": "#F43F5E",
}

# ---------------------------------------------------------------------------
# 8 scene modes (Intro + 6 focus beats + Outro)
# ---------------------------------------------------------------------------
_VALID_MODES = [
    "radial_intro",
    "node_discover",
    "node_analyze",
    "node_generate",
    "node_edit",
    "node_approve",
    "node_publish",
    "radial_outro",
]

# mode -> focused node index (-1 = full-canvas overview)
_MODE_STEP: Dict[str, int] = {
    "radial_intro": -1,
    "node_discover": 0,
    "node_analyze": 1,
    "node_generate": 2,
    "node_edit": 3,
    "node_approve": 4,
    "node_publish": 5,
    "radial_outro": -1,
}

_HUB_CX, _HUB_CY = 540, 980
_FLOW_R = 330  # nominal spacing radius (kept for camera framing reference)

# Horizontal snake pipeline layout (2 rows x 3 columns) on the 9:16 canvas.
# Flow: 01 -> 02 -> 03 (top row, L->R), down the right side, then 04 -> 05 -> 06 (bottom row, R->L).
_PIPE_POS: Dict[int, tuple] = {
    0: (180, 620),   # 01 Discovery  — top-left
    1: (540, 620),   # 02 Analysis   — top-center
    2: (900, 620),   # 03 Generation — top-right
    3: (900, 1340),  # 04 Editing    — bottom-right
    4: (540, 1340),  # 05 Approval   — bottom-center
    5: (180, 1340),  # 06 Auto-Publish — bottom-left
}

# ---------------------------------------------------------------------------
# 6 numbered pipeline nodes (fixed snake structure, topic-adaptive labels)
# ---------------------------------------------------------------------------
_DEF_NODES: List[Dict[str, Any]] = [
    {"id": "discover", "n": 1, "title": "Discovery", "sub": "Ingestion · Research", "icon": "🔍", "color": "#38BDF8"},
    {"id": "analyze", "n": 2, "title": "Analysis", "sub": "Profiling · Schema", "icon": "📊", "color": "#F59E0B"},
    {"id": "generate", "n": 3, "title": "Generation", "sub": "Transform · Compute", "icon": "⚙️", "color": "#A855F7"},
    {"id": "edit", "n": 4, "title": "Editing", "sub": "Enrichment · Polish", "icon": "✂️", "color": "#EC4899"},
    {"id": "approve", "n": 5, "title": "Approval", "sub": "Validation · Quality", "icon": "✅", "color": "#10B981"},
    {"id": "publish", "n": 6, "title": "Auto-Publish", "sub": "Delivery · Sync", "icon": "🚀", "color": "#EF4444"},
]
for _i, _nd in enumerate(_DEF_NODES):
    _px, _py = _PIPE_POS[_i]
    _nd["x"] = _px
    _nd["y"] = _py

_DEF_HUB = {"title": "AI Core", "sub": "Orchestration Engine", "x": _HUB_CX, "y": _HUB_CY, "color": "#38BDF8"}

# Contextual floating mini-card payloads (one per node)
_DEF_CARDS: Dict[str, Dict[str, Any]] = {
    "discover": {"type": "checklist", "title": "Ranked Sources",
                 "rows": [["Repo signals", True], ["Docs & issues", False], ["Community Q&A", False]]},
    "analyze": {"type": "spark", "title": "Trend & Profile", "label": "+38%",
                "series": [3, 5, 4, 7, 6, 9, 8, 11, 12]},
    "generate": {"type": "worker", "title": "Generation Engine", "worker": "AI Worker",
                 "batch": "12 items generated"},
    "edit": {"type": "tracks", "title": "Pipeline Edit", "tracks": ["Cuts + SFX", "Captions", "PRO EDIT"]},
    "approve": {"type": "review", "title": "Quality Gate", "state": "Approve", "note": "auto-validated"},
    "publish": {"type": "publish", "title": "Multi-Target Sync", "targets": ["YouTube", "Shorts", "Instagram"]},
}

_DEF_VERDICT = [
    {"title": "Discover → Research", "sub": "auto source scan"},
    {"title": "Generate → Validate", "sub": "batch compute + gate"},
    {"title": "Publish → Sync", "sub": "multi-target delivery"},
]

_DEF_METRICS = [["6", "AGENTS"], ["24/7", "AUTOMATED"], ["0", "MANUAL STEPS"]]

_DEF_KPIS: Dict[str, List[List[str]]] = {
    "radial_intro": [["Steps", "6"], ["Mode", "AUTO"], ["Status", "live"]],
    "node_discover": [["Node", "01"], ["Stage", "ingest"], ["Sources", "ranked"]],
    "node_analyze": [["Node", "02"], ["Stage", "profile"], ["Trend", "+38%"]],
    "node_generate": [["Node", "03"], ["Stage", "compute"], ["Batch", "12"]],
    "node_edit": [["Node", "04"], ["Stage", "polish"], ["Tracks", "3"]],
    "node_approve": [["Node", "05"], ["Stage", "gate"], ["State", "approve"]],
    "node_publish": [["Node", "06"], ["Stage", "sync"], ["Targets", "3"]],
    "radial_outro": [["Agents", "6"], ["Uptime", "24/7"], ["Manual", "0"]],
}

# Default camera rig per scene mode (the JS rig mirrors it)
_CAMERA_RIG: Dict[str, Dict[str, Any]] = {
    "radial_intro": {"focus": -1, "z0": 0.92, "z1": 1.05, "pan": True},
    "node_discover": {"focus": 0, "z0": 1.55, "z1": 1.72},
    "node_analyze": {"focus": 1, "z0": 1.60, "z1": 1.74},
    "node_generate": {"focus": 2, "z0": 1.60, "z1": 1.76},
    "node_edit": {"focus": 3, "z0": 1.60, "z1": 1.74},
    "node_approve": {"focus": 4, "z0": 1.60, "z1": 1.74},
    "node_publish": {"focus": 5, "z0": 1.60, "z1": 1.74},
    "radial_outro": {"focus": -1, "z0": 1.74, "z1": 0.92, "pan": True},
}


def _tone_radial_motion(tone: str, role: str, scene_tone: Optional[str]) -> Dict[str, float]:
    """Maps Script Tone -> orbit / flow / glow speed multipliers (voice-sync feel)."""
    prof = get_tone_profile(tone, scene_tone=scene_tone, role=role)
    t_key = prof.get("key", "warm_mentor_hi")
    if t_key in ("fireship_octane", "youth_friend_turbo", "cage_match_vs", "myth_buster_contrarian"):
        return {"orbit": 1.30, "flow": 1.45, "glow": 1.25}
    if t_key in ("war_story_postmortem", "dramatic_performance", "bigtech_reverse_engineer"):
        return {"orbit": 1.05, "flow": 1.08, "glow": 1.06}
    return {"orbit": 1.0, "flow": 1.0, "glow": 1.0}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _as_list(val: Any, default: List[Any]) -> List[Any]:
    out = [dict(d) for d in val if isinstance(d, dict)] if isinstance(val, list) else []
    return out if out else [dict(d) for d in default]


def _str_list(val: Any, default: List[str]) -> List[str]:
    out = [str(s) for s in val if str(s).strip()] if isinstance(val, list) else []
    return out if out else list(default)


def _hex_to_rgba(hex_col: str, alpha: float) -> str:
    h = str(hex_col or "#38BDF8").replace("#", "")
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except Exception:
        r, g, b = 56, 189, 248
    return f"rgba({r},{g},{b},{alpha:.3f})"


def _caption_words_html(caption: str) -> str:
    """Wraps each caption word in a span so the JS can highlight the spoken word."""
    words = [w for w in str(caption or "").split(" ") if w != ""]
    if not words:
        return "&nbsp;"
    return " ".join(f'<span class="wd">{html.escape(w)}</span>' for w in words)


# ---------------------------------------------------------------------------
# RadialBlueprintCompiler — topic/script -> 6-node radial timeline + hub
# ---------------------------------------------------------------------------
class RadialBlueprintCompiler:
    """Parses a topic/narration into a deterministic 6-node radial blueprint.

    The clean 6-node radial structure is always preserved; only the hub label and
    node micro-labels adapt to the user's topic (Data Engineering, SQL, Python,
    AWS, Snowflake, Airflow, AI Agents, or general tech).
    """

    HUB_KEYWORDS: Dict[str, tuple] = {
        "AI Agents": ("agent", "agentic", "rag", "llm", "copilot", "chatbot"),
        "Data Engineering": ("data engineer", "etl", "elt", "pipeline", "dbt", "airflow", "orchestrat"),
        "SQL Engine": ("sql", "query", "database", "db ", "join", "warehouse"),
        "Python": ("python", "pandas", "script", "notebook"),
        "AWS Cloud": ("aws", "s3", "lambda", "ec2", "cloud", "serverless"),
        "Snowflake": ("snowflake", "data cloud", "virtual warehouse"),
    }

    def __init__(self, topic: str, narration: str = ""):
        self.topic = str(topic or "")
        self.narration = str(narration or "")

    def hub(self) -> Dict[str, Any]:
        low = f" {self.topic.lower()} {self.narration.lower()} "
        for label, kws in self.HUB_KEYWORDS.items():
            if any(k in low for k in kws):
                return {"title": label, "sub": "Orchestration Engine"}
        return {"title": "AI Core", "sub": "Orchestration Engine"}

    def compile(self) -> Dict[str, Any]:
        hub = dict(_DEF_HUB)
        hub.update(self.hub())
        hub["x"], hub["y"] = _HUB_CX, _HUB_CY
        return {"hub": hub, "nodes": [dict(n) for n in _DEF_NODES]}


# ---------------------------------------------------------------------------
# Modular engine pieces (thin, documented containers used by the pipeline)
# ---------------------------------------------------------------------------
class RadialCameraRigV12:
    """Smooth easeInOutCubic camera `(x, y, zoom)` travel + pull-back transitions."""

    MODE_CAM = _CAMERA_RIG

    @staticmethod
    def for_mode(mode: str) -> Dict[str, Any]:
        return dict(_CAMERA_RIG.get(mode, _CAMERA_RIG["radial_intro"]))


class RadialCanvasRendererV12:
    """Radial canvas renderer facade (delegates to the module HTML builder)."""

    NODES = tuple(n["id"] for n in _DEF_NODES)
    MODES = tuple(_VALID_MODES)

    def build_html(self, scene: Dict[str, Any], prev_scene: Optional[Dict[str, Any]],
                   width: int, height: int, tone: str = "auto_2026_director") -> str:
        return _build_radial_canvas_html(scene, prev_scene, width, height, tone=tone)


class FrameAndVideoPipelineV12:
    """Hook exposing the Studio frame-render contract for the app/animator pipeline."""

    @staticmethod
    def render(scene: Dict[str, Any], scene_idx: int, **kwargs: Any) -> Path:
        return render_v12_radial_canvas_scene_frames(scene, scene_idx, **kwargs)


# ---------------------------------------------------------------------------
# HTML assembly
# ---------------------------------------------------------------------------
def _build_radial_canvas_html(
    scene: Dict[str, Any],
    prev_scene: Optional[Dict[str, Any]],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    mode = str(vd.get("scene_mode") or "radial_intro").strip()
    if mode not in _VALID_MODES:
        mode = "radial_intro"

    accent_hex = _ACCENT_HEX.get(str(vd.get("accent_color") or "cyan"), "#38BDF8")
    accent_soft = _hex_to_rgba(accent_hex, 0.16)
    motion = _tone_radial_motion(tone, str(scene.get("role") or ""), scene.get("scene_tone"))
    sc = min(width, height) / 1080.0

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )

    # ---- blueprint compilation (explicit vd wins, else keyword compile) -----
    comp = RadialBlueprintCompiler(
        str(vd.get("topic") or scene.get("narration") or ""),
        str(scene.get("narration") or ""),
    ).compile()
    hub = dict(comp["hub"])
    hub_over = vd.get("hub")
    if isinstance(hub_over, dict):
        hub.update({k: v for k, v in hub_over.items() if k in ("title", "sub", "color") and v})

    nodes_raw = vd.get("nodes")
    explicit_titles = {}
    if isinstance(nodes_raw, list):
        for ov in nodes_raw:
            if isinstance(ov, dict) and ov.get("id"):
                explicit_titles[ov["id"]] = ov
    nodes: List[Dict[str, Any]] = []
    for n in comp["nodes"]:
        nn = dict(n)
        ov = explicit_titles.get(n["id"])
        if ov:
            nn.update({k: v for k, v in ov.items() if k in ("title", "sub", "icon", "color") and v})
        nodes.append(nn)

    # ---- contextual floating mini-cards (explicit vd cards win) ------------
    cards_over = vd.get("cards")
    cards: Dict[str, Any] = {}
    for n in nodes:
        base = dict(_DEF_CARDS.get(n["id"], {"type": "checklist", "title": n["title"], "rows": []}))
        if isinstance(cards_over, dict) and isinstance(cards_over.get(n["id"]), dict):
            base.update({k: v for k, v in cards_over[n["id"]].items() if v not in (None, "")})
        cards[n["id"]] = base

    verdict = _as_list(vd.get("verdict"), _DEF_VERDICT)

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
        else [list(k) for k in _DEF_KPIS.get(mode, [["Steps", "6"], ["Mode", "AUTO"], ["Status", "live"]])]
    )

    cta = dict(vd.get("cta") or {})

    state_json = json.dumps(
        {
            "mode": mode,
            "accent": accent_hex,
            "motion": motion,
            "hub": hub,
            "nodes": nodes,
            "cards": cards,
            "verdict": verdict,
            "metrics": metrics,
            "cam": _CAMERA_RIG,
            "stepIndex": _MODE_STEP.get(mode, -1),
            "seed": abs(hash(str(scene.get("narration", "")) + mode)) % 9973,
        },
        ensure_ascii=False,
    )

    zone_pill = html.escape(str(vd.get("hud_pill") or "6-STEP AUTOMATED PIPELINE"))
    tel = html.escape(str(vd.get("telemetry") or "AUTOPILOT · LIVE"))
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))
    question = html.escape(str(vd.get("question") or ""))
    caption = _caption_words_html(vd.get("caption") or scene.get("narration") or "")

    option_a = html.escape(str(cta.get("option_a") or "✅ Fully Automated"))
    option_b = html.escape(str(cta.get("option_b") or "❌ Manual Grind"))
    footer_note = html.escape(str(cta.get("footer_note") or "Save this pipeline before your next build!"))
    cta_label_a = html.escape(str(cta.get("label_a") or "AUTOPILOT"))
    cta_label_b = html.escape(str(cta.get("label_b") or "MANUAL"))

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
        "%%ACCENT_SOFT%%": accent_soft,
        "%%WM%%": wm_html,
        "%%PILL%%": zone_pill,
        "%%TEL%%": tel,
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
    --bg0: #05070D;
    --bg1: #0B1120;
    --ink: #E8EEF9;
    --muted: #8A9AB5;
    --accent: %%ACCENT%%;
    --accent-soft: %%ACCENT_SOFT%%;
  }
  html, body {
    width: %%W%%px; height: %%H%%px; overflow: hidden;
    background: radial-gradient(circle at 50% 34%, rgba(56,189,248,0.10) 0%, var(--bg1) 48%, var(--bg0) 100%);
    color: var(--ink);
    font-family: "Nirmala UI", "Segoe UI", "Noto Sans Devanagari", "Apple Color Emoji", system-ui, sans-serif;
  }
  #stage { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 2; }

  .hud {
    position: absolute; top: 0; left: 0; width: 100%; z-index: 6;
    padding: calc(32px * var(--sc)) calc(48px * var(--sc)) calc(20px * var(--sc));
    display: flex; flex-direction: column; align-items: center; text-align: center;
    background: linear-gradient(180deg, rgba(5,7,13,0.96) 0%, rgba(7,12,28,0.78) 70%, rgba(7,12,28,0.0) 100%);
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
    background: linear-gradient(0deg, rgba(5,7,13,0.96) 0%, rgba(7,12,28,0.78) 60%, rgba(7,12,28,0.0) 100%);
  }
  .caption-wrap { width: 100%; text-align: center; }
  .caption {
    font-size: calc(34px * var(--sc)); font-weight: 800; line-height: 1.5; color: #F1F6FF;
    text-shadow: 0 4px 18px rgba(0,0,0,0.72); min-height: calc(46px * var(--sc));
  }
  .caption .wd { padding: calc(2px * var(--sc)) calc(6px * var(--sc)); border-radius: calc(9px * var(--sc)); transition: color .10s linear, background .10s linear, box-shadow .10s linear; }
  .caption .wd.on { color: #FFFFFF; background: var(--accent-soft); box-shadow: 0 0 18px var(--accent-soft); }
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
      <div class="telemetry"><span class="live"></span><span id="tel">%%TEL%%</span></div>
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

  const ACCENT = STATE.accent || '#38BDF8';
  const HUB = STATE.hub || { title: 'AI Core', sub: 'Orchestration Engine', x: 540, y: 980, color: '#38BDF8' };
  const NODES = STATE.nodes || [];
  const CARDS = STATE.cards || {};
  const VERDICT = STATE.verdict || [];
  const METRICS = STATE.metrics || [];
  const CAMRIG = STATE.cam || {};
  const TAU = Math.PI * 2;

  function clamp01(v) { return Math.max(0, Math.min(1, Number(v) || 0)); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function smooth(t) { t = clamp01(t); return t * t * (3 - 2 * t); }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function easeOut(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }
  function easeInOutCubic(t) { t = clamp01(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
  function easeOutBack(t) { t = clamp01(t); const c = 1.70158; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); }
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
  function pulse(t) { return 0.5 + 0.5 * Math.sin(t * TAU); }

  // ---- base geometry (9:16 safe zones: top 12%, bottom 18%, right 12%) ----
  const BASE_W = W / SC, BASE_H = H / SC;
  const SAFE_TOP = BASE_H * 0.130, SAFE_BOT = BASE_H * 0.820;
  const SAFE_L = BASE_W * 0.055, SAFE_R = BASE_W * 0.880;
  const FOCUS_X = BASE_W / 2;
  const FOCUS_Y = (SAFE_TOP + SAFE_BOT) / 2;
  const HUBX = HUB.x, HUBY = HUB.y;
  const FLOW_R = 330;

  // Ordered consecutive pipeline edges (snake: 01->02->03->04->05->06)
  const FLOW_EDGES = [[0,1],[1,2],[2,3],[3,4],[4,5]];

  // Camera rig (x, y, zoom, micro-shake)
  const CAM = { x: HUBX, y: HUBY, zoom: 1.0, sx: 0, sy: 0 };
  function w2s(x, y) { return { x: FOCUS_X + (x - CAM.x) * CAM.zoom, y: FOCUS_Y + (y - CAM.y) * CAM.zoom }; }

  function updateCam(mode, lp) {
    const c = CAMRIG[mode] || { focus: -1, z0: 1, z1: 1 };
    const f = (typeof c.focus === 'number') ? c.focus : -1;
    const z = lerp(c.z0 || 1, c.z1 || 1, easeInOutCubic(lp));
    let tx = HUBX, ty = HUBY;
    if (f >= 0 && NODES[f]) {
      const nd = NODES[f];
      const k = easeInOutCubic(clamp01(lp / 0.30));
      tx = lerp(HUBX, nd.x, k); ty = lerp(HUBY, nd.y, k);
    } else if (c.pan) {
      const a = lp * Math.PI * 0.6;
      tx = HUBX + Math.cos(a) * 26; ty = HUBY + Math.sin(a) * 16;
    }
    CAM.zoom = z; CAM.x = tx; CAM.y = ty;
    const sa = (STATE.motion && STATE.motion.shake) || 0;
    CAM.sx = Math.sin(lp * 42) * 2.2 * sa * SC;
    CAM.sy = Math.cos(lp * 49) * 1.8 * sa * SC;
  }

  // ---- drawing primitives ----
  function rr(x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }
  function txt(s, x, y, size, color, weight, align, alpha, ls) {
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.fillStyle = color;
    ctx.font = (weight || 700) + ' ' + size + 'px "Nirmala UI","Segoe UI","Noto Sans Devanagari","Apple Color Emoji",system-ui,sans-serif';
    ctx.textAlign = align || 'left';
    ctx.textBaseline = 'middle';
    if (ls && ('letterSpacing' in ctx)) ctx.letterSpacing = ls + 'px';
    ctx.fillText(String(s), x, y);
    ctx.restore();
  }
  function glowDot(x, y, r, color, alpha) {
    ctx.save();
    ctx.globalAlpha = (alpha === undefined ? 1 : alpha);
    const g = ctx.createRadialGradient(x, y, 0, x, y, r * 3.2);
    g.addColorStop(0, ahex(color, 0.95)); g.addColorStop(0.4, ahex(color, 0.45)); g.addColorStop(1, ahex(color, 0));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r * 3.2, 0, TAU); ctx.fill();
    ctx.fillStyle = '#FFFFFF'; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
    ctx.restore();
  }
  function ring(cx, cy, rad, dash, rot, color, lw, alpha) {
    ctx.save();
    ctx.globalAlpha = (alpha === undefined ? 1 : alpha);
    ctx.setLineDash([dash, dash * 0.8]);
    ctx.lineDashOffset = rot;
    ctx.strokeStyle = color; ctx.lineWidth = lw;
    ctx.beginPath(); ctx.arc(cx, cy, rad, 0, TAU); ctx.stroke();
    ctx.restore();
  }
  function card(x, y, w, h, stroke, fill, accent, glow) {
    ctx.save();
    if (glow) { ctx.shadowColor = ahex(accent, 0.5); ctx.shadowBlur = 22 * SC; }
    ctx.fillStyle = fill; ctx.strokeStyle = stroke; ctx.lineWidth = 1.8 * SC;
    rr(x, y, w, h, 18 * SC); ctx.fill(); ctx.stroke();
    ctx.restore();
  }
  function arrow(ax, ay, bx, by, color, lw, head) {
    const dx = bx - ax, dy = by - ay;
    const len = Math.hypot(dx, dy) || 1;
    const ux = dx / len, uy = dy / len;
    const hl = head || 14 * SC;
    const hx = bx - ux * hl * 1.1, hy = by - uy * hl * 1.1;
    ctx.save();
    ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(hx, hy); ctx.stroke();
    const px = -uy, py = ux;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(bx, by);
    ctx.lineTo(hx + px * hl * 0.55, hy + py * hl * 0.55);
    ctx.lineTo(hx - px * hl * 0.55, hy - py * hl * 0.55);
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }

  const WORLD_CX = HUBX, WORLD_CY = HUBY;

  // Animated pipeline flow: snake arrows between consecutive nodes (01->02->...->06)
  function drawPipelineFlow(lp, activeIdx) {
    const mf = (STATE.motion && STATE.motion.flow) || 1;
    FLOW_EDGES.forEach(function (e, i) {
      const a = w2s(NODES[e[0]].x, NODES[e[0]].y);
      const b = w2s(NODES[e[1]].x, NODES[e[1]].y);
      const active = (activeIdx === e[1]) || (activeIdx === e[0] && i === 0);
      const col = NODES[e[1]].color;
      // animated flow dashes
      ctx.save();
      ctx.globalAlpha = active ? 0.95 : 0.34;
      ctx.strokeStyle = active ? ahex(col, 0.85) : ahex(col, 0.28);
      ctx.lineWidth = (active ? 3.0 : 1.8) * SC;
      ctx.setLineDash([10 * SC, 8 * SC]);
      ctx.lineDashOffset = -lp * 70 * mf;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();
      // travelling packet
      const t = (lp * 1.6 * mf + i / FLOW_EDGES.length) % 1;
      glowDot(lerp(a.x, b.x, t), lerp(a.y, b.y, t), (active ? 5 : 3.2) * SC, col, active ? 0.95 : 0.4);
      // arrowhead near destination (only when flow is visible)
      const ah = 14 * CAM.zoom;
      const dx = b.x - a.x, dy = b.y - a.y;
      const ln = Math.hypot(dx, dy) || 1;
      const ux = dx / ln, uy = dy / ln;
      const bx = b.x - ux * (58 * CAM.zoom), by = b.y - uy * (58 * CAM.zoom);
      arrow(a.x + ux * 6 * SC, a.y + uy * 6 * SC, bx, by,
            active ? ahex(col, 0.8) : ahex(col, 0.30),
            (active ? 2.6 : 1.4) * SC, ah);
    });
  }

  // Subtle orchestration links from the central AI Core hub to every node
  function drawHubLinks(lp, activeIdx) {
    const a = w2s(HUBX, HUBY);
    NODES.forEach(function (nd, i) {
      const b = w2s(nd.x, nd.y);
      const active = i === activeIdx;
      ctx.save();
      ctx.globalAlpha = active ? 0.55 : 0.16;
      ctx.strokeStyle = ahex(nd.color, active ? 0.55 : 0.22);
      ctx.lineWidth = (active ? 1.8 : 1.0) * SC;
      ctx.setLineDash([5 * SC, 7 * SC]); ctx.lineDashOffset = -lp * 40;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      ctx.setLineDash([]); ctx.restore();
    });
  }

  function drawAmbient(lp) {
    const rnd = rng(STATE.seed || 7);
    for (let i = 0; i < 26; i++) {
      const bx = rnd(), by = rnd(), sp = 0.25 + rnd() * 0.6;
      const wy = SAFE_TOP + ((by * BASE_H + lp * sp * 300) % (SAFE_BOT - SAFE_TOP));
      const wx = SAFE_L + bx * (SAFE_R - SAFE_L);
      const a = 0.06 + 0.10 * pulse(lp * 0.7 + i);
      ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = ACCENT;
      ctx.beginPath(); ctx.arc(wx, wy, 1.6 * SC, 0, TAU); ctx.fill(); ctx.restore();
    }
  }

  function drawHub(lp) {
    const c = w2s(HUBX, HUBY);
    const r = 92 * CAM.zoom;
    const pl = pulse(lp * 1.2 * ((STATE.motion && STATE.motion.glow) || 1));
    const g = ctx.createRadialGradient(c.x, c.y, 0, c.x, c.y, r * 2.6);
    g.addColorStop(0, ahex(ACCENT, 0.40)); g.addColorStop(0.5, ahex(ACCENT, 0.13)); g.addColorStop(1, ahex(ACCENT, 0));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(c.x, c.y, r * 2.6, 0, TAU); ctx.fill();
    ctx.save();
    ctx.shadowColor = ahex(ACCENT, 0.75); ctx.shadowBlur = 26 * SC;
    ctx.fillStyle = 'rgba(9,14,30,0.96)'; ctx.strokeStyle = ACCENT; ctx.lineWidth = 2.4 * SC;
    ctx.beginPath(); ctx.arc(c.x, c.y, r, 0, TAU); ctx.fill(); ctx.stroke();
    ctx.restore();
    ring(c.x, c.y, r * 0.70, 6 * SC, lp * 120, ahex(ACCENT, 0.5), 1.4 * SC);
    ctx.save();
    ctx.shadowColor = '#FFFFFF'; ctx.shadowBlur = 10 * SC;
    txt(HUB.title, c.x, c.y - 9 * SC, 27 * CAM.zoom, '#FFFFFF', 900, 'center', 1);
    ctx.restore();
    txt(HUB.sub, c.x, c.y + 20 * SC, 16 * CAM.zoom, ahex(ACCENT, 0.92), 800, 'center', 1, 0.5 * SC);
  }

  function drawNode(node, active, appear, lp) {
    const p = w2s(node.x, node.y);
    const box = 118 * CAM.zoom * (active ? 1.10 : 1.0);
    const x = p.x - box / 2, y = p.y - box / 2;
    if (active) {
      const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, box * 1.55);
      g.addColorStop(0, ahex(node.color, 0.24)); g.addColorStop(1, ahex(node.color, 0));
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p.x, p.y, box * 1.55, 0, TAU); ctx.fill();
    }
    ctx.save();
    ctx.globalAlpha = (0.30 + 0.70 * appear) * (active ? 1 : 0.74);
    if (active) { ctx.shadowColor = ahex(node.color, 0.85); ctx.shadowBlur = 30 * SC; }
    ctx.fillStyle = active ? ahex(node.color, 0.22) : 'rgba(11,18,38,0.92)';
    ctx.strokeStyle = active ? node.color : ahex(node.color, 0.5);
    ctx.lineWidth = (active ? 3 : 1.8) * SC;
    rr(x, y, box, box, 20 * SC); ctx.fill(); ctx.stroke();
    ctx.restore();
    txt(node.icon || '●', p.x, p.y - 3 * SC, box * 0.40, '#FFFFFF', 400, 'center', active ? 1 : 0.85);
    const br = 15 * SC, bx = x + 2 * SC + br, by = y + 2 * SC + br;
    ctx.save(); ctx.fillStyle = node.color; ctx.beginPath(); ctx.arc(bx, by, br, 0, TAU); ctx.fill(); ctx.restore();
    txt(('0' + node.n).slice(-2), bx, by + 1 * SC, 15 * SC, '#06101F', 900, 'center', 1);
    txt(node.title, p.x, p.y + box / 2 + 22 * SC, 24 * CAM.zoom, active ? '#FFFFFF' : '#C7D5EA', 800, 'center', active ? 1 : 0.85);
    txt(node.sub, p.x, p.y + box / 2 + 46 * SC, 16 * CAM.zoom, '#8A9AB5', 700, 'center', active ? 0.95 : 0.55);
  }

  function drawMiniCard(node, lp) {
    const card_ = CARDS[node.id];
    if (!card_) return;
    const appear = clamp01((lp - 0.32) / 0.26);
    if (appear <= 0) return;
    const pop = easeOutBack(appear);
    const cw = 330 * CAM.zoom, ch = 190 * CAM.zoom;
    const c = w2s(node.x, node.y + 250);
    const x = c.x - cw / 2, y = c.y - ch / 2;
    ctx.save();
    ctx.globalAlpha = clamp01(appear * 1.4);
    ctx.translate(c.x, c.y); ctx.scale(pop, pop); ctx.translate(-c.x, -c.y);
    card(x, y, cw, ch, ahex(node.color, 0.75), 'rgba(8,13,28,0.95)', node.color, true);
    // accent header bar
    ctx.save(); ctx.fillStyle = node.color;
    rr(x + 1.2 * SC, y + 1.2 * SC, cw - 2.4 * SC, 30 * CAM.zoom, 16 * SC); ctx.fill(); ctx.restore();
    txt(card_.title || node.title, x + 16 * SC, y + 16 * CAM.zoom, 17 * CAM.zoom, '#06101F', 900, 'left', 1);
    // connector stub from node to card
    ctx.save(); ctx.strokeStyle = ahex(node.color, 0.5); ctx.lineWidth = 1.6 * SC;
    ctx.setLineDash([6 * SC, 6 * SC]);
    ctx.beginPath(); ctx.moveTo(c.x, y); ctx.lineTo(c.x, y - 46 * CAM.zoom); ctx.stroke();
    ctx.restore();

    const t = card_.type || 'checklist';
    const bx = x + 16 * SC, by = y + 44 * CAM.zoom;
    if (t === 'checklist') {
      const rows = card_.rows || [];
      rows.forEach(function (rw, i) {
        const on = rw[1];
        const ry = by + i * 40 * CAM.zoom;
        ctx.save();
        ctx.fillStyle = on ? ahex(node.color, 0.20) : 'rgba(148,163,184,0.08)';
        if (on) { ctx.strokeStyle = ahex(node.color, 0.6); ctx.lineWidth = 1.4 * SC; }
        rr(bx, ry, cw - 32 * SC, 32 * CAM.zoom, 9 * SC); ctx.fill();
        if (on) ctx.stroke();
        ctx.restore();
        txt(on ? '✓' : '○', bx + 16 * SC, ry + 16 * CAM.zoom, 18 * CAM.zoom, on ? node.color : '#8A9AB5', 900, 'center', 1);
        txt(rw[0], bx + 34 * SC, ry + 16 * CAM.zoom, 18 * CAM.zoom, on ? '#FFFFFF' : '#8A9AB5', 800, 'left', on ? 1 : 0.75);
      });
    } else if (t === 'spark') {
      const series = card_.series || [];
      const gw = cw - 90 * SC, gh = 96 * CAM.zoom, gx = bx, gy = by + 6;
      const mx = Math.max.apply(null, series) || 1;
      ctx.save(); ctx.strokeStyle = ahex(node.color, 0.9); ctx.lineWidth = 3 * SC;
      ctx.beginPath();
      series.forEach(function (v, i) {
        const px = gx + (i / Math.max(1, series.length - 1)) * gw;
        const py = gy + gh - (v / mx) * gh;
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      });
      ctx.stroke(); ctx.restore();
      txt(card_.label || '', x + cw - 30 * SC, by + 30 * CAM.zoom, 40 * CAM.zoom, node.color, 900, 'right', 1);
      txt('metric trend', bx, gy + gh + 22 * CAM.zoom, 15 * CAM.zoom, '#8A9AB5', 700, 'left', 0.9);
    } else if (t === 'worker') {
      const cxv = bx + 46 * CAM.zoom, cyv = by + 42 * CAM.zoom, r = 34 * CAM.zoom;
      ctx.save(); ctx.fillStyle = ahex(node.color, 0.22); ctx.strokeStyle = node.color; ctx.lineWidth = 2 * SC;
      ctx.beginPath(); ctx.arc(cxv, cyv, r, 0, TAU); ctx.fill(); ctx.stroke(); ctx.restore();
      txt('🤖', cxv, cyv, 34 * CAM.zoom, '#FFFFFF', 400, 'center', 1);
      txt(card_.worker || 'AI Worker', bx + 96 * CAM.zoom, by + 30 * CAM.zoom, 20 * CAM.zoom, '#FFFFFF', 800, 'left', 1);
      ctx.save(); ctx.fillStyle = ahex(node.color, 0.20); ctx.strokeStyle = ahex(node.color, 0.6);
      rr(bx + 96 * CAM.zoom, by + 52 * CAM.zoom, cw - 128 * SC, 30 * CAM.zoom, 15 * SC); ctx.fill(); ctx.stroke(); ctx.restore();
      txt(card_.batch || 'batch complete', bx + 108 * CAM.zoom, by + 67 * CAM.zoom, 15 * CAM.zoom, node.color, 900, 'left', 1);
    } else if (t === 'tracks') {
      const tracks = card_.tracks || [];
      const colors = [node.color, '#38BDF8', '#F59E0B'];
      tracks.forEach(function (tn, i) {
        const ty = by + i * 38 * CAM.zoom;
        ctx.save(); ctx.globalAlpha = 0.9;
        ctx.fillStyle = 'rgba(148,163,184,0.10)';
        rr(bx, ty, cw - 32 * SC, 26 * CAM.zoom, 7 * SC); ctx.fill();
        ctx.fillStyle = colors[i % colors.length];
        rr(bx, ty, (0.45 + 0.18 * (i + 1)) * (cw - 32 * SC) * 0.6, 26 * CAM.zoom, 7 * SC); ctx.fill();
        ctx.restore();
        txt(tn, bx + 10 * SC, ty + 13 * CAM.zoom, 15 * CAM.zoom, '#0B1120', 900, 'left', 1);
        txt('#' + (i + 1), x + cw - 20 * SC, ty + 13 * CAM.zoom, 14 * CAM.zoom, '#8A9AB5', 800, 'right', 0.9);
      });
    } else if (t === 'review') {
      const state = card_.state || 'Approve';
      txt(card_.note || '', bx, by + 8 * CAM.zoom, 16 * CAM.zoom, '#8A9AB5', 700, 'left', 0.9);
      ctx.save();
      ctx.fillStyle = ahex(node.color, 0.22); ctx.strokeStyle = node.color; ctx.lineWidth = 2 * SC;
      rr(bx, by + 34 * CAM.zoom, 150 * CAM.zoom, 46 * CAM.zoom, 12 * SC); ctx.fill(); ctx.stroke();
      ctx.restore();
      txt('✓ ' + state, bx + 75 * CAM.zoom, by + 57 * CAM.zoom, 22 * CAM.zoom, node.color, 900, 'center', 1);
      ctx.save();
      ctx.fillStyle = 'rgba(148,163,184,0.12)'; ctx.strokeStyle = 'rgba(148,163,184,0.4)'; ctx.lineWidth = 1.6 * SC;
      rr(bx + 166 * CAM.zoom, by + 34 * CAM.zoom, 96 * CAM.zoom, 46 * CAM.zoom, 12 * SC); ctx.fill(); ctx.stroke();
      ctx.restore();
      txt('Edit', bx + 214 * CAM.zoom, by + 57 * CAM.zoom, 22 * CAM.zoom, '#C7D5EA', 800, 'center', 0.9);
    } else if (t === 'publish') {
      const targets = card_.targets || [];
      targets.forEach(function (tg, i) {
        const ty = by + i * 38 * CAM.zoom;
        txt('●', bx + 8 * SC, ty + 14 * CAM.zoom, 16 * CAM.zoom, '#10B981', 900, 'center', 1);
        txt(tg, bx + 28 * SC, ty + 14 * CAM.zoom, 19 * CAM.zoom, '#FFFFFF', 800, 'left', 1);
        txt('✓ synced', x + cw - 20 * SC, ty + 14 * CAM.zoom, 15 * CAM.zoom, '#10B981', 900, 'right', 1);
      });
    }
    ctx.restore();
  }

  // ---- camera HUD (radar minimap + step counter) ----
  function drawHUD(lp) {
    const size = 156 * SC, mx = SAFE_R - size - 6 * SC, my = SAFE_TOP + 6 * SC;
    const rad = size / 2, mcx = mx + rad, mcy = my + rad;
    ctx.save(); ctx.globalAlpha = 0.94;
    ctx.fillStyle = 'rgba(7,12,24,0.82)'; rr(mx, my, size, size, 16); ctx.fill();
    ctx.strokeStyle = ahex(ACCENT, 0.5); ctx.lineWidth = 2 * SC; ctx.stroke();
    ctx.strokeStyle = 'rgba(148,163,184,0.18)';
    [0.5, 0.8].forEach(function (rf) { ctx.beginPath(); ctx.arc(mcx, mcy, rad * rf, 0, TAU); ctx.stroke(); });
    const ang = ((lp * 1.4) % 1) * TAU;
    const g = ctx.createLinearGradient(mcx, mcy, mcx + Math.cos(ang) * rad, mcy + Math.sin(ang) * rad);
    g.addColorStop(0, ahex(ACCENT, 0)); g.addColorStop(1, ahex(ACCENT, 0.35));
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.moveTo(mcx, mcy); ctx.arc(mcx, mcy, rad - 6 * SC, ang - 0.6, ang + 0.6); ctx.closePath(); ctx.fill();
    NODES.forEach(function (nd, i) {
      // mini-map mirrors the real 2-row snake pipeline layout
      const row = i < 3 ? 0 : 1;
      const col = row === 0 ? i : (5 - i);
      const px = mcx + (col - 1) * 30 * SC;
      const py = mcy + (row - 0.5) * 52 * SC;
      const act = i === STATE.stepIndex;
      glowDot(px, py, (act ? 4.6 : 3.0) * SC, nd.color, act ? 1 : 0.7);
    });
    glowDot(mcx, mcy, 4 * SC, ACCENT, 1);
    ctx.restore();
    txt('RADAR', mx + 8 * SC, my + size + 14 * SC, 15, '#8A9AB5', 800, 'left', 0.9, 2);

    // step counter pill
    const scTxt = STATE.stepIndex >= 0 ? (('0' + (STATE.stepIndex + 1)).slice(-2) + '/06') : (STATE.mode === 'radial_outro' ? '06/06' : 'AUTO');
    const pw = 116 * SC, ph = 46 * SC, px2 = SAFE_L + 2 * SC, py2 = SAFE_TOP + 6 * SC;
    ctx.save(); ctx.globalAlpha = 0.95;
    ctx.fillStyle = 'rgba(9,17,40,0.82)'; ctx.strokeStyle = ahex(ACCENT, 0.6); ctx.lineWidth = 2 * SC;
    rr(px2, py2, pw, ph, 12 * SC); ctx.fill(); ctx.stroke(); ctx.restore();
    txt(scTxt, px2 + pw / 2, py2 + ph / 2, 22 * SC, ACCENT, 900, 'center', 1, 1);
  }

  function drawPills(lp, mode) {
    if (mode === 'radial_intro') {
      const a = smooth(clamp01((lp - 0.12) / 0.3));
      const c = w2s(HUBX, HUBY);
      const py = c.y + 72 * CAM.zoom + 40 * SC;
      const pw = 420 * CAM.zoom, ph = 62 * CAM.zoom;
      ctx.save(); ctx.globalAlpha = a * 0.96;
      ctx.fillStyle = ahex(ACCENT, 0.16); ctx.strokeStyle = ACCENT; ctx.lineWidth = 2.4 * SC;
      ctx.shadowColor = ahex(ACCENT, 0.5); ctx.shadowBlur = 20 * SC;
      rr(FOCUS_X - pw / 2, py - ph / 2, pw, ph, ph / 2); ctx.fill(); ctx.stroke(); ctx.restore();
      txt('100% AUTOMATED', FOCUS_X, py, 30 * CAM.zoom, '#FFFFFF', 900, 'center', a);
    } else if (mode === 'radial_outro') {
      const a = smooth(clamp01((lp - 0.40) / 0.3));
      // 3-point verdict card centred below hub
      const cw = 640 * CAM.zoom, ch = 176 * CAM.zoom;
      const cx0 = FOCUS_X - cw / 2, cy0 = FOCUS_Y + 40 * SC;
      ctx.save(); ctx.globalAlpha = a * 0.97;
      card(cx0, cy0, cw, ch, ahex(ACCENT, 0.7), 'rgba(8,13,28,0.94)', ACCENT, true);
      VERDICT.slice(0, 3).forEach(function (v, i) {
        const vx = cx0 + 20 * SC + i * ((cw - 40 * SC) / 3);
        const vw = (cw - 40 * SC) / 3 - 14 * SC;
        ctx.save(); ctx.fillStyle = ahex(ACCENT, 0.10);
        ctx.strokeStyle = ahex(ACCENT, 0.45); ctx.lineWidth = 1.6 * SC;
        rr(vx, cy0 + 20 * SC, vw, ch - 40 * SC, 12 * SC); ctx.fill(); ctx.stroke(); ctx.restore();
        txt('0' + (i + 1), vx + 14 * SC, cy0 + 44 * SC, 20 * CAM.zoom, ACCENT, 900, 'left', 1);
        txt(v.title || '', vx + 14 * SC, cy0 + 84 * SC, 21 * CAM.zoom, '#FFFFFF', 900, 'left', 1);
        txt(v.sub || '', vx + 14 * SC, cy0 + 116 * SC, 16 * CAM.zoom, '#8A9AB5', 700, 'left', 0.95);
      });
      ctx.restore();
      // summary pills
      const pills = ['FOR YOUR BUSINESS', (METRICS[0] ? (METRICS[0][0] + ' ' + METRICS[0][1]) : '6 AGENTS') + ' · 24/7'];
      let sx = FOCUS_X - 210 * CAM.zoom;
      pills.forEach(function (p) {
        const pw = (p.length * 12 + 40) * CAM.zoom, ph = 52 * CAM.zoom;
        const py = cy0 + ch + 40 * CAM.zoom;
        ctx.save(); ctx.globalAlpha = a * 0.95;
        ctx.fillStyle = ahex(ACCENT, 0.14); ctx.strokeStyle = ahex(ACCENT, 0.6); ctx.lineWidth = 2 * SC;
        rr(sx, py - ph / 2, pw, ph, ph / 2); ctx.fill(); ctx.stroke(); ctx.restore();
        txt(p, sx + pw / 2, py, 22 * CAM.zoom, '#E8EEF9', 800, 'center', a);
        sx += pw + 16 * SC;
      });
    }
  }

  function drawDistrictLayer(lp, mode) {
    const focus = (CAMRIG[mode] || {}).focus;
    const activeIdx = (typeof focus === 'number') ? focus : -1;
    // ambient
    drawAmbient(lp);
    // hub orchestration links (behind everything)
    drawHubLinks(lp, activeIdx);
    // pipeline flow arrows between consecutive nodes
    drawPipelineFlow(lp, activeIdx);
    drawHub(lp);
    // nodes
    NODES.forEach(function (nd, i) {
      const appear = smooth(clamp01((lp - 0.02 - i * 0.03) / 0.34));
      drawNode(nd, i === activeIdx, appear, lp);
    });
    // active mini-card
    if (activeIdx >= 0 && NODES[activeIdx]) drawMiniCard(NODES[activeIdx], lp);
  }

  let progressLP = 0, progressWP = 0;
  function draw() {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const lp = progressLP, wp = progressWP;
    const m = STATE.mode;
    updateCam(m, lp);
    ctx.save();
    ctx.scale(SC, SC);
    const introA = smooth(clamp01(lp / 0.08));
    const outroA = 1 - smooth(clamp01((lp - 0.92) / 0.08));
    ctx.globalAlpha = Math.min(introA, outroA);
    ctx.translate(CAM.sx, CAM.sy);
    drawDistrictLayer(lp, m);
    drawPills(lp, m);
    ctx.restore();
    // HUD on top of the fade so it stays crisp
    ctx.save();
    ctx.scale(SC, SC);
    drawHUD(lp);
    ctx.restore();
    // top vignette so header text never fights the canvas
    ctx.save();
    const vg = ctx.createLinearGradient(0, 0, 0, SAFE_TOP + 60 * SC);
    vg.addColorStop(0, 'rgba(5,7,13,0.40)'); vg.addColorStop(0.2, 'rgba(5,7,13,0)');
    ctx.fillStyle = vg; ctx.fillRect(0, 0, BASE_W, SAFE_TOP + 60 * SC);
    ctx.restore();
  }

  // ---- word-highlight tracking ----
  const _wds = Array.prototype.slice.call(document.querySelectorAll('#captionText .wd'));
  function setWordHighlight(wp) {
    const n = _wds.length;
    if (!n) return;
    const idx = clamp(Math.floor(wp * n), 0, n - 1);
    for (let i = 0; i < n; i++) {
      if (i === idx && wp > 0.02) _wds[i].classList.add('on');
      else _wds[i].classList.remove('on');
    }
  }

  window.__setStudioProgress = function (lp, wp) {
    progressLP = clamp01(lp);
    progressWP = clamp01(wp !== undefined ? wp : lp);
    setWordHighlight(progressWP);
    document.getElementById('capBar').style.width = (progressWP * 100).toFixed(1) + '%';
    const ctaRow = document.getElementById('ctaRow');
    if (STATE.mode === 'radial_outro') {
      ctaRow.classList.add('on');
      ctaRow.style.opacity = clamp01((progressWP - 0.45) / 0.25).toFixed(3);
    } else {
      ctaRow.classList.remove('on');
    }
    draw();
  };
  window.__setStudioProgress(0.0, 0.0);
</script>
</body>
</html>"""


def render_v12_radial_canvas_scene_frames(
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
    """Renders continuous Studio V12 "Radial Agent & Pipeline Canvas" frames + HUD for a scene."""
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

    html_doc = _build_radial_canvas_html(scene, prev_scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames

    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="lp_wp",
    ):
        return out_dir

    # Graceful headless Pillow fallback (identical contract to other Studio engines)
    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (5, 7, 13))
    draw = ImageDraw.Draw(img)
    draw.text((70, 130), f"{vd.get('headline_white', '')} {vd.get('headline_accent', '')}", fill=(232, 238, 249))
    draw.ellipse([w / 2 - 120, h / 2 - 120, w / 2 + 120, h / 2 + 120], outline=(56, 189, 248), width=4)
    draw.text((w / 2 - 90, h / 2 - 8), "AI Core · Orchestration Engine", fill=(56, 189, 248))
    draw.text((80, 330), "Horizontal Agent Pipeline: 6 numbered snake nodes 01-06", fill=(147, 163, 183))
    draw.rectangle([60, 730, w - 60, 1130], outline=(168, 85, 247), width=3)
    draw.text((80, 760), "Discovery -> Analysis -> Generation -> Editing -> Approval -> Auto-Publish", fill=(199, 213, 234))
    draw.text((80, 1180), "Word-highlighted captions · radar minimap · @badge · 100% automated", fill=(110, 231, 183))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir
