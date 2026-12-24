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
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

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
    if val in {"advance_50", "advance_engines", "hybrid_auto", "radial_universe", "ai_direct_code", "living_diagram", "studio_template", "html25d", "legacy_static"}:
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
    if mk in {"advance_50", "advance_engines"}:
        if use_blender:
            return (
                "⚡ Advance 50 Engines + Blender 5.3 EEVEE",
                "45 JS/WebGL/Shader/Chart/Graph/Physics Engines + Core HTML/CSS/SVG/Lottie + Grid-Free Blender 5.3 (bpy)",
                "Per-Scene Real Engine Execution (Zero Legacy Templates · Zero Overlap)",
            )
        return (
            "⚡ Advance 50 Engines (Playwright Chromium)",
            "45 JS/WebGL/Shader/Chart/Graph/Physics Engines + Core HTML/CSS/SVG/Lottie (No GPU Blender detected)",
            "Per-Scene Real Engine Execution (Zero Legacy Templates · Zero Overlap)",
        )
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


def _engine_source_meta(src: str) -> Tuple[str, str, str, str]:
    """Return (label, bg, fg, border) for an engine's true provenance tag."""
    s = str(src or "").strip().lower()
    if s == "ai":
        return ("🟢 AI-Authored", "rgba(16,185,129,0.16)", "#6ee7b7", "rgba(52,211,153,0.48)")
    if s == "ai_directed_3d":
        return ("🧊 AI-Directed 3D Studio", "rgba(56,189,248,0.18)", "#7dd3fc", "rgba(56,189,248,0.52)")
    if s == "user":
        return ("🔵 User Edited", "rgba(99,102,241,0.18)", "#a5b4fc", "rgba(129,140,248,0.50)")
    return ("🟡 Template Fallback", "rgba(245,158,11,0.16)", "#fcd34d", "rgba(251,191,36,0.45)")


def _scene_active_engine_source(scene: Mapping[str, Any], use_blender_host: bool = False) -> Tuple[str, str, str]:
    """Return (active_engine_key, provenance_tag, fallback_error) for one scene."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    hcd = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), Mapping) else {}
    act = list(hcd.get("active_engines") or vd.get("active_engines") or [])
    use_bl = bool(use_blender_host and (hcd.get("use_blender_3d") or vd.get("use_blender_3d") or scene.get("use_blender_3d") or ("blender_py" in act)))
    ek = "blender_py" if use_bl else (str(act[0]).lower() if act else "glsl")
    src = str(hcd.get(f"engine_source_{ek}") or vd.get(f"engine_source_{ek}") or "local_adapter").strip().lower()
    err = str(hcd.get(f"engine_author_error_{ek}") or vd.get(f"engine_author_error_{ek}") or "").strip()
    return ek, src, err


def _timeline_ai_visual_counts(scenes: Sequence[Mapping[str, Any]], use_blender_host: bool = False) -> Dict[str, int]:
    counts = {"total": 0, "ai": 0, "user": 0, "fallback": 0}
    for sc in (scenes or []):
        if not isinstance(sc, Mapping):
            continue
        counts["total"] += 1
        _, src, _ = _scene_active_engine_source(sc, use_blender_host=use_blender_host)
        if src in {"ai", "ai_directed_3d"}:
            counts["ai"] += 1
        elif src == "user":
            counts["user"] += 1
        else:
            counts["fallback"] += 1
    return counts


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
    _ai_src_raw = str((timeline.get("meta_director") or {}).get("ai_content_status") or "unknown")
    _ai_is_live = _ai_src_raw.startswith(("gemini:", "groq:", "claude:", "openrouter:", "mistral:"))
    _ai_badge_html = (
        f'<div style="background:{"rgba(16,185,129,0.14)" if _ai_is_live else "rgba(245,158,11,0.16)"};'
        f'border:1px solid {"rgba(52,211,153,0.45)" if _ai_is_live else "rgba(251,191,36,0.5)"};'
        f'border-radius:8px;padding:4px 9px;margin-bottom:6px;font-size:11.5px;'
        f'color:{"#6ee7b7" if _ai_is_live else "#fcd34d"}">'
        f'{"✅ Real AI Script & Voiceover: " if _ai_is_live else "⚠️ Fallback Template Used (AI failed): "}<b>{esc(_ai_src_raw)}</b></div>'
    )
    _vc = _timeline_ai_visual_counts(scenes, use_blender_host=bl_active)
    _vc_all_ai = (_vc["total"] > 0 and _vc["fallback"] == 0)
    _vc_badge_html = (
        f'<div style="background:{"rgba(16,185,129,0.12)" if _vc_all_ai else "rgba(245,158,11,0.12)"};'
        f'border:1px solid {"rgba(52,211,153,0.40)" if _vc_all_ai else "rgba(251,191,36,0.42)"};'
        f'border-radius:8px;padding:4px 9px;margin-bottom:6px;font-size:11.5px;color:#e2e8f0">'
        f'Visual Code Provenance: <b style="color:#6ee7b7">🟢 {_vc["ai"]}/{_vc["total"]} AI-Authored</b> · '
        f'<b style="color:#fcd34d">🟡 {_vc["fallback"]}/{_vc["total"]} Template Fallback</b>'
        + (f' · <b style="color:#7dd3fc">🔵 {_vc["user"]} User Edited</b>' if _vc["user"] else '')
        + '</div>'
    )
    return (
        f'<div style="{box}"><div style="{head}">◍ Active Render Blueprint &amp; Selected Assets · manifest v3.0'
        f'<span style="display:inline-flex;gap:4px">{swatches}</span></div>'
        + _ai_badge_html
        + _vc_badge_html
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
    timeline_scenes: Optional[List[Dict[str, Any]]] = None,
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

        _tl_sc_ref = timeline_scenes[idx_0] if (timeline_scenes and idx_0 < len(timeline_scenes) and isinstance(timeline_scenes[idx_0], dict)) else {}
        _tl_hcd = (_tl_sc_ref.get("html_card_data") or {}) if isinstance(_tl_sc_ref, dict) else {}
        _tl_vd = (_tl_sc_ref.get("visual_data") or {}) if isinstance(_tl_sc_ref, dict) else {}
        _tl_active = list(_tl_hcd.get("active_engines") or _tl_vd.get("active_engines") or [])
        _tl_bl_on = bool(_tl_hcd.get("use_blender_3d") or _tl_vd.get("use_blender_3d") or _tl_sc_ref.get("use_blender_3d") or ("blender_py" in _tl_active))
        if _sc_mode in {"advance_50", "advance_engines"} and _tl_sc_ref:
            _sc_bl = bool(use_blender_3d and _tl_bl_on)
        if _sc_bl:
            _card_model_display = f"🧊 Blender 5.3 EEVEE · {_bl_layout}"
            _b_lbl, _b_bg, _b_fg, _b_bdr = _engine_source_meta(str(_tl_hcd.get("engine_source_blender_py") or _tl_vd.get("engine_source_blender_py") or "local_adapter"))
            _card_model_badge = (
                _pill(f"🎥 cam: {_bl_cam}", "rgba(16,185,129,0.16)", "#34d399", "rgba(52,211,153,0.45)")
                + _pill(_b_lbl, _b_bg, _b_fg, _b_bdr)
            )
            _active_layout_txt = _bl_layout
            _active_cam_txt = f"Blender 3D · {_bl_cam}"
        elif _sc_mode in {"advance_50", "advance_engines"} and _tl_active:
            _ek0 = str(_tl_active[0]).lower()
            if _ek0 == "blender_py":
                _ek0 = "three"
            _e_lbl, _e_bg, _e_fg, _e_bdr = _engine_source_meta(str(_tl_hcd.get(f"engine_source_{_ek0}") or _tl_vd.get(f"engine_source_{_ek0}") or "local_adapter"))
            _card_model_display = f"⚡ Advance Engine · {_ek0.upper()}"
            _card_model_badge = (
                _pill("Playwright WebGL/JS", "rgba(56,189,248,0.16)", "#38bdf8", "rgba(56,189,248,0.45)")
                + _pill(_e_lbl, _e_bg, _e_fg, _e_bdr)
            )
            _active_layout_txt = _ek0
            _active_cam_txt = "Real Engine Frame Capture"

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
    if int(out_w or 0) > 0 and int(out_w or 0) < 720:
        fps_value += " ⚠️ Low-Res Draft (select Auto/1080p for sharp text)"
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

    # Explicit Visual Dimension selector (default: 2.5D — ZERO unintended Blender 3D leaks!)
    _VDIM_OPTIONS = {
        "2.5d": "✨ 2.5D Kinetic UI & Glass (Recommended · Zero Blender 3D)",
        "2d": "📐 2D Flat Motion Graphics (Vector / Charts / Code · Zero 3D)",
        "3d": "🧊 3D Hybrid / Blender 5.3 EEVEE (Local Cinema)",
    }
    _active_vdim = st.selectbox(
        "🎨 Visual Dimension",
        list(_VDIM_OPTIONS.keys()),
        index=0,
        format_func=lambda k: _VDIM_OPTIONS[k],
        key="np_visual_dimension",
        help="2D/2.5D मध्ये Blender 3D आणि Three/Babylon 3D पूर्णपणे OFF राहतात — फक्त crisp vector, charts, code IDE, terminals & glass UI बनतात. खरे 3D फक्त '3D Hybrid / Blender' निवडल्यावरच चालू होईल.",
    )
    # Dynamic live Blender 3D connection check (probes blender.exe --version, never hardcoded)
    from core.blender_engine import detect_blender as _np_detect_blender
    _bl_info = _np_detect_blender(force_refresh=bool(st.session_state.pop("_np_recheck_blender", False)))
    _bl_connected = bool(_bl_info.get("available"))
    _bl_c1, _bl_c2 = st.columns([3.2, 1.0])
    with _bl_c1:
        st.markdown(
            '<div style="display:inline-block;font-size:11.5px;font-weight:700;padding:3px 10px;'
            'border-radius:20px;margin:2px 0 4px;'
            f'background:{"#0e3b2e" if (_bl_connected and _active_vdim == "3d") else ("#172554" if _active_vdim != "3d" else "#3a1518")};'
            f'color:{"#34D399" if (_bl_connected and _active_vdim == "3d") else ("#93C5FD" if _active_vdim != "3d" else "#F87171")};'
            f'border:1px solid {"#1f6b52" if (_bl_connected and _active_vdim == "3d") else ("#1d4ed8" if _active_vdim != "3d" else "#7a2b2f")}">'
            f'{"✅ " + _active_vdim.upper() + " Mode · Zero 3D/Blender Active" if _active_vdim != "3d" else ("🧊 Blender: Connected · v" + str(_bl_info.get("version")) if _bl_connected else "🧊 Blender: Not Detected")}</div>',
            unsafe_allow_html=True,
        )
    with _bl_c2:
        if st.button("🔄", key="np_blender_recheck_btn", help="Re-check local Blender executable live"):
            st.session_state["_np_recheck_blender"] = True
            st.rerun()
    if _active_vdim == "3d":
        if _bl_connected:
            st.caption(f"Engine: `{_bl_info.get('engine')}` · `{Path(str(_bl_info.get('path'))).name}`")
        use_blender_3d = st.toggle(
            "🧊 Use Blender 3D Engine (Local)",
            value=_bl_connected,
            disabled=not _bl_connected,
            key="np_use_blender_3d",
            help="When ON & Blender is connected locally, scenes render real 3D EEVEE frames.",
        )
        _BL_MODE_OPTIONS = {
            "heavy": "🔥 Heavy Blender 3D (~75% Scenes — Recommended Local)",
            "full": "🧊 Full 100% Blender Cinema (All Scenes 3D)",
            "balanced": "⚖️ Balanced Mix (~3 Scenes 3D)",
        }
        _bl_mode_sel = st.selectbox(
            "Blender 3D Usage Mode",
            list(_BL_MODE_OPTIONS.keys()),
            index=0,
            format_func=lambda k: _BL_MODE_OPTIONS[k],
            disabled=not (use_blender_3d and _bl_connected),
            key="np_blender_usage_mode",
            help="Heavy (75%): फक्त SQL/Code आणि खरे numeric charts Playwright वर, बाकी सर्व Blender 3D! Full (100%): प्रत्येक scene Blender 5.3 EEVEE मध्येच.",
        )
        if use_blender_3d and _bl_connected:
            _est = {"heavy": "~3–4.5 min", "full": "~4–7 min", "balanced": "~1.5–2.5 min"}.get(_bl_mode_sel, "~3 min")
            st.caption(f"Est. local render: `{_est}` · AI-authored Blender 5.3 EEVEE")
        _active_bl_mode = str(_bl_mode_sel or "heavy") if (use_blender_3d and _bl_connected) else "off"
    else:
        use_blender_3d = False
        _active_bl_mode = "off"
        st.caption(f"Pure {_active_vdim.upper()} active — `blender_py`, `three`, `babylon`, `r3f`, `zdog` hard-blocked.")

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

    with st.expander("🚀 Viral Content Toolkit", expanded=False):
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
    if "np_voice_mode" not in st.session_state:
        st.session_state["np_voice_mode"] = "👨 Male"
    voice_mode = st.selectbox(
        "Voice Mode",
        ["👨 Male", "👩 Female", "🗣️ Dual Pair", "All", AI_STUDIO_SENTINEL],
        key="np_voice_mode",
        help="Defaults to Male so Madhur (Hindi/Hinglish) is immediately visible & ready. Switch freely anytime.",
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
        _cur_ev = st.session_state.get("np_edge_voice")
        if _cur_ev not in pool:
            _cur_ev_id = _cur_ev[0] if isinstance(_cur_ev, (tuple, list)) and _cur_ev else str(_cur_ev or "")
            _matched_ev = next((x for x in pool if x[0] == _cur_ev_id), None)
            st.session_state["np_edge_voice"] = _matched_ev if _matched_ev is not None else pool[0]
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


    with st.expander("⚙️ Advanced Studio Options (Captions · BGM · Theme · Repos)", expanded=False):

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
        has_ai_keys = bool(
            runtime_gemini or runtime_groq or runtime_claude or runtime_claude_1 or runtime_openrouter or runtime_mistral
        )
        auto_gen_clay = st.toggle(
            "✨ Legacy: Auto-Generate Static 3D PNG Sprite",
            value=False,
            disabled=(_active_vdim != "3d"),
            help="OFF by default (zero static raster images inside videos!). Only active in 3D mode if manually turned ON.",
            key="np_auto_gen_clay",
        )
        if _active_vdim != "3d":
            auto_gen_clay = False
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


    generate_clicked = st.button("⚡ Generate AI Video Blueprint", type="primary", use_container_width=True)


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
    with st.expander(f"📁 Assets Tree ({manifest.get('total_indexed', len(manifest.get('assets', [])))} assets)", expanded=False):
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
    if recorded in {"advance_50", "advance_engines", "hybrid_auto", "html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "ai_cinema", "legacy_static"}:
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
    tl_vdim = str(tl.get("visual_dimension") or (tl.get("meta_director") or {}).get("visual_dimension") or "").strip().lower()
    if tl_vdim and tl_vdim != str(_active_vdim or "2.5d").strip().lower():
        return "visual_dimension_changed"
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


def _persist_render_job(job_id: str, job: Dict[str, Any], *, force: bool = False) -> None:
    """Persist render job status safely on Windows without ever crashing the worker.

    Streamlit's 2s fragment poller reads ``<job_id>.json`` concurrently, which can
    cause transient ``PermissionError: [WinError 5]`` on ``Path.replace``. Debounce
    non-terminal writes, use a unique temp filename, retry briefly, and swallow
    lock errors since ``_ASYNC_RENDER_JOBS`` in memory is authoritative.
    """
    status = str(job.get("status") or "")
    now = time.time()
    if not force and status == "running":
        last_w = float(job.get("_last_disk_write") or 0.0)
        if (now - last_w) < 0.75:
            return
    job["_last_disk_write"] = now
    job_dir = OUTPUT_DIR / ".render_jobs"
    target = job_dir / f"{job_id}.json"
    temp = job_dir / f"{job_id}.{threading.get_ident()}.{int(now * 1000)}.tmp"
    try:
        job_dir.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({k: v for k, v in job.items() if k != "_last_disk_write"}, ensure_ascii=False, default=str)
        temp.write_text(payload, encoding="utf-8")
        for attempt in range(4):
            try:
                temp.replace(target)
                return
            except OSError:
                time.sleep(0.03 * (attempt + 1))
        # Final fallback: write in place rather than crashing the render thread.
        target.write_text(payload, encoding="utf-8")
    except OSError:
        pass
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


def _find_running_render_job_id() -> Optional[str]:
    """Single-flight check: return existing live running job ID if one is active."""
    alive_names = {t.name for t in threading.enumerate() if t.is_alive()}
    with _ASYNC_RENDER_LOCK:
        for jid, info in _ASYNC_RENDER_JOBS.items():
            if str((info or {}).get("status") or "") in {"running", "stopping"} and f"nanopro-render-{jid}" in alive_names:
                return str(jid)
    return None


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
    use_blender_value: bool = False,
    blender_mode_value: str = "heavy",
) -> str:
    """Start one render without blocking the Streamlit script.

    Enforces single-flight execution so double clicks or multi-tab refreshes
    NEVER spawn 2 concurrent MP4 renders. Never touches ``st.session_state``
    inside the background thread.
    """
    existing_jid = _find_running_render_job_id()
    if existing_jid:
        return existing_jid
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
        _persist_render_job(job_id, _ASYNC_RENDER_JOBS[job_id], force=True)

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
                        "auto_generate_3d": bool(auto_gen_clay and _active_vdim == "3d"),
                        "visual_emphasis": visual_emphasis,
                        "public_hero_cards": bool(public_sources),
                        "repository_source": repository_value,
                        "html25d_mode": "html25d",
                        "html25d_engine_mode": "all",
                        "visual_dimension": _active_vdim,
                        "use_blender_3d": bool(use_blender_value and _active_vdim == "3d"),
                        "blender_mode": str(blender_mode_value if (use_blender_value and _active_vdim == "3d") else "off"),
                    },
                    variation_run=None if auto_vary else 0,
                    speech_rate_pct=int(voice_rate_value or 0),
                )
            # Keep Preview and Final MP4 100% identical: stamp advance_50 + live dimension/Blender toggle onto timeline.
            _bl_toggle_on = bool(use_blender_value and _active_vdim == "3d")
            _bl_mode_val = str(blender_mode_value if _bl_toggle_on else "off")
            timeline.setdefault("meta_director", {})["studio_renderer_mode"] = "advance_50"
            timeline.setdefault("meta_director", {})["visual_dimension"] = _active_vdim
            timeline.setdefault("meta_director", {})["use_blender_3d"] = _bl_toggle_on
            timeline.setdefault("meta_director", {})["blender_mode"] = _bl_mode_val
            timeline["studio_renderer_mode"] = "advance_50"
            timeline["visual_dimension"] = _active_vdim
            timeline["use_blender_3d"] = _bl_toggle_on
            timeline["blender_mode"] = _bl_mode_val
            timeline["enable_raster_zoom"] = False
            for _rsc in timeline.get("scenes") or []:
                if isinstance(_rsc, dict):
                    _rsc["studio_renderer_mode"] = "advance_50"
                    _rsc.setdefault("visual_data", {})["studio_renderer_mode"] = "advance_50"
                    _rsc["host_blender_enabled"] = _bl_toggle_on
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
                _persist_render_job(job_id, job, force=True)
        except RenderCancelled:
            with _ASYNC_RENDER_LOCK:
                job = _ASYNC_RENDER_JOBS.get(job_id)
                if job:
                    job.update(status="cancelled", stage="cancelled", message="Render stopped by user.", error="")
                    job["last_update_at"] = time.time()
                    job["logs"].append(f"[{time.strftime('%H:%M:%S')}] stopped: Render stopped cleanly by user.")
                    _persist_render_job(job_id, job, force=True)
        except Exception as exc:  # noqa: BLE001
            with _ASYNC_RENDER_LOCK:
                job = _ASYNC_RENDER_JOBS.get(job_id)
                if job:
                    if cancel_ev.is_set():
                        job.update(status="cancelled", stage="cancelled", message="Render stopped by user.", error="")
                    else:
                        job.update(status="error", stage="error", error=f"{type(exc).__name__}: {exc}", message="Render failed")
                    job["last_update_at"] = time.time()
                    _persist_render_job(job_id, job, force=True)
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
_selected_vm = "advance_50"
_use_hybrid_auto = False
_use_radial_universe = False
_use_ai_direct_code = False
_use_living_diagram = False
_use_studio_templates = False
_use_ai_cinema = False
_html25d_requested = True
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
_html25d_note = ""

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
                    "auto_generate_3d": bool(auto_gen_clay and _active_vdim == "3d"),
                    "visual_emphasis": visual_emphasis,
                    "public_hero_cards": bool(public_hero_cards),
                    "repository_source": repository_source,
                    "repository_sources": repository_sources,
                    "html25d_mode": "html25d",
                    "html25d_engine_mode": "all",
                    "visual_dimension": _active_vdim,
                    "use_blender_3d": bool(use_blender_3d and _bl_connected and _active_vdim == "3d"),
                    "blender_mode": _active_bl_mode,
                },
                variation_run=None if (auto_vary_cards or reroll_requested or html25d_pending) else 0,
                speech_rate_pct=int(voice_rate_pct or 0),
            )
            _target_mode = "advance_50"
            _eff_bl_flag = bool(use_blender_3d and _bl_connected and _active_vdim == "3d")
            tl.setdefault("meta_director", {})["studio_renderer_mode"] = _target_mode
            tl.setdefault("meta_director", {})["visual_dimension"] = _active_vdim
            tl.setdefault("meta_director", {})["use_blender_3d"] = _eff_bl_flag
            tl.setdefault("meta_director", {})["blender_mode"] = _active_bl_mode
            tl["studio_renderer_mode"] = _target_mode
            tl["visual_dimension"] = _active_vdim
            tl["use_blender_3d"] = _eff_bl_flag
            tl["blender_mode"] = _active_bl_mode
            tl["enable_raster_zoom"] = False
            if not _eff_bl_flag:
                from core.html25d_engines import scrub_3d_from_scenes as _gen_scrub_3d
                _gen_scrub_3d(tl.get("scenes") or [])
            for _tsc in tl.get("scenes") or []:
                _tsc["studio_renderer_mode"] = _target_mode
                _tsc.setdefault("visual_data", {})["studio_renderer_mode"] = _target_mode
                _tsc["host_blender_enabled"] = _eff_bl_flag
                _tsc["topic"] = topic.strip()
            # Fresh blueprint -> wipe ALL stale preview images & per-scene preview caches!
            from core.director_cut_sync import purge_scene_preview_files as _bp_purge_pv
            _bp_purge_pv(OUTPUT_DIR / "single_previews")
            for _pvk in ("np_dir_pv_path", "np_dir_pv_lbl", "np_dir_pv_map", "np_single_pv_path", "np_single_pv_lbl", "np_single_pv_map", "np_all_pv_sheet"):
                st.session_state.pop(_pvk, None)
            tl["storyboard"] = scene_storyboard(tl)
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
        + f'<span class="np-chip" style="background:rgba(56,189,248,0.15);border-color:rgba(56,189,248,0.4);color:#38bdf8">{_active_vdim.upper()} · Advance Engines{" + Blender 5.3" if (use_blender_3d and _bl_connected and _active_vdim == "3d") else " (Zero 3D)"}</span>' 
        + f'<span class="np-chip ok"><i></i>FFmpeg Render Ready</span>'
        f'<span class="np-chip">Manifest: {manifest.get("total_indexed", len(manifest.get("assets", [])))} Assets</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    tab_story, tab_voice, tab_director, tab_prompts, tab_engines, tab_viral, tab_monitor, tab_json, tab_assets, tab_queue = st.tabs(
        ["▤ AI Storyboard", "🎙️ Voice & Karaoke Script", "🎬 Director Cut / Visual Script", "🔍 AI Prompt Inspector", "⚡ Engines & Code (50)", "🚀 Viral Toolkit", "◉ Monitor", "{ } JSON Editor", "◍ Asset Mapper", "≡ Render Queue"]
    )

    with tab_story:
        if rows and st.button("🎲 Re-Roll Different Cards & Visual Mix (Same Topic)", key="np_reroll_cards_btn"):
            st.session_state["np_reroll_requested"] = True
            st.rerun()

        # Automatic AI Direct Director (zero manual 45-engine tabs or starter code dumps)
        _ctr_vm_sel = "advance_50"
        if not timeline:
            _w_lbl, _w_desc, _w_cam = _renderer_mode_meta(_ctr_vm_sel, use_blender=bool(use_blender_3d and _bl_connected))
            st.markdown(
                f"""<div style="padding:26px 26px;border-radius:18px;border:1px solid rgba(56,189,248,0.28);
                background:linear-gradient(145deg,rgba(15,23,42,0.92),rgba(8,12,24,0.96));margin:8px 0 14px;">
                <div style="font-size:20px;font-weight:800;color:#eaf2ff;margin-bottom:6px;">
                🎬 Welcome to NanoPro Studio</div>
                <div style="font-size:12px;color:#7dd3fc;margin-bottom:10px;">
                <b>{esc(_w_lbl)}</b> · {esc(_w_desc)} · 🎥 {esc(_w_cam)}</div>
                <div style="font-size:13.5px;color:#9fb2cc;line-height:1.6;">
                1️⃣ डाव्या बाजूला <b>Topic / Scenario</b> टाका.<br/>
                2️⃣ खालील <b>⚡ Generate AI Video Blueprint</b> क्लिक करा — AI स्वतः प्रत्येक scene साठी best visual निवडेल.<br/>
                3️⃣ Storyboard पाहून <b>RENDER FINAL 9:16 REEL (.MP4)</b> क्लिक करा.
                </div></div>""",
                unsafe_allow_html=True,
            )
            _hc1, _hc2 = st.columns([2.2, 1.0])
            with _hc1:
                if st.button("⚡ Generate AI Video Blueprint", type="primary", use_container_width=True, key="np_gen_ai_bp_home"):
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
        else:
            _act_lbl, _act_desc, _act_cam = _renderer_mode_meta(_ctr_vm_sel, use_blender=bool(use_blender_3d and _bl_connected))
            st.caption(f"🟢 Active AI Engine: **{_act_lbl}** — {_act_desc} · 🎥 {_act_cam}")


        _active_bl_flag = bool(use_blender_3d and _bl_connected)
        st.markdown(selected_assets_html(timeline, active_mode=_ctr_vm_sel, use_blender_3d=_active_bl_flag), unsafe_allow_html=True)
        st.markdown(storyboard_html(rows, active_mode=_ctr_vm_sel, use_blender_3d=_active_bl_flag, topic=str(topic or ""), timeline_scenes=list((timeline or {}).get("scenes") or []) if isinstance(timeline, dict) else None), unsafe_allow_html=True)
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
                            _pv_vd = dict(_pv_sc.get("visual_data") or {})
                            _pv_hcd = dict(_pv_sc.get("html_card_data") or {})
                            _pv_active = list(_pv_hcd.get("active_engines") or _pv_vd.get("active_engines") or [])
                            _pv_bl = bool(_active_bl_flag and _active_vdim == "3d" and (_pv_hcd.get("use_blender_3d") or _pv_vd.get("use_blender_3d") or _pv_sc.get("use_blender_3d") or ("blender_py" in _pv_active)))
                            _pv_sc["studio_renderer_mode"] = "advance_50"
                            _pv_sc["host_blender_enabled"] = bool(_active_bl_flag and _active_vdim == "3d")
                            _pv_vd["studio_renderer_mode"] = "advance_50"
                            _pv_sc["visual_data"] = _pv_vd
                            _pv_sc["html_card_data"] = _pv_hcd
                            _pv_scale = max(0.65, min(1.0, float(out_w) / 1080.0))
                            _pv_rev = int(_pv_sc.get("director_cut_rev") or 0)
                            _pv_ts = int(time.time() * 1000)
                            from core.director_cut_sync import purge_scene_preview_files as _st_purge_pv, scene_preview_signature as _st_pv_sig
                            _st_purge_pv(OUTPUT_DIR / "single_previews", scene_idx=_pv_idx)
                            _pv_map = dict(st.session_state.get("np_single_pv_map") or {})
                            if _pv_bl and _bl_connected:
                                from core.blender_engine import generate_local_blender_script, render_blender_preview_frame, _validate_blender_script
                                _bl_script = str(_pv_hcd.get("blender_py") or _pv_vd.get("blender_py") or "").strip()
                                if not _validate_blender_script(_bl_script):
                                    _bl_script = generate_local_blender_script(_pv_sc, topic=_pv_sc["topic"], idx=_pv_idx)
                                _bw = min(720, int(out_w))
                                _bh = min(1280, int(out_h))
                                _pv_res = render_blender_preview_frame(_bl_script, width=_bw, height=_bh, progress_p=0.50, samples=8)
                                if not _pv_res.get("ok"):
                                    raise RuntimeError(_pv_res.get("error") or "Blender preview failed")
                                _pv_dst = OUTPUT_DIR / "single_previews" / f"scene_{_pv_idx + 1:02d}_r{_pv_rev}_{_pv_ts}_blender.jpg"
                                _pv_dst.parent.mkdir(parents=True, exist_ok=True)
                                import shutil as _sh_pv
                                _sh_pv.copy2(str(_pv_res["path"]), str(_pv_dst))
                                _pv_map[str(_pv_idx)] = {"path": str(_pv_dst), "sig": _st_pv_sig(_pv_sc, _active_vdim), "lbl": f"Scene {_pv_idx + 1} · r{_pv_rev} · Blender 5.3 EEVEE ({_bw}x{_bh})"}
                            else:
                                from core.web_generative_engine import render_web_generative_frames
                                _pv_dst = OUTPUT_DIR / "single_previews" / f"scene_{_pv_idx + 1:02d}_r{_pv_rev}_{_pv_ts}_adv.jpg"
                                _pv_dst.parent.mkdir(parents=True, exist_ok=True)
                                _pv_frames = render_web_generative_frames(
                                    _pv_sc, _pv_idx + 1, len(_pv_scenes), "9:16",
                                    watermark="@MangeshDataAI", fps=1, res_scale=_pv_scale,
                                    frame_ext="jpg", out_dir_override=_pv_dst.parent,
                                    out_filename_override=_pv_dst.name,
                                )
                                if not _pv_frames:
                                    raise RuntimeError("Playwright Advance Engine preview returned no frame")
                                _pv_map[str(_pv_idx)] = {"path": str(_pv_frames[0]), "sig": _st_pv_sig(_pv_sc, _active_vdim), "lbl": f"Scene {_pv_idx + 1} · r{_pv_rev} · {_active_vdim.upper()} · {', '.join(_pv_active) or 'advance_50'} ({int(round(1080*_pv_scale))}x{int(round(1920*_pv_scale))})"}
                            st.session_state["np_single_pv_map"] = _pv_map
                        except Exception as _pv_exc:
                            st.error(f"Preview failed: {_pv_exc}")
                _pv_entry = (st.session_state.get("np_single_pv_map") or {}).get(str(_pv_idx)) or {}
                _pv_saved = str(_pv_entry.get("path") or "")
                if _pv_saved and Path(_pv_saved).exists():
                    from core.director_cut_sync import scene_preview_signature as _st_pv_sig2
                    _cur_s_sig = _st_pv_sig2(_pv_scenes[_pv_idx], _active_vdim)
                    if _pv_entry.get("sig") == _cur_s_sig:
                        st.caption(f"✅ Up to date · {_pv_entry.get('lbl', '')}")
                    else:
                        st.warning(f"⚠️ Stale preview — Scene {_pv_idx + 1} edited after capture. Click **📸 Preview Frame** to refresh.")
                    st.image(Path(_pv_saved).read_bytes(), caption=str(_pv_entry.get("lbl") or ""), width=300)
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

    with tab_voice:
        st.markdown("### 🎙️ Complete Voice & Karaoke Script (Scene-by-Scene)")
        st.caption("संपूर्ण व्हिडिओचा scene-by-scene voiceover आणि karaoke script एकाच text box मध्ये वाचा किंवा थेट edit करा.")
        _v_scenes = (timeline or {}).get("scenes") if isinstance(timeline, dict) else None
        if not isinstance(_v_scenes, list) or not _v_scenes:
            st.info("आधी डाव्या बाजूला Topic टाकून **⚡ Generate AI Video Blueprint** क्लिक करा.")
        else:
            _v_ai_src = str(((timeline or {}).get("meta_director") or {}).get("ai_content_status") or "unknown")
            _v_is_ai = _v_ai_src.startswith(("gemini:", "groq:", "claude:", "openrouter:", "mistral:"))
            _v_total_words = sum(len(str(s.get("narration") or "").split()) for s in _v_scenes)
            _v_total_dur = sum(float(s.get("duration") or 0.0) for s in _v_scenes)
            _vm1, _vm2, _vm3, _vm4 = st.columns(4)
            _vm1.metric("Scenes", len(_v_scenes))
            _vm2.metric("Total Words", _v_total_words)
            _vm3.metric("Total Duration", f"{_v_total_dur:.1f}s")
            _vm4.metric("Script Source", "REAL AI ✅" if _v_is_ai else "Fallback ⚠️")

            _v_lines: List[str] = []
            for _vi, _vsc in enumerate(_v_scenes):
                _vvd = _vsc.get("visual_data") or {}
                _vst = float(_vsc.get("start_time") or 0.0)
                _vdur = float(_vsc.get("duration") or 0.0)
                _ven = float(_vsc.get("end_time") or (_vst + _vdur))
                _vrole = str(_vsc.get("role") or "content").upper()
                _vt = str(_vvd.get("title") or _vsc.get("title") or f"Scene {_vi + 1}").strip()
                _vn = " ".join(str(_vsc.get("narration") or "").split())
                _v_lines.append(f"[S{_vi + 1} | {_vst:.2f}-{_ven:.2f}s | {_vrole} | {_vt}]\n{_vn}")
            _voice_full_txt = "\n\n".join(_v_lines)

            _v_sig = f"{len(_v_scenes)}_{hashlib.sha1(_voice_full_txt.encode('utf-8')).hexdigest()[:10]}"
            _edited_voice_txt = st.text_area(
                "Complete Scene-by-Scene Voiceover & Karaoke Script (Editable)",
                value=_voice_full_txt,
                height=420,
                key=f"np_voice_full_ta_{_v_sig}",
                help="प्रत्येक scene चा [S1 | ...] header तसाच ठेवून खालील voiceover ओळ edit करा आणि 'Apply Voice Script' क्लिक करा.",
            )
            if st.button("💾 Apply Voice Script to Timeline", type="primary", use_container_width=True, key="np_apply_voice_script_btn"):
                _parsed_updates = 0
                _blocks = re.split(r"(?=\[S\d+\s*\|)", str(_edited_voice_txt or "").strip())
                for _blk in _blocks:
                    _m = re.match(r"^\[S(\d+)\s*\|[^\]]*\]\s*\n(.+)$", _blk.strip(), flags=re.DOTALL)
                    if not _m:
                        continue
                    _idx_u = int(_m.group(1)) - 1
                    _new_n = " ".join(_m.group(2).split())
                    if 0 <= _idx_u < len(_v_scenes) and _new_n:
                        _v_scenes[_idx_u]["narration"] = _new_n
                        _v_scenes[_idx_u]["narration_hinglish"] = _new_n
                        _parsed_updates += 1
                if _parsed_updates:
                    timeline["scenes"] = _v_scenes
                    st.session_state.timeline = _rebalance_timeline_rows(timeline)
                    st.session_state["_user_edited_timeline"] = True
                    save_studio_checkpoint(topic.strip(), st.session_state.timeline, st.session_state.get("result"), st.session_state.logs)
                    st.toast(f"Updated voiceover for {_parsed_updates} scenes!", icon="🎙️")
                    st.rerun()
                else:
                    st.warning("कोणताही वैध `[S1 | ...]` scene block सापडला नाही — header तसाच ठेवा.")

            with st.expander("🗣️ AI Pronunciation Fixer (Pre-TTS Devanagari for Madhur/Prabhat)", expanded=False):
                _pmap = ((_v_scenes[0].get("visual_data") or {}).get("ai_pronunciation_map") or {}) if _v_scenes else {}
                if _pmap:
                    st.dataframe([{"Tech Term": k, "Spoken Devanagari": v} for k, v in _pmap.items()], use_container_width=True, hide_index=True)
                else:
                    st.caption("या blueprint मध्ये अजून topic-specific AI pronunciation dictionary नाही — नवीन blueprint जनरेट करा किंवा Render वेळी आपोआप तयार होईल.")

            with st.expander("🔤 Scene-wise Karaoke Word Sync Preview", expanded=True):
                for _vi, _vsc in enumerate(_v_scenes):
                    _vt = str((_vsc.get("visual_data") or {}).get("title") or _vsc.get("title") or f"Scene {_vi + 1}")
                    _words = str(_vsc.get("narration") or "").split()
                    _chips = " ".join(
                        f'<span style="display:inline-block;padding:2px 7px;margin:2px 2px;border-radius:6px;'
                        f'background:{"rgba(56,189,248,0.22)" if _wi % 4 == 0 else "rgba(30,41,59,0.85)"};'
                        f'border:1px solid {"rgba(56,189,248,0.55)" if _wi % 4 == 0 else "rgba(148,163,184,0.25)"};'
                        f'color:#f1f5f9;font-size:12px;">{esc(_w)}</span>'
                        for _wi, _w in enumerate(_words)
                    )
                    st.markdown(
                        f'<div style="padding:8px 10px;border-radius:10px;background:rgba(15,23,42,0.7);'
                        f'border:1px solid rgba(148,163,184,0.18);margin-bottom:6px;">'
                        f'<div style="font-size:11px;color:#7dd3fc;font-weight:700;margin-bottom:4px;">S{_vi + 1} · {esc(_vt)} ({len(_words)} words)</div>'
                        f'{_chips}</div>',
                        unsafe_allow_html=True,
                    )

    with tab_director:
        st.markdown("### 🎬 Director Cut / Visual Script (Complete Motion Blueprint)")
        st.markdown(
            """<div style="padding:10px 14px;border-radius:10px;background:rgba(14,23,42,0.85);
            border:1px solid rgba(56,189,248,0.28);font-size:12px;color:#cbd5e1;line-height:1.55;margin-bottom:10px;">
            <b style="color:#7dd3fc;">1. मुख्य प्रकार:</b> Motion Graphics · Animated Flowchart / Node Diagram Video · Kinetic UI / Explainer Animation<br/>
            <b style="color:#7dd3fc;">2. घटक:</b> Shape Reveal / Text Animation / Lower-Third · Connector Line Animation / Path Trim / Node Link · Pop-up / Callout / Tooltip · Scene-by-Scene Animated Diagram / Storyboard Motion
            </div>""",
            unsafe_allow_html=True,
        )
        _d_scenes = (timeline or {}).get("scenes") if isinstance(timeline, dict) else None
        if not isinstance(_d_scenes, list) or not _d_scenes:
            st.info("आधी डाव्या बाजूला Topic टाकून **⚡ Generate AI Video Blueprint** क्लिक करा.")
        else:
            from core.blender_engine import choose_blender_camera_move as _dc_cam, choose_blender_layout as _dc_lay
            from core.html25d_engines import (
                _scene_ctx as _dc_sctx,
                apply_auto_mix_routing as _dc_reroute,
                author_active_engines_for_timeline as _dc_author_active,
                author_scene_engines_batch as _dc_author_scene,
                scrub_3d_from_scenes as _dc_scrub_3d,
            )
            from core.director_cut_sync import (
                apply_director_cut_edits as _dc_apply_edits,
                purge_scene_preview_files as _dc_purge_pv,
                scene_preview_signature as _dc_pv_sig,
            )
            from core.new_nanopro_flow import _llm_complete_raw_json as _dc_llm
            _d_bl_host = bool(use_blender_3d and _bl_connected and _active_vdim == "3d")
            # Auto-scrub stale Blender/3D flags whenever user switches left panel to 2D/2.5D!
            if not _d_bl_host and any(bool(_xs.get("use_blender_3d") or (_xs.get("visual_data") or {}).get("use_blender_3d")) for _xs in _d_scenes):
                _dc_scrub_3d(_d_scenes)
                timeline["use_blender_3d"] = False
                timeline["visual_dimension"] = _active_vdim
                st.session_state.timeline = timeline
            _d_hook_data = ((_d_scenes[0].get("visual_data") or {}).get("ai_hook_scorer") or {}) if _d_scenes else {}
            if isinstance(_d_hook_data, dict) and (_d_hook_data.get("options") or []):
                with st.expander("🎣 AI Hook Scorer (Top 3 Viral 3s Openers — Retention Ranked)", expanded=False):
                    for _hi, _ho in enumerate(_d_hook_data.get("options") or [], start=1):
                        _hsc = float(_ho.get("retention_score") or 0)
                        _is_w = (_hi == 1)
                        st.markdown(
                            f'<div style="padding:7px 11px;border-radius:9px;margin-bottom:6px;'
                            f'background:{"rgba(16,185,129,0.14)" if _is_w else "rgba(15,23,42,0.7)"};'
                            f'border:1px solid {"rgba(52,211,153,0.48)" if _is_w else "rgba(148,163,184,0.22)"};font-size:12px;">'
                            f'<b>{"🏆 WINNER · " if _is_w else ""}{esc(str(_ho.get("angle") or "Hook"))} · Score {_hsc:.1f}/10</b> '
                            f'<span style="color:#7dd3fc">· Cover: {esc(str(_ho.get("cover_headline") or ""))}</span><br/>'
                            f'<span style="color:#f8fafc">{esc(str(_ho.get("text") or ""))}</span><br/>'
                            f'<span style="color:#94a3b8;font-size:11px">{esc(str(_ho.get("reason") or ""))}</span></div>',
                            unsafe_allow_html=True,
                        )
            _d_bl_cnt = sum(1 for _xs in _d_scenes if _scene_active_engine_source(_xs, use_blender_host=_d_bl_host)[0] == "blender_py")
            _d_vc = _timeline_ai_visual_counts(_d_scenes, use_blender_host=_d_bl_host)
            _d_all_ai = (_d_vc["total"] > 0 and _d_vc["fallback"] == 0)
            st.markdown(
                f'<div style="padding:8px 12px;border-radius:10px;margin-bottom:8px;'
                f'background:{"rgba(16,185,129,0.12)" if _d_all_ai else "rgba(245,158,11,0.12)"};'
                f'border:1px solid {"rgba(52,211,153,0.45)" if _d_all_ai else "rgba(251,191,36,0.45)"};'
                f'font-size:12.5px;color:#e2e8f0;">'
                f'<b>Active Visual Code Status:</b> &nbsp;'
                f'<span style="color:#7dd3fc;font-weight:700">🧊 {_d_bl_cnt}/{_d_vc["total"]} Blender 3D</span> · '
                f'<span style="color:#6ee7b7;font-weight:700">🟢 {_d_vc["ai"]}/{_d_vc["total"]} AI-Authored</span> · '
                f'<span style="color:#fcd34d;font-weight:700">🟡 {_d_vc["fallback"]}/{_d_vc["total"]} Template Fallback</span>'
                + (f' · <span style="color:#7dd3fc;font-weight:700">🔵 {_d_vc["user"]} User Edited</span>' if _d_vc["user"] else '')
                + (' &nbsp;· <b style="color:#34d399">ZERO TEMPLATE ✓</b>' if _d_all_ai else '')
                + '</div>',
                unsafe_allow_html=True,
            )
            _dc_btn1, _dc_btn2, _dc_btn3 = st.columns([1.2, 1.2, 1.0])
            with _dc_btn1:
                if st.button("🎲 Fresh Visual Mix (AI Rewrite)", key="np_dir_fresh_mix_btn", use_container_width=True):
                    _next_seed = int(st.session_state.get("_np_mix_seed") or 0) + 1
                    st.session_state["_np_mix_seed"] = _next_seed
                    _dc_topic = str(topic or timeline.get("topic") or "")
                    _dc_reroute(
                        _d_scenes, _dc_topic,
                        blender_available=_d_bl_host, blender_mode=_active_bl_mode,
                        max_blender_scenes=3, variation_seed=_next_seed,
                        visual_dimension=_active_vdim,
                    )
                    try:
                        from core.ai_creator_suite import (
                            apply_emotional_mood_palette as _dc_mood,
                            assign_motion_choreography as _dc_curve,
                            assign_visual_topology_and_fx as _dc_topo,
                        )
                        _dc_mood(_d_scenes, _dc_topic)
                        _dc_curve(_d_scenes)
                        _dc_topo(_d_scenes, _dc_topic, variation_seed=_next_seed)
                    except Exception:
                        pass
                    with st.spinner(f"Route-First ({_active_vdim.upper()} / {_active_bl_mode}): AI writing fresh custom visuals..."):
                        _dc_sum = _dc_author_active(
                            _d_scenes, _dc_topic, llm_complete_fn=_dc_llm,
                            notes=str(st.session_state.get(_notes_key()) or ""),
                            settings_ctx={"variation_seed": _next_seed, "blender_mode": _active_bl_mode, "visual_dimension": _active_vdim},
                            blender_available=_d_bl_host, blender_mode=_active_bl_mode, overwrite_ai=True,
                        )
                    _dc_purge_pv(OUTPUT_DIR / "single_previews")
                    for _pvk in ("np_dir_pv_path", "np_dir_pv_lbl", "np_dir_pv_map", "np_single_pv_map", "np_single_pv_path"):
                        st.session_state.pop(_pvk, None)
                    for _si_r, _sc_r in enumerate(_d_scenes):
                        _sc_r["director_cut_rev"] = int(_sc_r.get("director_cut_rev") or 0) + 1
                    timeline["scenes"] = _d_scenes
                    timeline["visual_dimension"] = _active_vdim
                    timeline["blender_mode"] = _active_bl_mode
                    timeline["use_blender_3d"] = _d_bl_host
                    st.session_state.timeline = timeline
                    st.session_state.result = None
                    save_studio_checkpoint(topic.strip(), timeline, None, st.session_state.logs)
                    st.toast(f"Fresh Mix #{_next_seed} ({_active_vdim.upper()}): {_dc_sum['ai_count']}/{_dc_sum['total']} AI-Authored!", icon="🎲")
                    st.rerun()
            with _dc_btn2:
                if st.button("✨ Re-Author Active Engines", key="np_dir_reauthor_ai_btn", use_container_width=True, type="primary"):
                    _dc_topic = str(topic or timeline.get("topic") or "")
                    _prog_bar = st.progress(0.0, text="AI writing bespoke scene code...")
                    def _on_dc_prog(cur: int, tot: int, msg: str) -> None:
                        _prog_bar.progress(min(1.0, cur / max(1, tot)), text=msg)
                    _dc_sum = _dc_author_active(
                        _d_scenes, _dc_topic, llm_complete_fn=_dc_llm,
                        notes=str(st.session_state.get(_notes_key()) or ""),
                        settings_ctx={"blender_mode": _active_bl_mode, "visual_dimension": _active_vdim},
                        blender_available=_d_bl_host, blender_mode=_active_bl_mode, overwrite_ai=True,
                        progress_cb=_on_dc_prog,
                    )
                    _prog_bar.empty()
                    _dc_purge_pv(OUTPUT_DIR / "single_previews")
                    for _pvk in ("np_dir_pv_path", "np_dir_pv_lbl", "np_dir_pv_map", "np_single_pv_map", "np_single_pv_path"):
                        st.session_state.pop(_pvk, None)
                    for _sc_r in _d_scenes:
                        _sc_r["director_cut_rev"] = int(_sc_r.get("director_cut_rev") or 0) + 1
                    timeline["scenes"] = _d_scenes
                    timeline["visual_dimension"] = _active_vdim
                    st.session_state.timeline = timeline
                    st.session_state.result = None
                    save_studio_checkpoint(topic.strip(), timeline, None, st.session_state.logs)
                    st.toast(f"Re-Authored: {_dc_sum['ai_count']}/{_dc_sum['total']} AI-Authored, {_dc_sum['fallback_count']} Template Fallback", icon="✨")
                    st.rerun()
            with _dc_btn3:
                if st.button("🧹 Clear Cache & 3D", key="np_dir_clear_cache_btn", use_container_width=True, help="Delete ALL cached preview frames, clear old editor keys, and purge stale Blender/3D state if not in 3D mode."):
                    _rm_cnt = _dc_purge_pv(OUTPUT_DIR / "single_previews")
                    _sc_cnt = _dc_scrub_3d(_d_scenes) if _active_vdim != "3d" else 0
                    for _k_del in [k for k in list(st.session_state.keys()) if k.startswith(("np_dir_pv", "np_single_pv", "np_adv_code_", "np_html25d_"))]:
                        st.session_state.pop(_k_del, None)
                    st.session_state.result = None
                    timeline["scenes"] = _d_scenes
                    timeline["visual_dimension"] = _active_vdim
                    timeline["use_blender_3d"] = _d_bl_host
                    st.session_state.timeline = timeline
                    save_studio_checkpoint(topic.strip(), timeline, None, st.session_state.logs)
                    st.toast(f"Cleared {_rm_cnt} preview file(s) & scrubbed {_sc_cnt} stale 3D scene(s)!", icon="🧹")
                    st.rerun()

            _d_blocks: List[str] = []
            for _di, _dsc in enumerate(_d_scenes):
                _dvd = _dsc.get("visual_data") or {}
                _dhcd = _dsc.get("html_card_data") or {}
                _dctx = _dc_sctx(_dsc, str(topic or timeline.get("topic") or ""), _di)
                _dt = str(_dvd.get("title") or _dsc.get("title") or f"Scene {_di + 1}").strip()
                _dsub = str(_dvd.get("subtitle") or _dctx.get("subtitle") or "").strip()
                _drole = str(_dsc.get("role") or "content").upper()
                _dst = float(_dsc.get("start_time") or 0.0)
                _ddur = float(_dsc.get("duration") or 0.0)
                _den = float(_dsc.get("end_time") or (_dst + _ddur))
                _dsfx = str(_dsc.get("sfx_cue") or "pop_snap")
                _dact = list(_dhcd.get("active_engines") or _dvd.get("active_engines") or [])
                _dbl = bool(_d_bl_host and (_dhcd.get("use_blender_3d") or _dvd.get("use_blender_3d") or _dsc.get("use_blender_3d") or ("blender_py" in _dact)))
                _dek = "blender_py" if _dbl else (str(_dact[0]).lower() if _dact else "glsl")
                _dnodes = []
                for _nb in (_dvd.get("blocks") or [])[:4]:
                    _nl = str((_nb.get("label") if isinstance(_nb, dict) else _nb) or "").strip()
                    if _nl:
                        _dnodes.append(_nl)
                if not _dnodes:
                    _dnodes = list(_dctx.get("blocks") or ["Core Concept", "Mechanism", "Outcome"])[:4]
                _dcode = str(_dvd.get("code_line") or "").strip()
                _dmetrics = [m for m in (_dvd.get("metrics") or []) if isinstance(m, dict) and m.get("label")]
                _dalert = _dvd.get("alert_popup") if isinstance(_dvd.get("alert_popup"), dict) else None
                _dpal_txt = f"{_dctx['accent']} (primary) · {_dctx['secondary']} (secondary) · {_dctx['accent3']} (highlight)"

                if _dek in {"mermaid", "flow", "cytoscape", "graphviz", "vis", "sigma", "litegraph"}:
                    _dfmt = "Animated Flowchart / Node Diagram Video (2.5D Vector)"
                    _d_conn_desc = " -> ".join(_dnodes[:4]) if len(_dnodes) >= 2 else "Single Node"
                    _b1 = f"0–30%: Box 1 ('{_dnodes[0]}') reveals with border glow & title text."
                    _b2 = f"30–65%: Connector line animates / path trims into Box 2 ('{_dnodes[1] if len(_dnodes)>1 else _dnodes[0]}')."
                    _b3 = f"65–100%: Remaining nodes ({', '.join(_dnodes[2:4]) or 'final state'}) illuminate sequentially synced to narration."
                    _d_anim_line = f"Animated node flowchart ({_dek.upper()}), box 1 ({_dnodes[0]}) reveals with text, connector line draws to box 2 ({_dnodes[1] if len(_dnodes)>1 else ''}), path trims through final node."
                elif _dek == "hljs":
                    _dfmt = "Kinetic UI / Code IDE Explainer (2.5D macOS Window)"
                    _d_conn_desc = f"Syntax-highlighted line-by-line glow sweep (`{_dctx['code_fname']}`)"
                    _b1 = f"0–30%: Dark macOS IDE window ({_dctx['code_fname']}) springs into focus with `● RUNNING` status pill."
                    _b2 = f"30–70%: Active highlight bar sweeps across `{_dcode or _dctx['code_lines'][0]}` synced to spoken line."
                    _b3 = f"70–100%: Bottom progress bar completes & telemetry tiles ({', '.join(_dnodes[:3])}) lock in."
                    _d_anim_line = f"macOS dark SQL/Python IDE opens `{_dctx['code_fname']}`, active-line glow highlights `{_dcode or _dt}`, status pill pulses RUNNING, bottom telemetry tiles reveal."
                elif _dek == "typed":
                    _dfmt = "Kinetic UI / Terminal Typewriter (2.5D macOS Terminal)"
                    _d_conn_desc = "Character-by-character live typing + blinking cursor (no flowchart arrows)"
                    _b1 = f"0–35%: Terminal window (`nanopro-terminal — zsh · ● LIVE`) fades in with `$ explain --step-by-step`."
                    _b2 = f"35–75%: Headline '{_dt}' & key lines ({', '.join(_dnodes[:3])}) type out live with blinking cursor."
                    _b3 = f"75–100%: 2×2 numbered summary pills light up with accent borders."
                    _d_anim_line = f"macOS live terminal types out '{_dt}' and key steps ({', '.join(_dnodes[:3])}) with blinking cursor while 2×2 summary pills illuminate."
                elif _dek in {"echarts", "d3", "chartjs", "plotly", "oplot", "tremor"}:
                    _dfmt = "Kinetic UI / Animated Data Chart (2.5D Metrics)"
                    _d_conn_desc = "Dynamic axis grid + rising vertical/radial bars (verified numeric metrics)"
                    _mlbl = ", ".join(f"{m.get('label')}={m.get('value')}{m.get('unit','')}" for m in _dmetrics[:4]) or ", ".join(_dnodes[:4])
                    _b1 = "0–25%: Clean dark grid & dynamic Y-axis scale fade in."
                    _b2 = f"25–75%: Colored metric bars ({_mlbl}) rise bottom-to-top with live numeric count-up labels."
                    _b3 = "75–100%: Winning / critical bar holds accent glow synced to voice punchline."
                    _d_anim_line = f"Animated {_dek.upper()} data chart: metric bars ({_mlbl}) rise smoothly bottom-to-top with dynamic scale and live value labels."
                elif _dek in {"simpleicons", "skillicons", "lucide"}:
                    _dfmt = "Kinetic UI / Official Brand Stack Grid + Checklist (2.5D)"
                    _d_conn_desc = "2×3 staggered official brand icon tiles + green checklist ticks"
                    _b1 = f"0–40%: Official brand icons ({', '.join(_dctx['si_slugs'][:6])}) stagger-pop inside frosted cards."
                    _b2 = f"40–75%: Checklist pills ({', '.join(_dnodes[:3])}) flip green ✓ one by one."
                    _b3 = f"75–100%: Closing CTA button ('{_dctx['stack_cta']}') glows smoothly."
                    _d_anim_line = f"Frosted 2×3 brand icon grid ({', '.join(_dctx['si_slugs'][:4])}) pops in, checklist ticks turn green, CTA '{_dctx['stack_cta']}' glows."
                elif _dek == "blender_py":
                    _bl_ly = str(_dsc.get("blender_layout") or _dvd.get("blender_layout") or _dc_lay(_dsc, _di))
                    _bl_cm = str(_dsc.get("blender_camera") or _dvd.get("blender_camera") or _dc_cam(_dsc, _di))
                    _dsc["blender_layout"] = _bl_ly
                    _dvd["blender_layout"] = _bl_ly
                    _dsc["blender_camera"] = _bl_cm
                    _dvd["blender_camera"] = _bl_cm
                    _dfmt = f"3D Matte-Clay Studio (Blender 5.3 EEVEE · {_bl_ly})"
                    _d_conn_desc = "Sculpted beveled 3D nodes & depth lighting (grid-free obsidian floor)"
                    _b1 = f"0–30%: Camera opens wide on 3D '{_bl_ly}' stage (AgX High Contrast, 3-point neon rim lighting)."
                    _b2 = f"30–75%: '{_bl_cm}' cinema move glides past sculpted nodes ({', '.join(_dnodes[:4])})."
                    _b3 = "75–100%: Hero 3D focal node settles with soft rim reflection."
                    _d_anim_line = f"Blender 5.3 EEVEE 3D '{_bl_ly}' stage showcasing {', '.join(_dnodes[:4])} with smooth '{_bl_cm}' cinema camera move (zero floor grid)."
                elif _dek == "glsl":
                    _dfmt = "2.5D Numbered Concept Step Cards + Ambient WebGL Shader"
                    _d_conn_desc = "01 → 04 stacked matte cards with left glow highlight sweep"
                    _b1 = f"0–25%: Subtle dark ambient WebGL shader blooms behind '{_dsub[:44]}' pill."
                    _b2 = f"25–75%: Numbered cards 01–0{len(_dnodes)} ({', '.join(_dnodes)}) slide in and brighten sequentially."
                    _b3 = "75–100%: Final takeaway card locks crisp with accent border glow."
                    _d_anim_line = f"Subtle ambient WebGL shader backdrop with bold numbered cards ({', '.join(_dnodes)}) lighting up 01 -> 0{len(_dnodes)} synced to narration."
                else:
                    _dfmt = f"2.5D Motion Graphics ({_dek.upper()})"
                    _d_conn_desc = " -> ".join(_dnodes[:4]) if len(_dnodes) >= 2 else "Single Hero Stage"
                    _b1 = f"0–30%: Headline '{_dt}' & primary visual anchor enter cleanly."
                    _b2 = f"30–75%: {_dek.upper()} animates elements ({', '.join(_dnodes[:4])}) driven by voiceover progress p=0..1."
                    _b3 = "75–100%: Active highlight settles cleanly above karaoke safe zone."
                    _d_anim_line = f"Motion Graphics driven by {_dek.upper()} revealing '{_dt}' and {', '.join(_dnodes[:4])} synced to voiceover."

                _d_eng_desc = (
                    f"Blender 5.3 EEVEE ({_dsc.get('blender_layout')} / {_dsc.get('blender_camera')})"
                    if _dbl
                    else f"Advance Engine: {_dek.upper()} (Playwright Chromium 1080×1920)"
                )
                _d_pop_desc = (
                    f"{_dalert.get('title')} — {_dalert.get('detail')} (level={_dalert.get('level')})"
                    if _dalert and _dalert.get("title")
                    else "None (clean minimal frame)"
                )
                _saved_dc = str(_dvd.get("director_cut") or "").strip()
                if not _saved_dc:
                    _saved_dc = _d_anim_line
                _el_line = f"Headline: '{_dt}' | Subtitle: '{_dsub[:52]}' | Boxes: {', '.join(_dnodes)}"
                if _dcode:
                    _el_line += f" | Code: `{_dcode}`"
                if _dmetrics:
                    _el_line += " | Metrics: " + ", ".join(f"{m.get('label')}={m.get('value')}{m.get('unit','')}" for m in _dmetrics[:4])
                _dek_cur, _dsrc_cur, _derr_cur = _scene_active_engine_source(_dsc, use_blender_host=_d_bl_host)
                _dsrc_lbl, _, _, _ = _engine_source_meta(_dsrc_cur)
                _dsrc_line = f"{_dsrc_lbl} ({_dek_cur})" + (f" · fallback reason: {_derr_cur}" if (_dsrc_cur not in {"ai", "ai_directed_3d", "user"} and _derr_cur) else "")
                _d_pcuts = _dsc.get("pacing_cuts") or _dvd.get("pacing_cuts") or []
                _d_pcuts_line = (
                    f"PACING CUTS (B-ROLL): Cut 1 Wide (0-{int(_d_pcuts[0].get('end_p',0.5)*100)}%) -> Cut 2 Punch-In {_d_pcuts[1].get('zoom')}x on '{_d_pcuts[1].get('focus')}' ({_d_pcuts[1].get('label')})\n"
                    if len(_d_pcuts) >= 2 else ""
                )
                _d_mood = _dvd.get("mood_profile") if isinstance(_dvd.get("mood_profile"), dict) else {}
                _d_curve = _dsc.get("motion_curve") or _dvd.get("motion_curve") or {}
                _d_diff = _dvd.get("code_diff") if isinstance(_dvd.get("code_diff"), dict) else {}
                _d_trigs = _dvd.get("word_triggers") or []
                _d_extra_lines = ""
                if _d_mood:
                    _d_extra_lines += f"MOOD & TYPOGRAPHY: {_d_mood.get('name')} ({_d_mood.get('energy')}, weight={_d_mood.get('font_weight')}, tracking={_d_mood.get('letter_spacing')})\n"
                if _d_curve:
                    _d_extra_lines += f"MOTION CURVE: {_d_curve.get('name')} ({_d_curve.get('bezier')}, stagger={_d_curve.get('stagger')})\n"
                if _d_diff.get("before") and _d_diff.get("after"):
                    _d_extra_lines += f"CODE DIFF MORPH: `{_d_diff['before']}` [RED] -> `{_d_diff['after']}` [GREEN] ({_d_diff.get('reason','')})\n"
                if _d_trigs:
                    _d_extra_lines += "WORD PULSE TRIGGERS: " + ", ".join(f"'{t.get('word')}'@{int(float(t.get('p',0))*100)}%" for t in _d_trigs[:5]) + "\n"
                _d_vplan = _dvd.get("visual_plan") if isinstance(_dvd.get("visual_plan"), dict) else {}
                if _d_vplan:
                    _d_extra_lines += (
                        f"TOPOLOGY & FX: {_d_vplan.get('topology')} | Motion: {_d_vplan.get('motion_style')} | "
                        f"Transition: {_d_vplan.get('entry_transition')} | Effect: {_d_vplan.get('visual_effect')}\n"
                        f"ICONS / SVG OBJECTS: {', '.join(_d_vplan.get('svg_objects') or [])}\n"
                    )
                _d_blocks.append(
                    f"[D{_di + 1} | {_dst:.2f}-{_den:.2f}s ({_ddur:.1f}s) | {_drole} | {_dt}]\n"
                    f"CODE SOURCE: {_dsrc_line}\n"
                    + _d_pcuts_line
                    + _d_extra_lines
                    + f"STYLE & MOOD: {_dfmt}\n"
                    f"COLOR PALETTE: {_dpal_txt}\n"
                    f"ENGINE & CAMERA: {_d_eng_desc}\n"
                    f"ON-SCREEN ELEMENTS: {_el_line}\n"
                    f"CONNECTOR / STRUCTURE: {_d_conn_desc}\n"
                    f"MOTION BEATS:\n"
                    f"  • {_b1}\n"
                    f"  • {_b2}\n"
                    f"  • {_b3}\n"
                    f"POP-UP / CALLOUT / SFX: {_d_pop_desc} | Micro-SFX: `{_dsfx}`\n"
                    f"DIRECTOR CUT: {_saved_dc}"
                )
            _dir_full_txt = "\n\n".join(_d_blocks)
            _d_rev_sum = sum(int(_xs.get("director_cut_rev") or 0) for _xs in _d_scenes)
            _d_sig = f"{len(_d_scenes)}_{_d_rev_sum}_{hashlib.sha1(_dir_full_txt.encode('utf-8')).hexdigest()[:10]}"
            _edited_dir_txt = st.text_area(
                "Complete Scene-by-Scene Director Cut / Visual Script (Editable — Title, Boxes, Palette, Engine, Topology & DIRECTOR CUT)",
                value=_dir_full_txt,
                height=440,
                key=f"np_dir_full_ta_{_d_sig}",
                help="तुम्ही 'ON-SCREEN ELEMENTS:', 'COLOR PALETTE:', 'ENGINE & CAMERA:', 'TOPOLOGY & FX:', आणि 'DIRECTOR CUT:' थेट edit करून Apply दाबल्यावर जुनी cache/code साफ होऊन बदललेल्या scenes चा नवीन AI code तयार होईल.",
            )
            _reauthor_on_apply = st.toggle(
                "🤖 Re-generate changed scene code with AI on Apply (recommended — guarantees preview matches edits!)",
                value=True,
                key="np_dir_reauthor_on_apply",
            )
            if st.button("💾 Apply Visual Script / Director Cut", type="primary", use_container_width=True, key="np_apply_dir_script_btn"):
                _apply_res = _dc_apply_edits(
                    _d_scenes,
                    _edited_dir_txt,
                    visual_dimension=_active_vdim,
                    blender_connected=bool(_bl_connected),
                    preview_dir=OUTPUT_DIR / "single_previews",
                )
                _upd_idxs = list(_apply_res.get("updated_indices") or [])
                if _apply_res.get("blocked_3d_notes"):
                    st.warning("3D blocked in " + _active_vdim.upper() + " mode: " + "; ".join(_apply_res["blocked_3d_notes"]))
                if _upd_idxs:
                    # Purge stale in-memory previews & editor caches for every modified scene
                    _d_pv_map_old = dict(st.session_state.get("np_dir_pv_map") or {})
                    _s_pv_map_old = dict(st.session_state.get("np_single_pv_map") or {})
                    for _ui in _upd_idxs:
                        _d_pv_map_old.pop(str(_ui), None)
                        _s_pv_map_old.pop(str(_ui), None)
                    st.session_state["np_dir_pv_map"] = _d_pv_map_old
                    st.session_state["np_single_pv_map"] = _s_pv_map_old
                    for _k_clr in [k for k in list(st.session_state.keys()) if k.startswith(("np_adv_code_", "np_html25d_"))]:
                        st.session_state.pop(_k_clr, None)
                    st.session_state.result = None

                    # Re-author changed scene code with AI immediately so Preview reflects edits!
                    _ai_ok_list: List[str] = []
                    _ai_fail_list: List[str] = []
                    if _reauthor_on_apply:
                        _dc_topic_a = str(topic or timeline.get("topic") or "")
                        with st.spinner(f"Re-authoring {len(_upd_idxs)} edited scene(s) with AI ({', '.join(f'S{i+1}' for i in _upd_idxs)})..."):
                            for _ui in _upd_idxs:
                                _usc = _d_scenes[_ui]
                                _uvd = _usc.setdefault("visual_data", {})
                                _uhcd = _usc.setdefault("html_card_data", {})
                                _uact = list(_uhcd.get("active_engines") or _uvd.get("active_engines") or [])
                                _ubl = bool(_d_bl_host and (_uhcd.get("use_blender_3d") or _uvd.get("use_blender_3d") or _usc.get("use_blender_3d") or ("blender_py" in _uact)))
                                _uek = "blender_py" if _ubl else (str(_uact[0]).lower() if _uact else "mermaid")
                                if _uek == "blender_py":
                                    from core.blender_engine import author_blender_script as _ab_apply
                                    _, _asrc = _ab_apply(
                                        _usc, _dc_topic_a,
                                        notes=str(st.session_state.get(_notes_key()) or ""),
                                        settings_ctx={"director_cut": str(_uvd.get("director_cut") or "")[:360], "blender_layout": str(_usc.get("blender_layout") or ""), "blender_camera": str(_usc.get("blender_camera") or ""), "visual_dimension": _active_vdim},
                                        llm_complete_fn=_dc_llm, idx=_ui, allow_local_fallback=False,
                                    )
                                    (_ai_ok_list if _asrc in {"ai", "ai_directed_3d"} else _ai_fail_list).append(f"S{_ui+1}[blender]")
                                else:
                                    _ares = _dc_author_scene(
                                        _usc, _dc_topic_a, [_uek], _dc_llm, idx=_ui,
                                        allow_local_fallback=False, strict_validation=True,
                                        stage_tag=f"director_cut_reauthor:S{_ui+1}[{_uek}]",
                                    )
                                    (_ai_ok_list if _ares.get(_uek) == "ai" else _ai_fail_list).append(f"S{_ui+1}[{_uek}]")

                    timeline["scenes"] = _d_scenes
                    timeline["visual_dimension"] = _active_vdim
                    timeline["director_cut_rev"] = int(timeline.get("director_cut_rev") or 0) + 1
                    st.session_state.timeline = timeline
                    st.session_state["_user_edited_timeline"] = True
                    save_studio_checkpoint(topic.strip(), timeline, None, st.session_state.logs)
                    _msg = f"Applied edits to {', '.join(f'S{i+1}' for i in _upd_idxs)} · cache cleared"
                    if _ai_ok_list:
                        _msg += f" · AI re-authored: {', '.join(_ai_ok_list)}"
                    if _ai_fail_list:
                        st.warning(f"AI re-author failed for {', '.join(_ai_fail_list)} (check AI Prompt Inspector tab).")
                    st.toast(_msg, icon="🎬")
                    st.rerun()
                else:
                    st.info("No changes detected in the Director Cut script.")

            st.markdown("---")
            st.markdown("#### 📸 Live Scene Preview (इथेच तपासा — Exact Fresh Bytes · Zero Browser Cache)")
            _dp1, _dp2, _dp3 = st.columns([2.0, 1.0, 1.2])
            with _dp1:
                _dp_idx = st.selectbox(
                    "Choose Scene to Preview with Director Cut",
                    list(range(len(_d_scenes))),
                    format_func=lambda i: f"Scene {i + 1}: {(_d_scenes[i].get('visual_data') or {}).get('title') or _d_scenes[i].get('title') or 'Untitled'}",
                    key="np_dir_pv_idx",
                )
            with _dp2:
                st.write("")
                _do_dpv = st.button("📸 Preview This Scene", use_container_width=True, key="np_dir_pv_btn")
            with _dp3:
                st.write("")
                _do_all_pv = st.button(f"🖼️ Preview ALL ({len(_d_scenes)})", use_container_width=True, key="np_dir_all_pv_btn")

            def _render_dir_preview_one(_ti: int) -> Dict[str, str]:
                _tsc = dict(_d_scenes[_ti])
                _tsc["topic"] = str(topic or timeline.get("topic") or "")
                _tsc["_all_scenes"] = _d_scenes
                _tvd = dict(_tsc.get("visual_data") or {})
                _thcd = dict(_tsc.get("html_card_data") or {})
                _tact = list(_thcd.get("active_engines") or _tvd.get("active_engines") or [])
                _tbl = bool(_d_bl_host and _active_vdim == "3d" and (_thcd.get("use_blender_3d") or _tvd.get("use_blender_3d") or _tsc.get("use_blender_3d") or ("blender_py" in _tact)))
                _tsc["studio_renderer_mode"] = "advance_50"
                _tsc["host_blender_enabled"] = bool(_d_bl_host and _active_vdim == "3d")
                _tvd["studio_renderer_mode"] = "advance_50"
                _tsc["visual_data"] = _tvd
                _tsc["html_card_data"] = _thcd
                _tscale = max(0.65, min(1.0, float(out_w) / 1080.0))
                _trev = int(_tsc.get("director_cut_rev") or 0)
                _tts = int(time.time() * 1000)
                _dc_purge_pv(OUTPUT_DIR / "single_previews", scene_idx=_ti)
                if _tbl and _bl_connected:
                    from core.blender_engine import generate_local_blender_script, render_blender_preview_frame, _validate_blender_script
                    _bs = str(_thcd.get("blender_py") or _tvd.get("blender_py") or "").strip()
                    if not _validate_blender_script(_bs):
                        _bs = generate_local_blender_script(_tsc, topic=_tsc["topic"], idx=_ti)
                    _bw, _bh = min(720, int(out_w)), min(1280, int(out_h))
                    _bres = render_blender_preview_frame(_bs, width=_bw, height=_bh, progress_p=0.50, samples=8)
                    if not _bres.get("ok"):
                        raise RuntimeError(_bres.get("error") or "Blender preview failed")
                    _tdst = OUTPUT_DIR / "single_previews" / f"dir_scene_{_ti + 1:02d}_r{_trev}_{_tts}_blender.jpg"
                    _tdst.parent.mkdir(parents=True, exist_ok=True)
                    import shutil as _sh_dp
                    _sh_dp.copy2(str(_bres["path"]), str(_tdst))
                    return {"path": str(_tdst), "sig": _dc_pv_sig(_tsc, _active_vdim), "lbl": f"S{_ti + 1} · r{_trev} · Blender 5.3 ({_bw}x{_bh})"}
                else:
                    from core.web_generative_engine import render_web_generative_frames
                    _tdst = OUTPUT_DIR / "single_previews" / f"dir_scene_{_ti + 1:02d}_r{_trev}_{_tts}_{(_tact[0] if _tact else 'adv')}.jpg"
                    _tdst.parent.mkdir(parents=True, exist_ok=True)
                    _dfr = render_web_generative_frames(
                        _tsc, _ti + 1, len(_d_scenes), "9:16",
                        watermark="@MangeshDataAI", fps=1, res_scale=_tscale,
                        frame_ext="jpg", out_dir_override=_tdst.parent,
                        out_filename_override=_tdst.name,
                    )
                    if not _dfr:
                        raise RuntimeError(f"Playwright preview returned no frame for S{_ti + 1}")
                    return {"path": str(_dfr[0]), "sig": _dc_pv_sig(_tsc, _active_vdim), "lbl": f"S{_ti + 1} · r{_trev} · {_active_vdim.upper()} · {', '.join(_tact) or 'adv'}"}

            if _do_dpv:
                with st.spinner(f"Rendering fresh Scene {_dp_idx + 1} preview ({_active_vdim.upper()})..."):
                    try:
                        _m_cur = dict(st.session_state.get("np_dir_pv_map") or {})
                        _m_cur[str(_dp_idx)] = _render_dir_preview_one(_dp_idx)
                        st.session_state["np_dir_pv_map"] = _m_cur
                    except Exception as _dp_exc:
                        st.error(f"Preview failed: {_dp_exc}")
            if _do_all_pv:
                _all_bar = st.progress(0.0, text="Rendering fresh previews for all scenes...")
                _m_all = dict(st.session_state.get("np_dir_pv_map") or {})
                for _ai in range(len(_d_scenes)):
                    try:
                        _m_all[str(_ai)] = _render_dir_preview_one(_ai)
                    except Exception as _ap_exc:
                        st.warning(f"S{_ai + 1} preview failed: {_ap_exc}")
                    _all_bar.progress((_ai + 1) / max(1, len(_d_scenes)), text=f"Rendered S{_ai + 1}/{len(_d_scenes)}")
                _all_bar.empty()
                st.session_state["np_dir_pv_map"] = _m_all
                st.toast(f"Rendered fresh previews for {len(_d_scenes)} scenes!", icon="🖼️")

            _dp_map = st.session_state.get("np_dir_pv_map") or {}
            _dp_entry = _dp_map.get(str(_dp_idx)) or {}
            _dp_saved = str(_dp_entry.get("path") or "")
            _cur_dp_sig = _dc_pv_sig(_d_scenes[_dp_idx], _active_vdim)
            if _dp_saved and Path(_dp_saved).exists():
                _dpc1, _dpc2 = st.columns([1.0, 1.8])
                with _dpc1:
                    if _dp_entry.get("sig") == _cur_dp_sig:
                        st.caption("✅ Fresh & synced with Director Cut")
                    else:
                        st.warning("⚠️ Stale preview — edited after capture! Click **📸 Preview This Scene**.")
                    st.image(Path(_dp_saved).read_bytes(), caption=str(_dp_entry.get("lbl") or ""), width=300)
                with _dpc2:
                    st.info(f"**Director Cut (Scene {_dp_idx + 1}):**\n\n{_d_blocks[_dp_idx]}")
            else:
                st.caption(f"Scene {_dp_idx + 1} साठी अजून preview नाही — **📸 Preview This Scene** किंवा **🖼️ Preview ALL ({len(_d_scenes)})** क्लिक करा.")

            if len(_dp_map) >= 2:
                with st.expander(f"🖼️ All Rendered Scene Previews ({len(_dp_map)}/{len(_d_scenes)})", expanded=True):
                    _cols_pv = st.columns(3)
                    for _gi in range(len(_d_scenes)):
                        _ge = _dp_map.get(str(_gi)) or {}
                        _gp = str(_ge.get("path") or "")
                        if _gp and Path(_gp).exists():
                            with _cols_pv[_gi % 3]:
                                _is_fresh_g = (_ge.get("sig") == _dc_pv_sig(_d_scenes[_gi], _active_vdim))
                                st.image(Path(_gp).read_bytes(), caption=f"{'✅' if _is_fresh_g else '⚠️ STALE'} {_ge.get('lbl','')}", use_container_width=True)

    with tab_prompts:
        st.markdown("### 🔍 AI Prompt Inspector (Gemini / Groq / Claude ला नक्की काय जातं?)")
        st.caption("Left panel मधल्या सध्याच्या settings नुसार AI ला पाठवला जाणारा **खरा exact prompt** आणि आतापर्यंत झालेल्या **सर्व live API calls चा log** (exact prompt + raw response + provider/model + latency).")
        from core.ai_prompt_log import clear_ai_prompt_log as _apl_clear, get_ai_prompt_log as _apl_get
        from core.new_nanopro_flow import build_blueprint_prompt_text as _build_bp_txt
        from core.intent_parser import parse_intent as _pi_parse

        _prov_chain = []
        if runtime_gemini: _prov_chain.append("Gemini")
        if runtime_groq: _prov_chain.append("Groq")
        if runtime_claude or runtime_claude_1: _prov_chain.append("Claude")
        if runtime_openrouter: _prov_chain.append("OpenRouter")
        if runtime_mistral: _prov_chain.append("Mistral")
        st.markdown(
            f'<div style="padding:8px 12px;border-radius:10px;background:rgba(15,23,42,0.85);'
            f'border:1px solid rgba(56,189,248,0.35);font-size:12px;color:#e2e8f0;margin-bottom:10px;">'
            f'<b>Active Provider Chain:</b> {" → ".join(_prov_chain) if _prov_chain else "⚠️ No API key configured"} &nbsp;|&nbsp; '
            f'<b>Dimension:</b> {_active_vdim.upper()} &nbsp;|&nbsp; '
            f'<b>Blender:</b> {"ON (" + _active_bl_mode + ")" if (use_blender_3d and _bl_connected and _active_vdim == "3d") else "OFF"} &nbsp;|&nbsp; '
            f'<b>Static PNG Sprites:</b> {"ON" if (auto_gen_clay and _active_vdim == "3d") else "OFF (Zero Images)"}'
            f'</div>',
            unsafe_allow_html=True,
        )

        from core.provider_health import get_provider_health_snapshot as _ph_snap, reset_provider_health as _ph_reset
        _ph_rows = _ph_snap()
        _ph_c1, _ph_c2 = st.columns([3.0, 1.0])
        with _ph_c1:
            if _ph_rows:
                _chips_ph = " ".join(
                    f'<span style="display:inline-block;padding:3px 8px;margin:2px 4px 2px 0;border-radius:14px;font-size:11px;font-weight:700;'
                    f'background:{"rgba(16,185,129,0.16)" if r["status"]=="healthy" else "rgba(239,68,68,0.18)"};'
                    f'color:{"#6ee7b7" if r["status"]=="healthy" else "#fca5a5"};'
                    f'border:1px solid {"rgba(52,211,153,0.4)" if r["status"]=="healthy" else "rgba(248,113,113,0.4)"};">'
                    f'{"🟢" if r["status"]=="healthy" else "🔴"} {esc(r["provider"])}:{esc(r["model"])}'
                    f'{"" if r["cooldown_sec_left"]==0 else " (" + str(r["cooldown_sec_left"]) + "s cooldown)"}</span>'
                    for r in _ph_rows
                )
                st.markdown(f'<div style="margin-bottom:8px;"><b>Live Model Health (Circuit Breaker):</b><br/>{_chips_ph}</div>', unsafe_allow_html=True)
            else:
                st.caption("Live Model Health: Circuit Breaker ready (automatically skips 429/400/404/504 models on cooldown).")
        with _ph_c2:
            if st.button("🔄 Reset Cooldowns", key="np_reset_ph_btn", use_container_width=True):
                _ph_reset()
                st.toast("All provider cooldowns reset!", icon="🔄")
                st.rerun()
        st.markdown("#### 📤 1. Live Outgoing Blueprint Prompt Preview (Current Settings → AI)")
        _p_topic_in = str(topic or "").strip() or "(type a Topic in the left panel)"
        _p_cnt_preview = 10 if dur_key in {"auto", "smooth", "standard"} else (8 if dur_key == "short" else 14)
        _p_settings = {
            "topic": _p_topic_in,
            "duration_mode": dur_key,
            "voice": chosen_voice,
            "format_ratio": chosen_format,
            "visual_dimension": _active_vdim,
            "use_blender_3d": bool(use_blender_3d and _bl_connected and _active_vdim == "3d"),
            "blender_mode": _active_bl_mode,
            "auto_generate_3d_png": bool(auto_gen_clay and _active_vdim == "3d"),
            "director_notes": effective_notes,
            "viral_mode": viral_mode,
            "viral_platform": viral_platform,
            "viral_comment": viral_comment,
            "provider_chain": _prov_chain,
        }
        st.json(_p_settings, expanded=False)
        _p_intent = _pi_parse(_p_topic_in, effective_notes) if str(topic or "").strip() else None
        _p_live_txt = _build_bp_txt(
            topic=_p_topic_in,
            scene_count=_p_cnt_preview,
            duration_mode=dur_key,
            voice=chosen_voice,
            notes=effective_notes,
            intent=_p_intent,
            viral_context={
                "mode": viral_mode, "platform": viral_platform, "comment": viral_comment,
                "html25d_mode": "html25d", "visual_dimension": _active_vdim,
                "use_blender_3d": bool(use_blender_3d and _bl_connected and _active_vdim == "3d"),
            },
            visual_dimension=_active_vdim,
        )
        st.text_area(
            f"Exact Blueprint Prompt Sent to AI ({len(_p_live_txt):,} chars)",
            value=_p_live_txt,
            height=260,
            key=f"np_prompt_preview_ta_{hashlib.sha1(_p_live_txt.encode('utf-8')).hexdigest()[:8]}",
            disabled=True,
        )

        st.markdown("---")
        st.markdown("#### 📜 2. Actual Sent Prompts & Responses Log (Live API Calls)")
        _pl_c1, _pl_c2 = st.columns([2.4, 1.0])
        with _pl_c1:
            _pl_filter = st.selectbox(
                "Filter by Stage",
                ["all", "blueprint_script", "engine_author", "director_cut_reauthor", "ai_json_call"],
                key="np_prompt_log_filter",
            )
        with _pl_c2:
            st.write("")
            if st.button("🧹 Clear Prompt Log", key="np_prompt_log_clear", use_container_width=True):
                _apl_clear()
                st.toast("Prompt log cleared!", icon="🧹")
                st.rerun()
        _pl_items = _apl_get(limit=60, stage_filter=_pl_filter)
        if not _pl_items:
            st.info("अजून एकही live AI call या session मध्ये झालेला नाही — **⚡ Generate AI Video Blueprint** किंवा **Apply Visual Script** क्लिक केल्यावर इथे सर्व exact prompts आणि responses दिसतील.")
        else:
            st.caption(f"Showing {len(_pl_items)} recorded AI call(s) (newest first · API keys automatically redacted).")
            for _li, _le in enumerate(_pl_items[:25]):
                _l_ok = (_le.get("status") == "ok")
                _l_hdr = (
                    f"{'🟢' if _l_ok else '🔴'} [{_le.get('timestamp','')}] "
                    f"**{_le.get('stage','')}** · `{_le.get('provider','')}:{_le.get('model','')}` · "
                    f"{_le.get('status','')} · {_le.get('latency_ms',0)}ms · "
                    f"in={_le.get('prompt_chars',0)}c / out={_le.get('response_chars',0)}c"
                )
                with st.expander(_l_hdr, expanded=(_li == 0)):
                    if _le.get("error"):
                        st.error(f"Error: {_le['error']}")
                    st.markdown("**Exact Prompt Sent:**")
                    st.code(str(_le.get("prompt") or ""), language="text")
                    if _le.get("response"):
                        st.markdown("**Raw AI Response:**")
                        st.code(str(_le.get("response") or "")[:8000], language="json")

    with tab_engines:
        st.markdown("### ⚡ Advance 50 Engines + Blender 5.3 Code Inspector")
        st.caption("सर्व 50 engines (`4 Core Web + 45 Advance JS/WebGL/Shader/Chart/Graph/Physics/UI/Icons + 1 Blender 5.3 EEVEE`) येथे clean categories मध्ये पाहता, edit करता, preview करता आणि कोणत्याही scene वर mount करता येतात.")
        _e_scenes = (timeline or {}).get("scenes") if isinstance(timeline, dict) else None
        if not isinstance(_e_scenes, list) or not _e_scenes:
            st.info("आधी डाव्या बाजूला Topic टाकून **⚡ Generate AI Video Blueprint** वर क्लिक करा — सर्व 50 engines चा topic-specific code प्रत्येक scene साठी आपोआप तयार होईल.")
        else:
            from core.html25d_engines import ALL_ENGINE_KEYS as _ADV_KEYS, enrich_scene_engines as _adv_enrich, generate_local_engine_code as _adv_local
            from core.blender_engine import generate_local_blender_script as _adv_bpy_gen, render_blender_preview_frame as _adv_bpy_prev, _validate_blender_script as _adv_bpy_ok
            from core.new_nanopro_flow import _llm_complete_raw_json as _adv_llm

            _sc_names = [
                f"Scene {i+1}: {((_e_scenes[i].get('visual_data') or {}).get('title') or _e_scenes[i].get('title') or 'Untitled')[:40]}"
                for i in range(len(_e_scenes))
            ]
            _ei = st.selectbox("Select Scene", list(range(len(_e_scenes))), format_func=lambda i: _sc_names[i], key="np_adv_sc_idx")
            _esc = _e_scenes[_ei]
            _evd = _esc.setdefault("visual_data", {})
            _ehcd = _esc.setdefault("html_card_data", {})
            _e_topic = str(topic or (timeline or {}).get("topic") or "Tech Topic").strip()
            _e_active = list(_ehcd.get("active_engines") or _evd.get("active_engines") or [])

            _core_ready = sum(
                1 for _ck in ("html", "css", "svg", "lottie")
                if bool(_ehcd.get(_ck) or _evd.get(_ck))
            )
            _js_ready = sum(
                1 for _jk in _ADV_KEYS
                if bool(str(_ehcd.get(_jk) or _evd.get(_jk) or "").strip())
            )
            _bl_ready = 1 if bool(str(_ehcd.get("blender_py") or _evd.get("blender_py") or "").strip()) else 0
            _tot_ready = _core_ready + _js_ready + _bl_ready

            _m1, _m2, _m3, _m4 = st.columns(4)
            _m1.metric("Core Web", f"{_core_ready}/4")
            _m2.metric("Advance JS / WebGL", f"{_js_ready}/{len(_ADV_KEYS)}")
            _m3.metric("Blender 5.3 (bpy)", f"{_bl_ready}/1")
            _m4.metric("Total Ready", f"{_tot_ready}/50")
            st.success(
                f"🎬 **ACTIVE IN MP4 (Scene {_ei+1}):** "
                + ("🧊 **Blender 5.3 EEVEE (`blender_py`)**" if bool(_ehcd.get("use_blender_3d") or _evd.get("use_blender_3d") or ("blender_py" in _e_active)) else f"⚡ **`{', '.join(_e_active) or 'auto'}`** (Playwright Chromium)")
            )

            _ENG_GROUPS = {
                "Core Web (4)": [
                    ("html", "📄 HTML Code"), ("css", "🧩 CSS-3D"),
                    ("svg", "⚡ SVG Vectors"), ("lottie", "📦 Lottie Asset"),
                ],
                "3D & Shaders (7)": [
                    ("three", "🧊 Three.js / WebGL"), ("babylon", "🏛️ Babylon.js 3D"),
                    ("r3f", "⚛️ React Three Fiber"), ("glsl", "🌈 GLSL Shader"),
                    ("webgpu", "🧬 WebGPU / WGSL"), ("regl", "🧪 regl"), ("zdog", "🧊 Zdog"),
                ],
                "Charts & Data (6)": [
                    ("d3", "📊 D3.js"), ("echarts", "📈 ECharts"), ("chartjs", "📉 Chart.js"),
                    ("plotly", "📈 Plotly"), ("oplot", "📊 Observable Plot"), ("tremor", "📊 Tremor"),
                ],
                "Graphs & Flows (7)": [
                    ("mermaid", "🧭 Mermaid"), ("cytoscape", "🕸️ Cytoscape.js"),
                    ("flow", "🪢 React Flow"), ("graphviz", "🗺️ Graphviz"),
                    ("vis", "🕸️ vis-network"), ("sigma", "🕹️ Sigma.js"), ("litegraph", "🔗 LiteGraph"),
                ],
                "Motion & Animation (7)": [
                    ("canvas", "🎬 Remotion / Canvas"), ("gsap", "✨ GSAP / Pixi"),
                    ("framermotion", "🎞️ Framer Motion"), ("anime", "🌀 Anime.js"),
                    ("popmotion", "🎛️ Popmotion"), ("theatre", "🎭 Theatre.js"), ("autoanimate", "🌀 AutoAnimate"),
                ],
                "Physics, Vector & Code (15)": [
                    ("rive", "🕹️ Rive Interactive"), ("typed", "⌨️ Typed.js"),
                    ("particles", "🌌 Particles.js"), ("rough", "✏️ Rough.js"),
                    ("two", "➿ Two.js"), ("matter", "⚙️ Matter.js"),
                    ("rapier", "🧮 Rapier Physics"), ("paper", "📐 Paper.js"),
                    ("magicui", "✨ MagicUI"), ("p5", "🎨 p5.js"),
                    ("fabric", "🧵 Fabric.js"), ("konva", "🎯 Konva.js"),
                    ("pts", "🔷 Pts.js"), ("hljs", "💡 highlight.js"), ("svgjs", "✒️ SVG.js"),
                ],
                "Icons (3)": [
                    ("lucide", "🔆 Lucide Icons"), ("simpleicons", "🏷️ Simple Icons"), ("skillicons", "🧰 Skill Icons"),
                ],
                "Local 3D (1)": [
                    ("blender_py", f"🧊 Blender 5.3 (bpy) — {'Connected' if _bl_connected else 'Not Detected'}"),
                ],
            }

            _ec1, _ec2 = st.columns([1.2, 1.8])
            with _ec1:
                _grp_sel = st.selectbox("Engine Category", list(_ENG_GROUPS.keys()), key="np_adv_grp")
            _grp_items = _ENG_GROUPS[_grp_sel]
            with _ec2:
                _ek_sel = st.selectbox(
                    "Select Engine",
                    [k for k, _ in _grp_items],
                    format_func=lambda k: dict(_grp_items).get(k, k),
                    key="np_adv_ek",
                )

            _cur_val = _ehcd.get(_ek_sel) if _ek_sel in _ehcd else _evd.get(_ek_sel)
            if _ek_sel == "lottie":
                _code_str = json.dumps(_cur_val or {}, indent=2) if isinstance(_cur_val, (dict, list)) else str(_cur_val or "{}")
            else:
                _code_str = str(_cur_val or "").strip()
            if not _code_str:
                if _ek_sel == "blender_py":
                    _code_str = _adv_bpy_gen(_esc, _e_topic, _ei)
                elif _ek_sel in _ADV_KEYS:
                    _code_str = _adv_local(_ek_sel, _esc, _e_topic, _ei)
                _ehcd[_ek_sel] = _code_str
                _evd[_ek_sel] = _code_str
                st.session_state.timeline = timeline

            _src_tag = str(_ehcd.get(f"engine_source_{_ek_sel}") or _evd.get(f"engine_source_{_ek_sel}") or "local_adapter")
            _src_lbl, _src_bg, _src_fg, _src_bdr = _engine_source_meta(_src_tag)
            _src_err = str(_ehcd.get(f"engine_author_error_{_ek_sel}") or _evd.get(f"engine_author_error_{_ek_sel}") or "").strip()
            _lang = "python" if _ek_sel == "blender_py" else ("html" if _ek_sel == "html" else ("css" if _ek_sel == "css" else ("xml" if _ek_sel == "svg" else ("json" if _ek_sel == "lottie" else "javascript"))))
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:4px 0 8px 0;font-size:12px;color:#cbd5e1">'
                f'Engine: <code>{_ek_sel}</code>'
                f'<span style="background:{_src_bg};border:1px solid {_src_bdr};color:{_src_fg};border-radius:999px;padding:2px 10px;font-weight:700">{_src_lbl}</span>'
                f'Length: <b>{len(_code_str):,} chars</b>'
                + (f'<span style="color:#fca5a5">· reason: {esc(_src_err[:120])}</span>' if (_src_tag not in {"ai", "ai_directed_3d", "user"} and _src_err) else '')
                + '</div>',
                unsafe_allow_html=True,
            )

            _eb1, _eb2, _eb3 = st.columns(3)
            with _eb1:
                if st.button("📌 Mount in MP4", key=f"np_adv_mount_{_ei}_{_ek_sel}", use_container_width=True, type="primary", disabled=_ek_sel in {"html", "css", "svg", "lottie"}):
                    _esc["studio_renderer_mode"] = "advance_50"
                    _evd["studio_renderer_mode"] = "advance_50"
                    _ehcd["active_engines"] = [_ek_sel]
                    _evd["active_engines"] = [_ek_sel]
                    _is_bl_m = _ek_sel == "blender_py"
                    _ehcd["use_blender_3d"] = _is_bl_m
                    _evd["use_blender_3d"] = _is_bl_m
                    _esc["use_blender_3d"] = _is_bl_m
                    st.session_state.timeline = timeline
                    st.success(f"Scene {_ei+1} → `{_ek_sel}` mounted in MP4!")
                    st.rerun()
            with _eb2:
                if st.button("✨ AI Fill All 45", key=f"np_adv_fill_{_ei}", use_container_width=True):
                    with st.spinner(f"AI populating Advance engines for Scene {_ei+1}..."):
                        _adv_enrich(_esc, _e_topic, llm_complete_fn=_adv_llm, idx=_ei, target_keys=list(_ADV_KEYS), batch_size=3, allow_local_fallback=True, overwrite_existing=False)
                        st.session_state.timeline = timeline
                    st.rerun()
            with _eb3:
                if st.button("📸 Preview Frame", key=f"np_adv_prev_{_ei}_{_ek_sel}", use_container_width=True):
                    with st.spinner(f"Rendering live `{_ek_sel}` frame for Scene {_ei+1}..."):
                        try:
                            if _ek_sel == "blender_py":
                                if not _bl_connected:
                                    raise RuntimeError("Local Blender not detected.")
                                _bs = _code_str if _adv_bpy_ok(_code_str) else _adv_bpy_gen(_esc, _e_topic, _ei)
                                _br = _adv_bpy_prev(_bs, width=480, height=854, progress_p=0.55)
                                if not _br.get("ok"):
                                    raise RuntimeError(_br.get("error") or "Blender preview failed")
                                st.session_state[f"np_adv_pv_p_{_ei}"] = str(_br["path"])
                                st.session_state[f"np_adv_pv_l_{_ei}"] = f"Scene {_ei+1} · Blender 5.3 EEVEE"
                            else:
                                from core.web_generative_engine import render_web_generative_frames
                                _tmp_sc = dict(_esc)
                                _tmp_vd = dict(_evd)
                                _tmp_hcd = dict(_ehcd)
                                _tmp_sc["studio_renderer_mode"] = "advance_50"
                                if _ek_sel not in {"html", "css", "svg", "lottie"}:
                                    _tmp_vd["active_engines"] = [_ek_sel]
                                    _tmp_hcd["active_engines"] = [_ek_sel]
                                _tmp_sc["visual_data"] = _tmp_vd
                                _tmp_sc["html_card_data"] = _tmp_hcd
                                _pv_scale2 = max(0.5, min(1.0, float(out_w) / 1080.0))
                                _pv_dst2 = OUTPUT_DIR / "single_previews" / f"scene_{_ei + 1:02d}_{_ek_sel}.jpg"
                                _pv_dst2.parent.mkdir(parents=True, exist_ok=True)
                                _fr = render_web_generative_frames(
                                    _tmp_sc, _ei + 1, len(_e_scenes), "9:16",
                                    watermark="@MangeshDataAI", fps=1, res_scale=_pv_scale2,
                                    frame_ext="jpg", out_dir_override=_pv_dst2.parent,
                                    out_filename_override=_pv_dst2.name,
                                )
                                if not _fr:
                                    raise RuntimeError("No frame rendered.")
                                st.session_state[f"np_adv_pv_p_{_ei}"] = str(_fr[0])
                                st.session_state[f"np_adv_pv_l_{_ei}"] = f"Scene {_ei+1} · {_ek_sel} (Playwright Live)"
                        except Exception as _ae:
                            st.error(f"Preview error: {_ae}")

            _edited_eng = st.text_area(f"Code ({_ek_sel})", value=_code_str, height=340, key=f"np_adv_ta_{_ei}_{_ek_sel}_{len(_code_str)}")
            if _ek_sel == "lottie":
                try:
                    _lj = json.loads(_edited_eng)
                    _ehcd["lottie"] = _lj
                    _evd["lottie"] = _lj
                except Exception:
                    pass
            else:
                if _edited_eng != _code_str:
                    _ehcd[_ek_sel] = _edited_eng
                    _evd[_ek_sel] = _edited_eng
                    if _ek_sel in _ADV_KEYS or _ek_sel == "blender_py":
                        _ehcd[f"ai_authored_{_ek_sel}"] = bool(_edited_eng.strip())
                        _evd[f"ai_authored_{_ek_sel}"] = bool(_edited_eng.strip())
                        _ehcd[f"engine_source_{_ek_sel}"] = "user"
                        _evd[f"engine_source_{_ek_sel}"] = "user"

            _pv_eng_p = str(st.session_state.get(f"np_adv_pv_p_{_ei}") or "")
            if _pv_eng_p and Path(_pv_eng_p).is_file():
                st.image(_pv_eng_p, caption=str(st.session_state.get(f"np_adv_pv_l_{_ei}") or ""), width=320)

            with st.expander("📋 Full 50-Engine Status Matrix (Current Scene)", expanded=False):
                _mat = []
                for _gname, _gitems in _ENG_GROUPS.items():
                    for _k, _lbl in _gitems:
                        _v = _ehcd.get(_k) if _k in _ehcd else _evd.get(_k)
                        _has = bool(json.dumps(_v) if _k == "lottie" and _v else str(_v or "").strip())
                        _is_on = (_k in _e_active) or (_k == "blender_py" and bool(_ehcd.get("use_blender_3d") or _evd.get("use_blender_3d")))
                        _msrc_raw = str(_ehcd.get(f"engine_source_{_k}") or _evd.get(f"engine_source_{_k}") or "-")
                        _msrc_disp = _engine_source_meta(_msrc_raw)[0] if _has else "-"
                        _mat.append({
                            "Category": _gname,
                            "Engine": _lbl,
                            "Key": _k,
                            "Status": "READY" if _has else "MISSING",
                            "In MP4": "ACTIVE" if _is_on else "",
                            "Source": _msrc_disp,
                        })
                st.dataframe(_mat, use_container_width=True, hide_index=True)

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
        if _mon_scenes:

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
    _running_jid_now = _find_running_render_job_id()
    if _running_jid_now and not st.session_state.get("np_async_render_job"):
        st.session_state["np_async_render_job"] = _running_jid_now
    _is_any_rendering = bool(_running_jid_now)
    _strict_ai_visuals = st.checkbox(
        "🛡️ Strict 100% AI Visuals (Block Template Fallback)",
        value=True,
        key="np_strict_ai_visuals",
        help="ON असताना MP4 मध्ये एकही hardcoded local_adapter साचा जाऊ देत नाही — कोणताही scene AI कडून राहिला असेल तर render सुरू करतानाच Gemini → Groq → Claude → OpenRouter → Mistral वर पुन्हा AI ने बनवून घेतो किंवा थांबवतो.",
    )
    render_clicked = st.button(
        "⏳ Rendering in progress…" if _is_any_rendering else "RENDER FINAL 9:16 REEL (.MP4)",
        type="primary",
        use_container_width=True,
        disabled=_is_any_rendering,
    )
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
                render_timeline["require_ai_visuals"] = bool(_strict_ai_visuals)
                render_timeline["blender_mode"] = _active_bl_mode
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
                    use_blender_value=bool(use_blender_3d and _bl_connected),
                    blender_mode_value=_active_bl_mode,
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
        _vqa_sum = result.get("vision_qa_summary") or {}
        if _vqa_sum.get("checked"):
            _vqa_avg = int(_vqa_sum.get("avg_score") or 0)
            _vqa_rep = _vqa_sum.get("repaired") or []
            _vqa_b2 = _vqa_sum.get("rescued_plan_b2") or []
            _vqa_pc = _vqa_sum.get("rescued_plan_c") or []
            st.caption(
                f"👁️ **AI Visual Critic (Vision QA):** Avg **{_vqa_avg}/100** across {_vqa_sum['checked']} scenes"
                + (f" · Plan B1 Fix: `{_vqa_rep}`" if _vqa_rep else "")
                + (f" · Plan B2 Alt-AI: `{_vqa_b2}`" if _vqa_b2 else "")
                + (f" · Plan C Kinetic: `{_vqa_pc}`" if _vqa_pc else "")
            )
        _cov_p = str(result.get("cover_thumbnail_path") or "")
        if _cov_p and Path(_cov_p).is_file():
            with st.expander("🖼️ Auto Cover Thumbnail (High-CTR 9:16)", expanded=True):
                st.image(_cov_p, caption="Ready for Instagram Reels / YouTube Shorts cover", width=220)
                with open(_cov_p, "rb") as _cf:
                    st.download_button(
                        "⬇ Download Cover Thumbnail (.JPG)",
                        data=_cf.read(),
                        file_name=Path(_cov_p).name,
                        mime="image/jpeg",
                        use_container_width=True,
                        key="np_dl_cover_thumb",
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
