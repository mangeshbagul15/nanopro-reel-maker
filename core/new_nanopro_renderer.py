"""Strict New NanoPro renderer: one continuous 9:16 topic canvas only."""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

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


@lru_cache(maxsize=16)
def _reference_image(path: str) -> Image.Image | None:
    """Load a reference once per render and keep its pixels unchanged."""
    try:
        with Image.open(path) as source:
            return source.convert("RGB").copy()
    except (OSError, ValueError):
        return None


def _reference_canvas(reference: Image.Image, width: int, height: int, progress: float, focus: Dict[str, Any]) -> Image.Image:
    """Preserve the complete reference image over a softly blurred vertical fill."""
    source = reference.copy()
    source.thumbnail((width - 32, int(height * 0.66)), Image.Resampling.LANCZOS)
    backdrop = ImageOps.fit(reference, (width, height), method=Image.Resampling.BICUBIC, centering=(float(focus.get("x", .5)), float(focus.get("y", .5))))
    backdrop = backdrop.filter(ImageFilter.GaussianBlur(radius=max(8, int(width * .018))))
    canvas = backdrop.copy()
    shade = Image.new("RGBA", (width, height), (4, 12, 25, 108))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), shade).convert("RGB")
    x = (width - source.width) // 2
    y = int(height * (0.16 + 0.05 * (0.5 - 0.5 * math.cos(math.pi * progress))))
    canvas.paste(source, (x, y))
    return canvas


