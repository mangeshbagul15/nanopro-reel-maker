"""Pipeline orchestration for the NanoPro Web Studio.

Re-uses the existing offline-capable engines in ``core/`` (the same ones the
Streamlit studio uses) and exposes them as two honest background actions:

* :func:`build_blueprint` — AI Director: topic -> scene timeline JSON.
* :func:`render_reel`     — Voice -> frames -> captions -> FFmpeg MP4.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import os
import shutil
import sys
import time
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.config import (  # noqa: E402
    OUTPUT_DIR,
    VIDEO_FPS,
    FORMAT_SPECS,
    resolve_export_quality,
)
from core.new_nanopro_flow import (  # noqa: E402
    align_scene_beats,
    enrich_scene_metadata,
    generate_new_timeline,
    normalize_word_timestamps,
    rebuild_audio_timeline,
    validate_new_timeline,
    get_ai_director_status,
)
from core.new_nanopro_renderer import render_fallback_scene_frames, render_new_scene_frames  # noqa: E402
from core.renderer import active_encoder_label, last_encoder_label, render_final_reel  # noqa: E402
from core.subtitles import generate_ass_subtitles  # noqa: E402
from core.tone_engine import DEFAULT_TONE_KEY, collect_sfx_timeline  # noqa: E402
from core.voice import generate_voiceover, get_audio_duration  # noqa: E402

Emit = Callable[..., None]


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _scene_duration(scene: Dict[str, Any]) -> float:
    return max(0.05, _safe_float(scene.get("audio_duration_sec") or scene.get("duration"), 2.0))


def _topic_slug(topic: str, max_len: int = 56) -> str:
    """Create a stable, filesystem-safe, human-readable reel slug from the topic."""
    value = re.sub(r"[^a-z0-9]+", "-", str(topic or "").lower()).strip("-")
    return (value[:max_len].rstrip("-") or "topic")


DEFAULT_BRAND_WATERMARK = "@MangeshDataAI"


def _audio_mean_db(audio_path: Path) -> Optional[float]:
    """Measure average loudness of an audio track via FFmpeg volumedetect."""
    try:
        from core.config import FFMPEG_EXE
        import subprocess
        res = subprocess.run(
            [str(FFMPEG_EXE), "-i", str(audio_path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
            capture_output=True, text=True, timeout=15,
        )
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", res.stderr or "")
        return float(m.group(1)) if m else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Blueprint (AI Director)
# ---------------------------------------------------------------------------
def scene_storyboard(timeline: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Flatten a timeline into the storyboard cards the UI renders."""
    rows: List[Dict[str, Any]] = []
    for idx, sc in enumerate(timeline.get("scenes", []), 1):
        vd = sc.get("visual_data") if isinstance(sc.get("visual_data"), dict) else {}
        rows.append(
            {
                "scene_id": sc.get("scene_id", idx),
                "index": idx,
                "title": str(vd.get("title") or sc.get("title") or f"Scene {idx}"),
                "role": str(sc.get("role") or "content"),
                "start_time": round(float(sc.get("start_time", 0.0)), 2),
                "end_time": round(float(sc.get("end_time", float(sc.get("duration", 5.0)))), 2),
                "duration": round(float(sc.get("duration", 5.0)), 2),
                "narration": str(sc.get("narration") or ""),
                "engine": str(sc.get("routed_engine") or timeline.get("engine") or "Auto (Topic-Matched)"),
                # ``visual_type`` remains topic_block for New-flow validation;
                # the user-facing storyboard should show the real per-scene
                # layout selected by the dynamic router.
                "visual_type": str(vd.get("layout") or sc.get("visual_type") or "topic_block"),
                "sfx_cue": str(sc.get("sfx_cue") or "whoosh"),
                "subtitle": str(vd.get("subtitle") or vd.get("layer_2_diagram") or ""),
                "code_line": str(vd.get("code_line") or ""),
                "blocks": [
                    str((b.get("label") if isinstance(b, dict) else b) or "")
                    for b in (vd.get("blocks") or [])
                ],
                "icons": [str(p) for p in (vd.get("icons") or []) if p][:4],
                "motion": str(vd.get("motion") or ""),
                "caption_ui": str(vd.get("caption_ui") or ""),
                "background": str(vd.get("background") or ""),
                "font": str(vd.get("font") or ""),
                "beats": [dict(b) for b in (sc.get("beats") or []) if isinstance(b, dict)],
                "data_flow": dict(vd.get("data_flow") or {}),
            }
        )
    return rows


