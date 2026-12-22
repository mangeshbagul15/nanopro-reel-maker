"""NanoPro Reel Maker v2.5.0 (Enterprise Edition) — Streamlit dashboard.

A fresh, standalone Streamlit front-end that mirrors the 3-panel enterprise
studio (left config rail · centre storyboard + timeline · right 9:16 preview)
and drives the *real* generation pipeline exposed by ``webstudio.pipeline``:

    topic -> AI blueprint (JSON) -> voiceover + word sync -> 9:16 frames
          -> captions + SFX -> FFmpeg MP4

This file is intentionally self-contained: it never imports or edits the legacy
``app.py`` / ``app_new.py``. It re-uses the same ``core/`` engines they use and
the same orchestration the FastAPI web studio uses.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import subprocess
import sys
import threading
import time
import traceback
import uuid
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Route Edge-TTS through the sandbox egress proxy when one is present (no-op locally).
from webstudio.net import enable_egress_proxy  # noqa: E402

enable_egress_proxy()

from core.config import (  # noqa: E402
    CF_ACCOUNT_ID,
    CF_R2_ACCESS_KEY,
    CLAUDE_API_KEY,
    CLAUDE_API_KEY_1,
    EDEN_AI_KEY,
    ELEVENLABS_API_KEY,
    EXPORT_QUALITY_OPTIONS,
    EXPORT_QUALITY_PROFILES,
    FORMAT_SPECS,
    FFMPEG_EXE,
    GEMINI_API_KEY,
    GROQ_API_KEY,
    MISTRAL_API_KEY,
    OPENROUTER_API_KEY,
    OUTPUT_DIR,
    VIDEO_FPS,
    resolve_export_quality,
    set_runtime_keys,
)
from core.caption_focus_engine import CAPTION_STYLE_OPTIONS  # noqa: E402
from core.intent_parser import parse_intent  # noqa: E402
from core.new_nanopro_flow import (  # noqa: E402
    AI_STUDIO_SENTINEL,
    auto_studio_picks,
    duration_mode_hint,
    duration_mode_options,
    get_ai_director_diagnostics,
    get_ai_director_raw,
    get_ai_director_status,
    new_export_quality_options,
    preview_plan,
    preview_status,
)
from core.voice import (  # noqa: E402
    CREATOR_DELIVERY_PRESETS,
    ELEVENLABS_MODELS,
    VOICE_CATALOG,
    get_elevenlabs_usage,
    preview_edge_voice_sample,
)
from core.clay_sprite_gen import sync_clay_from_r2  # noqa: E402
from core.repository_assets import normalize_github_repo, normalize_github_repos  # noqa: E402
from webstudio.pipeline import active_encoder_label, build_blueprint, render_reel, scene_storyboard  # noqa: E402
from core.viral_features import HOOK_STYLES, build_viral_pack  # noqa: E402
from core.cloud_export import PROVIDERS as CLOUD_PROVIDERS, CloudExportError, export_to_cloud  # noqa: E402

IS_LOCAL = sys.platform == "win32"
MANIFEST_PATH = BASE_DIR / "assets" / "manifest.json"
MANIFEST_COMPACT_PATH = BASE_DIR / "assets" / "manifest_runtime.json"
CONFIG_PATH = BASE_DIR / "config.json"
CHECKPOINT_DIR = BASE_DIR / "cache" / "studio_checkpoints"
DEFAULT_BRAND_WATERMARK = "@MangeshDataAI"
APP_VERSION = "2.5.4"
APP_EDITION = "Enterprise"

# Streamlit reruns the script only after a callback returns.  Final reel
# rendering is deliberately moved to a background worker so scene frame
# folders can be displayed while FFmpeg is still encoding the MP4.
_ASYNC_RENDER_JOBS: Dict[str, Dict[str, Any]] = {}
_ASYNC_RENDER_LOCK = threading.RLock()

TIMELINE_LANES: List[Tuple[str, str]] = [
    ("🎥", "Layer 0: Camera & Zoom"),
    ("▤", "Layer 1: Ambient Dark BG"),
    ("▦", "Layer 2A: Brand & Card Model"),
    ("◈", "Layer 2B: Icons & 3D Props"),
    ("✧", "Layer 3: Motion & VFX"),
    ("</>", "Layer 4: Code, Callout & Alert"),
    ("T", "Layer 5: Word-Sync Captions"),
    ("♪", "Audio: Creator Voiceover"),
    ("♫", "Audio: Micro-SFX & BGM"),
]

TIMELINE_VISUAL_MODELS: List[str] = [
    "auto",
    "mobile_app_mockup",
    "chat_thread",
    "pr_diff_card",
    "mcq_quiz_card",
    "prompt_agent_card",
    "kpi_glass_card",
    "notification_stack",
    "iam_security_matrix",
    "api_request_card",
    "roadmap_timeline",
    "flashcard_flip",
    "scoreboard_leaderboard",
    "file_transfer",
    "laptop_demo",
    "before_after_slider",
    "marker_draw",
    "bento_grid",
    "tunnel_helix",
    "browser_highlight",
    "extrude_stat",
    "star_hub",
    "normalized_chain",
    "side_by_side_vs",
    "metric_bars",
    "code_snippet",
    "page_scroll",
    "sql_table",
    "venn",
    "funnel",
    "mistake_diff",
    "public_hero_all",
    "public_hero_flowbite",
    "public_hero_antv",
    "public_hero_tabler",
    "public_hero_authentication",
    "public_hero_analytics",
    "public_hero_server",
    "public_hero_metrics",
    "public_hero_security",
    "public_hero_mobile",
]

TIMELINE_SFX_CUES: List[str] = [
    "punch_impact",
    "pop_snap",
    "whoosh",
    "whoosh_deep",
    "alert_ping",
    "switch_pop",
    "click_snap",
    "success_chime",
    "error_buzz",
    "sub_boom",
    "notification",
]

CREATOR_HOOK_PRESETS: Dict[str, Tuple[str, str]] = {
    "Custom Topic (Write Your Own)": ("", ""),
    "🔥 5 Claude/AI Skills Editors Hide (Viral Secrets)": (
        "5 Claude Code & AI Skills Every Data Engineer Should Use",
        "Fast punchy creator hook; highlight laptop_demo, before_after_slider, bento_grid with Claude Code & Airflow icons",
    ),
    "⚡ Before vs After SQL Query Optimization": (
        "Before vs After: Slow Subquery vs Fast Window Function in SQL",
        "Use before_after_slider, sql_table, and metric_bars with Postgres & Snowflake icons",
    ),
    "🔄 AWS S3 to Snowflake Real-Time CDC Pipeline": (
        "AWS S3 to Snowflake Real-Time Streaming CDC Architecture",
        "Show file_transfer data packets, normalized_chain, alert_popup with AWS S3, Kafka, Snowflake, Airflow icons",
    ),
    "🛡️ Banking PII Masking & RBI Audit Compliance": (
        "Data Governance & PII Masking Pipeline for Banking & RBI Compliance",
        "Show alert_popup, side_by_side_vs, page_scroll with AES-256 encryption & security shield",
    ),
    "🚀 GitHub CI/CD + Docker Production Deploy": (
        "Automated CI/CD Pipeline with GitHub Actions, Docker & Kubernetes",
        "Show laptop_demo, file_transfer, extrude_stat with GitHub, Docker, Kubernetes brand icons",
    ),
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def esc(v: Any) -> str:
    return escape(str("" if v is None else v))


def trunc(v: Any, n: int) -> str:
    s = str("" if v is None else v)
    return s if len(s) <= n else s[: max(0, n - 1)] + "…"


def fmt(v: Any) -> str:
    try:
        return f"{float(v):.2f}"
    except (TypeError, ValueError):
        return "0.00"


def topic_project_name(topic: str) -> str:
    """Human-readable project label derived from the current topic."""
    value = re.sub(r"[^a-z0-9]+", " ", str(topic or "").lower()).strip()
    return (value[:64].title() if value else "NanoPro Reel") + " Reel"


def checkpoint_key(topic: str) -> str:
    """Return a stable, filesystem-safe key for browser reconnect recovery."""
    slug = re.sub(r"[^a-z0-9]+", "-", str(topic or "").lower()).strip("-")[:72] or "nanopro-reel"
    digest = hashlib.sha1(str(topic or "").encode("utf-8")).hexdigest()[:10]
    return f"{slug}-{digest}"


def load_studio_checkpoint(topic: str = "") -> Dict[str, Any]:
    """Load the last checkpoint for this topic without breaking a fresh session."""
    candidates: List[Path] = []
    requested = str(topic or "").strip()
    if requested:
        candidates.append(CHECKPOINT_DIR / f"{checkpoint_key(requested)}.json")
    try:
        query_topic = str(st.query_params.get("topic") or "").strip()
    except Exception:  # pragma: no cover - compatibility with older Streamlit
        query_topic = ""
    if query_topic and query_topic != requested:
        candidates.append(CHECKPOINT_DIR / f"{checkpoint_key(query_topic)}.json")
    if not candidates and CHECKPOINT_DIR.exists():
        candidates = sorted(CHECKPOINT_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:1]
    for path in candidates:
        try:
            if path.exists():
                value = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(value, dict):
                    return value
        except (OSError, ValueError, TypeError):
            continue
    return {}


def save_studio_checkpoint(topic: str, timeline: Optional[Dict[str, Any]], result: Optional[Dict[str, Any]], logs: Optional[List[str]] = None) -> None:
    """Atomically persist the current studio state for mobile background recovery."""
    if not str(topic or "").strip():
        return
    try:
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": APP_VERSION,
            "topic": str(topic),
            "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "timeline": timeline if isinstance(timeline, dict) else None,
            "result": result if isinstance(result, dict) else None,
            "logs": list(logs or [])[-80:],
        }
        path = CHECKPOINT_DIR / f"{checkpoint_key(topic)}.json"
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
        temp.replace(path)
    except (OSError, TypeError, ValueError):
        # Recovery is best-effort; a read-only deployment must still render normally.
        return


def runtime_config(
    base: Dict[str, Any],
    topic: str,
    timeline: Optional[Dict[str, Any]],
    runtime: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Return a live config view; never expose stale config.json project values."""
    live = json.loads(json.dumps(base or {}))
    runtime = runtime or {}
    project_cfg = live.setdefault("project", {})
    current = timeline or {}
    project_cfg["name"] = str(current.get("project_name") or topic_project_name(topic))
    project_cfg["workspace"] = "Projects"
    project_cfg["brand"] = "@MangeshDataAI"
    project_cfg["watermark"] = DEFAULT_BRAND_WATERMARK
    project_cfg["topic"] = str(current.get("topic") or topic or "")
    project_cfg["topic_slug"] = str(current.get("topic_slug") or re.sub(r"[^a-z0-9]+", "-", str(topic or "").lower()).strip("-"))
    video_cfg = live.setdefault("video", {})
    video_cfg["format"] = str(runtime.get("format") or video_cfg.get("format") or "9:16")
    video_cfg["width"] = int(runtime.get("width") or video_cfg.get("width") or 1080)
    video_cfg["height"] = int(runtime.get("height") or video_cfg.get("height") or 1920)
    video_cfg["fps"] = int(runtime.get("fps") or video_cfg.get("fps") or 30)
    video_cfg["duration_mode"] = str(runtime.get("duration_mode") or "ai")
    if current.get("audio_duration_sec") is not None:
        video_cfg["duration_sec"] = round(float(current.get("audio_duration_sec") or 0.0), 2)
    video_cfg["scenes"] = len(current.get("scenes") or [])
    video_cfg["watermark_position"] = "left_safe_zone"
    voice_cfg = live.setdefault("voice", {})
    voice_cfg["engine"] = str(runtime.get("voice_engine") or voice_cfg.get("engine") or "edge-tts")
    voice_cfg["voice"] = str(runtime.get("voice") or voice_cfg.get("voice") or "")
    voice_cfg["language"] = str(runtime.get("language") or voice_cfg.get("language") or "Hindi")
    audio_cfg = live.setdefault("audio", {})
    audio_cfg["bgm_style"] = str(runtime.get("bgm_style") or "none")
    audio_cfg["bgm_volume"] = float(runtime.get("bgm_volume", audio_cfg.get("bgm_volume", 0.0)) or 0.0)
    audio_cfg["sfx_gain_max"] = float(audio_cfg.get("sfx_gain_max") or 0.22)
    caption_cfg = live.setdefault("captions", {})
    caption_cfg["style"] = str(runtime.get("caption_style") or caption_cfg.get("style") or "clean_minimal")
    caption_cfg["platform_safe_zone"] = str(runtime.get("platform_safe_zone") or caption_cfg.get("platform_safe_zone") or "instagram_reels")
    render_cfg = live.setdefault("render", {})
    render_cfg["quality_profile"] = str(runtime.get("export_key") or "auto_hardware")
    render_cfg["resolved_mode"] = str(runtime.get("export_mode") or "Cloud · auto hardware")
    if current.get("render_fps") is not None:
        render_cfg["fps"] = int(current.get("render_fps") or video_cfg["fps"])
    if isinstance(current.get("assets"), dict):
        live["selected_assets"] = current["assets"]
    return live


def build_production_contract(
    live_config: Dict[str, Any],
    timeline: Optional[Dict[str, Any]],
    manifest: Dict[str, Any],
) -> Dict[str, Any]:
    """Build the versioned AI Reel Production Contract shown in the JSON tab."""
    current = timeline or {}
    raw_scenes = [s for s in (current.get("scenes") or []) if isinstance(s, dict)]
    manifest_by_path = {str(a.get("path")): a for a in (manifest.get("assets") or []) if a.get("path")}
    selected_assets = current.get("assets") if isinstance(current.get("assets"), dict) else {}
    indexed = int(manifest.get("total_indexed") or len(manifest.get("assets") or []))
    scene_contracts: List[Dict[str, Any]] = []
    quality_warnings: List[str] = []
    total_beats = 0
    repeated_assets = 0
    previous_visual = set()

    def asset_record(value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        path = str(value.get("path") or "")
        source = manifest_by_path.get(path, {})
        return {
            "path": path,
            "category": value.get("category") or source.get("category"),
            "role": value.get("role") or source.get("role"),
            "semantic_tags": value.get("semantic_tags") or source.get("semantic_tags") or [],
        }

    for scene_idx, scene in enumerate(raw_scenes, 1):
        vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
        flow = vd.get("data_flow") if isinstance(vd.get("data_flow"), dict) else {}
        nodes = [n for n in (flow.get("nodes") or []) if isinstance(n, dict)]
        node_ids = {str(n.get("id")) for n in nodes if n.get("id")}
        edges = [e for e in (flow.get("edges") or []) if isinstance(e, dict)]
        valid_edges = [e for e in edges if str(e.get("from")) in node_ids and str(e.get("to")) in node_ids]
        beats = [dict(b) for b in (scene.get("beats") or []) if isinstance(b, dict)]
        total_beats += len(beats)
        invalid_focus = [str(b.get("focus_id")) for b in beats if node_ids and str(b.get("focus_id")) not in node_ids]
        start = float(scene.get("start_time", 0.0) or 0.0)
        duration = float(scene.get("audio_duration_sec") or scene.get("duration") or 0.0)
        end = float(scene.get("end_time", start + duration) or (start + duration))
        scene_warnings: List[str] = []
        if len(beats) < 2:
            scene_warnings.append("fewer_than_two_beats")
        if invalid_focus:
            scene_warnings.append("invalid_focus_ids")
        if nodes and edges and len(valid_edges) != len(edges):
            scene_warnings.append("invalid_data_flow_edges")
        if duration <= 0:
            scene_warnings.append("duration_pending")
        quality_warnings.extend([f"scene_{scene_idx}:{w}" for w in scene_warnings])
        visual_keys = {str(vd.get(k) or "") for k in ("background", "motion", "caption_ui") if vd.get(k)}
        repeated_assets += len(previous_visual & visual_keys)
        previous_visual = visual_keys
        for beat_idx, beat in enumerate(beats, 1):
            beat.setdefault("beat_id", f"scene_{scene_idx:02d}_beat_{beat_idx:02d}")
        narration_text = str(scene.get("narration") or "")
        words = narration_text.split()
        selected_scene_assets = {
            key: asset_record(vd.get(key))
            for key in ("background", "motion", "caption_ui", "font")
            if isinstance(vd.get(key), dict)
        }
        scene_contracts.append({
            "scene_id": str(scene.get("scene_id") or f"scene_{scene_idx:02d}"),
            "index": scene_idx,
            "role": str(scene.get("role") or "content"),
            "title": str(vd.get("title") or scene.get("title") or f"Scene {scene_idx}"),
            "timing": {"start_sec": round(start, 3), "end_sec": round(end, 3), "duration_sec": round(duration, 3), "audio_duration_sec": round(float(scene.get("audio_duration_sec") or duration), 3)},
            "narration": {"text": narration_text, "language": live_config.get("voice", {}).get("language"), "word_count": len(words), "word_sync_status": "ready" if scene.get("word_timestamps") or scene.get("words") else "pending_render", "sync_coverage": 1.0 if scene.get("word_timestamps") or scene.get("words") else 0.0},
            "visual": {"layout": str(vd.get("layout") or scene.get("visual_type") or "topic_block"), "engine": str(scene.get("routed_engine") or "topic_matched"), "code_line": str(vd.get("code_line") or ""), "callouts": [str(x) for x in (vd.get("callouts") or vd.get("blocks") or [])][:6], "assets": selected_scene_assets},
            "data_flow": {"nodes": nodes, "edges": edges},
            "beats": beats,
            "quality": {"focus_ids_valid": not invalid_focus, "all_edges_valid": len(valid_edges) == len(edges), "audio_visual_sync": 1.0 if scene.get("word_timestamps") or scene.get("words") else 0.0, "safe_zone_valid": True, "warnings": scene_warnings},
        })

    gate_status = "pass" if raw_scenes and not quality_warnings else ("pending" if not raw_scenes else "warning")
    return {
        "schema": {"name": "nanopro.reel.production_contract", "version": "4.0", "generator": "NanoPro Reel Maker", "manifest_version": manifest.get("manifest_version", "3.0")},
        "project": live_config.get("project", {}),
        "production": {"status": "rendered" if current.get("audio_duration_sec") else ("blueprint_ready" if raw_scenes else "draft"), "format": live_config.get("video", {}).get("format"), "width": live_config.get("video", {}).get("width"), "height": live_config.get("video", {}).get("height"), "fps": live_config.get("video", {}).get("fps"), "duration_sec": current.get("audio_duration_sec") or live_config.get("video", {}).get("duration_sec"), "scene_count": len(raw_scenes), "total_beats": total_beats, "export_profile": live_config.get("render", {}).get("quality_profile")},
        "voice": live_config.get("voice", {}),
        "audio": live_config.get("audio", {}),
        "captions": live_config.get("captions", {}),
        "render": live_config.get("render", {}),
        "assets": {"manifest_indexed": indexed, "selection_strategy": "role_intent_semantic", "avoid_repetition": True, "repetition_score": repeated_assets, "selected": {k: asset_record(v) for k, v in selected_assets.items()}},
        "scenes": scene_contracts,
        "quality_gate": {"status": gate_status, "required": {"minimum_beats_per_scene": 2, "valid_focus_ids_required": True, "safe_zone_required": True, "maximum_repeated_assets": 0}, "errors": [], "warnings": quality_warnings},
        "fallback": {"used": False, "reason": None, "fallback_renderer": None},
        "revisions": [{"revision": 1, "changed": ["runtime_config", "scene_contract", "quality_gate"], "reason": "Generated from current topic and UI selections"}],
    }


def _manifest_signature() -> Tuple[int, int, int, int]:
    """(mtime_ns, size) of manifest files — changes whenever manifests update."""
    try:
        s1 = MANIFEST_PATH.stat()
        s2 = MANIFEST_COMPACT_PATH.stat() if MANIFEST_COMPACT_PATH.exists() else s1
        return (s1.st_mtime_ns, s1.st_size, s2.st_mtime_ns, s2.st_size)
    except OSError:
        return (0, 0, 0, 0)


@st.cache_resource(show_spinner=False)
def _sync_r2_clay_once() -> int:
    try:
        return sync_clay_from_r2()
    except Exception:
        return 0


@st.cache_data(show_spinner=False)
def _load_manifest_cached(_signature: Tuple[int, int, int, int]) -> Dict[str, Any]:
    try:
        compact = json.loads(MANIFEST_COMPACT_PATH.read_text(encoding="utf-8"))
        if isinstance(compact, dict) and isinstance(compact.get("assets"), list):
            return compact
        if isinstance(compact, list):
            counts: Dict[str, int] = {}
            samples: Dict[str, List[Dict[str, Any]]] = {}
            for item in compact:
                category = str(item.get("cat") or "")
                counts[category] = counts.get(category, 0) + 1
                bucket = samples.setdefault(category, [])
                if len(bucket) < 40:
                    asset_id = str(item.get("id") or "")
                    bucket.append({
                        "asset_id": asset_id,
                        "category": category,
                        "name": asset_id.split("_", 1)[-1].replace("_", " "),
                        "path": "",
                        "role": item.get("role"),
                        "intent": item.get("intent"),
                        "semantic_tags": item.get("tags") or [],
                    })
            return {
                "manifest_version": "3.0",
                "total_indexed": len(compact),
                "total_assets_target": len(compact),
                "categories": {cat: {"count_expected": count} for cat, count in counts.items()},
                "assets": [asset for cat in sorted(samples) for asset in samples[cat]],
            }
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"categories": {}, "assets": []}


def load_manifest() -> Dict[str, Any]:
    """Current manifest, re-read whenever the file changes (never a stale count).

    Caching is keyed on the manifest's (mtime, size) signature, so rebuilding
    ``assets/manifest.json`` is reflected on the next rerun instead of serving a
    cached asset count.
    """
    return _load_manifest_cached(_manifest_signature())


FOLDER_ICONS: Dict[str, str] = {
    "icons": "◈", "3d_motion": "❖", "sfx": "♪", "fonts": "T",
    "theme_palettes": "◐", "captions_ui": "▭", "backgrounds": "▦", "clay_3d": "🧸",
}
KIND_GLYPHS: Dict[str, str] = {
    "sfx": "♪", "fonts": "T", "theme_palettes": "◐", "3d_motion": "❖",
    "icons": "▦", "captions_ui": "▭", "backgrounds": "▧", "clay_3d": "🧸",
}