def _draw_motion_overlays(img: Image.Image, profile: str, progress: float, scene_idx: int, width: int, height: int) -> Image.Image:
    """Add visible component-level motion without altering the approved reference art."""
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cyan = (53, 225, 238, 220)
    violet = (167, 106, 255, 210)
    mint = (76, 231, 177, 210)
    amber = (255, 183, 76, 225)
    white = (236, 250, 255, 230)
    phase = (progress + scene_idx * 0.137) % 1.0

    def glow_dot(x: int, y: int, radius: int, color):
        glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((x - radius * 3, y - radius * 3, x + radius * 3, y + radius * 3), fill=(*color[:3], 90))
        glow = glow.filter(ImageFilter.GaussianBlur(max(4, radius * 2)))
        layer.alpha_composite(glow)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

    def pulse_path(points, color, width_px=5):
        draw.line(points, fill=(*color[:3], 125), width=max(2, width_px), joint="curve")
        idx = int(phase * (len(points) - 1))
        x, y = points[min(len(points) - 1, idx)]
        glow_dot(int(x), int(y), max(5, width_px + 2), color)

    left = int(width * 0.12)
    right = int(width * 0.88)
    mid = int(width * 0.50)
    top = int(height * 0.28)
    bottom = int(height * 0.66)
    profile = str(profile or "etl_signal")

    # Every scene has a moving data pulse and a camera-focus ring.
    pulse_path([(left, bottom), (int(width * .30), int(height * .57)), (mid, int(height * .49)), (right, top)], cyan, 5)
    pulse_path([(left, top), (int(width * .36), int(height * .35)), (mid, int(height * .49)), (right, bottom)], violet, 4)
    ring_r = int(width * (0.035 + 0.018 * (0.5 + 0.5 * math.sin(math.pi * 2 * phase))))
    draw.ellipse((mid - ring_r, int(height * .49) - ring_r, mid + ring_r, int(height * .49) + ring_r), outline=(*mint[:3], 190), width=4)

    if profile.startswith("bank_") or profile.startswith("sql_") or profile.startswith("key_") or profile.startswith("etl_") or profile.startswith("batch_"):
        # Component nodes, validation gates and floating record cards.
        for idx, (x_frac, y_frac, color) in enumerate(((.22, .40, cyan), (.50, .49, mint), (.78, .40, violet))):
            x, y = int(width * x_frac), int(height * y_frac)
            pulse = 1.0 + 0.12 * math.sin(math.pi * 2 * (phase + idx * .21))
            r = max(9, int(width * .012 * pulse))
            glow_dot(x, y, r, color)
            draw.rounded_rectangle((x - r * 2, y - r * 2, x + r * 2, y + r * 2), radius=r, outline=(*color[:3], 145), width=3)

        # Small records visibly travel along a lower conveyor route.
        for idx in range(4):
            t = (phase + idx * .24) % 1.0
            x = int(width * (.13 + .74 * t))
            y = int(height * (.74 + .025 * math.sin(t * math.pi * 2)))
            draw.rounded_rectangle((x - 20, y - 13, x + 20, y + 13), radius=7, fill=(*white[:3], 155), outline=(*cyan[:3], 210), width=3)
            draw.line((x - 10, y, x + 10, y), fill=(*violet[:3], 210), width=3)

    if profile in {"bank_acid", "key_primary", "key_foreign", "key_unique", "key_notnull", "key_numeric", "key_check", "validation", "release_gate", "batch_rows", "batch_amounts"}:
        x, y = int(width * .67), int(height * .57)
        draw.ellipse((x - 30, y - 30, x + 30, y + 30), outline=(*mint[:3], 230), width=6)
        draw.line((x - 15, y + 2, x - 2, y + 15), fill=(*mint[:3], 240), width=6)
        draw.line((x - 2, y + 15, x + 19, y - 16), fill=(*mint[:3], 240), width=6)

    if profile in {"bank_oltp", "bank_aggregate", "bank_warehouse", "sql_group", "sql_filter", "etl_watermark", "batch_process"}:
        # Moving vertical bars communicate aggregation / throughput.
        for idx in range(5):
            x = int(width * (.34 + idx * .065))
            bar_h = int(height * (.035 + .025 * (0.5 + 0.5 * math.sin(math.pi * 2 * (phase + idx * .17)))))
            y = int(height * .63)
            draw.rounded_rectangle((x, y - bar_h, x + 20, y), radius=5, fill=(*amber[:3], 190), outline=(*white[:3], 120), width=2)

    if profile in {"bank_reconcile", "etl_validate", "batch_logs", "batch_retry", "batch_eod", "sql_validate"}:
        x, y = int(width * .28), int(height * .66)
        draw.arc((x - 42, y - 42, x + 42, y + 42), start=35, end=325, fill=(*amber[:3], 225), width=5)
        draw.polygon([(x + 37, y - 16), (x + 48, y - 27), (x + 51, y - 7)], fill=(*amber[:3], 230))

    if profile in {"batch_sod", "batch_bod", "batch_eod", "timeline", "documentation"}:
        # Sequenced station lights make stage transitions obvious in the video.
        for idx, color in enumerate((cyan, mint, violet)):
            x = int(width * (.28 + idx * .22))
            y = int(height * .22)
            active = (phase + idx / 3.0) % 1.0 < .38
            draw.rounded_rectangle((x - 28, y - 18, x + 28, y + 18), radius=10, fill=(*color[:3], 170 if active else 70), outline=(*color[:3], 220), width=3)
            if active:
                glow_dot(x, y, 6, color)

    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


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
        reference_path = str(data.get("reference_asset") or "")
        reference = _reference_image(reference_path) if reference_path else None
        if reference is not None:
            img = _reference_canvas(reference, width, height, p, focus)
        else:
            img = Image.new("RGB", (width, height), (6, 15, 29))
            # Cohesive canvas gradient for the generic mode.
            for y in range(height):
                mix = y / max(1, height - 1)
                ImageDraw.Draw(img).line((0, y, width, y), fill=(7, int(17 + 14 * mix), int(34 + 23 * mix)))
        draw = ImageDraw.Draw(img)
        rail = int(width * 0.08)
        draw.rounded_rectangle((rail, int(height * .06), width - rail, int(height * .94)), radius=28, outline=(37, 72, 111), width=3)
        mode_label = "REFERENCE-LOCKED ETL EXPLAINER" if reference is not None else "NEW NANOPRO · AUTO TOPIC-MATCHED"
        draw.text((rail + 26, int(height * .085)), mode_label, font=small_font, fill=(125, 218, 225))
        draw.text((rail + 26, int(height * .125)), _fit(str(data.get("title") or "Topic flow"), 34), font=title_font, fill=(228, 241, 255))
        draw.text((rail + 26, int(height * .17)), _fit(str(data.get("subtitle") or "Continuous canvas"), 48), font=body_font, fill=(147, 178, 214))
        # Reference scenes keep the approved visual as the anchor while motion overlays
        # animate data pulses, nodes, records, checks, bars and stage transitions.
        if reference is not None:
            img = _draw_motion_overlays(img, str(data.get("motion_profile") or "etl_signal"), p, scene_idx, width, height)
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle((rail + 18, int(height * .72), width - rail - 18, int(height * .84)), radius=18, fill=(3, 12, 24), outline=(52, 127, 158), width=2)
            draw.text((rail + 42, int(height * .745)), _fit(str(data.get("title") or "ETL change"), 42), font=body_font, fill=(240, 250, 255))
            draw.text((rail + 42, int(height * .795)), _fit(str(data.get("subtitle") or "Controlled impact assessment"), 58), font=small_font, fill=(164, 218, 235))

        # Surrounding blocks stay visible but dimmed in the generic mode.
        if reference is not None:
            draw.text((rail + 26, int(height * .895)), f"Scene {scene_idx}/{total_scenes} · reference locked · camera zoom synced", font=small_font, fill=(104, 190, 210))
            target = out_dir / f"frame_{frame_no:05d}.{ext}"
            if ext == "jpg":
                img.save(target, quality=92)
            else:
                img.save(target)
            frames.append(target)
            continue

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