def build_blueprint(
    emit: Emit,
    topic: str,
    duration_mode: str = "auto",
    voice: str = "hi-IN-MadhurNeural",
    format_ratio: str = "9:16",
    model: str = "auto_topic_matched",
    notes: str = "",
) -> Dict[str, Any]:
    topic = " ".join(str(topic or "").split())
    if not topic:
        raise ValueError("Please enter a topic or scenario first.")
    notes = str(notes or "").strip()

    emit(stage="blueprint", progress=8, message="Routing topic to the best visual engine...")
    t0 = time.perf_counter()
    timeline = generate_new_timeline(
        topic=topic,
        duration_mode=duration_mode,
        voice=voice,
        format_ratio=format_ratio,
        notes=notes,
    )
    ai_status = get_ai_director_status()
    if ai_status.startswith(("gemini:", "groq:")):
        emit(stage="blueprint", progress=12, message=f"AI Director content generated via {ai_status}")
    else:
        emit(stage="blueprint", progress=12, message=f"AI Director fallback active: {ai_status}")
    validate_new_timeline(timeline)
    timeline["scenes"] = [
        enrich_scene_metadata(sc, i + 1, base_seed=str(timeline.get("render_seed") or topic))
        for i, sc in enumerate(timeline.get("scenes", []))
    ]
    validate_new_timeline(timeline)

    total = sum(float(sc.get("duration", 0.0)) for sc in timeline.get("scenes", []))
    timeline["total_duration_sec"] = round(total, 2)
    timeline["topic"] = topic
    timeline["project_name"] = f"{_topic_slug(topic).replace('-', ' ').title()} Reel"
    timeline["topic_slug"] = _topic_slug(topic)
    timeline["watermark"] = DEFAULT_BRAND_WATERMARK
    timeline["storyboard"] = scene_storyboard(timeline)
    emit(
        stage="blueprint",
        progress=15,
        message=f"Blueprint ready · {len(timeline['scenes'])} scenes · {total:.1f}s · {time.perf_counter() - t0:.2f}s",
    )
    return timeline


