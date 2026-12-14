"""NanoPro Reel Maker v2.4 (Enterprise Edition) — FastAPI web studio server.

Serves the custom 3-panel dashboard (``webstudio/frontend``) and exposes the
real pipeline (blueprint -> voice -> frames -> MP4) as JSON + background jobs.

Run:
    python -m webstudio.run            # http://localhost:8510
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.config import (  # noqa: E402
    EXPORT_QUALITY_OPTIONS,
    FORMAT_SPECS,
    OUTPUT_DIR,
    VIDEO_FPS,
    resolve_export_quality,
)
from core.asset_selector import load_manifest  # noqa: E402
from core.voice import VOICE_CATALOG  # noqa: E402
from webstudio.jobs import STORE  # noqa: E402
from webstudio.net import enable_egress_proxy  # noqa: E402
from webstudio.pipeline import build_blueprint, list_outputs, render_reel  # noqa: E402

# Route Edge-TTS through the sandbox egress proxy (no-op when no proxy is set).
enable_egress_proxy()

ASSETS_DIR = BASE_DIR / "assets"
FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
SAMPLE_SCENES = BASE_DIR / "scenes.json"
CONFIG_JSON = BASE_DIR / "config.json"

app = FastAPI(title="NanoPro Reel Maker v2.4", version="2.4.0")
# The asset manifest is multi-megabyte (100k+ assets) and is fetched whole by the
# dashboard's asset browser; gzip keeps that payload small on the wire.
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------
class BlueprintRequest(BaseModel):
    topic: str = Field(default="", max_length=600)
    duration_mode: str = "auto"
    voice: str = "hi-IN-MadhurNeural"
    format_ratio: str = "9:16"
    model: str = "auto_topic_matched"
    notes: str = Field(default="", max_length=2000)


class RenderRequest(BaseModel):
    blueprint_id: Optional[str] = None
    timeline: Optional[Dict[str, Any]] = None
    topic: str = ""
    notes: str = Field(default="", max_length=2000)
    voice: str = "hi-IN-MadhurNeural"
    elevenlabs_model: str = "eleven_flash_v2_5"
    format_ratio: str = "9:16"
    export_key: str = "auto_hardware"
    is_local: Optional[bool] = None
    caption_style: str = "clean_minimal"
    platform_safe_zone: str = "instagram_reels"
    bgm_style: str = "none"
    bgm_volume: float = 0.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _read_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback


def _make_emit(job_id: str):
    """Adapter that turns pipeline progress callbacks into job updates + logs."""
    def _emit(**kw: Any) -> None:
        fields = {k: kw[k] for k in ("progress", "stage", "message") if k in kw}
        if fields:
            STORE.update(job_id, **fields)
        if kw.get("message"):
            STORE.log(job_id, kw["message"])
    return _emit


def _safe_asset_path(rel: str) -> Optional[Path]:
    """Resolve an asset path, refusing anything outside ``assets/``."""
    rel = str(rel or "").replace("\\", "/").lstrip("/")
    target = (BASE_DIR / rel).resolve()
    try:
        target.relative_to(ASSETS_DIR.resolve())
    except ValueError:
        return None
    return target if target.exists() and target.is_file() else None


# ---------------------------------------------------------------------------
# Meta / options
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {"ok": True, "app": "NanoPro Reel Maker", "version": "2.4.0", "engine": "auto_topic_matched"}


@app.get("/api/options")
def options() -> Dict[str, Any]:
    edge = [
        {"id": v["id"], "label": v.get("label", v["id"]), "lang": v.get("lang", ""), "gender": v.get("gender", "")}
        for v in VOICE_CATALOG.get("edge_tts", [])
    ]
    # Resolve each export mode to concrete FPS/res_scale for *this* machine so the
    # UI can report FPS that matches the active quality/hardware mode exactly.
    export_qualities = []
    for key, label in EXPORT_QUALITY_OPTIONS:
        spec = resolve_export_quality(key, is_local=None)
        export_qualities.append({
            "id": key,
            "label": label,
            "fps": int(spec.get("fps") or VIDEO_FPS),
            "res_scale": float(spec.get("res_scale") or 1.0),
        })
    default_spec = resolve_export_quality("auto_hardware", is_local=None)
    return {
        "formats": [{"id": k, "label": v["label"], "width": v["width"], "height": v["height"]} for k, v in FORMAT_SPECS.items()],
        "durations": [
            {"id": "auto", "label": "⚡ Dynamic / Auto (AI Decides)"},
            {"id": "short", "label": "⏱️ Quick Pacing (~30-45s)"},
            {"id": "standard", "label": "🎬 Standard Pacing (~60-90s)"},
            {"id": "deep_dive", "label": "🧠 Deep-Dive (~90-240s+)"},
        ],
        "languages": [
            {"id": "hi", "label": "Voiceover: Hindi (Swara Neural) | Text: English"},
            {"id": "en", "label": "Voiceover: English | Text: English"},
            {"id": "mr", "label": "Voiceover: Marathi | Text: English"},
        ],
        "models": [
            {"id": "auto_topic_matched", "label": "Auto (Topic-Matched) [Offline]"},
            {"id": "gpt-4o", "label": "GPT-4o (Autonomous)"},
            {"id": "claude-3.5-sonnet", "label": "Claude 3.5 Sonnet (Autonomous)"},
            {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash (Autonomous)"},
        ],
        "voices": edge,
        "export_qualities": export_qualities,
        "defaults": {
            "format_ratio": "9:16",
            "fps": int(default_spec.get("fps") or VIDEO_FPS),
            "export_key": "auto_hardware",
            "res_scale": float(default_spec.get("res_scale") or 1.0),
        },
    }


@app.get("/api/config")
def get_config() -> Dict[str, Any]:
    return _read_json(CONFIG_JSON, {})


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------
@app.get("/api/assets/manifest")
def asset_manifest() -> Dict[str, Any]:
    # Reuse the selector's signature-keyed loader (re-reads when manifest.json
    # changes) so the UI can never show a stale count or a different path than
    # the engine actually plans from.
    return load_manifest()


@app.get("/api/assets/file")
def asset_file(path: str = Query(..., description="path relative to the repo root")) -> FileResponse:
    target = _safe_asset_path(path)
    if not target:
        raise HTTPException(status_code=404, detail="asset not found")
    return FileResponse(str(target))


# ---------------------------------------------------------------------------
# Sample blueprint (instant demo of the DE CI/CD 60s reel)
# ---------------------------------------------------------------------------
@app.get("/api/sample")
def sample_blueprint() -> Dict[str, Any]:
    return _read_json(SAMPLE_SCENES, {"scenes": []})


# ---------------------------------------------------------------------------
# Jobs: blueprint + render
# ---------------------------------------------------------------------------
@app.post("/api/blueprint")
def create_blueprint(req: BlueprintRequest) -> Dict[str, Any]:
    job = STORE.create("blueprint")

    def _target(j) -> None:
        timeline = build_blueprint(
            emit=_make_emit(j.id),
            topic=req.topic,
            duration_mode=req.duration_mode,
            voice=req.voice,
            format_ratio=req.format_ratio,
            model=req.model,
            notes=req.notes,
        )
        STORE.store_blueprint(j.id, timeline)
        STORE.finish(j.id, {
            "blueprint_id": j.id,
            "timeline": timeline,
            "storyboard": timeline.get("storyboard", []),
            "total_duration_sec": timeline.get("total_duration_sec", 0),
            "scene_count": len(timeline.get("scenes", [])),
        })

    STORE.run_async(job, _target)
    return {"job_id": job.id, "status": job.status}


@app.post("/api/render")
def create_render(req: RenderRequest) -> Dict[str, Any]:
    timeline = req.timeline
    if not timeline and req.blueprint_id:
        timeline = STORE.get_blueprint(req.blueprint_id)
    if not timeline and req.topic.strip():
        # No blueprint yet -> build one inline so the render button always works.
        timeline = build_blueprint(
            emit=lambda **_: None,
            topic=req.topic,
            duration_mode="auto",
            voice=req.voice,
            format_ratio=req.format_ratio,
            notes=req.notes,
        )
    if not timeline:
        raise HTTPException(status_code=400, detail="Provide a blueprint_id, timeline, or topic.")

    job = STORE.create("render")
    timeline_ref = timeline

    def _target(j) -> None:
        result = render_reel(
            emit=_make_emit(j.id),
            timeline=timeline_ref,
            voice=req.voice,
            elevenlabs_model=req.elevenlabs_model,
            format_ratio=req.format_ratio,
            export_key=req.export_key,
            is_local=req.is_local,
            caption_style=req.caption_style,
            platform_safe_zone=req.platform_safe_zone,
            bgm_style=req.bgm_style,
            bgm_volume=req.bgm_volume,
        )
        # keep the refreshed blueprint available for the JSON editor / storyboard
        STORE.store_blueprint(req.blueprint_id or j.id, result["timeline"])
        STORE.finish(j.id, result)

    STORE.run_async(job, _target)
    return {"job_id": job.id, "status": job.status}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str, log_tail: int = 40) -> Dict[str, Any]:
    job = STORE.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    data = job.to_dict()
    data["logs"] = job.logs[-log_tail:]
    return data


@app.get("/api/jobs")
def list_jobs() -> Dict[str, Any]:
    return {"jobs": [j.to_dict() for j in STORE.all()[:30]]}


# ---------------------------------------------------------------------------
# Outputs (rendered reels + frames)
# ---------------------------------------------------------------------------
@app.get("/api/outputs")
def outputs() -> Dict[str, Any]:
    return {"outputs": list_outputs()}


@app.get("/api/media/{filepath:path}")
def media(filepath: str) -> FileResponse:
    target = (OUTPUT_DIR / filepath).resolve()
    try:
        target.relative_to(OUTPUT_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=404, detail="not found")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(str(target))


@app.get("/api/frames/{scene_idx}")
def scene_frame(scene_idx: int) -> Dict[str, Any]:
    """Return a representative rendered frame URL for a scene (for the preview)."""
    frame_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    if not frame_dir.exists():
        raise HTTPException(status_code=404, detail="no frames for this scene yet")
    frames = sorted(p for p in frame_dir.iterdir() if p.name.startswith("frame_"))
    if not frames:
        raise HTTPException(status_code=404, detail="no frames for this scene yet")
    mid = frames[len(frames) // 2]
    return {"url": f"/api/media/{frame_dir.name}/{mid.name}", "count": len(frames)}


# ---------------------------------------------------------------------------
# Frontend (mounted last so /api/* wins)
# ---------------------------------------------------------------------------
@app.get("/")
def index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
