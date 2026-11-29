"""
Studio V11 — Supply-Chain & Cyber Incident World renderer.

A production-grade, 100% additive Studio engine: one continuous 9:16 vertical
cyber-infrastructure world rendered through a single unified camera rig
(x, y, zoom, micro_shake) — zero hard cuts, zero modal popups.

Five interconnected zones live on one dark (#0B1120) canvas:
  1. Employee Workstation & Credential Vault
  2. Enterprise GitHub & Source Code Fortress
  3. Attacker AI-Assisted Automation Node (external, dark-crimson)
  4. SOC Incident Response War Room ("Project Granite" Containment Hub)
  5. Customer Production & Business Data Vault

An incident runs live across the world: a stolen GitHub token is replayed into
the source fortress, an AI-assisted scanner indexes repos, the SOC war room
fires a 3-step containment (revoke -> rotate -> pause), a signed-build gate
blocks tampered code, and a customer-data isolation audit closes the story.

Everything is drawn procedurally via Canvas 2D / vector math — zero external
stock photos, zero watermarks, zero trademarked logos, 100% copyright-safe.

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
# Palette (same dark "Snowflake-inspired" studio palette — kept consistent)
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
    "crimson": "#F43F5E",
    "danger": "#F43F5E",
}

# ---------------------------------------------------------------------------
# 8 scene modes (incident choreography engine)
# ---------------------------------------------------------------------------
_VALID_MODES = {
    "perimeter_overview",
    "token_theft",
    "repo_scan",
    "soc_alert",
    "granite_lock",
    "build_gate",
    "data_audit",
    "devsecops_verdict",
}

# Incident phase per mode (BREACH -> CONTAINMENT -> AUDIT)
_PHASE_BY_MODE = {
    "perimeter_overview": "BREACH",
    "token_theft": "BREACH",
    "repo_scan": "BREACH",
    "soc_alert": "CONTAINMENT",
    "granite_lock": "CONTAINMENT",
    "build_gate": "CONTAINMENT",
    "data_audit": "AUDIT",
    "devsecops_verdict": "AUDIT",
}


def _tone_cyber_motion(tone: str, role: str, scene_tone: Optional[str]) -> Dict[str, float]:
    """Maps Script Tone -> traffic / packet / alarm pulse speed (voice-sync feel)."""
    prof = get_tone_profile(tone, scene_tone=scene_tone, role=role)
    t_key = prof.get("key", "warm_mentor_hi")
    if t_key in ("fireship_octane", "youth_friend_turbo", "cage_match_vs", "myth_buster_contrarian"):
        return {"traffic": 1.22, "packet": 1.42, "alarm": 1.30}
    if t_key in ("war_story_postmortem", "dramatic_performance", "bigtech_reverse_engineer"):
        return {"traffic": 1.04, "packet": 1.08, "alarm": 1.06}
    return {"traffic": 1.0, "packet": 1.0, "alarm": 1.0}


# ---------------------------------------------------------------------------
# World blueprint defaults (5 zones in a 1400x1400 world space)
# ---------------------------------------------------------------------------
_DEF_ZONES: List[Dict[str, Any]] = [
    {"id": "ws", "name": "EMPLOYEE WORKSTATION", "icon": "🖥", "x": 330, "y": 340, "color": "cyan"},
    {"id": "gh", "name": "GITHUB SOURCE FORTRESS", "icon": "🔐", "x": 800, "y": 300, "color": "blue"},
    {"id": "atk", "name": "ATTACKER NODE · EXTERNAL", "icon": "☠", "x": 1130, "y": 620, "color": "rose"},
    {"id": "soc", "name": "SOC WAR ROOM · PROJECT GRANITE", "icon": "🚨", "x": 700, "y": 880, "color": "amber"},
    {"id": "cust", "name": "CUSTOMER DATA VAULT", "icon": "🗄", "x": 330, "y": 1080, "color": "emerald"},
]

# Extra world roads (beyond the canonical route) for a living infra feel
_DEF_EXTRA_ROADS: List[List[str]] = [
    ["ws", "soc"], ["gh", "soc"], ["soc", "atk"], ["cust", "soc"],
]

_DEF_ROUTE = ["ws", "gh", "atk", "soc", "cust"]

_DEF_TOKEN = {
    "label": "GitHub Auth Token",
    "masked": "ghp_****4f2a",
    "scope": "repo:internal-core",
    "state": "compromised",
}

_DEF_REPOS = [
    {"name": "main", "state": "clean", "diff": "+0 / -0"},
    {"name": "release", "state": "scan", "diff": "+12 / -4"},
    {"name": "internal-core", "state": "modified", "diff": "+8 / -9"},
]

_DEF_ALERTS = [
    {"name": "API rate spike 340%", "sev": "high"},
    {"name": "Token replay · off-hours", "sev": "critical"},
    {"name": "Repo write burst", "sev": "high"},
    {"name": "CI queue anomaly", "sev": "med"},
]

_DEF_CONTAINMENT = [
    {"step": "REVOKE stolen GitHub tokens", "detail": "all PAT + SSH keys"},
    {"step": "ROTATE signing keys", "detail": "old → revoked · new → active"},
    {"step": "PAUSE dev/build pipelines", "detail": "CI/CD freeze locks engaged"},
]

_DEF_GATE = {
    "name": "Signed Build Verification",
    "verified": True,
    "detail": "checksum + provenance OK",
    "blocked": "tampered code blocked",
}

_DEF_AUDIT = [
    {"label": "Unauthorized Customer Data Access", "value": "0", "ok": True},
    {"label": "Clean Release Binaries", "value": "100%", "ok": True},
    {"label": "Segmented Cluster Isolation", "value": "4/4", "ok": True},
]

_DEF_VERDICT = [
    {"title": "Short-Lived Tokens", "sub": "OIDC · 15-min TTL"},
    {"title": "Signing-Key Rotation", "sub": "auto-rotate daily"},
    {"title": "Zero-Trust CI/CD", "sub": "signed artefacts only"},
]

_DEF_METRICS = [["0", "BREACHES"], ["100%", "SIGNED"], ["0", "DATA LEAKS"]]

_DEF_KPIS: Dict[str, List[List[str]]] = {
    "perimeter_overview": [["Zones", "5"], ["Phase", "BREACH"], ["World", "live"]],
    "token_theft": [["Token", "ghp_****"], ["Vector", "replay"], ["Risk", "critical"]],
    "repo_scan": [["Repos", "3"], ["Scanner", "AI AST"], ["Diff", "attempt"]],
    "soc_alert": [["Alerts", "4"], ["Spike", "340%"], ["Detect", "off-hrs"]],
    "granite_lock": [["Steps", "3"], ["Action", "contain"], ["Time", "<5m"]],
    "build_gate": [["Gate", "signed"], ["Blocked", "tampered"], ["Pass", "verified"]],
    "data_audit": [["Customer", "0 leak"], ["Binaries", "clean"], ["Clusters", "4/4"]],
    "devsecops_verdict": [["Breaches", "0"], ["Signed", "100%"], ["Leaks", "0"]],
}

# Default camera rig per scene mode (documented reference — the JS rig mirrors it)
_CAMERA_RIG: Dict[str, Dict[str, Any]] = {
    "perimeter_overview": {"focus": None, "z0": 1.02, "z1": 1.12, "pan": True},
    "token_theft": {"focus": "ws", "z0": 0.95, "z1": 2.10},
    "repo_scan": {"focus": "gh", "z0": 2.10, "z1": 2.60},
    "soc_alert": {"focus": "soc", "z0": 2.60, "z1": 2.30, "shake": True},
    "granite_lock": {"focus": "soc", "z0": 2.30, "z1": 2.80},
    "build_gate": {"focus": "gh", "z0": 2.80, "z1": 2.40},
    "data_audit": {"focus": "cust", "z0": 2.40, "z1": 2.20},
    "devsecops_verdict": {"focus": None, "z0": 2.20, "z1": 1.02, "pan": True},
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
# IncidentScenarioCompiler — topic/script keyword -> active zones & phase
# ---------------------------------------------------------------------------
class IncidentScenarioCompiler:
    """Parses a topic/script + scene narration to auto-select the active zones,
    the attacker vector, the containment steps and the incident phase."""

    ZONE_KEYWORDS: Dict[str, tuple] = {
        "ws": ("workstation", "employee", "developer laptop", "credential", "pat", "ssh key",
               "token", "phishing", "endpoint", "desk", "dev machine", "local"),
        "gh": ("github", "git", "repository", "repo", "source code", "branch", "pull request",
               "commit", "signing key", "supply chain", "artefact", "artifact", "ci/cd", "pipeline build"),
        "atk": ("attacker", "hacker", "threat", "malware", "exploit", "breach", "unauthorized",
                "dark", "bot", "scanner", "exfiltration", "replay", "abuse"),
        "soc": ("soc", "incident", "response", "containment", "alert", "telemetry", "detection",
                "siem", "war room", "granite", "revoke", "rotate", "freeze", "forensics"),
        "cust": ("customer", "production", "data vault", "pii", "database", "release", "binary",
                 "checksum", "isolation", "tenant", "business data"),
    }

    VECTOR_KEYWORDS: Dict[str, tuple] = {
        "token_replay": ("token", "pat", "credential", "replay", "session", "oauth", "ghp_"),
        "ai_scan": ("ai scanner", "automation", "ast", "code scan", "search bot", "mutate", "copilot"),
        "supply_chain": ("supply chain", "dependenc", "package", "npm", "artefact", "binary", "build"),
    }

    def __init__(self, topic: str, narration: str = ""):
        self.topic = str(topic or "")
        self.narration = str(narration or "")

    def active_zones(self) -> List[str]:
        low = f" {self.topic.lower()} {self.narration.lower()} "
        picked = [z["id"] for z in _DEF_ZONES if any(k in low for k in self.ZONE_KEYWORDS.get(z["id"], ()))]
        # the attacker present in the world is implied by an incident topic
        if any(k in low for k in self.ZONE_KEYWORDS["atk"]) and "atk" not in picked:
            picked.append("atk")
        if len(picked) < 3:
            picked = list(_DEF_ROUTE)
        order = [z["id"] for z in _DEF_ZONES]
        return [z for z in order if z in picked]

    def vector(self) -> str:
        low = f" {self.topic.lower()} {self.narration.lower()} "
        for v, kws in self.VECTOR_KEYWORDS.items():
            if any(k in low for k in kws):
                return v
        return "token_replay"

    def compile(self) -> Dict[str, Any]:
        active = self.active_zones()
        route = [z for z in _DEF_ROUTE if z in active] or list(active)
        return {"active": active, "route": route, "vector": self.vector()}


# ---------------------------------------------------------------------------
# Modular engine pieces (thin, documented containers used by the pipeline)
# ---------------------------------------------------------------------------
class CameraRigV11:
    """Unified camera rig (x, y, zoom, micro_shake) — one continuous world, no cuts."""

    MODE_CAM = _CAMERA_RIG

    @staticmethod
    def for_mode(mode: str) -> Dict[str, Any]:
        return dict(_CAMERA_RIG.get(mode, _CAMERA_RIG["perimeter_overview"]))


class InPlaceConsoleOverlayV11:
    """In-place SOC console overlay (no modal popups) — the 3 containment defenses."""

    STEPS = ("REVOKE stolen GitHub tokens", "ROTATE signing keys", "PAUSE dev/build pipelines")

    @staticmethod
    def default_steps() -> List[Dict[str, str]]:
        return [dict(s) for s in _DEF_CONTAINMENT]


class CyberWorldRendererV11:
    """5-zone cyber world renderer facade (delegates to the module HTML builder)."""

    ZONES = tuple(z["id"] for z in _DEF_ZONES)
    MODES = tuple(sorted(_VALID_MODES))

    def build_html(self, scene: Dict[str, Any], prev_scene: Optional[Dict[str, Any]],
                   width: int, height: int, tone: str = "auto_2026_director") -> str:
        return _build_cyber_world_html(scene, prev_scene, width, height, tone=tone)


class FrameAndVideoPipelineHook:
    """Hook exposing the Studio frame-render contract for the app/animator pipeline."""

    @staticmethod
    def render(scene: Dict[str, Any], scene_idx: int, **kwargs: Any) -> Path:
        return render_v11_security_supplychain_scene_frames(scene, scene_idx, **kwargs)


# ---------------------------------------------------------------------------
# HTML assembly
# ---------------------------------------------------------------------------
def _build_cyber_world_html(
    scene: Dict[str, Any],
    prev_scene: Optional[Dict[str, Any]],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    mode = str(vd.get("scene_mode") or "perimeter_overview").strip()
    if mode not in _VALID_MODES:
        mode = "perimeter_overview"

    accent_hex = _ACCENT_HEX.get(str(vd.get("accent_color") or "cyan"), "#38BDF8")
    motion = _tone_cyber_motion(tone, str(scene.get("role") or ""), scene.get("scene_tone"))
    sc = min(width, height) / 1080.0

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )

    # ---- blueprint compilation (explicit vd wins, else keyword compile) -----
    comp = IncidentScenarioCompiler(
        str(vd.get("topic") or scene.get("narration") or ""),
        str(scene.get("narration") or ""),
    ).compile()
    zones_raw = vd.get("zones")
    explicit_active = _str_list(vd.get("active_zones"), [])
    explicit_route = _str_list(vd.get("route"), [])

    zones: List[Dict[str, Any]] = []
    for z in _DEF_ZONES:
        zz = dict(z)
        if isinstance(zones_raw, list) and zones_raw:
            for ov in zones_raw:
                if isinstance(ov, dict) and ov.get("id") == z["id"]:
                    zz.update({k: v for k, v in ov.items() if k in ("name", "icon", "x", "y", "color")})
        active_list = explicit_active or comp["active"]
        zz["active"] = z["id"] in active_list
        zones.append(zz)

    route = explicit_route or comp["route"]
    roads: List[List[str]] = []
    for i in range(len(route) - 1):
        roads.append([route[i], route[i + 1]])
    for e in _DEF_EXTRA_ROADS:
        if e not in roads and e[::-1] not in roads:
            roads.append(e)

    phase = str(vd.get("phase") or _PHASE_BY_MODE.get(mode, "BREACH")).strip().upper()
    token = _merge_dict(_DEF_TOKEN, vd.get("token"))
    repos = _as_list(vd.get("repos"), _DEF_REPOS)
    alerts = _as_list(vd.get("alerts"), _DEF_ALERTS)
    containment = _as_list(vd.get("containment"), _DEF_CONTAINMENT)
    gate = _merge_dict(_DEF_GATE, vd.get("gate"))
    audit = _as_list(vd.get("audit"), _DEF_AUDIT)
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
        else [list(k) for k in _DEF_KPIS.get(mode, [["Zones", "5"], ["Phase", phase], ["World", "live"]])]
    )

    cta = dict(vd.get("cta") or {})

    state_json = json.dumps(
        {
            "mode": mode,
            "phase": phase,
            "accent": accent_hex,
            "motion": motion,
            "zones": zones,
            "roads": roads,
            "route": route,
            "token": token,
            "repos": repos,
            "alerts": alerts,
            "containment": containment,
            "gate": gate,
            "audit": audit,
            "verdict": verdict,
            "metrics": metrics,
            "seed": abs(hash(str(scene.get("narration", "")) + mode)) % 9973,
        },
        ensure_ascii=False,
    )

    zone_pill = html.escape(str(vd.get("hud_pill") or f"INCIDENT · {phase}"))
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))
    question = html.escape(str(vd.get("question") or ""))
    caption = html.escape(str(vd.get("caption") or scene.get("narration") or ""))

    option_a = html.escape(str(cta.get("option_a") or "✅ Zero-Trust"))
    option_b = html.escape(str(cta.get("option_b") or "❌ Breached"))
    footer_note = html.escape(str(cta.get("footer_note") or "Save this before your next build!"))
    cta_label_a = html.escape(str(cta.get("label_a") or "SECURED"))
    cta_label_b = html.escape(str(cta.get("label_b") or "EXPOSED"))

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
    padding: calc(32px * var(--sc)) calc(48px * var(--sc)) calc(20px * var(--sc));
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
      <div class="telemetry"><span class="live"></span><span id="tel">SOC · LIVE</span></div>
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
    crimson: { top: '#3A0F1C', left: '#2A0A14', right: '#220810', line: '#F43F5E', glow: 'rgba(244,63,94,0.60)' },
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

  // ---- base geometry ----
  const BASE_W = W / SC, BASE_H = H / SC;
  const SAFE_L = BASE_W * 0.055, SAFE_R = BASE_W * 0.880;
  const FOCUS_X = (SAFE_L + SAFE_R) / 2;
  const ISO_HZ = 0.62;
  const K = 1.16;

  // ---- adaptive vertical bands ----
  // The real HTML HUD (top) and caption/CTA band (bottom) are measured at runtime
  // so canvas content NEVER collides with them. A dedicated top "strip" then holds
  // the mode banner + phase tracker + threat radar in non-overlapping rows.
  const CHIP_H = 58 * SC;          // mode banner height
  const ROW_GAP = 14 * SC;         // gap between banner row and the phase/radar row
  const RADAR = 118 * SC;          // threat-radar size
  const RADAR_LABEL = 20 * SC;     // space under the radar for its label
  let SAFE_TOP = BASE_H * 0.130;   // recomputed in recomputeLayout()
  let SAFE_BOT = BASE_H * 0.820;   // recomputed in recomputeLayout()
  let STRIP_TOP = SAFE_TOP;        // top of the reserved strip
  let ROW_TOP = SAFE_TOP;          // top of the phase-tracker / radar row
  let CONTENT_TOP = SAFE_TOP;      // where world consoles may start
  let CONTENT_H = 1;               // usable height for consoles
  let FOCUS_Y = (SAFE_TOP + SAFE_BOT) / 2;

  function recomputeLayout() {
    const hudEl = document.querySelector('.hud');
    const botEl = document.querySelector('.safe-bottom');
    const ctaEl = document.getElementById('ctaRow');
    const hudH = hudEl ? hudEl.getBoundingClientRect().height / SC : BASE_H * 0.16;
    let botH = BASE_H * 0.16;
    if (botEl) {
      const wasOn = ctaEl ? ctaEl.classList.contains('on') : false;
      if (ctaEl) ctaEl.classList.add('on');            // measure worst case (CTA visible)
      botH = botEl.getBoundingClientRect().height / SC;
      if (ctaEl && !wasOn) ctaEl.classList.remove('on');
    }
    SAFE_TOP = hudH + 14 * SC;
    SAFE_BOT = BASE_H - botH - 10 * SC;
    STRIP_TOP = SAFE_TOP;
    ROW_TOP = STRIP_TOP + CHIP_H + ROW_GAP;
    CONTENT_TOP = ROW_TOP + RADAR + RADAR_LABEL + 10 * SC;
    CONTENT_H = Math.max(120 * SC, SAFE_BOT - CONTENT_TOP);
    FOCUS_Y = (CONTENT_TOP + SAFE_BOT) / 2;
  }
  recomputeLayout();

  // ---- zones + roads from state ----
  const ZONES = STATE.zones || [];
  const Z_BY_ID = {};
  ZONES.forEach(function (z) { Z_BY_ID[z.id] = z; });
  const WORLD_CX = 700, WORLD_CY = 700;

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

  // Camera rig (x, y, zoom, micro_shake)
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
    const p1 = proj(wx - f, wy - f, bz), p2 = proj(wx + f, wy - f, bz);
    const p3 = proj(wx + f, wy + f, bz), p4 = proj(wx - f, wy + f, bz);
    const tz = bz + hgt;
    const t1 = proj(wx - f, wy - f, tz), t2 = proj(wx + f, wy - f, tz);
    const t3 = proj(wx + f, wy + f, tz), t4 = proj(wx - f, wy + f, tz);
    ctx.save();
    ctx.globalAlpha = (alpha === undefined ? 1 : alpha) * 0.28;
    ctx.fillStyle = 'rgba(0,0,0,0.55)';
    ctx.beginPath();
    ctx.moveTo(p1.x, p1.y + 4 * SC); ctx.lineTo(p2.x + 5 * SC, p2.y + 4 * SC);
    ctx.lineTo(p3.x, p3.y + 4 * SC); ctx.lineTo(p4.x - 5 * SC, p4.y + 4 * SC);
    ctx.closePath(); ctx.fill();
    ctx.restore();
    poly([p4, p3, t3, t4], c.left, ahex(c.line, 0.55), alpha);
    poly([p2, p3, t3, t2], c.right, ahex(c.line, 0.55), alpha);
    poly([t1, t2, t3, t4], c.top, c.line, alpha, glow ? c.glow : null);
  }
  function isoFloor(wx, wy, f, col, alpha, lineCol) {
    const a = proj(wx - f, wy - f, 0), b = proj(wx + f, wy - f, 0);
    const c2 = proj(wx + f, wy + f, 0), d = proj(wx - f, wy + f, 0);
    poly([a, b, c2, d], ahex(C(col).line, 0.06), lineCol || ahex(C(col).line, 0.45), alpha, null);
  }
  function _fontCss(size, weight) {
    return (weight || 700) + ' ' + Math.round(size * SC) + 'px "Segoe UI","Noto Sans Devanagari","Apple Color Emoji",system-ui,sans-serif';
  }
  function measureTxt(s, size, weight) {
    ctx.save();
    ctx.font = _fontCss(size, weight);
    const w = ctx.measureText(String(s)).width / SC;
    ctx.restore();
    return w;
  }
  function txt(s, x, y, size, color, weight, align, alpha, ls, maxW) {
    const str = String(s);
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.fillStyle = color || '#E8EEF9';
    ctx.textAlign = align || 'center';
    ctx.textBaseline = 'middle';
    ctx.font = _fontCss(size, weight);
    if (ls && ('letterSpacing' in ctx)) ctx.letterSpacing = (ls * SC) + 'px';
    if (maxW && maxW > 0 && ctx.measureText(str).width > maxW * SC) {
      const words = str.split(/\s+/);
      const lines = [];
      let cur = '';
      words.forEach(function (wd) {
        const test = cur ? cur + ' ' + wd : wd;
        if (!cur || ctx.measureText(test).width <= maxW * SC) { cur = test; }
        else { lines.push(cur); cur = wd; }
      });
      if (cur) lines.push(cur);
      const lh = size * 1.24 * SC;
      const y0 = y - ((lines.length - 1) * lh) / 2;
      lines.forEach(function (ln, i) { ctx.fillText(ln, x, y0 + i * lh); });
    } else {
      ctx.fillText(str, x, y);
    }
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
  function shieldShape(x, y, s, col, alpha) {
    const c = C(col);
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.strokeStyle = c.line; ctx.fillStyle = ahex(c.line, 0.16); ctx.lineWidth = 3 * SC;
    ctx.beginPath();
    ctx.moveTo(x, y - s);
    ctx.lineTo(x + s * 0.86, y - s * 0.52);
    ctx.lineTo(x + s * 0.86, y + s * 0.20);
    ctx.lineTo(x, y + s);
    ctx.lineTo(x - s * 0.86, y + s * 0.20);
    ctx.lineTo(x - s * 0.86, y - s * 0.52);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.restore();
  }
  function keycard(x, y, w, h, label, sub, col, alpha, glow) {
    const c = C(col);
    ctx.save();
    ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    if (glow) { ctx.shadowColor = c.line; ctx.shadowBlur = 22 * SC; }
    ctx.fillStyle = 'rgba(7,12,24,0.92)'; ctx.strokeStyle = c.line; ctx.lineWidth = 2.4 * SC;
    rr(x, y, w, h, 12 * SC); ctx.fill(); ctx.stroke();
    ctx.restore();
    ctx.save(); ctx.globalAlpha = (alpha === undefined ? 1 : alpha) * 0.9;
    ctx.fillStyle = c.line;
    rr(x + 14 * SC, y + h / 2 - 14 * SC, 26 * SC, 28 * SC, 6 * SC); ctx.fill();
    ctx.restore();
    txt(label, x + 52 * SC, y + h / 2 - 11 * SC, 22, '#EAF1FB', 800, 'left', alpha);
    txt(sub, x + 52 * SC, y + h / 2 + 14 * SC, 18, c.line, 700, 'left', alpha);
  }

  // ---- ambient world life (packets + probes) ----
  const ARAND = rng(STATE.seed || 21);
  const ROADS = STATE.roads || [];
  const PROBES = [];
  for (let i = 0; i < 14; i++) {
    PROBES.push({
      road: i % Math.max(1, ROADS.length),
      t: ARAND(), spd: 0.05 + ARAND() * 0.08,
      col: ['cyan', 'amber', 'emerald', 'blue'][Math.floor(ARAND() * 4)],
    });
  }
  const PACKETS = [];
  const ROUTE = STATE.route || [];
  for (let i = 0; i < Math.max(4, ROUTE.length); i++) {
    PACKETS.push({ seg: i % Math.max(1, ROUTE.length - 1), t: ARAND(), spd: 0.16 + ARAND() * 0.16 });
  }
  function zonePt(id) { const z = Z_BY_ID[id]; return z ? { x: z.x, y: z.y } : { x: WORLD_CX, y: WORLD_CY }; }

  function drawRoads(lp, dim) {
    const m = STATE.motion || { packet: 1 };
    ROADS.forEach(function (e) {
      const idA = e[0], idB = e[1];
      if (!Z_BY_ID[idA] || !Z_BY_ID[idB]) return;
      const a = zonePt(idA), b = zonePt(idB);
      const pa = isoPt(a.x, a.y), pb = isoPt(b.x, b.y);
      const toAtk = (idA === 'atk' || idB === 'atk');
      ctx.save();
      ctx.globalAlpha = (dim ? 0.30 : 1) * 0.9;
      ctx.strokeStyle = toAtk ? 'rgba(244,63,94,0.32)' : 'rgba(148,163,184,0.26)';
      ctx.lineWidth = 9 * SC * clamp(CAM.zoom, 0.6, 1.6);
      ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(pa.x, pa.y); ctx.lineTo(pb.x, pb.y); ctx.stroke();
      ctx.strokeStyle = toAtk ? 'rgba(244,63,94,0.42)' : 'rgba(56,189,248,0.20)';
      ctx.lineWidth = 3 * SC * clamp(CAM.zoom, 0.6, 1.6);
      ctx.setLineDash([14 * SC, 12 * SC]);
      ctx.lineDashOffset = -(lp * 60 * m.packet);
      ctx.beginPath(); ctx.moveTo(pa.x, pa.y); ctx.lineTo(pb.x, pb.y); ctx.stroke();
      ctx.restore();
    });
  }
  function drawProbes(lp, dim) {
    const m = STATE.motion || { traffic: 1 };
    PROBES.forEach(function (v) {
      if (!ROADS.length) return;
      const e = ROADS[v.road % ROADS.length];
      if (!e || !Z_BY_ID[e[0]] || !Z_BY_ID[e[1]]) return;
      const a = zonePt(e[0]), b = zonePt(e[1]);
      const t = (v.t + lp * v.spd * m.traffic * 6) % 1;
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
      if (!Z_BY_ID[iA] || !Z_BY_ID[iB]) return;
      const a = zonePt(iA), b = zonePt(iB);
      const t = (pk.t + lp * pk.spd * m.packet * 2) % 1;
      const wx = lerp(a.x, b.x, t), wy = lerp(a.y, b.y, t);
      const p = isoPt(wx, wy);
      const bad = (iA === 'atk' || iB === 'atk');
      const col = bad ? C('rose').line : STATE.accent;
      glowDot(p.x, p.y - 6 * SC, 6 * SC, highlightRoute ? '#FFFFFF' : col, (dim ? 0.5 : 0.95) * (0.55 + 0.45 * pulse(lp * 5 + pk.seg)));
    });
  }
  function drawThreatPing(lp) {
    const d = Z_BY_ID['atk'];
    if (!d) return;
    const p = isoPt(d.x, d.y);
    const m = STATE.motion || { alarm: 1 };
    for (let r = 0; r < 3; r++) {
      const t = ((lp * 1.3 * m.alarm) + r * 0.33) % 1;
      const rad = (30 + t * 220) * SC * clamp(CAM.zoom, 0.6, 1.8);
      ctx.save();
      ctx.globalAlpha = (1 - t) * 0.5;
      ctx.strokeStyle = C('rose').line; ctx.lineWidth = 3 * SC;
      ctx.beginPath(); ctx.arc(p.x, p.y, rad, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }
    glowDot(p.x, p.y - 10 * SC, (8 + 4 * pulse(lp * 4)) * SC, C('rose').line, 0.9);
  }
  function drawWorld(lp, opts) {
    opts = opts || {};
    const dimA = opts.dim ? 0.34 : 1;
    drawRoads(lp, opts.dim);
    const order = ZONES.slice().sort(function (a, b) { return (a.x + a.y) - (b.x + b.y); });
    order.forEach(function (d) {
      const act = d.active !== false;
      const a = (act ? dimA : dimA * 0.7);
      const c = C(d.color);
      isoFloor(d.x, d.y, 150, d.color, a, ahex(c.line, act ? 0.55 : 0.22));
    });
    order.forEach(function (d) { drawZone(d, lp, opts); });
    drawPackets(lp, true, opts.dim);
    drawProbes(lp, opts.dim);
    if (STATE.phase !== 'AUDIT') drawThreatPing(lp * (opts.dim ? 0.6 : 1));
  }

  function drawZone(d, lp, opts) {
    const act = d.active !== false;
    const a = (act ? (opts.dim ? 0.34 : 1) : (opts.dim ? 0.24 : 0.72));
    const c = C(d.color);
    const isFocus = opts.focus && opts.focus === d.id;
    const external = (d.id === 'atk');
    isoBox(d.x, d.y, 150, 22, 0, d.color, a, isFocus || act);
    if (external) {
      ctx.save(); ctx.globalAlpha = a * 0.6; ctx.setLineDash([10 * SC, 9 * SC]);
      ctx.strokeStyle = ahex(C('rose').line, 0.7); ctx.lineWidth = 2 * SC;
      const pr = proj(d.x, d.y, 0);
      ctx.beginPath(); ctx.arc(pr.x, pr.y, 180 * SC * clamp(CAM.zoom, 0.6, 1.6) * 0.9, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }
    const bl = [
      [0, 0, 54, external ? 170 : 200], [-66, -50, 40, 148], [62, -46, 44, 164],
      [-58, 56, 42, 130], [64, 58, 38, 148],
    ];
    const cutaway = isFocus && opts.cutaway;
    bl.forEach(function (b, bi) {
      let hgt = b[3];
      if (cutaway && bi === 0) hgt = 14;
      isoBox(d.x + b[0], d.y + b[1], b[2], hgt, 22, d.color, a * (cutaway && bi === 0 ? 0.9 : 1), false);
      const p = proj(d.x + b[0], d.y + b[1], 22 + hgt);
      ctx.save();
      ctx.globalAlpha = a * (0.5 + 0.5 * pulse(lp * 3 + bi));
      ctx.fillStyle = (bi % 2 === 0) ? c.line : ahex(c.line, 0.5);
      ctx.fillRect(p.x - 5 * SC, p.y - 3 * SC, 10 * SC, 6 * SC);
      ctx.restore();
    });
    if (cutaway && isFocus) drawInterior(d, lp, a);
    const lp2 = isoPt(d.x, d.y);
    const labY = lp2.y + 74 * SC;
    // Fade the zone label out as it slides toward the frame edge so no text is clipped.
    const halfW = 150 * SC;
    const edgeRoom = Math.min(lp2.x - halfW, BASE_W - (lp2.x + halfW));
    const labFade = clamp01((edgeRoom - 6 * SC) / (100 * SC));
    if (labFade > 0.02) {
      chip(lp2.x - halfW, labY, 300 * SC, 56 * SC,
        (d.icon || '') + ' ' + (d.name || d.id),
        act ? c.line : 'rgba(148,163,184,0.35)',
        act ? c.line : '#94A3B8', a * (isFocus ? 1 : 0.9) * labFade, isFocus);
    }
  }

  function drawInterior(d, lp, a) {
    const base = proj(d.x, d.y, 22);
    ctx.save();
    ctx.globalAlpha = a;
    const g = ctx.createRadialGradient(base.x, base.y, 8 * SC, base.x, base.y, 150 * SC);
    g.addColorStop(0, ahex(C(d.color).line, 0.22));
    g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(base.x, base.y, 150 * SC, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
    if (d.id === 'ws') {
      // dual-monitor workstation + keycards
      const p = proj(d.x, d.y, 22);
      isoBox(d.x, d.y - 20, 40, 18, 22, 'slate', a, false);
      [-30, 30].forEach(function (o, i) {
        ctx.save(); ctx.globalAlpha = a;
        ctx.fillStyle = ahex(C('cyan').line, 0.85);
        ctx.shadowColor = C('cyan').line; ctx.shadowBlur = 9 * SC;
        ctx.fillRect(p.x + o * SC - 30 * SC, p.y - 54 * SC, 58 * SC, 30 * SC);
        ctx.restore();
      });
      glowDot(p.x, p.y - 6 * SC + Math.sin(lp * 3) * 2 * SC, 6 * SC, C('amber').line, a);
      keycard(p.x + 70 * SC, p.y + 20 * SC, 250 * SC, 62 * SC, STATE.token.masked || 'ghp_****',
        (STATE.token.state || 'compromised'), (STATE.token.state === 'revoked') ? 'emerald' : 'rose', a, true);
    } else if (d.id === 'gh') {
      const p = proj(d.x, d.y, 22);
      // Fade the interior overlays before they reach the right frame edge.
      const ia = clamp01((BASE_W - (p.x + 250 * SC)) / (120 * SC));
      if (ia > 0.02) {
        (STATE.repos || []).forEach(function (r, i) {
          const col = r.state === 'clean' ? 'emerald' : (r.state === 'modified' ? 'rose' : 'amber');
          const ry = p.y - 60 * SC + i * 52 * SC;
          chip(p.x - 220 * SC, ry, 300 * SC, 44 * SC, '⎇ ' + (r.name || ''), C(col).line, C(col).line, a * ia, r.state === 'modified');
          txt(r.diff || '', p.x + 140 * SC, ry + 22 * SC, 20, C(col).line, 800, 'left', a * ia);
        });
        shieldShape(p.x + 210 * SC, p.y + 20 * SC, 40 * SC, 'blue', a * ia);
        txt('SIGN', p.x + 210 * SC, p.y + 22 * SC, 17, C('blue').line, 900, 'center', a * ia);
      }
    } else if (d.id === 'soc') {
      const p = proj(d.x, d.y, 22);
      card(p.x - 260 * SC, p.y - 120 * SC, 520 * SC, 90 * SC, C('amber').line, 'rgba(7,12,24,0.9)', a, false, C('amber').glow, 14);
      (STATE.alerts || []).slice(0, 2).forEach(function (al, i) {
        glowDot(p.x - 230 * SC, p.y - 96 * SC + i * 30 * SC, 6 * SC, C(al.sev === 'critical' || al.sev === 'high' ? 'rose' : 'amber').line, a * (0.5 + 0.5 * pulse(lp * 5 + i)));
        txt(al.name || '', p.x - 206 * SC, p.y - 96 * SC + i * 30 * SC, 19, '#EAF1FB', 700, 'left', a);
      });
    } else if (d.id === 'cust') {
      const p = proj(d.x, d.y, 22);
      for (let i = 0; i < 4; i++) {
        isoBox(d.x - 84 + i * 56, d.y + 10, 20, 70, 22, 'emerald', a * (0.6 + 0.4 * pulse(lp * 2 + i)), true);
      }
      txt('segmented clusters', p.x, p.y + 90 * SC, 18, C('emerald').line, 700, 'center', a);
    } else if (d.id === 'atk') {
      const p = proj(d.x, d.y, 22);
      card(p.x - 170 * SC, p.y - 70 * SC, 340 * SC, 74 * SC, C('rose').line, 'rgba(37,8,16,0.92)', a, true, C('rose').glow, 12);
      txt('> token replay  ghp_****', p.x - 150 * SC, p.y - 44 * SC, 20, C('rose').line, 700, 'left', a);
      txt('> ai scan  repos/*', p.x - 150 * SC, p.y - 16 * SC, 20, C('orange').line, 700, 'left', a);
    }
  }

  // ---------------------------------------------------------------- MODES
  const MODE_CAM = {
    perimeter_overview: { focus: null, z0: 1.02, z1: 1.12, pan: true },
    token_theft:        { focus: 'ws', z0: 0.95, z1: 2.10 },
    repo_scan:          { focus: 'gh', z0: 2.10, z1: 2.60 },
    soc_alert:          { focus: 'soc', z0: 2.60, z1: 2.30, shake: true },
    granite_lock:       { focus: 'soc', z0: 2.30, z1: 2.80 },
    build_gate:         { focus: 'gh', z0: 2.80, z1: 2.40 },
    data_audit:         { focus: 'cust', z0: 2.40, z1: 2.20 },
    devsecops_verdict:  { focus: null, z0: 2.20, z1: 1.02, pan: true },
  };
  function focusPoint(mode) {
    const cfg = MODE_CAM[mode] || MODE_CAM.perimeter_overview;
    if (cfg.focus && Z_BY_ID[cfg.focus]) return zonePt(cfg.focus);
    return { x: WORLD_CX, y: WORLD_CY };
  }
  function updateCam(mode, lp) {
    const cfg = MODE_CAM[mode] || MODE_CAM.perimeter_overview;
    const fp = focusPoint(mode);
    let tx = fp.x, ty = fp.y;
    if (cfg.pan) {
      const route = ROUTE.length ? ROUTE : ZONES.map(function (d) { return d.id; });
      const seg = route.length > 1 ? lp * (route.length - 1) : 0;
      const i0 = Math.floor(seg), i1 = Math.min(route.length - 1, i0 + 1);
      const fr = seg - i0;
      const a = zonePt(route[i0]), b = zonePt(route[i1]);
      tx = lerp(a.x, b.x, fr); ty = lerp(a.y, b.y, fr);
    }
    const e = easeInOutCubic(lp);
    CAM.x = lerp(CAM.x, tx, 0.14 + 0.10 * (1 - e));
    CAM.y = lerp(CAM.y, ty, 0.14 + 0.10 * (1 - e));
    CAM.zoom = lerp(cfg.z0, cfg.z1, e);
    if (cfg.shake || mode === 'granite_lock') {
      const sh = clamp01((lp - 0.10) / 0.16) * (1 - clamp01((lp - 0.74) / 0.22)) * 7 * SC;
      CAM.sx = Math.sin(lp * 44) * sh;
      CAM.sy = Math.cos(lp * 41) * sh;
    } else {
      CAM.sx *= 0.8; CAM.sy *= 0.8;
    }
  }

  const PRAND = rng(STATE.seed || 13);
  const PARTICLES = [];
  for (let i = 0; i < 40; i++) {
    // store normalised Y so particles always stay inside the measured content band
    PARTICLES.push({ x: PRAND() * BASE_W, fy: PRAND(), r: 1 + PRAND() * 2.2, s: 0.3 + PRAND() * 0.9, o: 0.12 + PRAND() * 0.4, ph: PRAND() });
  }
  function drawFX(lp) {
    const m = STATE.motion || { packet: 1 };
    const bandTop = CONTENT_TOP, bandH = Math.max(1, SAFE_BOT - CONTENT_TOP);
    for (let i = 0; i < PARTICLES.length; i++) {
      const p = PARTICLES[i];
      const y = bandTop + (((p.fy * bandH) + lp * 34 * p.s) % bandH);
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
    ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, bandTop - 40, BASE_W, bandH + 80); ctx.restore();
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
      const d = Z_BY_ID[id]; if (!d) return;
      const p = proj(d.x, d.y, 30);
      if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y);
    });
    ctx.stroke(); ctx.restore();
  }

  function CXm() { return (SAFE_L + SAFE_R) / 2; }
  function CWm() { return SAFE_R - SAFE_L; }

  // ============ MODE: perimeter_overview ============
  function modePerimeterOverview(lp, wp) {
    drawWorld(lp, { dim: false });
    drawRouteGlow(lp);
    txt('aerial pan · green commits ws→gh · crimson threat pulse at attacker node',
      CXm(), SAFE_BOT - 34 * SC, 22, '#8A9AB5', 700, 'center', clamp01((lp - 0.6) / 0.3), 0, CWm());
  }

  // ============ MODE: token_theft ============
  function modeTokenTheft(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'ws', cutaway: lp > 0.42 });
    const d = Z_BY_ID['ws'] || ZONES[0];
    if (d) {
      const p = proj(d.x, d.y, 22);
      const z = clamp(CAM.zoom, 0.6, 2.7);
      const rv = clamp01((lp - 0.10) / 0.35);
      keycard(p.x - 210 * SC * z, p.y - 30 * SC * z, 400 * SC * z, 84 * SC * z,
        STATE.token.label || 'GitHub Auth Token', (STATE.token.masked || 'ghp_****') + ' · ' + (STATE.token.scope || ''),
        'rose', rv, true);
      // amber -> crimson compromised glow
      const g = C('rose').line;
      ctx.save(); ctx.globalAlpha = rv * (0.35 + 0.45 * pulse(lp * 5));
      ctx.strokeStyle = g; ctx.lineWidth = 3 * SC; ctx.shadowColor = g; ctx.shadowBlur = 26 * SC;
      rr(p.x - 214 * SC * z, p.y - 34 * SC * z, 408 * SC * z, 92 * SC * z, 14 * SC); ctx.stroke();
      ctx.restore();
    }
    // exfiltration arrow from ws -> atk
    const a = zonePt('ws'), b = zonePt('atk');
    const pa = isoPt(a.x, a.y), pb = isoPt(b.x, b.y);
    const ea = clamp01((lp - 0.45) / 0.35);
    arrowSeg(pa.x, pa.y - 40 * SC, pb.x, pb.y - 40 * SC, C('rose').line, 4, ea, true, 16);
    if (ea > 0.1) {
      const t = clamp01(((lp - 0.5) * 2) % 1);
      glowDot(lerp(pa.x, pb.x, t), lerp(pa.y, pb.y, t) - 40 * SC, 9 * SC, C('rose').line, ea);
      txt('EXFILTRATION', (pa.x + pb.x) / 2, (pa.y + pb.y) / 2 - 64 * SC, 22, C('rose').line, 900, 'center', ea, 1);
    }
  }

  // ============ MODE: repo_scan ============
  function modeRepoScan(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'gh', cutaway: true });
    const w = CWm() * 0.92, x = CXm() - w / 2, y = CONTENT_TOP, h = CONTENT_H * 0.80;
    const rv = clamp01((lp - 0.04) / 0.28);
    card(x, y, w, h, C('orange').line, 'rgba(7,12,24,0.94)', rv, true, C('orange').glow, 20);
    txt('🛰 AI-ASSISTED SCANNER · repo indexer', x + 30 * SC, y + 34 * SC, 24, C('orange').line, 900, 'left', rv, 1);
    // scanner beam sweeping the repo list
    const beamY = y + 84 * SC + ((lp * 1.3) % 1) * Math.max(20 * SC, h - 130 * SC);
    ctx.save(); ctx.globalAlpha = rv * 0.5;
    const bg = ctx.createLinearGradient(x, beamY - 20 * SC, x, beamY + 20 * SC);
    bg.addColorStop(0, 'rgba(251,146,60,0)'); bg.addColorStop(0.5, ahex(C('orange').line, 0.4)); bg.addColorStop(1, 'rgba(251,146,60,0)');
    ctx.fillStyle = bg; ctx.fillRect(x + 10 * SC, beamY - 20 * SC, w - 20 * SC, 40 * SC);
    ctx.restore();
    const repos = STATE.repos || [];
    const rowH = Math.min(62 * SC, Math.max(44 * SC, (h - 120 * SC) / Math.max(1, repos.length)));
    repos.forEach(function (r, i) {
      const a = clamp01((lp - (0.16 + i * 0.14)) / 0.24);
      const ry = y + 100 * SC + i * rowH;
      const col = r.state === 'clean' ? 'emerald' : (r.state === 'modified' ? 'rose' : 'amber');
      chip(x + 30 * SC, ry, 360 * SC, 46 * SC, '⎇ ' + (r.name || ''), C(col).line, C(col).line, a, r.state === 'modified');
      txt('clone ✓   diff ' + (r.diff || ''), x + 420 * SC, ry + 23 * SC, 21, C(col).line, 700, 'left', a);
      if (r.state === 'modified') txt('⚠ unauthorized modification attempt', x + 420 * SC, ry + 50 * SC, 18, C('rose').line, 800, 'left', a * (0.6 + 0.4 * pulse(lp * 6)));
    });
  }

  // ============ MODE: soc_alert ============
  function modeSocAlert(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'soc' });
    const w = CWm() * 0.92, x = CXm() - w / 2, y = CONTENT_TOP, h = CONTENT_H * 0.84;
    const rv = clamp01((lp - 0.03) / 0.26);
    card(x, y, w, h, C('rose').line, 'rgba(37,8,16,0.94)', rv, true, C('rose').glow, 20);
    txt('🚨 SOC TELEMETRY · ANOMALY DETECTED', x + 30 * SC, y + 36 * SC, 26, C('rose').line, 900, 'left', rv, 1);
    const alerts = STATE.alerts || [];
    const rowH = Math.min(62 * SC, Math.max(46 * SC, (h - 120 * SC) / Math.max(1, alerts.length)));
    alerts.forEach(function (al, i) {
      const a = clamp01((lp - (0.14 + i * 0.12)) / 0.22);
      const ry = y + 100 * SC + i * rowH;
      const col = (al.sev === 'critical' || al.sev === 'high') ? 'rose' : 'amber';
      glowDot(x + 60 * SC, ry + 22 * SC, (al.sev === 'critical' ? 14 : 10) * SC, C(col).line, a * (0.55 + 0.45 * pulse(lp * (al.sev === 'critical' ? 7 : 4))));
      card(x + 96 * SC, ry, w - 220 * SC, 52 * SC, C(col).line, 'rgba(9,17,40,0.86)', a, al.sev === 'critical', al.sev === 'critical' ? C(col).glow : null, 12);
      txt(al.name || '', x + 120 * SC, ry + 26 * SC, 22, '#EAF1FB', 800, 'left', a);
      txt(String(al.sev || '').toUpperCase(), x + w - 60 * SC, ry + 26 * SC, 19, C(col).line, 900, 'right', a, 1);
    });
  }

  // ============ MODE: granite_lock ============
  function modeGraniteLock(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'soc' });
    const w = CWm() * 0.92, x = CXm() - w / 2, y = CONTENT_TOP, h = CONTENT_H * 0.86;
    const rv = clamp01((lp - 0.03) / 0.24);
    card(x, y, w, h, C('amber').line, 'rgba(9,17,40,0.96)', rv, true, C('amber').glow, 20);
    txt('🧱 PROJECT GRANITE · CONTAINMENT CONSOLE', x + 30 * SC, y + 36 * SC, 26, C('amber').line, 900, 'left', rv, 1);
    const steps = STATE.containment || [];
    const slot = Math.min(96 * SC, Math.max(72 * SC, (h - 220 * SC) / Math.max(1, steps.length)));
    steps.forEach(function (s, i) {
      const a = clamp01((lp - (0.14 + i * 0.20)) / 0.22);
      const ry = y + 96 * SC + i * slot;
      const done = a >= 0.7;
      const col = done ? 'emerald' : 'amber';
      glowDot(x + 62 * SC, ry + 30 * SC, (done ? 14 : 11) * SC, C(col).line, a * (done ? 1 : (0.5 + 0.5 * pulse(lp * 6))));
      card(x + 100 * SC, ry, w - 220 * SC, 74 * SC, C(col).line, 'rgba(7,12,24,0.88)', a, !done, done ? null : C(col).glow, 14);
      txt((i + 1) + ') ' + (s.step || ''), x + 124 * SC, ry + 28 * SC, 23, '#EAF1FB', 800, 'left', a);
      txt(s.detail || '', x + 124 * SC, ry + 56 * SC, 19, '#8A9AB5', 700, 'left', a);
      if (done) {
        ctx.save(); ctx.globalAlpha = a; ctx.strokeStyle = C('emerald').line; ctx.lineWidth = 4 * SC;
        ctx.beginPath(); ctx.moveTo(x + w - 96 * SC, ry + 40 * SC); ctx.lineTo(x + w - 82 * SC, ry + 56 * SC); ctx.lineTo(x + w - 54 * SC, ry + 18 * SC); ctx.stroke();
        ctx.restore();
      }
    });
    // token revoked state
    const ra = clamp01((lp - 0.30) / 0.25);
    if (ra > 0.05) {
      keycard(x + 30 * SC, y + h - 78 * SC, w - 60 * SC, 62 * SC,
        STATE.token.label || 'GitHub Auth Token', (STATE.token.masked || '') + ' → REVOKED', 'emerald', ra, true);
    }
    txt('old signing key → revoked · new key → active · CI/CD pipelines paused',
      CXm(), y + h + 34 * SC, 22, '#8A9AB5', 700, 'center', rv, 0, CWm());
  }

  // ============ MODE: build_gate ============
  function modeBuildGate(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'gh' });
    const g = STATE.gate || {};
    const w = CWm() * 0.90, x = CXm() - w / 2, y = CONTENT_TOP, h = CONTENT_H * 0.80;
    const rv = clamp01((lp - 0.04) / 0.28);
    card(x, y, w, h, C('emerald').line, 'rgba(5,32,24,0.94)', rv, true, C('emerald').glow, 20);
    txt('🧾 SUPPLY-CHAIN BUILD INTEGRITY GATE', x + 30 * SC, y + 36 * SC, 25, C('emerald').line, 900, 'left', rv, 1);
    // gate divider
    const chk = clamp01((lp - 0.38) / 0.28);
    ctx.save(); ctx.globalAlpha = rv * 0.9; ctx.strokeStyle = C('emerald').line; ctx.lineWidth = 3 * SC;
    ctx.setLineDash([12 * SC, 10 * SC]);
    ctx.beginPath(); ctx.moveTo(x + 40 * SC, y + h * 0.52); ctx.lineTo(x + w - 40 * SC, y + h * 0.52); ctx.stroke();
    ctx.restore();
    // incoming signed artefact (top) -> verified (bottom)
    keycard(x + 60 * SC, y + 84 * SC, w - 120 * SC, 60 * SC, (g.name || 'Signed Build'),
      'provenance · checksum · attestation', 'blue', rv, false);
    // verified artefact + blocked tampered code
    {
      card(x + 60 * SC, y + h * 0.56, w - 120 * SC, 78 * SC, C('emerald').line, 'rgba(7,12,24,0.9)', chk, true, C('emerald').glow, 14);
      shieldShape(x + 118 * SC, y + h * 0.56 + 39 * SC, 30 * SC, 'emerald', chk);
      txt('✓ VERIFIED · ' + (g.detail || ''), x + 168 * SC, y + h * 0.56 + 26 * SC, 21, C('emerald').line, 800, 'left', chk);
      txt('⛔ ' + (g.blocked || 'tampered code blocked'), x + 168 * SC, y + h * 0.56 + 54 * SC, 19, C('rose').line, 700, 'left', chk);
    }
  }

  // ============ MODE: data_audit ============
  function modeDataAudit(lp, wp) {
    drawWorld(lp, { dim: true, focus: 'cust' });
    const w = CWm() * 0.92, x = CXm() - w / 2, y = CONTENT_TOP, h = CONTENT_H * 0.84;
    const rv = clamp01((lp - 0.04) / 0.28);
    card(x, y, w, h, C('emerald').line, 'rgba(5,32,24,0.94)', rv, true, C('emerald').glow, 20);
    txt('🔎 CUSTOMER DATA ISOLATION AUDIT', x + 30 * SC, y + 36 * SC, 26, C('emerald').line, 900, 'left', rv, 1);
    const audit = STATE.audit || [];
    const rowH = Math.min(74 * SC, Math.max(56 * SC, (h - 130 * SC) / Math.max(1, audit.length)));
    audit.forEach(function (a2, i) {
      const a = clamp01((lp - (0.16 + i * 0.16)) / 0.24);
      const ry = y + 100 * SC + i * rowH;
      glowDot(x + 62 * SC, ry + 28 * SC, 12 * SC, C('emerald').line, a * (0.5 + 0.5 * pulse(lp * 3 + i)));
      card(x + 100 * SC, ry, w - 200 * SC, 60 * SC, C('emerald').line, 'rgba(7,12,24,0.86)', a, false, null, 12);
      txt(a2.label || '', x + 124 * SC, ry + 30 * SC, 21, '#EAF1FB', 700, 'left', a);
      txt(a2.value || '', x + w - 60 * SC, ry + 30 * SC, 28, C('emerald').line, 900, 'right', a);
    });
  }

  // ============ MODE: devsecops_verdict ============
  function modeDevsecopsVerdict(lp, wp) {
    drawWorld(lp, { dim: !(lp > 0.5) });
    drawRouteGlow(lp);
    const vv = clamp01((lp - 0.32) / 0.30);
    const bw = CWm() * 0.9, bx = CXm() - bw / 2, by = SAFE_BOT - 340 * SC;
    ctx.save();
    ctx.globalAlpha = vv;
    ctx.shadowColor = C('emerald').glow; ctx.shadowBlur = 40 * SC;
    ctx.fillStyle = ahex(C('emerald').line, 0.16); ctx.strokeStyle = C('emerald').line; ctx.lineWidth = 4 * SC;
    rr(bx, by, bw, 200 * SC, 22); ctx.fill(); ctx.stroke();
    ctx.restore();
    txt('🏁 DEVSECOPS VERDICT', CXm(), by + 46 * SC, 30, C('emerald').line, 900, 'center', vv, 2);
    const verdict = STATE.verdict || [];
    verdict.slice(0, 3).forEach(function (v, i) {
      const ry = by + 92 * SC + i * 34 * SC;
      glowDot(bx + 40 * SC, ry, 7 * SC, C('emerald').line, vv);
      txt((i + 1) + '. ' + (v.title || ''), bx + 60 * SC, ry, 22, '#EAF1FB', 800, 'left', vv);
      txt(v.sub || '', bx + bw - 30 * SC, ry, 19, '#8A9AB5', 700, 'right', vv);
    });
    const metrics = STATE.metrics || [];
    const mw = CWm() * 0.28, mg = CWm() * 0.05;
    metrics.slice(0, 3).forEach(function (m, i) {
      const mxx = CXm() - (mw * 1.5 + mg) + i * (mw + mg);
      const a2 = clamp01((lp - (0.6 + i * 0.07)) / 0.2);
      card(mxx, ROW_TOP, mw, 108 * SC, 'rgba(148,163,184,0.24)', 'rgba(9,17,40,0.86)', a2, false, null, 16);
      txt(m[0], mxx + mw / 2, ROW_TOP + 40 * SC, 40, '#FFFFFF', 900, 'center', a2);
      txt(m[1], mxx + mw / 2, ROW_TOP + 82 * SC, 19, '#8A9AB5', 800, 'center', a2, 1);
    });
  }

  // ---- TOP STRIP: mode banner + incident phase tracker + threat radar ----
  // Everything lives in reserved rows (see recomputeLayout) so nothing overlaps
  // the HTML HUD above or the world consoles below.
  const MODE_CHIP = {
    perimeter_overview: ['🛡 5-ZONE CYBER WORLD · NORMAL COMMITS FLOWING', 'accent'],
    token_theft:        ['🔑 TOKEN THEFT VECTOR · WORKSTATION CUTAWAY', 'rose'],
    repo_scan:          ['🔐 SOURCE FORTRESS · STOLEN TOKEN REPLAYED', 'orange'],
    soc_alert:          ['⚡ OFF-HOURS SPIKE · PROJECT GRANITE ENGAGED', 'rose'],
    granite_lock:       ['🔒 CONTAINMENT · 3 DEFENSES IN-PLACE', 'amber'],
    build_gate:         ['🔏 SIGNED-BUILD VERIFICATION · ZERO-TRUST', 'emerald'],
    data_audit:         ['🟢 0 UNAUTHORIZED DATA ACCESS · CLEAN BUILD', 'emerald'],
    devsecops_verdict:  null,
  };
  function drawModeBanner(lp) {
    const info = MODE_CHIP[STATE.mode];
    if (!info) return;
    const label = info[0];
    const col = (info[1] === 'accent') ? STATE.accent : C(info[1]).line;
    const rv = clamp01((lp - 0.06) / 0.30);
    const tw = measureTxt(label, 21, 800);
    const bw = clamp(tw + 64 * SC, 420 * SC, CWm());
    chip(CXm() - bw / 2, STRIP_TOP, bw, CHIP_H, label, col, col, rv, true);
  }
  function drawPhaseTracker(yTop) {
    const phases = ['BREACH', 'CONTAINMENT', 'AUDIT'];
    const cur = Math.max(0, phases.indexOf(String(STATE.phase || 'BREACH')));
    const py = yTop || ROW_TOP;
    let px = SAFE_L;
    const gap = 8 * SC;
    phases.forEach(function (p, i) {
      const active = i <= cur;
      const now = i === cur;
      const wdt = (p.length * 15 + 34) * SC;
      ctx.save(); ctx.globalAlpha = active ? 0.95 : 0.4;
      ctx.fillStyle = now ? ahex(C('amber').line, 0.20) : 'rgba(11,18,38,0.8)';
      ctx.strokeStyle = now ? C('amber').line : (active ? ahex(STATE.accent, 0.6) : 'rgba(148,163,184,0.28)');
      ctx.lineWidth = (now ? 2.6 : 1.6) * SC;
      rr(px, py, wdt, 44 * SC, 10 * SC); ctx.fill(); ctx.stroke();
      ctx.restore();
      txt(p, px + wdt / 2, py + 23 * SC, 17, active ? (now ? C('amber').line : '#E8EEF9') : '#8A9AB5', 800, 'center', active ? 1 : 0.45, 1);
      if (i < 2) { txt('›', px + wdt + gap / 2, py + 23 * SC, 20, '#8A9AB5', 900, 'center', active ? 0.9 : 0.4); }
      px += wdt + gap + 8 * SC;
    });
  }
  function drawRadar(yTop) {
    const size = RADAR, mx = SAFE_R - size, my = yTop || ROW_TOP;
    const rad = size / 2, mcx = mx + rad, mcy = my + rad;
    ctx.save();
    ctx.globalAlpha = 0.94;
    ctx.fillStyle = 'rgba(7,12,24,0.82)';
    rr(mx, my, size, size, 16 * SC); ctx.fill();
    ctx.strokeStyle = ahex(STATE.accent, 0.5); ctx.lineWidth = 2 * SC; ctx.stroke();
    // range rings
    ctx.strokeStyle = 'rgba(148,163,184,0.18)';
    [0.33, 0.66].forEach(function (rrf) { ctx.beginPath(); ctx.arc(mcx, mcy, rad * rrf, 0, Math.PI * 2); ctx.stroke(); });
    // sweep
    const sw = (progressLP * 1.4) % 1;
    const ang = sw * Math.PI * 2;
    const g = ctx.createLinearGradient(mcx, mcy, mcx + Math.cos(ang) * rad, mcy + Math.sin(ang) * rad);
    g.addColorStop(0, ahex(STATE.accent, 0.0)); g.addColorStop(1, ahex(STATE.accent, 0.35));
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.moveTo(mcx, mcy); ctx.arc(mcx, mcy, rad - 6 * SC, ang - 0.6, ang + 0.6); ctx.closePath(); ctx.fill();
    const minX = 250, maxX = 1200, minY = 240, maxY = 1160;
    ZONES.forEach(function (d) {
      const px = mx + 14 * SC + ((d.x - minX) / (maxX - minX)) * (size - 28 * SC);
      const py = my + 14 * SC + ((d.y - minY) / (maxY - minY)) * (size - 28 * SC);
      if (d.id === 'atk') {
        const tp = 0.55 + 0.45 * Math.sin(progressLP * 12);
        glowDot(px, py, (5 + 2 * tp) * SC, C('rose').line, 0.95);
      } else {
        glowDot(px, py, (d.active !== false ? 4.4 : 2.6) * SC, C(d.color).line, d.active !== false ? 0.95 : 0.4);
      }
    });
    const cx = mx + 14 * SC + ((clamp(CAM.x, minX, maxX) - minX) / (maxX - minX)) * (size - 28 * SC);
    const cy = my + 14 * SC + ((clamp(CAM.y, minY, maxY) - minY) / (maxY - minY)) * (size - 28 * SC);
    ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2 * SC;
    ctx.beginPath(); ctx.arc(cx, cy, 7 * SC, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
    txt('THREAT RADAR', mx + size - 2 * SC, my + size + 12 * SC, 16, '#8A9AB5', 800, 'right', 0.9, 2);
  }
  function drawTopStrip(lp) {
    if (STATE.mode === 'devsecops_verdict') {
      // finale: no banner/radar — phase tracker on top, metrics (drawn in the mode) below
      drawPhaseTracker(STRIP_TOP);
      return;
    }
    drawModeBanner(lp);
    drawPhaseTracker(ROW_TOP);
    drawRadar(ROW_TOP);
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
    const introA = smooth(clamp01(lp / 0.10));
    const outroA = 1 - smooth(clamp01((lp - 0.90) / 0.10));
    ctx.globalAlpha = Math.min(introA, outroA);
    ctx.translate(CAM.sx, CAM.sy);
    drawFX(lp);
    if (m === 'perimeter_overview') modePerimeterOverview(lp, wp);
    else if (m === 'token_theft') modeTokenTheft(lp, wp);
    else if (m === 'repo_scan') modeRepoScan(lp, wp);
    else if (m === 'soc_alert') modeSocAlert(lp, wp);
    else if (m === 'granite_lock') modeGraniteLock(lp, wp);
    else if (m === 'build_gate') modeBuildGate(lp, wp);
    else if (m === 'data_audit') modeDataAudit(lp, wp);
    else modeDevsecopsVerdict(lp, wp);
    drawTopStrip(lp);
    ctx.restore();
    drawWipe(lp);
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
    if (STATE.mode === 'devsecops_verdict') {
      ctaRow.classList.add('on');
      ctaRow.style.opacity = clamp01((progressWP - 0.40) / 0.25).toFixed(3);
    } else {
      ctaRow.classList.remove('on');
    }
    draw();
  };
  // Re-measure once web fonts (Devanagari / emoji) finish loading — HUD height
  // can change after first paint, so we re-sync the canvas bands and redraw.
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(function () { recomputeLayout(); draw(); });
  }
  // Layout probe (used by QA / the render pipeline to assert non-overlap).
  window.__v11Layout = function () {
    return {
      W: W, H: H, SC: SC,
      safeTop: SAFE_TOP, safeBot: SAFE_BOT,
      stripTop: STRIP_TOP, rowTop: ROW_TOP,
      contentTop: CONTENT_TOP, contentH: CONTENT_H, focusY: FOCUS_Y,
      chipH: CHIP_H, radar: RADAR, safeL: SAFE_L, safeR: SAFE_R,
    };
  };
  window.__setStudioProgress(0.0, 0.0);
</script>
</body>
</html>"""