# ---------------------------------------------------------------------------
# Render (voice -> frames -> captions -> MP4)
# ---------------------------------------------------------------------------
def render_reel(
    emit: Emit,
    timeline: Dict[str, Any],
    *,
    voice: str = "hi-IN-MadhurNeural",
    elevenlabs_model: str = "eleven_flash_v2_5",
    format_ratio: str = "9:16",
    export_key: str = "auto_hardware",
    is_local: Optional[bool] = None,
    caption_style: str = "clean_minimal",
    platform_safe_zone: str = "instagram_reels",
    bgm_style: str = "none",
    bgm_volume: float = 0.0,
    watermark: str = DEFAULT_BRAND_WATERMARK,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    scenes = [dict(sc) for sc in timeline.get("scenes", [])]
    if not scenes:
        raise ValueError("No scenes found in the blueprint. Generate a blueprint first.")

    spec = resolve_export_quality(export_key, is_local=is_local)
    fps = _safe_int(spec.get("fps"), VIDEO_FPS)
    if fps < 15 or fps > 120:
        fps = VIDEO_FPS
    timeline["render_fps"] = fps
    res_scale = _safe_float(spec.get("res_scale"), 1.0)
    if res_scale <= 0:
        res_scale = 1.0
    frame_ext = "png" if str(spec.get("frame_ext") or "jpg").strip().lower() == "png" else "jpg"
    fmt_spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    out_w = int(round(fmt_spec["width"] * res_scale))
    out_h = int(round(fmt_spec["height"] * res_scale))

    # --- 1. Voiceover + word alignment --------------------------------------
    emit(stage="voice", progress=20, message="Synthesizing voiceover & word-level timestamps...")
    audio_path, word_timestamps, aligned_scenes = generate_voiceover(
        scenes,
        voice=voice,
        elevenlabs_model=elevenlabs_model,
        tone=DEFAULT_TONE_KEY,
        allow_elevenlabs=str(voice).startswith("elevenlabs:"),
        mood_arc="",
        allow_secret_whisper=False,
    )
    audio_duration = float(get_audio_duration(audio_path) or 0.0)
    mean_db = _audio_mean_db(audio_path)
    audio_ok = mean_db is None or mean_db > -65.0
    audio_status = f"ready ({mean_db:.1f} dB)" if mean_db is not None and audio_ok else ("silent (-90 dB)" if not audio_ok else "ready")
    aligned_scenes = rebuild_audio_timeline(
        [dict(sc, audio_duration_sec=float(sc.get("duration", 1.5))) for sc in aligned_scenes],
        audio_duration,
    )
    word_timestamps = normalize_word_timestamps(word_timestamps, aligned_scenes)
    emit(
        stage="voice",
        progress=40,
        message=(
            f"Voice ready · {audio_duration:.1f}s · {len(word_timestamps)} words aligned · {audio_status}"
            if audio_ok
            else "⚠️ Voiceover track is silent — check TTS connectivity/keys"
        ),
    )

    # --- 2. Render continuous 9:16 frames -----------------------------------
    for old_dir in OUTPUT_DIR.glob("scene_*_frames"):
        shutil.rmtree(old_dir, ignore_errors=True)
    total_scenes = len(aligned_scenes)
    frame_dirs = [OUTPUT_DIR / f"scene_{i + 1:02d}_frames" for i in range(total_scenes)]
    scene_fallbacks: List[int] = []
    emit(stage="frames", progress=42, message=f"Rendering {total_scenes} scenes @ {fps} FPS...")

    scene_inputs = []
    for i, sc in enumerate(aligned_scenes):
        sc_start = _safe_float(sc.get("start_time"), 0.0)
        sc_end = _safe_float(sc.get("end_time"), sc_start + _scene_duration(sc))
        sc_words = [
            w for w in word_timestamps
            if sc_start - 0.1 <= _safe_float(w.get("start"), 0.0) <= sc_end + 0.1
        ]
        sc["beats"] = align_scene_beats(sc, sc_words)
        aligned_scenes[i]["beats"] = sc["beats"]
        scene_inputs.append((i, sc, sc_words))

    def _render_one(item):
        idx, sc_item, sc_words = item
        try:
            render_new_scene_frames(
                sc_item,
                idx + 1,
                total_scenes=total_scenes,
                format_ratio="9:16",
                scene_words=sc_words,
                fps=fps,
                res_scale=res_scale,
                frame_ext=frame_ext,
            )
            used_fb = False
        except Exception as exc:  # noqa: BLE001 - one bad scene must never abort the reel
            print(f"[Pipeline] Scene {idx + 1} render failed ({exc}); emitting fallback frames.")
            render_fallback_scene_frames(
                idx + 1, total_scenes, duration=_scene_duration(sc_item),
                fps=fps, res_scale=res_scale, frame_ext=frame_ext, note="scene recovery",
            )
            used_fb = True
        if not any(frame_dirs[idx].glob("frame_*.*")):
            print(f"[Pipeline] Scene {idx + 1} produced no frames; emitting fallback frames.")
            render_fallback_scene_frames(
                idx + 1, total_scenes, duration=_scene_duration(sc_item),
                fps=fps, res_scale=res_scale, frame_ext=frame_ext, note="scene recovery",
            )
            used_fb = True
        return idx, used_fb

    workers = min(4, total_scenes, max(1, (os.cpu_count() or 2)))
    if workers > 1:
        done_count = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_render_one, item) for item in scene_inputs]
            for fut in as_completed(futs):
                idx, used_fb = fut.result()
                if used_fb:
                    scene_fallbacks.append(idx + 1)
                done_count += 1
                pct = 42 + int(38 * done_count / max(1, total_scenes))
                emit(stage="frames", progress=pct, message=f"Rendered {done_count}/{total_scenes} scenes")
        scene_fallbacks.sort()
    else:
        for item in scene_inputs:
            idx, used_fb = _render_one(item)
            if used_fb:
                scene_fallbacks.append(idx + 1)
            pct = 42 + int(38 * (idx + 1) / max(1, total_scenes))
            emit(stage="frames", progress=pct, message=f"Rendered scene {idx + 1}/{total_scenes}")

    if scene_fallbacks:
        emit(
            stage="frames",
            progress=80,
            message=f"Fallback frames used for scene(s) {', '.join(map(str, scene_fallbacks))}",
        )

    # --- 3. Captions + SFX + MP4 encode -------------------------------------
    enc_label = active_encoder_label(spec)
    emit(
        stage="encode",
        progress=82,
        message=f"Encoding {out_w}x{out_h} @ {fps} FPS · {enc_label}",
    )
    subtitles_path = generate_ass_subtitles(
        word_timestamps,
        format_ratio=format_ratio,
        tone=DEFAULT_TONE_KEY,
        aligned_scenes=aligned_scenes,
        art_style=str(timeline.get("art_style") or ""),
        caption_style=caption_style,
        platform_safe_zone=platform_safe_zone,
    )
    raw_sfx = collect_sfx_timeline(aligned_scenes, word_timestamps=word_timestamps, tone=DEFAULT_TONE_KEY)
    sfx_events = [
        {**ev, "gain": round(min(0.22, float(ev.get("gain", 0.20)) * 0.62), 3)}
        for ev in raw_sfx
    ]

    brand = str(DEFAULT_BRAND_WATERMARK if watermark is None else watermark).strip()
    topic_slug = str(timeline.get("topic_slug") or _topic_slug(timeline.get("topic") or "topic"))
    out_name = f"nanopro_{topic_slug}_{format_ratio.replace(':', 'x')}_{int(time.time())}.mp4"
    final_video = render_final_reel(
        all_scene_frame_dirs=frame_dirs,
        audio_path=audio_path,
        subtitles_path=subtitles_path,
        output_filename=out_name,
        sfx_events=sfx_events,
        bgm_style=bgm_style,
        bgm_volume=bgm_volume,
        fps=fps,
        export_spec=spec,
        watermark=brand,
    )
    used_encoder = last_encoder_label() or enc_label
    emit(stage="encode", progress=100, message=f"Reel ready in {time.perf_counter() - t0:.1f}s · {used_encoder}")

    timeline["scenes"] = aligned_scenes
    timeline["audio_duration_sec"] = round(audio_duration, 2)
    timeline["watermark"] = brand
    timeline["storyboard"] = scene_storyboard(timeline)

    return {
        "video_filename": Path(final_video).name,
        "video_path": str(final_video),
        "video_url": f"/api/media/{Path(final_video).name}",
        "audio_filename": Path(audio_path).name,
        "audio_path": str(audio_path),
        "audio_status": audio_status,
        "audio_mean_db": mean_db,
        "duration_sec": round(audio_duration, 2),
        "scenes": total_scenes,
        "words": len(word_timestamps),
        "resolution": f"{out_w}x{out_h}",
        "fps": fps,
        "encoder": used_encoder,
        "fallback_scenes": scene_fallbacks,
        "elapsed_sec": round(time.perf_counter() - t0, 1),
        "timeline": timeline,
        "frame_dirs": [d.name for d in frame_dirs],
    }


def list_outputs() -> List[Dict[str, Any]]:
    """List generated MP4 reels (newest first)."""
    items: List[Dict[str, Any]] = []
    for p in sorted(OUTPUT_DIR.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        items.append(
            {
                "name": p.name,
                "url": f"/api/media/{p.name}",
                "size_mb": round(st.st_size / (1024 * 1024), 2),
                "modified": int(st.st_mtime),
            }
        )
    return items
