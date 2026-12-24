"""Pipeline orchestration for the NanoPro Web Studio.

Re-uses the existing offline-capable engines in ``core/`` (the same ones the
Streamlit studio uses) and exposes them as two honest background actions:

* :func:`build_blueprint` — AI Director: topic -> scene timeline JSON.
* :func:`render_reel`     — Voice -> frames -> captions -> FFmpeg MP4.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import os
import shutil
import sys
import tempfile
import threading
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
from core import new_nanopro_renderer as _scene_renderer  # noqa: E402
from core.public_hero_cards import choose_public_icon  # noqa: E402
from core.repository_assets import (  # noqa: E402
    build_scene_asset_query,
    choose_repository_asset,
    normalize_github_repos,
    repository_asset_key,
)
from core.renderer import active_encoder_label, last_encoder_label, render_final_reel  # noqa: E402
from core.subtitles import generate_ass_subtitles  # noqa: E402
from core.tone_engine import DEFAULT_TONE_KEY, collect_sfx_timeline  # noqa: E402
from core.voice import CREATOR_DELIVERY_PRESETS, generate_voiceover, get_audio_duration  # noqa: E402

Emit = Callable[..., None]


def _container_memory_limit_bytes() -> Optional[int]:
    """Read the Linux cgroup memory cap when running inside a container."""
    for path in (Path("/sys/fs/cgroup/memory.max"), Path("/sys/fs/cgroup/memory/memory.limit_in_bytes")):
        try:
            raw = path.read_text(encoding="ascii").strip()
            if raw.lower() == "max":
                continue
            limit = int(raw)
            if 0 < limit < (1 << 60):
                return limit
        except (OSError, ValueError):
            continue
    return None


def _scene_render_worker_count(scene_count: int, cpu_count: Optional[int] = None, memory_limit_bytes: Optional[int] = None) -> int:
    """Choose a conservative scene-worker count for constrained app containers."""
    cpu_limit = max(1, int(cpu_count if cpu_count is not None else (os.cpu_count() or 2)))
    memory_limit = _container_memory_limit_bytes() if memory_limit_bytes is None else memory_limit_bytes
    if memory_limit is None:
        memory_workers = 2  # Unknown cgroup limits should not assume a large host.
    elif memory_limit <= 2 * 1024**3:
        memory_workers = 1
    elif memory_limit <= 4 * 1024**3:
        memory_workers = 2
    else:
        memory_workers = 3
    return max(1, min(3, max(1, int(scene_count)), cpu_limit, memory_workers))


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


def _build_visual_preview_sheet(scenes: List[Dict[str, Any]], word_timestamps: List[Dict[str, Any]]) -> Optional[Path]:
    """Render one timing-aware representative frame per scene into a temp sheet.

    The renderer writes to its configured output directory, so temporarily point
    it at a private directory; preview frames can never collide with final frames.
    The contact sheet is saved alongside those frames for the caller to review.
    """
    if not scenes:
        return None
    from PIL import Image, ImageDraw, ImageFont

    preview_root = Path(tempfile.mkdtemp(prefix="nanopro_visual_qa_", dir=str(OUTPUT_DIR)))
    sheet_path = preview_root / "visual_qa_contact_sheet.jpg"
    original_dir = _scene_renderer.OUTPUT_DIR
    try:
        _scene_renderer.OUTPUT_DIR = preview_root
        tile_w, tile_h, label_h = 300, 540, 38

        def _preview_tile(pair):
            idx, scene = pair
            start = _safe_float(scene.get("start_time"), 0.0)
            end = _safe_float(scene.get("end_time"), start + _scene_duration(scene))
            scene_words = [w for w in word_timestamps if start - 0.1 <= _safe_float(w.get("start"), 0.0) <= end + 0.1]
            try:
                frames = render_new_scene_frames(
                    scene, idx + 1, len(scenes), format_ratio="9:16", scene_words=scene_words,
                    fps=1, res_scale=1.0, frame_ext="jpg",
                )
                if not frames:
                    return None
                chosen = frames[len(frames) // 2]
                with Image.open(chosen) as source:
                    tile = source.convert("RGB")
                    sample_time = (start + end) / 2.0
                    active = [w for w in scene_words if _safe_float(w.get("start"), -1.0) <= sample_time <= _safe_float(w.get("end"), -1.0)]
                    karaoke_word = str((active[-1].get("word") or active[-1].get("text") or "") if active else "").strip()[:36]
                    if karaoke_word:
                        draw = ImageDraw.Draw(tile)
                        try:
                            from core.new_nanopro_renderer import _font as _nr_font
                            caption_font = _nr_font(44, True)
                        except Exception:
                            try:
                                caption_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
                            except Exception:
                                caption_font = ImageFont.load_default()
                        text_box = draw.textbbox((0, 0), karaoke_word, font=caption_font)
                        caption_w = min(tile.width - 100, text_box[2] - text_box[0] + 72)
                        caption_h = text_box[3] - text_box[1] + 42
                        cx = (tile.width - caption_w) // 2
                        cy = int(tile.height * 0.80)
                        draw.rounded_rectangle((cx, cy, cx + caption_w, cy + caption_h), radius=20, fill=(5, 10, 20), outline=(67, 218, 245), width=3)
                        draw.text((tile.width // 2, cy + caption_h // 2), karaoke_word, anchor="mm", font=caption_font, fill=(249, 252, 255))
                    tile.thumbnail((tile_w, tile_h), Image.Resampling.LANCZOS)
                    canvas = Image.new("RGB", (tile_w, tile_h + label_h), (12, 18, 28))
                    canvas.paste(tile, ((tile_w - tile.width) // 2, 0))
                    ImageDraw.Draw(canvas).text((12, tile_h + 9), f"Scene {idx + 1} · preview", fill=(235, 244, 255))
                    return canvas
            except Exception as exc:  # preview is best-effort per scene, QA still validates coverage below
                print(f"[Visual QA] Preview render failed for scene {idx + 1}: {exc}")
                return None

        # Scene previews are independent PIL renders; one slow scene no longer
        # delays the tiles behind it on the QA critical path.
        preview_workers = min(4, len(scenes))
        if preview_workers > 1:
            with ThreadPoolExecutor(max_workers=preview_workers) as pool:
                built_tiles = list(pool.map(_preview_tile, enumerate(scenes)))
        else:
            built_tiles = [_preview_tile(pair) for pair in enumerate(scenes)]
        tiles = [tile for tile in built_tiles if tile is not None]
        if len(tiles) != len(scenes):
            shutil.rmtree(preview_root, ignore_errors=True)
            return None
        cols = min(3, len(tiles))
        rows = math.ceil(len(tiles) / cols)
        sheet = Image.new("RGB", (cols * tile_w, rows * (tile_h + label_h)), (5, 9, 15))
        for i, tile in enumerate(tiles):
            sheet.paste(tile, ((i % cols) * tile_w, (i // cols) * (tile_h + label_h)))
        sheet.save(sheet_path, "JPEG", quality=82, optimize=True)
        return sheet_path
    except Exception:
        shutil.rmtree(preview_root, ignore_errors=True)
        raise
    finally:
        _scene_renderer.OUTPUT_DIR = original_dir


def _visual_qa_response(topic: str, scenes: List[Dict[str, Any]], words: List[Dict[str, Any]], sheet_path: Optional[Path]) -> Dict[str, Any]:
    """Ask Gemini vision or Groq multimodal to audit previews and return bounded corrections."""
    if sheet_path is None or not sheet_path.exists():
        return {"status": "unavailable", "reason": "preview_sheet_missing"}
    try:
        from core.config import GEMINI_API_KEY, GROQ_API_KEY

        details = []
        for i, sc in enumerate(scenes):
            start = _safe_float(sc.get("start_time"), 0.0)
            end = _safe_float(sc.get("end_time"), start + _scene_duration(sc))
            data = sc.get("visual_data") if isinstance(sc.get("visual_data"), dict) else {}
            visible_words = [str(w.get("word") or w.get("text") or "") for w in words if start - .1 <= _safe_float(w.get("start"), 0.0) <= end + .1]
            details.append({
                "scene_num": i + 1, "title": str(data.get("title") or ""),
                "layout": str(data.get("layout") or ""), "narration": str(sc.get("narration") or ""),
                "time_window_sec": [round(start, 2), round(end, 2)],
                "aligned_words": visible_words[:40], "beats": sc.get("beats") or [],
                "subtitle": str(data.get("subtitle") or ""),
            })
        prompt = f"""You are the visual QA director for a short-form video. Inspect every numbered scene tile in this contact sheet against the topic, spoken line, word timing, and beat map below.
