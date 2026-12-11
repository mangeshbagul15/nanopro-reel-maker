"""Strict New NanoPro renderer: one continuous 9:16 topic canvas only."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont

from core.config import FORMAT_SPECS, OUTPUT_DIR


def _font(size: int, bold: bool = False):
    names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fit(text: str, limit: int = 24) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: max(1, limit - 1)] + "…"


def render_new_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    format_ratio: str = "9:16",
    fps: int = 30,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    scene_words: Optional[List[Dict[str, Any]]] = None,
) -> List[Path]:
    if format_ratio != "9:16":
        raise ValueError("New NanoPro renderer only supports its continuous 9:16 canvas")
    spec = FORMAT_SPECS["9:16"]
    width = int(round(spec["width"] * max(1.0, float(res_scale or 1.0))))
    height = int(round(spec["height"] * max(1.0, float(res_scale or 1.0))))
    duration = max(0.05, float(scene.get("audio_duration_sec") or scene.get("duration") or 1.0))
    count = max(2, round(duration * max(1, int(fps))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        old.unlink(missing_ok=True)
    ext = "png" if str(frame_ext).lower() == "png" else "jpg"
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    blocks = data.get("blocks") if isinstance(data.get("blocks"), list) else []
    labels = [str((b.get("label") if isinstance(b, dict) else b) or "").strip() for b in blocks]
    labels = [x for x in labels if x][:4] or [_fit(data.get("title") or "Topic", 24), "Flow", "Verify"]
    focus = scene.get("focus_coordinates") if isinstance(scene.get("focus_coordinates"), dict) else {"x": 0.5, "y": 0.5}
    fx = min(0.82, max(0.18, float(focus.get("x", 0.5))))
    fy = min(0.82, max(0.18, float(focus.get("y", 0.5))))
    zoom_a = float(scene.get("zoom_start", 1.0))
    zoom_b = float(scene.get("zoom_end", 1.06))
    title_font = _font(max(24, int(width * 0.032)), bold=True)
    body_font = _font(max(18, int(width * 0.022)))
    small_font = _font(max(14, int(width * 0.016)))
    frames: List[Path] = []
    for frame_no in range(count):
        p = frame_no / max(1, count - 1)
        zoom = zoom_a + (zoom_b - zoom_a) * (0.5 - 0.5 * math.cos(math.pi * p))
        img = Image.new("RGB", (width, height), (6, 15, 29))
        draw = ImageDraw.Draw(img)
        # Cohesive canvas gradient and rails; no scene-specific backdrop switching.
        for y in range(height):
            mix = y / max(1, height - 1)
            draw.line((0, y, width, y), fill=(7, int(17 + 14 * mix), int(34 + 23 * mix)))
        rail = int(width * 0.08)
        draw.rounded_rectangle((rail, int(height * .06), width - rail, int(height * .94)), radius=28, outline=(37, 72, 111), width=3)
        draw.text((rail + 26, int(height * .085)), "NEW NANOPRO · AUTO TOPIC-MATCHED", font=small_font, fill=(125, 178, 225))
        draw.text((rail + 26, int(height * .125)), _fit(str(data.get("title") or "Topic flow"), 34), font=title_font, fill=(228, 241, 255))
        draw.text((rail + 26, int(height * .17)), _fit(str(data.get("subtitle") or "Continuous canvas"), 48), font=body_font, fill=(147, 178, 214))
        # Surrounding blocks stay visible but dimmed.
        center_x, center_y = width * fx, height * (0.30 + 0.42 * fy)
        gap = width * 0.045
        block_w, block_h = width * 0.68, height * 0.105
        start_y = center_y - (len(labels) - 1) * (block_h + gap) / 2
        for idx, label in enumerate(labels):
            y = start_y + idx * (block_h + gap)
            is_focus = idx == (scene_idx - 1) % len(labels)
            alpha = 255 if is_focus else 70
            fill = (20, 126, 190) if is_focus else (18, 42, 66)
            outline = (95, 224, 255) if is_focus else (40, 76, 110)
            # Pillow RGB has no alpha compositing need here; dimmed colors express focus.
            draw.rounded_rectangle((center_x - block_w / 2, y - block_h / 2, center_x + block_w / 2, y + block_h / 2), radius=18, fill=fill, outline=outline, width=4 if is_focus else 2)
            draw.text((center_x, y - 12), _fit(label, 30), anchor="mm", font=body_font, fill=(238, 249, 255) if is_focus else (106, 132, 159))
            if idx < len(labels) - 1:
                draw.line((center_x, y + block_h / 2 + 5, center_x, y + block_h / 2 + gap - 5), fill=(66, 112, 155) if is_focus else (28, 53, 78), width=3)
        draw.text((rail + 26, int(height * .86)), f"Step {scene_idx}/{total_scenes}  ·  {zoom:.2f}×  ·  audio {duration:.2f}s", font=small_font, fill=(152, 193, 228))
        draw.text((rail + 26, int(height * .895)), "One focused block · surroundings softly dimmed · zoom synced to narration", font=small_font, fill=(104, 143, 180))
        target = out_dir / f"frame_{frame_no:05d}.{ext}"
        if ext == "jpg":
            img.save(target, quality=92)
        else:
            img.save(target)
        frames.append(target)
    return frames