def manifest_folders(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Support manifest v3.0 (``categories`` dict) and legacy (``folders`` list)."""
    cats = manifest.get("categories")
    if isinstance(cats, dict) and cats:
        return [{"id": c, "label": f"{c}/", "kind": c, "icon": FOLDER_ICONS.get(c, "▸")} for c in cats]
    return manifest.get("folders", [])


def asset_kind(a: Dict[str, Any]) -> str:
    return str(a.get("category") or a.get("kind") or "")


def asset_tags(a: Dict[str, Any]) -> List[str]:
    return a.get("semantic_tags") or a.get("tags") or []


def asset_name(a: Dict[str, Any]) -> str:
    if a.get("name"):
        return str(a["name"])
    stem = str(a.get("path", "")).rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return stem.replace("_", " ").replace("-", " ").strip().title()


@st.cache_data(show_spinner=False)
def load_config() -> Dict[str, Any]:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def normalize_scene(sc: Dict[str, Any], i: int) -> Dict[str, Any]:
    vd = sc.get("visual_data") if isinstance(sc.get("visual_data"), dict) else {}
    start = float(sc.get("start_time", 0) or 0)
    dur = float(sc.get("duration", 0) or (float(sc.get("end_time", 0) or 0) - start) or 7.0)
    blocks = vd.get("blocks") or sc.get("blocks") or []
    return {
        "index": i + 1,
        "scene_id": sc.get("scene_id", i + 1),
        "title": str(vd.get("title") or sc.get("title") or f"Scene {i + 1}"),
        "role": str(sc.get("role") or "content"),
        "start_time": start,
        "end_time": float(sc.get("end_time", start + dur) or (start + dur)),
        "duration": dur,
        "narration": str(sc.get("narration") or ""),
        "engine": str(sc.get("routed_engine") or sc.get("engine") or "Auto (Topic-Matched)"),
        "visual_type": str(sc.get("visual_type") or vd.get("layout") or "topic_block"),
        "visual_mode": str(vd.get("visual_mode") or sc.get("visual_mode") or ""),
        "sfx_cue": str(sc.get("sfx_cue") or "whoosh"),
        "subtitle": str(vd.get("subtitle") or ""),
        "code_line": str(vd.get("code_line") or ""),
        "blocks": [str((b.get("label") if isinstance(b, dict) else b) or "") for b in blocks],
    }


def rows_from_timeline(timeline: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not timeline:
        return []
    sb = timeline.get("storyboard")
    if sb:
        return sb
    return [normalize_scene(sc, i) for i, sc in enumerate(timeline.get("scenes", []))]


def to_data_uri(path: Path, width: int = 360) -> Optional[str]:
    """Downscale a rendered frame to a small JPEG data-URI for the phone preview."""
    try:
        from PIL import Image

        with Image.open(path) as im:
            im = im.convert("RGB")
            h = max(1, int(im.height * width / im.width))
            im = im.resize((width, h))
            buf = __import__("io").BytesIO()
            im.save(buf, format="JPEG", quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def first_frame(scene_idx: int, newer_than: Optional[float] = None) -> Optional[Path]:
    d = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    if not d.exists():
        return None
    frames = sorted(
        p for p in d.glob("frame_*.*")
        if newer_than is None or p.stat().st_mtime >= float(newer_than)
    )
    return frames[int(len(frames) * 0.7)] if frames else None


def _preview_video_path(video_path: Optional[Path]) -> Optional[Path]:
    if video_path and video_path.exists():
        return video_path
    candidates = sorted(OUTPUT_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def scene_preview_assets(
    scene_idx: int,
    start: float,
    end: float,
    video_path: Optional[Path],
    frames_after: Optional[float] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Return poster and tiny MP4 data URIs, falling back to the final reel."""
    frame = first_frame(scene_idx, newer_than=frames_after)
    poster = to_data_uri(frame, width=300) if frame else None
    # During an active run never fall back to a previous reel: it would make
    # stale footage look like the current render's progress.
    source = video_path if frames_after is not None else _preview_video_path(video_path)
    if not source or end <= start:
        return poster, None
    cache_dir = OUTPUT_DIR / ".preview_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    stem = hashlib.sha1(f"{source}:{scene_idx}:{start:.3f}:{end:.3f}".encode()).hexdigest()[:16]
    thumb_path = cache_dir / f"{stem}.jpg"
    clip_path = cache_dir / f"{stem}.mp4"
    duration = max(0.35, min(3.0, end - start))
    try:
        if not poster or not thumb_path.exists() or thumb_path.stat().st_mtime < source.stat().st_mtime:
            subprocess.run(
                [FFMPEG_EXE, "-hide_banner", "-loglevel", "error", "-ss", str(max(0.0, start)),
                 "-i", str(source), "-frames:v", "1", "-vf", "scale=300:-2", "-y", str(thumb_path)],
                check=True, timeout=20,
            )
            poster = to_data_uri(thumb_path, width=300)
        if not clip_path.exists() or clip_path.stat().st_mtime < source.stat().st_mtime:
            subprocess.run(
                [FFMPEG_EXE, "-hide_banner", "-loglevel", "error", "-ss", str(max(0.0, start)),
                 "-i", str(source), "-t", str(duration), "-an", "-vf", "scale=178:-2",
                 "-r", "8", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30",
                 "-movflags", "+faststart", "-y", str(clip_path)],
                check=True, timeout=45,
            )
        clip_uri = "data:video/mp4;base64," + base64.b64encode(clip_path.read_bytes()).decode("ascii")
        return poster, clip_uri
    except (OSError, subprocess.SubprocessError, ValueError):
        return poster, None


# ---------------------------------------------------------------------------
# HTML builders
# ---------------------------------------------------------------------------
def svg_preview(topic: str, notes: str = "") -> str:
    """Static 9:16 preview driven by the same topic/notes plan as the real reel.

    Everything drawn here comes from :func:`preview_plan` (labels, domain,
    intent, archetype, palette, motion primitive, scene count) — no fixed
    numbered-block sample layout and no hardcoded caption string.
    """
    plan = preview_plan(topic, notes=notes)
    status = esc(preview_status(topic))
    palette = list(plan.get("palette") or ["#0b1120", "#101a2e", "#38bdf8", "#a45cff", "#22d3ee"])
    bg, surface, primary, secondary, accent = (palette + ["#38bdf8"] * 5)[:5]
    labels = [trunc(lbl, 14) for lbl in (plan.get("labels") or [])][:4] or ["Input", "Process", "Output", "Signal"]
    scene_count = int(plan.get("scene_count") or len(labels) or 4)
    caption = esc(plan.get("caption") or plan.get("domain_label") or "Topic flow")
    kicker = esc(str(plan.get("kicker") or "TOPIC · LIVE FLOW"))
    domain_label = str(plan.get("domain_label") or "Topic Flow")
    intent_label = str(plan.get("intent_label") or "Topic flow")
    archetype = str(plan.get("archetype") or "pipeline").replace("_", " ")
    motion = esc(str(plan.get("motion") or "flow").upper())
    varied = bool(plan.get("varied"))
    style_variant = str(plan.get("style_variant") or "rounded").replace("_", " ")

    # Cards laid out dynamically for however many beats the plan has (capped 4).
    shown = labels[: max(2, min(4, scene_count))]
    card_colors = [primary, secondary, accent, primary]
    gap, margin = 18, 34
    card_w = (480 - 2 * margin - gap * (len(shown) - 1)) // max(1, len(shown))
    card_y, card_h = 330, 90
    xs = [margin + i * (card_w + gap) for i in range(len(shown))]
    cards = ""
    for i, (lbl, x, col) in enumerate(zip(shown, xs, card_colors)):
        glow = ' filter="url(#g)"' if i == 1 % max(1, len(shown)) else ""
        cards += (
            f'<g{glow}><rect x="{x}" y="{card_y}" width="{card_w}" height="{card_h}" rx="10" '
            f'fill="{esc(col)}" fill-opacity=".22" stroke="{esc(col)}"/>'
            f'<text x="{x + card_w // 2}" y="{card_y + 40}" text-anchor="middle" fill="#e8f2ff" font-size="12">{esc(lbl)}</text>'
            f'<text x="{x + card_w // 2}" y="{card_y + 62}" text-anchor="middle" fill="#a9bfd9" font-size="9">{i + 1}/{len(shown)}</text></g>'
        )
    arrows = "".join(
        f'<path d="M{xs[i] + card_w} {card_y + 45} L{xs[i + 1] - 4} {card_y + 45}" stroke="#dceaff" stroke-width="2" marker-end="url(#a)"/>'
        for i in range(len(xs) - 1)
    )
    # Frame treatment mirrors the plan's presentation variant, so a note that asks
    # for a different style visibly changes the preview frame — not just the order.
    fpad = 16
    if style_variant == "brackets":
        arm = 46
        frame = "<g>" + "".join(
            f'<path d="M{px} {py + dy * arm} L{px} {py} L{px + dx * arm} {py}" fill="none" stroke="{esc(primary)}" stroke-width="5"/>'
            for px, py, dx, dy in ((fpad, fpad, 1, 1), (480 - fpad, fpad, -1, 1), (fpad, 853 - fpad, 1, -1), (480 - fpad, 853 - fpad, -1, -1))
        ) + "</g>"
    elif style_variant == "underline":
        frame = (
            f'<rect x="{fpad}" y="{fpad}" width="{480 - 2 * fpad}" height="{853 - 2 * fpad}" rx="6" fill="none" stroke="{esc(secondary)}" stroke-width="2" stroke-opacity=".5"/>'
            f'<rect x="{fpad}" y="{fpad}" width="{480 - 2 * fpad}" height="8" fill="{esc(secondary)}"/>'
            f'<rect x="{fpad}" y="{853 - fpad - 8}" width="{480 - 2 * fpad}" height="8" fill="{esc(accent)}"/>'
        )
    elif style_variant == "panel":
        frame = (
            f'<rect x="{fpad}" y="{fpad}" width="{480 - 2 * fpad}" height="{853 - 2 * fpad}" rx="12" fill="{esc(surface)}" fill-opacity=".35"/>'
            f'<rect x="{fpad}" y="{fpad}" width="12" height="{853 - 2 * fpad}" fill="{esc(primary)}"/>'
            f'<rect x="{fpad}" y="{fpad}" width="{480 - 2 * fpad}" height="7" fill="{esc(secondary)}"/>'
        )
    else:
        frame = f'<rect x="{fpad}" y="{fpad}" width="{480 - 2 * fpad}" height="{853 - 2 * fpad}" rx="22" fill="none" stroke="{esc(primary)}" stroke-width="3" stroke-opacity=".55"/>'
    style_note = f"varied style · {style_variant} frame · new palette & motion" if varied else f"archetype · {archetype.lower()} · {style_variant} frame"
    return f'''<svg viewBox="0 0 480 853" width="100%" height="100%" preserveAspectRatio="xMidYMid slice" role="img">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{esc(bg)}"/><stop offset="0.5" stop-color="{esc(surface)}"/><stop offset="1" stop-color="#060a14"/></linearGradient>
<filter id="g"><feGaussianBlur stdDeviation="8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<marker id="a" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7 z" fill="#dceaff"/></marker>
</defs>
<rect width="480" height="853" fill="url(#bg)"/>
<g stroke="rgba(255,255,255,0.05)">{''.join(f'<line x1="{x}" y1="0" x2="{x}" y2="853"/>' for x in range(0, 481, 40))}{''.join(f'<line x1="0" y1="{y}" x2="480" y2="{y}"/>' for y in range(0, 854, 40))}</g>
{frame}
<rect x="120" y="40" width="240" height="34" rx="17" fill="{esc(surface)}" stroke="{esc(primary)}"/>
<text x="240" y="62" text-anchor="middle" fill="#cfdded" font-size="13">{status} · {scene_count} beats · 9:16</text>
<path d="M240 96 C197 150 172 178 240 228 C308 178 283 150 240 96Z" fill="{esc(secondary)}" opacity=".18"/>
{arrows}{cards}
<text x="240" y="470" text-anchor="middle" fill="#a9bfd9" font-size="12">{kicker} · motion {motion}</text>
<path d="M60 640 C150 604 200 662 240 630 S330 600 420 640" fill="none" stroke="{esc(primary)}" stroke-width="2"/>
<circle cx="240" cy="630" r="7" fill="{esc(accent)}" stroke="#fff"/><circle cx="60" cy="640" r="4" fill="{esc(primary)}"/><circle cx="420" cy="640" r="4" fill="{esc(primary)}"/>
<rect x="70" y="700" width="340" height="40" rx="10" fill="rgba(6,12,24,0.85)" stroke="rgba(255,255,255,0.14)"/>
<text x="240" y="725" text-anchor="middle" fill="#eaf2ff" font-size="13">{esc(trunc(caption, 40))}</text>
<text x="24" y="34" fill="{esc(accent)}" font-size="11">{esc(domain_label.upper())} · {esc(intent_label.upper())}</text>
<text x="24" y="828" fill="{esc(accent)}" font-size="11">NANOPRO v{APP_VERSION} · {esc(style_note.upper())}</text>
</svg>'''


def phone_html(topic: str, frame_uri: Optional[str], notes: str = "") -> str:
    inner = (
        f'<img src="{frame_uri}" alt="rendered frame"/>'
        if frame_uri
        else svg_preview(topic, notes)
    )
    return (
        '<div class="np-phone"><div class="np-notch"></div>'
        f'<div class="np-screen">{inner}</div></div>'
    )


def scene_gallery_html(
    rows: List[Dict[str, Any]],
    scene_count: int = 0,
    video_path: Optional[Path] = None,
    frames_after: Optional[float] = None,
) -> str:
    """Render every scene keyframe inside a horizontal touch-scroll rail."""
    gallery_rows = list(rows or [])
    if not gallery_rows and scene_count:
        gallery_rows = [{"title": f"Scene {idx}"} for idx in range(1, scene_count + 1)]
    if not gallery_rows:
        return '<div class="np-preview-empty">Generate and render a reel to browse all scene frames here.</div>'
    cards: List[str] = []
    for idx, row in enumerate(gallery_rows, 1):
        start = fmt(row.get("start_time"))
        start_sec = float(row.get("start_time", 0) or 0)
        end_sec = float(row.get("end_time") or (start_sec + float(row.get("duration", 0) or 0)))
        end = fmt(end_sec)
        poster_uri, video_uri = scene_preview_assets(idx, start_sec, end_sec, video_path, frames_after=frames_after)
        title = trunc(row.get("title") or f"Scene {idx}", 48)
        if video_uri:
            image = (f'<video class="np-preview-video" muted playsinline loop preload="metadata"'
                     f' poster="{poster_uri or ""}" aria-label="Scene {idx}: {esc(title)}"'
                     f' onmouseenter="this.play()" onmouseleave="this.pause();this.currentTime=0"'
                     f' ontouchstart="this.play()"><source src="{video_uri}" type="video/mp4"></video>')
        elif poster_uri:
            image = f'<img src="{poster_uri}" alt="Scene {idx}: {esc(title)}" loading="lazy" />'
        else:
            image = '<div class="np-preview-missing">Frame pending<br><small>Render the reel to populate this scene</small></div>'
        cards.append(
            f'<article class="np-preview-item">'
            f'<div class="np-preview-item-head"><strong>S{idx} · {esc(title)}</strong><span>{start}–{end}s</span></div>'
            f'<div class="np-preview-frame">{image}</div>'
            f'</article>'
        )
    return '<div class="np-preview-gallery" aria-label="All rendered scene previews">' + "".join(cards) + "</div>"


def _stem(path: Any) -> str:
    return str(path or "").split("/")[-1]


def _normalize_ui_renderer_mode(raw: str) -> str:
    val = str(raw or "").strip().lower()
    if val in {"hybrid_auto", "radial_universe", "ai_direct_code", "living_diagram", "studio_template", "html25d", "legacy_static"}:
        return val
    if val in {"html 2.5d card", "html_25d", "web_scene"}:
        return "html25d"
    if val in {"hero_card", "legacy", "pillow"}:
        return "legacy_static"
    return val


def _wireframe_thumb_svg(layout_key: str, role: str = "content", is_blender: bool = False) -> str:
    """Return a crisp 56x40 inline SVG mini-wireframe representing the scene's actual layout."""
    lk = str(layout_key or "").lower()
    accent = "#34d399" if is_blender else ("#fcd34d" if role == "hook" else ("#86efac" if role == "summary" else "#38bdf8"))
    dim = "rgba(148,163,184,0.45)"
    if "radial" in lk or "hub" in lk:
        body = (
            f'<line x1="28" y1="20" x2="12" y2="9" stroke="{accent}" stroke-width="1.3" opacity=".7"/>'
            f'<line x1="28" y1="20" x2="44" y2="9" stroke="{accent}" stroke-width="1.3" opacity=".7"/>'
            f'<line x1="28" y1="20" x2="12" y2="31" stroke="{accent}" stroke-width="1.3" opacity=".7"/>'
            f'<line x1="28" y1="20" x2="44" y2="31" stroke="{accent}" stroke-width="1.3" opacity=".7"/>'
            f'<circle cx="28" cy="20" r="6" fill="{accent}" opacity=".9"/>'
            f'<circle cx="12" cy="9" r="3" fill="#0f172a" stroke="{accent}" stroke-width="1.2"/>'
            f'<circle cx="44" cy="9" r="3" fill="#0f172a" stroke="{accent}" stroke-width="1.2"/>'
            f'<circle cx="12" cy="31" r="3" fill="#0f172a" stroke="{accent}" stroke-width="1.2"/>'
            f'<circle cx="44" cy="31" r="3" fill="#0f172a" stroke="{accent}" stroke-width="1.2"/>'
        )
    elif "bar" in lk or "metric" in lk or "prob" in lk or "perf" in lk:
        body = (
            f'<rect x="9" y="21" width="7" height="12" rx="1.5" fill="{dim}"/>'
            f'<rect x="20" y="13" width="7" height="20" rx="1.5" fill="{accent}" opacity=".75"/>'
            f'<rect x="31" y="7" width="7" height="26" rx="1.5" fill="{accent}"/>'
            f'<rect x="42" y="17" width="7" height="16" rx="1.5" fill="#a78bfa" opacity=".85"/>'
            f'<line x1="6" y1="33" x2="51" y2="33" stroke="{dim}" stroke-width="1"/>'
        )
    elif "vs" in lk or "compare" in lk or "lifecycle" in lk:
        body = (
            f'<rect x="6" y="7" width="19" height="26" rx="3" fill="#0f172a" stroke="{accent}" stroke-width="1.3"/>'
            f'<rect x="31" y="7" width="19" height="26" rx="3" fill="#0f172a" stroke="#a78bfa" stroke-width="1.3"/>'
            f'<circle cx="28" cy="20" r="4.5" fill="#f59e0b"/>'
            f'<line x1="10" y1="14" x2="21" y2="14" stroke="{dim}" stroke-width="1.6"/>'
            f'<line x1="35" y1="14" x2="46" y2="14" stroke="{dim}" stroke-width="1.6"/>'
        )
    elif "code" in lk or "sql" in lk or "terminal" in lk:
        body = (
            f'<rect x="6" y="6" width="44" height="28" rx="3" fill="#020617" stroke="{accent}" stroke-width="1.2"/>'
            f'<circle cx="11" cy="11" r="1.4" fill="#f87171"/>'
            f'<circle cx="16" cy="11" r="1.4" fill="#fbbf24"/>'
            f'<circle cx="21" cy="11" r="1.4" fill="#34d399"/>'
            f'<line x1="11" y1="18" x2="31" y2="18" stroke="{accent}" stroke-width="2" stroke-linecap="round"/>'
            f'<line x1="11" y1="23" x2="43" y2="23" stroke="#a78bfa" stroke-width="2" stroke-linecap="round"/>'
            f'<line x1="11" y1="28" x2="26" y2="28" stroke="{dim}" stroke-width="2" stroke-linecap="round"/>'
        )
    elif "stack" in lk or "security" in lk or "matrix" in lk:
        body = (
            f'<polygon points="28,5 48,13 28,20 8,13" fill="{accent}" opacity=".85"/>'
            f'<polygon points="28,13 48,20 28,27 8,20" fill="#818cf8" opacity=".68"/>'
            f'<polygon points="28,21 48,28 28,35 8,28" fill="{dim}" opacity=".65"/>'
        )
    elif "summary" in lk or "check" in lk or "cta" in lk:
        body = (
            f'<circle cx="13" cy="11" r="3" fill="{accent}"/><line x1="20" y1="11" x2="46" y2="11" stroke="{dim}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<circle cx="13" cy="20" r="3" fill="{accent}"/><line x1="20" y1="20" x2="42" y2="20" stroke="{dim}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<circle cx="13" cy="29" r="3" fill="{accent}"/><line x1="20" y1="29" x2="38" y2="29" stroke="{dim}" stroke-width="2.2" stroke-linecap="round"/>'
        )
    else:
        body = (
            f'<rect x="5" y="13" width="12" height="14" rx="2.5" fill="#0f172a" stroke="{accent}" stroke-width="1.3"/>'
            f'<rect x="22" y="13" width="12" height="14" rx="2.5" fill="#0f172a" stroke="#a78bfa" stroke-width="1.3"/>'
            f'<rect x="39" y="13" width="12" height="14" rx="2.5" fill="#0f172a" stroke="{accent}" stroke-width="1.3"/>'
            f'<line x1="17" y1="20" x2="22" y2="20" stroke="{accent}" stroke-width="1.6"/>'
            f'<line x1="34" y1="20" x2="39" y2="20" stroke="{accent}" stroke-width="1.6"/>'
        )
    tag = '<text x="51" y="37" text-anchor="end" font-size="6.5" fill="#34d399" font-weight="800">3D</text>' if is_blender else ""
    return f'<svg width="56" height="40" viewBox="0 0 56 40" xmlns="http://www.w3.org/2000/svg">{body}{tag}</svg>'


def _renderer_mode_meta(mode_key: str, use_blender: bool = False) -> Tuple[str, str, str]:
    """Return (label, subtitle, camera_system) matching the exact real renderer."""
    mk = _normalize_ui_renderer_mode(mode_key)
    if mk == "hybrid_auto":
        if use_blender:
            return (
                "🔥 Hybrid Auto-Director (Best Engine Per Scene)",
                "Blender 5.3.1 EEVEE (Hook/Outro/Metrics/VS/Security) + Radial Universe + Living Vector Diagrams",
                "Auto-Routed: 8 Blender 3D Moves + Ref5 Flythrough + 2.5D Focus",
            )
        return (
            "🔥 Hybrid Auto-Director (Best Engine Per Scene)",
            "Radial Universe (Hook/Lineage/Summary) + Living Vector Diagrams + Studio Templates",
            "Auto-Routed: Ref5 Dolly/Zoom/Pan + 2.5D Focus",
        )
    if use_blender:
        return (
            "🧊 Blender 5.3.1 EEVEE (3D Local)",
            "5 sculpted 3D layouts · Matte-Clay + Neon AgX",
            "8 True 3D Cinema Camera Moves (DoF / FPV / Crane / Whip-Pan)",
        )
    mapping = {
        "radial_universe": (
            "🌀 Radial Camera Universe (Ref5)",
            "Infinite dot-grid hub & spoke mind-map flythrough",
            "Smooth Camera Dolly / Zoom / Pan Hub → Spokes → Pull-Back",
        ),
        "ai_direct_code": (
            "🤖 AI Direct Code (Custom HTML5)",
            "Per-scene bespoke HTML5/CSS3/SVG/Canvas (Groq 120B → Claude → Gemini)",
            "Dynamic CSS/Canvas Keyframe & Camera Transforms",
        ),
        "living_diagram": (
            "🧬 Living Vector Diagrams (Studio 2.5D)",
            "Shaded 2.5D actors, traveling packets, particles & cursor ripples",
            "Focused Stage Zoom + Micro-Camera Shake",
        ),
        "studio_template": (
            "⚡ Studio Templates (Kinetic 9:16)",
            "Role-matched animated kinetic cards (spring pop, counters, typewriter)",
            "Step-by-Step Beat Reveal + Subtle Dolly",
        ),
        "html25d": (
            "🌐 HTML 2.5D Card (Playwright)",
            "AI-generated HTML/CSS/SVG/Lottie card rendered via Chromium",
            "Playwright Frame-Accurate Motion",
        ),
        "legacy_static": (
            "🖌 Legacy Static (Pillow)",
            "Classic Pillow/FFmpeg hero card + manifest overlays",
            "Ken Burns Zoom-In / Zoom-Out",
        ),
    }
    return mapping.get(mk, ("🌀 Radial Camera Universe (Ref5)", "Programmatic motion canvas", "Smooth Camera Flythrough"))


def selected_assets_html(
    timeline: Optional[Dict[str, Any]],
    active_mode: str = "",
    use_blender_3d: bool = False,
) -> str:
    """Show the real active render engine + manifest assets the current topic selected."""
    if not timeline:
        return ""
    assets = timeline.get("assets") if isinstance(timeline.get("assets"), dict) else {}
    scenes = timeline.get("scenes") or []
    vd0 = scenes[0].get("visual_data") if scenes and isinstance(scenes[0].get("visual_data"), dict) else {}
    vd0 = vd0 or {}
    meta = vd0.get("palette_meta") if isinstance(vd0.get("palette_meta"), dict) else {}
    palette_name = _stem((assets.get("palette") or {}).get("path")) or str(meta.get("name") or "—")
    bg_name = _stem((assets.get("background") or {}).get("path")) or "—"
    font = assets.get("font") if isinstance(assets.get("font"), dict) else {}
    font_name = str(font.get("name") or _stem(font.get("path")) or "—")
    motion_name = _stem(vd0.get("motion")) or "—"
    im_cat = str(vd0.get("interactive_motion_category") or "")
    im_name = (_stem(vd0.get("interactive_motion")) + (f" ({im_cat})" if im_cat else "")) if vd0.get("interactive_motion") else "—"
    brand_name = _stem(vd0.get("brand_icon")) or "—"
    ext_cats = sorted({str((s.get("visual_data") or {}).get("extended_visual_category") or "") for s in scenes if (s.get("visual_data") or {}).get("extended_visual_category")})
    sv_cats = sorted({str((s.get("visual_data") or {}).get("scene_visual_category") or "") for s in scenes if (s.get("visual_data") or {}).get("scene_visual_category")})
    caption_name = _stem(vd0.get("caption_ui")) or "—"
    icons = [str(p) for p in (vd0.get("icons") or []) if p]
    tl_mode = _normalize_ui_renderer_mode(
        active_mode
        or str(timeline.get("studio_renderer_mode") or (timeline.get("meta_director") or {}).get("studio_renderer_mode") or "radial_universe")
    )
    bl_active = bool(use_blender_3d) or any(
        bool(s.get("use_blender_3d") or (s.get("visual_data") or {}).get("use_blender_3d"))
        for s in scenes if isinstance(s, dict)
    )
    eng_label, eng_desc, cam_sys = _renderer_mode_meta(tl_mode, use_blender=bl_active)
    swatches = "".join(
        f'<span style="display:inline-block;width:14px;height:14px;border-radius:4px;'
        f'border:1px solid rgba(255,255,255,0.25);background:{esc(str(meta.get(k)))}"></span>'
        for k in ("base", "surface", "primary", "secondary", "accent") if meta.get(k)
    )
    row_style = "display:flex;justify-content:space-between;gap:10px;padding:3px 0;font-size:12px"
    ico_k = "color:#9fc1e8;font-weight:600;white-space:nowrap"
    val = "color:#e8f2ff;text-align:right;overflow-wrap:anywhere"

    def row(ico: str, label: str, value: str) -> str:
        return (f'<div style="{row_style}"><span style="{ico_k}">{ico} {esc(label)}</span>'
                f'<span style="{val}">{esc(trunc(value, 88))}</span></div>')

    box = ("background:rgba(10,20,36,0.62);border:1px solid rgba(120,160,220,0.22);"
           "border-radius:14px;padding:10px 12px;margin-bottom:10px")
    head = ("display:flex;justify-content:space-between;align-items:center;gap:10px;"
            "margin-bottom:6px;font-size:12.5px;font-weight:700;color:#cfe6ff")
    manifest_note = (
        " (used for theme/SFX/icons alongside live 3D/vector render)"
        if (bl_active or tl_mode in {"radial_universe", "ai_direct_code", "living_diagram", "studio_template"})
        else ""
    )
    return (
        f'<div style="{box}"><div style="{head}">◍ Active Render Blueprint &amp; Selected Assets · manifest v3.0'
        f'<span style="display:inline-flex;gap:4px">{swatches}</span></div>'
        + f'<div style="background:rgba(56,189,248,0.09);border:1px solid rgba(56,189,248,0.28);border-radius:10px;padding:6px 9px;margin-bottom:6px;font-size:12px">'
        + f'<b style="color:#eaf6ff">{esc(eng_label)}</b> <span style="color:#9fc1e8">· {esc(eng_desc)}</span><br>'
        + f'<span style="color:#7fd4ff;font-size:11px">🎥 Camera System: {esc(cam_sys)}</span></div>'
        + row("◐", "Theme palette", palette_name + manifest_note)
        + row("▦", "Background", bg_name)
        + row("T", "Font", font_name)
        + row("✧", "3D / Process Motion", f"{motion_name} · {im_name}")
        + row("🏷", "Brand & Visuals", f"{brand_name} · " + ", ".join((sv_cats + ext_cats)[:5]) if (sv_cats or ext_cats) else brand_name)
        + row("▭", "Caption UI", caption_name)
        + row("◈", "Node icons", f"{len(icons)} · " + ", ".join(_stem(p) for p in icons) if icons else "—")
        + "</div>"
    )


def storyboard_html(
    rows: List[Dict[str, Any]],
    active_mode: str = "",
    use_blender_3d: bool = False,
    topic: str = "",
) -> str:
    if not rows:
        return '<div class="np-empty">No blueprint yet — enter a topic and click <b>Generate AI Video Blueprint</b>.</div>'
    icons = {
        "hook": "🪝", "content": "◆", "summary": "✅",
    }
    total_rows = len(rows)
    out: List[str] = ['<div class="np-story">']
    for idx_0, r in enumerate(rows):
        idx_1 = idx_0 + 1
        end = r.get("end_time") or (float(r.get("start_time", 0)) + float(r.get("duration", 0)))
        role = str(r.get("role") or "content")
        ico = icons.get(role, "◆")
        if "test" in (str(r.get("title", "")) + str(r.get("visual_type", ""))).lower():
            ico = "🧪"
        repo_label = str(r.get("repository_source") or "").strip()
        repo_asset = str(r.get("repository_asset_path") or "").strip()
        repo_status = str(r.get("repository_asset_status") or "").strip()
        repo_kind = "3D" if str(r.get("repository_asset_kind") or "").lower() == "3d" else "2D"
        if repo_status == "native_fallback":
            repo_line = (
                '<div class="np-scene-repo"><span class="np-repo-badge">TOPIC MATCH</span> '
                f'<b>NanoPro scene retained</b> · {esc(trunc(r.get("repository_asset_error") or "No relevant repository art found", 120))}</div>'
            )
        elif repo_label or repo_asset:
            repo_line = (
                f'<div class="np-scene-repo">'
                f'<span class="np-repo-badge">SOURCE REPO</span> '
                f'<b>{esc(repo_label or "Repository asset not selected")}</b>'
                f' <span class="np-repo-kind np-repo-kind-{repo_kind.lower()}">{repo_kind}</span>'
                f' <span class="np-repo-kind">FIT {int(r.get("repository_asset_match_score") or 0)}</span>'
                + (f' <span class="np-repo-asset">ASSET <code>{esc(repo_asset)}</code></span>' if repo_asset else "")
                + "</div>"
            )
        else:
            repo_line = ""

        _title = esc(str(r.get("title") or "").replace("\n", " "))
        _subtitle = str(r.get("subtitle") or "").strip()
        _narr = esc(trunc(r.get("narration"), 160)).replace("\n", " ")

        # Resolve the REAL engine, layout & camera move that will execute for this scene
        _raw_req_mode = _normalize_ui_renderer_mode(active_mode or str(r.get("studio_renderer_mode") or ""))
        _hybrid_reason = str(r.get("hybrid_route_reason") or "").strip()
        if _raw_req_mode == "hybrid_auto":
            try:
                from core.hybrid_director import choose_hybrid_scene_route

                _hr_ui = choose_hybrid_scene_route(
                    {"title": r.get("title"), "role": role, "visual_data": r},
                    idx_0, max(1, total_rows), blender_connected=bool(use_blender_3d),
                )
                _sc_mode = _hr_ui["mode"]
                _sc_bl = bool(_hr_ui["use_blender_3d"])
                _bl_layout = _hr_ui["blender_layout"] or str(r.get("blender_layout") or "").strip()
                _bl_cam = _hr_ui["blender_camera"] or str(r.get("blender_camera") or "").strip()
                _diag_mode = _hr_ui["diagram_mode"] or str(r.get("diagram_mode") or "").strip()
                _tpl_name = _hr_ui["template_name"] or str(r.get("template_name") or "").strip()
                _hybrid_reason = _hr_ui["reason"]
            except Exception:
                _sc_mode = str(r.get("studio_renderer_mode") or "radial_universe")
                _sc_bl = bool(use_blender_3d) or bool(r.get("use_blender_3d"))
                _bl_layout = str(r.get("blender_layout") or "").strip()
                _bl_cam = str(r.get("blender_camera") or "").strip()
                _diag_mode = str(r.get("diagram_mode") or "").strip()
                _tpl_name = str(r.get("template_name") or "").strip()
        else:
            _sc_mode = _raw_req_mode
            _sc_bl = bool(use_blender_3d) or bool(r.get("use_blender_3d"))
            _bl_layout = str(r.get("blender_layout") or "").strip()
            _bl_cam = str(r.get("blender_camera") or "").strip()
            _diag_mode = str(r.get("diagram_mode") or "").strip()
            _tpl_name = str(r.get("template_name") or "").strip()
        if _sc_bl and (not _bl_layout or not _bl_cam):
            try:
                from core.blender_engine import choose_blender_camera_move, choose_blender_layout

                _synth = {"title": r.get("title"), "role": role, "visual_data": r}
                _bl_layout = _bl_layout or choose_blender_layout(_synth, idx_0)
                _bl_cam = _bl_cam or choose_blender_camera_move(_synth, idx_0)
            except Exception:
                _bl_layout = _bl_layout or "radial_3d_flythrough"
                _bl_cam = _bl_cam or "fly_through_tunnel"

        if _sc_mode == "studio_template" and not _tpl_name:
            try:
                from core.studio_templates import choose_studio_template

                _tpl_name = choose_studio_template({"title": r.get("title"), "role": role, "visual_data": r}, idx_1, max(1, total_rows), topic=topic)
            except Exception:
                _tpl_name = "pipeline_flow"

        if _sc_mode == "living_diagram" and not _diag_mode:
            try:
                from core.living_diagram_engine import _extract_actors_and_edges, _extract_code, _extract_metrics, _pick_mode

                _sc_stub = {"title": r.get("title"), "role": role, "visual_data": r}
                _actors, _ = _extract_actors_and_edges(_sc_stub, r)
                _diag_mode = _pick_mode(_sc_stub, r, _actors, _extract_code(r), _extract_metrics(r))
            except Exception:
                _diag_mode = "living_flow"

        _radial_focus = str(r.get("radial_focus") or "").strip() or (
            "Center Hub → Hero Overview" if idx_1 == 1 or role == "hook"
            else ("Full Map Pull-Back → Summary" if idx_1 == total_rows or role in {"summary", "cta", "takeaway"}
            else f"Spoke #{idx_1 - 1} Zoom/Pan Focus")
        )

        _card_model_raw = str(r.get("visual_mode") or r.get("visual_type") or "auto").strip() or "auto"
        _has_ai_html_scene = bool(r.get("has_ai_html")) or bool(
            str((r.get("visual_data") or {}).get("html") or (r.get("visual_data") or {}).get("web_code") or
                (r.get("html_card_data") or {}).get("html") or "").strip()
            if isinstance(r.get("visual_data"), dict) or isinstance(r.get("html_card_data"), dict)
            else False
        )

        def _pill(txt: str, bg: str, fg: str, bdr: str) -> str:
            return (
                f'<span style="display:inline-block;background:{bg};border:1px solid {bdr};'
                f'border-radius:6px;padding:1px 7px;font-size:10px;color:{fg};font-weight:600;margin:0 4px 2px 0">'
                f'{esc(txt)}</span>'
            )

        if _sc_bl:
            _card_model_display = f"🧊 Blender 5.3.1 EEVEE · {_bl_layout}"
            _card_model_badge = _pill(f"🎥 cam: {_bl_cam}", "rgba(16,185,129,0.16)", "#34d399", "rgba(52,211,153,0.45)")
            _active_layout_txt = _bl_layout
            _active_cam_txt = f"Blender 3D · {_bl_cam}"
        elif _sc_mode == "radial_universe":
            _card_model_display = "🌀 Radial Camera Universe"
            _card_model_badge = _pill(f"Ref5 Flythrough · {_radial_focus}", "rgba(56,189,248,0.15)", "#38bdf8", "rgba(56,189,248,0.42)")
            _active_layout_txt = f"radial_universe ({_radial_focus})"
            _active_cam_txt = "Continuous Dolly / Zoom / Pan"
        elif _sc_mode == "ai_direct_code":
            _card_model_display = "🤖 AI Direct Code"
            _card_model_badge = _pill("Groq 120B → Claude → Gemini · Bespoke HTML5", "rgba(168,85,247,0.16)", "#d8b4fe", "rgba(168,85,247,0.42)")
            _active_layout_txt = "ai_direct_code (custom per-scene)"
            _active_cam_txt = "Custom CSS/Canvas Camera Motion"
        elif _sc_mode == "living_diagram":
            _card_model_display = f"🧬 Living Vector Diagram · {_diag_mode}"
            _card_model_badge = _pill("Studio 2.5D · Particles + Actors", "rgba(20,184,166,0.16)", "#5eead4", "rgba(45,212,191,0.42)")
            _active_layout_txt = f"living_diagram ({_diag_mode})"
            _active_cam_txt = f"Focused Stage Zoom · {r.get('camera_zoom') or 'zoom_in'}"
        elif _sc_mode == "studio_template":
            _card_model_display = f"⚡ Studio Template · {_tpl_name}"
            _card_model_badge = _pill("Kinetic 9:16 Reveal", "rgba(245,158,11,0.15)", "#fcd34d", "rgba(245,158,11,0.42)")
            _active_layout_txt = f"studio_template ({_tpl_name})"
            _active_cam_txt = f"Step Reveal + {r.get('camera_zoom') or 'zoom_in'}"
        elif _sc_mode == "html25d" or _has_ai_html_scene:
            _card_model_display = "🌐 HTML 2.5D Card"
            _card_model_badge = _pill("Playwright Render", "rgba(56,189,248,0.15)", "#38bdf8", "rgba(56,189,248,0.4)")
            _active_layout_txt = str(r.get("layout") or r.get("visual_type") or _card_model_raw)
            _active_cam_txt = str(r.get("camera_zoom") or "zoom_in")
        else:
            _card_model_display = _card_model_raw.replace("_", " ").title()
            _card_model_badge = _pill(f"🖌 Legacy Pillow · {_card_model_raw}", "rgba(148,163,184,0.1)", "#94a3b8", "rgba(148,163,184,0.28)")
            _active_layout_txt = str(r.get("layout") or r.get("visual_type") or _card_model_raw)
            _active_cam_txt = str(r.get("camera_zoom") or "zoom_in")

        _card_model_line = (
            f'<div class="np-scene-line"><span class="np-k">▦ Card / Visual Model:</span> '
            f'<span><b style="color:#eef6ff">{esc(_card_model_display)}</b> {_card_model_badge}</span></div>\n'
        )

        # ---- Detailed VISUAL PLAN mini-blueprint box ----
        _intent = str(r.get("scene_intent") or role).strip()
        _grammar = str(r.get("visual_grammar") or r.get("visual_type") or "").strip()
        _brief = str(r.get("semantic_visual_brief") or "").strip()
        _blocks = [str(b).strip() for b in (r.get("blocks") or []) if str(b).strip()]
        _flow = r.get("data_flow") if isinstance(r.get("data_flow"), dict) else {}
        _flow_nodes = [n for n in (_flow.get("nodes") or []) if isinstance(n, dict)]
        _flow_edges = [e for e in (_flow.get("edges") or []) if isinstance(e, dict)]
        _metrics = [m for m in (r.get("metrics") or []) if isinstance(m, dict)]
        _code_line = str(r.get("code_line") or "").strip()
        _beats = [b for b in (r.get("beats") or []) if isinstance(b, dict)]
        _alert_popup = r.get("alert_popup") if isinstance(r.get("alert_popup"), dict) else {}
        _alert_badge = str(r.get("alert_badge") or "").strip()
        _pmeta = r.get("palette_meta") if isinstance(r.get("palette_meta"), dict) else {}
        _sw = "".join(
            f'<span title="{esc(k)}: {esc(str(_pmeta[k]))}" style="display:inline-block;width:10px;height:10px;'
            f'border-radius:3px;border:1px solid rgba(255,255,255,0.28);background:{esc(str(_pmeta[k]))};margin-right:2px"></span>'
            for k in ("primary", "secondary", "accent") if _pmeta.get(k)
        )

        _vp_parts: List[str] = []
        # 1) Route / Grammar / Layout / Camera chips
        _vp_parts.append(
            '<div style="margin-bottom:4px">'
            + _pill(f"INTENT: {_intent}", "rgba(59,130,246,0.16)", "#93c5fd", "rgba(59,130,246,0.35)")
            + (_pill(f"GRAMMAR: {_grammar}", "rgba(139,92,246,0.16)", "#c4b5fd", "rgba(139,92,246,0.35)") if _grammar else "")
            + _pill(f"LAYOUT: {_active_layout_txt}", "rgba(14,165,233,0.14)", "#7dd3fc", "rgba(14,165,233,0.32)")
            + (_pill(f"🔥 {_hybrid_reason}", "rgba(251,146,60,0.16)", "#fdba74", "rgba(251,146,60,0.38)") if _hybrid_reason else "")
            + _pill(f"CAM: {_active_cam_txt}", "rgba(16,185,129,0.14)", "#6ee7b7", "rgba(16,185,129,0.32)")
            + "</div>"
        )
        # 2) Full concept brief + subtitle
        if _brief or _subtitle:
            _concept_html = (
                (f'<div style="color:#e6f0ff;font-size:11.5px;line-height:1.45;margin-bottom:4px"><b>Concept:</b> {esc(_brief)}</div>' if _brief else "")
                + (f'<div style="color:#9fc1e8;font-size:11px;margin-bottom:4px"><b>Subtitle / Hook Line:</b> {esc(_subtitle)}</div>' if _subtitle else "")
            )
            _vp_parts.append(_concept_html)
        # 3) On-screen actors / flow / blocks / metrics / code / alerts
        if _flow_nodes:
            _node_map = {str(n.get("id") or ""): str(n.get("label") or n.get("title") or n.get("id") or "") for n in _flow_nodes}
            if _flow_edges:
                _edge_strs = [
                    f"{_node_map.get(str(e.get('from') or ''), str(e.get('from') or ''))}"
                    f" → {_node_map.get(str(e.get('to') or ''), str(e.get('to') or ''))}"
                    + (f" ({e.get('label') or e.get('kind')})" if (e.get("label") or e.get("kind")) else "")
                    for e in _flow_edges[:5]
                ]
                _flow_txt = "  |  ".join(_edge_strs)
            else:
                _flow_txt = " → ".join(str(n.get("label") or n.get("title") or "") for n in _flow_nodes[:6])
            _vp_parts.append(
                f'<div style="font-size:11px;color:#cbd5e1;margin-bottom:4px"><b style="color:#7fd4ff">Flow / Actors ({len(_flow_nodes)} nodes):</b> {esc(_flow_txt)}</div>'
            )
        elif _blocks:
            _b_chips = "".join(_pill(b, "rgba(255,255,255,0.06)", "#e2e8f0", "rgba(148,163,184,0.28)") for b in _blocks[:4])
            _vp_parts.append(f'<div style="font-size:11px;margin-bottom:4px"><b style="color:#7fd4ff">On-Screen Nodes:</b> {_b_chips}</div>')
        if _metrics:
            _m_chips = "".join(
                _pill(
                    f"{m.get('label', '')}: {m.get('value', '')}{m.get('unit', '')}",
                    "rgba(245,158,11,0.14)", "#fde68a", "rgba(245,158,11,0.34)",
                )
                for m in _metrics[:4]
            )
            _vp_parts.append(f'<div style="font-size:11px;margin-bottom:4px"><b style="color:#fcd34d">Metrics:</b> {_m_chips}</div>')
        if _code_line and not str(_code_line).lower().endswith(".svg"):
            _vp_parts.append(
                f'<div style="font-size:10.5px;margin-bottom:4px;font-family:monospace;background:rgba(2,6,23,0.65);'
                f'border:1px solid rgba(56,189,248,0.25);border-radius:6px;padding:3px 7px;color:#7dd3fc">'
                f'💻 {esc(_code_line[:120])}</div>'
            )
        if _alert_popup.get("title") or _alert_badge:
            _al_txt = f"{_alert_popup.get('title', '')} — {_alert_popup.get('detail', '')}".strip(" —") if _alert_popup.get("title") else _alert_badge
            _vp_parts.append(
                f'<div style="font-size:10.5px;margin-bottom:4px">'
                + _pill(f"⚠ ALERT: {_al_txt}", "rgba(239,68,68,0.15)", "#fca5a5", "rgba(239,68,68,0.38)")
                + "</div>"
            )
        # 4) Beat-by-beat animation sync plan
        if _beats:
            _b_rows = []
            for bi, bt in enumerate(_beats[:4], 1):
                _act = str(bt.get("action") or "highlight").upper()
                _call = str(bt.get("callout_text") or "").strip()
                _trig = str(bt.get("trigger_text") or "").strip()
                _line = f"<b style='color:#93c5fd'>B{bi} [{esc(_act)}]</b>"
                if _call:
                    _line += f" {esc(_call)}"
                if _trig:
                    _line += f" <span style='color:#7f93b3'>on “{esc(trunc(_trig, 42))}”</span>"
                _b_rows.append(_line)
            _vp_parts.append(
                '<div style="font-size:10.5px;color:#cbd5e1;line-height:1.45;border-top:1px solid rgba(148,163,184,0.16);padding-top:4px;margin-top:2px">'
                '<b style="color:#a5b4fc">Animation Beats:</b> ' + " · ".join(_b_rows) + "</div>"
            )
        # 5) Swatches + SFX + motion footer
        _vp_parts.append(
            f'<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:10.5px;color:#8fa6c8;'
            f'border-top:1px solid rgba(148,163,184,0.14);padding-top:4px;margin-top:4px">'
            + (f'<span>{_sw} palette</span>' if _sw else "")
            + f'<span>♪ SFX: <b style="color:#e2e8f0">{esc(r.get("sfx_cue") or "whoosh")}</b></span>'
            + f'<span>✧ Motion: <b style="color:#e2e8f0">{esc(_stem(r.get("motion")) or "—")}</b></span>'
            + f'<span>▭ Caption UI: <b style="color:#e2e8f0">{esc(_stem(r.get("caption_ui")) or "—")}</b></span>'
            + f'<span>◈ {len(r.get("icons") or [])} icons</span>'
            + (f'<span>Style: <b style="color:#e2e8f0">{esc(r.get("style_variant"))}</b></span>' if r.get("style_variant") else "")
            + '</div>'
        )
        visual_plan_line = (
            '<div style="background:rgba(15,23,42,0.58);border:1px solid rgba(99,149,219,0.22);'
            'border-radius:10px;padding:7px 9px;margin:4px 0 5px">'
            '<div style="font-size:10px;font-weight:700;letter-spacing:0.6px;color:#7fd4ff;margin-bottom:4px">VISUAL PLAN</div>'
            + "".join(_vp_parts)
            + '</div>'
        )

        _thumb_svg = _wireframe_thumb_svg(_active_layout_txt + " " + _grammar, role=role, is_blender=_sc_bl)
        out.append(
            f'<div class="np-scene">\n'
            f'<div class="np-thumb" style="padding:2px">{_thumb_svg}</div>\n'
            f'<div class="np-scene-info">\n'
            f'<div class="np-scene-title">SCENE {esc(r.get("scene_id"))} ({fmt(r.get("start_time"))}-{fmt(end)}s): {_title} '
            f'<span class="np-role np-role-{esc(role)}">{esc(role)}</span></div>\n'
            f'<div class="np-scene-line"><span class="np-k">⏱ {fmt(r.get("start_time"))}-{fmt(end)}s</span> '
            f'<span class="np-k">🎙 Voiceover:</span> <span>{_narr}</span></div>\n'
            f'{_card_model_line}'
            f'{visual_plan_line}'
            f'{repo_line}'
            f'</div>\n</div>'
        )
    out.append("</div>")
    return "".join(out)


def _rebalance_timeline_rows(tl: Dict[str, Any]) -> Dict[str, Any]:
    """Recompute scene_id, start_time, end_time, total_duration_sec & storyboard after edits."""
    if not isinstance(tl, dict):
        return tl
    scenes = [dict(sc) for sc in (tl.get("scenes") or []) if isinstance(sc, dict)]
    cursor = 0.0
    for idx, sc in enumerate(scenes, 1):
        dur = max(1.0, float(sc.get("duration") or sc.get("audio_duration_sec") or 2.8))
        sc["scene_id"] = idx
        sc["start_time"] = round(cursor, 2)
        sc["duration"] = round(dur, 2)
        sc["audio_duration_sec"] = round(dur, 2)
        sc["end_time"] = round(cursor + dur, 2)
        cursor += dur
    tl["scenes"] = scenes
    tl["total_duration_sec"] = round(cursor, 2)
    tl["storyboard"] = scene_storyboard(tl)
    return tl


def timeline_html(rows: List[Dict[str, Any]]) -> str:
    """Render a scrollable, aligned 9-layer creator timeline on one shared time scale."""
    labels = "".join(
        f'<div class="np-tl-label"><span class="np-lic">{ico}</span>{esc(name)}</div>' for ico, name in TIMELINE_LANES
    )
    if not rows:
        empty_lanes = "".join(
            '<div class="np-lane"><div class="np-block np-b-empty" style="left:0;width:100%">'
            f'{esc(name)} · waiting for blueprint</div></div>'
            for _, name in TIMELINE_LANES
        )
        return f'''<div class="np-timeline" role="region" aria-label="NanoPro editorial timeline">
  <div class="np-timeline-top"><div><span class="np-tl-title">Timeline</span><span class="np-tl-subtitle">Blueprint Empty · 0 scenes · click Generate AI Video Blueprint</span></div>
    <div class="np-tl-legend"><span class="np-lg"><i style="background:#fb7185"></i>Hook</span><span class="np-lg"><i style="background:#38bdf8"></i>Content</span><span class="np-lg"><i style="background:#34d399"></i>Summary</span><span class="np-lg"><i style="background:#a855f7"></i>Model</span><span class="np-lg"><i style="background:#f59e0b"></i>Code</span></div>
  </div>
  <div class="np-timeline-scroll"><div class="np-tl-grid">
    <div class="np-tl-labels"><div class="np-tl-scene-label">SCENES</div>{labels}</div>
    <div class="np-tl-trackwrap">
      <div class="np-tl-ruler"><div class="np-tick" style="left:0%"></div><div class="np-tlabel" style="left:0%">0s</div><div class="np-tick" style="left:50%"></div><div class="np-tlabel" style="left:50%">15s</div><div class="np-tick" style="left:100%"></div><div class="np-tlabel" style="left:100%">30s</div></div>
      <div class="np-tl-scenes"><div class="np-scene-segment" style="left:0%;width:100%;--scene-color:#38bdf8"><span>⏳ Generate AI Video Blueprint in the left sidebar to populate & edit scenes</span></div></div>
      <div class="np-tl-tracks">{empty_lanes}</div>
    </div>
  </div></div>
</div>'''

    def scene_times(row: Dict[str, Any]) -> Tuple[float, float, float]:
        start = max(0.0, float(row.get("start_time", 0) or 0))
        duration = max(0.1, float(row.get("duration", 0) or 0))
        end = float(row.get("end_time", start + duration) or (start + duration))
        end = max(start, end)
        return start, end, max(duration, end - start)

    timing = [scene_times(r) for r in rows]
    total = max((end for _, end, _ in timing), default=0.0) or 1.0
    step = 5 if total <= 30 else (10 if total <= 90 else 20)
    ruler = ""
    t = 0.0
    while t <= total + 0.001:
        left = (t / total) * 100
        ruler += f'<div class="np-tick" style="left:{left:.2f}%"></div><div class="np-tlabel" style="left:{left:.2f}%">{int(t)}s</div>'
        t += step

    def blk(r: Dict[str, Any], cls: str, label: str, idx: int) -> str:
        start, _, duration = timing[idx]
        l = (start / total) * 100
        w = max(2.2, (duration / total) * 100)
        title = f"Scene {idx + 1}: {r.get('title', 'Untitled')} ({label}) · {start:.2f}s–{start + duration:.2f}s"
        return f'<div class="np-block {cls}" title="{esc(title)}" aria-label="{esc(title)}" style="left:{l:.2f}%;width:{w:.2f}%">{esc(trunc(label, 22))}</div>'

    role_colors = {"hook": "#fb7185", "content": "#38bdf8", "summary": "#34d399", "cta": "#f59e0b"}

    def scene_label(r: Dict[str, Any], idx: int) -> str:
        return f"S{idx + 1} · {trunc(r.get('title') or 'Untitled', 20)}"

    scene_strip = "".join(
        f'<div class="np-scene-segment" title="{esc(scene_label(r, i))}" '
        f'style="left:{(timing[i][0] / total) * 100:.2f}%;width:{max(2.2, (timing[i][2] / total) * 100):.2f}%;--scene-color:{role_colors.get(str(r.get("role", "content")).lower(), "#818cf8")}">'
        f'<span>{esc(scene_label(r, i))}</span></div>'
        for i, r in enumerate(rows)
    )
    scene_boundaries = "".join(
        f'<div class="np-scene-boundary" style="left:{(start / total) * 100:.2f}%" title="Scene {i + 1} starts at {start:.2f}s"></div>'
        for i, (start, _, _) in enumerate(timing)
    )

    def _zoom_lbl(r: Dict[str, Any], idx: int) -> str:
        z = str(r.get("camera_zoom") or ("zoom_in" if idx % 2 == 0 else "zoom_out")).replace("_", " ").title()
        return f"{'🔍' if 'In' in z else '🔎'} {z}"

    def _model_lbl(r: Dict[str, Any]) -> str:
        vm = str(r.get("visual_mode") or "").strip()
        vt = str(r.get("visual_type") or "").strip()
        return (vm if vm and vm != "auto" else vt) or ((r.get("blocks") or [r.get("title", "")])[0])

    lanes: List[str] = []
    # Layer 0: Camera & Zoom
    lanes.append('<div class="np-lane">' + "".join(blk(r, "np-b-cam", _zoom_lbl(r, i), i) for i, r in enumerate(rows)) + "</div>")
    # Layer 1: Ambient Dark BG
    lanes.append('<div class="np-lane">' + "".join(blk(r, "np-b-bg", _stem(r.get("background")) or "Obsidian Dark", i) for i, r in enumerate(rows)) + "</div>")
    # Layer 2A: Brand & Card Model
    lanes.append('<div class="np-lane">' + "".join(blk(r, "np-b-assets", _model_lbl(r), i) for i, r in enumerate(rows)) + "</div>")
    # Layer 2B: Icons & 3D Props
    lanes.append('<div class="np-lane">' + "".join(blk(r, "np-b-props", (_stem(r.get("clay_sprite")) or f"{len(r.get('icons') or [])} icons"), i) for i, r in enumerate(rows)) + "</div>")
    # Layer 3: Motion & VFX
    lanes.append('<div class="np-lane">' + "".join(blk(r, "np-b-motion", _stem(r.get("motion")) or "✦ VFX", i) for i, r in enumerate(rows)) + "</div>")
    # Layer 4: Code, Callout & Alert
    lanes.append('<div class="np-lane">' + "".join(blk(r, "np-b-code", r.get("alert_badge") or r.get("code_line") or "</>", i) for i, r in enumerate(rows)) + "</div>")
    # Layer 5: Word-Sync Captions
    lanes.append('<div class="np-lane">' + "".join(blk(r, "np-b-caption", r.get("subtitle") or r.get("title", ""), i) for i, r in enumerate(rows)) + "</div>")
    # Audio: Creator Voiceover (per-scene word + duration blocks)
    lanes.append('<div class="np-lane">' + "".join(
        blk(r, "np-wave-voice-blk", f"🎙 {len(str(r.get('narration') or '').split())}w · {timing[i][2]:.1f}s", i)
        for i, r in enumerate(rows)
    ) + "</div>")
    # Audio: Micro-SFX & BGM
    lanes.append('<div class="np-lane">' + "".join(
        blk(r, "np-wave-sfx-blk", f"♪ {r.get('sfx_cue') or 'pop'}", i)
        for i, r in enumerate(rows)
    ) + "</div>")

    total_scenes = len(rows)
    avg_duration = (sum(duration for _, _, duration in timing) / total_scenes) if total_scenes else 0.0
    total_words = sum(len(str(r.get("narration") or "").split()) for r in rows)
    return f'''<div class="np-timeline" role="region" aria-label="NanoPro editorial timeline">
  <div class="np-timeline-top"><div><span class="np-tl-title">Timeline</span><span class="np-tl-subtitle">{total_scenes} scenes · {total:.1f}s · avg {avg_duration:.1f}s · {total_words} words</span></div>
    <div class="np-tl-legend"><span class="np-lg"><i style="background:#fb7185"></i>Hook</span><span class="np-lg"><i style="background:#38bdf8"></i>Content</span><span class="np-lg"><i style="background:#34d399"></i>Summary</span><span class="np-lg"><i style="background:#a855f7"></i>Model</span><span class="np-lg"><i style="background:#f59e0b"></i>Code/Alert</span></div>
  </div>
  <div class="np-timeline-scroll"><div class="np-tl-grid">
    <div class="np-tl-labels"><div class="np-tl-scene-label">SCENES</div>{labels}</div>
    <div class="np-tl-trackwrap">
      <div class="np-tl-ruler">{ruler}</div>
      <div class="np-tl-scenes">{scene_strip}</div>
      <div class="np-tl-tracks">{scene_boundaries}{''.join(lanes)}</div>
    </div>
  </div></div>
</div>'''


def assets_tree_html(manifest: Dict[str, Any]) -> str:
    folders = manifest_folders(manifest)
    assets = manifest.get("assets", [])
    category_meta = manifest.get("categories") if isinstance(manifest.get("categories"), dict) else {}
    out: List[str] = ['<div class="np-tree">']
    for f in folders:
        items = [a for a in assets if asset_kind(a) == f.get("kind")]
        meta = category_meta.get(f.get("kind"), {}) if isinstance(category_meta, dict) else {}
        indexed_count = meta.get("count_expected") if isinstance(meta, dict) else None
        try:
            indexed_count = int(indexed_count)
        except (TypeError, ValueError):
            indexed_count = len(items)
        count_label = str(indexed_count) if indexed_count == len(items) else f"{indexed_count:,} indexed · {len(items)} shown"
        rows = "".join(
            f'<div class="np-tree-item"><span class="np-ic">{"T" if asset_kind(a) == "fonts" else "•"}</span>{esc(asset_name(a))}</div>'
            for a in items[:40]
        )
        open_attr = " open" if f.get("id") in ("icons", "3d_motion") else ""
        out.append(
            f'<details class="np-tree-folder"{open_attr}><summary><span class="np-caret">▶</span>'
            f'<span class="np-ic">{esc(f.get("icon", "▸"))}</span>{esc(f.get("label"))}'
            f'<span class="np-chip-mini" title="Full manifest count; only bounded samples are rendered below">{esc(count_label)}</span></summary><div class="np-tree-items">{rows}</div></details>'
        )
    out.append("</div>")
    return "".join(out)


def asset_grid_html(assets: List[Dict[str, Any]], limit: int = 48) -> str:
    if not assets:
        return '<div class="np-empty">No assets match the search.</div>'
    out: List[str] = ['<div class="np-grid">']
    for a in assets[:limit]:
        path = a.get("path", "")
        thumb = KIND_GLYPHS.get(asset_kind(a), "▦")
        if path.endswith(".svg"):
            try:
                svg = (BASE_DIR / "assets" / path).read_text(encoding="utf-8")
                if len(svg) < 24000:
                    thumb = svg
            except Exception:
                pass
        tags = "".join(f'<span class="np-tag">{esc(t)}</span>' for t in asset_tags(a)[:3])
        out.append(
            f'<div class="np-tile"><div class="np-tile-thumb">{thumb}</div>'
            f'<div class="np-tile-name">{esc(asset_name(a))}</div><div class="np-tags">{tags}</div>'
            f'<div class="np-tile-path">{esc(path)}</div></div>'
        )
    out.append("</div>")
    return "".join(out)


def engine_status_html(
    export_fps: int,
    out_w: int,
    out_h: int,
    scenes: int,
    mode: str = "",
    encoder_label: str = "",
    pacing_label: str = "",
    voice_text: str = "",
    planned_sec: float = 0.0,
) -> str:
    fps_value = f"{out_w}x{out_h} @ {export_fps} FPS" + (f" · {mode}" if mode else "")
    scene_text = (
        f"{scenes} dynamic scenes ({planned_sec:.1f}s)"
        if scenes and planned_sec > 0
        else (f"{scenes} dynamic scenes" if scenes else "Waiting for blueprint")
    )
    rows = [
        ("🎞 Output Target", fps_value),
        ("⚡ Encoder", encoder_label or "FFmpeg H.264"),
        ("⏱ Pacing", pacing_label or "Dynamic Auto"),
        ("▦ Scenes", scene_text),
    ]
    if voice_text:
        rows.append(("🎙 Voice", voice_text))
    return '<div class="np-status">' + "".join(
        f'<div class="np-status-row"><span class="np-s-key">{esc(k)}</span><span class="np-s-val">{esc(v)}</span></div>'
        for k, v in rows
    ) + "</div>"


def monitor_snapshot(timeline: Optional[Dict[str, Any]], result: Optional[Dict[str, Any]], logs: List[str]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Build a lightweight observability snapshot from the live blueprint."""
    scenes = list((timeline or {}).get("scenes") or [])
    rows: List[Dict[str, Any]] = []
    key_terms = ("oom", "partition", "index", "retry", "reconcile", "dlq", "watermark", "cache")
    semantic_modes: List[str] = []
    total_duration = 0.0
    beat_total = 0
    sync_terms = 0
    warnings = 0
    for idx, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            continue
        vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
        duration = float(scene.get("audio_duration_sec") or scene.get("duration") or 0.0)
        beats = scene.get("beats") if isinstance(scene.get("beats"), list) else []
        narration = str(scene.get("narration") or "")
        semantic = str((vd.get("semantic_visual") or {}).get("mode") or vd.get("layout") or "generic")
        semantic_modes.append(semantic)
        total_duration += duration
        beat_total += len(beats)
        sync_hit = bool(narration.strip()) and bool(scene.get("word_timestamps") or scene.get("words") or len(beats) >= 2)
        sync_terms += int(sync_hit)
        scene_warning = duration < 1.3 or duration > 14.0 or not narration.strip() or len(beats) < 2
        warnings += int(scene_warning)
        rows.append({
            "Scene": idx,
            "Duration": f"{duration:.2f}s",
            "Beats": len(beats),
            "Mode": semantic,
            "Voice": "synced" if sync_hit else "pending",
            "Health": "warning" if scene_warning else "ready",
        })
    snapshot = {
        "scenes": len(scenes),
        "duration": total_duration,
        "density": (len(scenes) / (total_duration / 30.0)) if total_duration else 0.0,
        "beats": beat_total,
        "avg_beats": beat_total / max(1, len(scenes)),
        "sync": sync_terms / max(1, len(scenes)),
        "warnings": warnings,
        "semantic": len(set(semantic_modes)),
        "last_log": (logs or ["Waiting for activity…"])[-1],
        "render": "complete" if result else "idle",
    }
    return snapshot, rows


# ---------------------------------------------------------------------------
# Voice helpers
# ---------------------------------------------------------------------------
def edge_voice_pool(lang_label: str, mode_label: str) -> List[Dict[str, Any]]:
    catalog = list(VOICE_CATALOG.get("edge_tts", []))
    l_key = "all" if lang_label == "All" else ("hindi" if "Hindi" in lang_label else ("marathi" if "Marathi" in lang_label else "english"))
    g_key = "all" if mode_label == "All" else ("dual" if "Dual" in mode_label else ("male" if "Male" in mode_label else "female"))
    filtered = [
        v for v in catalog
        if (l_key == "all" or v.get("lang") == l_key) and (g_key == "all" or v.get("gender") == g_key)
    ] or catalog

    def prio(v: Dict[str, Any]) -> Tuple[int, str]:
        vid = str(v.get("id") or "")
        if vid == "hi-IN-MadhurNeural":
            return (0, vid)
        if vid.startswith("en-US-AndrewMultilingualNeural"):
            return (1, vid)
        if vid.startswith("en-IN-PrabhatNeural"):
            return (2, vid)
        return (3, vid)

    return sorted(filtered, key=prio)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title=f"NanoPro Reel Maker · v{APP_VERSION}",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="auto",
)

st.markdown(
    """
<style>
:root{
  --bg:#070a12; --panel:#0e1626; --panel-2:#121c30; --border:rgba(255,255,255,.08);
  --text:#e7eef8; --muted:#8da0bd; --cyan:#38bdf8; --purple:#a855f7; --green:#34d399; --amber:#f59e0b;
}
.stApp{ background:radial-gradient(1200px 700px at 20% -10%, #0e1a30 0%, var(--bg) 55%); color:var(--text); }
header[data-testid="stHeader"]{ background:transparent; }
html,body,#root,.stApp,[data-testid="stAppViewContainer"],[data-testid="stMainBlockContainer"]{
  max-width:100%; overflow-x:hidden; }
.block-container{ padding:.55rem 1.1rem 2.4rem; max-width:100%; }
div[data-testid="stSidebar"]{ background:linear-gradient(180deg,#0c1424,#0a101d); border-right:1px solid var(--border); }
div[data-testid="stSidebar"] .block-container{ padding-top:1rem; }

/* title bar */
.np-titlebar{ display:flex; align-items:center; gap:12px; padding:8px 14px; margin-bottom:12px;
  background:linear-gradient(180deg,#0d1526,#0a1120); border:1px solid var(--border); border-radius:12px; }
.np-traffic{ display:flex; gap:8px; } .np-dot{ width:12px; height:12px; border-radius:50%; display:inline-block; }
.np-dot.red{background:#ff5f57}.np-dot.amber{background:#febc2e}.np-dot.green{background:#28c840}
.np-tb-brand{ display:flex; align-items:baseline; gap:6px; white-space:nowrap; color:#eaf2ff; font-size:14px; }
.np-tb-brand span{ color:#91a5c4; font-size:12px; font-weight:600; }
.np-tb-title{ flex:1; text-align:center; font-size:12.5px; font-weight:600; color:#cfdcef; letter-spacing:.2px; }
.np-version{ color:#9bdcff; background:rgba(56,189,248,.10); border:1px solid rgba(56,189,248,.25); border-radius:999px; padding:3px 8px; font-size:10px; font-weight:700; white-space:nowrap; }
.np-conn{ display:flex; align-items:center; gap:7px; font-size:11.5px; color:var(--muted); }
.np-conn i{ width:8px;height:8px;border-radius:50%;background:var(--green); box-shadow:0 0 8px var(--green); display:inline-block; }

/* top bar chips */
.np-topbar{ display:flex; align-items:center; gap:14px; padding:10px 14px; border:1px solid var(--border);
  border-radius:12px; background:rgba(10,17,32,.5); margin-bottom:12px; flex-wrap:wrap; }
.np-crumbs{ display:flex; align-items:center; gap:8px; font-size:12.5px; }
.np-crumb-muted{ color:var(--muted); } .np-sep{ color:#3d4d68; } .np-crumb-active{ font-weight:700; color:var(--cyan); }
.np-chips{ margin-left:auto; display:flex; gap:8px; flex-wrap:wrap; }
.np-chip{ font-size:11px; color:#c4d2e6; background:#0e1830; border:1px solid var(--border);
  padding:5px 11px; border-radius:8px; white-space:nowrap; }
.np-chip.ok{ color:#9ff0d0; border-color:rgba(52,211,153,.35); background:rgba(52,211,153,.08); }
.np-chip.ok i{ width:7px;height:7px;border-radius:50%;background:var(--green); display:inline-block; margin-right:6px; box-shadow:0 0 8px var(--green);}

/* cards */
.np-card{ background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:13px; margin-bottom:12px; }
.np-head{ display:flex; align-items:center; justify-content:space-between; font-size:12.5px; font-weight:700; color:#dbe7f8; margin-bottom:10px; }

/* storyboard */
.np-story{ display:flex; flex-direction:column; gap:10px; }
.np-scene{ display:flex; gap:12px; align-items:center; background:var(--panel); border:1px solid var(--border);
  border-radius:12px; padding:11px 13px; transition:.15s; }
.np-scene:hover{ border-color:rgba(56,189,248,.4); background:var(--panel-2); }
.np-thumb{ width:74px;height:46px;flex:0 0 74px;border-radius:8px;border:1px solid var(--border);
  background:radial-gradient(60% 60% at 40% 30%, #1a2b4a, #0a1120); display:grid; place-items:center; font-size:20px; }
.np-scene-info{ min-width:0; flex:1; }
.np-scene-title{ font-size:13px; font-weight:700; color:#eaf2ff; margin-bottom:4px; }
.np-role{ font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:.5px;padding:1px 6px;border-radius:5px;margin-left:7px; }
.np-role-hook{color:#fcd34d;background:rgba(252,211,77,.12)}
.np-role-content{color:#7dd3fc;background:rgba(125,211,252,.12)}
.np-role-summary{color:#86efac;background:rgba(134,239,172,.12)}
.np-scene-line{ font-size:11.5px; color:var(--muted); display:flex; gap:8px; flex-wrap:wrap; }
.np-scene-meta{ font-size:11px; color:#7f93b3; display:flex; gap:12px; flex-wrap:wrap; margin-top:3px; }
.np-k{ color:#b9c8e0; }
.np-scene-repo{ margin-top:6px; font-size:11px; color:#d8e8ff; display:flex; align-items:center; gap:6px; flex-wrap:wrap; overflow-wrap:anywhere; }
.np-repo-badge{ color:#67e8f9; background:rgba(34,211,238,.12); border:1px solid rgba(34,211,238,.28); border-radius:5px; padding:2px 6px; font-size:9px; font-weight:800; letter-spacing:.45px; }
.np-repo-kind{ border-radius:5px; padding:2px 6px; font-size:9px; font-weight:800; letter-spacing:.4px; }
.np-repo-kind-2d{ color:#93c5fd; background:rgba(59,130,246,.14); border:1px solid rgba(96,165,250,.28); }
.np-repo-kind-3d{ color:#c4b5fd; background:rgba(139,92,246,.16); border:1px solid rgba(167,139,250,.35); }
.np-repo-asset{ color:#8fa7c9; }
.np-repo-asset code{ color:#dbeafe; font-size:10px; }

/* phone */
.np-phone{ width:236px; margin:0 auto; border-radius:30px; padding:10px; position:relative;
  background:linear-gradient(160deg,#1c2b47,#0a1120); border:2px solid #2a3b5c;
  box-shadow:0 18px 46px rgba(0,0,0,.5), inset 0 0 0 2px rgba(255,255,255,.03); }
.np-notch{ position:absolute; top:6px; left:50%; transform:translateX(-50%); width:66px; height:7px; border-radius:6px; background:#060a12; z-index:3; }
.np-screen{ width:100%; aspect-ratio:9/16; border-radius:22px; overflow:hidden; background:#05080f; position:relative; }
.np-screen svg, .np-screen img{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; display:block; }
.np-preview-gallery{ display:flex; gap:10px; max-width:100%; overflow-x:auto; overflow-y:hidden; padding:2px 3px 7px 2px; scrollbar-width:thin; scrollbar-color:#385278 transparent; scroll-snap-type:x proximity; -webkit-overflow-scrolling:touch; }
.np-preview-item{ flex:0 0 178px; width:178px; background:rgba(5,10,20,.72); border:1px solid var(--border); border-radius:12px; padding:8px; scroll-snap-align:start; }
.np-preview-item:last-child{ margin-right:2px; }
.np-preview-item-head{ display:flex; align-items:flex-start; justify-content:space-between; gap:8px; margin-bottom:7px; color:#dbe7f8; font-size:10.5px; line-height:1.3; }
.np-preview-item-head strong{ min-width:0; overflow-wrap:anywhere; }
.np-preview-item-head span{ flex:0 0 auto; color:#7f93b3; font-size:9.5px; }
.np-preview-frame{ width:100%; margin:0 auto; aspect-ratio:9/16; overflow:hidden; border-radius:9px; background:#05080f; border:1px solid rgba(255,255,255,.08); }
.np-preview-frame img,.np-preview-frame video{ display:block; width:100%; height:100%; object-fit:cover; }
.np-preview-video{ cursor:zoom-in; }
.np-preview-missing{ width:100%; height:100%; display:grid; place-items:center; text-align:center; color:#8094b2; font-size:11px; padding:20px; }
.np-preview-missing small{ color:#607493; font-size:9px; }
.np-preview-empty{ border:1px dashed rgba(255,255,255,.15); border-radius:10px; padding:18px 12px; color:#8094b2; font-size:11px; text-align:center; }

/* live render progress */
.np-render{ background:linear-gradient(180deg,#0d1626,#0b1322); border:1px solid rgba(56,189,248,.28); border-radius:12px; padding:14px 16px; margin-bottom:12px; }
.np-render-top{ display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.np-render-stage{ font-size:13px; font-weight:700; color:#eaf2ff; flex:1; min-width:0; overflow-wrap:anywhere; }
.np-render-pct{ font-size:15px; font-weight:800; color:#7bdcff; font-variant-numeric:tabular-nums; }
.np-render-live-dot{ width:9px; height:9px; border-radius:50%; background:var(--cyan); box-shadow:0 0 10px var(--cyan); flex:0 0 auto; animation:np-pulse 1.1s ease-in-out infinite; }
@keyframes np-pulse{ 0%,100%{ opacity:1; transform:scale(1); } 50%{ opacity:.35; transform:scale(.7); } }
.np-render-track{ position:relative; height:9px; border-radius:999px; background:rgba(255,255,255,.08); overflow:hidden; }
.np-render-fill{ height:100%; border-radius:999px; background:linear-gradient(90deg,#22d3ee,#38bdf8 55%,#a855f7); transition:width .4s ease; box-shadow:0 0 14px rgba(56,189,248,.6); }
.np-render-meta{ display:flex; gap:16px; flex-wrap:wrap; margin-top:10px; font-size:11.5px; color:#9fb2cf; }
.np-render-meta b{ color:#dbe7f8; font-weight:700; font-variant-numeric:tabular-nums; }
.np-render-msg{ margin-top:9px; font-size:11px; color:#8da0bd; overflow-wrap:anywhere; }
.np-render-audio{ margin-top:10px; display:flex; gap:8px; align-items:center; flex-wrap:wrap; }

/* status */
.np-status{ display:flex; flex-direction:column; }
.np-status-row{ display:flex; align-items:center; justify-content:space-between; gap:10px; padding:8px 2px;
  border-bottom:1px solid rgba(255,255,255,.05); font-size:11.5px; }
.np-status-row:last-child{ border-bottom:0; }
.np-s-key{ color:#cfe0f7; font-weight:600; } .np-s-val{ color:var(--muted); text-align:right; }

/* timeline */
.np-timeline{ border:1px solid var(--border); border-radius:12px; background:#0a1120; padding:12px 14px 14px; margin-top:12px; }
.np-timeline-top{ display:flex; align-items:center; justify-content:space-between; gap:12px; margin-bottom:10px; flex-wrap:wrap; }
.np-tl-title{ font-size:12.5px; font-weight:700; color:#d8e6f8; letter-spacing:.3px; }
.np-tl-subtitle{ margin-left:9px; font-size:11px; color:#8ba1c2; white-space:nowrap; }
.np-tl-legend{ display:flex; gap:12px; font-size:10.5px; color:var(--muted); flex-wrap:wrap; }
.np-lg{ display:inline-flex; align-items:center; gap:5px; } .np-lg i{ width:10px;height:10px;border-radius:3px;display:inline-block; }
.np-timeline-scroll{ overflow-x:auto; padding-bottom:4px; }
.np-tl-grid{ display:flex; gap:10px; min-width:740px; align-items:flex-start; }
.np-tl-labels{ width:196px; flex:0 0 196px; display:flex; flex-direction:column; padding-top:20px; }
.np-tl-scene-label{ height:32px; display:flex; align-items:center; font-size:9.5px; letter-spacing:.9px; color:#7c91b2; font-weight:700; }
.np-tl-label{ display:flex; align-items:center; gap:7px; height:26px; font-size:11px; font-weight:500; color:#cfe0f7; white-space:nowrap; }
.np-lic{ font-size:11.5px; color:var(--muted); width:16px; text-align:center; }
.np-tl-trackwrap{ flex:1; min-width:520px; position:relative; }
.np-tl-ruler{ height:18px; position:relative; border-bottom:1px solid var(--border); margin-bottom:2px; }
.np-tick{ position:absolute; top:0; bottom:0; border-left:1px solid rgba(255,255,255,.08); }
.np-tlabel{ position:absolute; top:1px; font-size:9.5px; color:#7c91b2; transform:translateX(3px); }
.np-tl-scenes{ height:26px; position:relative; margin:3px 0 3px; border-radius:6px; background:rgba(255,255,255,.03); }
.np-scene-segment{ position:absolute; top:0; height:26px; min-width:24px; padding:0 7px; display:flex; align-items:center; overflow:hidden; white-space:nowrap; border-left:1px solid rgba(4,10,24,.75); border-right:1px solid rgba(255,255,255,.10); background:linear-gradient(90deg, color-mix(in srgb, var(--scene-color) 72%, #101a30), color-mix(in srgb, var(--scene-color) 36%, #101a30)); color:#eef6ff; font-size:9.5px; font-weight:700; transition:filter .15s, transform .15s; }
.np-scene-segment:hover{ filter:brightness(1.25); z-index:2; transform:translateY(-1px); }
.np-scene-boundary{ position:absolute; top:0; bottom:0; border-left:1px dashed rgba(224,239,255,.18); pointer-events:none; z-index:3; }
.np-tl-tracks{ position:relative; }
.np-lane{ position:relative; height:22px; margin:4px 0; border-radius:6px; background:rgba(255,255,255,.028); }
.np-block{ position:absolute; top:0; height:22px; border-radius:5px; font-size:10px; font-weight:700; padding:0 7px;
  display:flex; align-items:center; overflow:hidden; white-space:nowrap; color:#04121f; cursor:default; transition:filter .15s, box-shadow .15s; }
.np-block:hover{ filter:brightness(1.18); box-shadow:0 0 0 1px rgba(255,255,255,.4), 0 3px 10px rgba(0,0,0,.3); z-index:4; }
.np-b-empty{ background:rgba(30,41,59,.55); border:1px dashed rgba(148,163,184,.25); color:#8da3c4; font-weight:500; }
.np-b-cam{ background:linear-gradient(90deg,#0f766e,#14b8a6); color:#ecfeff; }
.np-b-bg{ background:linear-gradient(90deg,#312e81,#4f46e5); color:#e0e7ff; }
.np-b-assets{ background:linear-gradient(90deg,#7c3aed,#a855f7); color:#fff; }
.np-b-props{ background:linear-gradient(90deg,#be185d,#ec4899); color:#fff1f2; }
.np-b-motion{ background:linear-gradient(90deg,#0284c7,#38bdf8); color:#041628; }
.np-b-code{ background:linear-gradient(90deg,#d97706,#f59e0b); color:#1a0f00; }
.np-b-caption{ background:linear-gradient(90deg,#059669,#34d399); color:#032016; }
.np-wave-voice-blk{ background:repeating-linear-gradient(90deg,#38bdf8 0 3px,#0284c7 3px 6px); color:#ffffff; text-shadow:0 1px 2px rgba(0,0,0,.7); border:1px solid rgba(56,189,248,.4); }
.np-wave-sfx-blk{ background:repeating-linear-gradient(90deg,#34d399 0 3px,#059669 3px 6px); color:#ffffff; text-shadow:0 1px 2px rgba(0,0,0,.7); border:1px solid rgba(52,211,153,.35); }

/* assets */
.np-grid{ display:grid; grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:10px; }
.np-tile{ background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:10px; display:flex; flex-direction:column; gap:8px; }
.np-tile-thumb{ height:48px; border-radius:7px; background:#0a1120; display:grid; place-items:center; overflow:hidden; font-size:20px; }
.np-tile-thumb svg{ width:30px; height:30px; }
.np-tile-name{ font-size:11.5px; font-weight:600; color:#dbe7f8; }
.np-tags{ display:flex; gap:4px; flex-wrap:wrap; }
.np-tag{ font-size:9.5px; color:#93a8c8; background:#0e1830; border:1px solid var(--border); border-radius:5px; padding:1px 6px; }
.np-tile-path{ font-size:9.5px; color:#6f819f; word-break:break-all; }

/* tree */
.np-tree-folder{ border-bottom:1px solid rgba(255,255,255,.05); }
.np-tree-folder summary{ display:flex; align-items:center; gap:8px; padding:7px 6px; cursor:pointer; color:#cdd9ee; font-weight:600; font-size:12px; list-style:none; }
.np-tree-folder summary::-webkit-details-marker{ display:none; }
.np-caret{ color:var(--muted); font-size:10px; } .np-ic{ opacity:.85; }
.np-chip-mini{ margin-left:auto; font-size:10.5px; color:var(--cyan); background:rgba(56,189,248,.12); border:1px solid rgba(56,189,248,.3); padding:1px 8px; border-radius:20px; }
.np-tree-items{ padding:2px 0 8px 22px; }
.np-tree-item{ display:flex; gap:7px; padding:3px 4px; color:#9fb0cc; font-size:11.5px; }

.np-empty{ color:var(--muted); font-size:12px; padding:14px 4px; }

/* tighten streamlit widgets a touch */
div[data-testid="stSidebar"] .stRadio label, div[data-testid="stSidebar"] .stSelectbox label,
div[data-testid="stSidebar"] .stTextArea label, div[data-testid="stSidebar"] .stTextInput label{ font-size:12px; color:#a9bdd6; }
.stButton>button[kind="primary"]{ background:linear-gradient(100deg,#22d3ee,#38bdf8 45%,#7c8cff); border:0; color:#04121f; font-weight:700; }
.stButton>button{ border-radius:9px; }
.stTabs [data-baseweb="tab-list"]{ gap:6px; overflow-x:auto; scrollbar-width:thin; }
.stTabs [data-baseweb="tab"]{ white-space:nowrap; }

/* Responsive layout: keep the studio usable without horizontal scrolling. */
@media (max-width: 1100px){
  .block-container{ padding-left:.8rem; padding-right:.8rem; }
  .np-titlebar{ gap:9px; }
  .np-tb-title{ font-size:11.5px; }
  .np-phone{ width:min(236px, 54vw); }
  .np-card{ min-width:0; }
  [data-testid="stHorizontalBlock"] > div[data-testid="column"]{ min-width:0 !important; }
}
@media (max-width: 900px){
  /* Tablet/small-laptop widths cannot reliably hold the storyboard and the
     phone preview side by side; stack them before either column becomes clipped. */
  div[data-testid="stHorizontalBlock"]{ flex-direction:column !important; flex-wrap:nowrap !important; align-items:stretch !important; gap:.75rem !important; width:100% !important; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"]{ width:100% !important; min-width:100% !important; flex:1 1 auto !important; }
  .np-phone{ width:min(236px, 58vw); }
  .np-preview-gallery{ width:100%; max-width:100%; }
}
@media (max-width: 760px){
  .block-container{ padding:.45rem .65rem 1.5rem; }
  /* Mobile app shell: Streamlit's native sidebar toggle becomes the burger
     control; the drawer is wide enough for controls without squeezing text. */
  div[data-testid="stSidebar"]{ width:min(88vw, 360px) !important; min-width:min(88vw, 360px) !important; z-index:100000; box-shadow:18px 0 45px rgba(0,0,0,.45); }
  div[data-testid="stSidebar"] > div:first-child{ width:min(88vw, 360px) !important; }
  div[data-testid="stSidebarCollapseButton"]{ z-index:100001; }
  div[data-testid="stSidebar"] button{ min-height:2.35rem; }
  div[data-testid="stSidebar"] .block-container{ padding:.75rem .8rem 1.5rem; overflow-x:hidden; }
  .np-titlebar{ align-items:flex-start; flex-wrap:wrap; padding:10px 11px; margin-bottom:8px; }
  .np-traffic{ display:none; }
  .np-tb-brand{ font-size:14px; }
  .np-tb-title{ order:5; flex-basis:100%; text-align:left; font-size:11px; color:#91a5c4; }
  .np-version{ margin-left:auto; }
  .np-conn{ font-size:10px; }
  .np-topbar{ gap:7px; padding:9px 10px; overflow:hidden; }
  .np-crumbs{ min-width:0; width:100%; overflow-x:auto; white-space:nowrap; padding-bottom:2px; font-size:11px; }
  .np-chips{ width:100%; margin-left:0; gap:5px; }
  .np-chip{ font-size:9.5px; padding:4px 7px; }
  .np-card{ padding:10px; border-radius:10px; }
  .np-scene{ align-items:flex-start; padding:9px; gap:9px; }
  .np-thumb{ width:52px; height:38px; flex-basis:52px; font-size:16px; }
  .np-scene-title{ font-size:12px; }
  .np-scene-line,.np-scene-meta{ font-size:10.5px; gap:5px; }
  .np-phone{ width:min(220px, 72vw); }
  .np-preview-gallery{ max-width:100%; overflow-x:auto; overflow-y:hidden; padding:0 2px 7px 0; -webkit-overflow-scrolling:touch; }
  .np-preview-item{ margin-bottom:10px; }
  .np-preview-item{ flex-basis:170px; width:170px; }
  .np-timeline{ overflow-x:auto; }
  .np-tl-grid{ min-width:520px; }
  .np-grid{ grid-template-columns:1fr; gap:7px; }
  .np-tile{ padding:8px; }
  /* All desktop column groups become one card/section below another. */
  div[data-testid="stHorizontalBlock"]{ gap:.7rem !important; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"]{ width:100% !important; min-width:100% !important; flex:1 1 auto !important; }
  div[data-testid="stColumn"]{ min-width:100% !important; width:100% !important; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"] > div{ width:100% !important; max-width:100% !important; }
  /* Streamlit widgets and generated cards must never escape their parent. */
  .np-card,.np-story,.np-scene,.np-scene-info,.np-topbar,.np-titlebar,.np-status,.np-tree,
  [data-testid="stVerticalBlock"], [data-testid="stExpander"], [data-testid="stDataFrame"]{ min-width:0 !important; max-width:100% !important; overflow-wrap:anywhere; }
  .np-scene-title,.np-scene-line,.np-scene-meta,.np-tile-name,.np-tile-path,.np-s-chip,.np-empty,
  [data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"]{ overflow-wrap:anywhere !important; word-break:break-word !important; max-width:100%; }
  textarea,input,[data-baseweb="select"], [data-testid="stTextInput"] input{ max-width:100% !important; box-sizing:border-box !important; }
  textarea{ min-height:78px !important; }
  [data-testid="stDataFrame"]{ overflow-x:auto !important; }
  .stTabs [data-baseweb="tab"]{ font-size:11px; padding-left:8px; padding-right:8px; }
}
@media (max-width: 480px){
  .np-tb-brand span{ display:none; }
  .np-version{ font-size:9px; }
  .np-conn{ margin-left:auto; }
  .np-grid{ grid-template-columns:1fr; }
  .np-role{ display:block; width:max-content; margin:4px 0 0; }
  .np-phone{ width:min(205px, 78vw); }
  .np-preview-frame{ width:min(100%, 250px); }
  .stButton>button{ min-height:2.55rem; font-size:12px; }
  div[data-testid="stMetric"]{ padding:.55rem .4rem; width:100%; }
  .np-timeline{ padding-left:8px; padding-right:8px; }
  .np-timeline-top{ align-items:flex-start; flex-direction:column; }
  .np-tl-legend{ flex-wrap:wrap; gap:7px 10px; }
  .np-tl-subtitle{ display:block; margin:3px 0 0; }
}
</style>
""",
    unsafe_allow_html=True,
)

manifest = load_manifest()
config = load_config()
project = config.get("project", {})
project_name = project.get("name", "NanoPro Reel")

def _topic_key() -> str:
    return f"np_topic_{int(st.session_state.get('_np_home_nonce') or 0)}"


def _notes_key() -> str:
    return f"np_notes_{int(st.session_state.get('_np_home_nonce') or 0)}"


def _reset_studio_to_home() -> None:
    """Reset session cleanly back to the blank Home page (no auto-run, no stale video/topic)."""
    old_n = int(st.session_state.get("_np_home_nonce") or 0)
    st.session_state["_np_home_nonce"] = old_n + 1
    st.session_state.pop(f"np_topic_{old_n}", None)
    st.session_state.pop(f"np_notes_{old_n}", None)
    st.session_state["timeline"] = None
    st.session_state["result"] = None
    st.session_state["logs"] = []
    st.session_state["np_topic"] = ""
    st.session_state["np_notes"] = ""
    st.session_state["np_hook_preset"] = "Custom Topic (Write Your Own)"
    st.session_state["_user_edited_timeline"] = False
    st.session_state["_checkpoint_restored"] = False
    st.session_state["_last_rendered_seed"] = ""
    _active_jid = st.session_state.pop("np_async_render_job", None)
    if _active_jid:
        try:
            from core.render_control import cancel_job
            cancel_job(str(_active_jid))
            with _ASYNC_RENDER_LOCK:
                _j = _ASYNC_RENDER_JOBS.get(str(_active_jid))
                if _j and _j.get("status") in ("running", "stopping"):
                    _j["status"] = "stopping"
                    _j["message"] = "Stopping render…"
                    _j["stopping_at"] = time.time()
                    _persist_render_job(str(_active_jid), _j)
        except Exception:
            pass
    st.session_state.pop("last_render_flash", None)
    st.session_state.pop("np_html25d_pending", None)
    st.session_state.pop("np_reroll_requested", None)
    st.session_state.pop("_prev_dur_key", None)
    for _old_k in [
        k for k in list(st.session_state.keys())
        if k.startswith(("np_html25d_", "np_active_eng_sel_", "np_ai_fill_sc_", "np_fill_all_", "np_blender_py_", "np_bpy_"))
    ]:
        st.session_state.pop(_old_k, None)
    try:
        st.query_params.pop("topic", None)
    except Exception:
        pass


# Standard web-app behavior: a fresh tab or browser refresh ALWAYS lands fast
# on a clean, blank Home page. Nothing auto-loads and nothing auto-runs until
# the user clicks Generate or Restore.
st.session_state.setdefault("timeline", None)
st.session_state.setdefault("result", None)
st.session_state.setdefault("logs", [])
if not st.session_state.get("_np_fresh_boot_done"):
    st.session_state["_np_fresh_boot_done"] = True
    try:
        st.query_params.pop("topic", None)
    except Exception:
        pass
    st.session_state["timeline"] = None
    st.session_state["result"] = None
    st.session_state["logs"] = []
    st.session_state.pop("np_async_render_job", None)
    st.session_state.pop("np_html25d_pending", None)
    st.session_state.pop("np_reroll_requested", None)

st.markdown(
    f'<div class="np-titlebar"><div class="np-traffic"><span class="np-dot red"></span>'
    f'<span class="np-dot amber"></span><span class="np-dot green"></span></div>'
    f'<div class="np-tb-brand"><strong>NanoPro</strong><span>Reel Maker</span></div>'
    f'<div class="np-tb-title">AI Video Generation Studio</div>'
    f'<span class="np-version">v{APP_VERSION}</span>'
    f'<div class="np-conn"><i></i>pipeline ready</div></div>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# LEFT RAIL — configuration (sidebar)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        """<style>
        div.st-key-np_brand_home_btn button {
            background: transparent !important;
            border: 1px solid rgba(148,163,184,0.18) !important;
            border-radius: 12px !important;
            text-align: left !important;
            justify-content: flex-start !important;
            padding: 10px 14px !important;
            margin-bottom: 6px !important;
            box-shadow: none !important;
            transition: background .15s ease, border-color .15s ease !important;
        }
        div.st-key-np_brand_home_btn button:hover {
            background: rgba(56,189,248,0.10) !important;
            border-color: rgba(56,189,248,0.45) !important;
        }
        div.st-key-np_brand_home_btn button p {
            font-size: 16px !important;
            font-weight: 800 !important;
            color: #eaf2ff !important;
            line-height: 1.25 !important;
            white-space: pre-line !important;
            text-align: left !important;
        }
        </style>""",
        unsafe_allow_html=True,
    )
    st.button(
        f"🎬 NanoPro\nReel Maker · v{APP_VERSION} {APP_EDITION}",
        key="np_brand_home_btn",
        on_click=_reset_studio_to_home,
        use_container_width=True,
        help="Click to return to the blank Home page (clears current draft & video).",
    )

    _any_secret_key = bool(
        GEMINI_API_KEY or GROQ_API_KEY or CLAUDE_API_KEY or CLAUDE_API_KEY_1 or OPENROUTER_API_KEY or MISTRAL_API_KEY
    )
    with st.expander("🔑 AI Director API Keys", expanded=not _any_secret_key):
        st.caption(
            "Fallback chain: **Gemini -> Groq -> Claude (#1/#2) -> OpenRouter -> Mistral**. "
            "Streamlit Secrets / local `.streamlit/secrets.toml` automatic load hotat; override karayche aslyas ithe paste kara."
        )
        st.info("`Loaded from Secrets` mhanje key string sapadli aahe; provider API call successful zala yachi guarantee nahi. Blueprint nantar Monitor/JSON tab madhil actual provider status paha.")
        in_gemini = st.text_input("Gemini API Key", value="", type="password", key="np_gemini_key", placeholder="Loaded from Secrets ✓" if GEMINI_API_KEY else "AQ.Ab8… / AIza…")
        in_groq = st.text_input("Groq API Key", value="", type="password", key="np_groq_key", placeholder="Loaded from Secrets ✓" if GROQ_API_KEY else "gsk_…")
        in_claude = st.text_input("Claude API Key (Primary)", value="", type="password", key="np_claude_key", placeholder="Loaded from Secrets ✓" if CLAUDE_API_KEY else "sk-ant-…")
        in_claude_1 = st.text_input("Claude API Key (Backup)", value="", type="password", key="np_claude_key_1", placeholder="Loaded from Secrets ✓" if CLAUDE_API_KEY_1 else "sk-ant-…")
        in_openrouter = st.text_input("OpenRouter API Key", value="", type="password", key="np_openrouter_key", placeholder="Loaded from Secrets ✓" if OPENROUTER_API_KEY else "sk-or-v1-…")
        in_mistral = st.text_input("Mistral API Key", value="", type="password", key="np_mistral_key", placeholder="Loaded from Secrets ✓" if MISTRAL_API_KEY else "mstrl_…")

    # Runtime keys win over environment/secrets values so the AI Director
    # can be switched or updated live from the UI without a redeploy.
    runtime_gemini = in_gemini.strip() or GEMINI_API_KEY
    runtime_groq = in_groq.strip() or GROQ_API_KEY
    runtime_claude = in_claude.strip() or CLAUDE_API_KEY
    runtime_claude_1 = in_claude_1.strip() or CLAUDE_API_KEY_1
    runtime_openrouter = in_openrouter.strip() or OPENROUTER_API_KEY
    runtime_mistral = in_mistral.strip() or MISTRAL_API_KEY
    set_runtime_keys(
        runtime_gemini,
        runtime_groq,
        claude=runtime_claude,
        claude_1=runtime_claude_1,
        openrouter=runtime_openrouter,
        mistral=runtime_mistral,
    )
    _active_llms: List[str] = []
    if runtime_gemini:
        _active_llms.append("Gemini")
    if runtime_groq:
        _active_llms.append("Groq")
    if runtime_claude or runtime_claude_1:
        _active_llms.append("Claude")
    if runtime_openrouter:
        _active_llms.append("OpenRouter")
    if runtime_mistral:
        _active_llms.append("Mistral")
    ai_director_on = bool(_active_llms)
    ai_director_src = " · ".join(_active_llms)
    _infra_tags: List[str] = []
    if CF_ACCOUNT_ID and CF_R2_ACCESS_KEY:
        _infra_tags.append("R2✓")
    if ELEVENLABS_API_KEY:
        _infra_tags.append("11Labs✓")
    if EDEN_AI_KEY:
        _infra_tags.append("EdenAI✓")
    st.markdown(
        '<div style="display:inline-block;font-size:11.5px;font-weight:700;padding:3px 10px;'
        'border-radius:20px;margin-bottom:4px;'
        f'background:{"#0e3b2e" if ai_director_on else "#3a1518"};'
        f'color:{"#34D399" if ai_director_on else "#F87171"};'
        f'border:1px solid {"#1f6b52" if ai_director_on else "#7a2b2f"}">'
        f'🤖 AI Director: {"ON · " + ai_director_src if ai_director_on else "OFF · template script"}</div>',
        unsafe_allow_html=True,
    )
    if _infra_tags:
        st.caption("Secrets Active: " + " · ".join(_infra_tags))

    # Dynamic live Blender 3D connection check (probes blender.exe --version, never hardcoded)
    from core.blender_engine import detect_blender as _np_detect_blender
    _bl_info = _np_detect_blender(force_refresh=bool(st.session_state.pop("_np_recheck_blender", False)))
    _bl_connected = bool(_bl_info.get("available"))
    _bl_c1, _bl_c2 = st.columns([3.2, 1.0])
    with _bl_c1:
        st.markdown(
            '<div style="display:inline-block;font-size:11.5px;font-weight:700;padding:3px 10px;'
            'border-radius:20px;margin:2px 0 4px;'
            f'background:{"#0e3b2e" if _bl_connected else "#3a1518"};'
            f'color:{"#34D399" if _bl_connected else "#F87171"};'
            f'border:1px solid {"#1f6b52" if _bl_connected else "#7a2b2f"}">'
            f'🧊 Blender: {"Connected · v" + str(_bl_info.get("version")) if _bl_connected else "Not Detected"}</div>',
            unsafe_allow_html=True,
        )
    with _bl_c2:
        if st.button("🔄", key="np_blender_recheck_btn", help="Re-check local Blender executable live"):
            st.session_state["_np_recheck_blender"] = True
            st.rerun()
    if _bl_connected:
        st.caption(f"Engine: `{_bl_info.get('engine')}` · `{Path(str(_bl_info.get('path'))).name}`")
    use_blender_3d = st.toggle(
        "🧊 Use Blender 3D Engine (Local)",
        value=_bl_connected,
        disabled=not _bl_connected,
        key="np_use_blender_3d",
        help="When ON & Blender is connected locally, scenes render real 3D EEVEE frames using each scene's AI-authored bpy code.",
    )

    def _apply_hook_preset() -> None:
        sel = str(st.session_state.get("np_hook_preset") or "")
        preset_vals = CREATOR_HOOK_PRESETS.get(sel)
        if preset_vals and preset_vals[0]:
            st.session_state[_topic_key()] = preset_vals[0]
            st.session_state[_notes_key()] = preset_vals[1]
            st.session_state["np_topic"] = preset_vals[0]
            st.session_state["np_notes"] = preset_vals[1]

    st.selectbox(
        "⚡ 1-Click Creator Hook Starter",
        list(CREATOR_HOOK_PRESETS.keys()),
        index=0,
        key="np_hook_preset",
        on_change=_apply_hook_preset,
        help="Popular creator reel starters — pick one to auto-fill Topic + Visual Director Notes, or customize freely below.",
    )

    topic = st.text_area(
        "Enter Topic / Scenario",
        value="",
        height=90,
        key=_topic_key(),
        placeholder="Type your topic or scenario here — e.g. Apache Kafka Real-Time Streaming Pipeline...",
    )
    st.session_state["np_topic"] = topic

    director_notes = st.text_area(
        "📝 Director Notes (optional)",
        value="",
        height=90,
        key=_notes_key(),
        placeholder=(
            "Tumchya bhashet sūchana liha — e.g. 'juda animation pahije', "
            "'ha effect nako, dusra vapar', 'green + minimal theme', "
            "'JSON madhe title/effect badal'."
        ),
        help=(
            "Optional. Hindi/Marathi/English madhe lihu shakta. AI Director hi notes "
            "lakshāt gheun script (narration/title/blocks) banavto, ani notes madhil "
            "keywords (colour/animation/effect) theme + assets nivedivar pan parinam kartil."
        ),
    )
    if str(director_notes or "").strip():
        _note_intent = parse_intent(topic, director_notes)
        _cues: List[str] = []
        if _note_intent.get("primary_label"):
            _cues.append(str(_note_intent["primary_label"]))
        _cues.extend(list((_note_intent.get("tone") or {}).get("labels") or []))
        if _cues:
            st.caption("🎛️ Notes detected: " + " · ".join(dict.fromkeys(_cues)))

    # Resolve once so every control left on "🤖 AI Decides" stays in sync with the
    # topic + notes (voice gender, captions, hero theme, BGM).
    _ai_auto = auto_studio_picks(topic, director_notes)

    chosen_format = st.selectbox(
        "Format",
        ["9:16"],
        index=0,
        key="np_format",
        help="NanoPro renders vertical 9:16 reels (Instagram Reels / Shorts / TikTok).",
    )

    _dur_options = duration_mode_options()
    _dur_keys = [key for key, _ in _dur_options]
    _dur_labels = dict(_dur_options)
    if isinstance(st.session_state.get("np_duration"), tuple):
        st.session_state["np_duration"] = st.session_state["np_duration"][0]
    if st.session_state.get("np_duration") not in _dur_labels:
        st.session_state["np_duration"] = "ai"
    dur_key = st.selectbox(
        "Duration",
        _dur_keys,
        format_func=lambda k: _dur_labels.get(k, str(k)),
        key="np_duration",
        help="Choose a pacing preset — controls total scenes, seconds per visual cut, and voice energy. 'AI Decides' lets the model pick the scene count and runtime from your topic, notes and every other left-panel setting.",
    )
    st.caption(f"🎯 {duration_mode_hint(dur_key)}")

    language = st.selectbox("Language", ["🇮🇳 Hindi", "All", "🇺🇸 English", "🇮🇳 Marathi"], key="np_language")

    with st.expander("🚀 Viral Content Toolkit", expanded=True):
        viral_mode = st.selectbox(
            "Hook / Story Format",
            list(HOOK_STYLES.values()),
            index=0,
            key="np_viral_mode",
        )
        viral_platform = st.selectbox(
            "Platform Pack",
            ["Instagram Reels", "YouTube Shorts", "TikTok", "LinkedIn"],
            key="np_viral_platform",
        )
        viral_comment = st.text_area(
            "Comment to reply to (optional)",
            height=60,
            key="np_viral_comment",
            placeholder="Paste a viewer comment to create a reply reel…",
        )
        viral_series_name = st.text_input(
            "Series name (optional)",
            key="np_viral_series_name",
            placeholder="e.g. 30 Days of AI Agents",
        )
        viral_episodes = st.slider("Series episodes", 3, 12, 5, key="np_viral_episodes")

    voice_engine = st.radio("Voice Engine", ["Edge-TTS (Free)", "ElevenLabs AI"], key="np_voice_engine")
    st.caption("AI Director Gemini/itar provider script ani scene plan sathi aahe. Voiceover veglya engine ne tayar hoto: Edge-TTS kiwa ElevenLabs; Gemini TTS ya app madhye vaparla jat nahi.")
    voice_mode = st.selectbox(
        "Voice Mode",
        [AI_STUDIO_SENTINEL, "👨 Male", "🗣️ Dual Pair", "👩 Female", "All"],
        key="np_voice_mode",
        help="'🤖 AI Decides' lets the Director pick the voice gender from your topic and settings. Pick Male/Female/Dual/All to override.",
    )
    _eff_voice_mode = _ai_auto["voice_mode"] if str(voice_mode).startswith("🤖") else voice_mode

    elevenlabs_model_id = "eleven_flash_v2_5"
    if voice_engine == "ElevenLabs AI":
        usage = get_elevenlabs_usage()
        st.caption(f"💳 Remaining credits: `{usage.get('remaining')}` / `{usage.get('character_limit')}`")
        el_models = list(ELEVENLABS_MODELS.items()) if isinstance(ELEVENLABS_MODELS, dict) else [
            ("eleven_flash_v2_5", "⚡ Eleven Flash v2.5"),
            ("eleven_multilingual_v2", "🎭 Eleven Multilingual v2"),
        ]
        el_m = st.selectbox("ElevenLabs Model", el_models, format_func=lambda x: x[1], key="np_el_model")
        elevenlabs_model_id = el_m[0]
        pool = [(v["id"], v["label"]) for v in VOICE_CATALOG.get("elevenlabs", [])]
        pick = st.selectbox("ElevenLabs Voice", pool, format_func=lambda x: x[1], key="np_el_voice")
        chosen_voice, voice_label = pick[0], pick[1]
    else:
        pool = [(v["id"], v["label"]) for v in edge_voice_pool(language, _eff_voice_mode)]
        if st.session_state.get("np_edge_voice") not in pool:
            st.session_state["np_edge_voice"] = pool[0]
        pick = st.selectbox("Edge-TTS Voice", pool, format_func=lambda x: x[1], key="np_edge_voice")
        chosen_voice, voice_label = pick[0], pick[1]

    _delivery_keys = list(CREATOR_DELIVERY_PRESETS.keys())

    def _sync_voice_sliders() -> None:
        dkey = str(st.session_state.get("np_voice_delivery") or "punchy_creator")
        dprof = CREATOR_DELIVERY_PRESETS.get(dkey, CREATOR_DELIVERY_PRESETS["punchy_creator"])
        st.session_state["np_voice_rate"] = int(dprof["rate_pct"])
        st.session_state["np_voice_pitch"] = int(dprof["pitch_hz"])
        st.session_state["np_vocal_eq"] = bool(dprof.get("vocal_eq", True))

    if "np_voice_delivery" not in st.session_state or st.session_state["np_voice_delivery"] not in _delivery_keys:
        st.session_state["np_voice_delivery"] = "punchy_creator"
    voice_delivery = st.selectbox(
        "🎙️ Voice Style & Energy (Creator Vibe)",
        _delivery_keys,
        format_func=lambda k: str(CREATOR_DELIVERY_PRESETS[k]["label"]),
        key="np_voice_delivery",
        on_change=_sync_voice_sliders,
        help="Controls speaking energy, breath pause tightness, pitch crispness, and Studio Broadcast EQ.",
    )
    _dprof_cur = CREATOR_DELIVERY_PRESETS.get(voice_delivery, CREATOR_DELIVERY_PRESETS["punchy_creator"])
    with st.expander("🎛️ Voice Speed, Pitch & Live 4s Preview", expanded=False):
        if "np_voice_rate" not in st.session_state:
            st.session_state["np_voice_rate"] = int(_dprof_cur["rate_pct"])
        if "np_voice_pitch" not in st.session_state:
            st.session_state["np_voice_pitch"] = int(_dprof_cur["pitch_hz"])
        if "np_vocal_eq" not in st.session_state:
            st.session_state["np_vocal_eq"] = bool(_dprof_cur.get("vocal_eq", True))
        voice_rate_pct = st.slider("Speaking Speed (%)", 0, 28, key="np_voice_rate", format="+%d%%")
        voice_pitch_hz = st.slider("Voice Pitch (Hz)", -4, 8, key="np_voice_pitch", format="%+d Hz")
        vocal_eq = st.toggle(
            "🎧 Studio Broadcast Mic EQ (Presence + Crispness)",
            key="np_vocal_eq",
            help="Applies clean highpass + 3.2kHz vocal presence boost + gentle compression like creator reels.",
        )
        if st.button("🔊 Play 4s Voice Test", use_container_width=True, key="np_voice_test_btn"):
            if voice_engine == "Edge-TTS (Free)":
                if "English" in language:
                    _sample_txt = "Stop wasting hours on slow scripts — number one Claude Code trick will shock you!"
                elif "Marathi" in language:
                    _sample_txt = "Editors tumchya pasun he paach Claude Code tricks lapavtaat — number one baghun shock whaal!"
                else:
                    _sample_txt = "Editors ye 5 Claude Code tricks tumse chupa rahe hain — Number 1 dekh ke shock ho jaoge!"
                with st.spinner("Synthesizing 4s Edge-TTS sample…"):
                    _sp = preview_edge_voice_sample(
                        _sample_txt,
                        voice=chosen_voice,
                        rate=f"{int(voice_rate_pct):+d}%",
                        pitch=f"{int(voice_pitch_hz):+d}Hz",
                        vocal_eq=bool(vocal_eq),
                    )
                if _sp and _sp.exists():
                    st.session_state["np_voice_sample_path"] = str(_sp)
                else:
                    st.warning("Could not synthesize sample right now — check internet connection for Edge-TTS.")
            else:
                st.info("Voice test preview is instant & free for Edge-TTS voices.")
        _cached_sample = st.session_state.get("np_voice_sample_path")
        if _cached_sample and Path(str(_cached_sample)).exists():
            st.audio(str(_cached_sample))

    _cap_map = dict(CAPTION_STYLE_OPTIONS)
    _cap_labels = {AI_STUDIO_SENTINEL: "🤖 AI Decides (auto)", **_cap_map}
    if "np_caption_style" not in st.session_state or st.session_state["np_caption_style"] not in _cap_labels:
        st.session_state["np_caption_style"] = AI_STUDIO_SENTINEL
    _bgm_labels = {
        "lofi_cyber": "🎵 Lo-Fi Cyber Pulse (Subtle Ducking)",
        "dark_cyber_suspense": "🌘 Dark Cyber Suspense",
        "upbeat_electro_pulse": "⚡ Upbeat Electro Tech",
        "none": "🔇 Voice Only (No BGM)",
    }
    _emphasis_labels = {
        "auto": "⚙ Auto (Balanced All Visuals)",
        "interactive_ui": "💻 Interactive UI (Laptop, Slider, Browser)",
        "architecture_brands": "🏗️ Cloud & Brand Nodes (AWS, Snowflake, Kafka)",
        "code_benchmark": "🧑‍💻 SQL/Python Code & Live Metrics",
    }
    with st.expander("🎛️ Creator Studio Pro Controls", expanded=False):
        _cap_raw = st.selectbox(
            "Karaoke Caption Style",
            [AI_STUDIO_SENTINEL] + [k for k, _ in CAPTION_STYLE_OPTIONS],
            format_func=lambda k: _cap_labels.get(k, str(k)),
            key="np_caption_style",
        )
        caption_style = _ai_auto["caption_style"] if str(_cap_raw).startswith("🤖") else _cap_raw
        _bgm_labels_all = {AI_STUDIO_SENTINEL: "🤖 AI Decides (auto)", **_bgm_labels}
        _bgm_raw = st.selectbox(
            "Background Audio Bed",
            [AI_STUDIO_SENTINEL] + list(_bgm_labels.keys()),
            format_func=lambda k: _bgm_labels_all.get(k, str(k)),
            key="np_bgm_style",
        )
        bgm_style = _ai_auto["bgm_style"] if str(_bgm_raw).startswith("🤖") else _bgm_raw
        bgm_volume_pct = st.slider(
            "BGM Ducking Volume (%)",
            0, 18, 6,
            key="np_bgm_vol",
            help="Kept subtle (~6%) so voiceover & SFX always punch through clearly.",
        )
        bgm_volume = 0.0 if bgm_style == "none" else round(float(bgm_volume_pct) / 100.0, 3)
        visual_emphasis = st.selectbox(
            "Visual Style Emphasis",
            list(_emphasis_labels.keys()),
            format_func=lambda k: _emphasis_labels.get(k, str(k)),
            key="np_visual_emphasis",
        )

    quality_opts = new_export_quality_options(EXPORT_QUALITY_OPTIONS, EXPORT_QUALITY_PROFILES)
    if not IS_LOCAL:
        quality_opts = [
            (key, "⚡ Auto · 720p · 24 FPS (fast cloud render)" if key == "auto_hardware" else label)
            for key, label in quality_opts
        ]
    q_map = dict(quality_opts)
    export_key = st.selectbox("🎞️ Export Quality", [k for k, _ in quality_opts],
                              format_func=lambda k: q_map.get(k, str(k)), key="np_export")
    # The online Streamlit service renders on CPU. Render the default reel at
    # 720p/24 FPS; keep explicit higher-quality choices available to the user.
    FORMAT_SPECS["9:16"].update(
        width=720 if (not IS_LOCAL and export_key == "auto_hardware") else 1080,
        height=1280 if (not IS_LOCAL and export_key == "auto_hardware") else 1920,
    )

    has_ai_keys = bool(
        runtime_gemini or runtime_groq or runtime_claude or runtime_claude_1 or runtime_openrouter or runtime_mistral
    )
    auto_gen_clay = st.toggle(
        "✨ Auto-Generate Missing 3D Sprite (Gemini)",
        value=has_ai_keys,
        help="Reuses matching sprites from assets/clay_3d first; generates & saves max 1 missing 3D sprite per reel to manifests + Cloudflare R2.",
        key="np_auto_gen_clay",
    )
    auto_vary_cards = st.toggle(
        "🎲 Auto-Rotate Cards & Style Every Run",
        value=True,
        help="Automatically selects fresh card models, layouts, backgrounds, and color palettes each time you generate or re-render the same topic.",
        key="np_auto_vary_cards",
    )
    hero_theme_label = st.selectbox(
        "🎨 Hero-card theme",
        [AI_STUDIO_SENTINEL, "Auto palette", "Light glass", "Neon cyberpunk"],
        index=0,
        help="'🤖 AI Decides' picks the palette from your topic and settings. Or force a readable light-glass palette / high-contrast neon cyberpunk palette for every scene card.",
        key="np_hero_theme",
    )
    if str(hero_theme_label).startswith("🤖"):
        hero_theme_mode = _ai_auto["hero_theme"]
    else:
        hero_theme_mode = {"Auto palette": "auto", "Light glass": "light", "Neon cyberpunk": "neon_cyberpunk"}.get(hero_theme_label, "auto")
    public_hero_cards = st.toggle(
        "🌐 Public GitHub Card Sources (Flowbite · AntV · Tabler · More)",
        value=False,
        help="Scenes can use topic-matched repository artwork alongside NanoPro's own animated diagrams and card layouts. Supported image files are rasterized locally; animated GIF/APNG artwork is frame-seeked with the scene clock.",
        key="np_public_hero_cards",
    )
    st.markdown("**Repository Visual Source**")
    default_repository_sources = """https://github.com/magicuidesign/magicui
https://github.com/ibelick/ui-snippets
https://github.com/mermaid-js/mermaid
https://github.com/mingrammer/diagrams
https://github.com/tremorlabs/tremor
https://github.com/lucide-icons/lucide
https://github.com/tandpfun/skill-icons
https://github.com/simple-icons/simple-icons
https://github.com/xyflow/xyflow
https://github.com/motion-canvas/motion-canvas
https://github.com/remotion-dev/remotion
https://github.com/3b1b/manim
https://github.com/apache/echarts
https://github.com/shikijs/shiki
https://github.com/d2lang/d2
https://github.com/pmndrs/react-three-fiber
https://github.com/airbnb/lottie-web
https://github.com/VincentGarreau/particles.js
https://github.com/mattboldt/typed.js
https://github.com/rough-stuff/rough"""
    repository_input = st.text_area(
        "Selected public GitHub repositories (one URL per line)",
        value=st.session_state.get("np_repository_source", default_repository_sources),
        key="np_repository_source",
        placeholder="https://github.com/owner/repository-one\nhttps://github.com/owner/repository-two",
        height=160,
        help="Add public GitHub repositories, one per line. Supported image and 3D files are selected per scene. Source-code libraries are not executed as plugins; NanoPro's renderer creates the scene diagrams, code cards, charts, and motion.",
    )
    configured_repository_sources = normalize_github_repos(repository_input)
    # The toggle is authoritative. Default URLs remain visible as a convenient
    # source list, but must not silently turn the feature on while the toggle is
    # OFF. This keeps preview, stale detection, and export behavior consistent.
    repository_sources = configured_repository_sources if public_hero_cards else []
    repository_source = "|".join(repository_sources)
    if public_hero_cards and repository_sources:
        st.caption(f"✓ Active repository sources: {len(repository_sources)} · scene-specific layouts retained, matching repository artwork added")
    elif public_hero_cards:
        st.caption("✓ Bundled public sources active · add a repository URL to use repository-specific assets")
    elif configured_repository_sources:
        st.caption("○ Repository URLs saved but inactive · turn ON the switch to add public artwork")
    if public_hero_cards:
        st.caption("✓ Repository artwork is an additive layer; the AI storyboard still chooses each scene's visual layout")
        with st.expander("Asset format guide"):
            st.markdown(
                "**Direct image assets:** PNG, JPG/JPEG, WebP, BMP, GIF/APNG, TIFF and SVG. "
                "**3D assets:** GLB/GLTF, FBX and OBJ are rendered as local previews. "
                "GIF/APNG frames follow scene time; the final reel still uses NanoPro's scene animation and transitions.\n\n"
                "**Canva:** export artwork as PNG or SVG. **HTML5/CSS:** NanoPro renders its vetted local card templates; public repository scripts are not executed. "
                "**WebGL/WebGPU:** rendering technologies, not image-file types; 3D model files use the supported 3D preview path. "
                "**Lottie:** `.json` animation artifacts are mounted in the cinematic scene stage and synchronized to scene progress; SVG fallback remains available when a runtime or asset is unavailable.\n\n"
                "**Needs conversion before use as card art:** EPS, Illustrator AI, CorelDRAW CDR, Affinity Designer, DXF/DWG, WMF and EMF. Export these to SVG or PNG. "
                "OTF/TTF/WOFF2 are typefaces, not artwork; this GitHub visual picker does not import repository fonts. Configure local OTF/TTF fonts in NanoPro's font assets."
            )

    generate_clicked = st.button("Generate AI Video Blueprint (JSON)", type="primary", use_container_width=True)

    st.markdown("---")
    st.markdown("### ⚡ Compute & Studio Switcher")
    if IS_LOCAL:
        st.success("🟢 Active: **Local RTX 3050 Studio (:8502)**")
        c_sw1, c_sw2 = st.columns(2)
        with c_sw1:
            st.link_button("🎛️ Classic (:8501)", "http://localhost:8501", use_container_width=True)
        with c_sw2:
            st.link_button("🌐 Cloud v2.5", "https://nanopro-reel-maker-8502.streamlit.app/", use_container_width=True)
    else:
        st.info("☁️ Active: **Online Cloud Studio (v2.5)**")
        c_sw1, c_sw2 = st.columns(2)
        with c_sw1:
            st.link_button("⚡ Local v2.5 (:8502)", "http://localhost:8502", type="primary", use_container_width=True)
        with c_sw2:
            st.link_button("🎛️ Classic (:8501)", "http://localhost:8501", use_container_width=True)
        st.link_button("🌐 Classic Cloud Studio", "https://nanopro-reel-maker.streamlit.app/", use_container_width=True)
        st.caption(
            "⚡ Local Studio auto-starts at login (`install-autostart.bat`). "
            "If stopped, double-click `Start-Studio.bat` then click a Local button above."
        )

    st.markdown("---")
    st.markdown('<div class="field-label" style="font-size:11.5px;font-weight:600;color:#8da0bd">'
                f'Assets Tree (manifest.json · GitHub Synced) · <span class="np-chip-mini">{manifest.get("total_indexed", len(manifest.get("assets", [])))}</span></div>',
                unsafe_allow_html=True)
    st.caption(f"📁 {len(manifest.get('categories', {}))} Categories · Brand watermark `{DEFAULT_BRAND_WATERMARK}`")
    st.caption("Indexed = full manifest catalog · Shown = lightweight UI samples; blueprint selection remains deterministic and memory-safe.")
    st.markdown(assets_tree_html(manifest), unsafe_allow_html=True)

# derived export spec
is_local_machine = IS_LOCAL
export_spec = resolve_export_quality(export_key, is_local=is_local_machine)
if not is_local_machine and export_key == "auto_hardware":
    export_spec.update(fps=24, res_scale=1.0, frame_ext="jpg", x264_crf="20", x264_preset="ultrafast", key="cloud_fast_720p24")
export_fps = int(export_spec.get("fps") or VIDEO_FPS)
export_scale = float(export_spec.get("res_scale") or 1.0)
export_ext = str(export_spec.get("frame_ext") or "jpg")
fmt_spec = FORMAT_SPECS.get(chosen_format, FORMAT_SPECS["9:16"])
out_w = int(round(fmt_spec["width"] * export_scale))
out_h = int(round(fmt_spec["height"] * export_scale))
# Human-readable label for the *resolved* mode (e.g. Auto -> Local GPU 60fps),
# so the FPS readout states which quality/hardware profile it reflects.
export_mode = f"{'Local GPU' if export_spec.get('is_local') else 'Cloud'} · {str(export_spec.get('key') or 'auto').replace('_', ' ')}"

# ---------------------------------------------------------------------------
# ACTIONS
# ---------------------------------------------------------------------------
def _timeline_dur_mode(tl: Optional[Dict[str, Any]]) -> str:
    if not isinstance(tl, dict):
        return ""
    meta = tl.get("meta_director") if isinstance(tl.get("meta_director"), dict) else {}
    return str(tl.get("duration_mode") or meta.get("duration_mode") or "").strip().lower()


def _timeline_renderer_mode(tl: Optional[Dict[str, Any]]) -> str:
    """Return the renderer path recorded for a blueprint, with legacy-safe inference."""
    if not isinstance(tl, dict):
        return "legacy_static"
    meta = tl.get("meta_director") if isinstance(tl.get("meta_director"), dict) else {}
    recorded = str(meta.get("studio_renderer_mode") or tl.get("studio_renderer_mode") or "").strip().lower()
    if recorded in {"hybrid_auto", "html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "ai_cinema", "legacy_static"}:
        return recorded
    for scene in tl.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        visual = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
        card = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), dict) else {}
        if (str(visual.get("html") or visual.get("web_code") or card.get("html") or "").strip()
                or str(visual.get("visual_mode") or "").strip().lower() == "html25d"):
            return "html25d"
    return "legacy_static"


def _blueprint_stale_reason(tl: Optional[Dict[str, Any]], topic_val: str, dur_val: str, notes_val: str, repository_val: str = "", hero_toggle: bool = False, html25d_val: str = "") -> str:
    if not isinstance(tl, dict) or not (tl.get("scenes") or []):
        return "missing"
    tl_topic = str(tl.get("topic") or "").strip()
    if tl_topic and topic_val.strip() and tl_topic != topic_val.strip():
        return "topic_changed"
    tl_dur = _timeline_dur_mode(tl)
    if tl_dur and tl_dur != str(dur_val or "auto").strip().lower():
        return "duration_changed"
    tl_notes = str(tl.get("director_notes") or "").strip()
    if tl_notes != notes_val.strip():
        return "notes_changed"
    wanted_repos = normalize_github_repos(repository_val)
    actual_repos = normalize_github_repos(
        (tl.get("meta_director") or {}).get("repository_sources")
        or (tl.get("meta_director") or {}).get("repository_source")
    )
    if actual_repos != wanted_repos:
        return "repository_source_changed"
    # Rebuild old blueprints that do not have a per-scene repository decision.
    if str(repository_val or "").strip():
        scenes = tl.get("scenes") or []
        strict_count = 0
        for sc in scenes:
            data = sc.get("visual_data") or {}
            matched_asset = bool(data.get("repository_visual_layer") and data.get("public_hero_asset_path"))
            explicit_fallback = str(data.get("repository_asset_status") or "") == "native_fallback" and bool(data.get("repository_asset_error"))
            same_sources = set(normalize_github_repos(data.get("repository_sources") or data.get("repository_source"))) == set(wanted_repos)
            if (matched_asset or explicit_fallback) and same_sources:
                strict_count += 1
        if strict_count != len(scenes):
            return "repository_layer_incomplete"
    scenes_list = tl.get("scenes") or []
    # Toggling the public hero / repository card sources on or off must rebuild
    # the blueprint, otherwise the previous card mode stays baked into the
    # scenes (hero-only scenes keep rendering blank after the switch is off).
    hero_wanted = bool(hero_toggle) or bool(str(repository_val or "").strip())
    hero_present = any(
        str((sc.get("visual_data") or {}).get("visual_mode") or "").startswith("public_hero_")
        or bool((sc.get("visual_data") or {}).get("repository_visual_layer"))
        or str((sc.get("visual_data") or {}).get("repository_asset_status") or "") == "native_fallback"
        for sc in scenes_list
    )
    if hero_wanted != hero_present:
        return "public_hero_cards_changed"
    multi_block = [sc for sc in scenes_list if len(((sc.get("visual_data") or {}).get("blocks") or [])) >= 3]
    if multi_block and all(len(sc.get("beats") or []) < 3 for sc in multi_block):
        return "stale_beats"
    # HTML 2.5D mode is all-or-nothing: every scene must have HTML before render.
    if str(html25d_val or "").strip():
        scenes_with_html = sum(
            bool(
                str((sc.get("visual_data") or {}).get("html") or
                    (sc.get("visual_data") or {}).get("web_code") or
                    (sc.get("html_card_data") or {}).get("html") or "").strip()
            )
            for sc in scenes_list
        )
        if scenes_with_html != len(scenes_list):
            return "html25d_scene_html_incomplete"
    return ""


_STAGE_LABELS = {
    "starting": "Starting render",
    "blueprint": "AI Director blueprint",
    "voice": "Voiceover & word sync",
    "visual_qa": "Visual QA review",
    "frames": "Rendering scene frames",
    "render": "Rendering scene frames",
    "encode": "Encoding final MP4",
    "done": "Finalizing",
    # HTML 2.5D specific stages
    "html25d_prepare": "HTML 2.5D scene prepared",
    "html25d_chromium": "Playwright Chromium started",
    "html25d_capture": "Capturing PNG frames (Playwright)",
    "html25d_voice_sync": "Voice sync & karaoke",
    "html25d_compose": "PNG + audio composition",
    "html25d_mp4": "Final MP4 ready",
}


def _fmt_clock(seconds: float) -> str:
    seconds = max(0, int(seconds))
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}:{secs:02d}" if minutes else f"{secs}s"


def _friendly_stage(stage: str) -> str:
    key = str(stage or "").strip().lower()
    return _STAGE_LABELS.get(key, key.replace("_", " ").title() or "Rendering")


def _render_started_at(job: Dict[str, Any], job_id: str, now: Optional[float] = None) -> float:
    """Return a stable start time, even for jobs saved by an older app version."""
    now = time.time() if now is None else float(now)
    clock_key = f"_np_render_started_at_{job_id}"
    remembered = st.session_state.get(clock_key)
    candidates = (job.get("started_at"), job.get("created_at"), remembered, job.get("last_update_at"))
    started_at = None
    for candidate in candidates:
        try:
            value = float(candidate)
        except (TypeError, ValueError):
            continue
        if 0 < value <= now:
            started_at = value
            break
    if started_at is None:
        started_at = now
    # Keep the earliest valid timestamp for this job across Streamlit reruns.
    if remembered:
        try:
            started_at = min(started_at, float(remembered))
        except (TypeError, ValueError):
            pass
    st.session_state[clock_key] = started_at
    return started_at


def _active_render_job() -> Optional[Dict[str, Any]]:
    """Snapshot of the in-flight render job, or None when nothing is running."""
    job_id = st.session_state.get("np_async_render_job")
    if not job_id:
        return None
    with _ASYNC_RENDER_LOCK:
        job = _ASYNC_RENDER_JOBS.get(job_id)
        if job:
            return dict(job)
    try:
        return json.loads((OUTPUT_DIR / ".render_jobs" / f"{job_id}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _persist_render_job(job_id: str, job: Dict[str, Any]) -> None:
    job_dir = OUTPUT_DIR / ".render_jobs"
    job_dir.mkdir(parents=True, exist_ok=True)
    target = job_dir / f"{job_id}.json"
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(job, ensure_ascii=False, default=str), encoding="utf-8")
    temp.replace(target)


def _start_async_render(
    *,
    timeline_value: Dict[str, Any],
    topic_value: str,
    dur_value: str,
    notes_value: str,
    repository_value: str,
    public_sources: bool,
    auto_vary: bool,
    voice_value: str,
    elevenlabs_value: str,
    format_value: str,
    export_value: str,
    local_value: bool,
    caption_value: str,
    bgm_value: str,
    bgm_volume_value: float,
    voice_delivery_value: str,
    voice_rate_value: int,
    voice_pitch_value: int,
    vocal_eq_value: bool,
    renderer_mode_value: str = "legacy_static",
    repeat_rerender: bool = False,
) -> str:
    """Start one render without blocking the Streamlit script.

    The worker never touches Streamlit APIs or session state.  It only updates
    a small shared job record; the fragment below reads that record and
    refreshes the gallery while scene frame directories are being written.
    """
    from core.render_control import RenderCancelled, clear_job_cancel, register_job_cancel
    job_id = uuid.uuid4().hex[:12]
    cancel_ev = register_job_cancel(job_id)
    with _ASYNC_RENDER_LOCK:
        _ASYNC_RENDER_JOBS[job_id] = {
            "status": "running", "progress": 0, "stage": "starting",
            "message": "Starting render…", "logs": [], "result": None,
            "timeline": timeline_value, "error": "",
            "started_at": time.time(), "created_at": time.time(), "stage_started_at": time.time(),
            "last_update_at": time.time(), "completed_scenes": 0,
            "total_scenes": len(rows_from_timeline(timeline_value)),
        }
        _persist_render_job(job_id, _ASYNC_RENDER_JOBS[job_id])

    def update(stage: str = "", progress: Optional[int] = None, message: str = "", **_kw: Any) -> None:
        if cancel_ev.is_set():
            raise RenderCancelled("Render stopped by user.")
        with _ASYNC_RENDER_LOCK:
            job = _ASYNC_RENDER_JOBS.get(job_id)
            if not job or job.get("status") == "stopping":
                if cancel_ev.is_set():
                    raise RenderCancelled("Render stopped by user.")
                return
            job["last_update_at"] = time.time()
            if progress is not None:
                job["progress"] = min(100, max(0, int(progress)))
            if stage:
                if job.get("stage") != stage:
                    job["stage_started_at"] = time.time()
                job["stage"] = stage
            if message:
                job["message"] = message
                job["logs"].append(f"[{time.strftime('%H:%M:%S')}] {stage}: {message}")
                job["logs"] = job["logs"][-80:]
            if _kw.get("audio_path"):
                job["audio_path"] = str(_kw["audio_path"])
                job["audio_duration"] = _kw.get("audio_duration")
                job["audio_status"] = _kw.get("audio_status")
            for key in ("completed_scenes", "active_scene", "frame_current", "frame_total", "encode_current", "encode_total"):
                if key in _kw:
                    job[key] = _kw[key]
            _persist_render_job(job_id, job)

    def worker() -> None:
        try:
            update("starting", 1, "Background render worker started")
            timeline = timeline_value
            stale = _blueprint_stale_reason(
                timeline, topic_value, dur_value, notes_value, repository_value, public_sources,
                html25d_val="html25d" if renderer_mode_value == "html25d" else "",
            )
            if stale or repeat_rerender:
                why = stale or "auto-rotating cards for repeat render"
                update("blueprint", 4, f"Refreshing blueprint ({why}) for {dur_value}…")
                timeline = build_blueprint(
                    update,
                    topic=topic_value,
                    duration_mode=dur_value,
                    voice=voice_value,
                    format_ratio=format_value,
                    notes=notes_value,
                    viral_context={
                        "mode": viral_mode,
                        "platform": viral_platform,
                        "comment": viral_comment,
                        "auto_generate_3d": bool(auto_gen_clay),
                        "visual_emphasis": visual_emphasis,
                        "public_hero_cards": bool(public_sources),
                        "repository_source": repository_value,
                        "html25d_mode": "html25d" if renderer_mode_value == "html25d" else "",
                        "use_blender_3d": bool(st.session_state.get("np_use_blender_3d", False)),
                    },
                    variation_run=None if auto_vary else 0,
                    speech_rate_pct=int(voice_rate_value or 0),
                )
            with _ASYNC_RENDER_LOCK:
                _ASYNC_RENDER_JOBS[job_id]["timeline"] = timeline
            result = render_reel(
                update, timeline, voice=voice_value,
                elevenlabs_model=elevenlabs_value, format_ratio=format_value,
                export_key=export_value, is_local=local_value,
                caption_style=caption_value, platform_safe_zone="instagram_reels",
                bgm_style=bgm_value, bgm_volume=bgm_volume_value, watermark=DEFAULT_BRAND_WATERMARK,
                voice_delivery=voice_delivery_value, voice_rate_pct=voice_rate_value,
                voice_pitch_hz=voice_pitch_value, vocal_eq=vocal_eq_value,
                cancel_event=cancel_ev,
            )
            with _ASYNC_RENDER_LOCK:
                job = _ASYNC_RENDER_JOBS[job_id]
                job.update(status="done", progress=100, stage="done", message="Reel ready", result=result, timeline=timeline)
                job["last_update_at"] = time.time()
                _persist_render_job(job_id, job)
        except RenderCancelled:
            with _ASYNC_RENDER_LOCK:
                job = _ASYNC_RENDER_JOBS.get(job_id)
                if job:
                    job.update(status="cancelled", stage="cancelled", message="Render stopped by user.", error="")
                    job["last_update_at"] = time.time()
                    job["logs"].append(f"[{time.strftime('%H:%M:%S')}] stopped: Render stopped cleanly by user.")
                    _persist_render_job(job_id, job)
        except Exception as exc:  # noqa: BLE001
            with _ASYNC_RENDER_LOCK:
                job = _ASYNC_RENDER_JOBS.get(job_id)
                if job:
                    if cancel_ev.is_set():
                        job.update(status="cancelled", stage="cancelled", message="Render stopped by user.", error="")
                    else:
                        job.update(status="error", stage="error", error=f"{type(exc).__name__}: {exc}", message="Render failed")
                    job["last_update_at"] = time.time()
                    _persist_render_job(job_id, job)
        finally:
            clear_job_cancel(job_id)

    threading.Thread(target=worker, name=f"nanopro-render-{job_id}", daemon=True).start()
    return job_id


@st.fragment(run_every=2)
def _render_live_preview() -> None:
    """Refresh progress and scene posters while the final MP4 is rendering."""
    job_id = st.session_state.get("np_async_render_job")
    if not job_id:
        return
    with _ASYNC_RENDER_LOCK:
        job = dict(_ASYNC_RENDER_JOBS.get(job_id) or {})
        if not job:
            try:
                job = json.loads((OUTPUT_DIR / ".render_jobs" / f"{job_id}.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                job = {}
        job["logs"] = list(job.get("logs") or [])
    if not job:
        return
    status = str(job.get("status") or "running")
    if status == "stopping":
        now = time.time()
        stop_elapsed = max(0.0, now - float(job.get("stopping_at") or now))
        worker_name = f"nanopro-render-{job_id}"
        worker_alive = any(thread.name == worker_name and thread.is_alive() for thread in threading.enumerate())
        st.markdown(
            '<div class="np-render" style="border-color:rgba(251,191,36,0.55);background:linear-gradient(145deg,rgba(46,32,8,0.92),rgba(18,14,8,0.95));">'
            '<div class="np-render-top"><span class="np-render-live-dot" style="background:#fbbf24;box-shadow:0 0 12px #fbbf24;"></span>'
            '<span class="np-render-stage" style="color:#fde68a;">⏳ Stopping render…</span>'
            f'<span class="np-render-pct" style="color:#fbbf24;">{_fmt_clock(stop_elapsed)}</span></div>'
            '<div class="np-render-msg" style="color:#fef3c7;">Closing Chrome / FFmpeg workers cleanly. Please wait a moment…</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        if not worker_alive or stop_elapsed >= 8.0:
            st.session_state["last_render_flash_warn"] = "🛑 Render stopped cleanly."
            st.session_state.pop("np_async_render_job", None)
            st.rerun()
        return
    if status == "cancelled":
        st.warning("🛑 Render stopped by user. Your blueprint is preserved — edit or click Render again anytime.")
        st.session_state.pop("np_async_render_job", None)
        return
    if status == "running":
        live_timeline = job.get("timeline") or st.session_state.get("timeline")
        live_rows = rows_from_timeline(live_timeline)
        total_scenes = int(job.get("total_scenes") or len(live_rows) or 0)
        now = time.time()
        job_started_at = _render_started_at(job, str(job_id), now)
        rendered = min(total_scenes, int(job.get("completed_scenes") or 0))
        pct = max(0, min(100, int(job.get("progress") or 0)))
        elapsed = max(0.0, now - job_started_at)
        stage_label = _friendly_stage(str(job.get("stage") or ""))
        eta_txt = f"~{_fmt_clock(elapsed * (100 - pct) / pct)} left" if pct >= 6 else "estimating…"
        scenes_txt = f"{rendered}/{total_scenes} scenes rendered" if total_scenes else "preparing scenes…"
        last_update_age = max(0.0, now - float(job.get("last_update_at") or job_started_at))
        stage_elapsed = max(0.0, now - float(job.get("stage_started_at") or job_started_at))
        frame_current = int(job.get("frame_current") or 0)
        frame_total = int(job.get("frame_total") or 0)
        encode_current = float(job.get("encode_current") or 0.0)
        encode_total = float(job.get("encode_total") or 0.0)
        active_scene = int(job.get("active_scene") or 0)
        worker_name = f"nanopro-render-{job_id}"
        worker_alive = any(thread.name == worker_name and thread.is_alive() for thread in threading.enumerate())
        audio_path = Path(str(job.get("audio_path") or ""))
        audio_ready = audio_path.is_file()

        audio_chip = ""
        if audio_ready:
            dur = job.get("audio_duration")
            audio_chip = (
                '<div class="np-render-audio"><span class="np-chip ok"><i></i>Voice ready'
                + (f' · {esc(dur)}s' if dur else "")
                + "</span></div>"
            )
        st.markdown(
            '<div class="np-render">'
            '<div class="np-render-top"><span class="np-render-live-dot"></span>'
            f'<span class="np-render-stage">🎬 {esc(stage_label)}</span>'
            f'<span class="np-render-pct">{pct}%</span></div>'
            f'<div class="np-render-track"><div class="np-render-fill" style="width:{pct}%"></div></div>'
            '<div class="np-render-meta">'
            f'<span>⏱ Elapsed <b>{_fmt_clock(elapsed)}</b></span>'
            f'<span>⏳ <b>{esc(eta_txt)}</b></span>'
            f'<span>🎞 <b>{esc(scenes_txt)}</b></span></div>'
            '<div class="np-render-meta">'
            f'<span>Stage time <b>{_fmt_clock(stage_elapsed)}</b></span>'
            f'<span>Last update <b>{_fmt_clock(last_update_age)} ago</b></span>'
            f'<span>Worker <b>{"active" if worker_alive else "stopped"}</b></span>'
            + (f'<span>Encode <b>{_fmt_clock(encode_current)}/{_fmt_clock(encode_total)}</b></span>' if stage_label == _friendly_stage("encode") and encode_total else (f'<span>Scene <b>{active_scene}/{total_scenes} · frame {frame_current}/{frame_total}</b></span>' if frame_total else ''))
            + '</div>'
            f'<div class="np-render-msg">{esc(str(job.get("message") or "Rendering your reel…"))}</div>'
            f'{audio_chip}'
            '</div>',
            unsafe_allow_html=True,
        )
        if last_update_age >= 180 and worker_alive:
            st.warning(
                f"Render worker is active, but has sent no progress update for {_fmt_clock(last_update_age)}. "
                f"It is still in {stage_label} ({_fmt_clock(stage_elapsed)})."
            )
        elif not worker_alive and elapsed >= 5:
            st.error(
                f"Render worker stopped after {_fmt_clock(elapsed)} without finishing. "
                f"Last stage: {stage_label}; last update {_fmt_clock(last_update_age)} ago."
            )
        elif audio_ready:
            st.caption(f"Voice track ready · {esc(job.get('audio_status') or 'audio generated')}")
        if live_rows:
            st.caption(
                f"Live image previews are disabled for faster rendering · "
                f"{rendered}/{len(live_rows)} scenes complete. The scene gallery appears when the reel is ready."
            )
        if st.button("🛑 Stop Render", key=f"np_stop_render_{job_id}", use_container_width=True, help="Immediately signals the background worker, Playwright Chrome, and FFmpeg to stop cleanly."):
            from core.render_control import cancel_job
            cancel_job(str(job_id))
            with _ASYNC_RENDER_LOCK:
                _live_j = _ASYNC_RENDER_JOBS.get(str(job_id))
                if _live_j:
                    _live_j["status"] = "stopping"
                    _live_j["stopping_at"] = time.time()
                    _live_j["message"] = "Stopping render… closing Chrome / FFmpeg workers."
                    _live_j["last_update_at"] = time.time()
                    _live_j["logs"].append(f"[{time.strftime('%H:%M:%S')}] stop_requested: Stop button clicked by user.")
                    _persist_render_job(str(job_id), _live_j)
            st.rerun()
        st.caption("Use **🛑 Stop Render** above to halt Chrome/FFmpeg cleanly (Streamlit's top-right Stop only pauses the UI refresh).")
        recent_logs = list(job.get("logs") or [])[-6:]
        if recent_logs:
            with st.expander("Recent render events", expanded=False):
                st.code("\n".join(recent_logs), language="log")
        return
    if status == "error":
        st.error(str(job.get("error") or "Render failed"))
        st.session_state.pop("np_async_render_job", None)
        return
    result = job.get("result") or {}
    st.session_state.result = result
    if job.get("timeline"):
        st.session_state.timeline = job["timeline"]
    st.session_state.logs = list(job.get("logs") or [])
    st.session_state["_user_edited_timeline"] = False
    st.session_state["_last_rendered_seed"] = str((st.session_state.get("timeline") or {}).get("render_seed") or "")
    st.session_state["last_render_flash"] = f"Reel ready in {result.get('elapsed_sec')}s 🎉"
    save_studio_checkpoint(topic.strip(), st.session_state.timeline, result, st.session_state.logs)
    st.session_state.pop("np_async_render_job", None)
    st.rerun()


if "_prev_dur_key" not in st.session_state:
    _init_tl = st.session_state.get("timeline")
    st.session_state["_prev_dur_key"] = _timeline_dur_mode(_init_tl) or str(dur_key)

_dur_dropdown_changed = str(dur_key) != str(st.session_state.get("_prev_dur_key") or dur_key)
if _dur_dropdown_changed:
    st.session_state["_prev_dur_key"] = str(dur_key)
    st.session_state.result = None

# Never auto-generate or auto-refresh blueprints without an explicit button click.
_need_auto_refresh = False

reroll_requested = bool(st.session_state.pop("np_reroll_requested", False))
html25d_pending = bool(st.session_state.pop("np_html25d_pending", False))
_saved_renderer_mode = _timeline_renderer_mode(st.session_state.get("timeline"))
_selected_vm = str(st.session_state.get("np_ctr_vm_sel") or "hybrid_auto")
_use_hybrid_auto = _selected_vm == "hybrid_auto"
_use_radial_universe = _selected_vm == "radial_universe"
_use_ai_direct_code = _selected_vm == "ai_direct_code"
_use_living_diagram = _selected_vm == "living_diagram"
_use_studio_templates = _selected_vm in {"hybrid_auto", "studio_template", "living_diagram", "ai_direct_code", "radial_universe"}
_use_ai_cinema = False
_html25d_requested = bool(
    html25d_pending
    or _selected_vm in {"hybrid_auto", "HTML 2.5D Card", "studio_template", "living_diagram", "ai_direct_code", "radial_universe"}
    or (not generate_clicked and not html25d_pending and _saved_renderer_mode in {"hybrid_auto", "html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe"})
)
_is_html25d_active = _html25d_requested

_emphasis_note_map = {
    "auto": "",
    "interactive_ui": "Prefer laptop_demo, before_after_slider, browser_highlight, page_scroll interactive UI visuals.",
    "architecture_brands": "Emphasize file_transfer, star_hub, normalized_chain with real cloud & tech brand logos.",
    "code_benchmark": "Emphasize code_snippet, sql_table, metric_bars and extrude_stat benchmark visuals.",
}
_extra_emphasis = _emphasis_note_map.get(str(visual_emphasis or "auto"), "")
effective_notes = (
    f"{director_notes.strip()}\n{_extra_emphasis}".strip()
    if _extra_emphasis and _extra_emphasis not in str(director_notes or "")
    else str(director_notes or "").strip()
)
# Only the dedicated HTML 2.5D action should ask the Director for HTML cards.
_html25d_note = "HTML 2.5D CARD MODE: generate visual_data.html + visual_data.css + visual_data.svg per scene."
if _html25d_requested:
    if _html25d_note not in effective_notes:
        effective_notes = (effective_notes + "\n" + _html25d_note).strip()

if generate_clicked or _need_auto_refresh or reroll_requested or html25d_pending:
    if not topic.strip():
        st.warning("Please enter a topic first.")
    else:
        status = st.empty()
        bar = st.progress(0)

        def emit(stage: str = "", progress: Optional[int] = None, message: str = "", **_kw: Any) -> None:
            if progress is not None:
                bar.progress(min(100, max(0, int(progress))))
            if message:
                status.markdown(f":blue[**{stage or 'blueprint'}**] · {message}")
                st.session_state.logs.append(f"[{time.strftime('%H:%M:%S')}] {stage}: {message}")

        try:
            _sync_r2_clay_once()
            tl = build_blueprint(
                emit,
                topic=topic.strip(),
                duration_mode=dur_key,
                voice=chosen_voice,
                format_ratio=chosen_format,
                notes=effective_notes,
                viral_context={
                    "mode": viral_mode,
                    "platform": viral_platform,
                    "comment": viral_comment,
                    "auto_generate_3d": bool(auto_gen_clay),
                    "visual_emphasis": visual_emphasis,
                    "public_hero_cards": bool(public_hero_cards),
                    "repository_source": repository_source,
                    "repository_sources": repository_sources,
                    "html25d_mode": "html25d" if _html25d_requested else "",
                    "use_blender_3d": bool(use_blender_3d and _bl_connected),
                },
                variation_run=None if (auto_vary_cards or reroll_requested or html25d_pending) else 0,
                speech_rate_pct=int(voice_rate_pct or 0),
            )
            _target_mode = (
                "hybrid_auto" if _use_hybrid_auto
                else ("radial_universe" if _use_radial_universe
                else ("ai_direct_code" if _use_ai_direct_code
                else ("living_diagram" if _use_living_diagram
                else ("studio_template" if _use_studio_templates else ("html25d" if _html25d_requested else "legacy_static")))))
            )
            tl.setdefault("meta_director", {})["studio_renderer_mode"] = _target_mode
            tl["studio_renderer_mode"] = _target_mode
            if _use_hybrid_auto:
                from core.hybrid_director import apply_hybrid_routes
                apply_hybrid_routes(tl, blender_connected=bool(use_blender_3d and _bl_connected))
                for _tsc in tl.get("scenes") or []:
                    _tsc["topic"] = topic.strip()
                tl["storyboard"] = scene_storyboard(tl)
            elif _use_studio_templates or _use_ai_cinema:
                for _tsc in tl.get("scenes") or []:
                    _tsc["studio_renderer_mode"] = _target_mode
                    _tsc.setdefault("visual_data", {})["studio_renderer_mode"] = _target_mode
                    _tsc["topic"] = topic.strip()
            clay_st = str((tl.get("assets") or {}).get("clay_3d_status") or "")
            if clay_st == "generated":
                st.session_state.logs.append(f"[{time.strftime('%H:%M:%S')}] clay_3d: generated & saved new 3D sprite (+ manifests/R2)")
            elif clay_st:
                st.session_state.logs.append(f"[{time.strftime('%H:%M:%S')}] clay_3d: status={clay_st}")
            st.session_state.timeline = tl
            st.session_state["_user_edited_timeline"] = False
            st.session_state.result = None
            # Store html_card_data per scene so 5-tab sub-panel reflects AI output immediately
            if _html25d_requested:
                # Clear stale per-scene editor cache so fresh AI code displays immediately.
                for _old_k in [k for k in list(st.session_state.keys()) if k.startswith("np_html25d_") and k not in ("np_html25d_scene_sel", "np_html25d_pending", "np_html25d_preview_layer")]:
                    st.session_state.pop(_old_k, None)
                from core.html25d_engines import ALL_ENGINE_KEYS as _SYNC_EK
                _hcd_count = 0
                _eng_total = 0
                for _hcd_i, _hcd_sc in enumerate(tl.get("scenes") or []):
                    _hcd_vd = _hcd_sc.get("visual_data") or {}
                    _hcd_dst = _hcd_sc.setdefault("html_card_data", {})
                    _html_raw = str(_hcd_vd.get("html") or _hcd_vd.get("web_code") or "").strip()
                    if _html_raw:
                        _hcd_dst.update({
                            "html":   _html_raw,
                            "css":    str(_hcd_vd.get("css") or "").strip(),
                            "svg":    str(_hcd_vd.get("svg") or "").strip(),
                            "lottie": _hcd_vd.get("lottie") or {},
                            "title":  str(_hcd_vd.get("title") or _hcd_sc.get("title") or f"Scene {_hcd_i + 1}"),
                            "badge":  str(_hcd_sc.get("role") or "content").upper(),
                        })
                        _hcd_count += 1
                    for _ek in _SYNC_EK:
                        _ev = str(_hcd_vd.get(_ek) or _hcd_dst.get(_ek) or "").strip()
                        if _ev:
                            _hcd_dst[_ek] = _ev
                            _hcd_dst[f"ai_authored_{_ek}"] = True
                            _hcd_dst[f"engine_source_{_ek}"] = str(_hcd_vd.get(f"engine_source_{_ek}") or _hcd_dst.get(f"engine_source_{_ek}") or "ai")
                            _eng_total += 1
                    _rv_url = str(_hcd_vd.get("rive_url") or _hcd_dst.get("rive_url") or "").strip()
                    if _rv_url:
                        _hcd_dst["rive_url"] = _rv_url
                    _bpy_raw = str(_hcd_vd.get("blender_py") or _hcd_dst.get("blender_py") or "").strip()
                    if _bpy_raw:
                        _hcd_dst["blender_py"] = _bpy_raw
                        _hcd_dst["ai_authored_blender_py"] = True
                        _hcd_dst["engine_source_blender_py"] = str(_hcd_vd.get("engine_source_blender_py") or _hcd_dst.get("engine_source_blender_py") or "ai")
                    if _hcd_vd.get("use_blender_3d"):
                        _hcd_dst["use_blender_3d"] = True
                    if _hcd_vd.get("active_engines") and not _hcd_dst.get("active_engines"):
                        _hcd_dst["active_engines"] = list(_hcd_vd.get("active_engines"))
                if _hcd_count or _eng_total:
                    st.session_state.timeline = tl
                    _ts = __import__("time").strftime("%H:%M:%S")
                    st.session_state.logs.append(f"[{_ts}] html25d: {_hcd_count}/{len(tl.get('scenes', []))} HTML cards · {_eng_total} engine layers synced")
            save_studio_checkpoint(topic.strip(), tl, None, st.session_state.logs)
            # Do not pin the topic into the URL so refreshing returns cleanly to Home.
            bar.progress(100)
            _v_no = int((tl.get("meta_director") or {}).get("variation_run") or 1)
            status.success(f"Blueprint ready (Variation #{_v_no}) · {len(tl.get('scenes', []))} scenes · {tl.get('total_duration_sec')}s")
            st.toast(f"Blueprint ready · Variation #{_v_no}", icon="✅")
        except Exception as exc:  # noqa: BLE001
            _blueprint_trace = traceback.format_exc()
            status.error(f"Blueprint failed: {type(exc).__name__}: {exc}")
            st.session_state.logs.append(
                f"[{time.strftime('%H:%M:%S')}] blueprint_error: {type(exc).__name__}: {exc}\n{_blueprint_trace}"
            )
            with st.expander("Blueprint error details (copy this traceback)", expanded=True):
                st.code(_blueprint_trace, language="text")

# current state
timeline = st.session_state.get("timeline")
rows = rows_from_timeline(timeline)
live_config = runtime_config(
    config,
    topic,
    timeline,
    runtime={
        "format": chosen_format,
        "width": out_w,
        "height": out_h,
        "fps": export_fps,
        "duration_mode": dur_key,
        "voice_engine": "elevenlabs" if voice_engine == "ElevenLabs AI" else "edge-tts",
        "voice": chosen_voice,
        "voice_delivery": voice_delivery,
        "voice_rate_pct": voice_rate_pct,
        "voice_pitch_hz": voice_pitch_hz,
        "vocal_eq": vocal_eq,
        "language": language,
        "caption_style": caption_style,
        "platform_safe_zone": "instagram_reels",
        "bgm_style": bgm_style,
        "bgm_volume": bgm_volume,
        "export_key": export_key,
        "export_mode": export_mode,
    },
)
live_project = live_config.get("project", {})
production_contract = build_production_contract(live_config, timeline, manifest)
viral_pack = build_viral_pack(
    topic,
    language=language,
    mode=viral_mode,
    platform=viral_platform,
    comment=viral_comment,
    series_name=viral_series_name,
    episodes=viral_episodes,
    timeline=timeline,
)

if st.session_state.get("result"):
    frame_uri = None
    preview_scene = 1
else:
    preview_scene = 1
    frame_uri = None

total_duration = sum(float(r.get("duration", 0) or 0) for r in rows)
hero_card_count = sum(1 for r in rows if str(r.get("visual_mode") or "").startswith("public_hero_") or str(r.get("visual_mode") or "").startswith("html25d__") or r.get("repository_asset_path"))
repository_3d_card_count = sum(1 for r in rows if str(r.get("repository_asset_kind") or "").lower() == "3d")
res_label = f"{out_w}x{out_h}"
monitor, monitor_rows = monitor_snapshot(timeline, st.session_state.get("result"), st.session_state.get("logs") or [])

# ---------------------------------------------------------------------------
# CENTER + RIGHT
# ---------------------------------------------------------------------------
center, right = st.columns([2.25, 1.35], gap="medium")

with center:
    _cur_var_run = int(((timeline or {}).get("meta_director") or {}).get("variation_run") or 0)
    _var_chip = f'<span class="np-chip">Variation #{_cur_var_run}</span>' if _cur_var_run > 0 else ""
    _chips_3d = f'<span class="np-chip ok">{repository_3d_card_count} 3D Repo Cards</span>' if repository_3d_card_count else ""
    st.markdown(
        f'<div class="np-topbar">'
        f'<div class="np-crumbs"><span class="np-crumb-muted">Projects</span><span class="np-sep">/</span>'
        f'<span class="np-crumb-muted">{esc(live_project.get("workspace", "Projects"))}</span><span class="np-sep">/</span>'
        f'<span class="np-crumb-muted">{esc(live_project.get("brand", "@MangeshDataAI"))}</span><span class="np-sep">/</span>'
        f'<span class="np-crumb-active">{esc(live_project.get("name") or topic_project_name(topic))}</span></div>'
        f'<div class="np-chips">'
        f'<span class="np-chip">{len(rows)} Scenes</span>'
        f'<span class="np-chip">{hero_card_count} Main Visual / Hero Cards</span>'
        f'{_chips_3d}'
        f'<span class="np-chip">{total_duration:.1f}s</span>'
        f'{_var_chip}'
        f'<span class="np-chip">{res_label}</span>'
        + (f'<span class="np-chip" style="background:rgba(56,189,248,0.15);border-color:rgba(56,189,248,0.4);color:#38bdf8">🌐 HTML 2.5D · Playwright</span>' if _is_html25d_active else '<span class="np-chip">🖌 Legacy Pillow Render</span>')
        + f'<span class="np-chip ok"><i></i>FFmpeg Render Ready</span>'
        f'<span class="np-chip">Manifest: {manifest.get("total_indexed", len(manifest.get("assets", [])))} Assets</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    tab_story, tab_viral, tab_monitor, tab_json, tab_assets, tab_queue = st.tabs(
        ["▤ AI Storyboard", "🚀 Viral Toolkit", "◉ Monitor", "{ } JSON Editor", "◍ Asset Mapper", "≡ Render Queue"]
    )

    with tab_story:
        if rows and st.button("🎲 Re-Roll Different Cards & Visual Mix (Same Topic)", key="np_reroll_cards_btn"):
            st.session_state["np_reroll_requested"] = True
            st.rerun()

        # -----------------------------------------------------------------------
        # ▦ Visual Model for Hero Card  — inside AI Storyboard tab
        # -----------------------------------------------------------------------
        _ctr_vm_options = ["hero_card", "HTML 2.5D Card", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "hybrid_auto"]
        _ctr_vm_labels  = {
            "hero_card":       "hero_card (Legacy Static)",
            "HTML 2.5D Card":  "HTML 2.5D Card (Legacy 45 Engines)",
            "studio_template": "Studio Templates (Kinetic Cards)",
            "living_diagram":  "Living Vector Diagrams (Studio 2.5D)",
            "ai_direct_code":  "AI Direct Code (Groq 120B Custom Code)",
            "radial_universe": "Radial Camera Universe (Ref5 Mind-Map Flythrough)",
            "hybrid_auto":     "🔥 Hybrid Auto-Director (Best Engine Per Scene) [DEFAULT]",
        }
        _ctr_vm_sel = st.selectbox(
            "▦ Visual Model for Hero Card",
            _ctr_vm_options,
            format_func=lambda k: _ctr_vm_labels.get(k, k),
            index=6,
            key="np_ctr_vm_sel",
        )
        # Save index so selection persists across reruns

        if _ctr_vm_sel in {"hybrid_auto", "HTML 2.5D Card", "studio_template", "living_diagram", "ai_direct_code", "radial_universe"} and not timeline:
            _w_lbl, _w_desc, _w_cam = _renderer_mode_meta(_ctr_vm_sel, use_blender=bool(use_blender_3d and _bl_connected))
            st.markdown(
                f"""<div style="padding:26px 26px;border-radius:18px;border:1px solid rgba(56,189,248,0.28);
                background:linear-gradient(145deg,rgba(15,23,42,0.92),rgba(8,12,24,0.96));margin:8px 0 14px;">
                <div style="font-size:20px;font-weight:800;color:#eaf2ff;margin-bottom:6px;">
                🎬 Welcome to NanoPro Studio</div>
                <div style="font-size:12px;color:#7dd3fc;margin-bottom:10px;">
                <b>{esc(_w_lbl)}</b> · {esc(_w_desc)} · 🎥 {esc(_w_cam)}</div>
                <div style="font-size:13.5px;color:#9fb2cc;line-height:1.6;">
                1️⃣ डाव्या बाजूला <b>Enter Topic / Scenario</b> टाका (किंवा <b>1-Click Creator Hook Starter</b> निवडा).<br/>
                2️⃣ खालील <b>Generate Blueprint ({esc(_w_lbl)})</b> क्लिक करा.<br/>
                3️⃣ Storyboard व 1-Click Scene Preview पाहून <b>RENDER FINAL 9:16 REEL (.MP4)</b> वर क्लिक करा.
                </div></div>""",
                unsafe_allow_html=True,
            )
            _hc1, _hc2 = st.columns([2.2, 1.0])
            with _hc1:
                if st.button(
                    f"⚡ Generate Blueprint ({_ctr_vm_sel.replace('_', ' ').title()})",
                    type="primary",
                    use_container_width=True,
                    key="np_gen_html25d_bp_home",
                ):
                    if not topic.strip():
                        st.warning("आधी डाव्या बाजूला Topic / Scenario टाका.")
                    else:
                        st.session_state["np_html25d_pending"] = True
                        st.rerun()
            with _hc2:
                if CHECKPOINT_DIR.exists() and any(CHECKPOINT_DIR.glob("*.json")):
                    if st.button("↺ Restore Last Draft", use_container_width=True, key="np_restore_last_draft"):
                        _cp = load_studio_checkpoint()
                        if isinstance(_cp.get("timeline"), dict):
                            st.session_state["timeline"] = _cp["timeline"]
                            st.session_state["_checkpoint_restored"] = True
                        if isinstance(_cp.get("result"), dict):
                            _sv = str(_cp["result"].get("video_path") or "")
                            if not _sv or Path(_sv).exists():
                                st.session_state["result"] = _cp["result"]
                        if isinstance(_cp.get("logs"), list):
                            st.session_state["logs"] = [str(x) for x in _cp["logs"]][-80:]
                        if _cp.get("topic"):
                            st.session_state[_topic_key()] = str(_cp["topic"])
                            st.session_state["np_topic"] = str(_cp["topic"])
                        st.rerun()
        elif _ctr_vm_sel in {"hybrid_auto", "HTML 2.5D Card", "studio_template", "living_diagram", "ai_direct_code", "radial_universe"}:
            _act_lbl, _act_desc, _act_cam = _renderer_mode_meta(_ctr_vm_sel, use_blender=bool(use_blender_3d and _bl_connected))
            st.caption(f"🟢 Active: **{_act_lbl}** — {_act_desc} · 🎥 {_act_cam}")

            # ---- Build scene-aware content ----------------------------------
            _ctr_topic = str(topic or "Tech Topic").strip() or "Tech Topic"

            # ----------------------------------------------------------------
            # Pick the best available scene for preview
            # ----------------------------------------------------------------
            _ctr_tl_scenes = (timeline or {}).get("scenes") if isinstance(timeline, dict) else None
            _ctr_scene_title = "Scene 1"
            _ctr_scene_html: str = ""
            _ctr_scene_css: str = ""
            _ctr_scene_svg: str = ""
            _ctr_scene_lottie: Dict[str, Any] = {}
            _ctr_scene_canvas: str = ""
            _ctr_scene_three: str = ""
            _ctr_scene_gsap: str = ""
            _ctr_scene_rive: str = ""
            _ctr_scene_rive_url: str = ""
            # Extended engine family (see core.web_generative_engine._EXTRA_ENGINE_SPECS).
            _np_extra_keys = (
                "babylon", "anime", "typed", "particles", "d3", "echarts",
                "chartjs", "mermaid", "cytoscape", "rough", "two", "matter",
                "glsl", "webgpu", "framermotion", "popmotion", "lucide",
                "simpleicons", "skillicons", "paper", "theatre", "sigma",
                "rapier", "graphviz", "r3f", "flow", "tremor", "magicui",
                "p5", "fabric", "konva", "zdog", "pts",
                "plotly", "vis", "oplot",
                "hljs", "svgjs", "autoanimate",
                "litegraph", "regl",
            )
            _ctr_scene_extra: Dict[str, str] = {_k: "" for _k in _np_extra_keys}
            _ctr_scene_badge: str = "CONTENT"
            _ctr_sel_idx = 0

            if isinstance(_ctr_tl_scenes, list) and _ctr_tl_scenes:
                # Scene selector — let user browse per-scene AI-generated code
                _sc_labels = [
                    f"Scene {i+1}: {((_ctr_tl_scenes[i].get('visual_data') or {}).get('title') or _ctr_tl_scenes[i].get('title') or 'Untitled')[:40]}"
                    for i in range(len(_ctr_tl_scenes))
                ]
                _ctr_sel_idx = st.selectbox(
                    "Scene to preview",
                    list(range(len(_ctr_tl_scenes))),
                    format_func=lambda i: _sc_labels[i],
                    key="np_html25d_scene_sel",
                )
                _ctr_sc = _ctr_tl_scenes[_ctr_sel_idx]
                _ctr_vd  = _ctr_sc.get("visual_data") or {}
                # html_card_data is the authoritative store after blueprint; fall back to visual_data
                _ctr_hcd = _ctr_sc.get("html_card_data") or {}
                _ctr_scene_title = str(_ctr_hcd.get("title") or _ctr_vd.get("title") or _ctr_sc.get("title") or f"Scene {_ctr_sel_idx+1}")
                _ctr_scene_html = str(_ctr_hcd.get("html") or _ctr_vd.get("html") or _ctr_vd.get("web_code") or "").strip()
                _ctr_scene_css  = str(_ctr_hcd.get("css")  or _ctr_vd.get("css") or "").strip()
                _ctr_scene_svg  = str(_ctr_hcd.get("svg")  or _ctr_vd.get("svg") or "").strip()
                _ctr_scene_lottie = _ctr_hcd.get("lottie") or _ctr_vd.get("lottie") or {}
                _ctr_scene_canvas = str(_ctr_hcd.get("canvas") or _ctr_vd.get("canvas") or "").strip()
                _ctr_scene_three  = str(_ctr_hcd.get("three")  or _ctr_vd.get("three")  or "").strip()
                _ctr_scene_gsap   = str(_ctr_hcd.get("gsap")   or _ctr_vd.get("gsap")   or "").strip()
                _ctr_scene_rive   = str(_ctr_hcd.get("rive")   or _ctr_vd.get("rive")   or "").strip()
                _ctr_scene_rive_url = str(_ctr_hcd.get("rive_url") or _ctr_vd.get("rive_url") or "").strip()
                for _k in _np_extra_keys:
                    _ctr_scene_extra[_k] = str(_ctr_hcd.get(_k) or _ctr_vd.get(_k) or "").strip()
                _ctr_scene_badge  = str(_ctr_hcd.get("badge") or _ctr_sc.get("role") or "content").upper()

            _has_ai_html = bool(_ctr_scene_html)

            # ----------------------------------------------------------------
            # Fallback template (shown before blueprint or when AI skipped HTML)
            # ----------------------------------------------------------------
            if not _ctr_scene_html:
                _ctr_scene_html = f"""<!DOCTYPE html>
<html style="width:100vw;height:100vh;overflow:hidden;margin:0">
<head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:100vw;height:100vh;overflow:hidden;
  font-family:'Noto Sans Devanagari','Inter',system-ui,sans-serif;background:#0f172a;line-height:1.42}}
.card{{
  position:absolute;top:50%;left:50%;
  transform:translate(-50%,-50%);
  width:min(85vw,920px);max-width:calc(100vw - 2 * clamp(24px,5vw,64px));min-width:0;min-height:min(600px,50vh);
  background:linear-gradient(145deg,rgba(15,23,42,0.95),rgba(30,41,59,0.95));
  border:1px solid rgba(99,179,237,0.3);border-radius:clamp(16px,3vw,32px);
  padding:clamp(28px,6vw,64px);overflow:hidden;color:#eaf2ff;line-height:1.42;
}}
.glow{{position:absolute;top:-30%;left:-10%;width:60%;height:60%;
  background:radial-gradient(circle,rgba(96,165,250,0.15) 0%,transparent 70%);
  pointer-events:none;animation:pulse 3s ease-in-out infinite}}
@keyframes pulse{{0%,100%{{opacity:.5}}50%{{opacity:1}}}}
.top-bar{{position:absolute;top:0;left:0;right:0;height:4px;
  background:linear-gradient(90deg,#38bdf8,#818cf8,#a855f7);border-radius:32px 32px 0 0}}
.eyebrow{{font-size:clamp(12px,1.7vw,18px);font-weight:600;letter-spacing:clamp(1px,.4vw,4px);text-transform:uppercase;
  color:rgba(148,163,184,0.7);margin-bottom:28px}}
.title{{font-size:clamp(32px,6vw,64px);font-weight:900;line-height:1.1;max-width:100%;overflow-wrap:anywhere;word-break:break-word;hyphens:auto;
  background:linear-gradient(135deg,#93c5fd,#e0f2fe);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:24px}}
.subtitle{{font-size:clamp(18px,2.8vw,30px);max-width:100%;overflow-wrap:anywhere;color:rgba(203,213,225,0.7);margin-bottom:clamp(24px,4.5vw,48px)}}
.badge{{display:inline-block;background:rgba(56,189,248,0.1);
  border:1px solid rgba(56,189,248,0.3);border-radius:50px;padding:8px 28px;
  font-size:18px;color:#38bdf8;letter-spacing:2px}}
.wm{{position:absolute;bottom:40px;right:48px;font-size:16px;
  color:rgba(148,163,184,0.4);letter-spacing:1px}}
</style></head>
<body>
<div class="card">
  <div class="top-bar"></div>
  <div class="glow"></div>
  <div class="eyebrow">NanoPro · HTML 2.5D Card</div>
  <div class="title">{_ctr_topic[:48]}</div>
  <div class="subtitle">{_ctr_scene_title[:64]}</div>
  <div class="badge">▦ AI-Generated Scene Card</div>
  <div class="wm">@MangeshDataAI</div>
</div>
<script>
window.__setStudioProgress = function(p, curTime, energy) {{
  var c = document.querySelector('.card');
  if(c) c.style.opacity = 0.6 + 0.4 * p;
}};
(function loop() {{
  requestAnimationFrame(loop);
  window.__setStudioProgress && window.__setStudioProgress(0.5, 0, 0.6);
}})();
</script>
</body></html>"""
                _ctr_scene_css = """.card {
  /* glassmorphism 2.5D card — 1080×1920px */
  background: linear-gradient(145deg, rgba(15,23,42,0.95), rgba(30,41,59,0.95));
  border: 1px solid rgba(99,179,237,0.3);
  border-radius: 32px; padding: 72px 64px;
}
.title {
  font-size: 64px; font-weight: 900;
  background: linear-gradient(135deg, #93c5fd, #e0f2fe);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}"""
                _ctr_scene_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="400" viewBox="0 0 1080 400">
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0f172a"/><stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <linearGradient id="g2" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#818cf8"/>
    </linearGradient>
  </defs>
  <rect width="1080" height="400" rx="24" fill="url(#g1)"/>
  <rect y="0" width="1080" height="5" rx="2" fill="url(#g2)"/>
  <text x="54" y="88" font-family="Inter,sans-serif" font-size="18"
    fill="rgba(148,163,184,0.7)" letter-spacing="3">NANOPRO · HTML 2.5D CARD</text>
  <text x="54" y="168" font-family="Inter,sans-serif" font-size="54" font-weight="900"
    fill="url(#g2)">{_ctr_topic[:40]}</text>
  <text x="54" y="230" font-family="Inter,sans-serif" font-size="28"
    fill="rgba(203,213,225,0.7)">{_ctr_scene_title[:60]}</text>
</svg>"""

            # These editor values are keyed by scene, so changing one card never
            # leaks into another scene. Streamlit reruns on every edit; hydrate
            # the live source before rendering the preview below.
            _html_editor_keys = {
                "html": f"np_html25d_html_{_ctr_sel_idx}",
                "css": f"np_html25d_css_{_ctr_sel_idx}",
                "svg": f"np_html25d_svg_{_ctr_sel_idx}",
                "lottie": f"np_html25d_lottie_{_ctr_sel_idx}",
                "canvas": f"np_html25d_canvas_{_ctr_sel_idx}",
                "three": f"np_html25d_three_{_ctr_sel_idx}",
                "gsap": f"np_html25d_gsap_{_ctr_sel_idx}",
                "rive": f"np_html25d_rive_{_ctr_sel_idx}",
                "rive_url": f"np_html25d_rive_url_{_ctr_sel_idx}",
            }
            for _k in _np_extra_keys:
                _html_editor_keys[_k] = f"np_html25d_{_k}_{_ctr_sel_idx}"
            _lottie_editor_default = json.dumps(_ctr_scene_lottie or {}, ensure_ascii=False, indent=2)
            _editor_defaults = {
                "html": _ctr_scene_html, "css": _ctr_scene_css, "svg": _ctr_scene_svg,
                "lottie": _lottie_editor_default, "canvas": _ctr_scene_canvas,
                "three": _ctr_scene_three, "gsap": _ctr_scene_gsap,
                "rive": _ctr_scene_rive, "rive_url": _ctr_scene_rive_url,
            }
            for _k in _np_extra_keys:
                _editor_defaults[_k] = _ctr_scene_extra.get(_k, "")
            for _editor_name, _editor_key in _html_editor_keys.items():
                st.session_state.setdefault(_editor_key, str(_editor_defaults.get(_editor_name, "") or ""))
            _ctr_scene_html = str(st.session_state.get(_html_editor_keys["html"], _ctr_scene_html) or "")
            _ctr_scene_css = str(st.session_state.get(_html_editor_keys["css"], _ctr_scene_css) or "")
            _ctr_scene_svg = str(st.session_state.get(_html_editor_keys["svg"], _ctr_scene_svg) or "")
            _ctr_scene_lottie_text = str(st.session_state.get(_html_editor_keys["lottie"], _lottie_editor_default) or "")
            _ctr_scene_canvas = str(st.session_state.get(_html_editor_keys["canvas"], _ctr_scene_canvas) or "")
            _ctr_scene_three = str(st.session_state.get(_html_editor_keys["three"], _ctr_scene_three) or "")
            _ctr_scene_gsap = str(st.session_state.get(_html_editor_keys["gsap"], _ctr_scene_gsap) or "")
            _ctr_scene_rive = str(st.session_state.get(_html_editor_keys["rive"], _ctr_scene_rive) or "")
            _ctr_scene_rive_url = str(st.session_state.get(_html_editor_keys["rive_url"], _ctr_scene_rive_url) or "")
            for _k in _np_extra_keys:
                _ctr_scene_extra[_k] = str(st.session_state.get(_html_editor_keys[_k], _ctr_scene_extra.get(_k, "")) or "")
            if _ctr_tl_scenes and 0 <= _ctr_sel_idx < len(_ctr_tl_scenes):
                _live_scene = _ctr_tl_scenes[_ctr_sel_idx]
                _live_hcd = _live_scene.setdefault("html_card_data", {})
                _live_vd = _live_scene.setdefault("visual_data", {})
                # A non-empty editor value is treated as authored so a hand-edit
                # (or a freshly generated engine) is mounted on the next render.
                _engine_prov = {
                    "ai_authored_canvas": bool(_ctr_scene_canvas.strip()),
                    "ai_authored_three": bool(_ctr_scene_three.strip()),
                    "ai_authored_gsap": bool(_ctr_scene_gsap.strip()),
                    "ai_authored_rive": bool(_ctr_scene_rive.strip()),
                }
                for _k in _np_extra_keys:
                    _engine_prov[f"ai_authored_{_k}"] = bool(_ctr_scene_extra.get(_k, "").strip())
                _extra_hcd_values = {_k: _ctr_scene_extra.get(_k, "") for _k in _np_extra_keys}
                _live_hcd.update({
                    "html": _ctr_scene_html, "css": _ctr_scene_css, "svg": _ctr_scene_svg,
                    "canvas": _ctr_scene_canvas, "three": _ctr_scene_three,
                    "gsap": _ctr_scene_gsap, "rive": _ctr_scene_rive, "rive_url": _ctr_scene_rive_url,
                    "title": _ctr_scene_title, "badge": _ctr_scene_badge,
                    **_extra_hcd_values, **_engine_prov,
                })
                try:
                    _live_hcd["lottie"] = json.loads(_ctr_scene_lottie_text) if _ctr_scene_lottie_text.strip() else {}
                except json.JSONDecodeError:
                    _live_hcd["lottie"] = _ctr_scene_lottie or {}
                _live_vd.update({
                    "html": _ctr_scene_html, "css": _ctr_scene_css, "svg": _ctr_scene_svg,
                    "canvas": _ctr_scene_canvas, "three": _ctr_scene_three,
                    "gsap": _ctr_scene_gsap, "rive": _ctr_scene_rive, "rive_url": _ctr_scene_rive_url,
                    "visual_mode": "html25d", "renderer_mode": "html25d",
                    **_extra_hcd_values, **_engine_prov,
                })
                if isinstance(timeline, dict):
                    timeline["scenes"] = _ctr_tl_scenes
                    st.session_state.timeline = timeline
                    st.session_state["_user_edited_timeline"] = True

            # ----------------------------------------------------------------
            # Engine coverage summary + on-demand AI authoring for all 45 tabs
            # ----------------------------------------------------------------
            from core.html25d_engines import (
                ALL_ENGINE_KEYS as _np_all_ek,
                ENGINE_SPECS as _np_eng_specs,
                enrich_scene_engines as _np_enrich_scene,
                enrich_timeline_engines as _np_enrich_tl,
            )
            from core.new_nanopro_flow import _llm_complete_raw_json as _np_raw_llm
            _cur_all_vals = {
                "canvas": _ctr_scene_canvas, "three": _ctr_scene_three,
                "gsap": _ctr_scene_gsap, "rive": _ctr_scene_rive,
                **{k: _ctr_scene_extra.get(k, "") for k in _np_extra_keys},
            }
            _populated_keys = [k for k in _np_all_ek if str(_cur_all_vals.get(k) or "").strip()]
            _live_src_map = (
                (_ctr_tl_scenes[_ctr_sel_idx].get("html_card_data") or {})
                if (_ctr_tl_scenes and 0 <= _ctr_sel_idx < len(_ctr_tl_scenes)) else {}
            )
            _ai_cnt = sum(1 for k in _populated_keys if str(_live_src_map.get(f"engine_source_{k}") or "ai") == "ai")
            _starter_cnt = sum(1 for k in _populated_keys if str(_live_src_map.get(f"engine_source_{k}") or "") == "local_adapter")
            _reel_unique_ek = set()
            if isinstance(_ctr_tl_scenes, list):
                for _rsc in _ctr_tl_scenes:
                    _rhcd = _rsc.get("html_card_data") or {}
                    _rvd = _rsc.get("visual_data") or {}
                    for _k in _np_all_ek:
                        if str(_rhcd.get(_k) or _rvd.get(_k) or "").strip():
                            _reel_unique_ek.add(_k)
            _active_eng_list = list(_live_src_map.get("active_engines") or [])
            st.caption(
                f"🧩 Scene {_ctr_sel_idx+1}: **{len(_populated_keys)}/45** engines ready "
                f"(AI: {_ai_cnt} · Starter: {_starter_cnt}) · "
                f"Reel coverage: **{len(_reel_unique_ek)}/45** unique · "
                f"Active in MP4: `{', '.join(_active_eng_list) if _active_eng_list else 'all AI layers'}`"
            )
            if _ctr_tl_scenes and 0 <= _ctr_sel_idx < len(_ctr_tl_scenes):
                _eb1, _eb2, _eb3, _eb4 = st.columns([1.1, 1.2, 1.1, 1.2])
                with _eb1:
                    if st.button("✨ AI Fill Required (This Scene)", key=f"np_ai_fill_sc_{_ctr_sel_idx}", use_container_width=True):
                        with st.spinner("Generating scene engine code via AI..."):
                            _np_enrich_scene(
                                _ctr_tl_scenes[_ctr_sel_idx],
                                _ctr_topic,
                                llm_complete_fn=_np_raw_llm,
                                idx=_ctr_sel_idx,
                                allow_local_fallback=True,
                            )
                            for _k in _np_all_ek:
                                st.session_state.pop(f"np_html25d_{_k}_{_ctr_sel_idx}", None)
                            st.session_state.timeline = timeline
                            st.rerun()
                with _eb2:
                    if st.button("🚀 Populate All 45 Engines (This Scene)", key=f"np_fill_all_sc_{_ctr_sel_idx}", use_container_width=True):
                        with st.spinner("Populating all 45 engine tabs (AI required + topic-adaptive starter)..."):
                            _np_enrich_scene(
                                _ctr_tl_scenes[_ctr_sel_idx],
                                _ctr_topic,
                                llm_complete_fn=_np_raw_llm,
                                idx=_ctr_sel_idx,
                                target_keys=list(_np_all_ek[:3]),
                                allow_local_fallback=True,
                            )
                            _np_enrich_scene(
                                _ctr_tl_scenes[_ctr_sel_idx],
                                _ctr_topic,
                                llm_complete_fn=None,
                                idx=_ctr_sel_idx,
                                target_keys=list(_np_all_ek),
                                allow_local_fallback=True,
                            )
                            for _k in _np_all_ek:
                                st.session_state.pop(f"np_html25d_{_k}_{_ctr_sel_idx}", None)
                            st.session_state.timeline = timeline
                            st.rerun()
                with _eb3:
                    if st.button("🌐 Populate All Scenes (Reel)", key="np_fill_all_reel", use_container_width=True):
                        with st.spinner("Populating engines across all scenes..."):
                            _np_enrich_tl(_ctr_tl_scenes, _ctr_topic, llm_complete_fn=_np_raw_llm, mode="all")
                            for _old_k in [k for k in list(st.session_state.keys()) if k.startswith("np_html25d_") and k not in ("np_html25d_scene_sel", "np_html25d_pending", "np_html25d_preview_layer")]:
                                st.session_state.pop(_old_k, None)
                            st.session_state.timeline = timeline
                            st.rerun()
                with _eb4:
                    if st.button("🎯 Auto Mix Mode (Creator Formula)", key="np_auto_mix_btn", use_container_width=True, help="Hook=Blender 3D, Diagram=Mermaid/Flow, Code=hljs, Stats=ECharts/D3, Recap=SimpleIcons/AutoAnimate (max 2 Blender scenes for speed)."):
                        from core.html25d_engines import apply_auto_mix_routing as _np_auto_mix
                        _mx = _np_auto_mix(_ctr_tl_scenes, _ctr_topic, blender_available=_bl_connected, max_blender_scenes=2)
                        for _old_k in [k for k in list(st.session_state.keys()) if k.startswith(("np_active_eng_sel_", "np_bpy_mount_"))]:
                            st.session_state.pop(_old_k, None)
                        st.session_state.timeline = timeline
                        st.toast(f"Auto Mix applied · {_mx['blender_scenes']} Blender 3D + {_mx['total_scenes'] - _mx['blender_scenes']} HTML 2.5D scenes", icon="🎯")
                        st.rerun()
                if _populated_keys:
                    _sel_active = st.multiselect(
                        "Active engines mounted in this scene's MP4 video (pick 1-3 for crisp visuals)",
                        options=_populated_keys,
                        default=[k for k in (_active_eng_list or _populated_keys[:2]) if k in _populated_keys],
                        format_func=lambda k: _np_eng_specs.get(k, {}).get("label", k),
                        key=f"np_active_eng_sel_{_ctr_sel_idx}",
                    )
                    _keep_bl = ["blender_py"] if ("blender_py" in _active_eng_list) else []
                    _ctr_tl_scenes[_ctr_sel_idx].setdefault("html_card_data", {})["active_engines"] = list(_sel_active) + [x for x in _keep_bl if x not in _sel_active]
                    _ctr_tl_scenes[_ctr_sel_idx].setdefault("visual_data", {})["active_engines"] = list(_sel_active) + [x for x in _keep_bl if x not in _sel_active]
                    _active_eng_list = list(_sel_active) + [x for x in _keep_bl if x not in _sel_active]

            # ----------------------------------------------------------------
            # 21-tab sub-panel (9 core + 12 extended AI engines)
            # ----------------------------------------------------------------
            (
                _ct1, _ct2, _ct3, _ct4, _ct5, _ct6, _ct7, _ct8, _ct9,
                _ct10, _ct11, _ct12, _ct13, _ct14, _ct15, _ct16, _ct17,
                _ct18, _ct19, _ct20, _ct21,
            ) = st.tabs([
                "🔍 HTML Live Preview",
                "📄 HTML Code",
                "🧩 CSS-3D",
                "⚡ SVG Vectors",
                "📦 Lottie Asset",
                "🎬 Remotion / Canvas",
                "🧊 Three.js / WebGL",
                "✨ GSAP / Pixi",
                "🕹️ Rive Interactive",
                "🏛️ Babylon.js 3D",
                "🌀 Anime.js",
                "⌨️ Typed.js",
                "🌌 Particles.js",
                "📊 D3.js",
                "📈 ECharts",
                "📉 Chart.js",
                "🧭 Mermaid",
                "🕸️ Cytoscape.js",
                "✏️ Rough.js",
                "➿ Two.js",
                "⚙️ Matter.js",
            ])

            with _ct1:
                if _has_ai_html:
                    st.success(f"✅ AI-generated HTML for Scene {_ctr_sel_idx+1}: **{_ctr_scene_title}**")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी HTML 2.5D card बनवेल आणि इथे दिसेल.")
                # Render the live per-scene source in an iframe. Separate
                # artifact tabs must affect this preview exactly as they affect
                # the Playwright source used for the final MP4.
                _preview_source = _ctr_scene_html
                if _ctr_scene_css:
                    _preview_style = f"<style data-nanopro-card-css>{_ctr_scene_css}</style>"
                    _preview_source = (_preview_source.replace("</head>", _preview_style + "</head>", 1)
                                       if "</head>" in _preview_source.lower()
                                       else _preview_style + _preview_source)
                if _ctr_scene_svg and "<svg" not in _preview_source.lower():
                    _preview_source += f'<div data-nanopro-svg="1">{_ctr_scene_svg}</div>'
                if _ctr_scene_lottie:
                    _preview_source += f'<script type="application/json" data-nanopro-lottie>{json.dumps(_ctr_scene_lottie, ensure_ascii=False)}</script>'
                _preview_doc = _preview_source if len(_preview_source) > 200 else f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#060d1a;display:flex;align-items:center;justify-content:center;
  min-height:100vh;font-family:'Noto Sans Devanagari',Inter,system-ui,sans-serif;line-height:1.42}}
*,*::before,*::after{{box-sizing:border-box;max-width:100%}}
h1,h2,h3,h4,p,li,span,div{{overflow-wrap:anywhere;word-break:break-word;hyphens:auto}}
</style></head>
<body>{_preview_source}</body></html>"""
                # Mount the AI-authored advanced engines (Canvas / Three.js /
                # GSAP+Pixi / Rive) into the live preview too, so this editor
                # shows the very layers Playwright captures for the final MP4.
                _preview_engine_markup = ""
                try:
                    from core.web_generative_engine import (
                        _engine_layers_markup as _np_engine_markup,
                        _EXTRA_ENGINE_SPECS as _np_extra_specs,
                    )
                    _preview_opts = ["__active__"] + list(_populated_keys)
                    _pv_choice = st.selectbox(
                        "Preview engine layer",
                        options=_preview_opts,
                        format_func=lambda x: "🎬 Active Scene Video Layers (MP4)" if x == "__active__" else f"🧪 {_np_eng_specs.get(x, {}).get('label', x)}",
                        key=f"np_html25d_preview_layer_{_ctr_sel_idx}",
                    )
                    _pv_set = (
                        {_pv_choice} if _pv_choice != "__active__"
                        else (set(_active_eng_list) if _active_eng_list else set(_populated_keys[:2]))
                    )
                    _preview_extra_codes = {
                        _k: _ctr_scene_extra.get(_k, "") for _k in _np_extra_specs
                        if _k in _pv_set and str(_ctr_scene_extra.get(_k, "") or "").strip()
                    }
                    _preview_engine_markup = _np_engine_markup(
                        _ctr_scene_canvas if "canvas" in _pv_set else "",
                        _ctr_scene_three if "three" in _pv_set else "",
                        _ctr_scene_gsap if "gsap" in _pv_set else "",
                        _ctr_scene_rive if "rive" in _pv_set else "",
                        _ctr_scene_rive_url if "rive" in _pv_set else "",
                        540, 960,
                        extra_codes=_preview_extra_codes,
                    )
                    _preview_seek_hooks = (
                        ["__npSeekCanvasProgress", "__npSeekThreeProgress",
                         "__npSeekMotionProgress", "__npSeekRiveProgress"]
                        + [f"__npSeek{_spec['name']}Progress" for _spec in _np_extra_specs.values()]
                    )
                except Exception:
                    _preview_engine_markup = ""
                    _preview_seek_hooks = []
                if _preview_engine_markup:
                    # Preview-only wall clock: the captured render stays
                    # progress-driven, but here we loop the seek hooks so the
                    # engines read as "live" inside the Streamlit iframe.
                    _preview_engine_markup += (
                        "<script data-nanopro-preview-clock>(function(){"
                        "var s=performance.now();var hooks="
                        + json.dumps(_preview_seek_hooks) + ";"
                        "function f(){var p=((performance.now()-s)%4000)/4000;"
                        "hooks.forEach(function(n){"
                        "if(typeof window[n]==='function'){try{window[n](p);}catch(e){}}});"
                        "requestAnimationFrame(f);}requestAnimationFrame(f);})();</script>"
                    )
                    if "</body>" in _preview_doc.lower():
                        _preview_doc = re.sub(
                            "</body>", _preview_engine_markup + "</body>",
                            _preview_doc, count=1, flags=re.IGNORECASE,
                        )
                    else:
                        _preview_doc += _preview_engine_markup
                st.components.v1.html(_preview_doc, height=500, scrolling=True)
                st.caption(f"Live preview · Scene {_ctr_sel_idx+1} · 1080×1920 → scaled")

            with _ct2:
                if _has_ai_html:
                    st.success(f"✅ AI-generated HTML — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("Blueprint generate केल्यावर AI-generated HTML इथे येईल.")
                st.text_area("Live HTML source", key=_html_editor_keys["html"], height=360, label_visibility="collapsed")
                st.caption("Saved to this scene's html_card_data and used by Playwright on the next render.")

            with _ct3:
                if _ctr_scene_css:
                    st.success(f"✅ AI-generated CSS — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("Blueprint generate केल्यावर AI-generated CSS इथे येईल.")
                st.text_area("Live CSS source", key=_html_editor_keys["css"], height=300, label_visibility="collapsed")
                st.caption("Cloud capture appends the responsive safe-zone rules after this stylesheet.")

            with _ct4:
                if _ctr_scene_svg:
                    st.success(f"✅ AI-generated SVG — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("Blueprint generate केल्यावर AI-generated SVG इथे येईल.")
                st.text_area("Live SVG source", key=_html_editor_keys["svg"], height=280, label_visibility="collapsed")
                st.caption("Saved per scene and composited as an additive layer when the HTML does not already contain SVG.")

            with _ct5:
                # Use AI-generated lottie if available; otherwise show skeleton
                if isinstance(locals().get("_ctr_scene_lottie"), dict) and _ctr_scene_lottie:
                    _lottie_data = _ctr_scene_lottie
                    st.success(f"AI-generated Lottie JSON — Scene {_ctr_sel_idx + 1}")
                else:
                    _lottie_data = {
                        "v": "5.9.0", "fr": 30, "ip": 0, "op": 90,
                        "w": 1080, "h": 1920,
                        "nm": f"NanoPro HTML 2.5D · {_ctr_scene_title}",
                        "ddd": 0, "assets": [],
                        "layers": [{
                            "ddd": 0, "ind": 1, "ty": 1, "nm": "HTML 2.5D BG",
                            "sr": 1,
                            "ks": {
                                "o": {"a": 1, "k": [
                                    {"t": 0,  "s": [0],   "h": 0},
                                    {"t": 15, "s": [100], "h": 0},
                                    {"t": 90, "s": [100], "h": 0},
                                ]},
                                "p": {"a": 0, "k": [540, 960, 0]},
                                "s": {"a": 0, "k": [100, 100, 100]},
                            },
                            "ao": 0, "sw": 1080, "sh": 1920, "sc": "#0f172a",
                            "ip": 0, "op": 90,
                        }],
                        "_nanopro": {
                            "mode": "html25d",
                            "scene_idx": _ctr_sel_idx + 1,
                            "topic": _ctr_topic,
                            "scene_title": _ctr_scene_title,
                            "has_ai_html": _has_ai_html,
                            "note": "Playwright renders HTML card to PNG frames at 30fps. Replace layers[] for Lottie export.",
                        },
                    }
                st.caption("Lottie JSON — Playwright renders HTML card to frames at 30fps; this skeleton is for Lottie-compatible export.")
                if not st.session_state.get(_html_editor_keys["lottie"]):
                    st.session_state[_html_editor_keys["lottie"]] = json.dumps(_lottie_data, indent=2, ensure_ascii=False)
                st.text_area("Live Lottie JSON", key=_html_editor_keys["lottie"], height=320, label_visibility="collapsed")
                st.caption("Valid JSON is persisted into html_card_data['lottie']; invalid edits retain the last valid artifact.")

            with _ct6:
                # 🎬 Remotion / Canvas — frame-accurate <canvas> layer authored by AI.
                if _ctr_scene_canvas:
                    st.success(f"✅ AI-generated Canvas (Remotion-style) — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी frame-accurate Canvas JS बनवेल आणि इथे दिसेल.")
                st.text_area("Live Canvas JS", key=_html_editor_keys["canvas"], height=320, label_visibility="collapsed")
                st.caption("Deterministic Canvas layer. Define __npCanvas(ctx, w, h, p) — Playwright drives it per frame.")

            with _ct7:
                # 🧊 Three.js / WebGL — real 3D scenes authored by AI.
                if _ctr_scene_three:
                    st.success(f"✅ AI-generated Three.js / WebGL — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Three.js scene (camera/lighting/mesh) बनवेल.")
                st.text_area("Live Three.js code", key=_html_editor_keys["three"], height=320, label_visibility="collapsed")
                st.caption("Configure via __npThreeSetup(THREE, scene, camera, renderer, w, h); animate via __npThree(THREE, scene, camera, p).")

            with _ct8:
                # ✨ GSAP / Pixi — smooth path + particle motion authored by AI.
                if _ctr_scene_gsap:
                    st.success(f"✅ AI-generated GSAP / Pixi — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी GSAP/Pixi motion code बनवेल.")
                st.text_area("Live GSAP / Pixi code", key=_html_editor_keys["gsap"], height=320, label_visibility="collapsed")
                st.caption("Container via document.querySelector('[data-nanopro-motion-host]'); expose __npMotionSetup(host, w, h) and __npMotion(p).")

            with _ct9:
                # 🕹️ Rive Interactive — state-machine assets authored by AI.
                if _ctr_scene_rive:
                    st.success(f"✅ AI-generated Rive asset — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Rive state-machine code / .riv URL देईल.")
                st.text_input("Rive .riv asset URL (optional)", key=_html_editor_keys["rive_url"])
                st.text_area("Live Rive code", key=_html_editor_keys["rive"], height=280, label_visibility="collapsed")
                st.caption("Expose __npRiveSetup(host, w, h, url) and __npRive(p); the vendored Rive runtime mounts it per frame.")

            with _ct10:
                # 🏛️ Babylon.js 3D — real WebGL 3D scenes authored by AI.
                if _ctr_scene_extra["babylon"]:
                    st.success(f"✅ AI-generated Babylon.js 3D — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Babylon.js 3D scene बनवेल.")
                st.text_area("Live Babylon.js code", key=_html_editor_keys["babylon"], height=320, label_visibility="collapsed")
                st.caption("Expose __npBabylonSetup(host, w, h) and __npBabylon(p); the vendored Babylon runtime renders each capture frame.")

            with _ct11:
                # 🌀 Anime.js — timeline / morph motion authored by AI.
                if _ctr_scene_extra["anime"]:
                    st.success(f"✅ AI-generated Anime.js motion — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Anime.js timeline बनवेल.")
                st.text_area("Live Anime.js code", key=_html_editor_keys["anime"], height=320, label_visibility="collapsed")
                st.caption("Expose __npAnimeSetup(host, w, h) and __npAnime(p); the timeline is seeked to progress p per frame.")

            with _ct12:
                # ⌨️ Typed.js — typewriter / text reveal authored by AI.
                if _ctr_scene_extra["typed"]:
                    st.success(f"✅ AI-generated Typed.js reveal — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Typed.js text reveal बनवेल.")
                st.text_area("Live Typed.js code", key=_html_editor_keys["typed"], height=320, label_visibility="collapsed")
                st.caption("Expose __npTypedSetup(host, w, h) and __npTyped(p); the typewriter state advances to progress p.")

            with _ct13:
                # 🌌 Particles.js — particle field motion authored by AI.
                if _ctr_scene_extra["particles"]:
                    st.success(f"✅ AI-generated Particles.js field — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Particles.js field बनवेल.")
                st.text_area("Live Particles.js code", key=_html_editor_keys["particles"], height=320, label_visibility="collapsed")
                st.caption("Expose __npParticlesSetup(host, w, h) and __npParticles(p); the particle canvas is driven to progress p.")

            with _ct14:
                # 📊 D3.js — data-driven SVG charts authored by AI.
                if _ctr_scene_extra["d3"]:
                    st.success(f"✅ AI-generated D3.js chart — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी D3.js chart बनवेल.")
                st.text_area("Live D3.js code", key=_html_editor_keys["d3"], height=320, label_visibility="collapsed")
                st.caption("Expose __npD3Setup(host, w, h) and __npD3(p); the chart redraws at progress p.")

            with _ct15:
                # 📈 ECharts — declarative charts authored by AI.
                if _ctr_scene_extra["echarts"]:
                    st.success(f"✅ AI-generated ECharts — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी ECharts chart बनवेल.")
                st.text_area("Live ECharts code", key=_html_editor_keys["echarts"], height=320, label_visibility="collapsed")
                st.caption("Expose __npEchartsSetup(host, w, h) and __npEcharts(p); the chart series update at progress p.")

            with _ct16:
                # 📉 Chart.js — canvas charts authored by AI.
                if _ctr_scene_extra["chartjs"]:
                    st.success(f"✅ AI-generated Chart.js — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Chart.js chart बनवेल.")
                st.text_area("Live Chart.js code", key=_html_editor_keys["chartjs"], height=320, label_visibility="collapsed")
                st.caption("Expose __npChartjsSetup(host, w, h) and __npChartjs(p); the dataset animates to progress p.")

            with _ct17:
                # 🧭 Mermaid — flowcharts / sequence diagrams authored by AI.
                if _ctr_scene_extra["mermaid"]:
                    st.success(f"✅ AI-generated Mermaid diagram — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Mermaid diagram बनवेल.")
                st.text_area("Live Mermaid code", key=_html_editor_keys["mermaid"], height=320, label_visibility="collapsed")
                st.caption("Expose __npMermaidSetup(host, w, h) and __npMermaid(p); the diagram renders once, then highlights at p.")

            with _ct18:
                # 🕸️ Cytoscape.js — network / graph visuals authored by AI.
                if _ctr_scene_extra["cytoscape"]:
                    st.success(f"✅ AI-generated Cytoscape graph — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Cytoscape graph बनवेल.")
                st.text_area("Live Cytoscape.js code", key=_html_editor_keys["cytoscape"], height=320, label_visibility="collapsed")
                st.caption("Expose __npCytoscapeSetup(host, w, h) and __npCytoscape(p); graph elements highlight at progress p.")

            with _ct19:
                # ✏️ Rough.js — hand-drawn sketch shapes authored by AI.
                if _ctr_scene_extra["rough"]:
                    st.success(f"✅ AI-generated Rough.js sketch — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Rough.js sketch बनवेल.")
                st.text_area("Live Rough.js code", key=_html_editor_keys["rough"], height=320, label_visibility="collapsed")
                st.caption("Expose __npRoughSetup(host, w, h) and __npRough(p); the sketch redraws at progress p.")

            with _ct20:
                # ➿ Two.js — 2D vector scenes authored by AI.
                if _ctr_scene_extra["two"]:
                    st.success(f"✅ AI-generated Two.js vectors — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Two.js vector scene बनवेल.")
                st.text_area("Live Two.js code", key=_html_editor_keys["two"], height=320, label_visibility="collapsed")
                st.caption("Expose __npTwoSetup(host, w, h) and __npTwo(p); the vector scene updates at progress p.")

            with _ct21:
                # ⚙️ Matter.js — client-side physics authored by AI.
                if _ctr_scene_extra["matter"]:
                    st.success(f"✅ AI-generated Matter.js physics — Scene {_ctr_sel_idx+1}")
                else:
                    st.info("💡 Blueprint generate करा → AI प्रत्येक scene साठी Matter.js physics बनवेल.")
                st.text_area("Live Matter.js code", key=_html_editor_keys["matter"], height=320, label_visibility="collapsed")
                st.caption("Expose __npMatterSetup(host, w, h) and __npMatter(p); the physics world is stepped deterministically to progress p.")

            # ------- Advanced engines: shaders · icons · motion · vector/graph/physics -------
            st.markdown("**🧩 Advanced engines (shaders · icons · motion · vector · graph · physics)**")
            # (key, tab label, title, empty hint, contract caption)
            _np_adv_tabs = [
                ("glsl", "🌈 GLSL Shader", "GLSL shader", "💡 Blueprint generate करा → AI प्रत्येक scene साठी raw GLSL shader बनवेल.", "Use the NPShader helper: NPShader.create(host, w, h, fragSource) then set('u_progress', p) and draw()."),
                ("webgpu", "🧬 WebGPU / WGSL", "WebGPU shader", "💡 Blueprint generate करा → AI प्रत्येक scene साठी WGSL shader बनवेल.", "Use the NPWebGPU helper: NPWebGPU.create(host, w, h, wgslSource) then set .progress = p and .render()."),
                ("framermotion", "🎞️ Framer Motion", "Framer Motion", "💡 Blueprint generate करा → AI प्रत्येक scene साठी motion.dev animation बनवेल.", "Vanilla motion.dev API via global Motion — set styles/attributes as a function of progress p."),
                ("popmotion", "🎛️ Popmotion", "Popmotion", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Popmotion values बनवेल.", "Popmotion via global popmotion — drive values as a function of progress p."),
                ("lucide", "🔆 Lucide Icons", "Lucide icons", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Lucide icon grid बनवेल.", "Global lucide — inject <i data-lucide=\"name\"> then call lucide.createIcons(); reveal at progress p."),
                ("simpleicons", "🏷️ Simple Icons", "Simple Icons", "💡 Blueprint generate करा → AI प्रत्येक scene साठी brand-logo grid बनवेल.", "window.SIMPLE_ICONS[slug] = {t, d, h}; draw brand logos as <svg viewBox=\"0 0 24 24\"><path d=... /></svg>."),
                ("skillicons", "🧰 Skill Icons", "Skill Icons", "💡 Blueprint generate करा → AI प्रत्येक scene साठी tech-stack icons बनवेल.", "window.SKILL_ICONS[key] = a complete inline <svg>; inject tech-stack icons directly."),
                ("paper", "📐 Paper.js", "Paper.js", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Paper.js vector scene बनवेल.", "Expose __npPaperSetup(host, w, h) and __npPaper(p); the Paper.js vector scene redraws at progress p."),
                ("theatre", "🎭 Theatre.js", "Theatre.js", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Theatre.js sequence बनवेल.", "Expose __npTheatreSetup(host, w, h) and __npTheatre(p); scrub the Theatre.js sequence to progress p."),
                ("sigma", "🕹️ Sigma.js", "Sigma.js graph", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Sigma.js WebGL graph बनवेल.", "Expose __npSigmaSetup(host, w, h) and __npSigma(p); the WebGL graph highlights at progress p."),
                ("rapier", "🧮 Rapier Physics", "Rapier physics", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Rapier2D physics बनवेल.", "Expose __npRapierSetup(host, w, h) and __npRapier(p); await RAPIER.init() in setup, then step the world to p."),
                ("graphviz", "🗺️ Graphviz", "Graphviz DOT", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Graphviz diagram बनवेल.", "Expose __npGraphvizSetup(host, w, h) and __npGraphviz(p); render DOT with the global Viz, then highlight at p."),
                ("r3f", "⚛️ React Three Fiber", "React Three Fiber", "💡 Blueprint generate करा → AI प्रत्येक scene साठी React Three Fiber scene बनवेल.", "Global NPR3F — build the scene with NPR3F.h + NPR3F.THREE, mount with NPR3F.mount(host,w,h,el) and drive capture with handle.advance(p)."),
                ("flow", "🪢 React Flow", "React Flow", "💡 Blueprint generate करा → AI प्रत्येक scene साठी React Flow node graph बनवेल.", "Global NPFlow — build nodes/edges with NPFlow.h(NPFlow.ReactFlow,{nodes,edges,fitView:true}) and NPFlow.mount(host,w,h,el); re-render per progress p."),
                ("tremor", "📊 Tremor", "Tremor dashboard", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Tremor KPI/dashboard cards बनवेल.", "Global NPTremor — build with NPTremor.h using Card/Metric/AreaChart/BarList/DonutChart/Tracker and NPTremor.mount(host,w,h,el); re-render with progress-driven props."),
                ("magicui", "✨ MagicUI", "MagicUI motion", "💡 Blueprint generate करा → AI प्रत्येक scene साठी MagicUI motion accents बनवेल.", "Global NPMagicUI — build with NPMagicUI.h using Meteors/ShimmerButton/AnimatedGradientText/NumberTicker/Marquee/BorderBeam and NPMagicUI.mount(host,w,h,el); pass progress p to each component."),
                ("p5", "🎨 p5.js", "p5.js sketch", "💡 Blueprint generate करा → AI प्रत्येक scene साठी p5.js creative-coding sketch बनवेल.", "Expose __npP5Setup(host, w, h) and __npP5(p); global p5 — instance mode with new p5(sketch, host), redraw for progress p."),
                ("fabric", "🧵 Fabric.js", "Fabric.js canvas", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Fabric.js layered canvas बनवेल.", "Expose __npFabricSetup(host, w, h) and __npFabric(p); global fabric — new fabric.StaticCanvas(canvasEl), set object props for p."),
                ("konva", "🎯 Konva.js", "Konva.js stage", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Konva.js layered stage बनवेल.", "Expose __npKonvaSetup(host, w, h) and __npKonva(p); global Konva — new Konva.Stage({container:host}), mutate node attrs for p and stage.draw()."),
                ("zdog", "🧊 Zdog", "Zdog 3D-look", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Zdog pseudo-3D vectors बनवेल.", "Expose __npZdogSetup(host, w, h) and __npZdog(p); global Zdog — new Zdog.Illustration({element:canvas}), update shapes and updateRenderGraph()."),
                ("pts", "🔷 Pts.js", "Pts.js motion", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Pts.js point/vector motion बनवेल.", "Expose __npPtsSetup(host, w, h) and __npPts(p); global Pts — CanvasSpace/CanvasForm (or Pts.quickStart) redrawn for progress p."),
                ("plotly", "📈 Plotly", "Plotly chart", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Plotly interactive chart बनवेल.", "Expose __npPlotlySetup(host, w, h) and __npPlotly(p); global Plotly — Plotly.newPlot then Plotly.react with progress-driven data."),
                ("vis", "🕸️ vis-network", "vis-network graph", "💡 Blueprint generate करा → AI प्रत्येक scene साठी vis-network node graph बनवेल.", "Expose __npVisSetup(host, w, h) and __npVis(p); global vis — new vis.Network(host,{nodes,edges},opts), highlight for p."),
                ("oplot", "📊 Observable Plot", "Observable Plot", "💡 Blueprint generate करा → AI प्रत्येक scene साठी Observable Plot data-viz बनवेल.", "Expose __npOplotSetup(host, w, h) and __npOplot(p); global Plot (+ d3) — host.appendChild(Plot.plot({...})), re-plot for p."),
                ("hljs", "💡 highlight.js", "highlight.js code", "💡 Blueprint generate करा → AI प्रत्येक scene साठी syntax-highlighted code panel बनवेल.", "Expose __npHljsSetup(host, w, h) and __npHljs(p); global hljs — inject <pre><code>, call hljs.highlightElement(el); GitHub-dark theme preloaded."),
                ("svgjs", "✒️ SVG.js", "SVG.js vectors", "💡 Blueprint generate करा → AI प्रत्येक scene साठी SVG.js vector timeline बनवेल.", "Expose __npSvgjsSetup(host, w, h) and __npSvgjs(p); global SVG — SVG().addTo(host).size(w,h), redraw vectors for p."),
                ("autoanimate", "🌀 AutoAnimate", "AutoAnimate list", "💡 Blueprint generate करा → AI प्रत्येक scene साठी AutoAnimate list transitions बनवेल.", "Expose __npAutoanimateSetup(host, w, h) and __npAutoanimate(p); global autoAnimate — call once, then mutate children as p advances."),
                ("litegraph", "🔗 LiteGraph", "LiteGraph node editor", "💡 Blueprint generate करा → AI प्रत्येक scene साठी LiteGraph node-editor canvas बनवेल.", "Expose __npLitegraphSetup(host, w, h) and __npLitegraph(p); global LiteGraph — new LiteGraph.LGraph + LGraphCanvas, redraw for p."),
                ("regl", "🧪 regl", "regl WebGL", "💡 Blueprint generate करा → AI प्रत्येक scene साठी regl WebGL shader बनवेल.", "Expose __npReglSetup(host, w, h) and __npRegl(p); global createREGL — createREGL({container:host}), draw with a u_progress uniform = p."),
            ]
            _np_adv_refs = st.tabs([_t[1] for _t in _np_adv_tabs])
            for _ti, (_tkey, _tlabel, _ttitle, _thint, _tcap) in enumerate(_np_adv_tabs):
                with _np_adv_refs[_ti]:
                    if _ctr_scene_extra.get(_tkey):
                        _src_tag = str(_live_src_map.get(f"engine_source_{_tkey}") or "ai")
                        if _src_tag == "local_adapter":
                            st.info(f"⚙️ Topic-Adaptive Starter {_ttitle} — Scene {_ctr_sel_idx+1} (click 'AI Fill Required' to upgrade with AI)")
                        else:
                            st.success(f"✅ AI-generated {_ttitle} — Scene {_ctr_sel_idx+1}")
                    else:
                        st.info(_thint)
                    st.text_area(f"Live {_ttitle} code", key=_html_editor_keys[_tkey], height=320, label_visibility="collapsed")
                    st.caption(_tcap)

            # ----------------------------------------------------------------
            # 🧊 Local Blender 3D (bpy) Engine Tab — live status, AI code, preview
            # ----------------------------------------------------------------
            st.markdown("---")
            with st.expander(
                f"🧊 Blender 3D (bpy) — {'Connected v' + str(_bl_info.get('version')) if _bl_connected else 'Not Connected'}",
                expanded=True,
            ):
                if _bl_connected:
                    st.success(f"🟢 **Live Connected:** Blender **{ _bl_info.get('version') }** · `{_bl_info.get('engine')}` · `{_bl_info.get('path')}`")
                else:
                    st.warning(f"🔴 **Not Connected:** {_bl_info.get('detail')} (bpy code stays editable & ready for local rendering)")
                if _ctr_tl_scenes and 0 <= _ctr_sel_idx < len(_ctr_tl_scenes):
                    from core.blender_engine import (
                        author_blender_script as _np_author_bpy,
                        generate_local_blender_script as _np_gen_bpy,
                        render_blender_preview_frame as _np_render_bpy_prev,
                    )
                    _bl_sc = _ctr_tl_scenes[_ctr_sel_idx]
                    _bl_hcd = _bl_sc.setdefault("html_card_data", {})
                    _bl_vd = _bl_sc.setdefault("visual_data", {})
                    _bpy_key = f"np_blender_py_{_ctr_sel_idx}"
                    _bpy_existing = str(_bl_hcd.get("blender_py") or _bl_vd.get("blender_py") or "").strip()
                    if not _bpy_existing:
                        _bpy_existing = _np_gen_bpy(_bl_sc, _ctr_topic, _ctr_sel_idx)
                        _bl_hcd["blender_py"] = _bpy_existing
                        _bl_vd["blender_py"] = _bpy_existing
                        _bl_hcd["engine_source_blender_py"] = "local_adapter"
                        _bl_vd["engine_source_blender_py"] = "local_adapter"
                    st.session_state.setdefault(_bpy_key, _bpy_existing)
                    _bpy_src_tag = str(_bl_hcd.get("engine_source_blender_py") or _bl_vd.get("engine_source_blender_py") or "local_adapter")
                    if _bpy_src_tag == "ai":
                        st.success(f"✅ AI-generated Blender 5.3 (bpy) script — Scene {_ctr_sel_idx+1}")
                    else:
                        st.info(f"⚙️ Topic-Adaptive Blender 5.3 (bpy) starter — Scene {_ctr_sel_idx+1} (click AI Generate below to customize)")
                    _bc1, _bc2, _bc3 = st.columns([1.3, 1.4, 1.1])
                    with _bc1:
                        if st.button("✨ AI Generate Blender Code", key=f"np_bpy_ai_btn_{_ctr_sel_idx}", use_container_width=True):
                            with st.spinner("Generating scene Blender 5.3 (bpy) code via AI..."):
                                _new_code, _new_src = _np_author_bpy(
                                    _bl_sc,
                                    _ctr_topic,
                                    notes=effective_notes,
                                    settings_ctx={
                                        "topic": _ctr_topic, "duration_mode": dur_key,
                                        "language": language, "voice": chosen_voice,
                                        "format": chosen_format, "visual_emphasis": visual_emphasis,
                                        "viral_mode": viral_mode, "platform": viral_platform,
                                    },
                                    llm_complete_fn=_np_raw_llm,
                                    idx=_ctr_sel_idx,
                                    allow_local_fallback=True,
                                )
                                st.session_state[_bpy_key] = _new_code
                                st.session_state.timeline = timeline
                                st.rerun()
                    with _bc2:
                        if st.button("🎬 Render Blender Preview Frame", key=f"np_bpy_prev_btn_{_ctr_sel_idx}", disabled=not _bl_connected, use_container_width=True):
                            with st.spinner("Rendering live Blender 5.3 EEVEE 3D frame…"):
                                _bp_res = _np_render_bpy_prev(str(st.session_state.get(_bpy_key) or _bpy_existing), width=540, height=960, progress_p=0.55)
                            if _bp_res.get("ok"):
                                st.session_state[f"np_bpy_prev_path_{_ctr_sel_idx}"] = _bp_res["path"]
                                st.success(f"Blender {_bp_res.get('version')} frame rendered!")
                            else:
                                st.error(f"Blender preview failed: {_bp_res.get('error')}")
                                if _bp_res.get("log"):
                                    st.code(_bp_res["log"][-1200:], language="text")
                    with _bc3:
                        _sc_bl_on = st.checkbox(
                            "Mount in MP4",
                            value=bool(_bl_hcd.get("use_blender_3d") or _bl_vd.get("use_blender_3d") or "blender_py" in (_bl_hcd.get("active_engines") or [])),
                            key=f"np_bpy_mount_{_ctr_sel_idx}",
                            help="Use local Blender 5.3 EEVEE to render this scene's frames in the final 9:16 MP4.",
                        )
                        _bl_hcd["use_blender_3d"] = bool(_sc_bl_on)
                        _bl_vd["use_blender_3d"] = bool(_sc_bl_on)
                        _act_l = list(_bl_hcd.get("active_engines") or _bl_vd.get("active_engines") or [])
                        if _sc_bl_on and "blender_py" not in _act_l:
                            _act_l.append("blender_py")
                        elif not _sc_bl_on and "blender_py" in _act_l:
                            _act_l = [x for x in _act_l if x != "blender_py"]
                        _bl_hcd["active_engines"] = _act_l
                        _bl_vd["active_engines"] = _act_l
                    _edited_bpy = st.text_area("Live Blender Python (bpy) code", key=_bpy_key, height=300, label_visibility="collapsed")
                    _bl_hcd["blender_py"] = _edited_bpy
                    _bl_vd["blender_py"] = _edited_bpy
                    _bl_hcd["ai_authored_blender_py"] = bool(str(_edited_bpy or "").strip())
                    _bl_vd["ai_authored_blender_py"] = bool(str(_edited_bpy or "").strip())
                    _prev_p = st.session_state.get(f"np_bpy_prev_path_{_ctr_sel_idx}")
                    if _prev_p and Path(str(_prev_p)).is_file():
                        st.image(str(_prev_p), caption=f"Live Blender {_bl_info.get('version')} EEVEE Preview · Scene {_ctr_sel_idx+1}", width=300)

            # ----------------------------------------------------------------
            # Generate AI Blueprint with HTML 2.5D mode
            # ----------------------------------------------------------------
            st.markdown("---")
            _html_scene_count = sum(
                bool(
                    str((scene.get("visual_data") or {}).get("html") or
                        (scene.get("visual_data") or {}).get("web_code") or
                        (scene.get("html_card_data") or {}).get("html") or "").strip()
                )
                for scene in (_ctr_tl_scenes or [])
            )
            _all_scenes_have_html = bool(_ctr_tl_scenes) and _html_scene_count == len(_ctr_tl_scenes)
            if not _all_scenes_have_html:
                st.markdown(
                    f"**🚀 HTML 2.5D coverage: {_html_scene_count}/{len(_ctr_tl_scenes or [])} scenes.** "
                    "Missing scenes साठी blueprint regenerate करा; प्रत्येक scene ला HTML + CSS + SVG लागेल:"
                )
                if st.button(
                    f"⚡ Generate / Repair Blueprint ({_ctr_vm_sel.replace('_', ' ').title()})",
                    type="primary",
                    use_container_width=True,
                    key="np_gen_html25d_bp",
                ):
                    if not topic.strip():
                        st.error("Topic enter करा आधी.")
                    else:
                        st.session_state["np_html25d_pending"] = True
                        st.rerun()
            else:
                st.success(
                    f"✅ प्रत्येक scene साठी HTML 2.5D card तयार — {_html_scene_count}/{len(_ctr_tl_scenes)} scenes. "
                    "**Render Final 9:16 Reel** button दाबा → Playwright ने frames render होतील."
                )
                if st.button(
                    f"🔄 Re-Generate Blueprint ({_ctr_vm_sel.replace('_', ' ').title()})",
                    use_container_width=True,
                    key="np_regen_html25d_bp",
                ):
                    st.session_state["np_html25d_pending"] = True
                    st.rerun()


        st.markdown("---")
        # -----------------------------------------------------------------------
        # end ▦ Visual Model for Hero Card
        # -----------------------------------------------------------------------

        _active_bl_flag = bool(use_blender_3d and _bl_connected)
        st.markdown(selected_assets_html(timeline, active_mode=_ctr_vm_sel, use_blender_3d=_active_bl_flag), unsafe_allow_html=True)
        st.markdown(storyboard_html(rows, active_mode=_ctr_vm_sel, use_blender_3d=_active_bl_flag, topic=str(topic or "")), unsafe_allow_html=True)
        if isinstance(timeline, dict) and (timeline.get("scenes") or []):
            with st.expander("🎬 1-Click Single Scene Frame Preview (Test Before Full Render)", expanded=False):
                _pv_scenes = list(timeline.get("scenes") or [])
                _pc1, _pc2 = st.columns([2.4, 1.0])
                with _pc1:
                    _pv_idx = st.selectbox(
                        "Choose Scene to Preview",
                        list(range(len(_pv_scenes))),
                        format_func=lambda i: f"Scene {i + 1}: {(_pv_scenes[i].get('visual_data') or {}).get('title') or _pv_scenes[i].get('title') or 'Untitled'}",
                        key="np_single_pv_idx",
                    )
                with _pc2:
                    st.write("")
                    _do_pv = st.button("📸 Preview Frame", use_container_width=True, key="np_single_pv_btn")
                if _do_pv:
                    with st.spinner(f"Rendering real Scene {_pv_idx + 1} preview frame..."):
                        try:
                            _pv_sc = dict(_pv_scenes[_pv_idx])
                            _pv_sc["topic"] = str(topic or timeline.get("topic") or "")
                            _pv_sc["_all_scenes"] = _pv_scenes
                            _pv_bl = False
                            if _ctr_vm_sel == "hybrid_auto":
                                from core.hybrid_director import choose_hybrid_scene_route
                                _hr_pv = choose_hybrid_scene_route(_pv_sc, _pv_idx, len(_pv_scenes), blender_connected=_active_bl_flag)
                                _pv_mode = _hr_pv["mode"]
                                _pv_bl = bool(_hr_pv["use_blender_3d"])
                                _pv_sc["studio_renderer_mode"] = _pv_mode
                                if _hr_pv["blender_layout"]:
                                    _pv_sc["blender_layout"] = _hr_pv["blender_layout"]
                                if _hr_pv["blender_camera"]:
                                    _pv_sc["blender_camera"] = _hr_pv["blender_camera"]
                            else:
                                _pv_mode = _normalize_ui_renderer_mode(_ctr_vm_sel)
                                _pv_bl = _active_bl_flag
                                _pv_sc["studio_renderer_mode"] = _pv_mode
                            _pv_out = OUTPUT_DIR / f"single_preview_s{_pv_idx + 1}.jpg"
                            if _pv_bl and _bl_connected:
                                from core.blender_engine import generate_local_blender_script, render_blender_preview_frame
                                _bl_script = generate_local_blender_script(_pv_sc, topic=_pv_sc["topic"], idx=_pv_idx)
                                _pv_res = render_blender_preview_frame(_bl_script, width=480, height=854, progress_p=0.72)
                                if not _pv_res.get("ok"):
                                    raise RuntimeError(_pv_res.get("error") or "Blender preview failed")
                                st.session_state["np_single_pv_path"] = str(_pv_res["path"])
                                st.session_state["np_single_pv_lbl"] = f"Scene {_pv_idx + 1} · Blender 5.3.1 EEVEE ({_pv_sc.get('blender_layout') or 'auto'} / {_pv_sc.get('blender_camera') or 'auto'})"
                            else:
                                from core.radial_canvas_engine import build_radial_universe_html
                                from core.living_diagram_engine import build_living_diagram_html
                                from core.studio_templates import build_studio_template_html
                                from playwright.sync_api import sync_playwright
                                if _pv_mode == "radial_universe":
                                    _pv_html = build_radial_universe_html(topic=_pv_sc["topic"], scenes=_pv_scenes, active_scene_idx=_pv_idx + 1, width=540, height=960)
                                elif _pv_mode == "living_diagram":
                                    _pv_html = build_living_diagram_html(_pv_sc, scene_idx=_pv_idx + 1, total_scenes=len(_pv_scenes), width=540, height=960, topic=_pv_sc["topic"])
                                else:
                                    _pv_html = build_studio_template_html(_pv_sc, scene_idx=_pv_idx + 1, total_scenes=len(_pv_scenes), width=540, height=960, topic=_pv_sc["topic"])
                                with sync_playwright() as _pw:
                                    _br = _pw.chromium.launch()
                                    _pg = _br.new_page(viewport={"width": 540, "height": 960})
                                    _pg.set_content(_pv_html)
                                    _pg.wait_for_timeout(350)
                                    _pg.evaluate("() => { if (window.__setStudioProgress) window.__setStudioProgress(0.72); if (window.__setRadialProgress) window.__setRadialProgress(0.72); }")
                                    _pg.wait_for_timeout(120)
                                    _pg.screenshot(path=str(_pv_out), type="jpeg", quality=88)
                                    _br.close()
                                st.session_state["np_single_pv_path"] = str(_pv_out)
                                st.session_state["np_single_pv_lbl"] = f"Scene {_pv_idx + 1} · {_pv_mode} (Playwright Frame)"
                        except Exception as _pv_exc:
                            st.error(f"Preview failed: {_pv_exc}")
                _pv_saved = str(st.session_state.get("np_single_pv_path") or "")
                if _pv_saved and Path(_pv_saved).exists():
                    st.image(_pv_saved, caption=str(st.session_state.get("np_single_pv_lbl") or ""), width=300)
        st.markdown(timeline_html(rows), unsafe_allow_html=True)
        _tl_scenes = (timeline or {}).get("scenes") if isinstance(timeline, dict) else None
        if isinstance(_tl_scenes, list) and _tl_scenes:
            with st.expander("🎛️ Edit Scenes & Timeline Tracks (Narration, Card Model, Zoom, SFX, Reorder)", expanded=False):
                _sc_opts = list(range(len(_tl_scenes)))
                _sel_idx = st.selectbox(
                    "Select Scene to Edit",
                    _sc_opts,
                    format_func=lambda idx: f"Scene {idx + 1}: {(_tl_scenes[idx].get('visual_data') or {}).get('title') or _tl_scenes[idx].get('title') or 'Untitled'} ({float(_tl_scenes[idx].get('duration', 2.5)):.1f}s)",
                    key="np_tl_edit_idx",
                )
                _sc = dict(_tl_scenes[_sel_idx])
                _vd = dict(_sc.get("visual_data") or {})
                _cur_title = str(_vd.get("title") or _sc.get("title") or f"Scene {_sel_idx + 1}")
                _cur_vm = str(_vd.get("visual_mode") or "auto")
                if _cur_vm not in TIMELINE_VISUAL_MODELS:
                    _cur_vm = "auto"
                _cur_zoom = str(_sc.get("camera_zoom") or _vd.get("camera_zoom") or ("zoom_in" if _sel_idx % 2 == 0 else "zoom_out"))
                if _cur_zoom not in ("zoom_in", "zoom_out", "pan_focus"):
                    _cur_zoom = "zoom_in"
                _cur_sfx = str(_sc.get("sfx_cue") or "pop_snap")
                if _cur_sfx not in TIMELINE_SFX_CUES:
                    _cur_sfx = "pop_snap"
                _cur_dur = float(_sc.get("duration") or 2.8)
                _cur_narr = str(_sc.get("narration") or "")

                ec1, ec2, ec3 = st.columns([2.2, 1.3, 1.0])
                with ec1:
                    _new_title = st.text_input("Scene Title", value=_cur_title, key=f"np_ed_t_{_sel_idx}_{len(_tl_scenes)}")
                with ec2:
                    _new_vm = st.selectbox(
                        "Card / Visual Model",
                        TIMELINE_VISUAL_MODELS,
                        index=TIMELINE_VISUAL_MODELS.index(_cur_vm),
                        key=f"np_ed_vm_{_sel_idx}_{len(_tl_scenes)}",
                    )
                with ec3:
                    _new_dur = st.number_input("Duration (s)", min_value=1.2, max_value=15.0, value=round(_cur_dur, 1), step=0.2, key=f"np_ed_dur_{_sel_idx}_{len(_tl_scenes)}")

                ec4, ec5 = st.columns(2)
                with ec4:
                    _new_zoom = st.selectbox(
                        "Camera Zoom / Focus",
                        ["zoom_in", "zoom_out", "pan_focus"],
                        index=["zoom_in", "zoom_out", "pan_focus"].index(_cur_zoom),
                        key=f"np_ed_zm_{_sel_idx}_{len(_tl_scenes)}",
                    )
                with ec5:
                    _new_sfx = st.selectbox(
                        "SFX Cue",
                        TIMELINE_SFX_CUES,
                        index=TIMELINE_SFX_CUES.index(_cur_sfx),
                        key=f"np_ed_sfx_{_sel_idx}_{len(_tl_scenes)}",
                    )
                _new_narr = st.text_area("Voiceover Narration (Spoken Script)", value=_cur_narr, height=76, key=f"np_ed_nar_{_sel_idx}_{len(_tl_scenes)}")

                b1, b2, b3, b4, b5 = st.columns([1, 1, 1.1, 1.1, 1.4])
                if b1.button("⬆️ Up", disabled=_sel_idx == 0, use_container_width=True, key="np_ed_up"):
                    _tl_scenes[_sel_idx - 1], _tl_scenes[_sel_idx] = _tl_scenes[_sel_idx], _tl_scenes[_sel_idx - 1]
                    timeline["scenes"] = _tl_scenes
                    st.session_state.timeline = _rebalance_timeline_rows(timeline)
                    st.session_state["np_tl_edit_idx"] = _sel_idx - 1
                    st.rerun()
                if b2.button("⬇️ Down", disabled=_sel_idx >= len(_tl_scenes) - 1, use_container_width=True, key="np_ed_dn"):
                    _tl_scenes[_sel_idx + 1], _tl_scenes[_sel_idx] = _tl_scenes[_sel_idx], _tl_scenes[_sel_idx + 1]
                    timeline["scenes"] = _tl_scenes
                    st.session_state.timeline = _rebalance_timeline_rows(timeline)
                    st.session_state["np_tl_edit_idx"] = _sel_idx + 1
                    st.rerun()
                if b3.button("➕ Insert Copy", use_container_width=True, key="np_ed_add"):
                    _dup = json.loads(json.dumps(_tl_scenes[_sel_idx]))
                    (_dup.setdefault("visual_data", {}))["title"] = f"{_cur_title} (Part 2)"
                    _tl_scenes.insert(_sel_idx + 1, _dup)
                    timeline["scenes"] = _tl_scenes
                    st.session_state.timeline = _rebalance_timeline_rows(timeline)
                    st.session_state["np_tl_edit_idx"] = _sel_idx + 1
                    st.rerun()
                if b4.button("🗑️ Delete", disabled=len(_tl_scenes) <= 2, use_container_width=True, key="np_ed_del"):
                    _tl_scenes.pop(_sel_idx)
                    timeline["scenes"] = _tl_scenes
                    st.session_state.timeline = _rebalance_timeline_rows(timeline)
                    st.session_state["np_tl_edit_idx"] = max(0, _sel_idx - 1)
                    st.rerun()
                if b5.button("💾 Apply Edits", type="primary", use_container_width=True, key="np_ed_save"):
                    _vd["title"] = _new_title.strip() or _cur_title
                    _vd["visual_mode"] = "" if _new_vm == "auto" else _new_vm
                    _vd["camera_zoom"] = _new_zoom
                    _sc["title"] = _vd["title"]
                    _sc["camera_zoom"] = _new_zoom
                    _sc["sfx_cue"] = _new_sfx
                    _sc["duration"] = float(_new_dur)
                    _sc["audio_duration_sec"] = float(_new_dur)
                    _sc["narration"] = _new_narr.strip() or _cur_narr
                    _sc["visual_data"] = _vd
                    _tl_scenes[_sel_idx] = _sc
                    timeline["scenes"] = _tl_scenes
                    st.session_state.timeline = _rebalance_timeline_rows(timeline)
                    st.session_state["_user_edited_timeline"] = True
                    save_studio_checkpoint(topic.strip(), st.session_state.timeline, st.session_state.get("result"), st.session_state.logs)
                    st.toast(f"Scene {_sel_idx + 1} updated on timeline!", icon="💾")
                    st.rerun()

    with tab_viral:
        st.markdown("### Viral Content Toolkit")
        st.caption("Generate hooks, SEO-ready copy, localization drafts, comment replies, quiz beats and a repeatable series plan from the same topic.")
        v1, v2, v3 = st.columns(3)
        with v1:
            st.metric("Primary hook", viral_pack["mode"])
        with v2:
            st.metric("Platform", viral_pack["platform"])
        with v3:
            st.metric("Language", viral_pack["language"])
        st.markdown("#### Hook options")
        for i, hook in enumerate(viral_pack["hooks"], start=1):
            st.markdown(f"**{i}.** {hook}")
        st.markdown("#### Short-form script beats")
        st.write(" → ".join(viral_pack["script_beats"]))
        st.markdown("#### SEO description and hashtags")
        st.code(viral_pack["description"] + "\n\n" + " ".join(viral_pack["hashtags"]), language="text")
        st.markdown("#### Comment-reply draft")
        st.info(viral_pack["comment_reply"])
        st.markdown("#### Interactive quiz beat")
        quiz = viral_pack["quiz"]
        st.write(quiz["question"])
        st.write(" · ".join(f"{chr(65 + i)}. {x}" for i, x in enumerate(quiz["options"])))
        st.caption(f"Answer: {quiz['answer']} · {quiz['cta']}")
        st.markdown("#### Series planner")
        st.dataframe(viral_pack["series"], use_container_width=True, hide_index=True)
        st.markdown("#### A/B thumbnail concepts")
        st.dataframe(viral_pack["thumbnail_variants"], use_container_width=True, hide_index=True)
        st.markdown("#### Platform rule and trend score")
        st.info(viral_pack["platform_rules"]["caption"])
        st.metric("Topic trend-fit score", f"{viral_pack['trend_score']}/100")
        st.markdown("#### 7-day content calendar")
        st.dataframe(viral_pack["content_calendar"], use_container_width=True, hide_index=True)
        st.caption(viral_pack["safe_zone"])

    with tab_monitor:
        st.markdown("### Live production monitor")
        st.caption("Observability for density, beat pacing, semantic coverage, word-sync readiness and render state.")
        _live_ai_status = str((timeline or {}).get("meta_director", {}).get("ai_content_status") or "not_run")
        if _live_ai_status.startswith(("gemini:", "groq:", "claude:", "openrouter:", "mistral:")):
            st.success(f"AI Director actual content provider: `{_live_ai_status}`. He scene script/plan tayar karto; voice engine vegla aahe.")
        else:
            st.warning(f"AI Director fallback/status: `{_live_ai_status}`. Ha blueprint deterministic planner ne tayar zala asu shakto; API key loaded asne mhanje API success nahi.")

        # -------------------------------------------------------------------
        # 🐞 Debug — raw AI Director response + per-scene field/engine presence
        # Shows exactly what the provider returned so a blank engine tab is
        # traceable to a missing AI field instead of a render bug.
        # -------------------------------------------------------------------
        with st.expander("🐞 Debug — AI response & per-scene engine check", expanded=False):
            _dbg_status = get_ai_director_status()
            _dbg_diag = get_ai_director_diagnostics()
            _dbg_raw = get_ai_director_raw()
            st.markdown(f"**AI Director status code:** `{_dbg_status}`")
            if _dbg_diag:
                st.markdown(
                    f"**Raw response:** {int(_dbg_diag.get('raw_chars') or len(_dbg_raw)):,} chars · "
                    f"**Scenes parsed:** {int(_dbg_diag.get('scene_count') or 0)} · "
                    f"**Engines returned:** {int(_dbg_diag.get('total_engines') or 0)}"
                )
                if _dbg_diag.get("error"):
                    _dbg_keys = f" · top-level keys: `{_dbg_diag.get('keys')}`" if _dbg_diag.get("keys") else ""
                    st.error(f"Plan rejected: `{_dbg_diag['error']}`{_dbg_keys}")
                _dbg_rows = []
                for _dbg_row in _dbg_diag.get("scenes", []):
                    _dbg_core = _dbg_row.get("core", {})
                    _dbg_rows.append({
                        "Scene":  _dbg_row.get("scene"),
                        "Title":  _dbg_row.get("title", ""),
                        "HTML":   "✅" if _dbg_core.get("html") else "❌",
                        "CSS":    "✅" if _dbg_core.get("css") else "❌",
                        "SVG":    "✅" if _dbg_core.get("svg") else "❌",
                        "JS":     "✅" if _dbg_core.get("js") else "❌",
                        "HTML len": _dbg_row.get("html_len", 0),
                        "CSS len":  _dbg_row.get("css_len", 0),
                        "Engines":  ", ".join(_dbg_row.get("engines", [])) or "— none —",
                    })
                if _dbg_rows:
                    st.dataframe(_dbg_rows, use_container_width=True, hide_index=True)
                st.caption("If every Engines cell is '— none —' the provider skipped the code fields; the tabs then stay blank by design.")
            else:
                st.info("No AI Director call captured yet. Blueprint generate करा → मग इथे खरा provider response दिसेल.")
            st.caption("Raw provider response (copy-paste this if tabs stay blank):")
            _dbg_show = _dbg_raw[:20000]
            if len(_dbg_raw) > 20000:
                _dbg_show += f"\n... [truncated {len(_dbg_raw) - 20000:,} more chars — Download for the full text]"
            st.code(_dbg_show or "(empty — no response captured)", language="json")
            if _dbg_raw:
                st.download_button(
                    "⬇️ Download raw AI response",
                    _dbg_raw,
                    file_name="nanopro_ai_raw.json",
                    mime="application/json",
                    key="np_dbg_raw_dl",
                )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Scenes", monitor["scenes"], help="Current blueprint scene count")
        m2.metric("Duration", f'{monitor["duration"]:.1f}s', help="Voice-aligned timeline duration")
        m3.metric("Beat density", f'{monitor["avg_beats"]:.1f}/scene', help="Target: at least 2 beats per scene")
        m4.metric("Render", monitor["render"].title())
        p1, p2, p3 = st.columns(3)
        with p1:
            st.write("**Voice-sync coverage**")
            st.progress(min(1.0, float(monitor["sync"])))
            st.caption(f'{int(monitor["sync"] * 100)}% scenes have key-term/timestamp readiness')
        with p2:
            st.write("**Scene density**")
            st.progress(min(1.0, float(monitor["density"]) / 10.0))
            st.caption(f'{monitor["density"]:.1f} scenes per 30 seconds · target 6–10')
        with p3:
            st.write("**Health warnings**")
            st.progress(min(1.0, float(monitor["warnings"]) / max(1, monitor["scenes"])), text=f'{monitor["warnings"]} scene warnings')
            st.caption("Warnings flag missing narration, sparse beats, or non-snappy duration")
        c1, c2 = st.columns([1.1, 1.9])
        with c1:
            st.write("**Active systems**")
            st.code(f'Semantic modes: {monitor["semantic"]}\nTotal beats: {monitor["beats"]}\nLast event: {monitor["last_log"][-72:]}', language="text")
        with c2:
            st.write("**Scene health / sync matrix**")
            if monitor_rows:
                st.dataframe(monitor_rows, use_container_width=True, hide_index=True)
            else:
                st.info("Generate a blueprint to start monitoring scene health.")

        # -------------------------------------------------------------------
        # HTML 2.5D Card scene-wise status monitor
        # -------------------------------------------------------------------
        _mon_scenes = (timeline or {}).get("scenes") if isinstance(timeline, dict) else None
        if _mon_scenes and str(st.session_state.get("np_ctr_vm_sel") or "") == "HTML 2.5D Card":
            st.markdown("---")
            st.markdown("### 🌐 HTML 2.5D Card — Scene-wise Status")
            st.caption("Each scene: generated HTML / CSS / SVG ready check + Playwright render status. Scene content comes from the AI Director when its provider call succeeds.")
            try:
                from core.web_generative_engine import detect_web_engine as _det_we
                _pw_ok, _pw_path = _det_we()
            except Exception:
                _pw_ok, _pw_path = False, None
            _mn_total = len(_mon_scenes)
            _mn_html = sum(1 for s in _mon_scenes if str((s.get("visual_data") or {}).get("html") or (s.get("visual_data") or {}).get("web_code") or "").strip())
            _mn_css  = sum(1 for s in _mon_scenes if str((s.get("visual_data") or {}).get("css") or "").strip())
            _mn_svg  = sum(1 for s in _mon_scenes if str((s.get("visual_data") or {}).get("svg") or "").strip())
            _mc1, _mc2, _mc3, _mc4 = st.columns(4)
            _mc1.metric("Total Scenes", _mn_total)
            _mc2.metric("HTML Ready", f"{_mn_html}/{_mn_total}", delta="All done" if _mn_html == _mn_total else f"{_mn_total - _mn_html} pending", delta_color="normal" if _mn_html == _mn_total else "inverse")
            _mc3.metric("CSS Ready", f"{_mn_css}/{_mn_total}")
            _mc4.metric("Playwright", "Ready" if _pw_ok else "Not found", help="Install: pip install playwright && playwright install chromium")
            if not _pw_ok:
                st.warning("Playwright not found — HTML 2.5D will fall back to Pillow renderer.")
            _mn_rows = []
            for _mni, _mnsc in enumerate(_mon_scenes):
                _mnvd = _mnsc.get("visual_data") or {}
                _mn_hh = bool(str(_mnvd.get("html") or _mnvd.get("web_code") or "").strip())
                _mn_rows.append({
                    "Scene":       f"Scene {_mni + 1}",
                    "Title":       str(_mnvd.get("title") or _mnsc.get("title") or "Untitled")[:36],
                    "Visual Mode": str(_mnvd.get("visual_mode") or "auto")[:24],
                    "HTML":        "Yes" if _mn_hh else "Pending",
                    "CSS":         "Yes" if str(_mnvd.get("css") or "").strip() else "Pending",
                    "SVG":         "Yes" if str(_mnvd.get("svg") or "").strip() else "Pending",
                    "HTML Size":   f"{len(str(_mnvd.get('html') or '')):,} ch" if _mn_hh else "-",
                    "Render":      "Playwright" if (_mn_hh and _pw_ok) else ("Pillow" if _mn_hh else "pending"),
                })
            st.dataframe(_mn_rows, use_container_width=True, hide_index=True)
            _mn_pct = _mn_html / max(1, _mn_total)
            st.progress(_mn_pct, text=f"{_mn_html}/{_mn_total} scenes HTML ready ({int(_mn_pct * 100)}%)")
            if _mn_html == _mn_total:
                st.success("All scenes ready! Click Render Final 9:16 Reel.")
            elif _mn_html == 0:
                st.info("Click Generate AI Blueprint with HTML 2.5D Cards to generate HTML per scene.")
            else:
                st.warning(f"{_mn_total - _mn_html} scenes still pending. Re-generate blueprint.")
        elif _mon_scenes:
            _mn_vm: Dict[str, int] = {}
            for _mnsc in _mon_scenes:
                _mnk = str((_mnsc.get("visual_data") or {}).get("visual_mode") or _mnsc.get("visual_type") or "auto")
                _mn_vm[_mnk] = _mn_vm.get(_mnk, 0) + 1
            if _mn_vm:
                st.markdown("---")
                st.markdown("**Visual Mode Distribution**")
                st.dataframe([{"Visual Mode": k, "Scenes": v} for k, v in sorted(_mn_vm.items(), key=lambda x: -x[1])], use_container_width=True, hide_index=True)

    with tab_json:
        payload = {"production_contract": production_contract, "config": live_config, "timeline": timeline or {}}
        st.caption("Advanced Production Contract v4.0 + live runtime config + current blueprint")
        ai_status = str((timeline or {}).get("meta_director", {}).get("ai_content_status") or "not_run")
        if ai_status.startswith(("gemini:", "groq:", "claude:", "openrouter:", "mistral:")):
            st.success(f"AI Director actual content source: `{ai_status}`. TTS/voiceover is generated separately by Edge-TTS or ElevenLabs.")
        else:
            st.warning(f"AI Director fallback/status: `{ai_status}`. The blueprint remains renderable, but its copy came from the deterministic planner.")
        st.code(json.dumps(payload, indent=2, ensure_ascii=False), language="json")

    with tab_assets:
        cat_meta = manifest.get("categories") if isinstance(manifest.get("categories"), dict) else {}
        all_cats = sorted(set(cat_meta.keys()) | {asset_kind(a) for a in manifest.get("assets", []) if asset_kind(a)})
        total_idx = int(manifest.get("total_indexed", len(manifest.get("assets", []))))
        used_in_reel = set()
        for _sc in ((timeline or {}).get("scenes") or []):
            _vd = _sc.get("visual_data") or {}
            for _ck in ("scene_visual_category", "interactive_motion_category", "extended_visual_category"):
                if _vd.get(_ck):
                    used_in_reel.add(str(_vd[_ck]))
        if timeline:
            used_in_reel.update({"backgrounds", "theme_palettes", "icons", "fonts", "sfx", "captions_ui", "3d_motion", "clay_3d", "transitions", "code_snippets", "charts_graphs", "logos_brands"})
        _CORE_PIPE_CATS = {
            "backgrounds", "theme_palettes", "icons", "fonts", "sfx", "captions_ui", "3d_motion",
            "clay_3d", "transitions", "code_snippets", "charts_graphs", "interactive_process_motion",
            "data_storytelling_motion", "micro_interactions_motion", "logos_brands", "cloud_providers",
            "flow_nodes_edges", "timelines", "comparison_matrices", "screen_recordings",
            "takeaway_summaries", "mindmaps", "heatmaps", "roadmaps", "infographics",
            "schema_tables", "sql_tables", "query_plans", "index_trees", "venn_diagrams", "funnels",
            "lineage_graphs", "lakehouse_layers", "decision_trees", "before_after_splits",
            "glassmorphism_cards", "kpi_cards", "agent_loops", "rag_pipelines", "prompt_cards",
            "cicd_pipelines", "deployment_strategies", "cdc_streams", "webhooks_events",
            "api_schemas", "rest_endpoints", "encryption_locks", "security_shields",
            "pii_masking_overlays", "diagrams", "badges", "callouts",
            "file_transfer_streams", "warehouse_star_schemas", "sql_execution_plans",
            "python_execution_traces", "audit_compliance_seals", "zero_trust_gates",
            "bi_drilldown_cards", "interactive_alert_popups", "etl_pipeline_stages",
            "emoji_reaction_stickers", "laptop_web_demos", "viewport_scroll_frames",
            "callout_annotations", "interactive_cursor_buttons",
            "before_after_slider_cards", "marker_callout_draws", "bento_tile_grids",
            "kinetic_helix_tunnels", "browser_highlighter_demos", "extrude_typography_stats",
            "claude_ai_agents", "database_cylinders_3d", "server_rack_clusters",
            "network_vpc_tunnels", "mobile_app_devices", "git_branch_workflows",
        }
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Total Assets (GitHub)", f"{total_idx:,}")
        a2.metric("Categories", len(all_cats))
        a3.metric("Loaded Previews", f'{len(manifest.get("assets", [])):,}')
        a4.metric("Used in Current Video", f"{len(used_in_reel)} cats" if used_in_reel else f"{len(_CORE_PIPE_CATS)} pool")

        with st.expander(f"📋 Category Directory & Counts ({len(all_cats)} Categories · {total_idx:,} Assets)", expanded=True):
            ql_dir = (st.session_state.get("np_asset_q") or "").lower().strip()
            dir_rows = [
                {
                    "Category Name": cname,
                    "Total Count": int((cat_meta.get(cname) or {}).get("count_expected") or 0),
                    "Video Engine Status": (
                        "🟢 Used in Current Video" if cname in used_in_reel
                        else ("⚡ Active Topic Pool" if cname in _CORE_PIPE_CATS else "📦 Extended Catalog (UI)")
                    ),
                    "Role": str((cat_meta.get(cname) or {}).get("default_role") or "ui_overlay"),
                    "Loaded Previews": sum(1 for a in manifest.get("assets", []) if asset_kind(a) == cname),
                }
                for cname in all_cats
                if not ql_dir or ql_dir in cname.lower()
            ]
            st.dataframe(dir_rows, use_container_width=True, hide_index=True)

        c1, c2 = st.columns([2, 1])
        with c1:
            q = st.text_input("Search assets by tag or category", placeholder="interactive_process_motion, logos_brands, schema_tables…", key="np_asset_q")
        with c2:
            kinds = ["all"] + all_cats
            kind = st.selectbox(
                f"Category (All {len(all_cats)})",
                kinds,
                format_func=lambda k: "All Categories" if k == "all" else f"{k} ({int((cat_meta.get(k) or {}).get('count_expected') or 0):,})",
                key="np_asset_kind",
            )
        ql = (q or "").lower().strip()
        filtered = [
            a for a in manifest.get("assets", [])
            if (kind == "all" or asset_kind(a) == kind)
            and (not ql or ql in (str(asset_kind(a)) + " " + str(asset_name(a)) + " " + " ".join(asset_tags(a)) + " " + str(a.get("path", ""))).lower())
        ]
        st.caption(f"{len(filtered):,} matching preview samples · showing first 48 (out of {total_idx:,} indexed & pushed to GitHub)")
        st.markdown(asset_grid_html(filtered), unsafe_allow_html=True)

    with tab_queue:
        res = st.session_state.get("result")
        if res:
            st.markdown(
                f'<div class="np-scene" style="cursor:default"><div class="np-thumb">🎞</div>'
                f'<div class="np-scene-info"><div class="np-scene-title">{esc(res.get("video_filename"))} '
                f'<span class="np-role np-role-summary">done</span></div>'
                f'<div class="np-scene-line"><span class="np-k">◉ {esc(res.get("resolution"))} @ {res.get("fps")} FPS · '
                f'{res.get("duration_sec")}s · {res.get("scenes")} scenes · {res.get("words")} words · '
                f'audio: {esc(str(res.get("audio_status") or "ready"))} · encoded in {res.get("elapsed_sec")}s</span></div></div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="np-empty">No render job yet. Generate a blueprint, then hit '
                        '<b>Render Final 9:16 Reel</b> in the right panel.</div>', unsafe_allow_html=True)
        st.markdown('<div class="np-head" style="margin-top:12px">Pipeline Log</div>', unsafe_allow_html=True)
        logs = st.session_state.get("logs") or ["Waiting for a job…"]
        st.code("\n".join(logs[-80:]), language="log")

with right:
    render_clicked = st.button("RENDER FINAL 9:16 REEL (.MP4)", type="primary", use_container_width=True)
    prog = st.empty()
    rstatus = st.empty()
    flash_msg = st.session_state.pop("last_render_flash", None)
    if flash_msg:
        rstatus.success(flash_msg)
    flash_warn = st.session_state.pop("last_render_flash_warn", None)
    if flash_warn:
        rstatus.warning(flash_warn)


    _active_stale = _blueprint_stale_reason(timeline, topic.strip(), dur_key, effective_notes, repository_source, bool(public_hero_cards), html25d_val="html25d" if _timeline_renderer_mode(timeline) == "html25d" else "")
    if _active_stale and timeline and timeline.get("scenes"):
        _tl_d = _timeline_dur_mode(timeline) or "unknown"
        if _active_stale == "html25d_mode_changed":
            st.warning(
                f"Blueprint has {len(timeline.get('scenes') or [])} scenes but no AI-generated HTML cards. "
                "Go to **▤ AI Storyboard** tab and click "
                "**⚡ Generate AI Blueprint with HTML 2.5D Cards** to regenerate."
            )
        else:
            st.warning(
                f"Sidebar settings changed (`{_active_stale}` · loaded `{_tl_d}`, {len(timeline.get('scenes') or [])} scenes). "
                f"Click **Render** to auto-rebuild with `{dur_key}` or click **Generate AI Video Blueprint**."
            )

    if render_clicked:
        if not topic.strip():
            st.error("Enter a topic or scenario first.")
        elif st.session_state.get("np_async_render_job"):
            st.warning("A reel is already rendering. Scene previews will appear here as they become ready.")
        else:
            try:
                _render_stale = _blueprint_stale_reason(
                    timeline, topic.strip(), dur_key, effective_notes,
                    repository_source, bool(public_hero_cards),
                    html25d_val="html25d" if _timeline_renderer_mode(timeline) == "html25d" else "",
                )
                _repeat_rerender = bool(
                    auto_vary_cards
                    and isinstance(st.session_state.get("result"), dict)
                    and not st.session_state.get("_user_edited_timeline")
                    and timeline
                    and str(st.session_state.get("_last_rendered_seed") or "") == str(timeline.get("render_seed") or "")
                )
                _sync_r2_clay_once()
                render_timeline = json.loads(json.dumps(timeline or {}))
                if hero_theme_mode != "auto":
                    for render_scene in render_timeline.get("scenes") or []:
                        if isinstance(render_scene, dict):
                            render_vd = render_scene.setdefault("visual_data", {})
                            if isinstance(render_vd, dict):
                                render_vd["theme_mode"] = hero_theme_mode
                st.session_state["np_async_render_job"] = _start_async_render(
                    timeline_value=render_timeline,
                    topic_value=topic.strip(), dur_value=dur_key,
                    notes_value=effective_notes, repository_value=repository_source,
                    public_sources=bool(public_hero_cards), auto_vary=auto_vary_cards,
                    voice_value=chosen_voice, elevenlabs_value=elevenlabs_model_id,
                    format_value=chosen_format, export_value=export_key,
                    local_value=is_local_machine, caption_value=caption_style,
                    bgm_value=bgm_style, bgm_volume_value=bgm_volume,
                    voice_delivery_value=voice_delivery, voice_rate_value=voice_rate_pct,
                    voice_pitch_value=voice_pitch_hz, vocal_eq_value=vocal_eq,
                    renderer_mode_value=_timeline_renderer_mode(render_timeline),
                    repeat_rerender=_repeat_rerender or bool(_render_stale),
                )
                st.session_state.logs.append(f"[{time.strftime('%H:%M:%S')}] render: background pipeline started")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                rstatus.error(f"Render failed to start: {exc}")

    _render_live_preview()

    # Output video & download button directly below "Reel ready in ..."
    result = st.session_state.get("result")
    _render_job = _active_render_job()
    _render_running = bool(_render_job and str(_render_job.get("status")) == "running")
    if not _render_running and isinstance(result, dict) and result.get("video_path") and Path(str(result["video_path"])).exists():
        if not flash_msg:
            rstatus.success(f"Reel ready in {result.get('elapsed_sec')}s 🎉")
        if result.get("audio_path") and Path(str(result["audio_path"])).is_file():
            st.caption(f'Audio ready · {result.get("audio_status", "ready")}')
            st.audio(result["audio_path"])

    rendered_count = int(result.get("scenes", 0) or 0) if isinstance(result, dict) else 0
    gallery_rows = rows or []
    result_video = Path(str(result.get("video_path"))) if not _render_running and isinstance(result, dict) and result.get("video_path") and Path(str(result.get("video_path"))).exists() else None
    has_rendered_frames = bool(result_video)

    st.markdown('<div class="np-card"><div class="np-head"><span>9:16 Scene Preview Gallery</span>'
                '<span class="head-icons" style="color:#8da0bd">🎞</span></div>',
                unsafe_allow_html=True)
    if has_rendered_frames and gallery_rows:
        gallery_scene_count = max(rendered_count, len(gallery_rows))
        st.markdown(scene_gallery_html(gallery_rows, gallery_scene_count, result_video), unsafe_allow_html=True)
        st.markdown(
            '<div style="text-align:center;font-size:11px;color:#8da0bd;margin-top:8px">'
            f'{gallery_scene_count} rendered scene{"s" if gallery_scene_count != 1 else ""} · swipe horizontally</div></div>',
            unsafe_allow_html=True,
        )
    else:
        if _render_running:
            _live_pct = max(0, min(100, int(_render_job.get("progress") or 0)))
            st.markdown(
                '<div class="np-preview-empty">🎬 Rendering in progress '
                f'({_live_pct}%) — image previews are hidden to keep rendering fast. '
                'The normal scene gallery appears when the reel is ready.</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="np-preview-empty">Generate a blueprint and click <b>Render Final 9:16 Reel</b> above to browse rendered scenes.</div></div>',
                unsafe_allow_html=True,
            )

    # The final MP4 is intentionally shown after audio and the complete
    # preview gallery, matching the preview-first export experience.
    if not _render_running and isinstance(result, dict) and result.get("video_path") and Path(str(result["video_path"])).exists():
        st.markdown(
            f'<div class="np-card" style="border-color:rgba(52,211,153,.3)">'
            f'<div class="np-head"><span>⬇ {esc(result.get("video_filename"))}</span>'
            f'<span class="np-role np-role-summary">done</span></div>',
            unsafe_allow_html=True,
        )
        st.video(result["video_path"])
        with open(result["video_path"], "rb") as vf:
            st.download_button(
                "⬇ Download MP4",
                data=vf.read(),
                file_name=Path(result["video_path"]).name,
                mime="video/mp4",
                type="primary",
                use_container_width=True,
            )
        _render_engine_used = "🌐 Playwright HTML 2.5D" if _is_html25d_active else "🖌 Pillow Legacy"
        st.caption(
            f'{result.get("resolution")} @ {result.get("fps")} FPS · {result.get("duration_sec")}s · '
            f'{result.get("scenes")} scenes · {result.get("words")} words · '
            f'Render: {_render_engine_used} · audio: {result.get("audio_status", "ready")} · encoded in {result.get("elapsed_sec")}s'
        )
        with st.expander("☁️ Cloud Export (Shotstack / Creatomate)"):
            st.caption(
                "Online-only: uploads this finished MP4 to a hosted video API and returns a permanent CDN URL. "
                "The API key is kept in this session only — it is never written to disk or committed."
            )
            _ce_col_a, _ce_col_b = st.columns([1, 1])
            with _ce_col_a:
                _ce_provider = st.selectbox(
                    "Provider",
                    list(CLOUD_PROVIDERS.keys()),
                    format_func=lambda _k: CLOUD_PROVIDERS[_k]["label"],
                    key="np_cloud_provider",
                )
            _ce_meta = CLOUD_PROVIDERS[_ce_provider]
            _ce_envs = list(_ce_meta["environments"])
            with _ce_col_b:
                if len(_ce_envs) > 1:
                    _ce_env = st.selectbox(
                        "Environment",
                        _ce_envs,
                        index=_ce_envs.index(_ce_meta["default_env"]),
                        key=f"np_cloud_env_{_ce_provider}",
                    )
                else:
                    _ce_env = _ce_meta["default_env"]
            _ce_key = st.text_input(
                "API key",
                type="password",
                key="np_cloud_key",
                placeholder=_ce_meta["key_hint"],
                help=_ce_meta["note"],
            )
            _ce_source_url = ""
            if _ce_meta["upload"] == "url":
                _ce_source_url = st.text_input(
                    "Public MP4 URL",
                    key="np_cloud_src",
                    placeholder="https://your-bucket/reel.mp4",
                ).strip()
            if st.button("🚀 Export to cloud", type="primary", use_container_width=True, key="np_cloud_go"):
                _ce_log = st.empty()
                try:
                    _ce_res = export_to_cloud(
                        _ce_provider,
                        _ce_key,
                        file_path=None if _ce_meta["upload"] == "url" else result["video_path"],
                        source_url=_ce_source_url,
                        env=_ce_env,
                        width=int(out_w),
                        height=int(out_h),
                        on_progress=lambda _m: _ce_log.info(_m),
                    )
                    _ce_log.success("Cloud render ready")
                    st.video(_ce_res["url"])
                    st.markdown(f"[⬇ Open / download MP4]({_ce_res['url']})")
                except CloudExportError as _ce_exc:
                    st.error(f"Cloud export failed: {_ce_exc}")
                except Exception as _ce_exc:  # noqa: BLE001
                    st.error(f"Cloud export error: {_ce_exc}")
        st.markdown("</div>", unsafe_allow_html=True)

    live_encoder = str((result or {}).get("encoder") or active_encoder_label(export_spec))
    voice_status = f"{voice_label}" + (f" · {result.get('audio_status')}" if isinstance(result, dict) and result.get("audio_status") else "")
    st.markdown(
        '<div class="np-card"><div class="np-head"><span>⚙ Render Engine Status</span></div>'
        + engine_status_html(
            export_fps,
            out_w,
            out_h,
            len(rows),
            export_mode,
            encoder_label=live_encoder,
            pacing_label=_dur_labels.get(dur_key, dur_key),
            voice_text=voice_status,
            planned_sec=total_duration,
        )
        + "</div>",
        unsafe_allow_html=True,
    )