Topic/scenario: {topic}
Timing and narration context (word alignment drives karaoke captions in the final video):
{json.dumps(details, ensure_ascii=False)}

Check topic correctness, scene-to-voice match, logical sequence, text legibility/containment, element collisions, visual variety, and whether composition leaves a safe lower caption area. The sample karaoke word overlaid on each tile is selected from the word-level timing at the midpoint; check it against scene graphics. Do not rewrite narration, alter scene count/order/layout IDs/assets, or change any timing: voice and karaoke timing are already aligned. If needed, propose only concise visual-data edits for title, subtitle, blocks, focus_coordinates (x/y 0..1), or motion. Keep block count <= 4 and each text field short enough to fit. Return STRICT JSON only in this schema:
{{"verdict":"pass|corrected|needs_attention","summary":"short reason","corrections":[{{"scene_num":1,"title":"optional","subtitle":"optional","blocks":["optional"],"focus_coordinates":{{"x":0.5,"y":0.5}},"motion":"optional"}}]}}
Return an empty corrections list if the scenes are sound. Never include narration or timing changes."""
        def _validated(text: str, provider: str, model: str) -> Optional[Dict[str, Any]]:
            obj = json.loads((text or "").strip())
            if isinstance(obj, dict) and obj.get("verdict") in {"pass", "corrected", "needs_attention"} and isinstance(obj.get("corrections"), list):
                return {"status": "reviewed", "provider": provider, "model": model, "verdict": obj["verdict"], "summary": str(obj.get("summary") or "")[:300], "corrections": obj["corrections"]}
            return None

        errors = []
        if GEMINI_API_KEY:
            try:
                from google import genai
                from PIL import Image
                client = genai.Client(api_key=GEMINI_API_KEY, http_options={"api_version": "v1beta", "timeout": 30000})
                with Image.open(sheet_path) as image:
                    for model in ("gemini-3-flash-preview", "gemini-flash-latest"):
                        try:
                            response = client.models.generate_content(
                                model=model, contents=[prompt, image],
                                config={"response_mime_type": "application/json", "max_output_tokens": 4096},
                            )
                            parsed = _validated(getattr(response, "text", "") or "", "gemini", model)
                            if parsed:
                                return parsed
                        except Exception as exc:
                            errors.append(f"gemini:{model}:{str(exc)[:100]}")
            except Exception as exc:
                errors.append(f"gemini:{str(exc)[:140]}")

        if GROQ_API_KEY:
            try:
                import base64
                from groq import Groq
                image_b64 = base64.b64encode(sheet_path.read_bytes()).decode("ascii")
                model = "qwen/qwen3.8-27b"
                client = Groq(api_key=GROQ_API_KEY, timeout=30.0)
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                    ]}],
                    temperature=0.2, max_completion_tokens=4096,
                    response_format={"type": "json_object"}, timeout=30.0,
                )
                text = response.choices[0].message.content if response.choices else ""
                parsed = _validated(text or "", "groq", model)
                if parsed:
                    return parsed
                errors.append("groq:invalid_json_or_schema")
            except Exception as exc:
                errors.append(f"groq:{str(exc)[:160]}")
        if not (GEMINI_API_KEY or GROQ_API_KEY):
            return {"status": "unavailable", "reason": "gemini_and_groq_api_keys_missing"}
        return {"status": "unavailable", "reason": "; ".join(errors) or "no_valid_vision_response"}
    except Exception as exc:
        return {"status": "unavailable", "reason": f"vision_call_failed:{str(exc)[:180]}"}


def _apply_visual_qa_corrections(scenes: List[Dict[str, Any]], report: Dict[str, Any]) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Apply only validated visual edits; narration and all timing stay immutable."""
    import copy
    candidate = copy.deepcopy(scenes)
    if report.get("status") != "reviewed":
        return candidate, report
    applied, rejected = 0, []
    for correction in report.get("corrections", []):
        if not isinstance(correction, dict):
            rejected.append("invalid_correction_object")
            continue
        allowed = {"scene_num", "title", "subtitle", "blocks", "focus_coordinates", "motion"}
        if set(correction) - allowed:
            rejected.append("unsupported_correction_fields")
            continue
        n = correction.get("scene_num")
        if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n > len(candidate):
            rejected.append("invalid_scene_num")
            continue
        scene = candidate[n - 1]
        before = copy.deepcopy(scene)
        data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
        scene["visual_data"] = data
        ok = True
        for key in ("title", "subtitle"):
            if key in correction:
                value = correction[key]
                if not isinstance(value, str) or not value.strip() or len(value.strip()) > (60 if key == "title" else 100):
                    ok = False
                    break
                data[key] = value.strip()
        if ok and "blocks" in correction:
            blocks = correction["blocks"]
            if not isinstance(blocks, list) or not 1 <= len(blocks) <= 4 or any(not isinstance(x, str) or not x.strip() or len(x.strip()) > 48 for x in blocks):
                ok = False
            else:
                data["blocks"] = [{"label": x.strip(), "text": x.strip()} for x in blocks]
                data["nodes"] = [{"label": x.strip()} for x in blocks]
        if ok and "focus_coordinates" in correction:
            focus = correction["focus_coordinates"]
            if not isinstance(focus, dict) or any(not isinstance(focus.get(axis), (int, float)) or isinstance(focus.get(axis), bool) or not 0 <= float(focus[axis]) <= 1 for axis in ("x", "y")):
                ok = False
            else:
                data["focus_coordinates"] = {axis: round(float(focus[axis]), 3) for axis in ("x", "y")}
                scene["focus_coordinates"] = dict(data["focus_coordinates"])
        if ok and "motion" in correction:
            motion = correction["motion"]
            if not isinstance(motion, str) or not motion.strip() or len(motion.strip()) > 48:
                ok = False
            else:
                data["motion"] = motion.strip()
        if ok:
            applied += 1
        else:
            candidate[n - 1] = before
            rejected.append(f"scene_{n}_invalid_visual_edit")
    result = dict(report)
    result.pop("corrections", None)
    result.update({"corrections_applied": applied, "corrections_rejected": rejected})
    return candidate, result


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
    """Flatten a timeline into the storyboard cards the UI renders.

    Mirrors the exact active render engine, Blender 3D layout/camera move,
    studio template / living diagram / radial flythrough target, and full
    beat-by-beat visual plan so the UI matches what actually renders.
    """
    scenes = [sc for sc in (timeline.get("scenes") or []) if isinstance(sc, dict)]
    total = len(scenes)
    topic = str(timeline.get("topic") or "")
    meta_dir = timeline.get("meta_director") if isinstance(timeline.get("meta_director"), dict) else {}
    global_mode = str(
        timeline.get("studio_renderer_mode")
        or meta_dir.get("studio_renderer_mode")
        or ""
    ).strip().lower()
    rows: List[Dict[str, Any]] = []
    for idx, sc in enumerate(scenes, 1):
        vd = sc.get("visual_data") if isinstance(sc.get("visual_data"), dict) else {}
        hcd = sc.get("html_card_data") if isinstance(sc.get("html_card_data"), dict) else {}
        sc_mode = str(
            sc.get("studio_renderer_mode")
            or vd.get("studio_renderer_mode")
            or ("" if global_mode == "hybrid_auto" else global_mode)
            or ""
        ).strip().lower()
        use_bl = bool(
            sc.get("use_blender_3d")
            or vd.get("use_blender_3d")
            or hcd.get("use_blender_3d")
            or "blender_py" in (hcd.get("active_engines") or [])
        )
        hybrid_reason = str(sc.get("hybrid_route_reason") or vd.get("hybrid_route_reason") or "")
        bl_layout = str(sc.get("blender_layout") or vd.get("blender_layout") or "")
        bl_camera = str(sc.get("blender_camera") or vd.get("blender_camera") or "")
        if global_mode == "hybrid_auto" and (not sc_mode or not hybrid_reason):
            try:
                from core.blender_engine import detect_blender as _det_bl_sb
                from core.hybrid_director import choose_hybrid_scene_route

                _bl_avail_sb = bool(
                    meta_dir.get("hybrid_blender_connected")
                    if "hybrid_blender_connected" in meta_dir
                    else _det_bl_sb().get("available")
                )
                _hr = choose_hybrid_scene_route(sc, idx - 1, max(1, total), blender_connected=_bl_avail_sb)
                sc_mode = _hr["mode"]
                use_bl = bool(_hr["use_blender_3d"])
                bl_layout = _hr["blender_layout"] or bl_layout
                bl_camera = _hr["blender_camera"] or bl_camera
                hybrid_reason = _hr["reason"]
            except Exception:
                pass
        has_ai_html = bool(
            str(vd.get("html") or vd.get("web_code") or hcd.get("html") or "").strip()
        )
        if not bl_layout or not bl_camera:
            try:
                from core.blender_engine import choose_blender_camera_move, choose_blender_layout

                bl_layout = bl_layout or choose_blender_layout(sc, idx - 1)
                bl_camera = bl_camera or choose_blender_camera_move(sc, idx - 1)
            except Exception:
                pass
        tpl_name = ""
        try:
            from core.studio_templates import choose_studio_template

            tpl_name = choose_studio_template(sc, idx, max(1, total), topic=topic)
        except Exception:
            pass
        diag_mode = ""
        try:
            from core.living_diagram_engine import _extract_actors_and_edges, _extract_code, _extract_metrics, _pick_mode

            _actors, _edges = _extract_actors_and_edges(sc, vd)
            diag_mode = _pick_mode(sc, vd, _actors, _extract_code(vd), _extract_metrics(vd))
        except Exception:
            pass
        role = str(sc.get("role") or "content")
        if idx == 1 or role.lower() == "hook":
            radial_focus = "Center Hub → Hero Overview"
        elif idx == total or role.lower() in {"summary", "cta", "takeaway"}:
            radial_focus = "Full Map Pull-Back → Summary"
        else:
            radial_focus = f"Spoke #{idx - 1} Zoom/Pan Focus"
        raw_metrics = [
            dict(m) for m in (vd.get("metrics") or vd.get("bars") or [])
            if isinstance(m, dict)
        ][:4]
        raw_table_rows = [
            dict(tr) for tr in (vd.get("table_rows") or [])
            if isinstance(tr, dict)
        ][:4]
        palette_meta = dict(vd.get("palette_meta") or {}) if isinstance(vd.get("palette_meta"), dict) else {}
        alert_popup = dict(vd.get("alert_popup") or {}) if isinstance(vd.get("alert_popup"), dict) else {}
        rows.append(
            {
                "scene_id": sc.get("scene_id", idx),
                "index": idx,
                "title": str(vd.get("title") or sc.get("title") or f"Scene {idx}"),
                "role": role,
                "start_time": round(float(sc.get("start_time", 0.0)), 2),
                "end_time": round(float(sc.get("end_time", float(sc.get("duration", 5.0)))), 2),
                "duration": round(float(sc.get("duration", 5.0)), 2),
                "narration": str(sc.get("narration") or ""),
                "engine": str(sc.get("routed_engine") or timeline.get("engine") or "Auto (Topic-Matched)"),
                "studio_renderer_mode": sc_mode,
                "hybrid_route_reason": hybrid_reason,
                "use_blender_3d": use_bl,
                "blender_layout": bl_layout,
                "blender_camera": bl_camera,
                "template_name": tpl_name,
                "diagram_mode": diag_mode,
                "radial_focus": radial_focus,
                "has_ai_html": has_ai_html,
                # ``visual_type`` remains topic_block for New-flow validation;
                # the user-facing storyboard should show the real per-scene
                # layout selected by the dynamic router.
                "visual_type": str(vd.get("layout") or sc.get("visual_type") or "topic_block"),
                "layout": str(vd.get("layout") or ""),
                "archetype": str(vd.get("archetype") or ""),
                "visual_mode": str(vd.get("visual_mode") or vd.get("layout") or sc.get("visual_type") or "auto"),
                "scene_intent": str(vd.get("scene_intent") or sc.get("scene_intent") or ""),
                "visual_grammar": str(vd.get("visual_grammar") or sc.get("visual_grammar") or ""),
                "semantic_visual_brief": str(vd.get("semantic_visual_brief") or sc.get("semantic_visual_brief") or ""),
                "camera_zoom": str(sc.get("camera_zoom") or vd.get("camera_zoom") or ("zoom_in" if idx % 2 else "zoom_out")),
                "alert_badge": str(vd.get("alert_badge") or vd.get("callout_badge") or ""),
                "alert_popup": alert_popup,
                "clay_sprite": str(vd.get("clay_sprite") or ""),
                "sfx_cue": str(sc.get("sfx_cue") or "whoosh"),
                "subtitle": str(vd.get("subtitle") or vd.get("layer_2_diagram") or ""),
                "code_line": str(vd.get("code_line") or ""),
                "blocks": [
                    str((b.get("label") if isinstance(b, dict) else b) or "")
                    for b in (vd.get("blocks") or [])
                ],
                "metrics": raw_metrics,
                "table_rows": raw_table_rows,
                "palette_meta": palette_meta,
                "style_variant": str(vd.get("style_variant") or ""),
                "interactive_motion": str(vd.get("interactive_motion") or ""),
                "scene_visual_category": str(vd.get("scene_visual_category") or ""),
                "extended_visual_category": str(vd.get("extended_visual_category") or ""),
                "brand_icon": str(vd.get("brand_icon") or ""),
                "icons": [str(p) for p in (vd.get("icons") or []) if p][:4],
                "motion": str(vd.get("motion") or ""),
                "repository_source": str(vd.get("public_hero_source") or vd.get("repository_source") or ""),
                "repository_asset_path": str(vd.get("public_hero_asset_path") or ""),
                "repository_asset_kind": str(vd.get("repository_asset_kind") or "hero"),
                "repository_asset_query": str(vd.get("repository_asset_query") or ""),
                "repository_asset_status": str(vd.get("repository_asset_status") or ""),
                "repository_asset_match_score": int(vd.get("repository_asset_match_score") or 0),
                "repository_asset_error": str(vd.get("repository_asset_error") or ""),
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
    viral_context: Optional[Dict[str, Any]] = None,
    variation_run: Optional[int] = None,
    speech_rate_pct: int = 0,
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
        viral_context=viral_context,
        variation_run=variation_run,
        speech_rate_pct=speech_rate_pct,
    )
    ai_status = get_ai_director_status()
    if ai_status.startswith(("gemini:", "groq:", "claude:", "openrouter:", "mistral:")):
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
    v_run = int((timeline.get("meta_director") or {}).get("variation_run") or 0)
    timeline["total_duration_sec"] = round(total, 2)
    timeline["duration_mode"] = str(duration_mode or "auto")
    timeline["topic"] = topic
    timeline["project_name"] = f"{_topic_slug(topic).replace('-', ' ').title()} Reel"
    timeline["topic_slug"] = _topic_slug(topic)
    timeline["watermark"] = DEFAULT_BRAND_WATERMARK
    timeline["storyboard"] = scene_storyboard(timeline)
    emit(
        stage="blueprint",
        progress=15,
        message=f"Blueprint ready (Variation #{v_run}) · {len(timeline['scenes'])} scenes · {total:.1f}s · {time.perf_counter() - t0:.2f}s",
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
    voice_delivery: str = "punchy_creator",
    voice_rate_pct: Optional[int] = None,
    voice_pitch_hz: Optional[int] = None,
    vocal_eq: Optional[bool] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Dict[str, Any]:
    from core.render_control import RenderCancelled, raise_if_cancelled, set_current_cancel
    set_current_cancel(cancel_event)
    try:
        return _render_reel_impl(
            emit, timeline,
            voice=voice, elevenlabs_model=elevenlabs_model, format_ratio=format_ratio,
            export_key=export_key, is_local=is_local, caption_style=caption_style,
            platform_safe_zone=platform_safe_zone, bgm_style=bgm_style,
            bgm_volume=bgm_volume, watermark=watermark,
            voice_delivery=voice_delivery, voice_rate_pct=voice_rate_pct,
            voice_pitch_hz=voice_pitch_hz, vocal_eq=vocal_eq,
            cancel_event=cancel_event,
        )
    finally:
        set_current_cancel(None)


def _render_reel_impl(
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
    voice_delivery: str = "punchy_creator",
    voice_rate_pct: Optional[int] = None,
    voice_pitch_hz: Optional[int] = None,
    vocal_eq: Optional[bool] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Dict[str, Any]:
    from core.render_control import RenderCancelled, raise_if_cancelled
    raise_if_cancelled(cancel_event)
    t0 = time.perf_counter()
    stage_timings: Dict[str, float] = {}
    scenes = [dict(sc) for sc in timeline.get("scenes", [])]
    if not scenes:
        raise ValueError("No scenes found in the blueprint. Generate a blueprint first.")
    meta_director = timeline.get("meta_director") if isinstance(timeline.get("meta_director"), dict) else {}
    renderer_mode = str(timeline.get("studio_renderer_mode") or meta_director.get("studio_renderer_mode") or "advance_50").strip().lower()
    _vdim_pipe = str(timeline.get("visual_dimension") or meta_director.get("visual_dimension") or ("3d" if timeline.get("use_blender_3d") else "2.5d")).strip().lower()
    host_bl_on = timeline.get("use_blender_3d")
    if host_bl_on is None:
        host_bl_on = meta_director.get("use_blender_3d")
    if _vdim_pipe in {"2d", "2.5d"}:
        host_bl_on = False
        try:
            from core.html25d_engines import scrub_3d_from_scenes as _pipe_scrub_3d
            _pipe_scrub_3d(scenes)
        except Exception:
            pass
    # Force old drafts cleanly onto advance_50 when Advance engine code is present,
    # guaranteeing 1-Click Preview and Final MP4 always execute the EXACT same engine!
    has_adv_code = any(
        bool((sc.get("html_card_data") or {}).get("active_engines") or (sc.get("visual_data") or {}).get("active_engines"))
        for sc in scenes
    )
    if renderer_mode in {"advance_50", "advance_engines"} or (has_adv_code and renderer_mode in {"", "hybrid_auto", "radial_universe", "living_diagram", "studio_template", "html25d"}):
        renderer_mode = "advance_50"
        for scene in scenes:
            scene["studio_renderer_mode"] = "advance_50"
            scene.setdefault("visual_data", {})["studio_renderer_mode"] = "advance_50"
            if host_bl_on is not None:
                scene["host_blender_enabled"] = bool(host_bl_on)
            scene["topic"] = str(timeline.get("topic") or "")
        # HARD ZERO-TEMPLATE GUARANTEE: when Strict 100% AI Visuals is ON (default),
        # never silently bake a `local_adapter` / `studio_5layout` template into the MP4.
        # Auto-rescue any non-AI scene across Gemini -> Groq -> Claude -> OpenRouter -> Mistral
        # (including alternate engine escalation); fail loudly if any scene still lacks AI code.
        _require_ai_v = bool(timeline.get("require_ai_visuals", meta_director.get("require_ai_visuals", True)))
        if _require_ai_v:
            _needs_rescue = []
            for _ri, _rsc in enumerate(scenes):
                _rvd = _rsc.get("visual_data") if isinstance(_rsc.get("visual_data"), dict) else {}
                _rhcd = _rsc.get("html_card_data") if isinstance(_rsc.get("html_card_data"), dict) else {}
                _ract = list(_rhcd.get("active_engines") or _rvd.get("active_engines") or [])
                _rbl = bool(host_bl_on and (_rhcd.get("use_blender_3d") or _rvd.get("use_blender_3d") or _rsc.get("use_blender_3d") or ("blender_py" in _ract)))
                _rek = "blender_py" if _rbl else (str(_ract[0]).lower() if _ract else "glsl")
                _rsrc = str(_rhcd.get(f"engine_source_{_rek}") or _rvd.get(f"engine_source_{_rek}") or "").strip().lower()
                _rcde = str(_rhcd.get(_rek) or _rvd.get(_rek) or "").strip()
                if not (_rcde and _rsrc in {"ai", "ai_directed_3d", "user"}):
                    _needs_rescue.append(f"S{_ri+1}[{_rek}]")
            if _needs_rescue:
                emit(
                    stage="blueprint",
                    progress=14,
                    message=f"Strict 100% AI Visuals: auto-authoring {len(_needs_rescue)} template scene(s) with AI ({', '.join(_needs_rescue)})...",
                )
                from core.html25d_engines import author_active_engines_for_timeline as _pipe_author_ai
                from core.new_nanopro_flow import _llm_complete_raw_json as _pipe_llm
                _pipe_author_ai(
                    scenes,
                    str(timeline.get("topic") or ""),
                    llm_complete_fn=_pipe_llm,
                    blender_available=bool(host_bl_on),
                    blender_mode=str(timeline.get("blender_mode") or meta_director.get("blender_mode") or ("heavy" if host_bl_on else "off")),
                    overwrite_ai=False,
                    allow_local_fallback=False,
                    allow_engine_escalation=True,
                )
    elif renderer_mode == "hybrid_auto":
        try:
            from core.blender_engine import detect_blender as _det_bl_pipe
            from core.hybrid_director import apply_hybrid_routes

            _bl_live_ok = bool(_det_bl_pipe().get("available"))
            _tl_hybrid = {"scenes": scenes, "meta_director": dict(meta_director), "topic": str(timeline.get("topic") or "")}
            apply_hybrid_routes(_tl_hybrid, blender_connected=_bl_live_ok)
            scenes = _tl_hybrid["scenes"]
        except Exception as _hy_exc:
            print(f"[HybridDirector] routing warning ({_hy_exc}); falling back to advance_50")
            for scene in scenes:
                scene.setdefault("studio_renderer_mode", "advance_50")
        for scene in scenes:
            if str(scene.get("studio_renderer_mode") or "") == "radial_universe":
                scene["_all_scenes"] = scenes
                scene["topic"] = str(timeline.get("topic") or "")
    elif renderer_mode in {"html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "ai_cinema", "legacy_static"}:
        for scene in scenes:
            scene["studio_renderer_mode"] = renderer_mode
            if host_bl_on is not None:
                scene["host_blender_enabled"] = bool(host_bl_on)
            if renderer_mode == "radial_universe":
                scene["_all_scenes"] = scenes
                scene["topic"] = str(timeline.get("topic") or "")

    # Keep the AI storyboard's scene layouts. Resolve only missing public assets
    # for legacy blueprints; never force every scene into one repository card.
    repository_sources = normalize_github_repos(
        (timeline.get("meta_director") or {}).get("repository_sources")
        or (timeline.get("meta_director") or {}).get("repository_source")
    )
    repository_source = repository_sources[0] if repository_sources else ""
    if repository_sources:
        used_public_icon_paths = set()
        used_repository_asset_keys = set()
        for existing_scene in scenes:
            existing_data = existing_scene.get("visual_data") if isinstance(existing_scene.get("visual_data"), dict) else {}
            existing_path = str(existing_data.get("public_hero_asset_path") or "").strip()
            existing_repo = str(existing_data.get("repository_source") or "").strip()
            if existing_path and existing_repo:
                used_repository_asset_keys.add(repository_asset_key(existing_repo, existing_path))
            for existing_asset in existing_data.get("repository_visual_assets") or []:
                if isinstance(existing_asset, dict) and existing_asset.get("path"):
                    used_repository_asset_keys.add(repository_asset_key(str(existing_asset.get("repository_url") or existing_repo), str(existing_asset.get("path") or "")))
        for scene_index, scene in enumerate(scenes):
            vd = dict(scene.get("visual_data") or {})
            # Old renderers wrote this override into the timeline. Restore the
            # native scene layout when that legacy flag is present.
            was_repository_only = bool(vd.pop("repository_only_cards", False))
            if (was_repository_only or str(vd.get("visual_mode") or "").lower().startswith("public_hero_")) and vd.get("layout"):
                vd.pop("visual_mode", None)
            if vd.get("layout") or vd.get("archetype") or vd.get("hero_card_id"):
                vd["native_nanopro_visual"] = True
            vd.setdefault("reel_seed", int(timeline.get("render_seed") or 0))
            semantic_query = build_scene_asset_query(scene, str(timeline.get("topic") or ""))
            icon_query = " ".join(
                str(value or "") for value in (
                    scene.get("title"), vd.get("title"), scene.get("subtitle"),
                    vd.get("subtitle"), vd.get("semantic_visual_brief"),
                )
            ).strip() or semantic_query
            existing_icon = str(vd.get("public_brand_icon_svg") or "")
            if Path(existing_icon).suffix.lower() == ".svg" and Path(existing_icon).is_file() and existing_icon not in used_public_icon_paths:
                icon_item = {
                    "path": existing_icon,
                    "id": str(vd.get("public_brand_icon_id") or "server"),
                    "label": str(vd.get("public_brand_icon_label") or "Server"),
                }
            else:
                icon_item = choose_public_icon(icon_query, scene_index, exclude_paths=used_public_icon_paths)
            icon_path = str(icon_item.get("path") or "")
            vd["public_brand_icon_svg"] = icon_path
            vd["public_brand_icon_id"] = str(icon_item.get("id") or "")
            vd["public_brand_icon_label"] = str(icon_item.get("label") or "")
            vd["repository_sources"] = repository_sources
            vd["repository_asset_query"] = semantic_query[:900]

            selected_path = str(vd.get("public_hero_asset") or "").strip()
            selection_is_current = (
                str(vd.get("repository_asset_status") or "") in {"matched", "native_fallback"}
                and (not selected_path or Path(selected_path).is_file())
            )
            if not selection_is_current:
                pick = choose_repository_asset(
                    repository_sources,
                    semantic_query,
                    scene_index=scene_index,
                    hero_only=False,
                    prefer_3d=True,
                    prefer_png=False,
                    exclude_asset_keys=used_repository_asset_keys,
                    max_assets=3,
                )
                picked = pick.get("asset") if isinstance(pick.get("asset"), dict) else None
                picked_assets = [asset for asset in (pick.get("assets") or []) if isinstance(asset, dict)]
                if not picked_assets and picked:
                    picked_assets = [picked]
                vd["repository_assets_found"] = int(pick.get("assets_found") or 0)
                vd["repository_asset_match_score"] = int(pick.get("relevance_score") or 0)
                if picked:
                    if icon_path:
                        used_public_icon_paths.add(icon_path)
                    for asset in picked_assets:
                        asset_key = str(asset.get("asset_key") or repository_asset_key(str(asset.get("repository_url") or ""), str(asset.get("path") or "")))
                        used_repository_asset_keys.add(asset_key)
                    vd["public_hero_asset"] = str(picked.get("local_path") or "")
                    vd["public_hero_asset_path"] = str(picked.get("path") or "")
                    vd["repository_asset_key"] = str(picked.get("asset_key") or repository_asset_key(str(picked.get("repository_url") or ""), str(picked.get("path") or "")))
                    vd["repository_asset_kind"] = str(picked.get("asset_kind") or picked.get("kind") or "hero")
                    vd["repository_visual_assets"] = [dict(asset) for asset in picked_assets[:3]]
                    vd["repository_source"] = str(picked.get("repository_url") or repository_source)
                    vd["public_hero_source"] = vd["repository_source"]
                    vd["repository_asset_status"] = "matched"
                    vd["repository_asset_error"] = ""
                    vd["repository_visual_layer"] = True
                else:
                    vd["public_hero_asset"] = ""
                    vd["public_hero_asset_path"] = ""
                    vd["repository_visual_assets"] = []
                    vd["repository_source"] = ""
                    vd["public_hero_source"] = ""
                    vd["public_brand_icon_svg"] = ""
                    vd["public_brand_icon_id"] = ""
                    vd["public_brand_icon_label"] = ""
                    vd["repository_asset_status"] = "native_fallback"
                    vd["repository_asset_error"] = str(pick.get("error") or "No confidently topic-matched repository artwork was found.")
                    vd["repository_visual_layer"] = False
            elif selected_path:
                if icon_path:
                    used_public_icon_paths.add(icon_path)
                selected_repo = str(vd.get("repository_source") or repository_source)
                asset_path = str(vd.get("public_hero_asset_path") or "")
                if asset_path:
                    used_repository_asset_keys.add(repository_asset_key(selected_repo, asset_path))
                current_assets = [asset for asset in (vd.get("repository_visual_assets") or []) if isinstance(asset, dict)]
                if not current_assets:
                    current_assets = [{
                        "path": asset_path,
                        "local_path": selected_path,
                        "repository_url": selected_repo,
                        "asset_key": repository_asset_key(selected_repo, asset_path),
                        "asset_kind": str(vd.get("repository_asset_kind") or "hero"),
                        "visual_role": "hero",
                    }]
                vd["repository_visual_assets"] = current_assets[:3]
                vd["repository_visual_layer"] = True
            scene["visual_data"] = vd
        timeline["scenes"] = scenes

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

    # --- 1. Voiceover + word alignment (+ AI Pre-TTS Pronunciation Fixer) ---
    voice_started = time.perf_counter()
    emit(stage="voice", progress=20, message="Tuning Hinglish tech pronunciation & synthesizing voiceover...")
    try:
        from core.ai_creator_suite import build_ai_pronunciation_map as _pipe_pron_map
        from core.voice import set_dynamic_pronunciations as _pipe_set_pron
        _saved_pron = ((scenes[0].get("visual_data") or {}).get("ai_pronunciation_map") if scenes else None) or {}
        if not _saved_pron:
            from core.new_nanopro_flow import _llm_complete_raw_json as _pipe_llm_p
            _saved_pron = _pipe_pron_map(scenes, str(timeline.get("topic") or ""), llm_complete_fn=_pipe_llm_p)
            if _saved_pron and scenes:
                scenes[0].setdefault("visual_data", {})["ai_pronunciation_map"] = _saved_pron
        if _saved_pron:
            _pipe_set_pron(dict(_saved_pron))
    except Exception:
        pass
    _dur_mode = str(timeline.get("duration_mode") or (timeline.get("meta_director") or {}).get("duration_mode") or "auto").lower()
    _preset = CREATOR_DELIVERY_PRESETS.get(str(voice_delivery or "punchy_creator"), CREATOR_DELIVERY_PRESETS["punchy_creator"])
    _rp = int(_preset["rate_pct"]) if voice_rate_pct is None else int(voice_rate_pct)
    if _dur_mode == "smooth" and voice_rate_pct is None:
        _rp = max(6, _rp - 5)
    elif _dur_mode == "short" and voice_rate_pct is None:
        _rp = min(26, _rp + 3)
    _ph = int(_preset["pitch_hz"]) if voice_pitch_hz is None else int(voice_pitch_hz)
    _conv_rate = f"{_rp:+d}%"
    _conv_pitch = f"{_ph:+d}Hz"
    _breath_s = float(_preset.get("breath_sec", 0.05))
    _use_eq = bool(_preset.get("vocal_eq", True)) if vocal_eq is None else bool(vocal_eq)
    audio_path, word_timestamps, aligned_scenes = generate_voiceover(
        scenes,
        voice=voice,
        elevenlabs_model=elevenlabs_model,
        tone=DEFAULT_TONE_KEY,
        allow_elevenlabs=str(voice).startswith("elevenlabs:"),
        mood_arc="",
        allow_secret_whisper=False,
        continuous_flow=True,
        conversational_rate=_conv_rate,
        voice_pitch=_conv_pitch,
        voice_breath_sec=_breath_s,
        vocal_eq=_use_eq,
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
    # AI Pacing & B-Roll Cut Director + Exact-Millisecond Word-Trigger Highlights on REAL Whisper timestamps!
    _pacing_info: Dict[str, Any] = {"cuts_added": 0, "scenes": []}
    try:
        from core.ai_creator_suite import (
            build_word_trigger_map as _pipe_word_triggers,
            plan_pacing_broll_cuts as _pipe_pacing,
        )
        from core.new_nanopro_flow import _llm_complete_raw_json as _pipe_llm_pc
        _pacing_info = _pipe_pacing(aligned_scenes, str(timeline.get("topic") or ""), min_cut_sec=6.0, llm_complete_fn=_pipe_llm_pc)
        _pipe_word_triggers(aligned_scenes, word_timestamps=word_timestamps)
    except Exception:
        pass
    stage_timings["voice_and_word_sync"] = round(time.perf_counter() - voice_started, 2)
    emit(
        stage="voice",
        progress=40,
        message=(
            f"Voice ready · {audio_duration:.1f}s · {len(word_timestamps)} words aligned · {audio_status} · {stage_timings['voice_and_word_sync']:.1f}s elapsed"
            if audio_ok
            else f"⚠️ Voiceover track is silent — check TTS connectivity/keys · {stage_timings['voice_and_word_sync']:.1f}s elapsed"
        ),
        audio_path=str(audio_path),
        audio_duration=round(audio_duration, 2),
        audio_status=audio_status,
    )

    # --- 2. Align scene beats to measured voice timing ----------------------
    total_scenes = len(aligned_scenes)

    for i, sc in enumerate(aligned_scenes):
        sc_start = _safe_float(sc.get("start_time"), 0.0)
        sc_end = _safe_float(sc.get("end_time"), sc_start + _scene_duration(sc))
        sc_words = [
            w for w in word_timestamps
            if sc_start - 0.1 <= _safe_float(w.get("start"), 0.0) <= sc_end + 0.1
        ]
        sc["beats"] = align_scene_beats(sc, sc_words)
        aligned_scenes[i]["beats"] = sc["beats"]

    # --- 3. Pre-render visual QA -> corrected, validated story JSON ----------
    qa_started = time.perf_counter()
    emit(stage="visual_qa", progress=41, message="Rendering low-cost scene previews for visual/voice timing QA...")
    try:
        preview_sheet = _build_visual_preview_sheet(aligned_scenes, word_timestamps)
        qa_raw = _visual_qa_response(str(timeline.get("topic") or ""), aligned_scenes, word_timestamps, preview_sheet)
    except Exception as exc:
        preview_sheet = None
        qa_raw = {"status": "unavailable", "reason": f"preview_generation_failed:{str(exc)[:180]}"}
    corrected_scenes, visual_qa = _apply_visual_qa_corrections(aligned_scenes, qa_raw)
    if qa_raw.get("status") == "reviewed":
        candidate_timeline = dict(timeline)
        candidate_timeline["scenes"] = corrected_scenes
        try:
            validate_new_timeline(candidate_timeline)
            aligned_scenes = corrected_scenes
            timeline["scenes"] = corrected_scenes
            visual_qa["story_json_validated"] = True
            emit(stage="visual_qa", progress=42, message=f"{visual_qa.get('provider', 'Vision')} visual QA complete · {visual_qa.get('corrections_applied', 0)} bounded visual correction(s) applied and story JSON validated")
        except Exception as exc:
            visual_qa["status"] = "corrections_rejected"
            visual_qa["story_json_validated"] = False
            visual_qa["corrections_applied"] = 0
            visual_qa["validation_error"] = str(exc)[:240]
            emit(stage="visual_qa", progress=42, message="Vision suggestions failed story validation; using the original voice-aligned plan")
    else:
        visual_qa["story_json_validated"] = False
        emit(stage="visual_qa", progress=42, message=f"Visual QA not completed ({qa_raw.get('reason', 'review unavailable')}); continuing with original plan")
    timeline["visual_qa"] = visual_qa
    stage_timings["visual_qa"] = round(time.perf_counter() - qa_started, 2)
    emit(stage="visual_qa", progress=42, message=f"Visual QA stage finished · {stage_timings['visual_qa']:.1f}s")
    if preview_sheet is not None:
        shutil.rmtree(preview_sheet.parent, ignore_errors=True)

    # Captions and SFX need only the voice-aligned story, never the rendered
    # frames, so build them on a worker thread while scene frames render.
    def _build_caption_inputs():
        subs = generate_ass_subtitles(
            word_timestamps,
            format_ratio=format_ratio,
            tone=DEFAULT_TONE_KEY,
            aligned_scenes=aligned_scenes,
            art_style=str(timeline.get("art_style") or ""),
            caption_style=caption_style,
            platform_safe_zone=platform_safe_zone,
            margin_v_override=305 if format_ratio == "9:16" else None,
        )
        raw_sfx = collect_sfx_timeline(aligned_scenes, word_timestamps=word_timestamps, tone=DEFAULT_TONE_KEY)
        events = [
            {**ev, "gain": round(min(0.22, float(ev.get("gain", 0.20)) * 0.62), 3)}
            for ev in raw_sfx
        ]
        return subs, events

    caption_pool = ThreadPoolExecutor(max_workers=1)
    caption_future = caption_pool.submit(_build_caption_inputs)

    # --- 4. Render continuous 9:16 final frames ------------------------------
    for old_dir in OUTPUT_DIR.glob("scene_*_frames"):
        shutil.rmtree(old_dir, ignore_errors=True)
    frame_dirs = [OUTPUT_DIR / f"scene_{i + 1:02d}_frames" for i in range(total_scenes)]
    scene_fallbacks: List[int] = []
    scene_render_times: Dict[int, float] = {}
    scene_progress = [0.0] * total_scenes
    scene_progress_lock = threading.Lock()
    frames_started = time.perf_counter()
    emit(stage="frames", progress=43, message=f"Rendering {total_scenes} scenes @ {fps} FPS...")

    ass_active = str(caption_style or "karaoke_pop").strip().lower() != "off"
    scene_inputs = []
    for i, sc in enumerate(aligned_scenes):
        sc_start = _safe_float(sc.get("start_time"), 0.0)
        sc_end = _safe_float(sc.get("end_time"), sc_start + _scene_duration(sc))
        sc_words = [w for w in word_timestamps if sc_start - 0.1 <= _safe_float(w.get("start"), 0.0) <= sc_end + 0.1]
        sc_render = dict(sc)
        sc_render["_ass_karaoke_active"] = ass_active
        scene_inputs.append((i, sc_render, sc_words))

    def _render_one(item):
        idx, sc_item, sc_words = item
        raise_if_cancelled(cancel_event)
        scene_started = time.perf_counter()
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
                progress_callback=lambda current, total: _report_scene_frame_progress(idx, current, total),
            )
            used_fb = False
        except RenderCancelled:
            raise
        except Exception as exc:  # noqa: BLE001 - preserve legacy recovery only
            if renderer_mode in {"advance_50", "advance_engines", "hybrid_auto", "html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "ai_cinema"}:
                raise RuntimeError(
                    f"Advance Engine scene {idx + 1} failed; refusing silent recovery frame: {exc}"
                ) from exc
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
        elapsed = time.perf_counter() - scene_started
        frame_count = sum(1 for _ in frame_dirs[idx].glob("frame_*.*"))
        return idx, used_fb, elapsed, frame_count

    def _report_scene_frame_progress(scene_index: int, current: int, total: int) -> None:
        raise_if_cancelled(cancel_event)
        if total <= 0:
            return
        with scene_progress_lock:
            scene_progress[scene_index] = max(scene_progress[scene_index], min(1.0, current / total))
            progress_fraction = sum(scene_progress) / max(1, total_scenes)
            completed = sum(value >= 1.0 for value in scene_progress)
        pct = 43 + int(37 * progress_fraction)
        emit(
            stage="frames",
            progress=pct,
            message=f"Rendering scene {scene_index + 1}/{total_scenes} · frame {current}/{total}",
            completed_scenes=completed,
            active_scene=scene_index + 1,
            frame_current=current,
            frame_total=total,
        )

    # Each worker can hold full-resolution PIL canvases while FFmpeg also runs.
    # Respect container memory caps to avoid killing the Streamlit process.
    # HTML 2.5D scenes share a deterministic Playwright timeline; preserve
    # storyboard order and avoid concurrent browser captures. Legacy rendering
    # keeps its existing bounded parallelism.
    workers = 1 if renderer_mode in {"advance_50", "advance_engines", "hybrid_auto", "html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "ai_cinema"} else _scene_render_worker_count(total_scenes)
    if workers > 1:
        done_count = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_render_one, item) for item in scene_inputs]
            for fut in as_completed(futs):
                raise_if_cancelled(cancel_event)
                idx, used_fb, scene_elapsed, frame_count = fut.result()
                scene_render_times[idx + 1] = round(scene_elapsed, 2)
                if used_fb:
                    scene_fallbacks.append(idx + 1)
                done_count += 1
                with scene_progress_lock:
                    scene_progress[idx] = 1.0
                    completed = sum(value >= 1.0 for value in scene_progress)
                    progress_fraction = sum(scene_progress) / max(1, total_scenes)
                pct = 43 + int(37 * done_count / max(1, total_scenes))
                rate = frame_count / max(0.01, scene_elapsed)
                emit(stage="frames", progress=max(pct, 43 + int(37 * progress_fraction)), message=f"Rendered scene {idx + 1}/{total_scenes} · {frame_count} frames in {scene_elapsed:.1f}s ({rate:.1f} fps throughput)", completed_scenes=completed, active_scene=idx + 1, frame_current=frame_count, frame_total=frame_count)
        scene_fallbacks.sort()
    else:
        for item in scene_inputs:
            raise_if_cancelled(cancel_event)
            idx, used_fb, scene_elapsed, frame_count = _render_one(item)
            scene_render_times[idx + 1] = round(scene_elapsed, 2)
            if used_fb:
                scene_fallbacks.append(idx + 1)
            with scene_progress_lock:
                scene_progress[idx] = 1.0
                completed = sum(value >= 1.0 for value in scene_progress)
            pct = 43 + int(37 * (idx + 1) / max(1, total_scenes))
            rate = frame_count / max(0.01, scene_elapsed)
            emit(stage="frames", progress=pct, message=f"Rendered scene {idx + 1}/{total_scenes} · {frame_count} frames in {scene_elapsed:.1f}s ({rate:.1f} fps throughput)", completed_scenes=completed, active_scene=idx + 1, frame_current=frame_count, frame_total=frame_count)

    stage_timings["frame_rendering"] = round(time.perf_counter() - frames_started, 2)
    stage_timings["slowest_scene_render"] = max(scene_render_times.values(), default=0.0)
    if scene_fallbacks:
        emit(
            stage="frames",
            progress=80,
            message=f"Fallback frames used for scene(s) {', '.join(map(str, scene_fallbacks))}",
        )

    # --- 4b. AI Visual Critic (Gemini Vision QA) + 3-Tier Zero-Blank Rescue Ladder ---
    # Plan A: primary rendered scene (AI-Directed Blender 5.3 or AI-Authored 2.5D JS/SVG/WebGL)
    # Plan B1: Vision QA flags defect -> 1 targeted AI self-fix on same engine + re-render
    # Plan B2: Still blank/low (<55) or blank Blender -> switch to alternate AI-authored JS engine
    # Plan C: If ALL AI rescues fail & frame is STILL blank -> guaranteed live animated
    #         `autoanimate` kinetic card (pure CSS/JS motion, ZERO images, NEVER blank!).
    _vision_qa_summary: Dict[str, Any] = {"avg_score": 0, "checked": 0, "repaired": [], "rescued_plan_b2": [], "rescued_plan_c": [], "scenes": []}
    _broll_frames_modified = 0
    _best_hero_frame: Optional[Path] = None
    _best_hero_rank = -1.0
    try:
        from core.ai_creator_suite import (
            _local_blank_check as _is_frame_blank,
            apply_broll_cuts_to_frame_dir as _apply_broll,
            critique_scene_frame_with_vision as _vision_critique,
        )
        from core.html25d_engines import (
            author_scene_engines_batch as _fix_batch,
            generate_local_engine_code as _gen_local_kinetic,
        )
        from core.new_nanopro_flow import _llm_complete_raw_json as _fix_llm

        emit(stage="frames", progress=80, message="Running AI Visual Critic (Vision QA) + Zero-Blank Rescue & B-roll cuts...")
        _vscores: List[int] = []
        _ALT_RESCUE_POOL = ("autoanimate", "rough", "hljs", "typed", "magicui")

        def _rerender_scene_clean(si: int, sc_obj: Dict[str, Any]) -> Tuple[Optional[Path], List[Path]]:
            sc_copy = dict(sc_obj)
            sc_copy["_ass_karaoke_active"] = ass_active
            _old_words = scene_inputs[si][2] if si < len(scene_inputs) else []
            _render_one((si, sc_copy, _old_words))
            fdir = frame_dirs[si]
            fr = sorted(p for p in fdir.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}) if fdir.is_dir() else []
            return (fr[len(fr) // 2] if fr else None), fr

        for _qi, _qfdir in enumerate(frame_dirs):
            if _qi >= len(aligned_scenes) or not _qfdir or not _qfdir.is_dir():
                continue
            _qframes = sorted(p for p in _qfdir.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"})
            _mid_fp: Optional[Path] = _qframes[len(_qframes) // 2] if _qframes else None
            _qsc = aligned_scenes[_qi]
            _qvd = _qsc.setdefault("visual_data", {})
            _qhcd = _qsc.setdefault("html_card_data", {})
            _qact = list(_qhcd.get("active_engines") or _qvd.get("active_engines") or [])
            _qbl = bool(_qsc.get("use_blender_3d") or _qvd.get("use_blender_3d"))
            _qek = "blender_py" if _qbl else (str(_qact[0]).lower() if _qact else "glsl")
            _qa = _vision_critique(_mid_fp, _qsc, str(timeline.get("topic") or "")) if _mid_fp else {"source": "missing", "score": 0, "ok": False, "defects": ["Missing frame"], "fix_instruction": "Render bold animated foreground cards."}
            _still_blank = (_mid_fp is None) or _is_frame_blank(_mid_fp)[0]
            _rescue_tier = ""

            # Plan B1: same-engine targeted AI repair (JS scenes)
            if (not _qa.get("ok") or _still_blank) and (not _qbl) and _qek != "blender_py":
                _orig_dc = str(_qvd.get("director_cut") or "")
                _qvd["director_cut"] = (_orig_dc + " | QA FIX: " + str(_qa.get("fix_instruction") or "Ensure bold visible non-blank foreground visuals inside safe band."))[:440]
                _fix_res = _fix_batch(_qsc, str(timeline.get("topic") or ""), [_qek], _fix_llm, idx=_qi, allow_local_fallback=False, strict_validation=True)
                if _fix_res.get(_qek) == "ai":
                    try:
                        _mid_fp2, _ = _rerender_scene_clean(_qi, _qsc)
                        if _mid_fp2:
                            _qa2 = _vision_critique(_mid_fp2, _qsc, str(timeline.get("topic") or ""))
                            if int(_qa2.get("score") or 0) >= int(_qa.get("score") or 0):
                                _qa, _mid_fp = _qa2, _mid_fp2
                                _still_blank = _is_frame_blank(_mid_fp)[0]
                                _vision_qa_summary["repaired"].append(_qi + 1)
                                _rescue_tier = "plan_b1_same_engine_ai"
                    except Exception:
                        pass

            # Plan B2: still blank or severely defective (<55) -> switch to alternate AI-authored kinetic engine
            if _still_blank or int(_qa.get("score") or 0) < 55:
                _alt_ek = next((a for a in _ALT_RESCUE_POOL if a != _qek), "autoanimate")
                _qvd["director_cut"] = (str(_qvd.get("director_cut") or "") + " | RESCUE: render bold, unmistakable, high-contrast animated concept cards (zero blank space, zero images).")[:460]
                _alt_res = _fix_batch(_qsc, str(timeline.get("topic") or ""), [_alt_ek], _fix_llm, idx=_qi, allow_local_fallback=False, strict_validation=True)
                if _alt_res.get(_alt_ek) == "ai":
                    try:
                        _qsc["use_blender_3d"] = False
                        _qvd["use_blender_3d"] = False
                        _qhcd["use_blender_3d"] = False
                        _qvd["active_engines"] = [_alt_ek]
                        _qhcd["active_engines"] = [_alt_ek]
                        _mid_fp3, _ = _rerender_scene_clean(_qi, _qsc)
                        if _mid_fp3 and not _is_frame_blank(_mid_fp3)[0]:
                            _qa = _vision_critique(_mid_fp3, _qsc, str(timeline.get("topic") or ""))
                            _mid_fp = _mid_fp3
                            _still_blank = False
                            _qek = _alt_ek
                            _vision_qa_summary["rescued_plan_b2"].append(_qi + 1)
                            _rescue_tier = f"plan_b2_alt_ai_{_alt_ek}"
                    except Exception:
                        pass

            # Plan C: guaranteed live animated kinetic fallback (ZERO static images, NEVER blank!)
            if _still_blank:
                try:
                    _kc = _gen_local_kinetic("autoanimate", _qsc, str(timeline.get("topic") or ""), _qi)
                    _qsc["use_blender_3d"] = False
                    _qvd["use_blender_3d"] = False
                    _qhcd["use_blender_3d"] = False
                    _qvd["active_engines"] = ["autoanimate"]
                    _qhcd["active_engines"] = ["autoanimate"]
                    _qvd["autoanimate"] = _kc
                    _qhcd["autoanimate"] = _kc
                    _qvd["engine_source_autoanimate"] = "plan_c_kinetic_rescue"
                    _qhcd["engine_source_autoanimate"] = "plan_c_kinetic_rescue"
                    _mid_fp4, _ = _rerender_scene_clean(_qi, _qsc)
                    if _mid_fp4:
                        _mid_fp = _mid_fp4
                        _qa = {"source": "plan_c_kinetic_rescue", "score": 76, "ok": True, "defects": ["Primary scene was blank; rescued via live animated kinetic cards (zero images)."], "fix_instruction": ""}
                        _vision_qa_summary["rescued_plan_c"].append(_qi + 1)
                        _rescue_tier = "plan_c_kinetic_rescue"
                except Exception as _pc_exc:
                    print(f"[ZeroBlank Plan C] Scene {_qi+1} rescue error: {_pc_exc}")

            _sc_score = int(_qa.get("score") or 0)
            _vscores.append(_sc_score)
            _qsc["vision_qa"] = _qa
            if _rescue_tier:
                _qsc["rescue_tier"] = _rescue_tier
            _vision_qa_summary["scenes"].append({
                "scene": _qi + 1, "engine": _qek, "score": _sc_score,
                "ok": bool(_qa.get("ok")), "rescue_tier": _rescue_tier,
                "defects": list(_qa.get("defects") or []),
            })
            # Rank best frame for Auto Cover Thumbnail (prefer hook + Blender 3D + high QA score)
            _rank = float(_sc_score) + (15.0 if _qi == 0 else 0.0) + (8.0 if _qsc.get("use_blender_3d") else 0.0)
            if _mid_fp and _rank > _best_hero_rank:
                _best_hero_rank = _rank
                _best_hero_frame = _mid_fp
            # Apply physical B-roll punch-in zoom ONLY when explicitly enabled
            # (disabled by default so rendered frames stay crisp native vector/CSS with ZERO blurry raster zoom!).
            _pcuts = _qsc.get("pacing_cuts") or (_qsc.get("visual_data") or {}).get("pacing_cuts") or []
            if bool(timeline.get("enable_raster_zoom", False)) and _pcuts and len(_pcuts) >= 2:
                _broll_frames_modified += _apply_broll(_qfdir, _pcuts)
        _vision_qa_summary["checked"] = len(_vscores)
        _vision_qa_summary["avg_score"] = int(round(sum(_vscores) / len(_vscores))) if _vscores else 0
    except Exception as _vqa_exc:
        print(f"[AICreatorSuite QA] skipped: {_vqa_exc}")

    # --- 5. Captions + SFX + MP4 encode -------------------------------------
    raise_if_cancelled(cancel_event)
    encode_started = time.perf_counter()
    enc_label = active_encoder_label(spec)
    emit(
        stage="encode",
        progress=82,
        message=f"Encoding {out_w}x{out_h} @ {fps} FPS · {enc_label}",
    )
    try:
        subtitles_path, sfx_events = caption_future.result()
    except Exception as exc:
        raise RuntimeError(f"caption build failed: {exc}") from exc
    finally:
        caption_pool.shutdown(wait=False)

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
        duration_sec=audio_duration,
        progress_callback=lambda current, total: emit(
            stage="encode",
            progress=82 + min(17, int(17 * current / max(0.1, total))),
            message=f"Encoding MP4 · {current:.1f}/{total:.1f}s processed",
            encode_current=round(current, 2),
            encode_total=round(total, 2),
        ),
    )
    stage_timings["final_encoding"] = round(time.perf_counter() - encode_started, 2)
    used_encoder = last_encoder_label() or enc_label

    # --- 5b. Auto Cover Thumbnail (1080x1920 High-CTR JPEG beside MP4) ------
    cover_thumb_path = ""
    try:
        from core.ai_creator_suite import generate_cover_thumbnail as _gen_cover
        _vd0 = (aligned_scenes[0].get("visual_data") or {}) if aligned_scenes else {}
        _cover_dst = Path(final_video).with_name(Path(final_video).stem + "_cover.jpg")
        _hero_src = _best_hero_frame
        if (_hero_src is None or not _hero_src.is_file()) and frame_dirs:
            _f0 = sorted(p for p in frame_dirs[0].iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"})
            _hero_src = _f0[len(_f0) // 2] if _f0 else None
        if _hero_src and _hero_src.is_file():
            _gen_cover(
                _hero_src, _cover_dst, str(timeline.get("topic") or ""),
                hook_headline=str(_vd0.get("cover_headline") or ""),
                badge_text="AI EXPLAINER · 3D",
                accent_hex=str(_vd0.get("accent") or "#38bdf8"),
                watermark=brand,
                size=(out_w, out_h),
            )
            cover_thumb_path = str(_cover_dst)
    except Exception as _cov_exc:
        print(f"[AICreatorSuite Cover] skipped: {_cov_exc}")

    emit(stage="encode", progress=100, message=f"Reel ready in {time.perf_counter() - t0:.1f}s · encode {stage_timings['final_encoding']:.1f}s · {used_encoder}")

    timeline["scenes"] = aligned_scenes
    timeline["audio_duration_sec"] = round(audio_duration, 2)
    timeline["watermark"] = brand
    timeline["storyboard"] = scene_storyboard(timeline)

    # Write a compact visual blueprint sidecar JSON beside every finished MP4
    # so every scene's real engine, layout, camera, palette, boxes & narration
    # are permanently auditable with zero guesswork.
    sidecar_path = Path(final_video).with_suffix(".blueprint.json")
    try:
        from core.blender_engine import choose_blender_camera_move, choose_blender_layout
        _sidecar = {
            "video": Path(final_video).name,
            "topic": str(timeline.get("topic") or ""),
            "ai_content_status": str((timeline.get("meta_director") or {}).get("ai_content_status") or "unknown"),
            "require_ai_visuals": bool(timeline.get("require_ai_visuals", (timeline.get("meta_director") or {}).get("require_ai_visuals", True))),
            "renderer_mode": str(timeline.get("studio_renderer_mode") or "advance_50"),
            "resolution": f"{out_w}x{out_h}",
            "fps": int(fps),
            "duration_sec": round(audio_duration, 2),
            "audio_status": audio_status,
            "encoder": used_encoder,
            "scenes": [
                {
                    "scene": i + 1,
                    "role": str(s.get("role") or "content"),
                    "start_sec": round(float(s.get("start_time") or 0.0), 2),
                    "end_sec": round(float(s.get("end_time") or 0.0), 2),
                    "title": str((s.get("visual_data") or {}).get("title") or s.get("title") or ""),
                    "active_engines": list((s.get("html_card_data") or {}).get("active_engines") or (s.get("visual_data") or {}).get("active_engines") or []),
                    "engine_source": str(
                        (s.get("html_card_data") or {}).get(
                            f"engine_source_{'blender_py' if (s.get('use_blender_3d') or (s.get('visual_data') or {}).get('use_blender_3d')) else ((list((s.get('html_card_data') or {}).get('active_engines') or (s.get('visual_data') or {}).get('active_engines') or ['glsl']))[0])}"
                        )
                        or (s.get("visual_data") or {}).get(
                            f"engine_source_{'blender_py' if (s.get('use_blender_3d') or (s.get('visual_data') or {}).get('use_blender_3d')) else ((list((s.get('html_card_data') or {}).get('active_engines') or (s.get('visual_data') or {}).get('active_engines') or ['glsl']))[0])}"
                        )
                        or "local_adapter"
                    ),
                    "use_blender_3d": bool(s.get("use_blender_3d") or (s.get("visual_data") or {}).get("use_blender_3d")),
                    "blender_layout": str(s.get("blender_layout") or (s.get("visual_data") or {}).get("blender_layout") or (choose_blender_layout(s, i) if s.get("use_blender_3d") else "")),
                    "blender_camera": str(s.get("blender_camera") or (s.get("visual_data") or {}).get("blender_camera") or (choose_blender_camera_move(s, i) if s.get("use_blender_3d") else "")),
                    "blocks": [str((b.get("label") if isinstance(b, dict) else b) or "") for b in ((s.get("visual_data") or {}).get("blocks") or [])[:4]],
                    "code_line": str((s.get("visual_data") or {}).get("code_line") or ""),
                    "metrics": list((s.get("visual_data") or {}).get("metrics") or [])[:4],
                    "narration": str(s.get("narration") or ""),
                }
                for i, s in enumerate(aligned_scenes)
            ],
        }
        sidecar_path.write_text(json.dumps(_sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        sidecar_path = None

    return {
        "video_filename": Path(final_video).name,
        "video_path": str(final_video),
        "video_url": f"/api/media/{Path(final_video).name}",
        "blueprint_json": str(sidecar_path) if sidecar_path else "",
        "cover_thumbnail_path": cover_thumb_path,
        "vision_qa_summary": _vision_qa_summary,
        "pacing_cuts_applied": _pacing_info,
        "broll_frames_modified": _broll_frames_modified,
        "pronunciation_map": dict(((aligned_scenes[0].get("visual_data") or {}).get("ai_pronunciation_map") or {}) if aligned_scenes else {}),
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
        "stage_timings_sec": stage_timings,
        "scene_render_timings_sec": scene_render_times,
        "elapsed_sec": round(time.perf_counter() - t0, 1),
        "timeline": timeline,
        "visual_qa": visual_qa,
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
