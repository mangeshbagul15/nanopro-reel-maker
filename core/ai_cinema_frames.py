"""AI Cinema 3D keyframe engine (Gemini Nano Banana / OpenRouter / Eden AI + Ken Burns motion).

Turns each scene into a cinema-grade 9:16 vertical keyframe image using the
user's configured image-generation keys (``GEMINI_API_KEY`` -> ``OPENROUTER_API_KEY``
-> ``EDEN_AI_KEY``) OR a pre-supplied ``visual_data["keyframe_image"]`` path,
then renders smooth deterministic Ken Burns zoom/pan/drift frames into
``output/scene_XX_frames`` so NanoPro's voiceover, word-sync karaoke captions,
micro-SFX, and FFmpeg composer finish the reel automatically.

When no image API has quota/credits and no local keyframe is attached, callers
receive ``None`` so rendering falls back gracefully to Option A (Studio
Templates with 6 Distinct Topic Worlds) or Option B (Blender 5.3 3D).
"""
from __future__ import annotations

import base64
import hashlib
import io
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from core import config as _cfg
from core.config import FORMAT_SPECS, OUTPUT_DIR, VIDEO_FPS

_CACHE_DIR = _cfg.BASE_DIR / "cache" / "cinema_keyframes"
_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def build_keyframe_prompt(scene: Mapping[str, Any], topic: str = "", scene_idx: int = 1) -> str:
    """Build a crisp, art-directed 9:16 vertical keyframe prompt for a scene."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    title = " ".join(str(vd.get("title") or scene.get("title") or topic or f"Scene {scene_idx}").split())[:60]
    subtitle = " ".join(str(vd.get("subtitle") or "").split())[:90]
    blocks = [
        str(b.get("label") if isinstance(b, Mapping) else b).strip()[:26]
        for b in (vd.get("blocks") or [])[:4]
        if str(b.get("label") if isinstance(b, Mapping) else b).strip()
    ]
    brief = " ".join(str(vd.get("semantic_visual_brief") or scene.get("narration") or "").split())[:180]
    topic_clean = " ".join(str(topic or vd.get("domain") or title).split())[:100]
    labels_txt = f" Exact short labels on 3D elements: {', '.join(blocks)}." if blocks else ""
    return (
        f"Ultra-sharp vertical 9:16 (portrait) 3D editorial motion-graphics reel keyframe. "
        f"Topic: {topic_clean}. Scene headline at top in crisp bold white sans-serif: \"{title}\". "
        f"{f'Context: {subtitle}. ' if subtitle else ''}"
        f"Visual scene concept: {brief or title}.{labels_txt} "
        f"Style: Apple/Stripe-inspired studio 3D glassmorphism, volumetric lighting, rich depth, "
        f"topic-specific color mood, glowing data flows, zero clutter, zero fake watermarks, "
        f"leave the bottom 22% clean and dark for subtitles."
    )


def _save_image_bytes(raw: bytes, out_path: Path) -> Optional[Path]:
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGB")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            im.save(out_path, "JPEG", quality=93, optimize=True)
        return out_path
    except Exception:
        return None


def generate_scene_keyframe(
    scene: Mapping[str, Any],
    topic: str = "",
    scene_idx: int = 1,
    *,
    force_refresh: bool = False,
) -> Tuple[Optional[Path], str]:
    """Return ``(image_path, source_status)`` for a scene keyframe."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    supplied = str(vd.get("keyframe_image") or scene.get("keyframe_image") or "").strip()
    if supplied and Path(supplied).is_file():
        return Path(supplied), "local_keyframe"

    prompt = build_keyframe_prompt(scene, topic=topic, scene_idx=scene_idx)
    digest = hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16]
    cached = _CACHE_DIR / f"kf_{digest}.jpg"
    if not force_refresh and cached.exists() and cached.stat().st_size > 10_000:
        return cached, "cache"

    errors: List[str] = []

    # 1. Gemini Nano Banana / Flash Image models
    gem_key = str(getattr(_cfg, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY") or "").strip()
    if gem_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=gem_key)
            for model in ("gemini-nano-banana-2.1", "gemini-nano-banana-3", "gemini-3.1-flash-image", "gemini-2.5-flash-image", "gemini-3-pro-image"):
                try:
                    res = client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                    )
                    parts = res.candidates[0].content.parts if getattr(res, "candidates", None) else []
                    for pt in parts:
                        inline = getattr(pt, "inline_data", None)
                        data = getattr(inline, "data", None) if inline else None
                        if data:
                            saved = _save_image_bytes(bytes(data), cached)
                            if saved:
                                return saved, f"gemini:{model}"
                except Exception as exc:
                    errors.append(f"{model}:{str(exc)[:90]}")
                    if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                        break
        except Exception as exc:
            errors.append(f"gemini_client:{str(exc)[:80]}")

    # 2. OpenRouter image generation (if credits enabled)
    or_key = str(getattr(_cfg, "OPENROUTER_API_KEY", "") or os.getenv("OPENROUTER_API_KEY") or "").strip()
    if or_key:
        try:
            import requests

            for model in ("google/gemini-2.5-flash-image", "google/gemini-3.1-flash-image-preview"):
                try:
                    resp = requests.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {or_key}", "Content-Type": "application/json"},
                        json={
                            "model": model,
                            "messages": [{"role": "user", "content": prompt}],
                            "modalities": ["image", "text"],
                        },
                        timeout=45,
                    )
                    if resp.status_code == 200:
                        msg = (resp.json().get("choices") or [{}])[0].get("message") or {}
                        for img in msg.get("images") or []:
                            url = str(((img.get("image_url") or {}).get("url")) if isinstance(img, dict) else "").strip()
                            if url.startswith("data:image/") and "," in url:
                                raw = base64.b64decode(url.split(",", 1)[1])
                                saved = _save_image_bytes(raw, cached)
                                if saved:
                                    return saved, f"openrouter:{model}"
                    else:
                        errors.append(f"openrouter:{resp.status_code}")
                        if resp.status_code in (401, 402, 429):
                            break
                except Exception as exc:
                    errors.append(f"openrouter:{str(exc)[:70]}")
        except Exception as exc:
            errors.append(f"openrouter_mod:{str(exc)[:60]}")

    # 3. Eden AI fallback (if credits available)
    eden_key = str(getattr(_cfg, "EDEN_AI_KEY", "") or os.getenv("EDEN_AI_KEY") or "").strip()
    if eden_key:
        try:
            import requests

            resp = requests.post(
                "https://api.edenai.run/v2/image/generation",
                headers={"Authorization": f"Bearer {eden_key}", "Content-Type": "application/json"},
                json={"providers": "openai", "text": prompt, "resolution": "1024x1024", "num_images": 1},
                timeout=45,
            )
            if resp.status_code == 200:
                payload = resp.json().get("openai") or {}
                items = payload.get("items") or []
                if items:
                    b64 = items[0].get("image")
                    url = items[0].get("image_resource_url")
                    raw = base64.b64decode(b64) if b64 else (requests.get(url, timeout=30).content if url else b"")
                    saved = _save_image_bytes(raw, cached) if raw else None
                    if saved:
                        return saved, "edenai:openai"
            else:
                errors.append(f"edenai:{resp.status_code}")
        except Exception as exc:
            errors.append(f"edenai:{str(exc)[:70]}")

    return None, "; ".join(errors[:4]) or "no_image_api_quota"


def render_ken_burns_frames(
    image_path: Path,
    scene_idx: int,
    *,
    duration: float = 4.0,
    fps: int = VIDEO_FPS,
    format_ratio: str = "9:16",
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> List[Path]:
    """Animate a 9:16 keyframe image with smooth Ken Burns zoom/pan motion."""
    from PIL import Image, ImageEnhance

    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    eff_scale = max(0.4, float(res_scale or 1.0))
    out_w = max(240, int(round(spec["width"] * eff_scale)))
    out_h = max(426, int(round(spec["height"] * eff_scale)))
    # Ensure even dimensions for libx264 yuv420p
    out_w -= out_w % 2
    out_h -= out_h % 2

    eff_fps = max(1, int(fps or VIDEO_FPS))
    total_frames = max(1, round(max(0.1, float(duration or 3.0)) * eff_fps))
    ext = "png" if str(frame_ext or "jpg").lower() == "png" else "jpg"

    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    if out_dir.exists():
        for old in out_dir.glob("frame_*.*"):
            try:
                old.unlink()
            except OSError:
                pass
    out_dir.mkdir(parents=True, exist_ok=True)

    # Upscale/cover-crop base canvas 12% larger so zoom/pan never shows black borders.
    with Image.open(image_path) as src:
        src = src.convert("RGB")
        src_ar = src.width / max(1, src.height)
        tgt_ar = out_w / max(1, out_h)
        pad_mul = 1.14
        if src_ar > tgt_ar:
            base_h = int(round(out_h * pad_mul))
            base_w = int(round(base_h * src_ar))
        else:
            base_w = int(round(out_w * pad_mul))
            base_h = int(round(base_w / max(0.01, src_ar)))
        base = src.resize((base_w, base_h), Image.Resampling.LANCZOS)

    # Alternate zoom-in / zoom-out / subtle pan across scenes for cinematic flow.
    mode = scene_idx % 3
    frame_paths: List[Path] = []
    for fi in range(total_frames):
        p = fi / max(1, total_frames - 1) if total_frames > 1 else 0.5
        # Smooth cosine ease-in-out
        e = 0.5 - 0.5 * __import__("math").cos(p * __import__("math").pi)
        if mode == 1:
            zoom = 1.00 + 0.10 * e
            pan_x = (e - 0.5) * 0.28
            pan_y = -0.10 * (e - 0.5)
        elif mode == 2:
            zoom = 1.10 - 0.09 * e
            pan_x = (0.5 - e) * 0.25
            pan_y = 0.10 * (e - 0.5)
        else:
            zoom = 1.02 + 0.09 * e
            pan_x = 0.0
            pan_y = (0.5 - e) * 0.26

        crop_w = min(base.width, int(round(base.width / zoom)))
        crop_h = min(base.height, int(round(crop_w * (out_h / max(1, out_w)))))
        if crop_h > base.height:
            crop_h = base.height
            crop_w = min(base.width, int(round(crop_h * (out_w / max(1, out_h)))))

        max_dx = max(0, base.width - crop_w)
        max_dy = max(0, base.height - crop_h)
        left = int(round(max_dx * min(1.0, max(0.0, 0.5 + pan_x))))
        top = int(round(max_dy * min(1.0, max(0.0, 0.5 + pan_y))))
        frame = base.crop((left, top, left + crop_w, top + crop_h)).resize((out_w, out_h), Image.Resampling.LANCZOS)

        # Gentle fade-in over first 0.2s for smooth scene cuts
        if fi < int(eff_fps * 0.2):
            fade = 0.72 + 0.28 * (fi / max(1, int(eff_fps * 0.2)))
            frame = ImageEnhance.Brightness(frame).enhance(fade)

        fp = out_dir / f"frame_{fi:04d}.{ext}"
        if ext == "png":
            frame.save(fp, "PNG")
        else:
            frame.save(fp, "JPEG", quality=92)
        frame_paths.append(fp)

        if progress_callback and (fi % 12 == 0 or fi == total_frames - 1):
            progress_callback(fi + 1, total_frames)

    return frame_paths