def render_v11_security_supplychain_scene_frames(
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
    """Renders continuous Studio V11 "Supply-Chain & Cyber Incident World" 2.5D frames+HUD for a scene."""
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

    html_doc = _build_cyber_world_html(scene, prev_scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames

    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="lp_wp",
    ):
        return out_dir

    # Graceful headless Pillow fallback (identical contract to other Studio engines)
    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (11, 17, 32))
    draw = ImageDraw.Draw(img)
    draw.text((70, 130), f"{vd.get('headline_white', '')} {vd.get('headline_accent', '')}", fill=(232, 238, 249))
    draw.rectangle([60, 300, w - 60, 700], outline=(56, 189, 248), width=3)
    draw.text((80, 330), "Cyber World: Workstation -> GitHub Fortress -> Attacker -> SOC -> Customer Vault", fill=(147, 163, 183))
    draw.rectangle([60, 730, w - 60, 1130], outline=(52, 211, 153), width=3)
    draw.text((80, 760), "BREACH -> CONTAINMENT -> AUDIT · 5-zone 2.5D world · in-place consoles", fill=(110, 231, 183))
    draw.text((80, 1180), "Project Granite: revoke -> rotate -> pause · signed-build gate · 0 data leaks", fill=(252, 165, 165))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir
