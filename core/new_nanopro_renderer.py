"""Topic-driven 9:16 renderer: each scene picks its own canvas archetype."""
from __future__ import annotations

import io
import hashlib
import json
import logging
import math
import re
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

try:
    import numpy as np
    _HAS_NUMPY = True
except Exception:
    _HAS_NUMPY = False

from core.config import FORMAT_SPECS, OUTPUT_DIR
from core.asset_selector import MOTION_PRIMITIVES
from core.public_hero_cards import choose_antv_template, choose_public_diagram, choose_public_hero, choose_public_icon
from core.hero_card_catalog import card_for_topic

_LOGGER = logging.getLogger(__name__)

try:
    import resvg_py
    _HAS_RESVG = True
except Exception:
    _HAS_RESVG = False

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
BASE_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
_DEFAULT_FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_WIN_FALLBACK_FONTS = (
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
)
_WIN_FALLBACK_REGULAR = (
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
)
_FONT_SCALE = 1.65


def _scaled_font_size(size: int, scale: float = _FONT_SCALE) -> int:
    """Grow design-size labels while keeping a readable absolute minimum."""
    return max(10, int(round(max(1, int(size)) * float(scale))))


# Only these manifest captions_ui families are bar/pill shaped. Square or
# multi-row components (kpi_stat, progress_ring, checklist, banners...) look
# broken when forced into the single caption bar, so they fall back to the
# plain drawn pill.
_CAPTION_BAR_FAMILIES = (
    "caption_card", "lower_third", "highlight_pill", "progress_bar", "tag_chip",
    "number_badge", "step_badge", "quote_card", "pro_tip",
    "follow_cta", "save_cta", "subscribe_cta",
)

# The topic canvas can render several structural archetypes (see ``_topic_canvas``).
# The flow tags every scene's ``layout`` with its own archetype, so the scene JSON
# records which structure/renderer a scene uses — not one fixed canvas id shared by
# all scenes.
TOPIC_CANVAS_LAYOUTS = frozenset({
    "pipeline", "timeline", "radar", "hub", "layers", "compare",
    "hero_alert_card", "split_vs_hook", "dag_flow_pipeline", "terminal_log_view",
    "step_timeline_card", "checklist_takeaway", "cta_summary_card",
})

# Presentation vocabulary consumed per scene via ``visual_data["style_variant"]``.
# Each entry is a frame/card/backdrop treatment — a layout treatment, never a
# topic or a named preset — so consecutive scenes never share one frame and a
# director note that asks for a "different style" visibly changes the reel's
# presentation. Unknown/absent values fall back to a scene-indexed cycle, so the
# renderer stays driven by the scene JSON rather than any fixed default.
STYLE_VARIANTS: tuple = ("rounded", "brackets", "underline", "panel")


@lru_cache(maxsize=256)
def _font(size: int, bold: bool = False, path: Optional[str] = None):
    """Load the manifest-selected font (``assets/<path>``) with cross-platform TrueType fallback."""
    names: List[str] = []
    if path:
        p = Path(str(path))
        names.append(str(p if p.is_absolute() else _ASSETS_DIR / p))
    names.append(_DEFAULT_FONT_BOLD if bold else _DEFAULT_FONT)
    names.append("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    names.extend(_WIN_FALLBACK_FONTS if bold else _WIN_FALLBACK_REGULAR)
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


@lru_cache(maxsize=128)
def _raster_svg(path: str, width: int, height: int, tint: Optional[str] = None, strip_text: bool = False) -> Optional[Image.Image]:
    """Rasterise a manifest asset SVG once per (path, size, tint, strip_text).

    ``strip_text`` removes the demo copy baked into manifest UI templates (e.g.
    "Dynamic Caption", "72%") so a component can serve as a clean backdrop
    instead of printing placeholder text over the real content.
    """
    if not _HAS_RESVG or not path:
        return None
    full = Path(path)
    if not full.is_absolute():
        full = _ASSETS_DIR / full
    try:
        text = full.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    if tint:
        text = text.replace("currentColor", tint)
        text = re.sub(
            r'\b(fill|stroke)\s*=\s*(["\'])(.*?)\2',
            lambda m: m.group(0) if m.group(3).strip().lower() in {"none", "transparent"} or m.group(3).strip().lower().startswith("url(") else f'{m.group(1)}="{tint}"',
            text,
        )
        if not re.search(r"\b(?:fill|stroke)\s*=", text):
            text = re.sub(r"<svg\b", f'<svg fill="{tint}"', text, count=1)
    elif tint is None:
        fn_low = Path(path).name.lower()
        is_multi = any(k in fn_low for k in ("logos_", "thesvg-color", "fluent-emoji-flat", "devicon"))
        is_mono = any(k in fn_low for k in ("simple-icons", "lucide_", "architecture_", "governance_", "api_", "coding_", "cdc_"))
        if is_mono and not is_multi:
            text = text.replace("currentColor", "#F1F5F9")
            if "fill=" not in text.lower():
                text = text.replace("<path ", '<path fill="#F1F5F9" ')
    if strip_text:
        text = re.sub(r"<g\b[^>]*>(?:(?!</g>).)*?<text\b[^>]*>.*?</text>\s*</g>", "", text, flags=re.DOTALL)
        text = re.sub(r"<text\b[^>]*>.*?</text>", "", text, flags=re.DOTALL)
        text = re.sub(r"<text\b[^>]*/>", "", text)
    try:
        png = resvg_py.svg_to_bytes(text, width=int(width), height=int(height))
        return Image.open(io.BytesIO(png)).convert("RGBA")
    except Exception:
        return None


def _scene_public_icon_path(visual_data: Mapping[str, Any], topic: str, scene_index: int) -> str:
    """Return a valid local SVG path for the topic-matched public scene icon."""
    candidate = str(visual_data.get("public_brand_icon_svg") or "").strip()
    if Path(candidate).suffix.lower() == ".svg" and Path(candidate).is_file():
        return candidate
    if "public_brand_icon_svg" in visual_data:
        return ""
    icon_query = " ".join(
        str(value or "") for value in (
            visual_data.get("title"), visual_data.get("subtitle"),
            visual_data.get("semantic_visual_brief"), topic,
        )
    ).strip() or topic
    selected = choose_public_icon(icon_query, max(0, int(scene_index)))
    path = str(selected.get("path") or "").strip()
    return path if Path(path).suffix.lower() == ".svg" and Path(path).is_file() else ""


def _local_hero_card(visual_data: Mapping[str, Any], topic: str, scene_index: int) -> Dict[str, Any]:
    """Resolve a reusable NanoPro hero card without leaving the repository."""
    card_id = str(visual_data.get("hero_card_id") or "").strip()
    if card_id:
        # 8502 direct-use cards are canonical JSON contracts under the
        # data-engineer catalog. Load the exact card without parsing all 20k
        # contracts into memory; the regular 2k runtime catalog remains the
        # backwards-compatible fallback.
        if card_id.startswith("np8502_"):
            direct_path = BASE_DIR / "assets" / "data-engineer-assets" / "hero_cards" / f"{card_id}.json"
            try:
                if direct_path.is_file():
                    payload = json.loads(direct_path.read_text(encoding="utf-8"))
                    if isinstance(payload, dict) and payload.get("id") == card_id:
                        return payload
            except (OSError, ValueError, TypeError):
                pass
        from core.hero_card_catalog import catalog
        hit = next((c for c in catalog() if str(c.get("id")) == card_id), None)
        if hit:
            return hit
    variation_seed = (
        visual_data.get("reel_seed")
        or visual_data.get("render_seed")
        or visual_data.get("variation_seed")
        or ""
    )
    # Native scenes use the topic catalog so a card from one domain cannot become
    # the universal visual for every reel. Explicit card IDs remain authoritative.
    catalog_query = " ".join(
        (
            str(visual_data.get("domain") or ""),
            str(topic or ""),
            str(visual_data.get("title") or ""),
        )
    )
    card = card_for_topic(
        catalog_query,
        max(0, int(scene_index) - 1),
        variation_seed=variation_seed,
    )
    if isinstance(card, dict) and card.get("id"):
        return card
    return {}


def _composite(img: Image.Image, art: Optional[Image.Image], alpha: int = 255) -> Image.Image:
    """Alpha-composite a prepared RGBA asset over an RGB canvas and return RGB."""
    if art is None:
        return img
    if alpha < 255:
        art = art.copy()
        art.putalpha(art.getchannel("A").point(lambda v: int(v * alpha / 255)))
    base = img.convert("RGBA")
    if art.size != base.size:
        art = ImageOps.fit(art, base.size, method=Image.Resampling.LANCZOS)
    base.alpha_composite(art)
    return base.convert("RGB")


def _is_light(rgb: tuple[int, int, int]) -> bool:
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) > 150


def _paste_scaled(img: Image.Image, art: Optional[Image.Image], cx: int, cy: int, target_w: Optional[int] = None, alpha: int = 255) -> Image.Image:
    """Scale an RGBA manifest asset to ``target_w`` and paste it centred on ``img``."""
    if art is None:
        return img
    art = art.convert("RGBA")
    if target_w and art.width != int(target_w):
        ratio = float(target_w) / max(1, art.width)
        art = art.resize((max(1, int(art.width * ratio)), max(1, int(art.height * ratio))), Image.Resampling.LANCZOS)
    if alpha < 255:
        art = art.copy()
        art.putalpha(art.getchannel("A").point(lambda v: int(v * alpha / 255)))
    base = img.convert("RGBA")
    base.alpha_composite(art, (int(cx - art.width / 2), int(cy - art.height / 2)))
    return base if img.mode == "RGBA" else base.convert("RGB")


def _draw_card_node_badge(
    img: Image.Image,
    label: str,
    cx: int,
    cy: int,
    size: int,
    ring_color: tuple[int, int, int],
    domain: str = "",
    allow_domain_fallback: bool = True,
) -> tuple[Image.Image, bool]:
    """Render one crisp Brand/Infrastructure SVG inside a frosted badge at (cx, cy)."""
    try:
        from core.asset_selector import match_node_icon_for_label

        hit = match_node_icon_for_label(label, domain if allow_domain_fallback else "")
    except Exception:
        hit = None
    if not hit or not hit.get("path"):
        return img, False
    art = _raster_svg(hit["path"], size, size, tint=None)
    if art is None:
        return img, False
    # Check if opaque icon pixels are dark-ink (e.g. Kafka, GitHub Octocat) so the circular pill uses bright silver-white backing
    opaque = [px[:3] for px in art.getdata() if px[3] > 64]
    if not opaque:
        return img, False
    avg_lum = sum((r + g + b) / 3.0 for r, g, b in opaque) / len(opaque)
    pill_fill = (232, 240, 250, 245) if avg_lum < 95 else (18, 28, 48, 235)
    r = size // 2 + 5
    base = img.convert("RGBA")
    d = ImageDraw.Draw(base, "RGBA")
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=pill_fill, outline=(*ring_color, 220), width=2)
    out = _paste_scaled(base, art, cx, cy, target_w=size, alpha=250)
    return (out if img.mode == "RGBA" else out.convert("RGB")), True


def _fit(text: str, limit: int = 24) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: max(1, limit - 1)] + "…"


def _fit_pixels(draw: ImageDraw.ImageDraw, text: str, font_obj: Any, max_width: int, max_chars: int = 120) -> str:
    """Trim to both a character and measured-pixel bound for safe-zone text."""
    value = _fit(text, max_chars)
    while value and draw.textlength(value, font=font_obj) > max_width and len(value) > 2:
        value = value[:-2].rstrip() + "…"
    if value and draw.textlength(value, font=font_obj) > max_width:
        return ""
    return value


def _wrap(text: str, max_chars: int, max_lines: int = 2) -> List[str]:
    """Wrap ``text`` into at most ``max_lines`` lines of about ``max_chars``."""
    raw_words = str(text or "").split()
    max_chars = max(3, int(max_chars))
    words: List[str] = []
    for w in raw_words:
        if len(w) > max_chars and "-" in w and not w.startswith("-"):
            parts = [p for p in w.split("-") if p]
            for pi, p in enumerate(parts):
                words.append(f"{p}-" if pi < len(parts) - 1 else p)
        else:
            words.append(w)
    if not words:
        return [""]
    lines: List[str] = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current = f"{current} {word}"
        else:
            lines.append(current)
            current = word
    lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _fit(f"{lines[-1]} …", max_chars)
    return lines


def _fit_text_block(
    draw: ImageDraw.ImageDraw,
    font_factory: Any,
    text: str,
    size_hi: int,
    max_width: int,
    max_height: int,
    max_lines: int = 2,
    scale: float = _FONT_SCALE,
) -> tuple[List[str], Any, int, int]:
    """Choose the largest scaled font whose wrapped lines fit both box axes."""
    max_width = max(24, int(max_width))
    max_height = max(12, int(max_height))
    start_size = max(6, int(size_hi))
    for raw_size in range(start_size, 5, -1):
        font_obj = font_factory(raw_size, True)
        pixel_size = _scaled_font_size(raw_size, scale)
        char_limit = max(4, int(max_width / max(1.0, pixel_size * 0.58)))
        lines = _wrap(text, char_limit, max_lines)
        lines = [_fit_pixels(draw, line, font_obj, max_width, 120) for line in lines]
        line_height = max(10, int(round(pixel_size * 1.16)))
        if (
            len(lines) * line_height <= max_height
            and all(not line or draw.textlength(line, font=font_obj) <= max_width for line in lines)
        ):
            return lines, font_obj, line_height, raw_size

    # A very short box must never force text outside its shape; blank it rather
    # than drawing a clipped line over adjacent scene content.
    font_obj = font_factory(6, True)
    pixel_size = _scaled_font_size(6, scale)
    line_height = max(10, int(round(pixel_size * 1.16)))
    lines = [_fit_pixels(draw, line, font_obj, max_width, 120) for line in _wrap(text, max(4, int(max_width / (pixel_size * 0.58))), 1)]
    if line_height > max_height:
        lines = [""]
    return lines, font_obj, line_height, 6


def _hex_rgb(value: Any, fallback: tuple[int, int, int] = (56, 189, 248)) -> tuple[int, int, int]:
    text = str(value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return fallback
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except ValueError:
        return fallback


def _shade(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(channel * factor))) for channel in color)


def _blend(bg: tuple[int, int, int], fg: tuple[int, int, int], ratio: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, float(ratio)))
    return (
        int(bg[0] + (fg[0] - bg[0]) * t),
        int(bg[1] + (fg[1] - bg[1]) * t),
        int(bg[2] + (fg[2] - bg[2]) * t),
    )


@lru_cache(maxsize=48)
def _glow_sprite(radius: int, color: tuple[int, int, int], alpha: int = 210) -> Image.Image:
    r = max(2, int(radius))
    pad = r * 3
    size = pad * 2 + 1
    spr = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spr)
    sd.ellipse((pad - r * 2, pad - r * 2, pad + r * 2, pad + r * 2), fill=(*color, 72))
    spr = spr.filter(ImageFilter.GaussianBlur(max(2, r)))
    sd = ImageDraw.Draw(spr)
    sd.ellipse((pad - r, pad - r, pad + r, pad + r), fill=(*color, alpha))
    return spr


@lru_cache(maxsize=16)
def _static_scene_bg(
    width: int,
    height: int,
    bg0: tuple[int, int, int],
    bg1: tuple[int, int, int],
    a1: tuple[int, int, int],
    a2: tuple[int, int, int],
    bg_asset: Optional[str],
    motion_asset: Optional[str],
    scene_visual_asset: Optional[str] = None,
    hero_card_asset: Optional[str] = None,
) -> Image.Image:
    """Pre-compute the static vertical gradient, ambient glow and stripped SVG art once per scene."""
    if _HAS_NUMPY:
        grad = np.linspace(bg0, bg1, height, dtype=np.float32)
        arr = np.broadcast_to(grad[:, None, :], (height, width, 3)).astype(np.uint8)
        img = Image.fromarray(arr, mode="RGB")
    else:
        img = Image.new("RGB", (width, height), bg0)
        d = ImageDraw.Draw(img)
        for y in range(height):
            t = y / max(1, height - 1)
            d.line((0, y, width, y), fill=tuple(int(bg0[i] + (bg1[i] - bg0[i]) * t) for i in range(3)))

    glow_w, glow_h = max(64, width // 4), max(64, height // 4)
    glow = Image.new("RGBA", (glow_w, glow_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-int(glow_w * .28), -int(glow_h * .08), int(glow_w * .82), int(glow_h * .44)), fill=(*a1, 30))
    gd.ellipse((int(glow_w * .34), int(glow_h * .52), int(glow_w * 1.32), int(glow_h * 1.06)), fill=(*a2, 24))
    glow = glow.filter(ImageFilter.GaussianBlur(max(6, int(glow_w * .11))))
    glow_full = glow.resize((width, height), Image.Resampling.BILINEAR)
    img = Image.alpha_composite(img.convert("RGBA"), glow_full).convert("RGB")
    if bg_asset:
        img = _composite(img, _raster_svg(bg_asset, width, height, strip_text=True), alpha=155)
    if motion_asset:
        img = _composite(img, _raster_svg(motion_asset, width, height, strip_text=True), alpha=14)
    if scene_visual_asset:
        img = _composite(img, _raster_svg(scene_visual_asset, width, height, strip_text=True), alpha=12)
    if hero_card_asset:
        img = _composite(img, _raster_svg(hero_card_asset, width, height, strip_text=True), alpha=72)
    return img


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _apply_scene_motion(
    img: Image.Image,
    profile: str,
    accents: tuple[tuple[int, int, int], ...],
    progress: float,
    scene_idx: int,
    width: int,
    height: int,
) -> Image.Image:
    """Draw an animated, per-scene motion overlay for one topic scene.

    ``profile`` is the scene's own motion primitive (derived in the flow from the
    manifest motion asset), so consecutive scenes move differently instead of
    sharing one default. Each primitive is a generic effect — the phase also
    depends on the scene index — and no topic is ever referenced.
    """
    primitive = str(profile or MOTION_PRIMITIVES[0])
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    phase = (float(progress) + scene_idx * 0.137) % 1.0
    palette = list(accents) or [(56, 189, 248), (168, 85, 247), (34, 211, 238)]
    a1 = palette[0]
    a2 = palette[1 % len(palette)]
    a3 = palette[2 % len(palette)]

    def glow_dot(x: int, y: int, radius: int, color: tuple[int, int, int], alpha: int = 210) -> None:
        spr = _glow_sprite(radius, color, alpha)
        sw, sh = spr.size
        layer.alpha_composite(spr, (int(x - sw // 2), int(y - sh // 2)))

    if primitive == "flow":
        for i in range(3):
            t = (phase + i * 0.33) % 1.0
            glow_dot(int(width * (0.10 + 0.80 * t)), int(height * (0.30 + i * 0.06)),
                     max(7, int(width * .008)), (a1, a2, a3)[i % 3])
    elif primitive == "sweep":
        t = phase if scene_idx % 2 == 0 else 1.0 - phase
        lead = int(width * (0.14 + 0.72 * t))
        band = max(12, int(width * .06))
        qw, qh = max(32, width // 4), max(32, height // 4)
        ql, qb = max(2, lead // 4), max(2, band // 4)
        curtain = Image.new("RGBA", (qw, qh), (0, 0, 0, 0))
        cd = ImageDraw.Draw(curtain)
        cd.ellipse((ql - qb * 2, int(qh * 0.12), ql + qb * 2, int(qh * 0.88)), fill=(*a1, 18))
        curtain = curtain.filter(ImageFilter.GaussianBlur(max(4, qb)))
        layer.alpha_composite(curtain.resize((width, height), Image.Resampling.BILINEAR))
    elif primitive == "orbit":
        cx, cy = width // 2, int(height * 0.42)
        for i in range(4):
            rr = int(width * (0.16 + 0.05 * i))
            ang = 2 * math.pi * (phase + i * 0.25)
            glow_dot(cx + int(rr * math.cos(ang)), cy + int(rr * math.sin(ang) * 0.6),
                     max(6, int(width * .006)), (a1, a2, a3, a1)[i])
    elif primitive == "ripple":
        # Travelling wave bands (horizontal light ripples) rather than concentric
        # circles, so no motion primitive can ever render the old radar look.
        for k in range(4):
            yy = int(height * ((phase + k / 4) % 1.0))
            amp = int(height * 0.02)
            pts = [(x, yy + int(amp * math.sin(2 * math.pi * (x / max(1, width) * 2 + phase + k))))
                   for x in range(0, width + 1, max(8, width // 40))]
            draw.line(pts, fill=(*a2, max(0, 150 - k * 22)), width=3, joint="curve")
    elif primitive == "grid":
        step = max(48, width // 9)
        for gx in range(step, width, step):
            for gy in range(step, height, step):
                if (gx // step + gy // step) % 2:
                    continue
                tw = 0.5 + 0.5 * math.sin(2 * math.pi * (phase + (gx + gy) / (width * 2)))
                r = max(2, int(width * .004 * tw))
                draw.ellipse((gx - r, gy - r, gx + r, gy + r), fill=(*a1, 90))
    elif primitive == "bars":
        base = int(height * 0.62)
        for i in range(9):
            bar_h = int(height * (0.03 + 0.09 * (0.5 + 0.5 * math.sin(2 * math.pi * (phase + i * 0.14)))))
            x = int(width * (0.20 + i * 0.07))
            draw.rounded_rectangle((x, base - bar_h, x + int(width * .03), base), radius=6, fill=(*a2, 120), outline=(*a3, 150), width=2)
    else:  # particles
        for i in range(14):
            seed = (i * 2654435761) % 1000 / 1000.0
            x = int(width * ((seed + phase * 0.3) % 1.0))
            y = int(height * (0.22 + 0.5 * ((seed * 7 % 1.0 + phase * (0.2 + seed * 0.3)) % 1.0)))
            r = max(2, int(width * (0.003 + 0.003 * seed)))
            draw.ellipse((x - r, y - r, x + r, y + r), fill=(*a1, 110))

    out = Image.alpha_composite(img.convert("RGBA"), layer)
    return out if img.mode == "RGBA" else out.convert("RGB")


def _scene_data_flow(scene: Dict[str, Any], labels: List[str]) -> Dict[str, Any]:
    """Use bounded Director topology when valid, else infer a safe illustrative graph."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    supplied = vd.get("data_flow") if isinstance(vd.get("data_flow"), dict) else {}
    nodes = [n for n in supplied.get("nodes", []) if isinstance(n, dict)][:6]
    edges = [e for e in supplied.get("edges", []) if isinstance(e, dict)][:10]
    ids = {str(n.get("id")) for n in nodes}
    edges = [e for e in edges if str(e.get("from")) in ids and str(e.get("to")) in ids]
    if nodes and edges:
        return {"nodes": nodes, "edges": edges}
    probe = " ".join((str(vd.get("topic") or ""), str(vd.get("title") or ""), str(vd.get("subtitle") or ""), str(scene.get("narration") or ""))).lower()
    if any(k in probe for k in ("medallion", "bronze", "silver", "gold")):
        names = ["Raw · Bronze", "Clean · Silver", "Business · Gold"]
        payloads = ["Raw JSON / CSV", "Cleaned · typed", "Aggregated · business-ready"]
        graph_nodes = [{"id": f"layer-{i}", "label": names[i], "payload": payloads[i], "role": "layer", "state": "active", "column": i, "lane": 0} for i in range(3)]
        graph_edges = [{"from": "layer-0", "to": "layer-1", "kind": "layer"}, {"from": "layer-1", "to": "layer-2", "kind": "layer"}]
    elif any(k in probe for k in ("fan-out", "fan out", "parallel", "branch", "concurrent")):
        graph_nodes = [
            {"id": "source", "label": labels[0] if labels else "Source", "role": "source", "state": "active", "column": 0, "lane": 0},
            {"id": "branch-a", "label": labels[1] if len(labels)>1 else "Branch A", "role": "task", "state": "success", "column": 1, "lane": -1},
            {"id": "branch-b", "label": labels[2] if len(labels)>2 else "Branch B", "role": "task", "state": "success", "column": 1, "lane": 1},
            {"id": "join", "label": "Join", "role": "join", "state": "active", "column": 2, "lane": 0},
            {"id": "sink", "label": labels[-1] if labels else "Sink", "role": "sink", "state": "success", "column": 3, "lane": 0},
        ]
        graph_edges = [{"from":"source","to":"branch-a","kind":"fan_out"},{"from":"source","to":"branch-b","kind":"fan_out"},{"from":"branch-a","to":"join","kind":"fan_in"},{"from":"branch-b","to":"join","kind":"fan_in"},{"from":"join","to":"sink","kind":"data"}]
    elif (
        any(k in probe for k in ("dlq", "dead letter", "quarantine", "corrupt record", "schema mismatch"))
        or ("dead-letter" in probe and not any(k in probe for k in ("retry", "fallback", "failure", "error")))
    ):
        graph_nodes = [
            {"id":"source","label":labels[0] if labels else "Ingest","role":"source","state":"active","column":0,"lane":0},
            {"id":"validator","label":"Validate","role":"transform","state":"warning","column":1,"lane":0},
            {"id":"clean","label":"Clean records","role":"sink","state":"success","column":2,"lane":-1},
            {"id":"dlq","label":"DLQ / Quarantine","role":"dead_letter","state":"quarantine","column":2,"lane":1},
            {"id":"sink","label":labels[-1] if labels else "Warehouse","role":"sink","state":"active","column":3,"lane":-1},
        ]
        graph_edges = [
            {"from":"source","to":"validator","kind":"data"},
            {"from":"validator","to":"clean","kind":"clean"},
            {"from":"clean","to":"sink","kind":"data"},
            {"from":"validator","to":"dlq","kind":"quarantine"},
        ]
    elif any(k in probe for k in ("retry", "fallback", "failure", "error")):
        graph_nodes = [
            {"id":"source","label":labels[0] if labels else "Source","role":"source","state":"success","column":0,"lane":0},
            {"id":"transform","label":labels[1] if len(labels)>1 else "Transform","role":"transform","state":"failed","column":1,"lane":0},
            {"id":"retry","label":"Retry","role":"retry","state":"warning","column":2,"lane":-1},
            {"id":"fallback","label":"Safe fallback","role":"dead_letter","state":"warning","column":2,"lane":1},
            {"id":"sink","label":labels[-1] if labels else "Sink","role":"sink","state":"active","column":3,"lane":0},
        ]
        graph_edges = [{"from":"source","to":"transform","kind":"data"},{"from":"transform","to":"retry","kind":"retry"},{"from":"retry","to":"transform","kind":"retry"},{"from":"transform","to":"fallback","kind":"fallback"},{"from":"fallback","to":"sink","kind":"dead_letter"}]
    else:
        chosen = (labels or ["Source", "Transform", "Sink"])[:4]
        graph_nodes = [{"id":f"node-{i}","label":label,"role":"source" if i==0 else ("sink" if i==len(chosen)-1 else "transform"),"state":"active" if i==0 else "success","column":i,"lane":0} for i,label in enumerate(chosen)]
        graph_edges = [{"from":f"node-{i}","to":f"node-{i+1}","kind":"data"} for i in range(len(chosen)-1)]
    return {"nodes": graph_nodes, "edges": graph_edges}


def _apply_focal_spotlight(img: Image.Image, target: Dict[str, Any], width: int, height: int) -> Image.Image:
    """Softly vignette only the outer stage edge at 1/4 resolution so non-focal content remains readable."""
    x = max(.08, min(.92, float(target.get("x", .5))))
    y = max(.22, min(.75, float(target.get("y", .48))))
    qw, qh = max(32, width // 4), max(32, height // 4)
    mask = Image.new("L", (qw, qh), 0)
    md = ImageDraw.Draw(mask)
    y0, y1 = int(qh * .19), int(qh * .79)
    md.rectangle((0, y0, qw, y1), fill=42)
    radius_x, radius_y = int(qw * .36), int(qh * .22)
    md.ellipse((int(qw * x) - radius_x, int(qh * y) - radius_y, int(qw * x) + radius_x, int(qh * y) + radius_y), fill=0)
    mask = mask.filter(ImageFilter.GaussianBlur(max(2, int(qw * .05))))
    alpha_full = mask.resize((width, height), Image.Resampling.BILINEAR)
    overlay = Image.new("RGBA", (width, height), (3, 8, 18, 0))
    overlay.putalpha(alpha_full)
    out = Image.alpha_composite(img.convert("RGBA"), overlay)
    return out if img.mode == "RGBA" else out.convert("RGB")


def _draw_active_callout(img: Image.Image, beat: Dict[str, Any], target: Dict[str, Any], accent: tuple[int, int, int], elapsed: float, duration: float) -> Image.Image:
    """Draw a compact status chip inside the stage top-right margin without slicing diagram text."""
    text = str(beat.get("callout_text") or "").strip()
    if not text:
        return img
    width, height = img.size
    start = float(beat.get("start_sec", 0.0)); end = max(start + .01, float(beat.get("end_sec", 1.0)))
    local = max(0.0, min(1.0, (elapsed - start) / max(.05, end - start)))
    alpha = int(245 * min(1.0, local / .16 if local else .18))
    draw_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(draw_layer)
    box_w, box_h = int(width * .56), int(height * .044)
    box_x = width - int(width * .09) - box_w
    box_y = int(height * .206)
    d.rounded_rectangle((box_x, box_y, box_x + box_w, box_y + box_h), radius=12, fill=(9, 17, 30, int(alpha * .92)), outline=(*accent, alpha), width=2)
    fnt = _font(max(14, int(width * .0155)), bold=True)
    callout_label = _fit_pixels(d, text, fnt, box_w - 104, 30)
    d.text((box_x + 16, box_y + box_h // 2), callout_label, anchor="lm", font=fnt, fill=(242, 248, 255, alpha))
    action = str(beat.get("action") or "").lower()
    status = "VERIFIED" if action in {"verify", "verified"} else ("RETRY" if action in {"warn", "retry", "error"} else "ACTIVE")
    d.text((box_x + box_w - 14, box_y + box_h // 2), status, anchor="rm", font=_font(max(11, int(width * .0115)), True), fill=(*accent, alpha))
    d.rectangle((box_x + 12, box_y + box_h - 4, box_x + 12 + int((box_w - 24) * max(0.08, min(1.0, local))), box_y + box_h - 2), fill=(*accent, alpha))
    out = Image.alpha_composite(img.convert("RGBA"), draw_layer)
    return out if img.mode == "RGBA" else out.convert("RGB")


def _draw_semantic_widgets(
    img: Image.Image,
    scene: Dict[str, Any],
    width: int,
    height: int,
    font_fn: Any,
    accents: tuple[tuple[int, int, int], ...],
    muted: tuple[int, int, int],
    progress: float,
    active_step: int,
) -> Image.Image:
    """Draw compact, topic-aware widgets without replacing the main composition.

    These are intentionally data-driven overlays: a director can provide a
    ``semantic_visual`` block, while a safe keyword fallback keeps older plans
    useful. They make SQL, cache, recovery, and validation scenes read as real
    technical systems instead of a single generic card.
    """
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    semantic = vd.get("semantic_visual") if isinstance(vd.get("semantic_visual"), dict) else {}
    probe = " ".join(str(vd.get(k) or "") for k in ("topic", "title", "subtitle", "code_line" )).lower()
    mode = str(semantic.get("mode") or "")
    if not mode:
        if any(k in probe for k in ("index", "sql", "query", "join", "partition", "lineage")):
            mode = "sql_lineage"
        elif any(k in probe for k in ("cache", "snapshot", "hit", "miss")):
            mode = "cache"
        elif any(k in probe for k in ("dead letter", "dlq", "quarantine", "corrupt record")):
            mode = "dlq"
        elif any(k in probe for k in ("watermark", "incremental", "cursor", "delta load")):
            mode = "watermark"
        elif any(k in probe for k in ("scd", "slowly changing", "is_current", "versioning")):
            mode = "scd2"
        elif any(k in probe for k in ("autoscale", "auto-scale", "scale up", "warehouse size", "resource spike")):
            mode = "scaling"
        elif any(k in probe for k in ("rate limit", "429", "circuit breaker", "backoff")):
            mode = "rate_limit"
        elif any(k in probe for k in ("retry", "fallback", "failure", "error", "outage")):
            mode = "recovery"
        elif any(k in probe for k in ("schema", "validate", "null", "reconcile", "quality")):
            mode = "validation"
    if not mode:
        return img
    cards = semantic.get("cards") if isinstance(semantic.get("cards"), list) else None
    if not cards:
        cards = {
            "sql_lineage": ["orders.amount", "INDEX SEEK", "fact.amount"],
            "cache": ["REQUEST", "CACHE HIT", "ORIGIN FALLBACK"],
            "recovery": ["TRANSFORM", "RETRY", "SAFE FALLBACK"],
            "validation": ["NULL CHECK", "TYPE CAST", "ROW COUNT ✓"],
            "dlq": ["CLEAN RECORDS", "MAIN PIPELINE", "DLQ / QUARANTINE"],
            "watermark": ["last_watermark", "NEW DELTA", "INCREMENTAL LOAD"],
            "scd2": ["OLD VERSION · FALSE", "END DATE", "NEW VERSION · TRUE"],
            "scaling": ["WAREHOUSE XS", "AUTO-SCALE M", "SCALE DOWN"],
            "rate_limit": ["429 TOO MANY", "BACKOFF 1→2→4s", "CIRCUIT CLOSED"],
        }.get(mode, [])
    cards = [str(x)[:22] for x in cards[:4] if str(x).strip()]
    if not cards:
        return img
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, x1 = int(width * .10), int(width * .90)
    y = int(height * .578)
    gap = max(8, int(width * .018))
    card_w = max(50, (x1 - x0 - gap * (len(cards) - 1)) // len(cards))
    palette = accents or ((56, 189, 248), (168, 85, 247), (34, 211, 238))
    for idx, label in enumerate(cards):
        cx = x0 + idx * (card_w + gap)
        focused = idx == (active_step % len(cards))
        color = (248, 113, 113) if mode == "recovery" and idx == 1 else palette[idx % len(palette)]
        alpha = 225 if focused else 105
        fill = (*(_shade(color, .26 if focused else .12)), 220 if focused else 145)
        d.rounded_rectangle((cx, y, cx + card_w, y + int(height * .052)), radius=12, fill=fill, outline=(*color, alpha), width=3 if focused else 1)
        d.text(((cx + cx + card_w) // 2, y + int(height * .026)), _fit(label, 20), anchor="mm", font=font_fn(max(10, int(width * .0105)), focused), fill=(*((240, 248, 255) if focused else muted), alpha))
        if idx < len(cards) - 1:
            lx = cx + card_w + 2
            rx = cx + card_w + gap - 2
            d.line((lx, y + int(height * .026), rx, y + int(height * .026)), fill=(*color, 135), width=max(2, int(width * .0025)))
            packet = (progress * 1.4 + idx * .23) % 1.0
            px = int(lx + (rx - lx) * packet)
            d.ellipse((px - 4, y + int(height * .026) - 4, px + 4, y + int(height * .026) + 4), fill=(*color, 230))
    if mode == "sql_lineage":
        d.text((x0, y - int(height * .014)), "COLUMN LINEAGE · EXECUTION PATH", font=font_fn(max(9, int(width * .009)), True), fill=(*palette[0], 210))
    elif mode == "cache":
        d.text((x0, y - int(height * .014)), "CACHE ROUTE · HIT / MISS", font=font_fn(max(9, int(width * .009)), True), fill=(*palette[0], 210))
    elif mode == "recovery":
        d.text((x0, y - int(height * .014)), "RELIABILITY · RETRY / FALLBACK", font=font_fn(max(9, int(width * .009)), True), fill=(248, 191, 36, 220))
    elif mode == "dlq":
        d.text((x0, y - int(height * .014)), "DATA ROUTING · CLEAN / QUARANTINE", font=font_fn(max(9, int(width * .009)), True), fill=(248, 191, 36, 220))
    elif mode == "watermark":
        d.text((x0, y - int(height * .014)), "INCREMENTAL CURSOR · DELTA ONLY", font=font_fn(max(9, int(width * .009)), True), fill=(*palette[0], 210))
    elif mode == "scd2":
        d.text((x0, y - int(height * .014)), "DIMENSION HISTORY · SCD TYPE 2", font=font_fn(max(9, int(width * .009)), True), fill=(*palette[1], 220))
    elif mode == "scaling":
        d.text((x0, y - int(height * .014)), "COMPUTE ELASTICITY · SCALE / SUSPEND", font=font_fn(max(9, int(width * .009)), True), fill=(*palette[0], 210))
    elif mode == "rate_limit":
        d.text((x0, y - int(height * .014)), "API PROTECTION · BACKOFF / CIRCUIT", font=font_fn(max(9, int(width * .009)), True), fill=(248, 191, 36, 220))
    else:
        d.text((x0, y - int(height * .014)), "DATA QUALITY · VALIDATION GATES", font=font_fn(max(9, int(width * .009)), True), fill=(*palette[0], 210))
    out = Image.alpha_composite(img.convert("RGBA"), layer)
    return out if img.mode == "RGBA" else out.convert("RGB")


_CODE_KEYWORDS = frozenset({
    "SELECT", "FROM", "WHERE", "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "ON",
    "GROUP", "BY", "ORDER", "HAVING", "LIMIT", "CREATE", "INDEX", "TABLE", "VIEW",
    "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE", "WITH", "AS", "AND",
    "OR", "NOT", "IN", "IS", "NULL", "CASE", "WHEN", "THEN", "ELSE", "END",
    "COUNT", "SUM", "AVG", "MIN", "MAX", "DISTINCT", "OVER", "PARTITION",
    "DEF", "IMPORT", "RETURN", "FOR", "IF", "ELIF", "ASYNC", "AWAIT",
    "TRY", "EXCEPT", "RAISE", "CLASS", "TRUE", "FALSE", "NONE", "LAMBDA",
})
_SYNTAX_TOKEN_RE = re.compile(r"('[^']*'|\"[^\"]*\"|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b|\s+|.)")
_CODE_DETECT_RE = re.compile(
    r"(?:\b(?:select|from|where|create|index|join|group\s+by|order\s+by|def|import|return|async|await)\b|[;{}()])",
    re.IGNORECASE,
)
_METRIC_TOKEN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|sec|s|x|%|gb|mb|kb|k|m|rows?)?\b", re.IGNORECASE)


def _has_real_code(code_snip: str) -> bool:
    text = str(code_snip or "").strip()
    return bool(text and _CODE_DETECT_RE.search(text))


def _format_code_lines(raw_code: str, domain: str = "") -> tuple[str, List[str]]:
    """Split a concise SQL/Python/config snippet into readable numbered lines."""
    text = str(raw_code or "").strip() or "SELECT key, COUNT(*) FROM events WHERE status='OK' GROUP BY key"
    low = f" {text.lower()} "
    if any(k in low for k in (" def ", " import ", " return ", " async ", " elif ", "lambda ")):
        filename = "pipeline.py"
    elif any(k in low for k in (" select ", " create ", " from ", " where ", " join ", " insert ", " with ")):
        filename = "query.sql"
    elif str(domain or "").lower() == "python":
        filename = "pipeline.py"
    elif str(domain or "").lower() == "databases":
        filename = "query.sql"
    else:
        filename = "snippet.cfg"

    raw_parts: List[str] = []
    for chunk in text.replace("\\n", "\n").splitlines():
        for stmt in chunk.split(";"):
            cleaned = stmt.strip()
            if cleaned:
                raw_parts.append(cleaned + (";" if filename.endswith(".sql") and ";" in text else ""))
    if len(raw_parts) == 1 and len(raw_parts[0]) > 34:
        expanded = re.sub(
            r"\s+\b(FROM|WHERE|GROUP BY|ORDER BY|HAVING|INNER JOIN|LEFT JOIN|JOIN|ON|LIMIT|SET|VALUES|AND|return)\b",
            r"\n\1",
            raw_parts[0],
            flags=re.IGNORECASE,
        )
        raw_parts = [ln.strip() for ln in expanded.splitlines() if ln.strip()]
    wrapped_parts: List[str] = []
    for line in raw_parts:
        if len(line) <= 34:
            wrapped_parts.append(line)
        else:
            wrapped_parts.extend(_wrap(line, 34, 2))
    return filename, (wrapped_parts[:6] or [text])


_STYLE_3D_CTX: ContextVar[str] = ContextVar("_STYLE_3D_CTX", default="claymorphism")


@lru_cache(maxsize=256)
def _clay_card_patch(
    w: int,
    h: int,
    fill_rgb: tuple[int, int, int],
    rim_rgb: tuple[int, int, int],
    depth_rgb: tuple[int, int, int],
    radius: int,
    depth: int,
    shadow_blur: int,
    fam: str,
) -> tuple[Image.Image, int, int]:
    """Pre-render a cropped 3D card patch (shadow + extrusion + glaze) for fast per-frame compositing."""
    blur_r = max(2, shadow_blur)
    pad = blur_r * 2 + 6
    extra_bot = depth + 14 + pad
    cw = w + pad * 2 + 6
    ch = h + pad + extra_bot
    rx0, ry0 = pad, pad
    rx1, ry1 = rx0 + w, ry0 + h

    if fam == "cyberpunk_3d":
        radius = min(14, radius)
        fill_alpha, rim_alpha, glare_alpha, edge_w = 246, 215, 28, 2
    elif fam == "glassmorphism":
        fill_alpha, rim_alpha, glare_alpha, edge_w = 188, 178, 36, 2
        rim_rgb = _blend(rim_rgb, (240, 248, 255), 0.45)
    elif fam == "vinyl_toy":
        fill_alpha, rim_alpha, glare_alpha, edge_w = 252, 195, 52, 2
    else:
        fill_alpha, rim_alpha, glare_alpha, edge_w = 252, 145, 20, 2

    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        (rx0 + 3, ry0 + depth + 6, rx1 + 3, ry1 + depth + 12), radius=radius, fill=(0, 0, 0, 140)
    )
    sh = sh.filter(ImageFilter.GaussianBlur(blur_r))

    d = ImageDraw.Draw(sh, "RGBA")
    if fam != "glassmorphism":
        d.rounded_rectangle((rx0, ry0 + depth, rx1, ry1 + depth), radius=radius, fill=(*depth_rgb, 245))
    d.rounded_rectangle((rx0, ry0, rx1, ry1), radius=radius, fill=(*fill_rgb, fill_alpha), outline=(*rim_rgb, rim_alpha), width=edge_w)

    hl = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle(
        (rx0 + 6, ry0 + 4, rx1 - 6, min(ry1 - 4, ry0 + 24)), radius=max(6, radius - 6), fill=(255, 255, 255, glare_alpha)
    )
    hl = hl.filter(ImageFilter.GaussianBlur(3))
    sh.alpha_composite(hl)
    return sh, pad, pad


def _clay_card(
    img: Image.Image,
    box: tuple[int, int, int, int],
    fill_rgb: tuple[int, int, int],
    rim_rgb: tuple[int, int, int],
    depth_rgb: tuple[int, int, int],
    radius: int = 24,
    depth: int = 10,
    shadow_blur: int = 14,
) -> Image.Image:
    """Draw a 3D panel adapted to claymorphism, vinyl_toy, cyberpunk_3d, or glassmorphism."""
    x0, y0, x1, y1 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return img
    fam = _STYLE_3D_CTX.get()
    patch, off_x, off_y = _clay_card_patch(
        x1 - x0, y1 - y0, tuple(fill_rgb), tuple(rim_rgb), tuple(depth_rgb),
        int(radius), int(depth), int(shadow_blur), fam,
    )
    base = img if img.mode == "RGBA" else img.convert("RGBA")
    dest_x, dest_y = x0 - off_x, y0 - off_y
    if dest_x >= 0 and dest_y >= 0 and dest_x + patch.width <= base.width and dest_y + patch.height <= base.height:
        base.alpha_composite(patch, (dest_x, dest_y))
    else:
        src_x0 = max(0, -dest_x)
        src_y0 = max(0, -dest_y)
        src_x1 = min(patch.width, base.width - dest_x)
        src_y1 = min(patch.height, base.height - dest_y)
        if src_x1 > src_x0 and src_y1 > src_y0:
            base.alpha_composite(patch, (max(0, dest_x), max(0, dest_y)), (src_x0, src_y0, src_x1, src_y1))
    return base


def _draw_3d_cylinder(
    img: Image.Image,
    cx: int,
    cy: int,
    w: int,
    h: int,
    top_col: tuple[int, int, int],
    body_col: tuple[int, int, int],
    label: str = "",
    sub: str = "",
    font_fn: Any = None,
    width: int = 1080,
) -> Image.Image:
    """Draw a shaded 3D database cylinder with drop shadow and glossy top rim."""
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((cx - w // 2, cy + h // 2 - 8, cx + w // 2, cy + h // 2 + 20), fill=(0, 0, 0, 135))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    img = Image.alpha_composite(img.convert("RGBA"), sh)
    d = ImageDraw.Draw(img, "RGBA")

    cap_h = max(16, int(w * 0.24))
    x0, x1 = cx - w // 2, cx + w // 2
    y0, y1 = cy - h // 2, cy + h // 2
    d.ellipse((x0, y1 - cap_h, x1, y1), fill=(*body_col, 255), outline=(*top_col, 185), width=2)
    d.rectangle((x0, y0 + cap_h // 2, x1, y1 - cap_h // 2), fill=(*body_col, 255))
    d.line((x0, y0 + cap_h // 2, x0, y1 - cap_h // 2), fill=(*top_col, 185), width=2)
    d.line((x1, y0 + cap_h // 2, x1, y1 - cap_h // 2), fill=(*top_col, 185), width=2)
    d.ellipse((x0, y0, x1, y0 + cap_h), fill=(*top_col, 235), outline=(255, 255, 255, 130), width=2)
    fn = font_fn or _font
    if label:
        f_lbl = fn(max(12, int(width * .014)), True)
        d.text((cx, cy + 2), _fit_pixels(d, label, f_lbl, max(24, w - 16), 18), anchor="mm", font=f_lbl, fill=(255, 255, 255, 255))
    if sub:
        f_sub = fn(max(10, int(width * .011)), False)
        d.text((cx, cy + max(16, int(h * .22))), _fit_pixels(d, sub, f_sub, max(24, w - 16), 18), anchor="mm", font=f_sub, fill=(220, 230, 245, 230))
    return img


@lru_cache(maxsize=48)
def _cached_clay_sprite(rel_path: str, max_dim: int) -> Optional[Image.Image]:
    path = _ASSETS_DIR / str(rel_path or "")
    if not rel_path or not path.exists():
        return None
    try:
        im = Image.open(path).convert("RGBA")
        side = max(24, int(max_dim))
        im.thumbnail((side, side), Image.Resampling.LANCZOS)
        return im
    except Exception:
        return None


@lru_cache(maxsize=48)
def _load_repository_mesh(path: str) -> Optional[tuple]:
    """Load a repository model once and return normalized vertices/faces."""
    try:
        import trimesh
        loaded = trimesh.load(path, force="scene", process=False)
        if isinstance(loaded, trimesh.Scene):
            meshes = [g for g in loaded.geometry.values() if hasattr(g, "vertices") and hasattr(g, "faces")]
            if not meshes:
                return None
            mesh = trimesh.util.concatenate(meshes)
        else:
            mesh = loaded
        vertices = np.asarray(mesh.vertices, dtype=float)
        faces = np.asarray(mesh.faces, dtype=int)
        if vertices.size == 0 or faces.size == 0:
            return None
        if len(faces) > 18000:
            faces = faces[:: max(1, len(faces) // 18000)][:18000]
        center = (vertices.min(axis=0) + vertices.max(axis=0)) / 2.0
        vertices = vertices - center
        radius = float(np.max(np.linalg.norm(vertices, axis=1))) or 1.0
        return vertices / radius, faces
    except Exception:
        return None


def _repository_vfx_card(
    base: Image.Image,
    public_path: str,
    source_repo: str,
    title: str,
    label: str,
    width: int,
    height: int,
    progress: float,
    scene_idx: int,
    total_scenes: int,
    accent: tuple[int, int, int],
    accent2: tuple[int, int, int],
    is_3d: bool,
    word_action: str = "focus",
    word_intensity: float = 0.0,
    brand_icon_path: str = "",
    brand_label: str = "",
    fallback_visual_path: str = "",
) -> Image.Image:
    """Compose a repository asset as a deterministic VFX/motion-industry card.

    This is intentionally a compositor, not a decorative fallback: the source
    asset remains the hero while depth layers, volumetric light, particles,
    bloom, contact grounding, motion trails and readable metadata are rendered
    around it. All variation is seeded from the scene and asset path so a reel
    is reproducible frame-to-frame and across renders.
    """
    p = max(0.0, min(1.0, float(progress)))
    seed_bytes = hashlib.sha256(f"{public_path}|{scene_idx}|{width}x{height}".encode("utf-8")).digest()
    seed = int.from_bytes(seed_bytes[:8], "big")
    def rnd(i: int) -> float:
        return ((seed + i * 2654435761) % 1000003) / 1000003.0

    out = base.convert("RGBA")
    margin_x = int(width * .055)
    top = int(height * .18)
    bottom = int(height * .79)
    card_w, card_h = width - 2 * margin_x, bottom - top

    # Deep stage gradient plus two large, blurred light volumes.
    stage = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stage, "RGBA")
    for y in range(top, bottom + 1):
        t = (y - top) / max(1, bottom - top)
        sd.line((margin_x, y, width - margin_x, y), fill=(7 + int(10*t), 17 + int(17*t), 35 + int(28*t), 244))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    for cx, cy, col, radius in (
        (int(width*.30), int(height*.36), accent, int(width*.30)),
        (int(width*.76), int(height*.62), accent2, int(width*.24)),
    ):
        gd.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=(*col, 72))
    glow = glow.filter(ImageFilter.GaussianBlur(max(20, int(width*.08))))
    stage.alpha_composite(glow)
    out.alpha_composite(stage)

    # Perspective grid and a restrained volumetric beam pass.
    grid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    q = ImageDraw.Draw(grid, "RGBA")
    horizon = int(top + card_h*.48)
    for i in range(-10, 11):
        x = width//2 + i * int(width*.085)
        q.line((width//2, horizon, x, bottom), fill=(*accent, 42), width=max(1, int(width*.0014)))
    for j in range(7):
        yy = horizon + int((bottom-horizon) * (j/6.0)**1.7)
        q.line((margin_x+12, yy, width-margin_x-12, yy), fill=(150, 190, 220, 28), width=1)
    beams = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beams, "RGBA")
    sweep = (p * 2.0 - .5) * width
    bd.polygon([(sweep, top), (sweep + width*.10, top), (width*.82, bottom), (width*.70, bottom)], fill=(*accent, 30))
    bd.polygon([(width-sweep, top), (width-sweep + width*.05, top), (width*.48, bottom), (width*.38, bottom)], fill=(*accent2, 20))
    beams = beams.filter(ImageFilter.GaussianBlur(max(8, int(width*.018))))
    grid.alpha_composite(beams)
    out.alpha_composite(grid)

    # Deterministic volumetric particles with a focus bias around the hero.
    particles = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pd = ImageDraw.Draw(particles, "RGBA")
    phase = p * math.tau
    for i in range(74):
        x = margin_x + int(rnd(i*3) * card_w)
        y = top + int(rnd(i*3+1) * card_h)
        drift = math.sin(phase * (1.1 + rnd(i*3+2)*1.8) + i) * width * .012
        x = int(x + drift)
        r = max(1, int(width * (.0012 + rnd(i+31)*.0035)))
        alpha = int(34 + 120 * (0.5 + 0.5*math.sin(phase*(1.0+rnd(i+47)*2.0)+i)))
        col = accent if i % 3 else accent2
        pd.ellipse((x-r, y-r, x+r, y+r), fill=(*col, alpha))
    out.alpha_composite(particles.filter(ImageFilter.GaussianBlur(0.35)))

    # Card glass and edge treatment are rendered before the hero for real depth.
    glass = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass, "RGBA")
    gd.rounded_rectangle((margin_x, top, width-margin_x, bottom), radius=max(22, int(width*.035)), fill=(5, 13, 28, 174), outline=(*accent, 205), width=max(2, int(width*.004)))
    gd.line((margin_x+20, top+int(card_h*.13), width-margin_x-20, top+int(card_h*.13)), fill=(255,255,255,38), width=1)
    out.alpha_composite(glass)

    # Contact shadow / pedestal anchors either the real mesh or the 2D artwork.
    ground_y = int(top + card_h*.69)
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shadow, "RGBA")
    shd.ellipse((int(width*.25), ground_y-14, int(width*.75), ground_y+34), fill=(0, 0, 0, 210))
    out.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(max(10, int(width*.018)))))

    art_w = max(80, int(card_w*.73))
    art_h = max(80, int(card_h*.66))
    art = _repository_3d_preview(public_path, art_w, art_h, p, accent) if is_3d else _repository_raster_asset(public_path, art_w, art_h)
    if art is None and fallback_visual_path:
        # Convert the bundled/public illustration to a raster layer instead of
        # leaving an empty hero when a repository file is malformed or unsupported.
        art = _repository_raster_asset(fallback_visual_path, art_w, art_h)
    if art is not None:
        art.thumbnail((art_w, art_h), Image.Resampling.LANCZOS)
        bob = math.sin(phase + scene_idx*.7) * height*.012
        action_x = {"forward": 1, "reverse": -1, "split": 0, "warning": .35, "connect": .65}.get(word_action, 0)
        ax = int(width/2 + action_x * width*.028*word_intensity)
        ay = int(top + card_h*.39 + bob + math.sin(phase*1.7)*height*.008)
        ax = max(margin_x+18+art.width//2, min(width-margin_x-18-art.width//2, ax))
        ay = max(top+int(card_h*.20)+art.height//2, min(ground_y-art.height//2+8, ay))
        # Bloom behind silhouette, then a crisp source pass on top.
        silhouette = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        silhouette.alpha_composite(art, (ax-art.width//2, ay-art.height//2))
        alpha = silhouette.getchannel("A")
        bloom = Image.new("RGBA", (width, height), (*accent, 0)); bloom.putalpha(alpha.filter(ImageFilter.GaussianBlur(max(8, int(width*.018)))))
        out.alpha_composite(bloom)
        # A thin moving echo communicates motion without duplicating the subject.
        echo = art.copy(); echo.putalpha(echo.getchannel("A").point(lambda v: int(v*.16)))
        trail_x = int(ax - math.sin(phase)*width*.045)
        out.alpha_composite(echo, (trail_x-art.width//2, ay-art.height//2+int(height*.012)))
        out.alpha_composite(art, (ax-art.width//2, ay-art.height//2))
        fx = ImageDraw.Draw(out, "RGBA")
        fx.ellipse((ax-art.width*.34, ground_y-6, ax+art.width*.34, ground_y+10), outline=(*accent, 125), width=max(1, int(width*.002)))
    else:
        fx = ImageDraw.Draw(out, "RGBA")
        cx, cy = width//2, int(top+card_h*.42)
        fx.rounded_rectangle((cx-int(width*.18), cy-int(height*.07), cx+int(width*.18), cy+int(height*.07)), radius=18, outline=(*accent, 210), width=3)
        fx.text((cx, cy), "ASSET UNAVAILABLE", anchor="mm", fill=(225,235,250,230), font=_font(max(13, int(width*.014)), True))

    # Scanning pass and restrained HUD, kept away from title/source readability.
    hud = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hud, "RGBA")
    scan_y = int(top + card_h * (.16 + .60*p))
    hd.line((margin_x+12, scan_y, width-margin_x-12, scan_y), fill=(*accent, 150), width=max(1, int(width*.002)))
    for i in range(5):
        xx = margin_x + 24 + i * int(card_w*.18)
        hd.line((xx, top+18, xx, top+34), fill=(*accent2, 95), width=2)
    out.alpha_composite(hud)
    out = out.convert("RGB")
    d = ImageDraw.Draw(out)
    white = (232, 241, 252)
    d.text((margin_x+26, int(height*.085)), "@MangeshDataAI", fill=white, font=_font(max(16, int(width*.018)), True))
    d.text((margin_x+26, int(height*.115)), _fit_pixels(d, title or "Repository visual", _font(max(20, int(width*.022)), True), width-2*margin_x-52, 42), fill=white, font=_font(max(20, int(width*.022)), True))
    badge = label[:32] or ("3D REPOSITORY ASSET" if is_3d else "2D REPOSITORY ASSET")
    badge_font = _font(max(11, int(width*.011)), True)
    badge_w = min(int(card_w*.72), max(int(width*.17), int(d.textlength(badge, font=badge_font))+22))
    d.rounded_rectangle((margin_x+24, top+22, margin_x+24+badge_w, top+52), radius=14, fill=(*accent, 38), outline=(*accent, 175), width=1)
    d.text((margin_x+34, top+29), _fit_pixels(d, badge, badge_font, badge_w-20, 32), fill=(*accent2, 255), font=badge_font)
    icon_path = str(brand_icon_path or "")
    if Path(icon_path).suffix.lower() != ".svg" or not Path(icon_path).is_file():
        icon_path = ""
    brand_art = _raster_svg(icon_path, max(18, int(width * .048)), max(18, int(width * .048)), tint="#F1F5F9") if icon_path else None
    if brand_art is not None:
        brand_label = str(brand_label or "").strip()[:16]
        brand_font = _font(max(10, int(width * .010)), True)
        label_width = int(d.textlength(brand_label, font=brand_font)) if brand_label else 0
        icon_size = max(18, int(width * .048))
        pill_w = icon_size + label_width + (30 if brand_label else 18)
        pill_h = icon_size + 14
        bx1 = width - margin_x - 22
        bx0 = bx1 - pill_w
        by0 = top + 18
        d.rounded_rectangle((bx0, by0, bx1, by0 + pill_h), radius=pill_h // 2, fill=(8, 18, 34), outline=(*accent, 225), width=2)
        brand_art.thumbnail((icon_size, icon_size), Image.Resampling.LANCZOS)
        out_rgba = out.convert("RGBA")
        out_rgba.alpha_composite(brand_art, (bx0 + 8, by0 + (pill_h - brand_art.height) // 2))
        out = out_rgba.convert("RGB")
        d = ImageDraw.Draw(out)
        if brand_label:
            d.text((bx0 + icon_size + 14, by0 + pill_h // 2), brand_label, anchor="lm", fill=(232, 241, 252), font=brand_font)
    repo_label = source_repo.replace("https://github.com/", "").strip("/") or "public repository"
    d.text((margin_x+26, bottom-56), f"SOURCE  {repo_label[:58]}", fill=(170, 198, 224), font=_font(max(11, int(width*.011)), True))
    tx0, tx1, ty = margin_x+26, width-margin_x-26, bottom-28
    d.rounded_rectangle((tx0, ty, tx1, ty+5), radius=3, fill=(65,84,112))
    d.rounded_rectangle((tx0, ty, max(tx0+4, int(tx0+(tx1-tx0)*p)), ty+5), radius=3, fill=accent2)
    d.text((tx1, ty-4), f"{scene_idx:02d}/{total_scenes:02d}", anchor="ra", fill=(194,213,232), font=_font(max(10, int(width*.010)), True))
    return out


def _repository_3d_preview(path: str, width: int, height: int, progress: float, accent: tuple[int, int, int]) -> Optional[Image.Image]:
    """Project a repository mesh into a lit, slowly rotating RGBA card preview."""
    if not path or not Path(path).exists() or not _HAS_NUMPY:
        return None
    model = _load_repository_mesh(str(path))
    if not model:
        return None
    vertices, faces = model
    angle = (float(progress) * 2.0 - 0.35) * math.pi
    ca, sa = math.cos(angle), math.sin(angle)
    rot = vertices.copy()
    x, z = rot[:, 0].copy(), rot[:, 2].copy()
    rot[:, 0] = x * ca - z * sa
    rot[:, 2] = x * sa + z * ca
    pitch = -0.22
    y, zz = rot[:, 1].copy(), rot[:, 2].copy()
    rot[:, 1] = y * math.cos(pitch) - zz * math.sin(pitch)
    rot[:, 2] = y * math.sin(pitch) + zz * math.cos(pitch)
    scale = min(width, height) * 0.34
    px = rot[:, 0] * scale + width / 2.0
    py = -rot[:, 1] * scale + height / 2.0
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    light = np.array([0.35, 0.75, 0.6])
    ordered = []
    for face in faces:
        pts = rot[face]
        normal = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        norm = float(np.linalg.norm(normal)) or 1.0
        shade = max(0.18, min(1.0, 0.45 + float(np.dot(normal / norm, light))))
        ordered.append((float(pts[:, 2].mean()), face, shade))
    for _, face, shade in sorted(ordered, key=lambda row: row[0]):
        poly = [(int(px[i]), int(py[i])) for i in face]
        fill = tuple(max(0, min(255, int(c * shade))) for c in accent) + (235,)
        draw.polygon(poly, fill=fill)
        draw.line(poly + [poly[0]], fill=(220, 240, 255, 105), width=max(1, int(scale / 180)))
    return canvas


@lru_cache(maxsize=96)
def _repository_raster_asset(path: str, width: int, height: int, frame_index: int = 0) -> Optional[Image.Image]:
    """Load local raster/vector artwork and seek animated image frames deterministically."""
    if not path or not Path(path).exists():
        return None
    suffix = Path(path).suffix.lower()
    if suffix == ".svg":
        return _raster_svg(path, width, height, strip_text=False)
    if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".apng", ".tif", ".tiff"}:
        return None
    try:
        with Image.open(path) as source:
            frame_count = max(1, int(getattr(source, "n_frames", 1) or 1))
            if frame_count > 1:
                source.seek(int(frame_index) % frame_count)
            art = source.convert("RGBA")
            art.thumbnail((int(width), int(height)), Image.Resampling.LANCZOS)
            return art.copy()
    except Exception:
        return None


def _draw_code_snippet_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    raw_code: str,
    node_labels: List[str],
    active_step: int,
    bg0: tuple[int, int, int],
    bg1: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
    domain: str = "",
    code_snippet_asset: Optional[str] = None,
    progress: float = 1.0,
) -> Image.Image:
    """Render a crisp VS Code-style syntax-highlighted Claymorphism card."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(
        img,
        panel,
        _blend(bg0, (10, 16, 28), 0.90),
        a1,
        _shade(_blend(bg0, a1, 0.22), 0.65),
        radius=26,
        depth=12,
        shadow_blur=16,
    )
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = panel

    hdr_h = max(36, int(height * .042))
    d.rounded_rectangle((x0, y0, x1, y0 + hdr_h), radius=20, fill=_blend(bg0, a1, 0.16))
    d.rectangle((x0, y0 + hdr_h // 2, x1, y0 + hdr_h), fill=_blend(bg0, a1, 0.16))
    for i, dot_col in enumerate(((239, 68, 68), (250, 204, 21), (52, 211, 153))):
        dot_x = x0 + 22 + i * 22
        dot_y = y0 + hdr_h // 2
        d.ellipse((dot_x - 6, dot_y - 6, dot_x + 6, dot_y + 6), fill=dot_col)

    filename, code_lines = _format_code_lines(raw_code, domain)
    hdr_font = font_fn(max(13, int(width * .0135)), True)
    d.text((x0 + 98, y0 + hdr_h // 2), filename, anchor="lm", font=hdr_font, fill=white)
    is_sql_flow = filename.lower().endswith(".sql") or any(k in raw_code.upper() for k in ("SELECT ", "WHERE ", "GROUP BY", "HAVING ", "JOIN "))
    d.text((x1 - 22, y0 + hdr_h // 2), "SQL FLOW" if is_sql_flow else "LIVE TRACE", anchor="rm", font=font_fn(max(10, int(width * .0105)), True), fill=a3)

    chips_h = max(62, int(height * .088))
    code_top = y0 + hdr_h + int(height * .016)
    code_bot = y1 - chips_h - int(height * .018)
    n_lines = max(1, len(code_lines))
    line_step = max(28, min(int(height * .048), (code_bot - code_top) // n_lines))
    reveal_total = max(1, sum(len(line) + 1 for line in code_lines))
    reveal_left = int(reveal_total * max(0.0, min(1.0, float(progress))))
    visible_chars: List[int] = []
    typing_line = n_lines - 1
    for line_index, code_line in enumerate(code_lines):
        shown = min(len(code_line), reveal_left)
        visible_chars.append(shown)
        if shown < len(code_line):
            typing_line = line_index
        reveal_left = max(0, reveal_left - len(code_line) - 1)
    is_typing = float(progress) < 0.999
    active_line = typing_line if is_typing else active_step % n_lines

    num_font = font_fn(max(11, int(width * .012)), False)
    code_font = font_fn(max(13, int(width * .014)), False)
    code_font_bold = font_fn(max(13, int(width * .014)), True)
    kw_color = a1 if sum(a1) > 220 else (125, 211, 252)
    str_color = (134, 239, 172)
    num_color = (251, 191, 36)

    for li, raw_line in enumerate(code_lines):
        ly = code_top + li * line_step
        mid_y = ly + line_step // 2
        is_active_line = li == active_line
        is_future_line = li > active_line and n_lines > 1
        if is_active_line:
            hl = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(hl).rounded_rectangle(
                (x0 + 14, ly + 2, x1 - 14, ly + line_step - 4), radius=8, fill=(*a1, 52), outline=(*a1, 155), width=1
            )
            img = Image.alpha_composite(img, hl)
            d = ImageDraw.Draw(img)
            # Live execution pointer marker on left margin + animated underline highlight sweep
            d.polygon([(x0 + 21, mid_y - 5), (x0 + 29, mid_y), (x0 + 21, mid_y + 5)], fill=a3)
            sw_p = (active_step * 0.27 + 0.65) % 1.0
            sw_x0 = x0 + max(48, int(width * .096))
            sw_x1 = sw_x0 + int((x1 - 36 - sw_x0) * (0.45 + 0.50 * sw_p))
            d.line((sw_x0, ly + line_step - 5, sw_x1, ly + line_step - 5), fill=(52, 211, 153), width=3)
            d.line((sw_x1 + 2, ly + 8, sw_x1 + 2, ly + line_step - 8), fill=(248, 250, 252), width=2)
        num_x = x0 + int(width * .046)
        d.text((num_x, mid_y), f"{li + 1}", anchor="lm", font=num_font, fill=a3 if is_active_line else _blend(muted, bg0, 0.25 if is_future_line else 0.0))
        cx = x0 + max(48, int(width * .096))
        max_x = x1 - 26
        visible_line = raw_line[:visible_chars[li]]
        for token in _SYNTAX_TOKEN_RE.findall(visible_line):
            if cx >= max_x:
                break
            upper = token.upper()
            if token.startswith(("'", '"')):
                tcol, f_use = str_color, code_font
            elif upper in _CODE_KEYWORDS:
                tcol, f_use = kw_color, code_font_bold
            elif token.replace(".", "", 1).isdigit():
                tcol, f_use = num_color, code_font_bold
            elif token in ("(", ")", ",", ";", "=", ".", "*", "+", "-", "<", ">"):
                tcol, f_use = a2, code_font_bold
            else:
                tcol, f_use = white, code_font
            if not is_active_line:
                tcol = _blend(tcol, bg0, 0.42 if is_future_line else 0.20)
            tw = d.textlength(token, font=f_use)
            if cx + tw > max_x:
                clipped = _fit_pixels(d, token, f_use, max(12, max_x - cx), 24)
                d.text((cx, mid_y), clipped, anchor="lm", font=f_use, fill=tcol)
                break
            d.text((cx, mid_y), token, anchor="lm", font=f_use, fill=tcol)
            cx += tw
        if is_active_line and is_typing and cx < max_x:
            cursor_h = max(10, int(line_step * .52))
            d.line((cx + 2, mid_y - cursor_h // 2, cx + 2, mid_y + cursor_h // 2), fill=white, width=2)

    # SQL Execution Order / Python Step pills at bottom of code card
    flow_chips = (
        ["1. FROM", "2. JOIN", "3. WHERE", "4. SELECT"]
        if is_sql_flow
        else ([f"STEP {i+1}: {lbl}" if i == min(active_step, 2) else lbl for i, lbl in enumerate(node_labels[:3])] or ["1. INPUT", "2. PROCESS", "3. OUTPUT"])
    )
    if flow_chips:
        chip_y0 = y1 - chips_h
        chip_y1 = y1 - int(height * .014)
        gap = max(8, int(width * .014))
        cw = max(44, (x1 - x0 - 36 - gap * (len(flow_chips) - 1)) // len(flow_chips))
        act_chip = min(active_step, len(flow_chips) - 1)
        for ci, clab in enumerate(flow_chips):
            cx0 = x0 + 18 + ci * (cw + gap)
            focused = ci == act_chip
            future = ci > act_chip
            pop = 4 if focused else 0
            ccol = accents[ci % len(accents)]
            img = _clay_card(
                img,
                (cx0 - pop // 2, chip_y0 - pop, cx0 + cw + pop // 2, chip_y1),
                _blend(bg0, ccol, 0.36 if focused else (0.15 if not future else 0.06)),
                ccol if focused else (muted if not future else _blend(bg0, muted, 0.35)),
                _shade(ccol, 0.56 if focused else 0.20),
                radius=14,
                depth=9 if focused else 4,
                shadow_blur=8,
            )
            d = ImageDraw.Draw(img)
            c_lines, cfont, c_lh, _ = _fit_text_block(d, font_fn, clab, max(12, int(width * .013)) if focused else max(11, int(width * .012)), cw - 10, (chip_y1 - chip_y0) - 8, 2, 1.0)
            cy_mid = (chip_y0 + chip_y1 - pop) // 2 - (len(c_lines) - 1) * c_lh / 2
            c_txt = white if focused else (_blend(white, muted, 0.42) if not future else _blend(muted, bg0, 0.30))
            for cli, cline in enumerate(c_lines):
                d.text((cx0 + cw // 2, cy_mid + cli * c_lh), cline, anchor="mm", font=cfont, fill=c_txt)
    return img


def _draw_sql_table_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    vd: Dict[str, Any],
    node_labels: List[str],
    active_step: int,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render a 3D Claymorphism SQL data table where matched rows pop forward."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(
        img, panel, _blend(bg0, (11, 17, 32), 0.90), a1, _shade(_blend(bg0, a1, 0.22), 0.62), radius=26, depth=12
    )
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = panel
    hdr_font = font_fn(max(11, int(width * .012)), True)
    left_hdr = "TABLE SCAN"
    d.text((x0 + 22, y0 + 26), left_hdr, anchor="lm", font=hdr_font, fill=a3)
    code_snip = str(vd.get("code_line") or "").strip()
    if code_snip:
        right_max = max(60, (x1 - x0) - int(d.textlength(left_hdr, font=hdr_font)) - 58)
        d.text((x1 - 22, y0 + 26), _fit_pixels(d, code_snip, hdr_font, right_max, 36), anchor="rm", font=hdr_font, fill=(250, 204, 21))

    rows = vd.get("table_rows") if isinstance(vd.get("table_rows"), list) else []
    parsed_rows: List[tuple[List[str], bool]] = []
    for r in rows[:4]:
        if isinstance(r, dict) and isinstance(r.get("cols"), list):
            cols = [str(c) for c in r["cols"][:4] if str(c).strip()]
            if cols:
                parsed_rows.append((cols, bool(r.get("match"))))
    if not parsed_rows:
        for i, lbl in enumerate(node_labels[:4]):
            hit = i == (active_step % max(1, min(4, len(node_labels))))
            parsed_rows.append(([f"R-{i + 1:02d}", lbl, "MATCH" if hit else "SKIP"], hit))

    ry = y0 + int(height * .068)
    row_gap = max(10, int(height * .016))
    row_h = max(38, min(int(height * .078), (y1 - ry - 20 - row_gap * max(0, len(parsed_rows) - 1)) // max(1, len(parsed_rows))))
    row_font = font_fn(max(13, int(width * .0135)), True)
    badge_font = font_fn(max(11, int(width * .0115)), True)

    n_rows = max(1, len(parsed_rows))
    beat_focus_idx = active_step % n_rows
    for idx, (cols, hit) in enumerate(parsed_rows):
        rx0, rx1 = x0 + 20, x1 - 20
        row_focused = idx == beat_focus_idx
        row_past = idx < beat_focus_idx
        if row_focused:
            img = _clay_card(
                img,
                (rx0 - 6, ry - 2, rx1 + 6, ry + row_h + 2),
                _blend(bg0, a1, 0.34),
                a3,
                _shade(a1, 0.58),
                radius=16,
                depth=8,
                shadow_blur=10,
            )
            d = ImageDraw.Draw(img)
        else:
            row_fill = _blend(bg0, (24, 34, 56), 0.74 if row_past else 0.48)
            d.rounded_rectangle((rx0, ry + 2, rx1, ry + row_h - 2), radius=14, fill=row_fill, outline=(*a1, 75) if (hit and row_past) else None, width=1)
        n_cols = max(1, len(cols))
        inner_w = rx1 - rx0 - 36
        if n_cols == 4:
            col_widths = [int(inner_w * 0.21), int(inner_w * 0.16), int(inner_w * 0.39), inner_w - int(inner_w * 0.76)]
        elif n_cols == 3:
            col_widths = [int(inner_w * 0.24), int(inner_w * 0.48), inner_w - int(inner_w * 0.72)]
        else:
            col_widths = [inner_w // n_cols] * n_cols
        cx = rx0 + 18
        for ci, cval in enumerate(cols):
            cw_i = col_widths[ci]
            is_last = ci == n_cols - 1
            f_use = badge_font if is_last else row_font
            dim_text = _blend(muted, bg0, 0.22)
            col = (a3 if row_focused else (muted if row_past else dim_text)) if is_last else (white if row_focused else (_blend(white, muted, 0.45) if row_past else dim_text))
            if is_last:
                d.text((rx1 - 18, ry + row_h // 2), _fit_pixels(d, cval, f_use, max(24, cw_i - 6), 24), anchor="rm", font=f_use, fill=col)
            else:
                cell_lines, cell_f, cell_lh, _ = _fit_text_block(d, font_fn, cval, max(13, int(width * .014)), max(28, cw_i - 10), row_h - 8, 2, 1.0)
                cy_mid = ry + row_h // 2 - (len(cell_lines) - 1) * cell_lh / 2
                for cli, cln in enumerate(cell_lines):
                    d.text((cx, cy_mid + cli * cell_lh), cln, anchor="lm", font=cell_f, fill=col)
            cx += cw_i
        ry += row_h + row_gap
    return img


def _draw_venn_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render 3D shaded Venn circles with a puffy popped MATCH intersection badge."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(img, panel, _blend(bg0, (11, 16, 30), 0.90), a2, _shade(_blend(bg0, a2, 0.22), 0.62), radius=26, depth=12)
    x0, y0, x1, y1 = panel
    cx, cy = (x0 + x1) // 2, y0 + int((y1 - y0) * 0.44)
    rad = min(int((x1 - x0) * 0.27), int((y1 - y0) * 0.31))
    shift = int(rad * 0.62)

    step = min(2, active_step)
    left_focus = step == 0
    right_focus = step == 1
    match_focus = step >= 2
    rad_l = rad + (5 if left_focus else 0)
    rad_r = rad + (5 if right_focus else 0)

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer, "RGBA")
    ld.ellipse((cx - shift - rad_l, cy - rad_l + 8, cx - shift + rad_l, cy + rad_l + 8), fill=(0, 0, 0, 90))
    ld.ellipse((cx + shift - rad_r, cy - rad_r + 8, cx + shift + rad_r, cy + rad_r + 8), fill=(0, 0, 0, 90))
    layer = layer.filter(ImageFilter.GaussianBlur(10))
    img = Image.alpha_composite(img, layer)
    d = ImageDraw.Draw(img, "RGBA")

    d.ellipse(
        (cx - shift - rad_l, cy - rad_l, cx - shift + rad_l, cy + rad_l),
        fill=(*a1, 165 if left_focus else 105),
        outline=(*a1, 250 if left_focus else 185),
        width=5 if left_focus else 3,
    )
    d.ellipse(
        (cx + shift - rad_r, cy - rad_r, cx + shift + rad_r, cy + rad_r),
        fill=(*a2, 165 if right_focus else (65 if step == 0 else 110)),
        outline=(*a2, 250 if right_focus else (130 if step == 0 else 190)),
        width=5 if right_focus else (2 if step == 0 else 3),
    )

    left_lbl = node_labels[0] if node_labels else "Table A"
    right_lbl = node_labels[1] if len(node_labels) > 1 else "Table B"
    lbl_font = font_fn(max(13, int(width * .014)), True)
    d.text((cx - shift - rad // 3, cy), _fit_pixels(d, left_lbl, lbl_font, int(rad * 1.1), 18), anchor="mm", font=lbl_font, fill=white if (left_focus or match_focus) else _blend(white, bg0, 0.25))
    d.text((cx + shift + rad // 3, cy), _fit_pixels(d, right_lbl, lbl_font, int(rad * 1.1), 18), anchor="mm", font=lbl_font, fill=white if (right_focus or match_focus) else _blend(bg0, white, 0.45))

    m_pop = 6 if match_focus else 0
    bw, bh = max(72, int(rad * 0.95)) + m_pop, max(56, int(rad * 0.72)) + m_pop
    img = _clay_card(
        img,
        (cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2),
        _blend(bg0, a3, 0.46 if match_focus else 0.16),
        white if match_focus else _blend(bg0, a3, 0.55),
        _shade(a3, 0.65 if match_focus else 0.26),
        radius=18,
        depth=11 if match_focus else 4,
        shadow_blur=10,
    )
    d = ImageDraw.Draw(img)
    d.text((cx, cy - bh // 6), "MATCH", anchor="mm", font=font_fn(max(11, int(width * .012)), True), fill=a3 if match_focus else _blend(bg0, a3, 0.55))
    d.text((cx, cy + bh // 6), "A & B", anchor="mm", font=font_fn(max(14, int(width * .015)), True), fill=white if match_focus else _blend(bg0, white, 0.55))

    rule = node_labels[2] if len(node_labels) > 2 else "Common matching records only"
    f_box = (x0 + (22 if match_focus else 28), y1 - int(height * .076) - (3 if match_focus else 0), x1 - (22 if match_focus else 28), y1 - int(height * .018))
    img = _clay_card(
        img, f_box,
        _blend(bg0, a3 if match_focus else (18, 28, 48), 0.34 if match_focus else 0.88),
        a3 if match_focus else _blend(bg0, a3, 0.40),
        _shade(a3 if match_focus else a1, 0.55 if match_focus else 0.25),
        radius=14, depth=8 if match_focus else 4, shadow_blur=8,
    )
    d = ImageDraw.Draw(img)
    rf = font_fn(max(12, int(width * .013)), True)
    d.text((cx, (f_box[1] + f_box[3]) // 2), _fit_pixels(d, rule, rf, f_box[2] - f_box[0] - 28, 32), anchor="mm", font=rf, fill=white if match_focus else _blend(bg0, white, 0.50))
    return img


def _draw_tree_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render 3D Claymorphism Root -> Branch nodes terminating in a 3D database cylinder."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(img, panel, _blend(bg0, (11, 17, 30), 0.90), a3, _shade(_blend(bg0, a3, 0.22), 0.62), radius=26, depth=12)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = panel
    cx = (x0 + x1) // 2
    root_lbl = node_labels[0] if node_labels else "Root Node"
    left_lbl = node_labels[1] if len(node_labels) > 1 else "Left Branch"
    right_lbl = node_labels[2] if len(node_labels) > 2 else "Active Path"
    leaf_lbl = node_labels[3] if len(node_labels) > 3 else "Target Sink"

    ry0 = y0 + int(height * .026)
    rw, rh = int((x1 - x0) * 0.48), int(height * .072)
    by_mid = ry0 + rh + int(height * .068)
    bw, bh = int((x1 - x0) * 0.39), int(height * .068)
    lx, rx = x0 + 26 + bw // 2, x1 - 26 - bw // 2
    cy_cyl = y1 - int(height * .078)

    t_step = min(3, active_step)
    root_focus = t_step == 0
    left_focus = t_step == 1
    right_focus = t_step == 2
    sink_focus = t_step >= 3

    d.line((cx, ry0 + rh, lx, by_mid), fill=(*(a2 if left_focus else muted), 235 if left_focus else (175 if t_step > 1 else 95)), width=5 if left_focus else 3)
    d.line((cx, ry0 + rh, rx, by_mid), fill=(*a3, 245 if (right_focus or sink_focus) else 105), width=5 if (right_focus or sink_focus) else 3)
    d.line((rx, by_mid + bh, rx, cy_cyl - int(height * .045)), fill=(*a3, 245 if sink_focus else (195 if right_focus else 90)), width=6 if sink_focus else 4)

    r_pop = 5 if root_focus else 0
    l_pop = 5 if left_focus else 0
    rt_pop = 5 if right_focus else 0
    img = _clay_card(
        img,
        (cx - rw // 2 - r_pop, ry0 - r_pop // 2, cx + rw // 2 + r_pop, ry0 + rh + r_pop // 2),
        _blend(bg0, a1, 0.36 if root_focus else 0.18),
        white if root_focus else a1,
        _shade(a1, 0.62 if root_focus else 0.30),
        radius=16, depth=9 if root_focus else 5,
    )
    img = _clay_card(
        img,
        (lx - bw // 2 - l_pop, by_mid - l_pop // 2, lx + bw // 2 + l_pop, by_mid + bh + l_pop // 2),
        _blend(bg0, a2 if left_focus else (24, 34, 54), 0.36 if left_focus else (0.78 if t_step > 1 else 0.90)),
        a2 if left_focus else (_blend(muted, white, 0.25) if t_step > 1 else _blend(bg0, muted, 0.35)),
        _shade(a2 if left_focus else muted, 0.56 if left_focus else 0.22),
        radius=14, depth=9 if left_focus else 4,
    )
    img = _clay_card(
        img,
        (rx - bw // 2 - rt_pop, by_mid - rt_pop // 2, rx + bw // 2 + rt_pop, by_mid + bh + rt_pop // 2),
        _blend(bg0, a3, 0.38 if right_focus else (0.20 if sink_focus else 0.08)),
        white if right_focus else (a3 if sink_focus else _blend(bg0, muted, 0.38)),
        _shade(a3, 0.60 if right_focus else 0.25),
        radius=14, depth=9 if right_focus else 4,
    )

    d = ImageDraw.Draw(img)
    nf = font_fn(max(12, int(width * .013)), True)
    d.text((cx, ry0 + rh // 2), _fit_pixels(d, root_lbl, nf, rw - 20, 26), anchor="mm", font=nf, fill=white if root_focus else _blend(white, muted, 0.35))
    d.text((lx, by_mid + bh // 2), _fit_pixels(d, left_lbl, nf, bw - 18, 24), anchor="mm", font=nf, fill=white if left_focus else (_blend(white, muted, 0.42) if t_step > 1 else _blend(muted, bg0, 0.30)))
    d.text((rx, by_mid + bh // 2), _fit_pixels(d, right_lbl, nf, bw - 18, 24), anchor="mm", font=nf, fill=white if (right_focus or sink_focus) else _blend(muted, bg0, 0.30))

    cyl_w = min(int((x1 - x0) * 0.36), int(width * .28)) + (8 if sink_focus else 0)
    cyl_h = int(height * .092) + (4 if sink_focus else 0)
    is_lookup = any(k in f"{root_lbl} {left_lbl} {right_lbl} {leaf_lbl}".lower() for k in ("b-tree", "btree", "index", "binary", "lookup", "page"))
    cyl_sub = "DIRECT HIT" if is_lookup else "ACTIVE PATH"
    side_note = "O(log N)\nLookup" if is_lookup else "Step\nBranch"
    cyl_col = a3 if (right_focus or sink_focus) else _blend(bg0, a3, 0.45)
    img = _draw_3d_cylinder(img, rx, cy_cyl, cyl_w, cyl_h, cyl_col, _shade(cyl_col, 0.48 if sink_focus else 0.25), leaf_lbl, cyl_sub, font_fn=font_fn, width=width)
    d = ImageDraw.Draw(img)
    d.text((lx, cy_cyl), side_note, anchor="mm", font=font_fn(max(13, int(width * .014)), True), fill=(250, 204, 21) if (right_focus or sink_focus) else _blend(muted, bg0, 0.25))
    return img


def _draw_funnel_gauge_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    metrics: List[Dict[str, Any]],
    active_step: int,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
    progress: float = 1.0,
) -> Image.Image:
    """Render tapered 3D Clay funnel slabs plus a clean SLA/KPI percentage arc gauge."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(img, panel, _blend(bg0, (11, 17, 30), 0.90), a1, _shade(_blend(bg0, a1, 0.22), 0.62), radius=26, depth=12)
    x0, y0, x1, y1 = panel
    cx = (x0 + x1) // 2
    items = [f"{m['label']}: {int(m['value']) if abs(float(m['value']) - round(float(m['value']))) < 0.01 else m['value']} {m.get('unit','')}".strip() for m in metrics[:3]] if metrics else node_labels[:3]
    if not items:
        items = ["Raw Stage", "Validated", "Gold Mart"]

    fy = y0 + int(height * .026)
    max_w = int((x1 - x0) * 0.86)
    slab_h = int(height * .054)
    gap = int(height * .018)
    act_slab = min(active_step, max(0, len(items) - 1))
    for i, txt in enumerate(items):
        sw = max(int(max_w * 0.56), int(max_w * (1.0 - i * 0.16)))
        col = accents[i % len(accents)]
        focused = i == act_slab
        future = i > act_slab
        pop = 5 if focused else 0
        img = _clay_card(
            img,
            (cx - sw // 2 - pop, fy - pop // 2, cx + sw // 2 + pop, fy + slab_h + pop // 2),
            _blend(bg0, col, 0.40 if focused else (0.19 if not future else 0.08)),
            white if focused else (col if not future else _blend(bg0, col, 0.38)),
            _shade(col, 0.58 if focused else 0.22),
            radius=18,
            depth=10 if focused else 4,
            shadow_blur=8,
        )
        d = ImageDraw.Draw(img)
        sf = font_fn(max(13, int(width * .014)) if focused else max(12, int(width * .013)), True)
        slab_col = white if focused else (_blend(white, col, 0.30) if not future else _blend(bg0, white, 0.42))
        d.text((cx, fy + slab_h // 2), _fit_pixels(d, txt, sf, sw - 20, 24), anchor="mm", font=sf, fill=slab_col)
        fy += slab_h + gap

    # Clean SLA / KPI arc gauge ONLY when metrics carry % or SLA applies, else stage badge
    pct = None
    gauge_title = "SLA HEALTH"
    for m in metrics:
        u = str(m.get("unit") or "")
        if "%" in u:
            pct = max(5.0, min(100.0, float(m["value"])))
            gauge_title = str(m.get("label") or "EFFICIENCY").upper()[:16]
            break
    if pct is None and any(k in " ".join(items).lower() for k in ("sla", "uptime", "valid", "prun", "gold", "ratio")):
        pct = 99.4
    if pct is not None:
        prog_ratio = min(1.0, (act_slab + 1) / max(1, len(items)))
        frame_ratio = _ease_camera(max(0.0, min(1.0, float(progress))), "ease_out")
        draw_pct = pct * frame_ratio * (0.45 + 0.55 * prog_ratio)
        gx, gy = cx, y1 - int(height * .042)
        r = max(44, int(min((x1 - x0) * 0.185, (y1 - fy - 12) * 0.68)))
        d = ImageDraw.Draw(img, "RGBA")
        arc_w = max(11, int(r * 0.22))
        d.arc((gx - r, gy - r, gx + r, gy + r), 180, 360, fill=(30, 41, 59, 255), width=arc_w)
        end_deg = int(180 + 1.8 * draw_pct)
        if draw_pct > 0:
            d.arc((gx - r, gy - r, gx + r, gy + r), 180, end_deg, fill=(52, 211, 153, 255), width=arc_w)
        val_str = f"{draw_pct:.1f}%" if abs(draw_pct - round(draw_pct)) >= 0.05 else f"{int(round(draw_pct))}%"
        d.text((gx, gy - int(r * 0.36)), val_str, anchor="mm", font=font_fn(max(16, int(width * .018)), True), fill=white)
        d.text((gx, gy + int(r * 0.06)), gauge_title, anchor="mm", font=font_fn(max(10, int(width * .0105)), True), fill=(52, 211, 153, 255))
    else:
        badge_txt = (node_labels[3] if len(node_labels) > 3 else "CLEAN FLOW")
        badge_focus = active_step >= max(1, len(items) - 1)
        by_b = y1 - int(height * .078)
        bw_b = int(max_w * 0.62) + (8 if badge_focus else 0)
        img = _clay_card(
            img,
            (cx - bw_b // 2, by_b, cx + bw_b // 2, by_b + int(height * .052)),
            _blend(bg0, (52, 211, 153), 0.34 if badge_focus else 0.12),
            white if badge_focus else (52, 211, 153),
            (16, 112, 82),
            radius=18,
            depth=9 if badge_focus else 4,
            shadow_blur=8,
        )
        d = ImageDraw.Draw(img)
        bf_g = font_fn(max(12, int(width * .013)), True)
        d.text((cx, by_b + int(height * .026)), _fit_pixels(d, badge_txt, bf_g, bw_b - 24, 28), anchor="mm", font=bf_g, fill=(167, 243, 208))
    return img


def _draw_star_hub_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render a true 1-hop Central Hub -> Satellite Dimension Star topology card."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(img, panel, _blend(bg0, (10, 16, 28), 0.92), a1, _shade(_blend(bg0, a1, 0.24), 0.65), radius=28, depth=12)
    x0, y0, x1, y1 = panel
    cx, cy = (x0 + x1) // 2, y0 + int((y1 - y0) * 0.49)

    items = [lbl for lbl in node_labels if lbl]
    # Place Fact / Hub term at the center if present, otherwise node_labels[0]
    center_idx = next((i for i, l in enumerate(items) if any(k in l.lower() for k in ("fact", "hub", "core", "central", "broker", "gateway"))), 0)
    center_lbl = items[center_idx] if items else "Central Fact"
    sat_raw = [items[i] for i in range(len(items)) if i != center_idx][:4]
    while len(sat_raw) < 3:
        sat_raw.append(f"Dim {len(sat_raw) + 1}")

    d = ImageDraw.Draw(img, "RGBA")
    hdr_font = font_fn(max(11, int(width * .0115)), True)
    d.text((x0 + 24, y0 + 22), _fit_pixels(d, "1-HOP STAR TOPOLOGY · DIRECT JOINS", hdr_font, x1 - x0 - 48, 36), anchor="lm", font=hdr_font, fill=a3)

    # Radial satellite coordinates cleanly inside the card bounds
    dx = int((x1 - x0) * 0.30)
    dy = int((y1 - y0) * 0.25)
    coords = [(cx - dx, cy - dy), (cx + dx, cy - dy), (cx + dx, cy + dy)] if len(sat_raw) == 3 else [
        (cx - dx, cy - dy), (cx + dx, cy - dy), (cx - dx, cy + dy), (cx + dx, cy + dy)
    ]

    step = min(active_step, len(sat_raw))
    hub_focus = step == 0
    for si, (sx, sy) in enumerate(coords[: len(sat_raw)]):
        sat_focus = step == si + 1
        sat_past = step > si + 1
        col = accents[(si + 1) % len(accents)]
        line_col = col if sat_focus else (_shade(col, 0.65) if sat_past else _blend(bg0, muted, 0.35))
        d.line((cx, cy, sx, sy), fill=line_col, width=5 if sat_focus else 3)
        # Moving glowing packet on the active spoke
        if sat_focus or hub_focus:
            t_pkt = (p * 1.8 + si * 0.25) % 1.0
            px = int(cx + (sx - cx) * t_pkt)
            py = int(cy + (sy - cy) * t_pkt)
            d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=white)

    # Draw satellites
    sw, sh = int((x1 - x0) * 0.34), max(46, int(height * .058))
    nf = font_fn(max(12, int(width * .013)), True)
    for si, (sx, sy) in enumerate(coords[: len(sat_raw)]):
        sat_focus = step == si + 1
        sat_fut = step < si + 1 and not hub_focus
        col = accents[(si + 1) % len(accents)]
        pop = 5 if sat_focus else 0
        img = _clay_card(
            img,
            (sx - sw // 2 - pop, sy - sh // 2 - pop // 2, sx + sw // 2 + pop, sy + sh // 2 + pop // 2),
            _blend(bg0, col, 0.38 if sat_focus else (0.18 if not sat_fut else 0.08)),
            white if sat_focus else (col if not sat_fut else _blend(bg0, muted, 0.35)),
            _shade(col, 0.58 if sat_focus else 0.24),
            radius=16, depth=9 if sat_focus else 4, shadow_blur=8,
        )
        d = ImageDraw.Draw(img)
        txt_c = white if sat_focus else (_blend(white, muted, 0.35) if not sat_fut else _blend(muted, bg0, 0.25))
        d.text((sx, sy), _fit_pixels(d, sat_raw[si], nf, sw - 16, 22), anchor="mm", font=nf, fill=txt_c)

    # Draw central Fact Hub cylinder/badge on top of spoke center + optional DB/Warehouse icon
    cw, ch = int((x1 - x0) * 0.38), int(height * .088)
    img = _draw_3d_cylinder(
        img, cx, cy, cw + (8 if hub_focus else 0), ch + (4 if hub_focus else 0),
        a1 if hub_focus else _blend(a1, bg0, 0.20), _shade(a1, 0.52 if hub_focus else 0.32),
        center_lbl, "CENTRAL HUB", font_fn=font_fn, width=width,
    )
    icon_sz = max(20, int(width * .032))
    img, _ = _draw_card_node_badge(img, center_lbl, cx, cy - ch // 2 - icon_sz // 2 - 2, icon_sz, a1, domain="databases", allow_domain_fallback=True)
    return img


def _draw_normalized_chain_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render a multi-hop normalized schema / lineage hierarchy chain (Tier 1 -> 2 -> 3)."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(img, panel, _blend(bg0, (10, 16, 28), 0.92), a2, _shade(_blend(bg0, a2, 0.22), 0.64), radius=28, depth=12)
    x0, y0, x1, y1 = panel
    cx = (x0 + x1) // 2
    items = (node_labels[:4] if len(node_labels) >= 3 else ["Fact Table", "Dim Category", "Sub-Dim Brand"])[:4]

    d = ImageDraw.Draw(img, "RGBA")
    hdr_font = font_fn(max(11, int(width * .0115)), True)
    d.text((x0 + 24, y0 + 22), _fit_pixels(d, "MULTI-HOP NORMALIZED CHAIN", hdr_font, x1 - x0 - 48, 34), anchor="lm", font=hdr_font, fill=a2)

    n = len(items)
    act = min(active_step, n - 1)
    top_y = y0 + int(height * .068)
    bot_y = y1 - int(height * .058)
    row_step = (bot_y - top_y) // max(1, n)
    tier_h = min(int(height * .064), max(42, row_step - 18))
    base_w = int((x1 - x0) * 0.72)
    hop_font = font_fn(max(10, int(width * .0105)), True)
    lbl_font = font_fn(max(13, int(width * .014)), True)

    prev_cx = cx
    prev_y = top_y
    for i, lbl in enumerate(items):
        # Step right across hops so viewer sees normalized branching depth
        shift_x = int((i - (n - 1) / 2) * (x1 - x0) * 0.095)
        tx = cx + shift_x
        ty = top_y + i * row_step
        tw = max(int(base_w * 0.62), base_w - i * int(base_w * 0.08))
        focused = i == act
        future = i > act
        col = accents[i % len(accents)]
        if i > 0:
            edge_col = col if not future else _blend(bg0, muted, 0.35)
            d.line((prev_cx, prev_y + tier_h, prev_cx, ty + tier_h // 2), fill=edge_col, width=4 if focused else 3)
            d.line((prev_cx, ty + tier_h // 2, tx - tw // 2, ty + tier_h // 2), fill=edge_col, width=4 if focused else 3)
            # Animated flow packet dot along hop connector
            pkt_t = (p * 1.6 + i * 0.28) % 1.0
            if pkt_t < 0.6:
                ky = int(prev_y + tier_h + (ty + tier_h // 2 - (prev_y + tier_h)) * (pkt_t / 0.6))
                d.ellipse((prev_cx - 4, ky - 4, prev_cx + 4, ky + 4), fill=white)
            else:
                kx = int(prev_cx + (tx - tw // 2 - prev_cx) * ((pkt_t - 0.6) / 0.4))
                d.ellipse((kx - 4, ty + tier_h // 2 - 4, kx + 4, ty + tier_h // 2 + 4), fill=white)
            hop_txt = f"{i}-HOP"
            d.text((prev_cx + 12, (prev_y + tier_h + ty + tier_h // 2) // 2), hop_txt, anchor="lm", font=hop_font, fill=col if not future else muted)

        pop = 5 if focused else 0
        img = _clay_card(
            img,
            (tx - tw // 2 - pop, ty - pop // 2, tx + tw // 2 + pop, ty + tier_h + pop // 2),
            _blend(bg0, col, 0.38 if focused else (0.18 if not future else 0.07)),
            white if focused else (col if not future else _blend(bg0, muted, 0.36)),
            _shade(col, 0.58 if focused else 0.22),
            radius=16, depth=9 if focused else 4, shadow_blur=8,
        )
        icon_sz = max(16, min(26, int(tier_h * 0.52)))
        img, drew_ic = _draw_card_node_badge(img, lbl, tx - tw // 2 + icon_sz // 2 + 12, ty + tier_h // 2, icon_sz, col, allow_domain_fallback=False)
        d = ImageDraw.Draw(img)
        txt_col = white if focused else (_blend(white, muted, 0.38) if not future else _blend(muted, bg0, 0.28))
        pad_l = (icon_sz + 14) if drew_ic else 0
        d.text((tx + pad_l // 2, ty + tier_h // 2), _fit_pixels(d, f"L{i + 1}: {lbl}", lbl_font, tw - 22 - pad_l, 28), anchor="mm", font=lbl_font, fill=txt_col)
        prev_cx, prev_y = tx, ty
    return img


def _draw_side_by_side_vs_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render true dual-column A vs B tradeoff comparison cards with glowing VS badge."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], accents[2 % len(accents)]
    img = _clay_card(img, panel, _blend(bg0, (10, 16, 28), 0.92), a1, _shade(_blend(bg0, a1, 0.20), 0.64), radius=28, depth=12)
    x0, y0, x1, y1 = panel
    cx = (x0 + x1) // 2
    col_gap = max(14, int(width * .022))
    col_w = max(80, (x1 - x0 - 44 - col_gap) // 2)
    left_x0, right_x0 = x0 + 22, x0 + 22 + col_w + col_gap
    has_rule = len(node_labels) >= 3
    rule_h = max(46, int(height * .058)) if has_rule else 0
    top_y = y0 + int(height * .026)
    col_y1 = y1 - int(height * .024) - (rule_h + 14 if has_rule else 0)

    step = min(2, active_step)
    left_focus, right_focus, rule_focus = step == 0, step == 1, step >= 2
    left_txt = node_labels[0] if node_labels else "Option A"
    right_txt = node_labels[1] if len(node_labels) > 1 else "Option B"

    for col_x, txt, accent_c, focused, tag_label in (
        (left_x0, left_txt, a1, left_focus, "OPTION A"),
        (right_x0, right_txt, a2, right_focus, "OPTION B"),
    ):
        pop = 4 if focused else 0
        img = _clay_card(
            img,
            (col_x - pop, top_y - pop, col_x + col_w + pop, col_y1 + pop),
            _blend(bg0, accent_c, 0.30 if focused else 0.14),
            white if focused else accent_c,
            _shade(accent_c, 0.56 if focused else 0.25),
            radius=22, depth=9 if focused else 5, shadow_blur=9,
        )
        d = ImageDraw.Draw(img)
        tf = font_fn(max(11, int(width * .0115)), True)
        d.text((col_x + col_w // 2, top_y + 24), tag_label, anchor="mm", font=tf, fill=accent_c)
        d.line((col_x + 20, top_y + 44, col_x + col_w - 20, top_y + 44), fill=(*accent_c, 160), width=2)
        col_ic_sz = max(22, int(width * .034))
        img, has_col_ic = _draw_card_node_badge(img, txt, col_x + col_w // 2, top_y + 72, col_ic_sz, accent_c, allow_domain_fallback=False)
        d = ImageDraw.Draw(img)
        txt_top = top_y + (98 if has_col_ic else 48)
        bf_lines, b_font, b_lh, _ = _fit_text_block(d, font_fn, txt, max(17, int(width * .0185)), col_w - 28, col_y1 - txt_top - 18, 4, 1.0)
        by_mid = (txt_top + col_y1) // 2 - (len(bf_lines) - 1) * b_lh / 2
        for bi, bl in enumerate(bf_lines):
            d.text((col_x + col_w // 2, by_mid + bi * b_lh), bl, anchor="mm", font=b_font, fill=white if focused else _blend(white, muted, 0.28))

    # Center glowing VS badge
    vs_y = (top_y + col_y1) // 2
    vs_r = max(22, int(width * .030))
    img = _clay_card(img, (cx - vs_r, vs_y - vs_r, cx + vs_r, vs_y + vs_r), _blend(bg0, a3, 0.42), white, _shade(a3, 0.55), radius=vs_r, depth=8, shadow_blur=10)
    d = ImageDraw.Draw(img)
    d.text((cx, vs_y), "VS", anchor="mm", font=font_fn(max(13, int(width * .014)), True), fill=white)

    if has_rule:
        rule_txt = " · ".join(node_labels[2:4])
        ry0 = col_y1 + 14
        img = _clay_card(
            img, (x0 + 22, ry0, x1 - 22, ry0 + rule_h),
            _blend(bg0, a3, 0.34 if rule_focus else 0.14),
            white if rule_focus else a3, _shade(a3, 0.52 if rule_focus else 0.24),
            radius=16, depth=8 if rule_focus else 4, shadow_blur=7,
        )
        d = ImageDraw.Draw(img)
        rf = font_fn(max(12, int(width * .013)), True)
        d.text((cx, ry0 + rule_h // 2), _fit_pixels(d, rule_txt, rf, x1 - x0 - 72, 42), anchor="mm", font=rf, fill=white if rule_focus else _blend(white, muted, 0.35))
    return img


def _draw_mistake_diff_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    bg0: tuple[int, int, int],
    white: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render stacked Coral-Red Mistake vs Emerald-Green Pro-Fix 3D Clay cards."""
    x0, y0, x1, y1 = panel
    gap = int(height * .024)
    half_h = max(80, (y1 - y0 - gap) // 2)
    bad_lbl = node_labels[0] if node_labels else "Avoid Unbounded Scan"
    good_lbl = node_labels[1] if len(node_labels) > 1 else (str(vd.get("code_line") or "") or "Use Indexed Columns")
    sub_note = node_labels[2] if len(node_labels) > 2 else "Cuts I/O & prevents slowdowns"

    # Progressive Beat Pop-In: Beat 0 spotlights AVOID top card; Beat 1+ spotlights PRO FIX card
    active_step = max(0, min(1, int(vd.get("_active_step", 1) if "_active_step" in vd else 1)))
    avoid_focus = active_step == 0
    fix_focus = not avoid_focus

    # Top Coral-Red Mistake 3D Card
    img = _clay_card(
        img,
        (x0 - (4 if avoid_focus else 0), y0 - (2 if avoid_focus else 0), x1 + (4 if avoid_focus else 0), y0 + half_h + (2 if avoid_focus else 0)),
        (54, 20, 29) if avoid_focus else (30, 14, 20),
        (248, 113, 113) if avoid_focus else (130, 62, 68),
        (128, 30, 44) if avoid_focus else (68, 22, 30),
        radius=24, depth=10 if avoid_focus else 5,
    )
    d = ImageDraw.Draw(img)
    hf = font_fn(max(13, int(width * .014)), True)
    d.text((x0 + 26, y0 + int(half_h * 0.22)), "AVOID  (- OLD PATTERN)", anchor="lm", font=hf, fill=(252, 165, 165) if avoid_focus else (180, 112, 118))
    bad_lines, bf_bad, lh_bad, _ = _fit_text_block(d, font_fn, f"- {bad_lbl}", max(20, int(width * .022)), x1 - x0 - 52, int(half_h * 0.56), 2, 1.0)
    by_start = y0 + int(half_h * 0.56) - (len(bad_lines) - 1) * lh_bad / 2
    for li, b_ln in enumerate(bad_lines):
        d.text((x0 + 26, by_start + li * lh_bad), b_ln, anchor="lm", font=bf_bad, fill=(254, 226, 226) if avoid_focus else (196, 152, 158))

    # Bottom Emerald Pro-Fix 3D Card
    y2 = y0 + half_h + gap
    img = _clay_card(
        img,
        (x0 - (4 if fix_focus else 0), y2 - (2 if fix_focus else 0), x1 + (4 if fix_focus else 0), y2 + half_h + (2 if fix_focus else 0)),
        (16, 52, 42) if fix_focus else (11, 28, 26),
        (52, 211, 153) if fix_focus else (36, 98, 78),
        (16, 112, 82) if fix_focus else (14, 54, 44),
        radius=24, depth=10 if fix_focus else 5,
    )
    d = ImageDraw.Draw(img)
    d.text((x0 + 26, y2 + int(half_h * 0.20)), "PRO FIX  (+ RECOMMENDED)", anchor="lm", font=hf, fill=(110, 231, 183) if fix_focus else (74, 138, 114))
    good_lines, bf_good, lh_good, _ = _fit_text_block(d, font_fn, f"+ {good_lbl}", max(20, int(width * .022)), x1 - x0 - 52, int(half_h * 0.44), 2, 1.0)
    gy_start = y2 + int(half_h * 0.49) - (len(good_lines) - 1) * lh_good / 2
    for li, g_ln in enumerate(good_lines):
        d.text((x0 + 26, gy_start + li * lh_good), g_ln, anchor="lm", font=bf_good, fill=white if fix_focus else (132, 168, 156))
    note_f = font_fn(max(14, int(width * .015)), False)
    d.text((x0 + 26, y2 + int(half_h * 0.82)), _fit_pixels(d, sub_note, note_f, x1 - x0 - 52, 42), anchor="lm", font=note_f, fill=(167, 243, 208) if fix_focus else (110, 156, 138))
    return img


def _draw_file_transfer_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render Source -> Animated Moving File/Packet -> Target Warehouse Transfer."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], (52, 211, 153)
    img = _clay_card(
        img, panel, _blend(bg0, (10, 18, 34), 0.90), a1, _shade(a1, 0.48), radius=28, depth=12, shadow_blur=16
    )
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = panel
    src_label = (node_labels[0] if node_labels else "SOURCE S3")[:18]
    gate_label = (node_labels[1] if len(node_labels) > 2 else "INGEST + VALIDATE")[:18]
    dst_label = (node_labels[-1] if len(node_labels) > 1 else "TARGET DW")[:18]

    hdr_y = y0 + int((y1 - y0) * 0.12)
    d.text((x0 + 24, hdr_y), "LIVE TRANSFER", anchor="lm", font=font_fn(max(12, int(width * .013)), True), fill=a1)
    pkt_phase = (p * 1.35) % 1.0
    pct_val = int(12 + 88 * pkt_phase)
    d.text((x1 - 24, hdr_y), f"{pct_val}% SYNCED", anchor="rm", font=font_fn(max(12, int(width * .013)), True), fill=a3 if pct_val >= 85 else a2)

    mid_y = y0 + int((y1 - y0) * 0.47)
    box_w = max(84, int((x1 - x0) * 0.27))
    box_h = max(68, int((y1 - y0) * 0.30))
    src_cx = x0 + 28 + box_w // 2
    dst_cx = x1 - 28 - box_w // 2

    # Track beams between Source and Destination
    track_y0, track_y1 = mid_y - 18, mid_y + 18
    d.line((src_cx + box_w // 2, mid_y, dst_cx - box_w // 2, mid_y), fill=_blend(bg0, a1, 0.35), width=max(8, int(width * .010)))
    fill_x = int((src_cx + box_w // 2) + ((dst_cx - box_w // 2) - (src_cx + box_w // 2)) * pkt_phase)
    d.line((src_cx + box_w // 2, mid_y, fill_x, mid_y), fill=a1, width=max(4, int(width * .005)))

    # Source card (Left) & Target 3D Cylinder card (Right)
    src_focus = pkt_phase < 0.25
    dst_focus = pkt_phase > 0.78
    img = _clay_card(
        img,
        (src_cx - box_w // 2, mid_y - box_h // 2, src_cx + box_w // 2, mid_y + box_h // 2),
        _blend(bg0, a1, 0.30 if src_focus else 0.16), a1, _shade(a1, 0.45), radius=20, depth=8, shadow_blur=9,
    )
    img = _clay_card(
        img,
        (dst_cx - box_w // 2, mid_y - box_h // 2, dst_cx + box_w // 2, mid_y + box_h // 2),
        _blend(bg0, a3, 0.36 if dst_focus else 0.18), a3 if dst_focus else a2, _shade(a3, 0.55 if dst_focus else 0.26), radius=20, depth=10 if dst_focus else 6, shadow_blur=10,
    )
    d = ImageDraw.Draw(img)
    if dst_focus:
        rr = box_w // 2 + int(16 * ((pkt_phase - 0.78) / 0.22))
        d.ellipse((dst_cx - rr, mid_y - rr, dst_cx + rr, mid_y + rr), outline=(*a3, 185), width=3)

    # Embed crisp Source & Target Brand/Object badges right inside both boxes (1-2 clear icons + animated packet flow)
    ic_sz = max(22, int(width * .038))
    dom = str(vd.get("domain") or "")
    img, src_has_ic = _draw_card_node_badge(img, src_label, src_cx, mid_y - box_h // 2 + ic_sz // 2 + 12, ic_sz, a1, domain=dom, allow_domain_fallback=True)
    img, dst_has_ic = _draw_card_node_badge(img, dst_label, dst_cx, mid_y - box_h // 2 + ic_sz // 2 + 12, ic_sz, a3 if dst_focus else a2, domain="databases", allow_domain_fallback=True)
    d = ImageDraw.Draw(img)

    src_ty = mid_y + (ic_sz // 3 if src_has_ic else 0)
    src_lines, sf, slh, _ = _fit_text_block(d, font_fn, src_label, max(13, int(width * .014)), box_w - 16, box_h - (ic_sz + 18 if src_has_ic else 18), 2, 1.0)
    sy0 = src_ty - (len(src_lines) - 1) * slh / 2
    for si, sl in enumerate(src_lines):
        d.text((src_cx, sy0 + si * slh), sl, anchor="mm", font=sf, fill=white)

    dst_ty = mid_y + (ic_sz // 3 if dst_has_ic else 0)
    dst_lines, df, dlh, _ = _fit_text_block(d, font_fn, dst_label, max(13, int(width * .014)), box_w - 16, box_h - (ic_sz + 18 if dst_has_ic else 18), 2, 1.0)
    dy0 = dst_ty - (len(dst_lines) - 1) * dlh / 2
    for di, dl in enumerate(dst_lines):
        d.text((dst_cx, dy0 + di * dlh), dl, anchor="mm", font=df, fill=white)

    # Gate pill above pipe center
    gate_cx = (src_cx + dst_cx) // 2
    gate_w = max(80, int((dst_cx - src_cx - box_w) * 0.76))
    gate_y = mid_y - int(box_h * 0.62)
    img = _clay_card(img, (gate_cx - gate_w // 2, gate_y - 18, gate_cx + gate_w // 2, gate_y + 18), _blend(bg0, a2, 0.28), a2, _shade(a2, 0.45), radius=14, depth=5, shadow_blur=6)
    d = ImageDraw.Draw(img)
    gf = font_fn(max(11, int(width * .0115)), True)
    d.text((gate_cx, gate_y), _fit_pixels(d, gate_label, gf, gate_w - 14, 24), anchor="mm", font=gf, fill=white)

    # Animated sliding File Envelope(s) physically moving Source -> Target
    pipe_x0 = src_cx + box_w // 2 + 12
    pipe_x1 = dst_cx - box_w // 2 - 12
    for fi, offset, fname in ((0, 0.0, "DATA.parquet"), (1, 0.48, "DELTA.json")):
        fp = (p * 1.35 + offset) % 1.0
        px = int(pipe_x0 + (pipe_x1 - pipe_x0) * fp)
        py = mid_y + (-8 if fi == 0 else 8)
        fw, fh = max(62, int(width * .115)), max(30, int(height * .032))
        pcol = a2 if fi == 0 else a1
        img = _clay_card(img, (px - fw // 2, py - fh // 2, px + fw // 2, py + fh // 2), _blend(bg0, pcol, 0.48), white, _shade(pcol, 0.60), radius=10, depth=6, shadow_blur=6)
        d = ImageDraw.Draw(img)
        # File corner notch & label
        d.rectangle((px - fw // 2 + 8, py - fh // 2 + 6, px - fw // 2 + 16, py + fh // 2 - 6), fill=a3 if fp > 0.7 else white)
        pf = font_fn(max(9, int(width * .0095)), True)
        d.text((px + 7, py), _fit_pixels(d, fname, pf, fw - 22, 18), anchor="mm", font=pf, fill=white)

    # Bottom progress meter track
    bar_x0, bar_x1 = x0 + 28, x1 - 28
    bar_y = y1 - int((y1 - y0) * 0.14)
    d.rounded_rectangle((bar_x0, bar_y - 8, bar_x1, bar_y + 8), radius=8, fill=_blend(bg0, muted, 0.25))
    prog_w = max(24, int((bar_x1 - bar_x0) * (0.14 + 0.86 * pkt_phase)))
    d.rounded_rectangle((bar_x0, bar_y - 8, bar_x0 + prog_w, bar_y + 8), radius=8, fill=a3 if pkt_phase > 0.78 else a1)
    st_txt = "ARRIVED & VERIFIED" if dst_focus else ("STREAMING PACKETS →" if pkt_phase > 0.25 else "READING SOURCE...")
    d.text((bar_x0, bar_y - 22), st_txt, anchor="lm", font=font_fn(max(11, int(width * .011)), True), fill=a3 if dst_focus else white)
    return img


def _draw_alert_popup_toast(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    popup: Mapping[str, Any],
    p: float,
    bg0: tuple[int, int, int],
    white: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Draw a compact spring pop-in Alert / Security / Audit toast over the active stage corner."""
    if not isinstance(popup, Mapping) or p < 0.08:
        return img
    level = str(popup.get("level") or "warn").lower()
    col_map = {
        "crit": (248, 113, 113),
        "warn": (251, 191, 36),
        "sec": (56, 189, 248),
        "ok": (52, 211, 153),
    }
    sym_map = {"crit": "!", "warn": "▲", "sec": "◆", "ok": "✓"}
    rim = col_map.get(level, (251, 191, 36))
    sym = sym_map.get(level, "▲")
    title = str(popup.get("title") or "PIPELINE ALERT")[:26]
    detail = str(popup.get("detail") or "")[:36]
    x0, y0, x1, y1 = panel
    tw = min(int((x1 - x0) * 0.62), max(180, int(width * .46)))
    th = max(46, int(height * .054))
    tx1 = x1 - 10
    tx0 = tx1 - tw
    # Subtle spring entrance on Y
    enter = min(1.0, max(0.0, (p - 0.08) / 0.16))
    slide_y = int((1.0 - enter) * 18)
    ty0 = max(y0 - th // 2, int(height * .195)) + slide_y
    ty1 = ty0 + th
    img = _clay_card(
        img, (tx0, ty0, tx1, ty1), _blend(bg0, rim, 0.28), rim, _shade(rim, 0.56), radius=16, depth=8, shadow_blur=10
    )
    d = ImageDraw.Draw(img)
    ic_r = max(12, th // 3)
    ic_cx, ic_cy = tx0 + 18 + ic_r // 2, (ty0 + ty1) // 2
    d.ellipse((ic_cx - ic_r, ic_cy - ic_r, ic_cx + ic_r, ic_cy + ic_r), fill=rim)
    dark_ic = (10, 14, 24)
    if level == "ok":
        s = max(4, ic_r // 2)
        d.line([(ic_cx - s, ic_cy), (ic_cx - 1, ic_cy + s - 1), (ic_cx + s + 1, ic_cy - s + 1)], fill=dark_ic, width=max(2, s // 2))
    elif level == "sec":
        s = max(5, ic_r // 2 + 1)
        d.polygon([(ic_cx, ic_cy - s), (ic_cx + s, ic_cy), (ic_cx, ic_cy + s), (ic_cx - s, ic_cy)], fill=dark_ic)
    elif level == "warn":
        s = max(5, ic_r // 2 + 1)
        d.polygon([(ic_cx, ic_cy - s), (ic_cx + s, ic_cy + s - 1), (ic_cx - s, ic_cy + s - 1)], fill=dark_ic)
    else:
        d.text((ic_cx, ic_cy), "!", anchor="mm", font=font_fn(max(11, int(width * .012)), True), fill=dark_ic)
    tf = font_fn(max(10, int(width * .0108)), True)
    df = font_fn(max(9, int(width * .0095)), False)
    text_x = ic_cx + ic_r + 10
    avail = max(40, tx1 - text_x - 10)
    d.text((text_x, ty0 + th * 0.34), _fit_pixels(d, title, tf, avail, 32), anchor="lm", font=tf, fill=white)
    if detail:
        d.text((text_x, ty0 + th * 0.70), _fit_pixels(d, detail, df, avail, 40), anchor="lm", font=df, fill=_blend(white, rim, 0.40))
    return img


def _draw_vector_cursor_and_ripple(
    img: Image.Image,
    target_xy: tuple[int, int],
    start_xy: tuple[int, int],
    p: float,
    accent: tuple[int, int, int],
    white: tuple[int, int, int],
    font_fn: Any,
    width: int,
    tooltip: str = "",
) -> Image.Image:
    """Draw a smooth gliding cursor arrow, click ripples on settle, and an optional tooltip."""
    move_t = min(1.0, max(0.0, p / 0.48))
    ease = 1.0 - (1.0 - move_t) ** 3
    cx = int(start_xy[0] + (target_xy[0] - start_xy[0]) * ease)
    cy = int(start_xy[1] + (target_xy[1] - start_xy[1]) * ease)

    base = img.convert("RGBA")
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)

    # Expanding click ripples once cursor arrives on target
    if p >= 0.42:
        rip_t = ((p - 0.42) / 0.58) % 1.0
        for r_off in (0.0, 0.34):
            rt = (rip_t + r_off) % 1.0
            rr = int(width * (.018 + .065 * rt))
            ra = max(0, int(210 * (1.0 - rt)))
            od.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(*accent, ra), width=max(2, int(width * .003)))

    # Crisp dark-outlined vector pointer
    sc = max(1.0, width / 540.0)
    pts = [
        (cx, cy),
        (cx + int(18 * sc), cy + int(16 * sc)),
        (cx + int(9 * sc), cy + int(17 * sc)),
        (cx + int(14 * sc), cy + int(27 * sc)),
        (cx + int(8 * sc), cy + int(29 * sc)),
        (cx + int(3 * sc), cy + int(19 * sc)),
        (cx - int(3 * sc), cy + int(23 * sc)),
    ]
    od.polygon(pts, fill=(248, 250, 252, 255), outline=(10, 14, 24, 255), width=max(2, int(2 * sc)))

    if tooltip and p >= 0.38:
        tf = font_fn(max(10, int(width * .011)), True)
        tw = int(od.textlength(tooltip, font=tf)) + 20
        th = max(24, int(width * .034))
        tx0 = max(12, min(base.width - tw - 12, cx - tw // 2))
        ty0 = max(12, cy - th - int(12 * sc))
        od.rounded_rectangle((tx0, ty0, tx0 + tw, ty0 + th), radius=th // 2, fill=(14, 22, 38, 235), outline=(*accent, 210), width=2)
        od.text((tx0 + tw // 2, ty0 + th // 2), tooltip, anchor="mm", font=tf, fill=white)

    out = Image.alpha_composite(base, ov)
    return out if img.mode == "RGBA" else out.convert("RGB")


def _draw_laptop_demo_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render an interactive Live Website / Laptop UI Demo with cursor hover, click ripple & state toggle."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], (52, 211, 153)
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, _blend(bg0, (9, 15, 28), 0.92), a1, _shade(a1, 0.50), radius=28, depth=12, shadow_blur=16)
    d = ImageDraw.Draw(img)

    # Top Browser Chrome Bar
    bar_h = max(36, int((y1 - y0) * 0.13))
    d.rounded_rectangle((x0, y0, x1, y0 + bar_h), radius=24, fill=_blend(bg0, a1, 0.18))
    d.rectangle((x0, y0 + bar_h // 2, x1, y0 + bar_h), fill=_blend(bg0, a1, 0.18))
    for i, dc in enumerate(((248, 113, 113), (250, 204, 21), (52, 211, 153))):
        d.ellipse((x0 + 20 + i * 20, y0 + bar_h // 2 - 5, x0 + 30 + i * 20, y0 + bar_h // 2 + 5), fill=dc)

    domain_slug = str(vd.get("domain") or "studio").replace("_", "-")
    url_txt = f"https://app.{domain_slug}.io/live"
    ux0, ux1 = x0 + 96, x1 - 18
    d.rounded_rectangle((ux0, y0 + 8, ux1, y0 + bar_h - 8), radius=12, fill=(10, 16, 30))
    uf = font_fn(max(10, int(width * .011)), False)
    d.text((ux0 + 12, y0 + bar_h // 2), _fit_pixels(d, url_txt, uf, ux1 - ux0 - 20, 36), anchor="lm", font=uf, fill=a1)

    # Split Left Mini Sidebar + Main Workspace Panel
    body_y0 = y0 + bar_h + 14
    body_y1 = y1 - 16
    side_w = max(56, int((x1 - x0) * 0.24))
    img = _clay_card(img, (x0 + 14, body_y0, x0 + 14 + side_w, body_y1), _blend(bg0, a1, 0.08), _blend(bg0, muted, 0.35), _shade(bg0, 0.7), radius=16, depth=4, shadow_blur=5)
    main_x0 = x0 + 26 + side_w
    main_x1 = x1 - 14

    nav_items = [lbl for lbl in node_labels if lbl][:3] or ["Overview", "Pipeline", "Audit"]
    d = ImageDraw.Draw(img)
    for ni, nlab in enumerate(nav_items):
        ny = body_y0 + 18 + ni * max(36, int((body_y1 - body_y0) * 0.24))
        is_sel = ni == (active_step % len(nav_items))
        col = a1 if is_sel else _blend(bg0, muted, 0.22)
        d.rounded_rectangle((x0 + 22, ny, x0 + 6 + side_w, ny + 30), radius=10, fill=_blend(bg0, col, 0.35 if is_sel else 0.14), outline=col if is_sel else None, width=1)
        nf = font_fn(max(10, int(width * .0105)), is_sel)
        d.text((x0 + 14 + side_w // 2, ny + 15), _fit_pixels(d, nlab, nf, side_w - 22, 16), anchor="mm", font=nf, fill=white if is_sel else muted)

    # Top Interactive KPI / Chart Area inside Browser
    chart_y1 = body_y0 + int((body_y1 - body_y0) * 0.56)
    img = _clay_card(img, (main_x0, body_y0, main_x1, chart_y1), _blend(bg0, a2, 0.12), a2, _shade(a2, 0.42), radius=18, depth=6, shadow_blur=8)
    d = ImageDraw.Draw(img)
    cf = font_fn(max(11, int(width * .012)), True)
    clicked = p >= 0.48
    st_lbl = "ACTIVE" if clicked else "READY"
    st_col = a3 if clicked else a2
    d.text((main_x0 + 14, body_y0 + 18), "LIVE WORKSPACE UI", anchor="lm", font=cf, fill=white)
    # Status Pill inside dashboard
    d.rounded_rectangle((main_x1 - 76, body_y0 + 8, main_x1 - 12, body_y0 + 28), radius=10, fill=_blend(bg0, st_col, 0.35), outline=st_col, width=1)
    d.text((main_x1 - 44, body_y0 + 18), st_lbl, anchor="mm", font=font_fn(max(9, int(width * .0095)), True), fill=st_col)

    # Live Animated Mini Bars reacting to button click
    n_bars = 5
    bw = max(12, int((main_x1 - main_x0 - 44) / (n_bars * 1.6)))
    bgap = max(6, int((main_x1 - main_x0 - 40 - n_bars * bw) / max(1, n_bars - 1)))
    base_h = chart_y1 - 14
    max_bh = max(24, chart_y1 - body_y0 - 48)
    for bi in range(n_bars):
        bx = main_x0 + 20 + bi * (bw + bgap)
        frac = 0.35 + 0.55 * abs(math.sin((bi + 1) * 0.8 + (p * 3.14 if clicked else 0.2)))
        bh = int(max_bh * frac)
        bcol = a3 if (clicked and bi >= 2) else accents[bi % len(accents)]
        d.rounded_rectangle((bx, base_h - bh, bx + bw, base_h), radius=6, fill=bcol)

    # Interactive [RUN PIPELINE] CTA Button at bottom right of browser
    btn_y0 = chart_y1 + 16
    btn_y1 = body_y1 - 8
    btn_cx = (main_x0 + main_x1) // 2
    btn_col = a3 if clicked else a1
    img = _clay_card(img, (main_x0 + 12, btn_y0, main_x1 - 12, btn_y1), _blend(bg0, btn_col, 0.38 if clicked else 0.24), white if clicked else btn_col, _shade(btn_col, 0.55), radius=18, depth=8, shadow_blur=10)
    d = ImageDraw.Draw(img)
    btn_txt = "FLOW ACTIVE" if clicked else "RUN PIPELINE"
    d.text((btn_cx, (btn_y0 + btn_y1) // 2), btn_txt, anchor="mm", font=font_fn(max(13, int(width * .0145)), True), fill=white)

    # Glide cursor cleanly onto button and trigger click ripple + tooltip
    img = _draw_vector_cursor_and_ripple(
        img,
        target_xy=(btn_cx + 18, (btn_y0 + btn_y1) // 2 + 4),
        start_xy=(main_x0 + 24, body_y0 + 36),
        p=p,
        accent=a3 if clicked else a1,
        white=white,
        font_fn=font_fn,
        width=width,
        tooltip="Triggering Live Flow" if clicked else "",
    )
    return img


def _draw_page_scroll_focus_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Render vertical page scrolling with a bright center Focus Viewport spotlight."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], (56, 189, 248)
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, _blend(bg0, (8, 14, 26), 0.92), _blend(bg0, muted, 0.45), _shade(bg0, 0.65), radius=28, depth=10, shadow_blur=14)

    items = list(node_labels[:4])
    while len(items) < 4:
        items.append(f"Section {len(items) + 1}")

    doc_x0 = x0 + 22
    doc_x1 = x1 - 44
    vp_cy = (y0 + y1) // 2
    row_h = max(62, int((y1 - y0) * 0.25))
    row_gap = 14
    step_span = row_h + row_gap
    # Continuous smooth scroll offset driven directly by p
    scroll_idx = p * (len(items) - 1)
    for idx, label in enumerate(items):
        ry_mid = int(vp_cy + (idx - scroll_idx) * step_span)
        ry0, ry1 = ry_mid - row_h // 2, ry_mid + row_h // 2
        if ry1 < y0 + 28 or ry0 > y1 - 24:
            continue
        in_focus = abs(ry_mid - vp_cy) <= step_span * 0.45
        rc = a3 if in_focus else _blend(bg0, muted, 0.22)
        img = _clay_card(
            img,
            (doc_x0 + (0 if in_focus else 10), ry0, doc_x1 - (0 if in_focus else 10), ry1),
            _blend(bg0, rc, 0.34 if in_focus else 0.12),
            rc if in_focus else _blend(bg0, muted, 0.30),
            _shade(rc, 0.50 if in_focus else 0.20),
            radius=18, depth=8 if in_focus else 3, shadow_blur=8 if in_focus else 3,
        )
        d = ImageDraw.Draw(img)
        rf = font_fn(max(14, int(width * .016)) if in_focus else max(12, int(width * .013)), in_focus)
        d.text(((doc_x0 + doc_x1) // 2, ry_mid), _fit_pixels(d, f"0{idx + 1}. {label}", rf, doc_x1 - doc_x0 - 28, 34), anchor="mm", font=rf, fill=white if in_focus else _blend(muted, bg0, 0.28))

    # Bright Focus Viewport Window around center + Moving Vertical Scrollbar Track
    d = ImageDraw.Draw(img)
    vp_y0, vp_y1 = vp_cy - row_h // 2 - 8, vp_cy + row_h // 2 + 8
    d.rounded_rectangle((doc_x0 - 6, vp_y0, doc_x1 + 6, vp_y1), radius=22, outline=a3, width=3)
    d.rounded_rectangle((doc_x0 - 2, vp_y0 - 14, doc_x0 + 132, vp_y0 + 8), radius=10, fill=a3)
    d.text((doc_x0 + 65, vp_y0 - 3), "FOCUS VIEWPORT", anchor="mm", font=font_fn(max(9, int(width * .0095)), True), fill=(8, 12, 22))

    sb_x = x1 - 24
    sb_y0, sb_y1 = y0 + 26, y1 - 26
    d.rounded_rectangle((sb_x - 5, sb_y0, sb_x + 5, sb_y1), radius=5, fill=_blend(bg0, muted, 0.28))
    thumb_h = max(36, int((sb_y1 - sb_y0) * 0.28))
    thumb_y = int(sb_y0 + ((sb_y1 - sb_y0) - thumb_h) * min(1.0, max(0.0, p)))
    d.rounded_rectangle((sb_x - 5, thumb_y, sb_x + 5, thumb_y + thumb_h), radius=5, fill=a3)
    return img


def _draw_before_after_slider_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Video-1 Before/After Slider card: animated vertical handle revealing modern fix over old pattern."""
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, _blend(bg0, (10, 16, 28), 0.92), accents[0], _shade(accents[0], 0.45), radius=28, depth=12, shadow_blur=16)
    pad = 18
    lx0, ly0, lx1, ly1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
    before_txt = node_labels[0] if node_labels else "Manual Full Table Scan"
    after_txt = node_labels[1] if len(node_labels) > 1 else "Partition Pruning + Index"
    mid_x = int(lx0 + (lx1 - lx0) * (0.28 + 0.44 * min(1.0, max(0.0, p))))

    # Left Before Panel (Coral muted) & Right After Panel (Emerald glow)
    img = _clay_card(img, (lx0, ly0, max(lx0 + 48, mid_x - 4), ly1), (36, 16, 24), (248, 113, 113), (88, 28, 38), radius=20, depth=6, shadow_blur=8)
    img = _clay_card(img, (min(lx1 - 48, mid_x + 4), ly0, lx1, ly1), (14, 42, 36), (52, 211, 153), (18, 92, 72), radius=20, depth=8, shadow_blur=10)
    d = ImageDraw.Draw(img)

    bf_tag = font_fn(max(10, int(width * .011)), True)
    d.rounded_rectangle((lx0 + 14, ly0 + 14, lx0 + 88, ly0 + 38), radius=12, fill=(120, 32, 42))
    d.text((lx0 + 51, ly0 + 26), "BEFORE", anchor="mm", font=bf_tag, fill=(254, 202, 202))
    d.rounded_rectangle((lx1 - 88, ly0 + 14, lx1 - 14, ly0 + 38), radius=12, fill=(16, 110, 80))
    d.text((lx1 - 51, ly0 + 26), "AFTER", anchor="mm", font=bf_tag, fill=(209, 250, 229))

    lw = max(44, (mid_x - lx0) - 24)
    rw = max(44, (lx1 - mid_x) - 24)
    if lw >= 64:
        blines, bfn, blh, _ = _fit_text_block(d, font_fn, before_txt, max(14, int(width * .016)), lw, (ly1 - ly0) - 70, 3, 1.0)
        by_s = (ly0 + ly1) // 2 - (len(blines) - 1) * blh / 2
        for bi, bl in enumerate(blines):
            d.text(((lx0 + mid_x) // 2, by_s + bi * blh), bl, anchor="mm", font=bfn, fill=(254, 226, 226))
    if rw >= 64:
        alines, afn, alh, _ = _fit_text_block(d, font_fn, after_txt, max(14, int(width * .016)), rw, (ly1 - ly0) - 70, 3, 1.0)
        ay_s = (ly0 + ly1) // 2 - (len(alines) - 1) * alh / 2
        for ai, al in enumerate(alines):
            d.text(((mid_x + lx1) // 2, ay_s + ai * alh), al, anchor="mm", font=afn, fill=white)

    # Vertical Slider Line & Drag Handle
    d.line((mid_x, ly0 - 6, mid_x, ly1 + 6), fill=white, width=4)
    hr = max(16, int(width * .026))
    hcy = (ly0 + ly1) // 2
    d.ellipse((mid_x - hr, hcy - hr, mid_x + hr, hcy + hr), fill=(12, 18, 32), outline=white, width=3)
    d.text((mid_x, hcy), "<|>", anchor="mm", font=font_fn(max(10, int(width * .011)), True), fill=white)
    return img


def _draw_marker_draw_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Video-1 Marker Draw card: sweeping hand-drawn circle + curved pointer around key phrase."""
    a1, a2 = accents[0], (251, 146, 60)
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, _blend(bg0, (12, 18, 32), 0.92), a2, _shade(a2, 0.45), radius=28, depth=12, shadow_blur=16)
    d = ImageDraw.Draw(img)
    lead = (node_labels[0] if node_labels else "Golden Rule")[:28]
    focus_word = (node_labels[1] if len(node_labels) > 1 else "Key Secret")[:22]
    note = (node_labels[2] if len(node_labels) > 2 else "Zero wasted scans")[:36]
    cx = (x0 + x1) // 2

    lf = font_fn(max(18, int(width * .022)), False)
    ff = font_fn(max(24, int(width * .029)), True)
    d.text((cx, y0 + int((y1 - y0) * 0.28)), _fit_pixels(d, lead, lf, x1 - x0 - 64, 34), anchor="mm", font=lf, fill=_blend(white, muted, 0.30))
    kw_y = y0 + int((y1 - y0) * 0.54)
    kw_txt = _fit_pixels(d, focus_word, ff, x1 - x0 - 96, 26)
    d.text((cx, kw_y), kw_txt, anchor="mm", font=ff, fill=white)

    # Animated hand-drawn marker oval arc sweeping smoothly around keyword
    rx = max(90, int(d.textlength(kw_txt, font=ff) // 2) + 34)
    ry = max(36, int((y1 - y0) * 0.14))
    sweep_end = -150 + int(355 * min(1.0, max(0.05, p * 1.45)))
    d.arc((cx - rx, kw_y - ry, cx + rx, kw_y + ry), start=-150, end=sweep_end, fill=a2, width=max(4, int(width * .0055)))

    # Curved pointing arrow from top-right to circled keyword
    if p >= 0.30:
        d.arc((cx + rx - 20, y0 + 26, x1 - 24, kw_y + 10), start=-60, end=75, fill=a1, width=3)
        ax, ay = cx + rx + 8, kw_y - 12
        d.polygon([(ax, ay), (ax + 12, ay - 8), (ax + 8, ay + 10)], fill=a1)

    nf = font_fn(max(12, int(width * .013)), True)
    d.text((cx, y1 - int((y1 - y0) * 0.15)), _fit_pixels(d, note, nf, x1 - x0 - 56, 40), anchor="mm", font=nf, fill=a1)
    return img


def _draw_bento_tile_grid_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Video-1 3x3 Bento Tile Grid with spotlight center tile & rotating module highlight."""
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, _blend(bg0, (10, 16, 28), 0.90), accents[0], _shade(accents[0], 0.42), radius=28, depth=10, shadow_blur=14)
    labels = list(node_labels[:4])
    while len(labels) < 4:
        labels.append(f"Module {len(labels)+1}")
    grid_titles = [
        labels[0], "Type", labels[1],
        "Schema", labels[2], "Audit",
        labels[3], "Sync", "SLA OK",
    ]
    gap = 10
    pad = 16
    tw = (x1 - x0 - 2 * pad - 2 * gap) // 3
    th = (y1 - y0 - 2 * pad - 2 * gap) // 3
    rot_idx = int((p * 4) + active_step) % 9
    for idx in range(9):
        r, c = divmod(idx, 3)
        tx0 = x0 + pad + c * (tw + gap)
        ty0 = y0 + pad + r * (th + gap)
        is_center = idx == 4
        is_pulse = idx == rot_idx and not is_center
        col = accents[idx % len(accents)] if (is_center or is_pulse) else _blend(bg0, muted, 0.24)
        img = _clay_card(
            img,
            (tx0 - (4 if is_center else 0), ty0 - (4 if is_center else 0), tx0 + tw + (4 if is_center else 0), ty0 + th + (4 if is_center else 0)),
            _blend(bg0, col, 0.48 if is_center else (0.30 if is_pulse else 0.14)),
            white if is_center else (col if is_pulse else _blend(bg0, muted, 0.35)),
            _shade(col, 0.60 if is_center else 0.25),
            radius=18, depth=10 if is_center else (6 if is_pulse else 3), shadow_blur=10 if is_center else 5,
        )
        d = ImageDraw.Draw(img)
        tf = font_fn(max(13, int(width * .0145)) if is_center else max(11, int(width * .0115)), is_center or is_pulse)
        lines, fn_u, lh, _ = _fit_text_block(d, font_fn, grid_titles[idx], max(13, int(width * .014)) if is_center else max(11, int(width * .0115)), tw - 12, th - 12, 2, 1.0)
        ly = ty0 + th // 2 - (len(lines) - 1) * lh / 2
        for li, ln in enumerate(lines):
            d.text((tx0 + tw // 2, ly + li * lh), ln, anchor="mm", font=fn_u, fill=white if (is_center or is_pulse) else _blend(white, muted, 0.35))
    return img


def _draw_tunnel_helix_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Video-1 Helix + Tunnel Grid card: depth wireframe + dual-strand streaming pulse."""
    a1, a2, a3 = accents[0], accents[1 % len(accents)], (251, 146, 60)
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, (6, 9, 18), a1, _shade(a1, 0.45), radius=28, depth=12, shadow_blur=16)
    d = ImageDraw.Draw(img)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 - int((y1 - y0) * 0.08)

    # Perspective Zoom Tunnel Squares driven continuously by p
    base_span = min(x1 - x0, y1 - y0) * 0.38
    for k in range(5):
        depth_t = ((k / 5.0) + p * 0.65) % 1.0
        scale = 0.22 + 0.78 * (depth_t ** 1.2)
        hw, hh = int(base_span * scale), int(base_span * 0.72 * scale)
        col = _blend(bg0, a1 if k % 2 == 0 else a3, 0.25 + 0.65 * depth_t)
        d.rounded_rectangle((cx - hw, cy - hh, cx + hw, cy + hh), radius=max(6, int(18 * scale)), outline=col, width=2)

    # Dual-strand pulsing Helix Nodes across width
    n_pts = 11
    hx0, hx1 = x0 + 34, x1 - 34
    for i in range(n_pts):
        t = i / max(1, n_pts - 1)
        px = int(hx0 + (hx1 - hx0) * t)
        ang = t * math.pi * 2.4 + p * math.pi * 2.0
        py1 = int(cy + math.sin(ang) * (y1 - y0) * 0.14)
        py2 = int(cy - math.sin(ang) * (y1 - y0) * 0.14)
        d.line((px, py1, px, py2), fill=_blend(bg0, muted, 0.40), width=2)
        r = 7 if i % 2 == 0 else 5
        d.ellipse((px - r, py1 - r, px + r, py1 + r), fill=a3 if i % 3 == 0 else white)
        d.ellipse((px - r, py2 - r, px + r, py2 + r), fill=a1)

    chips = [lbl for lbl in node_labels if lbl][:3] or ["Throughput", "Concurrency", "Scale"]
    cw = (x1 - x0 - 48 - 16) // len(chips)
    cy_chip = y1 - int((y1 - y0) * 0.16)
    for ci, cl in enumerate(chips):
        bx = x0 + 24 + ci * (cw + 8)
        foc = ci == (active_step % len(chips))
        img = _clay_card(img, (bx, cy_chip - 22, bx + cw, cy_chip + 22), _blend(bg0, a1, 0.36 if foc else 0.14), a1 if foc else muted, _shade(a1, 0.45), radius=14, depth=6 if foc else 3, shadow_blur=6)
        d = ImageDraw.Draw(img)
        cf = font_fn(max(11, int(width * .012)), foc)
        d.text((bx + cw // 2, cy_chip), _fit_pixels(d, cl, cf, cw - 12, 18), anchor="mm", font=cf, fill=white if foc else muted)
    return img


def _draw_browser_highlighter_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Video-2 Browser Highlighter + Star Pill card: zoomed web UI + sweeping yellow highlighter."""
    a1, gold = accents[0], (250, 204, 21)
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, (12, 18, 30), a1, _shade(a1, 0.45), radius=26, depth=12, shadow_blur=16)
    d = ImageDraw.Draw(img)

    # Light-mode inner README / Repo viewport like Video 2 for crisp highlighter contrast
    in_pad = 16
    ix0, iy0, ix1, iy1 = x0 + in_pad, y0 + 52, x1 - in_pad, y1 - 54
    d.rounded_rectangle((x0, y0, x1, y0 + 44), radius=24, fill=(24, 34, 54))
    for i, dc in enumerate(((248, 113, 113), (250, 204, 21), (52, 211, 153))):
        d.ellipse((x0 + 20 + i * 18, y0 + 17, x0 + 30 + i * 18, y0 + 27), fill=dc)
    d.text((x0 + 86, y0 + 22), "github.com / cloud-docs", anchor="lm", font=font_fn(max(10, int(width * .011)), False), fill=a1)

    d.rounded_rectangle((ix0, iy0, ix1, iy1), radius=16, fill=(242, 245, 250))
    main_line = (node_labels[0] if node_labels else "Zero-Copy Parquet Sync")[:34]
    sub_line = (node_labels[1] if len(node_labels) > 1 else "Deterministic Schema Guard")[:36]
    # Sweeping yellow marker highlighter bar inside page
    sweep_w = int((ix1 - ix0 - 32) * min(1.0, max(0.20, p * 1.35)))
    hy = iy0 + int((iy1 - iy0) * 0.42)
    d.rounded_rectangle((ix0 + 16, hy - 18, ix0 + 16 + sweep_w, hy + 18), radius=8, fill=(253, 224, 71))
    tf = font_fn(max(15, int(width * .017)), True)
    sf = font_fn(max(12, int(width * .013)), False)
    d.text((ix0 + 22, hy), _fit_pixels(d, main_line, tf, ix1 - ix0 - 44, 38), anchor="lm", font=tf, fill=(15, 23, 42))
    d.text((ix0 + 22, hy + 38), _fit_pixels(d, sub_line, sf, ix1 - ix0 - 44, 42), anchor="lm", font=sf, fill=(51, 65, 85))

    # Top-left floating Gold badge ("23k stars" style) with crisp vector star
    img = _clay_card(img, (x0 + 10, y0 + 30, x0 + 138, y0 + 62), (250, 204, 21), (254, 240, 138), (180, 130, 8), radius=16, depth=6, shadow_blur=8)
    d = ImageDraw.Draw(img)
    st_cx, st_cy = x0 + 28, y0 + 46
    st_pts = [
        (st_cx + int((7 if k % 2 == 0 else 3) * math.cos(math.radians(-90 + k * 36))),
         st_cy + int((7 if k % 2 == 0 else 3) * math.sin(math.radians(-90 + k * 36))))
        for k in range(10)
    ]
    d.polygon(st_pts, fill=(15, 23, 42))
    d.text((st_cx + 12, st_cy), "VERIFIED", anchor="lm", font=font_fn(max(10, int(width * .0105)), True), fill=(15, 23, 42))

    pill_txt = (node_labels[2] if len(node_labels) > 2 else "LIVE REPO WALKTHROUGH")[:28]
    img = _clay_card(img, (x0 + 28, y1 - 44, x1 - 28, y1 - 10), (37, 99, 235), (147, 197, 253), (29, 78, 216), radius=17, depth=5, shadow_blur=6)
    d = ImageDraw.Draw(img)
    d.text(((x0 + x1) // 2, y1 - 27), _fit_pixels(d, pill_txt, font_fn(max(11, int(width * .0115)), True), x1 - x0 - 80, 30), anchor="mm", font=font_fn(max(11, int(width * .0115)), True), fill=white)
    return img


def _draw_extrude_stat_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Video-1 Extrude Type card: bold 3D stacked impact stat/number + snappy takeaway."""
    a1, a3 = accents[0], (239, 68, 68)
    x0, y0, x1, y1 = panel
    img = _clay_card(img, panel, _blend(bg0, a3, 0.24), a3, _shade(a3, 0.55), radius=30, depth=14, shadow_blur=18)
    d = ImageDraw.Draw(img)
    cx, cy = (x0 + x1) // 2, y0 + int((y1 - y0) * 0.44)
    # Find crisp number/stat token from title/labels/metrics, fallback to 10x
    probe = " ".join(node_labels + [str(vd.get("title") or "")])
    m = re.search(r"(\d+(?:\.\d+)?\s*(?:x|%|ms|k|s|\+))", probe, re.IGNORECASE)
    hero_stat = (m.group(1).replace(" ", "") if m else "10x").upper()[:7]
    big_f = font_fn(max(58, int(width * .095)), True)
    # Stacked 3D extrusion layers
    ext_steps = int(4 + 5 * min(1.0, p * 1.4))
    for k in range(ext_steps, 0, -1):
        d.text((cx + k * 2, cy + k * 2), hero_stat, anchor="mm", font=big_f, fill=(10, 14, 24))
    d.text((cx, cy), hero_stat, anchor="mm", font=big_f, fill=white)
    sub_txt = (node_labels[0] if node_labels else "FASTER EXECUTION")[:30]
    sf = font_fn(max(15, int(width * .0175)), True)
    d.text((cx, y1 - int((y1 - y0) * 0.18)), _fit_pixels(d, sub_txt, sf, x1 - x0 - 48, 32), anchor="mm", font=sf, fill=(254, 226, 226))
    return img


def _extract_scene_metrics(
    vd: Dict[str, Any],
    node_labels: List[str],
    layout_mode: str,
    archetype: str,
) -> List[Dict[str, Any]]:
    """Return 2-4 numeric metric items when explicitly supplied or clearly compared."""
    supplied = vd.get("metrics")
    if isinstance(supplied, list):
        clean: List[Dict[str, Any]] = []
        for item in supplied[:4]:
            if not isinstance(item, dict):
                continue
            val = _safe_float(item.get("value"), -1.0)
            lbl = str(item.get("label") or "").strip()[:22]
            if lbl and val > 0:
                clean.append({
                    "label": lbl,
                    "value": val,
                    "unit": str(item.get("unit") or "").strip()[:10],
                    "tone": str(item.get("tone") or "").strip().lower(),
                })
        if len(clean) >= 2:
            return clean
    if layout_mode not in {"compare", "radar"} and archetype not in {"split_vs_hook"}:
        return []
    extracted: List[Dict[str, Any]] = []
    for label in node_labels[:4]:
        m = _METRIC_TOKEN_RE.search(label)
        if not m:
            continue
        val = _safe_float(m.group(1), -1.0)
        if val <= 0:
            continue
        unit = (m.group(2) or "").strip()
        short_lbl = _METRIC_TOKEN_RE.sub("", label).strip(" :-|·") or label
        low = label.lower()
        tone = "warn" if any(k in low for k in ("full", "slow", "before", "without", "bad", "high")) else (
            "good" if any(k in low for k in ("index", "fast", "after", "with", "btree", "cache", "opt")) else ""
        )
        extracted.append({"label": short_lbl[:20], "value": val, "unit": unit, "tone": tone})
    return extracted if len(extracted) >= 2 else []


def _draw_mobile_app_mockup_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Realistic 9:16 mobile smartphone screen mockup with live animated cards & status pills."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    cx = (x0 + x1) // 2
    pw = int((x1 - x0) * 0.72)
    px0, px1 = cx - pw // 2, cx + pw // 2
    py0, py1 = y0 + 4, y1 - 4
    img = _clay_card(img, (px0, py0, px1, py1), (10, 16, 30), a1, _shade(a1, 0.58), radius=36, depth=14)
    d = ImageDraw.Draw(img)
    # Dynamic Island + Status Bar
    di_w = max(72, int(pw * 0.30))
    d.rounded_rectangle((cx - di_w // 2, py0 + 14, cx + di_w // 2, py0 + 34), radius=10, fill=(4, 7, 14))
    d.ellipse((cx + di_w // 2 - 20, py0 + 19, cx + di_w // 2 - 10, py0 + 29), fill=(26, 56, 92))
    st_f = font(max(10, int(width * .010)), True)
    d.text((px0 + 24, py0 + 24), "9:41", anchor="lm", font=st_f, fill=white)
    d.text((px1 - 24, py0 + 24), "5G  100%", anchor="rm", font=st_f, fill=a3)

    # Top App Header inside Phone
    hdr_y0, hdr_y1 = py0 + 48, py0 + 96
    d.rounded_rectangle((px0 + 16, hdr_y0, px1 - 16, hdr_y1), radius=14, fill=_blend((14, 24, 44), a1, 0.22))
    app_title = str(vd.get("title") or "Live Mobile App")[:22]
    d.text((px0 + 30, (hdr_y0 + hdr_y1) // 2), _fit_pixels(d, app_title, font(max(12, int(width * .013)), True), pw - 110, 22), anchor="lm", font=font(max(12, int(width * .013)), True), fill=white)
    d.rounded_rectangle((px1 - 84, hdr_y0 + 10, px1 - 26, hdr_y1 - 10), radius=10, fill=(16, 185, 129))
    d.text((px1 - 55, (hdr_y0 + hdr_y1) // 2), "LIVE", anchor="mm", font=font(max(9, int(width * .0095)), True), fill=(4, 18, 12))

    # Staggered Mobile Feed Items
    items = (node_labels[:4] if node_labels else ["Incoming Event", "Stream Sync", "Alert Verified", "Push Sent"])
    n_it = len(items)
    act = min(active_step, max(0, n_it - 1))
    top_f = hdr_y1 + 16
    bot_f = py1 - 30
    row_h = min(int(height * .078), max(46, (bot_f - top_f - 10 * (n_it - 1)) // max(1, n_it)))
    for i, lbl in enumerate(items):
        ry0 = top_f + i * (row_h + 10)
        ry1 = ry0 + row_h
        col = [a1, a3, a2, (52, 211, 153)][i % 4]
        focused = i == act
        pop = 4 if focused else 0
        img = _clay_card(
            img,
            (px0 + 18 - pop, ry0 - pop // 2, px1 - 18 + pop, ry1 + pop // 2),
            _blend((14, 22, 40), col, 0.30 if focused else 0.12),
            col if focused else _blend(muted, bg0, 0.35),
            _shade(col, 0.50 if focused else 0.22),
            radius=16,
            depth=6 if focused else 3,
            shadow_blur=6,
        )
        img, drew = _draw_card_node_badge(img, lbl, px0 + 44, (ry0 + ry1) // 2, max(16, int(row_h * 0.44)), col)
        d = ImageDraw.Draw(img)
        if not drew:
            d.ellipse((px0 + 34, (ry0 + ry1) // 2 - 8, px0 + 50, (ry0 + ry1) // 2 + 8), fill=col)
        rf = font(max(13, int(width * .014)), focused)
        d.text((px0 + 68, (ry0 + ry1) // 2), _fit_pixels(d, lbl, rf, pw - 135, 24), anchor="lm", font=rf, fill=white if focused else _blend(white, muted, 0.35))
        tag = "ACTIVE" if focused else ("OK" if i < act else "QUEUED")
        d.text((px1 - 30, (ry0 + ry1) // 2), tag, anchor="rm", font=font(max(9, int(width * .0095)), True), fill=col if focused else muted)
    # Home bar
    d.rounded_rectangle((cx - 48, py1 - 16, cx + 48, py1 - 11), radius=3, fill=_blend(muted, white, 0.35))
    return img


def _draw_chat_thread_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Modern left/right chat dialogue thread popping messages cleanly across beats."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    img = _clay_card(img, (x0, y0, x1, y1), (10, 16, 30), a2, _shade(a2, 0.52), radius=24, depth=10)
    d = ImageDraw.Draw(img)
    hdr_h = int(height * .048)
    d.rounded_rectangle((x0 + 8, y0 + 8, x1 - 8, y0 + hdr_h), radius=16, fill=_blend((14, 24, 46), a1, 0.20))
    d.ellipse((x0 + 24, y0 + 8 + (hdr_h - 8) // 2 - 6, x0 + 36, y0 + 8 + (hdr_h - 8) // 2 + 6), fill=(52, 211, 153))
    d.text((x0 + 48, y0 + 8 + (hdr_h - 8) // 2), _fit_pixels(d, f"THREAD · {str(vd.get('title') or 'LIVE REVIEW')[:26]}", font(max(11, int(width * .0115)), True), x1 - x0 - 90, 28), anchor="lm", font=font(max(11, int(width * .0115)), True), fill=white)

    msgs = (node_labels[:4] if node_labels else ["Check input schema", "Detected null key", "Apply clean rule", "Verified 100%"])
    act = min(active_step, max(0, len(msgs) - 1))
    top_m = y0 + hdr_h + 18
    bot_m = y1 - 18
    slot_h = (bot_m - top_m - 12 * (len(msgs) - 1)) // max(1, len(msgs))
    bw_max = int((x1 - x0) * 0.72)
    for i, msg in enumerate(msgs):
        is_right = i % 2 == 1
        my0 = top_m + i * (slot_h + 12)
        my1 = my0 + slot_h
        col = a3 if is_right else a1
        focused = i == act
        future = i > act
        bx_a = (x1 - 24 - bw_max) if is_right else (x0 + 62)
        bx_b = (x1 - 62) if is_right else (x0 + 24 + bw_max)
        if not is_right:
            bx_a, bx_b = x0 + 62, min(x1 - 24, x0 + 62 + bw_max)
        else:
            bx_b, bx_a = x1 - 62, max(x0 + 24, x1 - 62 - bw_max)
        ax = x1 - 36 if is_right else x0 + 36
        ay = (my0 + my1) // 2
        d.ellipse((ax - 15, ay - 15, ax + 15, ay + 15), fill=_shade(col, 0.45), outline=col, width=2)
        d.text((ax, ay), "AI" if is_right else "Q", anchor="mm", font=font(max(10, int(width * .010)), True), fill=white)
        img = _clay_card(
            img,
            (bx_a, my0, bx_b, my1),
            _blend((14, 22, 40), col, 0.32 if focused else (0.14 if not future else 0.06)),
            col if focused else _blend(muted, bg0, 0.35),
            _shade(col, 0.50 if focused else 0.22),
            radius=18,
            depth=6 if focused else 3,
            shadow_blur=6,
        )
        d = ImageDraw.Draw(img)
        mf = font(max(13, int(width * .014)), focused)
        d.text((bx_a + 18, (my0 + my1) // 2), _fit_pixels(d, msg, mf, (bx_b - bx_a) - 62, 30), anchor="lm", font=mf, fill=white if not future else muted)
        d.text((bx_b - 14, my1 - 12), "✓✓" if not future else "…", anchor="rb", font=font(max(10, int(width * .010)), True), fill=(52, 211, 153) if not future else muted)
    return img


def _draw_pr_diff_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """GitHub Pull Request diff card with red removed lines, green added lines & MERGED badge."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    img = _clay_card(img, (x0, y0, x1, y1), (11, 15, 25), (168, 85, 247), _shade((168, 85, 247), 0.50), radius=24, depth=10)
    d = ImageDraw.Draw(img)
    hdr_y1 = y0 + int(height * .058)
    d.rounded_rectangle((x0 + 10, y0 + 10, x1 - 10, hdr_y1), radius=14, fill=(18, 24, 40))
    d.rounded_rectangle((x0 + 22, y0 + 18, x0 + 128, hdr_y1 - 8), radius=12, fill=(139, 92, 246))
    d.text((x0 + 75, (y0 + 10 + hdr_y1) // 2), "MERGED ✓" if p > 0.5 else "OPEN PR", anchor="mm", font=font(max(10, int(width * .0105)), True), fill=white)
    pr_title = str(vd.get("title") or "feat/pipeline-upgrade")[:28]
    d.text((x0 + 144, (y0 + 10 + hdr_y1) // 2), _fit_pixels(d, f"main <- {pr_title}", font(max(12, int(width * .0125)), True), x1 - x0 - 250, 28), anchor="lm", font=font(max(12, int(width * .0125)), True), fill=white)
    d.text((x1 - 24, (y0 + 10 + hdr_y1) // 2), "+142  -28", anchor="rm", font=font(max(11, int(width * .011)), True), fill=(52, 211, 153))

    items = (node_labels[:4] if node_labels else ["Full Table Scan (Slow)", "Add Partition Filter", "Enable Streaming Sink", "Zero-Downtime Check"])
    top_d = hdr_y1 + 18
    bot_d = y1 - 22
    rh = (bot_d - top_d - 10 * (len(items) - 1)) // max(1, len(items))
    act = min(active_step, max(0, len(items) - 1))
    for i, line in enumerate(items):
        ry0 = top_d + i * (rh + 10)
        ry1 = ry0 + rh
        is_del = i == 0
        col = (248, 113, 113) if is_del else (52, 211, 153)
        focused = i == act
        d.rounded_rectangle((x0 + 20, ry0, x1 - 20, ry1), radius=12, fill=_blend((12, 18, 30), col, 0.28 if focused else 0.14), outline=col if focused else _blend(col, bg0, 0.65), width=2 if focused else 1)
        d.text((x0 + 38, (ry0 + ry1) // 2), "-" if is_del else "+", anchor="mm", font=font(max(18, int(width * .019)), True), fill=col)
        lf = font(max(13, int(width * .014)), focused)
        d.text((x0 + 62, (ry0 + ry1) // 2), _fit_pixels(d, line, lf, x1 - x0 - 150, 28), anchor="lm", font=lf, fill=white)
        d.text((x1 - 34, (ry0 + ry1) // 2), "OLD" if is_del else "PRO", anchor="rm", font=font(max(9, int(width * .0095)), True), fill=col)
    return img


def _draw_mcq_quiz_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Interactive A/B/C/D MCQ quiz card with sweeping highlight & winner reveal."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    img = _clay_card(img, (x0, y0, x1, y1), (11, 17, 32), a3, _shade(a3, 0.52), radius=24, depth=10)
    d = ImageDraw.Draw(img)
    qh = int(height * .055)
    d.rounded_rectangle((x0 + 16, y0 + 14, x1 - 16, y0 + 14 + qh), radius=14, fill=_blend((16, 26, 48), a3, 0.22))
    q_title = str(vd.get("subtitle") or vd.get("title") or "QUICK CHECK QUIZ")
    d.text((x0 + 32, y0 + 14 + qh // 2), _fit_pixels(d, f"QUIZ · {q_title}", font(max(12, int(width * .0125)), True), x1 - x0 - 150, 34), anchor="lm", font=font(max(12, int(width * .0125)), True), fill=white)
    d.text((x1 - 30, y0 + 14 + qh // 2), "ANSWER ✓" if p > 0.65 else "PICK 1", anchor="rm", font=font(max(10, int(width * .0105)), True), fill=(52, 211, 153) if p > 0.65 else a3)

    opts = (node_labels[:4] if node_labels else ["Option A", "Option B", "Option C", "Option D"])
    letters = ("A", "B", "C", "D")
    top_o = y0 + 14 + qh + 16
    bot_o = y1 - 18
    oh = (bot_o - top_o - 10 * (len(opts) - 1)) // max(1, len(opts))
    winner = len(opts) - 1 if len(opts) <= 2 else 1
    scan_idx = int(p * len(opts)) % len(opts) if p < 0.65 else winner
    for i, opt in enumerate(opts):
        oy0 = top_o + i * (oh + 10)
        oy1 = oy0 + oh
        is_win = p >= 0.65 and i == winner
        is_cur = i == scan_idx
        col = (52, 211, 153) if is_win else (a1 if is_cur else muted)
        img = _clay_card(
            img,
            (x0 + 18, oy0, x1 - 18, oy1),
            _blend((14, 22, 40), col, 0.34 if is_win else (0.24 if is_cur else 0.08)),
            col if (is_win or is_cur) else _blend(muted, bg0, 0.4),
            _shade(col, 0.50 if (is_win or is_cur) else 0.22),
            radius=16,
            depth=7 if (is_win or is_cur) else 3,
            shadow_blur=6,
        )
        d = ImageDraw.Draw(img)
        d.ellipse((x0 + 34, (oy0 + oy1) // 2 - 16, x0 + 66, (oy0 + oy1) // 2 + 16), fill=col)
        d.text((x0 + 50, (oy0 + oy1) // 2), letters[i], anchor="mm", font=font(max(13, int(width * .013)), True), fill=(6, 12, 22))
        of = font(max(14, int(width * .0145)), is_win or is_cur)
        d.text((x0 + 82, (oy0 + oy1) // 2), _fit_pixels(d, opt, of, x1 - x0 - 175, 28), anchor="lm", font=of, fill=white)
        if is_win:
            d.text((x1 - 34, (oy0 + oy1) // 2), "BEST ✓", anchor="rm", font=font(max(10, int(width * .0105)), True), fill=(52, 211, 153))
    return img


def _draw_prompt_agent_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """AI Prompt -> Agent Tool Calls -> Streaming Response execution card."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    img = _clay_card(img, (x0, y0, x1, y1), (10, 16, 30), a1, _shade(a1, 0.54), radius=24, depth=10)
    d = ImageDraw.Draw(img)
    # Prompt Bubble
    pr_y1 = y0 + int((y1 - y0) * 0.25)
    d.rounded_rectangle((x0 + 18, y0 + 16, x1 - 18, pr_y1), radius=16, fill=(18, 28, 48), outline=a1, width=2)
    d.text((x0 + 34, y0 + 34), "USER PROMPT", anchor="lm", font=font(max(10, int(width * .010)), True), fill=a1)
    pr_txt = str(vd.get("title") or "Optimize & automate workflow")
    d.text((x0 + 34, (y0 + 46 + pr_y1) // 2), _fit_pixels(d, f"> {pr_txt}", font(max(14, int(width * .0145)), True), x1 - x0 - 76, 36), anchor="lm", font=font(max(14, int(width * .0145)), True), fill=white)

    # Tool-Calling Chips row
    items = (node_labels[:3] if node_labels else ["Parse Context", "Execute Tool", "Verify Output"])
    tr_y0, tr_y1 = pr_y1 + 14, pr_y1 + int((y1 - y0) * 0.22)
    cw = (x1 - x0 - 36 - 12 * (len(items) - 1)) // max(1, len(items))
    act = min(active_step, max(0, len(items) - 1))
    for i, step in enumerate(items):
        cx0 = x0 + 18 + i * (cw + 12)
        col = accents[i % 4]
        focused = i == act
        img = _clay_card(img, (cx0, tr_y0, cx0 + cw, tr_y1), _blend((12, 20, 38), col, 0.34 if focused else 0.14), col if focused else _blend(muted, bg0, 0.4), _shade(col, 0.5), radius=14, depth=5 if focused else 2, shadow_blur=5)
        img, _ = _draw_card_node_badge(img, step, cx0 + cw // 2, tr_y0 + 22, 18, col)
        d = ImageDraw.Draw(img)
        d.text((cx0 + cw // 2, tr_y1 - 20), _fit_pixels(d, step, font(max(11, int(width * .011)), focused), cw - 16, 18), anchor="mm", font=font(max(11, int(width * .011)), focused), fill=white if focused else muted)

    # Agent Output Box
    out_y0, out_y1 = tr_y1 + 16, y1 - 18
    d.rounded_rectangle((x0 + 18, out_y0, x1 - 18, out_y1), radius=16, fill=(10, 26, 34), outline=(52, 211, 153), width=2)
    d.text((x0 + 34, out_y0 + 22), "AGENT OUTPUT · VERIFIED", anchor="lm", font=font(max(10, int(width * .010)), True), fill=(52, 211, 153))
    out_lbl = (node_labels[-1] if node_labels else str(vd.get("subtitle") or "Pipeline Verified & Deployed"))
    ol_lines, ol_font, ol_lh, _ = _fit_text_block(d, font, out_lbl, max(16, int(width * .017)), x1 - x0 - 70, out_y1 - out_y0 - 44, 3)
    ol_y0 = (out_y0 + 30 + out_y1) // 2 - (len(ol_lines) - 1) * ol_lh / 2
    for oi, oline in enumerate(ol_lines):
        d.text(((x0 + x1) // 2, ol_y0 + oi * ol_lh), oline, anchor="mm", font=ol_font, fill=white)
    return img


def _draw_kpi_glass_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """2x2 Dark Glassmorphism KPI metric tiles with ascending sparklines & delta pills."""
    x0, y0, x1, y1 = panel
    items = (node_labels[:4] if node_labels else ["Throughput", "Latency", "Accuracy", "Uptime"])
    while len(items) < 4:
        items.append(items[len(items) % max(1, len(items))])
    fake_nums = ["99.9%", "14ms", "3.8x", "ZERO"]
    gap = 14
    cw = (x1 - x0 - gap) // 2
    ch = (y1 - y0 - gap) // 2
    act = min(active_step, 3)
    for i in range(4):
        col_i, row_i = i % 2, i // 2
        tx0 = x0 + col_i * (cw + gap)
        ty0 = y0 + row_i * (ch + gap)
        tx1, ty1 = tx0 + cw, ty0 + ch
        col = accents[i % 4]
        focused = i == act
        pop = 4 if focused else 0
        img = _clay_card(
            img,
            (tx0 - pop, ty0 - pop, tx1 + pop, ty1 + pop),
            _blend((12, 20, 36), col, 0.28 if focused else 0.14),
            col if focused else _blend(col, white, 0.22),
            _shade(col, 0.52 if focused else 0.24),
            radius=22,
            depth=10 if focused else 5,
            shadow_blur=8,
        )
        d = ImageDraw.Draw(img)
        d.text((tx0 + 20, ty0 + 24), _fit_pixels(d, items[i], font(max(12, int(width * .012)), True), cw - 70, 20), anchor="lm", font=font(max(12, int(width * .012)), True), fill=muted)
        # Hero KPI value
        val_s = fake_nums[i]
        d.text((tx0 + 20, (ty0 + ty1) // 2 - 4), val_s, anchor="lm", font=font(max(24, int(width * .026)), True), fill=white if focused else col)
        # Sparkline polyline at bottom of tile
        pts = []
        sx0, sx1 = tx0 + 20, tx1 - 20
        sy_base = ty1 - 24
        for si in range(6):
            sp_x = int(sx0 + (sx1 - sx0) * si / 5)
            sp_y = int(sy_base - (10 + 18 * ((si + i) % 4) / 3) * (0.65 + 0.35 * math.sin(2 * math.pi * p + i)))
            pts.append((sp_x, sp_y))
        d.line(pts, fill=col, width=3)
        d.ellipse((pts[-1][0] - 4, pts[-1][1] - 4, pts[-1][0] + 4, pts[-1][1] + 4), fill=white)
    return img


def _draw_notification_stack_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Stacked floating 3D alert/event notification cards popping in sequence."""
    x0, y0, x1, y1 = panel
    items = (node_labels[:4] if node_labels else ["Event Triggered", "Schema Validated", "Sync Complete", "Audit Saved"])
    tags = ("NOW", "2s AGO", "5s AGO", "OK")
    n_it = len(items)
    act = min(active_step, max(0, n_it - 1))
    rh = min(int(height * .082), max(54, (y1 - y0 - 14 * (n_it - 1)) // max(1, n_it)))
    start_y = (y0 + y1) // 2 - (n_it * rh + (n_it - 1) * 14) // 2
    for i, item in enumerate(items):
        ry0 = start_y + i * (rh + 14)
        ry1 = ry0 + rh
        indent = 16 if i % 2 else 0
        col = accents[i % 4]
        focused = i == act
        pop = 5 if focused else 0
        img = _clay_card(
            img,
            (x0 + indent - pop, ry0 - pop // 2, x1 - (16 - indent) + pop, ry1 + pop // 2),
            _blend((12, 20, 36), col, 0.34 if focused else 0.14),
            col if focused else _blend(muted, bg0, 0.35),
            _shade(col, 0.56 if focused else 0.24),
            radius=20,
            depth=8 if focused else 4,
            shadow_blur=8,
        )
        img, drew = _draw_card_node_badge(img, item, x0 + indent + 40, (ry0 + ry1) // 2, max(20, int(rh * 0.44)), col)
        d = ImageDraw.Draw(img)
        if not drew:
            d.ellipse((x0 + indent + 24, (ry0 + ry1) // 2 - 10, x0 + indent + 44, (ry0 + ry1) // 2 + 10), fill=col)
        nf = font(max(14, int(width * .015)), focused)
        d.text((x0 + indent + 78, (ry0 + ry1) // 2), _fit_pixels(d, item, nf, x1 - x0 - 190, 26), anchor="lm", font=nf, fill=white)
        d.rounded_rectangle((x1 - (16 - indent) - 96, (ry0 + ry1) // 2 - 14, x1 - (16 - indent) - 16, (ry0 + ry1) // 2 + 14), radius=10, fill=_shade(col, 0.45))
        d.text((x1 - (16 - indent) - 56, (ry0 + ry1) // 2), tags[i % len(tags)], anchor="mm", font=font(max(9, int(width * .0095)), True), fill=white)
    return img


def _draw_iam_security_matrix_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Zero-Trust RBAC & Security Policy permission matrix with ALLOW/DENY pills."""
    x0, y0, x1, y1 = panel
    sec_col = (52, 211, 153)
    img = _clay_card(img, (x0, y0, x1, y1), (9, 18, 28), sec_col, _shade(sec_col, 0.52), radius=24, depth=10)
    d = ImageDraw.Draw(img)
    hdr_y1 = y0 + int(height * .054)
    d.rounded_rectangle((x0 + 12, y0 + 12, x1 - 12, hdr_y1), radius=14, fill=(14, 34, 42))
    d.text((x0 + 28, (y0 + 12 + hdr_y1) // 2), "ZERO-TRUST POLICY MATRIX", anchor="lm", font=font(max(12, int(width * .012)), True), fill=sec_col)
    d.text((x1 - 26, (y0 + 12 + hdr_y1) // 2), "AES-256", anchor="rm", font=font(max(11, int(width * .011)), True), fill=white)

    rows = (node_labels[:4] if node_labels else ["Raw PII Read", "Masked View", "Audit Log", "Admin Key"])
    top_r = hdr_y1 + 16
    bot_r = y1 - 18
    rh = (bot_r - top_r - 10 * (len(rows) - 1)) // max(1, len(rows))
    act = min(active_step, max(0, len(rows) - 1))
    for i, rname in enumerate(rows):
        ry0 = top_r + i * (rh + 10)
        ry1 = ry0 + rh
        is_deny = i == 0 or any(k in rname.lower() for k in ("unmask", "raw", "deny", "block", "public", "leak"))
        col = (248, 113, 113) if is_deny else sec_col
        focused = i == act
        d.rounded_rectangle((x0 + 18, ry0, x1 - 18, ry1), radius=14, fill=_blend((10, 18, 30), col, 0.28 if focused else 0.11), outline=col if focused else _blend(muted, bg0, 0.45), width=2 if focused else 1)
        rf = font(max(13, int(width * .014)), focused)
        d.text((x0 + 36, (ry0 + ry1) // 2), _fit_pixels(d, rname, rf, x1 - x0 - 200, 26), anchor="lm", font=rf, fill=white)
        badge_txt = "DENY ✕" if is_deny else "ALLOW ✓"
        d.rounded_rectangle((x1 - 134, (ry0 + ry1) // 2 - 16, x1 - 30, (ry0 + ry1) // 2 + 16), radius=12, fill=col)
        d.text((x1 - 82, (ry0 + ry1) // 2), badge_txt, anchor="mm", font=font(max(10, int(width * .0105)), True), fill=(8, 14, 20))
    return img


def _draw_api_request_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """REST/Webhook Request -> Status -> JSON Response inspector card."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    img = _clay_card(img, (x0, y0, x1, y1), (9, 15, 28), a1, _shade(a1, 0.54), radius=24, depth=10)
    d = ImageDraw.Draw(img)
    req_y1 = y0 + int((y1 - y0) * 0.24)
    d.rounded_rectangle((x0 + 18, y0 + 16, x1 - 18, req_y1), radius=16, fill=(14, 26, 48), outline=a1, width=2)
    d.rounded_rectangle((x0 + 30, y0 + 26, x0 + 104, req_y1 - 10), radius=10, fill=a1)
    d.text((x0 + 67, (y0 + 16 + req_y1) // 2), "POST", anchor="mm", font=font(max(12, int(width * .0125)), True), fill=(6, 12, 22))
    ep = f"/v1/{str(vd.get('domain') or 'data').replace('_','-')}/events"
    d.text((x0 + 120, (y0 + 16 + req_y1) // 2), _fit_pixels(d, ep, font(max(14, int(width * .0145)), True), x1 - x0 - 155, 32), anchor="lm", font=font(max(14, int(width * .0145)), True), fill=white)

    # Response Pill + Body
    res_y0 = req_y1 + 26
    d.line(((x0 + x1) // 2, req_y1 + 2, (x0 + x1) // 2, res_y0 - 2), fill=a3, width=4)
    dot_y = int(req_y1 + (res_y0 - req_y1) * ((p * 2.0) % 1.0))
    d.ellipse(((x0 + x1) // 2 - 6, dot_y - 6, (x0 + x1) // 2 + 6, dot_y + 6), fill=white)
    d.rounded_rectangle((x0 + 18, res_y0, x1 - 18, y1 - 18), radius=16, fill=(10, 22, 34), outline=(52, 211, 153), width=2)
    d.rounded_rectangle((x0 + 30, res_y0 + 14, x0 + 150, res_y0 + 44), radius=10, fill=(52, 211, 153))
    d.text((x0 + 90, res_y0 + 29), "200 OK · 12ms", anchor="mm", font=font(max(10, int(width * .0105)), True), fill=(6, 18, 12))
    items = (node_labels[:3] if node_labels else ["status: active", "sync: true", "latency_ms: 12"])
    for i, kv in enumerate(items):
        ky = res_y0 + 74 + i * int(height * .048)
        if ky < y1 - 28:
            d.text((x0 + 36, ky), _fit_pixels(d, f'"{kv.lower().replace(" ", "_")}": "verified"', font(max(13, int(width * .0135)), i == active_step % 3), x1 - x0 - 80, 34), anchor="lm", font=font(max(13, int(width * .0135)), i == active_step % 3), fill=a3 if i == active_step % 3 else white)
    return img


def _draw_roadmap_timeline_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Vertical glowing milestone / CI-CD stage rail with traveling signal pulse."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    items = (node_labels[:4] if node_labels else ["Build", "Test", "Stage", "Production"])
    n_it = len(items)
    act = min(active_step, max(0, n_it - 1))
    rail_x = x0 + 38
    top_r = y0 + 24
    bot_r = y1 - 24
    rh = (bot_r - top_r - 12 * (n_it - 1)) // max(1, n_it)
    d = ImageDraw.Draw(img)
    d.line((rail_x, top_r + rh // 2, rail_x, bot_r - rh // 2), fill=_shade(a1, 0.45), width=5)
    pulse_y = int((top_r + rh // 2) + ((bot_r - top_r - rh) * (p % 1.0)))
    d.line((rail_x, top_r + rh // 2, rail_x, pulse_y), fill=a3, width=6)
    d.ellipse((rail_x - 8, pulse_y - 8, rail_x + 8, pulse_y + 8), fill=white, outline=a3, width=2)
    for i, stage in enumerate(items):
        ry0 = top_r + i * (rh + 12)
        ry1 = ry0 + rh
        cy = (ry0 + ry1) // 2
        col = accents[i % 4]
        focused = i == act
        d.ellipse((rail_x - 16, cy - 16, rail_x + 16, cy + 16), fill=col if (focused or i < act) else bg0, outline=col, width=3)
        d.text((rail_x, cy), str(i + 1), anchor="mm", font=font(max(12, int(width * .012)), True), fill=(6, 12, 22) if (focused or i < act) else white)
        img = _clay_card(img, (rail_x + 30, ry0, x1 - 6, ry1), _blend((12, 20, 36), col, 0.30 if focused else 0.12), col if focused else _blend(muted, bg0, 0.38), _shade(col, 0.50 if focused else 0.22), radius=18, depth=7 if focused else 3, shadow_blur=7)
        img, _ = _draw_card_node_badge(img, stage, x1 - 44, cy, max(18, int(rh * 0.42)), col)
        d = ImageDraw.Draw(img)
        sf = font(max(14, int(width * .015)), focused)
        d.text((rail_x + 50, cy), _fit_pixels(d, stage, sf, x1 - rail_x - 120, 26), anchor="lm", font=sf, fill=white)
    return img


def _draw_flashcard_flip_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Editorial high-contrast Myth vs Truth / Concept flashcard flip layout."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    col = a3 if p >= 0.45 else (248, 113, 113)
    img = _clay_card(img, (x0 + 10, y0 + 10, x1 - 10, y1 - 10), _blend((10, 18, 32), col, 0.22), col, _shade(col, 0.55), radius=28, depth=12)
    d = ImageDraw.Draw(img)
    pill_txt = "CORE TRUTH ✓" if p >= 0.45 else "COMMON MYTH ✕"
    d.rounded_rectangle(((x0 + x1) // 2 - 110, y0 + 28, (x0 + x1) // 2 + 110, y0 + 64), radius=18, fill=col)
    d.text(((x0 + x1) // 2, y0 + 46), pill_txt, anchor="mm", font=font(max(12, int(width * .012)), True), fill=(6, 12, 22))
    hero_line = (node_labels[1] if (p >= 0.45 and len(node_labels) > 1) else (node_labels[0] if node_labels else str(vd.get("title") or "Key Concept")))
    fl_lines, fl_font, fl_lh, _ = _fit_text_block(d, font, hero_line, max(24, int(width * .025)), x1 - x0 - 90, int((y1 - y0) * 0.48), 3)
    fl_y0 = (y0 + 70 + y1 - 70) // 2 - (len(fl_lines) - 1) * fl_lh / 2
    for fi, fline in enumerate(fl_lines):
        d.text(((x0 + x1) // 2, fl_y0 + fi * fl_lh), fline, anchor="mm", font=fl_font, fill=white)
    sub_hint = str(vd.get("subtitle") or "Remember this in production")
    d.text(((x0 + x1) // 2, y1 - 42), _fit_pixels(d, sub_hint, font(max(13, int(width * .0135))), x1 - x0 - 80, 44), anchor="mm", font=font(max(13, int(width * .0135))), fill=muted)
    return img


def _draw_scoreboard_leaderboard_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    node_labels: List[str],
    vd: Dict[str, Any],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    accents: List[tuple[int, int, int]],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    width: int,
    height: int,
) -> Image.Image:
    """Ranked Top-3/4 benchmark scoreboard with animated progress bars & #1/#2/#3 badges."""
    x0, y0, x1, y1 = panel
    a1, a2, a3, _ = (list(accents) + [accents[0]] * 4)[:4]
    img = _clay_card(img, (x0, y0, x1, y1), (10, 16, 30), a1, _shade(a1, 0.50), radius=24, depth=10)
    d = ImageDraw.Draw(img)
    items = (node_labels[:4] if node_labels else ["Tier 1 Engine", "Tier 2 Cache", "Tier 3 Batch", "Baseline"])
    scores = [96, 84, 68, 42]
    medals = ("#1", "#2", "#3", "#4")
    top_s = y0 + 22
    bot_s = y1 - 22
    rh = (bot_s - top_s - 12 * (len(items) - 1)) // max(1, len(items))
    ease = _ease_camera(min(1.0, p / 0.60), "ease_out")
    act = min(active_step, max(0, len(items) - 1))
    for i, item in enumerate(items):
        ry0 = top_s + i * (rh + 12)
        ry1 = ry0 + rh
        col = (52, 211, 153) if i == 0 else accents[i % 4]
        focused = i == act
        d.rounded_rectangle((x0 + 18, ry0, x1 - 18, ry1), radius=14, fill=_blend((12, 20, 36), col, 0.26 if focused else 0.10), outline=col if focused else _blend(muted, bg0, 0.4), width=2 if focused else 1)
        d.rounded_rectangle((x0 + 28, ry0 + 10, x0 + 70, ry1 - 10), radius=10, fill=col)
        d.text((x0 + 49, (ry0 + ry1) // 2), medals[i], anchor="mm", font=font(max(13, int(width * .013)), True), fill=(6, 12, 22))
        d.text((x0 + 84, ry0 + 20), _fit_pixels(d, item, font(max(13, int(width * .014)), focused), x1 - x0 - 180, 24), anchor="lm", font=font(max(13, int(width * .014)), focused), fill=white)
        bar_x0, bar_x1 = x0 + 84, x1 - 90
        bar_y0, bar_y1 = ry1 - 22, ry1 - 12
        d.rounded_rectangle((bar_x0, bar_y0, bar_x1, bar_y1), radius=5, fill=(22, 34, 56))
        bw = max(12, int((bar_x1 - bar_x0) * (scores[i] / 100.0) * ease))
        d.rounded_rectangle((bar_x0, bar_y0, bar_x0 + bw, bar_y1), radius=5, fill=col)
        d.text((x1 - 30, (ry0 + ry1) // 2), f"{int(scores[i] * ease)}%", anchor="rm", font=font(max(13, int(width * .0135)), True), fill=col)
    return img


def _draw_metric_bars_card(
    img: Image.Image,
    panel: tuple[int, int, int, int],
    metrics: List[Dict[str, Any]],
    active_step: int,
    p: float,
    bg0: tuple[int, int, int],
    bg1: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font_fn: Any,
    width: int,
    height: int,
    chart_asset: Optional[str] = None,
) -> Image.Image:
    """Render crisp dynamic metric comparison bars paired with charts_graphs SVG motif."""
    img = _clay_card(
        img, panel, _blend(bg0, (10, 16, 28), 0.90), accents[0], _shade(_blend(bg0, accents[0], 0.22), 0.65), radius=26, depth=12
    )
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = panel

    hdr_m_font = font_fn(max(11, int(width * .0115)), True)
    d.text(
        (x0 + 24, y0 + 24),
        _fit_pixels(d, "BENCHMARK METRICS · LIVE SCALE", hdr_m_font, x1 - x0 - 150, 36),
        anchor="lm",
        font=hdr_m_font,
        fill=accents[2 % len(accents)],
    )

    # Frame-animated SLA gauge complements the quantitative metric bars below.
    sla_metric = next(
        (m for m in metrics if "%" in str(m.get("unit") or "") or any(k in str(m.get("label") or "").lower() for k in ("sla", "uptime", "availability", "success rate"))),
        None,
    )
    if sla_metric is not None:
        sla_value = float(sla_metric.get("value", 0.0))
        if 0.0 <= sla_value <= 1.0:
            sla_value *= 100.0
        sla_value = max(0.0, min(100.0, sla_value))
        gauge_progress = _ease_camera(min(1.0, max(0.0, p) / 0.38), "ease_out")
        shown_pct = sla_value * gauge_progress
        gr = max(24, int(width * .031))
        gx, gy = x1 - gr - 28, y0 + gr + 12
        gauge_draw = ImageDraw.Draw(img, "RGBA")
        gauge_draw.arc((gx - gr, gy - gr, gx + gr, gy + gr), 180, 360, fill=(30, 41, 59, 255), width=max(5, gr // 5))
        if shown_pct > 0:
            gauge_draw.arc((gx - gr, gy - gr, gx + gr, gy + gr), 180, int(180 + 1.8 * shown_pct), fill=(52, 211, 153, 255), width=max(5, gr // 5))
        gauge_draw.text((gx, gy - int(gr * .25)), f"{int(shown_pct)}%", anchor="mm", font=font_fn(max(11, int(width * .011)), True), fill=white)
        gauge_draw.text((gx, gy + int(gr * .23)), "SLA", anchor="mm", font=font_fn(max(8, int(width * .0085)), True), fill=(52, 211, 153, 255))

    count = min(4, len(metrics))
    max_val = max(1e-6, max(float(m["value"]) for m in metrics[:count]))
    frame_ease = _ease_camera(min(1.0, max(0.0, p) / 0.35), "ease_out")
    grow = 0.08 + 0.92 * frame_ease
    base_y = y1 - int(height * .068)
    top_limit = y0 + int(height * .085)
    max_bar_h = max(48, base_y - top_limit)
    span_x = x1 - x0 - 48
    gap = max(14, int(span_x * .05))
    bar_w = max(36, (span_x - gap * (count - 1)) // count)
    val_font = font_fn(max(13, int(width * .014)), True)
    lbl_font = font_fn(max(10, int(width * .0105)), True)

    d.line((x0 + 22, base_y, x1 - 22, base_y), fill=(*muted, 160), width=2)
    bar_step = min(active_step, max(0, count - 1))
    for idx, item in enumerate(metrics[:count]):
        bx0 = x0 + 24 + idx * (bar_w + gap)
        bx1 = bx0 + bar_w
        tone = str(item.get("tone") or "").lower()
        if tone in {"warn", "slow", "bad", "high", "error"}:
            col = (248, 113, 113)
        elif tone in {"good", "fast", "win", "clean", "best"}:
            col = (52, 211, 153)
        else:
            col = accents[idx % len(accents)]
        focused = idx == bar_step
        future = idx > bar_step
        reveal_scale = (0.08 + 0.34 * frame_ease) if future else grow
        ratio = max(0.08, min(1.0, float(item["value"]) / max_val)) * reveal_scale
        bar_h = max(20, int(max_bar_h * ratio))
        pop_x = 3 if focused else 0
        bar_fill = col if not future else _blend(bg0, col, 0.30)
        bar_rim = white if focused else (col if not future else _blend(bg0, col, 0.45))
        img = _clay_card(
            img,
            (bx0 - pop_x, base_y - bar_h, bx1 + pop_x, base_y),
            bar_fill,
            bar_rim,
            _shade(col, 0.62 if focused else 0.28),
            radius=16,
            depth=10 if focused else 4,
            shadow_blur=8,
        )
        d = ImageDraw.Draw(img)
        v_raw = float(item["value"])
        v_str = f"{int(v_raw)}" if abs(v_raw - round(v_raw)) < 0.01 else f"{v_raw:.1f}"
        unit = str(item.get("unit") or "")
        val_txt = f"{v_str} {unit}".strip()
        d.text(((bx0 + bx1) // 2, base_y - bar_h - 14), _fit_pixels(d, val_txt, val_font, bar_w + gap - 4, 22), anchor="mb", font=val_font, fill=col if not future else _blend(bg0, col, 0.45))
        d.text(((bx0 + bx1) // 2, base_y + 18), _fit_pixels(d, str(item["label"]), lbl_font, bar_w + gap - 4, 24), anchor="mt", font=lbl_font, fill=white if focused else (_blend(white, muted, 0.38) if not future else _blend(muted, bg0, 0.28)))
    return img


@lru_cache(maxsize=24)
def _cached_transition_svg(asset_path: str, width: int, height: int) -> Optional[Image.Image]:
    art = _raster_svg(asset_path, width, height, strip_text=True)
    return art.convert("RGBA") if art is not None else None


def _apply_beat_transition(
    img: Image.Image,
    transition_asset: Optional[str],
    elapsed: float,
    scene_idx: int,
    accents: tuple[tuple[int, int, int], ...],
    width: int,
    height: int,
) -> Image.Image:
    """Apply a clean 0.22s soft fade-in cut without crossing lines or circles."""
    if scene_idx <= 1 or not transition_asset or elapsed < 0.0 or elapsed >= 0.22:
        return img
    tr_t = max(0.0, min(1.0, elapsed / 0.22))
    fade = (1.0 - tr_t) ** 1.4
    veil_alpha = max(0, min(145, int(140 * fade)))
    if veil_alpha <= 2:
        return img
    layer = Image.new("RGBA", (width, height), (5, 9, 18, veil_alpha))
    out = Image.alpha_composite(img.convert("RGBA"), layer)
    return out if img.mode == "RGBA" else out.convert("RGB")


def _bottom_icon_rail_geometry(height: int) -> Tuple[int, int]:
    """Keep topic icons clear of the lower karaoke caption safe zone."""
    rail_h = max(38, int(height * .066))
    karaoke_top = int(height * .79)
    gap = max(20, int(height * .025))
    rail_y = min(int(height * .735), karaoke_top - gap - rail_h)
    return max(0, rail_y), rail_h


def _topic_canvas(scene: Dict[str, Any], progress: float, scene_idx: int, total_scenes: int, width: int, height: int) -> Image.Image:
    """Asset-driven 9:16 topic canvas.

    Consumes the manifest selection injected by the New NanoPro flow — palette,
    background SVG, node icons, 3d_motion overlay, captions_ui pill and font — so
    two different topics render visibly different reels from the shared
    manifest library instead of one fixed layout.
    """
    vd = dict(scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {})
    hero_card = _local_hero_card(vd, str(vd.get("topic") or scene.get("title") or ""), scene_idx)
    vd["hero_card_id"] = str(hero_card.get("id") or "")
    vd["hero_card_domain"] = str(hero_card.get("domain") or vd.get("domain") or "")
    vd["hero_card_variant"] = str(hero_card.get("variant") or hero_card.get("card_archetype") or "")
    topology = hero_card.get("topology") if isinstance(hero_card.get("topology"), dict) else {}
    vd["hero_card_topology_svg"] = str(topology.get("svg") or "")
    vd["hero_card_source"] = str(hero_card.get("source") or "NanoPro repository assets only")
    variant_overlay = {
        "topology": "topology_pulse_stage",
        "connector_flow": "liquid_glass_spotlight",
        "component_stack": "bento_telemetry_grid",
        "comparison": "before_after_split_wipe",
        "timeline": "key_takeaway_glass_pill",
        "error_recovery": "bfsi_audit_shield_card",
        "mouse_click": "cursor_action_demo",
        "tip_callout": "terminal_trace_card",
        "web_search": "orbit_search_card",
        "metric_dashboard": "metric_pulse_grid",
    }
    card_overlay = str(hero_card.get("premium_archetype") or variant_overlay.get(vd["hero_card_variant"], ""))
    if card_overlay:
        vd["premium_archetype"] = card_overlay
    beat_rows = hero_card.get("visual_beats") if isinstance(hero_card.get("visual_beats"), list) else []
    if beat_rows:
        beat_index = int(vd.get("hero_beat_index", scene.get("_voice_beat_index", scene_idx - 1))) % len(beat_rows)
        active_beat = beat_rows[beat_index]
        vd["hero_beat_index"] = beat_index
        vd["hero_beat_type"] = str(active_beat.get("type") or "pipeline")
        vd["hero_beat_label"] = str(active_beat.get("label") or "")
        vd["hero_beat_svg"] = str(active_beat.get("svg_path") or "")
        vd["hero_beat_lottie"] = str(active_beat.get("lottie_path") or "")
        vd["premium_archetype"] = str(hero_card.get("premium_archetype") or vd.get("premium_archetype") or "")
        vd["visual_type"] = str(hero_card.get("visual_type") or "")
    if not vd.get("lottie_asset"):
        vd["lottie_asset"] = str(vd.get("hero_beat_lottie") or (hero_card.get("animation") or {}).get("lottie") or "")
        vd["lottie_svg_fallback"] = str(vd.get("hero_beat_svg") or (hero_card.get("animation") or {}).get("svg_fallback") or "")
    if beat_rows:
        vd["lottie_asset"] = str(vd.get("hero_beat_lottie") or vd.get("lottie_asset") or "")
        vd["lottie_svg_fallback"] = str(vd.get("hero_beat_svg") or vd.get("lottie_svg_fallback") or "")
    meta = vd.get("palette_meta") if isinstance(vd.get("palette_meta"), dict) else {}
    raw_palette = vd.get("palette") if isinstance(vd.get("palette"), list) else []
    palette = list(raw_palette) + ["#070A12", "#111827", "#38BDF8", "#A855F7", "#22D3EE"]
    raw_bg0 = _hex_rgb(meta.get("base") or palette[0], (7, 10, 18))
    raw_bg1 = _hex_rgb(meta.get("surface") or palette[1], (17, 24, 39))
    # Anchor the base stage to rich obsidian dark (#060913 -> #0B111E) so domain
    # greens/browns never wash the entire reel monochrome, letting each scene's
    # dark SVG background & accents carry distinct color contrast.
    bg0 = _blend((6, 9, 18), raw_bg0, 0.22)
    bg1 = _blend((11, 17, 30), raw_bg1, 0.22)
    a1 = _hex_rgb(meta.get("primary") or palette[2], (56, 189, 248))
    a2 = _hex_rgb(meta.get("secondary") or palette[3], (168, 85, 247))
    a3 = _hex_rgb(meta.get("accent") or palette[4], (34, 211, 238))
    # Rotate complementary studio accents across scenes so adjacent scenes stay vibrant
    _studio_accents = (
        (a1, a2, a3),
        ((56, 189, 248), (129, 140, 248), (34, 211, 238)),   # Azure / Indigo / Cyan
        ((245, 158, 11), (56, 189, 248), (52, 211, 153)),    # Amber / Sky / Emerald
        ((168, 85, 247), (34, 211, 238), (244, 114, 182)),   # Violet / Cyan / Pink
        ((52, 211, 153), (56, 189, 248), (250, 204, 21)),    # Emerald / Sky / Gold
        ((248, 113, 113), (251, 191, 36), (56, 189, 248)),   # Crimson / Amber / Sky
    )
    a1, a2, a3 = _studio_accents[max(0, int(scene_idx) - 1) % len(_studio_accents)]
    accents = (a1, a2, a3, a1)
    grid_c = _hex_rgb(meta.get("grid"), _shade(a1, 0.14))
    white = _hex_rgb(meta.get("text"), (240, 247, 255))
    muted = _hex_rgb(meta.get("text_muted"), (150, 172, 200))

    font_path = str(vd.get("font") or "") or None
    font_bold_path = str(vd.get("font_bold") or "") or None
    icons = [str(p) for p in (vd.get("icons") or []) if p]
    bg_asset = str(vd.get("background") or "") or None
    motion_asset = str(vd.get("motion") or "") or None
    scene_visual_asset = str(vd.get("scene_visual") or "") or None
    hero_card_asset = str(vd.get("hero_card_topology_svg") or vd.get("it_hero_card") or vd.get("lottie_svg_fallback") or "") or None
    lottie_asset = str(vd.get("lottie_asset") or "") or None
    caption_asset = str(vd.get("caption_ui") or "") or None
    transition_asset = str(vd.get("transition") or "") or None
    code_snippet_asset = str(vd.get("code_snippet") or "") or None
    chart_asset = str(vd.get("chart_graph") or "") or None
    clay_asset = str(vd.get("clay_3d") or "") or None

    # The original design sizes are width-relative; compensate on wide formats
    # so a 16:9 frame does not inherit portrait-sized headers.
    font_scale = _FONT_SCALE * min(1.0, height / max(1, width))

    def font(size: int, bold: bool = False):
        return _font(_scaled_font_size(size, font_scale), bold, font_bold_path if bold else font_path)

    kicker = str(vd.get("kicker") or "TOPIC · LIVE FLOW")
    domain_label = str(vd.get("domain_label") or "")
    title = str(vd.get("title") or vd.get("topic") or "Topic")
    subtitle = str(vd.get("subtitle") or "")
    archetype = str(vd.get("archetype") or "pipeline")
    style_variant = str(vd.get("style_variant") or "").strip().lower()
    if style_variant not in STYLE_VARIANTS:
        style_variant = STYLE_VARIANTS[(scene_idx - 1) % len(STYLE_VARIANTS)]
    node_labels = [str((b.get("label") if isinstance(b, dict) else b) or "").strip() for b in (vd.get("blocks") or [])]
    supplied_flow = vd.get("data_flow") if isinstance(vd.get("data_flow"), dict) else {}
    for node in supplied_flow.get("nodes") or vd.get("nodes") or []:
        if isinstance(node, dict):
            label = str(node.get("label") or node.get("title") or node.get("name") or "").strip()
            if label:
                node_labels.append(label)
    node_labels = list(dict.fromkeys(label for label in node_labels if label))[:6] or ["Input", "Process", "Verify", "Output"]
    p = float(progress)
    phase = (p + scene_idx * 0.11) % 1.0
    style_tok = _STYLE_3D_CTX.set(str(vd.get("style_3d_family") or "claymorphism"))
    try:
        return _render_topic_stage(
            scene, vd, bg0, bg1, a1, a2, a3, accents, white, muted,
            font, font_scale, icons, bg_asset, motion_asset, scene_visual_asset,
            caption_asset, transition_asset, code_snippet_asset, chart_asset, clay_asset,
            kicker, domain_label, title, subtitle, archetype, style_variant,
            node_labels, p, phase, scene_idx, total_scenes, width, height, hero_card_asset, lottie_asset,
        )
    finally:
        _STYLE_3D_CTX.reset(style_tok)


def _render_hero_beat_visual(
    img: Image.Image,
    beat_type: str,
    beat_svg: Optional[str],
    phase: float,
    width: int,
    height: int,
    accents: tuple[tuple[int, int, int], ...],
) -> Image.Image:
    """Compose one direct-use beat visual, with a local SVG plus deterministic motion.

    The four beat types intentionally have different visual grammar: a moving track,
    sequential stages, a storage vault, and a hub-and-spoke star schema.
    """
    panel_w, panel_h = int(width * 0.82), int(height * 0.27)
    panel = _raster_svg(beat_svg, panel_w, panel_h, strip_text=False) if beat_svg else None
    out = img.convert("RGBA")
    if panel is not None:
        out.alpha_composite(panel, ((width - panel.width) // 2, int(height * 0.38)))
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    color = accents[0] if accents else (56, 189, 248)
    green = accents[1] if len(accents) > 1 else (52, 211, 153)
    y = int(height * 0.515)
    left, right = int(width * 0.18), int(width * 0.82)
    if beat_type == "data_transfer":
        draw.line((left, y, right, y), fill=(*color, 215), width=max(4, width // 180))
        for idx in range(4):
            t = (phase * 1.15 + idx * 0.23) % 1.0
            x = int(left + (right - left) * t)
            r = max(5, width // 85)
            draw.ellipse((x-r, y-r, x+r, y+r), fill=(*green, 245))
    elif beat_type == "pipeline":
        points = [int(width * (0.22 + i * 0.19)) for i in range(4)]
        for i, x in enumerate(points):
            focused = ((phase * 4.0) % 4.0) >= i and ((phase * 4.0) % 4.0) < i + 1
            fill = green if focused else color
            draw.rounded_rectangle((x-42, y-28, x+42, y+28), radius=12, outline=(*fill, 230), width=5)
    elif beat_type == "data_warehouse":
        cx = width // 2
        for i in range(3):
            yy = int(height * (0.46 + i * 0.055))
            draw.ellipse((cx-int(width*.18), yy-18, cx+int(width*.18), yy+18), outline=(*color, 190), width=4)
        draw.line((cx-int(width*.18), int(height*.46), cx-int(width*.18), int(height*.57)), fill=(*green, 190), width=4)
        draw.line((cx+int(width*.18), int(height*.46), cx+int(width*.18), int(height*.57)), fill=(*green, 190), width=4)
    elif beat_type == "star_schema":
        cx, cy = width // 2, int(height * .515)
        for i in range(5):
            import math as _math
            angle = 2 * _math.pi * i / 5 - _math.pi / 2
            x, yy = cx + int(width*.25*_math.cos(angle)), cy + int(height*.12*_math.sin(angle))
            draw.line((cx, cy, x, yy), fill=(*color, 210), width=4)
            draw.ellipse((x-16, yy-16, x+16, yy+16), outline=(*green, 230), width=4)
        draw.ellipse((cx-34, cy-34, cx+34, cy+34), fill=(*color, 190), outline=(255,255,255,235), width=4)
    return Image.alpha_composite(out, layer)


def _render_premium_archetype_overlay(
    img: Image.Image,
    archetype: str,
    phase: float,
    width: int,
    height: int,
    accents: tuple[tuple[int, int, int], ...],
) -> Image.Image:
    """Draw restrained Liquid Glass 2.0 framing for the selected premium archetype."""
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cyan = accents[0] if accents else (56, 189, 248)
    emerald = accents[1] if len(accents) > 1 else (52, 211, 153)
    amber = accents[2] if len(accents) > 2 else (251, 191, 36)
    rose = (251, 113, 133)
    violet = (167, 139, 250)
    rim = (*cyan, 72)
    x0, x1 = int(width * .07), int(width * .93)
    y0, y1 = int(height * .17), int(height * .77)
    if archetype == "bento_telemetry_grid":
        tiles = [(x0, y0, x1, y0 + int(height*.23)), (x0, y0 + int(height*.27), int(width*.49), y1), (int(width*.53), y0 + int(height*.27), x1, y1)]
        for i, box in enumerate(tiles):
            fill = (11, 18, 32, 112 if i else 145)
            draw.rounded_rectangle(box, radius=22, fill=fill, outline=(*((cyan, emerald, amber)[i]), 125), width=2)
    elif archetype == "liquid_glass_spotlight":
        cx = int(width * (.28 + .44 * phase)); cy = int(height * .48)
        draw.ellipse((cx-int(width*.22), cy-int(height*.12), cx+int(width*.22), cy+int(height*.12)), fill=(*cyan, 20), outline=(*cyan, 135), width=3)
        draw.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=(11,18,32,48), outline=rim, width=2)
    elif archetype == "before_after_split_wipe":
        mid = int(width * (.5 + (phase - .5) * .08))
        draw.rounded_rectangle((x0, y0, mid, y1), radius=24, fill=(*rose, 22), outline=(*rose, 125), width=2)
        draw.rounded_rectangle((mid, y0, x1, y1), radius=24, fill=(*emerald, 22), outline=(*emerald, 145), width=2)
        draw.line((mid, y0+18, mid, y1-18), fill=(255,255,255,215), width=4)
    elif archetype == "terminal_trace_card":
        draw.rounded_rectangle((x0, y0, x1, y1), radius=18, fill=(3,8,17,185), outline=(*emerald, 145), width=2)
        draw.line((x0+18, y0+46, x1-18, y0+46), fill=(*cyan, 115), width=2)
        for row in range(4):
            yy = y0 + 78 + row * 34
            draw.rounded_rectangle((x0+24, yy, x0+int(width*(.18+.1*row)), yy+8), radius=4, fill=(*(emerald if row < 3 else amber), 180))
    elif archetype == "topology_pulse_stage":
        points = [(int(width*.2), int(height*.48)), (int(width*.4), int(height*.58)), (int(width*.62), int(height*.42)), (int(width*.82), int(height*.52))]
        for a, b in zip(points, points[1:]): draw.line((*a, *b), fill=(*violet, 175), width=4)
        for i, (x, y) in enumerate(points):
            r = 18 + (int(phase*4) == i) * 8
            draw.ellipse((x-r, y-r, x+r, y+r), fill=(*cyan, 180), outline=(255,255,255,180), width=3)
    elif archetype == "cursor_action_demo":
        cx = int(width * (.25 + .5 * phase)); cy = int(height * .52); r = max(18, width//32)
        draw.ellipse((cx-r*2, cy-r*2, cx+r*2, cy+r*2), outline=(*cyan, 125), width=3)
        draw.line((cx, cy, cx+int(width*.025), cy+int(height*.035)), fill=(255,255,255,230), width=5)
    elif archetype == "bfsi_audit_shield_card":
        pts = [(width//2, int(height*.30)), (int(width*.68), int(height*.40)), (int(width*.62), int(height*.63)), (width//2, int(height*.73)), (int(width*.38), int(height*.63)), (int(width*.32), int(height*.40))]
        draw.polygon(pts, fill=(*emerald, 38), outline=(*amber, 190), width=4)
        draw.line((int(width*.45), int(height*.51), int(width*.49), int(height*.57), int(width*.59), int(height*.43)), fill=(255,255,255,225), width=7, joint="curve")
    elif archetype == "key_takeaway_glass_pill":
        box = (x0, int(height*.68), x1, int(height*.80))
        draw.rounded_rectangle(box, radius=32, fill=(11,18,32,190), outline=(*amber, 180), width=3)
    elif archetype == "orbit_search_card":
        cx, cy = width // 2, int(height * .49)
        for radius, color in ((int(width * .22), cyan), (int(width * .14), emerald), (int(width * .07), amber)):
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=(*color, 150), width=3)
        angle = 2 * math.pi * phase
        px = cx + int(width * .22 * math.cos(angle))
        py = cy + int(height * .22 * math.sin(angle))
        draw.line((cx, cy, px, py), fill=(*cyan, 190), width=3)
        draw.ellipse((px - 12, py - 12, px + 12, py + 12), fill=(*amber, 220))
    elif archetype == "metric_pulse_grid":
        for row in range(3):
            yy = int(height * (.34 + row * .12))
            for col in range(4):
                xx = int(width * (.18 + col * .21))
                active = (row * 4 + col + int(phase * 12)) % 5 == 0
                color = amber if active else (cyan, emerald, violet)[(row + col) % 3]
                radius = 17 if active else 11
                draw.rounded_rectangle((xx - 34, yy - radius, xx + 34, yy + radius), radius=radius, fill=(*color, 80 if active else 42), outline=(*color, 205), width=3)
    return Image.alpha_composite(img.convert("RGBA"), layer)


def _render_topic_stage(
    scene: Dict[str, Any],
    vd: Dict[str, Any],
    bg0: tuple[int, int, int],
    bg1: tuple[int, int, int],
    a1: tuple[int, int, int],
    a2: tuple[int, int, int],
    a3: tuple[int, int, int],
    accents: tuple[tuple[int, int, int], ...],
    white: tuple[int, int, int],
    muted: tuple[int, int, int],
    font: Any,
    font_scale: float,
    icons: List[str],
    bg_asset: Optional[str],
    motion_asset: Optional[str],
    scene_visual_asset: Optional[str],
    caption_asset: Optional[str],
    transition_asset: Optional[str],
    code_snippet_asset: Optional[str],
    chart_asset: Optional[str],
    clay_asset: Optional[str],
    kicker: str,
    domain_label: str,
    title: str,
    subtitle: str,
    archetype: str,
    style_variant: str,
    node_labels: List[str],
    p: float,
    phase: float,
    scene_idx: int,
    total_scenes: int,
    width: int,
    height: int,
    hero_card_asset: Optional[str] = None,
    lottie_asset: Optional[str] = None,
) -> Image.Image:

    bg_img = _static_scene_bg(width, height, bg0, bg1, a1, a2, bg_asset, motion_asset, scene_visual_asset, hero_card_asset)

    # Render foreground cards & flow diagrams on a transparent RGBA stage so
    # camera pan/zoom keeps the backdrop smooth and clutter-free.
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Lottie is preferred; any runtime/JSON error leaves the local SVG fallback intact.
    if lottie_asset:
        try:
            from core.lottie_frame import render_lottie_frame
            lottie = render_lottie_frame(lottie_asset, float(p) * 1800.0, width, height)
            if lottie is not None:
                lottie.putalpha(lottie.getchannel("A").point(lambda value: int(value * 0.22)))
                img.alpha_composite(lottie)
        except Exception as exc:
            _LOGGER.debug("Lottie playback unavailable; keeping SVG fallback: %s", exc)

    pad = int(width * 0.065)
    inner = pad + int(width * .015)
    bx0, bx1 = inner, width - inner
    by0, by1 = int(height * .215), int(height * .695)
    cx = (bx0 + bx1) // 2
    inset = int(width * 0.095)
    ix0, ix1 = bx0 + inset, bx1 - inset

    def block_text(cx: int, cy: int, w: int, h: int, text: str, size_hi: int, fill=white, icon_reserve: int = 0) -> None:
        """Draw label text wrapped and auto-shrunk so it always fits inside a box."""
        avail_w = max(24, w - icon_reserve - int(w * 0.10))
        avail_h = max(14, h - int(h * 0.18))
        lines, fnt, lh, _ = _fit_text_block(d, font, text, size_hi, avail_w, avail_h, 2, font_scale)
        y0 = cy - (len(lines) - 1) * lh / 2
        for i, line in enumerate(lines):
            d.text((cx, y0 + i * lh), line, anchor="mm", font=fnt, fill=fill)

    def node_box(x: int, y: int, w: int, h: int, color: tuple[int, int, int], label: str, focused: bool = False, future: bool = False) -> None:
        nonlocal img, d
        pop = 4 if focused else 0
        box = (x - w // 2 - pop, y - h // 2 - pop // 2, x + w // 2 + pop, y + h // 2 + pop // 2)
        fill = _shade(color, 0.42) if focused else (_blend(bg0, bg1, 0.72) if not future else _blend(bg0, bg1, 0.42))
        rim = color if focused else (_blend(muted, color, 0.25) if not future else _blend(bg1, muted, 0.35))
        radius = {"brackets": 8, "underline": 14, "panel": 22}.get(style_variant, 18)
        img = _clay_card(img, box, fill, rim, _shade(color, 0.56 if focused else 0.22), radius=radius, depth=8 if focused else 4, shadow_blur=7)
        d = ImageDraw.Draw(img)
        if style_variant == "underline" or focused:
            d.line((box[0] + int(w * .12), box[3] - 4, box[2] - int(w * .12), box[3] - 4), fill=color if focused else _blend(muted, bg0, 0.35), width=3)
        txt_col = white if focused else (_blend(white, muted, 0.42) if not future else _blend(muted, bg0, 0.32))
        block_text(x, y, w + pop * 2, h + pop, label, max(15, int(width * .0155)) if focused else max(14, int(width * .0145)), fill=txt_col)

    def travel(x1: int, y1: int, x2: int, y2: int, color: tuple[int, int, int], offset: float = 0.0) -> None:
        d.line((x1, y1, x2, y2), fill=_shade(color, 0.5), width=max(6, int(width * .009)))
        d.line((x1, y1, x2, y2), fill=color, width=max(2, int(width * .003)))
        for j in range(3):
            t = (phase * 1.2 + offset + j * 0.3) % 1.0
            x = int(x1 + (x2 - x1) * t)
            y = int(y1 + (y2 - y1) * t)
            r = max(6, int(width * .008))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255))

    beat_type = str(vd.get("hero_beat_type") or "").strip().lower()
    beat_svg = str(vd.get("hero_beat_svg") or "").strip() or None
    if beat_type in {"data_transfer", "pipeline", "data_warehouse", "star_schema"}:
        img = _render_hero_beat_visual(img, beat_type, beat_svg, phase, width, height, accents)
        d = ImageDraw.Draw(img)
    premium_archetype = str(vd.get("premium_archetype") or "").strip().lower()
    if premium_archetype:
        img = _render_premium_archetype_overlay(img, premium_archetype, phase, width, height, accents)
        d = ImageDraw.Draw(img)

    count = min(4, len(node_labels))
    active_step = max(0, min(count - 1, int(scene.get("_voice_beat_index", (scene_idx - 1) % max(1, count)))))
    # New semantic layout names share the proven drawing primitives where
    # appropriate, while the hook/log/checklist cards get dedicated compositions.
    layout_mode = {
        "split_vs_hook": "compare",
        "dag_flow_pipeline": "pipeline",
        "step_timeline_card": "timeline",
    }.get(archetype, archetype)
    topic_probe = " ".join((str(vd.get("topic") or ""), str(title), str(subtitle), str(vd.get("code_line") or ""))).lower()
    scene_probe = " ".join((str(title), str(subtitle), str(vd.get("code_line") or ""))).lower()
    has_flow_nodes = bool(isinstance(vd.get("data_flow"), dict) and vd["data_flow"].get("nodes"))
    code_snip = str(vd.get("code_line") or "").strip()
    visual_mode = str(vd.get("visual_mode") or "").strip().lower()
    if visual_mode:
        try:
            from core.visual_model_catalog import VISUAL_MODEL_IDS, validate_visual_payload
            if visual_mode in VISUAL_MODEL_IDS:
                vd = validate_visual_payload(visual_mode, vd)
        except Exception:
            # Validation must never make a frame render fail; legacy safe paths remain available.
            pass
    has_explicit_metrics = isinstance(vd.get("metrics"), list) and len(vd.get("metrics") or []) >= 2
    has_table_rows = isinstance(vd.get("table_rows"), list) and len(vd.get("table_rows") or []) >= 2
    metrics = _extract_scene_metrics(vd, node_labels, layout_mode, archetype)
    is_star_hub = visual_mode == "star_hub"
    is_normalized_chain = visual_mode in {"normalized_chain", "chain"}
    is_side_by_side = visual_mode == "side_by_side_vs"
    is_file_transfer = visual_mode == "file_transfer"
    is_laptop_demo = visual_mode == "laptop_demo"
    is_page_scroll = visual_mode == "page_scroll"
    is_before_after_slider = visual_mode == "before_after_slider"
    is_marker_draw = visual_mode == "marker_draw"
    is_bento_grid = visual_mode == "bento_grid"
    is_tunnel_helix = visual_mode == "tunnel_helix"
    is_browser_highlight = visual_mode == "browser_highlight"
    is_extrude_stat = visual_mode == "extrude_stat"
    is_mobile_mockup = visual_mode == "mobile_app_mockup"
    is_chat_thread = visual_mode == "chat_thread"
    is_pr_diff = visual_mode == "pr_diff_card"
    is_mcq_quiz = visual_mode == "mcq_quiz_card"
    is_prompt_agent = visual_mode == "prompt_agent_card"
    is_kpi_glass = visual_mode == "kpi_glass_card"
    is_notif_stack = visual_mode == "notification_stack"
    is_iam_matrix = visual_mode == "iam_security_matrix"
    is_api_req = visual_mode == "api_request_card"
    is_roadmap_tl = visual_mode == "roadmap_timeline"
    is_flashcard = visual_mode == "flashcard_flip"
    is_scoreboard = visual_mode == "scoreboard_leaderboard"
    is_pie_donut = visual_mode == "pie_donut_chart"
    is_network_graph = visual_mode == "network_graph"
    is_isometric_3d = visual_mode == "isometric_3d_card"
    is_glowing_timeline = visual_mode == "glowing_timeline_chart"
    is_terminal_typing = visual_mode == "terminal_typing"
    is_git_branch_flow = visual_mode == "git_branch_flow"
    is_data_pipeline_3d = visual_mode == "data_pipeline_3d"
    is_heatmap_grid = visual_mode == "heatmap_grid"
    is_database_schema_3d = visual_mode == "database_schema_3d"
    is_security_lock_matrix = visual_mode == "security_lock_matrix"
    is_3d_pipeline_flow = visual_mode == "3d_pipeline_flow"
    is_3d_database_explorer = visual_mode == "3d_database_explorer"
    is_isometric_3d_architecture = visual_mode == "isometric_3d_architecture"
    is_holographic_terminal = visual_mode == "holographic_terminal"
    is_3d_security_command_center = visual_mode == "3d_security_command_center"
    is_orbiting_3d_system = visual_mode == "orbiting_3d_system"
    is_3d_git_universe = visual_mode == "3d_git_universe"
    is_split_screen_3d_compare = visual_mode == "split_screen_3d_compare"
    is_3d_microservices_mesh = visual_mode == "3d_microservices_mesh"
    is_3d_kubernetes_cluster = visual_mode == "3d_kubernetes_cluster"
    is_3d_api_request_journey = visual_mode == "3d_api_request_journey"
    is_3d_deployment_rolling = visual_mode == "3d_deployment_rolling"
    is_3d_failure_cascade = visual_mode == "3d_failure_cascade"
    is_3d_ai_agent_workflow = visual_mode == "3d_ai_agent_workflow"
    is_prompt_to_product_hero = visual_mode == "prompt_to_product_hero"
    is_integration_ecosystem_hero = visual_mode == "integration_ecosystem_hero"
    is_live_product_dashboard_hero = visual_mode == "live_product_dashboard_hero"
    is_trust_compliance_proof_hero = visual_mode == "trust_compliance_proof_hero"
    is_soft_3d_product_stage_hero = visual_mode == "soft_3d_product_stage_hero"
    is_query_plan_waterfall = visual_mode == "query_plan_waterfall"
    is_cdc_log_stream = visual_mode == "cdc_log_stream"
    is_data_lineage_graph = visual_mode == "data_lineage_graph"
    is_retry_backoff_timeline = visual_mode == "retry_backoff_timeline"
    is_rag_vector_space = visual_mode == "rag_vector_space"
    is_agent_tool_trace = visual_mode == "agent_tool_trace"
    is_partition_skew_visualizer = visual_mode == "partition_skew_visualizer"
    is_schema_evolution_diff = visual_mode == "schema_evolution_diff"
    is_layered_3d_stack = visual_mode == "layered_3d_stack"
    is_audit_shield_card = visual_mode == "audit_shield_card"
    is_orbiting_metric_ring = visual_mode == "orbiting_metric_ring"
    is_split_diff_terminal = visual_mode == "split_diff_terminal"
    is_video_scrubber_zoom = visual_mode == "video_scrubber_zoom"
    is_command_palette_overlay = visual_mode == "command_palette_overlay"
    # Public repository cards are support/fallback assets only. A native
    # NanoPro layout, archetype, or direct hero-card contract always owns the
    # canvas even if an old blueprint carries public_hero_* mode.
    has_native_nanopro_visual = bool(
        vd.get("native_nanopro_visual")
        or vd.get("hero_card_id")
        or vd.get("layout")
        or vd.get("archetype")
        or vd.get("lottie_asset")
        or vd.get("lottie_svg_fallback")
    )
    is_public_hero = visual_mode.startswith("public_hero_") and not has_native_nanopro_visual
    _any_new_modern_card = any((
        is_mobile_mockup, is_chat_thread, is_pr_diff, is_mcq_quiz, is_prompt_agent,
        is_kpi_glass, is_notif_stack, is_iam_matrix, is_api_req, is_roadmap_tl,
        is_flashcard, is_scoreboard, is_pie_donut, is_network_graph,
        is_isometric_3d, is_glowing_timeline, is_terminal_typing,
        is_git_branch_flow, is_data_pipeline_3d, is_heatmap_grid,
        is_database_schema_3d, is_security_lock_matrix, is_3d_pipeline_flow,
        is_3d_database_explorer, is_isometric_3d_architecture, is_holographic_terminal,
        is_3d_security_command_center, is_orbiting_3d_system, is_3d_git_universe,
        is_split_screen_3d_compare, is_public_hero, is_3d_microservices_mesh,
        is_3d_kubernetes_cluster, is_3d_api_request_journey,
        is_3d_deployment_rolling, is_3d_failure_cascade, is_3d_ai_agent_workflow,
        is_prompt_to_product_hero, is_integration_ecosystem_hero, is_live_product_dashboard_hero,
        is_trust_compliance_proof_hero, is_soft_3d_product_stage_hero,
        is_query_plan_waterfall, is_cdc_log_stream, is_data_lineage_graph, is_retry_backoff_timeline,
        is_rag_vector_space, is_agent_tool_trace, is_partition_skew_visualizer, is_schema_evolution_diff,
    ))
    is_funnel = visual_mode in {"funnel", "gauge"} or (
        visual_mode != "metric_bars" and not is_star_hub and not is_normalized_chain and not is_side_by_side and not is_file_transfer and not is_laptop_demo and not is_page_scroll and not is_before_after_slider and not is_marker_draw and not is_bento_grid and not is_tunnel_helix and not is_browser_highlight and not is_extrude_stat and not _any_new_modern_card
        and bool(metrics)
        and (
            any(any(k in str(m.get("label") or "").lower() for k in ("raw", "clean", "valid", "gold", "stage", "funnel", "sla")) for m in metrics)
            or any("%" in str(m.get("unit") or "") for m in metrics)
        )
    )
    is_venn = visual_mode == "venn" or (
        layout_mode == "compare"
        and not is_side_by_side
        and not metrics
        and any(k in scene_probe for k in ("inner join", "left join", "right join", "full join", "cross join", "venn", "intersect", "set overlap"))
    )
    is_mistake_diff = visual_mode == "mistake_diff" or (
        layout_mode == "compare"
        and archetype != "checklist_takeaway"
        and not is_side_by_side
        and not metrics
        and not is_venn
        and any(k in scene_probe for k in ("mistake", "avoid", "wrong", "myth", "before", "diff", "pro fix", "select *"))
    )
    is_sql_table = visual_mode == "sql_table" or has_table_rows
    is_tree = visual_mode == "tree" or (
        archetype in {"hub", "layers"}
        and not is_star_hub
        and not is_normalized_chain
        and not _has_real_code(code_snip)
        and any(k in scene_probe for k in ("b-tree", "btree", "index tree", "binary tree", "json tree"))
    )
    is_code_scene = (
        visual_mode == "code_snippet"
        or (
            _has_real_code(code_snip)
            and not has_flow_nodes
            and layout_mode not in {"hero_alert_card", "terminal_log_view", "checklist_takeaway", "cta_summary_card", "compare", "timeline", "pipeline"}
        )
    ) and not is_star_hub and not is_normalized_chain and not is_side_by_side and not is_file_transfer and not is_laptop_demo and not is_page_scroll and not is_before_after_slider and not is_marker_draw and not is_bento_grid and not is_tunnel_helix and not is_browser_highlight and not is_extrude_stat and not _any_new_modern_card and not has_explicit_metrics and not is_sql_table and not is_venn and not is_funnel and not is_mistake_diff and not is_tree
    card_panel = (bx0 + int(width * .022), by0 + int(height * .012), bx1 - int(width * .022), by1 - int(height * .015))
    bob_y = int(height * .0055 * math.sin(2 * math.pi * (p + scene_idx * 0.19)))

    # Isolated HTML plugins are strictly opt-in. If Playwright, a template, or
    # the scene slots fail, leave plugin_frame unset and keep the original cards.
    plugin_frame = None
    plugin_renderer_id = str(vd.get("plugin_renderer_id") or "").strip()
    if plugin_renderer_id:
        try:
            from hero_card_plugins.plugin_renderer import render_plugin_frame

            plugin_slots = vd.get("plugin_slots") or vd.get("plugin_data") or {}
            if not isinstance(plugin_slots, Mapping):
                raise TypeError("plugin_slots must be a JSON object")
            plugin_slots = dict(plugin_slots)
            # Blueprint plugin slots are created before audio exists. Replace
            # their empty/stale timing with the measured words for this scene.
            # Plugin clocks are scene-local, while the Whisper timestamps are
            # reel-global, so translate them before seeking each plugin frame.
            scene_start = _safe_float(scene.get("start_time"), 0.0)
            source_words = scene.get("_scene_words") or scene.get("word_timestamps") or vd.get("word_timestamps") or []
            local_words = []
            if isinstance(source_words, list):
                for source_word in source_words:
                    if not isinstance(source_word, Mapping):
                        continue
                    word = dict(source_word)
                    start_sec = _safe_float(word.get("start"), scene_start) - scene_start
                    end_sec = _safe_float(word.get("end"), scene_start) - scene_start
                    word.pop("start_ms", None)
                    word.pop("end_ms", None)
                    word["start"] = max(0.0, start_sec)
                    word["end"] = max(word["start"] + 0.001, end_sec)
                    word["start_ms"] = round(word["start"] * 1000.0, 3)
                    word["end_ms"] = round(word["end"] * 1000.0, 3)
                    local_words.append(word)
            plugin_slots["word_timestamps"] = local_words
            plugin_slots["animation_beats"] = scene.get("beats") or scene.get("animation_beats") or plugin_slots.get("animation_beats") or []
            elapsed_ms = 1000.0 * _safe_float(
                scene.get("_elapsed_sec"), p * max(.05, _safe_float(scene.get("duration"), 1.0))
            )
            duration_ms = 1000.0 * max(.05, _safe_float(scene.get("audio_duration_sec"), _safe_float(scene.get("duration"), 1.0)))
            theme_hex = tuple("#%02X%02X%02X" % tuple(int(v) for v in col) for col in (a1, a2))
            local_elapsed = elapsed_ms / 1000.0
            active_word_index = next((
                index for index, word in enumerate(local_words)
                if float(word.get("start", 0.0)) <= local_elapsed <= float(word.get("end", 0.0))
            ), -1)
            plugin_frame = render_plugin_frame(
                plugin_renderer_id, plugin_slots, elapsed_ms, duration_ms,
                theme=theme_hex,
                active_word_index=int(active_word_index) if active_word_index is not None else None,
            )
        except Exception:
            _LOGGER.warning("Hero-card plugin %r failed; using the existing NanoPro card renderer", plugin_renderer_id, exc_info=True)

    if plugin_frame is not None:
        plugin_scale = min(width / 1080.0, height / 1920.0)
        plugin_w, plugin_h = max(1, int(round(960 * plugin_scale))), max(1, int(round(820 * plugin_scale)))
        plugin_x = (width - plugin_w) // 2
        plugin_y = (height - int(round(1920 * plugin_scale))) // 2 + int(round(430 * plugin_scale))
        plugin_panel = plugin_frame.resize((plugin_w, plugin_h), Image.Resampling.LANCZOS)
        img.alpha_composite(plugin_panel, (plugin_x, plugin_y))
        d = ImageDraw.Draw(img)
    elif is_public_hero:
        # Public assets are deliberately confined to this branch. All existing
        # visual modes continue through their original renderer paths unchanged.
        public_item = choose_public_hero(str(vd.get("topic") or title), scene_idx - 1)
        public_path = str(vd.get("public_hero_asset") or public_item["path"])
        if bool(vd.get("repository_only_cards")) and vd.get("public_hero_asset"):
            # The repository asset remains the hero visual; the required local
            # topic SVG is a compact badge inside the same animated card.
            beat_index = max(0, int(scene.get("_voice_beat_index", 0) or 0))
            beat_wave = math.sin(math.pi * max(0.0, min(1.0, p)))
            beat_phase = (beat_index % 4) * (math.pi / 2.0)
            word_cue = _word_motion_cue(
                scene,
                scene.get("_scene_words") if isinstance(scene.get("_scene_words"), list) else None,
                float(scene.get("_elapsed_sec") or p * float(scene.get("duration") or 1.0)),
                float(scene.get("duration") or 1.0),
            )
            word_action = str(word_cue.get("action") or "focus")
            word_intensity = float(word_cue.get("intensity") or 0.0)
            direction = {"forward": 1.0, "reverse": -1.0, "split": 0.0, "warning": 0.25, "connect": 0.6}.get(word_action, 0.0)
            is_repository_3d = str(vd.get("repository_asset_kind") or "").lower() == "3d" or Path(public_path).suffix.lower() in {".glb", ".gltf", ".fbx", ".obj"}
            return _repository_vfx_card(
                bg_img,
                public_path,
                str(vd.get("public_hero_source") or ""),
                title or "Public repository asset",
                str(vd.get("public_hero_label") or ("3D REPOSITORY ASSET" if is_repository_3d else "2D REPOSITORY ASSET")),
                width,
                height,
                p,
                scene_idx,
                total_scenes,
                a1,
                a3,
                is_repository_3d,
                word_action,
                word_intensity,
                brand_icon_path=_scene_public_icon_path(vd, str(vd.get("topic") or title), scene_idx - 1),
                brand_label=str(vd.get("public_brand_icon_label") or ""),
                fallback_visual_path=str(public_item.get("path") or ""),
            )
        img = _clay_card(img, card_panel, _blend(bg0, a2, 0.18), a1, _shade(a1, 0.56), radius=30, depth=12, shadow_blur=12)
        d = ImageDraw.Draw(img)
        panel_w = card_panel[2] - card_panel[0]
        art = _repository_raster_asset(public_path, int(width * .31), int(height * .20))
        text_gap = max(8, int(width * .025))
        left_content_w = max(64, panel_w - (art.width if art is not None else 0) - 68 - text_gap)
        badge_font = font(max(14, int(width * .014)), True)
        d.text((card_panel[0] + 34, card_panel[1] + 38), _fit_pixels(d, "PUBLIC HERO CARD", badge_font, left_content_w, 100), fill=a3, font=badge_font)
        headline = str(vd.get("subtitle") or title or vd.get("topic") or "Topic")
        lines, hfont, lh, _ = _fit_text_block(d, font, headline, max(16, int(width * .027)), min(int(panel_w * .52), left_content_w), int(height * .14), 3, font_scale)
        for hi, line in enumerate(lines):
            d.text((card_panel[0] + 34, card_panel[1] + int(height * .105) + hi * lh), line, anchor="lm", font=hfont, fill=white)
        # Rasterize SVG art or load PNG/JPEG/WebP repository artwork uniformly.
        if art is not None:
            img.alpha_composite(art, (card_panel[2] - art.width - 34, card_panel[1] + 24 + bob_y))
            d = ImageDraw.Draw(img)
        # AntV Infographic template identity rendered through NanoPro's stable
        # PIL canvas, keeping the existing video pipeline and animation intact.
        antv_template = choose_antv_template(str(vd.get("topic") or title), scene_idx - 1)
        d.text((card_panel[0] + 34, card_panel[1] + int(height * .205)), _fit_pixels(d, f"ANTV · {antv_template.upper()}", font(max(12, int(width * .011)), True), left_content_w, 100), fill=a2, font=font(max(12, int(width * .011)), True))
        diagram = choose_public_diagram(str(vd.get("topic") or title), scene_idx - 1)
        d.text((card_panel[0] + 34, card_panel[1] + int(height * .222)), _fit_pixels(d, f"{diagram['source'].upper()} · {diagram['template'].upper()}", font(max(10, int(width * .009)), False), left_content_w, 100), fill=muted, font=font(max(10, int(width * .009)), False))
        bar_y = card_panel[1] + int(height * .235)
        bar_w = min(int(panel_w * .52), left_content_w)
        vals = [max(0.25, min(1.0, (i + 2) / 5.0)) for i in range(3)]
        for bi, value in enumerate(vals):
            yy = bar_y + bi * int(height * .026)
            d.rounded_rectangle((card_panel[0] + 34, yy, card_panel[0] + 34 + int(bar_w * value), yy + int(height * .012)), radius=5, fill=accents[bi % len(accents)])
        # A distinct, scene-matched SVG badge anchors the hero card's topic.
        icon_path = _scene_public_icon_path(vd, str(vd.get("topic") or title), scene_idx - 1)
        icon_size = max(18, int(width * .045))
        icon = _raster_svg(icon_path, icon_size, icon_size, tint="#F1F5F9") if icon_path else None
        chips = [str(x) for x in node_labels[:3] if str(x).strip()]
        chip_y = card_panel[1] + int(height * .315)
        gap = int(width * .018)
        n_chips = max(1, len(chips))
        badge_w = icon_size + 18 if icon is not None else 0
        icon_gap = gap if badge_w else 0
        chip_w = max(1, (card_panel[2] - card_panel[0] - 68 - gap * (n_chips - 1) - badge_w - icon_gap) // n_chips)
        for ci, label in enumerate(chips):
            x0 = card_panel[0] + 34 + ci * (chip_w + gap)
            active = ci == min(active_step, n_chips - 1) and p >= 0.16
            col = accents[ci % len(accents)]
            img = _clay_card(img, (x0, chip_y, x0 + chip_w, chip_y + int(height * .075)), _blend(bg0, col, .30 if active else .10), col if active else muted, _shade(col, .42), radius=16, depth=7 if active else 3, shadow_blur=7)
            d = ImageDraw.Draw(img)
            chip_font = font(max(13, int(width * .014)), True)
            d.text((x0 + chip_w // 2, chip_y + int(height * .037)), _fit_pixels(d, label, chip_font, chip_w - 20, 100), anchor="mm", font=chip_font, fill=white)
        if icon is not None:
            badge_h = icon_size + 18
            badge_x = card_panel[2] - badge_w - 22
            badge_y = chip_y + (int(height * .075) - badge_h) // 2
            img = _clay_card(img, (badge_x, badge_y, badge_x + badge_w, badge_y + badge_h), (10, 20, 38), a1, _shade(a1, .45), radius=badge_h // 2, depth=4, shadow_blur=5)
            img = _paste_scaled(img, icon, badge_x + badge_w // 2, badge_y + badge_h // 2, target_w=icon_size)
            d = ImageDraw.Draw(img)
    elif (is_pie_donut or is_network_graph or is_isometric_3d or is_glowing_timeline
          or is_terminal_typing or is_git_branch_flow or is_data_pipeline_3d
          or is_heatmap_grid or is_database_schema_3d or is_security_lock_matrix
          or is_3d_pipeline_flow or is_3d_database_explorer or is_isometric_3d_architecture
          or is_holographic_terminal or is_3d_security_command_center or is_orbiting_3d_system
          or is_3d_git_universe or is_split_screen_3d_compare
          or is_3d_microservices_mesh or is_3d_kubernetes_cluster
          or is_3d_api_request_journey or is_3d_deployment_rolling
          or is_3d_failure_cascade or is_3d_ai_agent_workflow
          or is_prompt_to_product_hero or is_integration_ecosystem_hero
          or is_live_product_dashboard_hero or is_trust_compliance_proof_hero
          or is_soft_3d_product_stage_hero
          or is_query_plan_waterfall or is_cdc_log_stream or is_data_lineage_graph
          or is_retry_backoff_timeline or is_rag_vector_space or is_agent_tool_trace
          or is_partition_skew_visualizer or is_schema_evolution_diff
          or is_layered_3d_stack or is_audit_shield_card or is_orbiting_metric_ring
          or is_split_diff_terminal or is_video_scrubber_zoom or is_command_palette_overlay):
        # These renderers own the full canvas and intentionally bypass the
        # generic card shell. Keep the same normalized 30 fps clock used by
        # the rest of the topic renderer so their entrance animations remain
        # stable across export resolutions and preview frame rates.
        from core.model_registry import render_new_visual_model

        model_frame = int(round(max(0.0, min(1.0, p)) * 30.0))
        try:
            model_img = render_new_visual_model(
                visual_mode, dict(vd), model_frame, 30.0, (width, height)
            )
        except Exception:
            if p <= 0.001:
                _LOGGER.warning("Visual adapter %r failed; using the native card fallback", visual_mode, exc_info=True)
            model_img = None
        if model_img is not None:
            img = model_img.convert("RGBA")
            # Full-canvas models draw their own headline; mark this so the
            # shared scene header below does not stamp a second title over it.
            vd["_full_canvas_visual_rendered"] = True
        else:
            # A missing optional adapter must not silently leave only the
            # background/title on screen. Reuse the stable native node card.
            fallback_labels = [str(label).strip() for label in node_labels if str(label).strip()]
            for candidate in (title, subtitle, str(scene.get("narration") or "")):
                candidate = str(candidate).strip()
                if candidate and candidate.casefold() not in {x.casefold() for x in fallback_labels}:
                    fallback_labels.append(candidate[:48])
                if len(fallback_labels) >= 4:
                    break
            img = _draw_normalized_chain_card(
                img, card_panel, fallback_labels[:4], active_step, p,
                bg0, accents, white, muted, font, width, height,
            )
        d = ImageDraw.Draw(img)
    elif is_star_hub:
        img = _draw_star_hub_card(img, card_panel, node_labels, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_normalized_chain:
        img = _draw_normalized_chain_card(img, card_panel, node_labels, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_side_by_side:
        img = _draw_side_by_side_vs_card(img, card_panel, node_labels, active_step, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_file_transfer:
        img = _draw_file_transfer_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_laptop_demo:
        img = _draw_laptop_demo_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_page_scroll:
        img = _draw_page_scroll_focus_card(img, card_panel, node_labels, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_before_after_slider:
        img = _draw_before_after_slider_card(img, card_panel, node_labels, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_marker_draw:
        img = _draw_marker_draw_card(img, card_panel, node_labels, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_bento_grid:
        img = _draw_bento_tile_grid_card(img, card_panel, node_labels, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_tunnel_helix:
        img = _draw_tunnel_helix_card(img, card_panel, node_labels, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_browser_highlight:
        img = _draw_browser_highlighter_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_extrude_stat:
        img = _draw_extrude_stat_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_mobile_mockup:
        img = _draw_mobile_app_mockup_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_chat_thread:
        img = _draw_chat_thread_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_pr_diff:
        img = _draw_pr_diff_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_mcq_quiz:
        img = _draw_mcq_quiz_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_prompt_agent:
        img = _draw_prompt_agent_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_kpi_glass:
        img = _draw_kpi_glass_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_notif_stack:
        img = _draw_notification_stack_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_iam_matrix:
        img = _draw_iam_security_matrix_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_api_req:
        img = _draw_api_request_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_roadmap_tl:
        img = _draw_roadmap_timeline_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_flashcard:
        img = _draw_flashcard_flip_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_scoreboard:
        img = _draw_scoreboard_leaderboard_card(img, card_panel, node_labels, vd, active_step, p, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_sql_table:
        img = _draw_sql_table_card(img, card_panel, vd, node_labels, active_step, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_venn:
        img = _draw_venn_card(img, card_panel, node_labels, active_step, bg0, accents, white, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_tree:
        img = _draw_tree_card(img, card_panel, node_labels, active_step, bg0, accents, white, muted, font, width, height)
        d = ImageDraw.Draw(img)
    elif is_funnel:
        img = _draw_funnel_gauge_card(img, card_panel, node_labels, metrics, active_step, bg0, accents, white, font, width, height, progress=p)
        d = ImageDraw.Draw(img)
    elif is_mistake_diff:
        vd_step = dict(vd, _active_step=active_step)
        img = _draw_mistake_diff_card(img, card_panel, node_labels, vd_step, bg0, white, font, width, height)
        d = ImageDraw.Draw(img)
    elif metrics and (has_explicit_metrics or visual_mode == "metric_bars" or not is_code_scene):
        img = _draw_metric_bars_card(
            img, card_panel, metrics, active_step, p, bg0, bg1, accents, white, muted, font, width, height, chart_asset=chart_asset
        )
        d = ImageDraw.Draw(img)
    elif is_code_scene:
        img = _draw_code_snippet_card(
            img,
            card_panel,
            code_snip,
            node_labels,
            active_step,
            bg0,
            bg1,
            accents,
            white,
            muted,
            font,
            width,
            height,
            domain=str(vd.get("domain") or ""),
            code_snippet_asset=code_snippet_asset,
            progress=p,
        )
        d = ImageDraw.Draw(img)
    elif archetype == "hero_alert_card":
        card_x0, card_x1 = bx0 + int(width * .02), bx1 - int(width * .02)
        card_y0, card_y1 = by0 + int(height * .015), by1 - int(height * .015)
        img = _clay_card(img, (card_x0, card_y0, card_x1, card_y1), _blend(bg0, a2, 0.16), a1, _shade(_blend(bg0, a2, 0.25), 0.58), radius=28, depth=12)
        d = ImageDraw.Draw(img)
        hero_spr = _cached_clay_sprite(clay_asset, int(width * .21)) if clay_asset else None
        raw_badge = (domain_label or "KEY CONCEPT").upper()
        badge_font = font(max(12, int(width * .013)), True)
        max_badge_w = (card_x1 - card_x0) - ((hero_spr.width + 44) if hero_spr is not None else 48)
        badge_tw = int(d.textlength(raw_badge, font=badge_font))
        badge_x1 = card_x0 + 24 + min(max_badge_w, max(int(width * .26), badge_tw + 38))
        img = _clay_card(img, (card_x0 + 24, card_y0 + 22, badge_x1, card_y0 + int(height * .058)), _blend(bg0, a3, 0.26), a3, _shade(a3, 0.50), radius=14, depth=5, shadow_blur=6)
        d = ImageDraw.Draw(img)
        badge_text = _fit_pixels(d, raw_badge, badge_font, badge_x1 - card_x0 - 44, 42)
        d.text(((card_x0 + 24 + badge_x1) // 2, card_y0 + 22 + int(height * .058 - 22) // 2), badge_text, anchor="mm", font=badge_font, fill=white)
        card_headline = subtitle if (subtitle and subtitle.lower() != title.lower()) else str(vd.get("topic") or title)
        spr_w = (hero_spr.width + 14) if hero_spr is not None else 0
        head_area_w = max(120, int((card_x1 - card_x0) - 54 - spr_w))
        hl_lines, hl_font, hl_lh, _ = _fit_text_block(d, font, card_headline, max(21, int(width * .023)), head_area_w, int(height * .135), 3, font_scale)
        hl_y0 = card_y0 + int(height * .142) - (len(hl_lines) - 1) * hl_lh / 2
        for hi, hline in enumerate(hl_lines):
            d.text((card_x0 + 24 + head_area_w // 2, hl_y0 + hi * hl_lh), hline, anchor="mm", font=hl_font, fill=white)
        if hero_spr is not None:
            sx = card_x1 - hero_spr.width - 22
            sy = card_y0 + 22 + bob_y
            img.alpha_composite(hero_spr, (sx, sy))
            d = ImageDraw.Draw(img)
        chip_y = card_y0 + int(height * .246)
        n_chips = max(1, min(3, len(node_labels)))
        cgap = int(width * .02)
        cw = (card_x1 - card_x0 - 48 - cgap * (n_chips - 1)) // n_chips
        for ci, clab in enumerate(node_labels[:n_chips]):
            cx0 = card_x0 + 24 + ci * (cw + cgap)
            focused_chip = ci == min(active_step, n_chips - 1)
            future_chip = ci > min(active_step, n_chips - 1)
            pop = 4 if focused_chip else 0
            c_col = accents[ci % 4]
            img = _clay_card(
                img,
                (cx0 - pop // 2, chip_y - pop // 2, cx0 + cw + pop // 2, chip_y + int(height * .090) + pop // 2),
                _blend(bg0, c_col, 0.34 if focused_chip else (0.14 if not future_chip else 0.06)),
                c_col if focused_chip else (muted if not future_chip else _blend(bg1, muted, 0.35)),
                _shade(c_col, 0.54 if focused_chip else 0.22),
                radius=18,
                depth=9 if focused_chip else 4,
                shadow_blur=8,
            )
            d = ImageDraw.Draw(img)
            chip_txt_col = white if focused_chip else (_blend(white, muted, 0.42) if not future_chip else _blend(muted, bg0, 0.30))
            block_text(cx0 + cw // 2, chip_y + int(height * .045), cw - 12, int(height * .076), clab, max(15, int(width * .016)) if focused_chip else max(14, int(width * .015)), fill=chip_txt_col)
        if code_snip:
            cy_code = card_y1 - int(height * .065)
            img = _clay_card(img, (card_x0 + 24, cy_code - 24, card_x1 - 24, cy_code + 24), (12, 20, 36), a3, _shade(a1, 0.45), radius=14, depth=5, shadow_blur=6)
            d = ImageDraw.Draw(img)
            code_font = font(max(14, int(width * .0145)), True)
            code_text = _fit_pixels(d, code_snip, code_font, card_x1 - card_x0 - 76, 88)
            d.text(((card_x0 + card_x1) // 2, cy_code), code_text, anchor="mm", font=code_font, fill=a3)
    elif archetype == "terminal_log_view":
        tx0, tx1 = bx0 + int(width * .02), bx1 - int(width * .02)
        ty0, ty1 = by0 + int(height * .01), by1 - int(height * .01)
        img = _clay_card(img, (tx0, ty0, tx1, ty1), (9, 15, 28), a1, _shade(a1, 0.48), radius=24, depth=12)
        d = ImageDraw.Draw(img)
        hdr_h = int(height * .056)
        d.rounded_rectangle((tx0, ty0, tx1, ty0 + hdr_h), radius=18, fill=_blend((7, 13, 24), a1, 0.18))
        for i, col in enumerate((a3, a2, a1)):
            d.ellipse((tx0 + 26 + i * 26, ty0 + hdr_h // 2 - 7, tx0 + 40 + i * 26, ty0 + hdr_h // 2 + 7), fill=col)
        terminal_font = font(max(13, int(width * .014)), True)
        terminal_header = _fit_pixels(d, code_snip or "EXECUTION TRACE", terminal_font, tx1 - tx0 - 154, 72)
        d.text((tx0 + 122, ty0 + hdr_h // 2), terminal_header, anchor="lm", font=terminal_font, fill=white)
        items = node_labels[:4]
        act_term = min(active_step, max(0, len(items) - 1))
        row_span = (ty1 - (ty0 + hdr_h + 24) - 18) // max(1, len(items))
        for i, label in enumerate(items):
            yy = ty0 + hdr_h + 28 + i * row_span
            row_mid = yy + max(16, (row_span - 24) // 2)
            active_row = i == act_term
            future_row = i > act_term
            status = "ACTIVE" if active_row else ("DONE" if not future_row else "NEXT")
            color = a1 if active_row else (a3 if not future_row else _blend(muted, bg0, 0.32))
            if active_row:
                d.rounded_rectangle((tx0 + 18, yy, tx1 - 18, yy + row_span - 18), radius=12, fill=_blend((7, 13, 24), a1, 0.24), outline=a1, width=2)
            status_font = font(max(13, int(width * .014)), True)
            status_text = _fit_pixels(d, f"{i + 1:02d}  {status}", status_font, int(width * .16), 24)
            status_x = tx0 + 34
            d.text((status_x, row_mid), status_text, anchor="lm", font=status_font, fill=color)
            label_x = max(
                tx0 + int(width * .22),
                int(status_x + d.textlength(status_text, font=status_font) + width * .035),
            )
            label_width = max(24, tx1 - 18 - label_x - int(width * .025))
            txt_font = font(max(17, int(width * .0185)) if active_row else max(15, int(width * .0165)), active_row)
            label_text = _fit_pixels(d, label, txt_font, label_width, 34)
            row_txt_col = white if active_row else (_blend(white, muted, 0.42) if not future_row else _blend(muted, bg0, 0.32))
            d.text((label_x, row_mid), label_text, anchor="lm", font=txt_font, fill=row_txt_col)
    elif archetype == "checklist_takeaway":
        card_x0, card_x1 = bx0 + int(width * .025), bx1 - int(width * .025)
        card_y0, card_y1 = by0 + int(height * .015), by1 - int(height * .015)
        img = _clay_card(img, (card_x0, card_y0, card_x1, card_y1), _blend(bg0, a1, 0.16), a1, _shade(a1, 0.45), radius=28, depth=12)
        d = ImageDraw.Draw(img)
        checklist_title_font = font(max(19, int(width * .020)), True)
        checklist_title = _fit_pixels(d, title, checklist_title_font, card_x1 - card_x0 - 56, 42)
        d.text(((card_x0 + card_x1) // 2, card_y0 + int(height * .050)), checklist_title, anchor="mm", font=checklist_title_font, fill=white)
        items = node_labels[:4]
        row_span = (card_y1 - card_y0 - int(height * .12)) // max(1, len(items))
        act_chk = min(active_step, max(0, len(items) - 1))
        for i, label in enumerate(items):
            yy = card_y0 + int(height * .115) + i * row_span
            row_focused = i == act_chk
            row_future = i > act_chk
            color = accents[i % 4]
            if row_focused:
                d.rounded_rectangle((card_x0 + 18, yy - max(22, row_span // 3), card_x1 - 18, yy + max(22, row_span // 3)), radius=14, fill=_blend(bg0, color, 0.22), outline=color, width=2)
            ring_col = color if not row_future else _blend(muted, bg0, 0.35)
            d.ellipse((card_x0 + int(width * .06) - 13, yy - 13, card_x0 + int(width * .06) + 13, yy + 13), outline=ring_col, width=4 if row_focused else 3)
            if not row_future:
                d.line((card_x0 + int(width * .06) - 6, yy, card_x0 + int(width * .06), yy + 7), fill=ring_col, width=3)
                d.line((card_x0 + int(width * .06), yy + 7, card_x0 + int(width * .06) + 11, yy - 8), fill=ring_col, width=3)
            chk_font = font(max(17, int(width * .0185)) if row_focused else max(15, int(width * .0165)), True)
            txt_col = white if row_focused else (_blend(white, muted, 0.42) if not row_future else _blend(muted, bg0, 0.32))
            d.text((card_x0 + int(width * .11), yy), _fit_pixels(d, label, chk_font, card_x1 - card_x0 - int(width * .15), 36), anchor="lm", font=chk_font, fill=txt_col)
    elif archetype == "cta_summary_card":
        card_x0, card_x1 = bx0 + int(width * .03), bx1 - int(width * .03)
        card_y0, card_y1 = by0 + int(height * .02), by1 - int(height * .02)
        img = _clay_card(img, (card_x0, card_y0, card_x1, card_y1), _blend(bg0, a2, 0.18), a3, _shade(a2, 0.48), radius=30, depth=12)
        d = ImageDraw.Draw(img)
        kt_font = font(max(13, int(width * .020)), True)
        d.text(((card_x0 + card_x1) // 2, card_y0 + int(height * .055)), _fit_pixels(d, "KEY TAKEAWAYS", kt_font, card_x1 - card_x0 - 40, 28), anchor="mm", font=kt_font, fill=a3)
        block_text((card_x0 + card_x1) // 2, card_y0 + int(height * .14), int((card_x1 - card_x0) * .86), int(height * .10), title, max(23, int(width * .026)))
        items = node_labels[:3]
        act_cta = min(active_step, max(0, len(items) - 1))
        cta_row_step = int(height * .068)
        cta_pill_half = max(12, min(22, int(height * .025)))
        for ci, clab in enumerate(items):
            yy = card_y0 + int(height * .230) + ci * cta_row_step
            focused_c = ci == act_cta
            future_c = ci > act_cta
            pop = 5 if focused_c else 0
            c_col = accents[ci % 4]
            img = _clay_card(
                img,
                (card_x0 + 28 - pop, yy - cta_pill_half - (2 if focused_c else 0), card_x1 - 28 + pop, yy + cta_pill_half + (2 if focused_c else 0)),
                _blend(bg0, c_col, 0.36 if focused_c else (0.18 if not future_c else 0.07)),
                white if focused_c else (c_col if not future_c else _blend(bg0, c_col, 0.36)),
                _shade(c_col, 0.58 if focused_c else 0.24),
                radius=14,
                depth=9 if focused_c else 4,
                shadow_blur=6,
            )
            d = ImageDraw.Draw(img)
            takeaway_font = font(max(16, int(width * .017)) if focused_c else max(15, int(width * .0155)), True)
            takeaway_text = _fit_pixels(d, clab, takeaway_font, card_x1 - card_x0 - 84, 40)
            t_col = white if focused_c else (_blend(white, muted, 0.38) if not future_c else _blend(muted, bg0, 0.28))
            d.text(((card_x0 + card_x1) // 2, yy), takeaway_text, anchor="mm", font=takeaway_font, fill=t_col)
    elif layout_mode == "timeline":
        xs = [int(ix0 + (ix1 - ix0) * (i / max(1, count - 1))) for i in range(count)] if count > 1 else [cx]
        ay = (by0 + by1) // 2
        phx = int(bx0 + (bx1 - bx0) * phase)
        d.line((bx0, ay, bx1, ay), fill=_shade(a1, .45), width=max(4, int(width * .005)))
        d.line((bx0, ay, phx, ay), fill=a3, width=max(5, int(width * .006)))
        for i, x in enumerate(xs):
            up = i % 2 == 0
            ly = ay - int(height * .075) if up else ay + int(height * .075)
            stem_end = ly + int(height * .022) if up else ly - int(height * .022)
            d.line((x, ay, x, stem_end), fill=_shade(a2, .7), width=3)
            node_box(x, y_box := ly, int(width * .24), int(height * .078), accents[i % 4], node_labels[i], i == active_step, future=(i > active_step))
            _ = y_box
            d.ellipse((x - 7, ay - 7, x + 7, ay + 7), fill=white)
        d.ellipse((phx - 9, ay - 9, phx + 9, ay + 9), fill=a3, outline=white, width=2)
    elif layout_mode == "radar":
        # Radial "wheel": nodes ride a breathing ring, linked by chords and spokes
        # with a travelling highlight. Deliberately NOT concentric range rings plus
        # a sweeping needle, so this archetype can never read as a radar sweep.
        rcx, rcy = cx, (by0 + by1) // 2
        maxr = int(min(bx1 - bx0, by1 - by0) * 0.44)
        pts = []
        for i in range(count):
            ba = -math.pi / 2 + 2 * math.pi * i / max(1, count)
            rr = int(maxr * (0.62 + 0.20 * (0.5 + 0.5 * math.sin(2 * math.pi * (phase + i * 0.18)))))
            pts.append((rcx + int(rr * math.cos(ba)), rcy + int(rr * math.sin(ba)), ba))
        d.ellipse((rcx - 10, rcy - 10, rcx + 10, rcy + 10), fill=a3)
        act_rad = min(active_step, max(0, count - 1))
        for i, (x, y, _) in enumerate(pts):
            nx, ny, _ = pts[(i + 1) % len(pts)]
            d.line((x, y, nx, ny), fill=_shade(a2, .5), width=max(2, int(width * .003)))
            is_act_r = i == act_rad
            d.line((rcx, rcy, x, y), fill=accents[i % 4] if is_act_r else _shade(a1, .45), width=max(4, int(width * .005)) if is_act_r else max(2, int(width * .0035)))
        for i, (x, y, ba) in enumerate(pts):
            is_act_r = i == act_rad
            is_fut_r = i > act_rad
            pulse = max(7, int(width * (.013 if is_act_r else .008) * (0.75 + 0.45 * (0.5 + 0.5 * math.sin(2 * math.pi * (phase + i * .2))))))
            if is_act_r:
                d.ellipse((x - pulse - 4, y - pulse - 4, x + pulse + 4, y + pulse + 4), outline=white, width=2)
            d.ellipse((x - pulse, y - pulse, x + pulse, y + pulse), fill=accents[i % 4] if not is_fut_r else _blend(bg0, accents[i % 4], 0.45))
            lab_r = maxr * 1.16
            lx = rcx + int(lab_r * math.cos(ba))
            ly = rcy + int(lab_r * math.sin(ba))
            lx = max(bx0 + int(width * .06), min(bx1 - int(width * .06), lx))
            ly = max(by0 + int(height * .03), min(by1 - int(height * .03), ly))
            radar_font = font(max(13, int(width * .014)) if is_act_r else max(12, int(width * .0125)), True)
            radar_label = _fit_pixels(d, node_labels[i], radar_font, int(width * .20), 32)
            r_col = white if is_act_r else (_blend(white, muted, 0.40) if not is_fut_r else _blend(muted, bg0, 0.25))
            d.text((lx, ly), radar_label, anchor="mm", font=radar_font, fill=r_col)
    elif layout_mode == "hub":
        hcx, hcy = cx, (by0 + by1) // 2
        rad = int(min(bx1 - bx0, by1 - by0) * 0.34)
        for i in range(count):
            ang = -math.pi / 2 + 2 * math.pi * i / max(1, count) + phase * 0.4
            x = hcx + int(rad * math.cos(ang))
            y = hcy + int(rad * math.sin(ang))
            travel(hcx, hcy, x, y, accents[i % 4], i * 0.13)
        for i in range(count):
            ang = -math.pi / 2 + 2 * math.pi * i / max(1, count) + phase * 0.4
            x = hcx + int(rad * math.cos(ang))
            y = hcy + int(rad * math.sin(ang))
            node_box(x, y, int(width * .21), int(height * .062), accents[i % 4], node_labels[i], i == active_step, future=(i > active_step))
        hw, hh = int(width * .27), int(height * .092)
        d.rounded_rectangle((hcx - hw // 2, hcy - hh // 2, hcx + hw // 2, hcy + hh // 2), radius=18, fill=_shade(a1, .34), outline=a1, width=2)
        hub_font = font(max(15, int(width * .015)), True)
        hub_text = _fit_pixels(d, domain_label or title, hub_font, hw - 24, 40)
        d.text((hcx, hcy), hub_text, anchor="mm", font=hub_font, fill=white)
    elif layout_mode in ("layers", "checklist"):
        lw = int((bx1 - bx0) * 0.86)
        lh = int(height * .072)
        gap = int(height * .026)
        total = count * lh + (count - 1) * gap
        y0 = (by0 + by1) // 2 - total // 2 + lh // 2
        for i in range(count):
            y = y0 + i * (lh + gap)
            focused = i == active_step
            future = i > active_step
            pop = 6 if focused else 0
            color = accents[i % 4]
            img = _clay_card(
                img,
                (cx - lw // 2 - pop, y - lh // 2 - pop // 2, cx + lw // 2 + pop, y + lh // 2 + pop // 2),
                _shade(color, .38) if focused else (_blend(bg0, bg1, .74) if not future else _blend(bg0, bg1, .42)),
                color if focused else (muted if not future else _blend(bg1, muted, .35)),
                _shade(color, .54 if focused else .22),
                radius=18,
                depth=8 if focused else 4,
                shadow_blur=8,
            )
            d = ImageDraw.Draw(img)
            layer_font = font(max(16, int(width * .016)) if focused else max(14, int(width * .0145)), True)
            layer_text = _fit_pixels(d, node_labels[i], layer_font, lw - 36, 34)
            d.text((cx, y), layer_text, anchor="mm", font=layer_font, fill=white if focused else (_blend(white, muted, 0.42) if not future else _blend(muted, bg0, 0.30)))
    elif layout_mode == "compare":
        cols = max(1, min(4, count))
        labels_c = node_labels[:cols]
        span = bx1 - bx0
        pad_x = int(span * 0.035) if cols > 1 else 0
        col_w = (span - pad_x * (cols - 1)) // cols
        top = by0 + int((by1 - by0) * 0.05)
        bot = by1 - int((by1 - by0) * 0.05)
        for i in range(cols):
            x0 = bx0 + i * (col_w + pad_x)
            col = accents[i % 4]
            focused = i == active_step % cols
            future = i > active_step % cols
            pop = 4 if focused else 0
            img = _clay_card(
                img,
                (x0 - pop // 2, top - pop, x0 + col_w + pop // 2, bot + pop // 2),
                _shade(col, .34) if focused else (_blend(bg0, bg1, .74) if not future else _blend(bg0, bg1, .44)),
                col if focused else (muted if not future else _blend(bg1, muted, .35)),
                _shade(col, .52 if focused else .22),
                radius=22,
                depth=10 if focused else 4,
                shadow_blur=10,
            )
            d = ImageDraw.Draw(img)
            hdr_y1 = top + int(height * .046)
            d.rounded_rectangle((x0 + 8, top + 8, x0 + col_w - 8, hdr_y1), radius=14, fill=_shade(col, .58 if focused else (.42 if not future else .24)))
            hdr_txt = f"0{i + 1}" if cols >= 3 else ("VS · A" if i == 0 else "VS · B")
            d.text((x0 + col_w // 2, (top + 8 + hdr_y1) // 2), hdr_txt, anchor="mm", font=font(max(12, int(width * .013)), True), fill=white if not future else _blend(muted, white, 0.3))
            block_text(x0 + col_w // 2, (hdr_y1 + bot) // 2, col_w - 14, bot - hdr_y1 - 16, labels_c[i], max(18, int(width * .0195)) if focused else max(16, int(width * .0175)), fill=white if focused else (_blend(white, muted, 0.42) if not future else _blend(muted, bg0, 0.30)))
            if cols == 2 and i == 0:
                d.text((x0 + col_w + pad_x // 2, (top + bot) // 2), "VS", anchor="mm", font=font(max(16, int(width * .017)), True), fill=a3)
    else:  # data-flow graph (default pipeline)
        graph = _scene_data_flow(scene, node_labels)
        graph_nodes = graph["nodes"]
        graph_ids = {str(node.get("id")): node for node in graph_nodes}
        max_col = max(1, max(int(node.get("column", i)) for i, node in enumerate(graph_nodes)))
        mid_y = (by0 + by1) // 2
        graph_left, graph_right = int(width * .115), int(width * .885)
        graph_span = graph_right - graph_left
        box_w = min(int(width * .21), max(48, int(graph_span / (max_col + 1) * .76)))
        box_h = int(height * .066)
        span0, span1 = graph_left + box_w // 2 + 4, graph_right - box_w // 2 - 4
        positions = {}
        for i, node in enumerate(graph_nodes):
            col = max(0, min(max_col, int(node.get("column", i))))
            lane = max(-2, min(2, int(node.get("lane", 0))))
            drift = math.sin(2*math.pi*(p + i*.17))
            x = int(span0 + (span1-span0)*col/max_col + math.sin(2*math.pi*p)*width*.004)
            y = int(mid_y + lane*height*.075 + drift*height*.006)
            positions[str(node.get("id"))] = (x,y)
        edge_palette = {"data":a1,"clean":(52,211,153),"layer":a3,"fan_out":a2,"fan_in":a3,"retry":(248,113,113),"fallback":(251,191,36),"dead_letter":(251,191,36),"quarantine":(248,113,113)}
        for ei, edge in enumerate(graph["edges"]):
            source, dest = str(edge.get("from")), str(edge.get("to"))
            if source not in positions or dest not in positions:
                continue
            x1,y1=positions[source]; x2,y2=positions[dest]
            direction = -1 if x2 <= x1 else 1
            start=(x1+direction*box_w//2,y1)
            finish=(x2-direction*box_w//2,y2)
            kind=str(edge.get("kind") or "data")
            color=edge_palette.get(kind,a1)
            if kind in {"retry","fallback","dead_letter","quarantine"} or x2 <= x1:
                route_y = min(by1-10,max(by0+10, (y1+y2)//2 + (1 if ei%2 else -1)*int(height*.055)))
                pts=[start,(start[0]+direction*int(width*.035),start[1]),(start[0]+direction*int(width*.035),route_y),(finish[0]-direction*int(width*.035),route_y),(finish[0]-direction*int(width*.035),finish[1]),finish]
            elif y1 != y2:
                mid_x=(start[0]+finish[0])//2
                pts=[start,(mid_x,y1),(mid_x,y2),finish]
            else:
                pts=[start,finish]
            d.line(pts,fill=_shade(color,.45),width=max(7,int(width*.010)),joint="curve")
            d.line(pts,fill=color,width=max(3,int(width*.003)),joint="curve")
            # Frame-time packets are pure functions of progress, edge index and topology.
            t=(p*1.4 + ei*.23)%1.0
            seg_len=[math.hypot(pts[j+1][0]-pts[j][0],pts[j+1][1]-pts[j][1]) for j in range(len(pts)-1)]
            total_len=max(1.0,sum(seg_len)); distance=t*total_len
            for j,length in enumerate(seg_len):
                if distance <= length or j==len(seg_len)-1:
                    q=distance/max(1.0,length)
                    qx=int(pts[j][0]+(pts[j+1][0]-pts[j][0])*q); qy=int(pts[j][1]+(pts[j+1][1]-pts[j][1])*q)
                    r=max(4,int(width*.006))
                    # A short luminous trail makes clean and corrupt packets
                    # readable at mobile speed without adding another widget.
                    trail_color = color if kind in {"quarantine", "retry", "fallback"} else (220, 245, 255)
                    for trail_i in range(6, 0, -1):
                        trail_t = max(0.0, t - trail_i * .022)
                        trail_distance = trail_t * total_len
                        for trail_j, trail_length in enumerate(seg_len):
                            if trail_distance <= trail_length or trail_j == len(seg_len) - 1:
                                trail_q = trail_distance / max(1.0, trail_length)
                                tx = int(pts[trail_j][0] + (pts[trail_j+1][0] - pts[trail_j][0]) * trail_q)
                                ty = int(pts[trail_j][1] + (pts[trail_j+1][1] - pts[trail_j][1]) * trail_q)
                                tr = max(2, r - trail_i // 2)
                                d.ellipse((tx-tr, ty-tr, tx+tr, ty+tr), fill=(*trail_color, max(28, 165-trail_i*22)))
                                break
                            trail_distance -= trail_length
                    d.ellipse((qx-r-4,qy-r-4,qx+r+4,qy+r+4),fill=(*color,105))
                    d.ellipse((qx-r,qy-r,qx+r,qy+r),fill=(245,250,255))
                    # Ripple when the packet reaches its destination node.
                    if t > .84:
                        ripple = int(width * (.012 + .035 * ((t - .84) / .16)))
                        d.ellipse((finish[0]-ripple, finish[1]-ripple, finish[0]+ripple, finish[1]+ripple), outline=(*color, int(190 * (1.0 - (t-.84)/.16))), width=max(2, int(width*.002)))
                    break
                distance-=length
        beat_list = scene.get("beats") if isinstance(scene.get("beats"),list) and scene.get("beats") else [{}]
        focus_id = str(beat_list[max(0,min(len(beat_list)-1,int(scene.get("_voice_beat_index",active_step))))].get("focus_id") or "")
        active_node = next((n for n in graph_nodes if str(n.get("id"))==focus_id or str(n.get("label"))==focus_id), graph_nodes[min(active_step,len(graph_nodes)-1)])
        focus_point = positions[str(active_node.get("id"))]
        scene["_resolved_focus"]={"x":focus_point[0]/width,"y":focus_point[1]/height}
        word_sync = _word_node_sync(
            scene,
            scene.get("_scene_words"),
            float(scene.get("_elapsed_sec", p * max(.05, _safe_float(scene.get("duration"), 1.0)))),
            max(.05, _safe_float(scene.get("audio_duration_sec"), _safe_float(scene.get("duration"), 1.0))),
        )
        for i,node in enumerate(graph_nodes):
            x,y=positions[str(node.get("id"))]
            state=str(node.get("state") or "active").lower()
            color={"failed":(248,113,113),"error":(248,113,113),"warning":(251,191,36),"retry":(251,191,36),"quarantine":(248,113,113),"success":(52,211,153),"verified":(52,211,153)}.get(state,accents[i%len(accents)])
            focused = node is active_node or i==active_step
            future = i > active_step and not focused
            pop = 4 if focused else 0
            fill=_shade(color,.36 if focused else (.17 if not future else .09))
            d.rounded_rectangle((x-box_w//2-pop,y-box_h//2-pop//2,x+box_w//2+pop,y+box_h//2+pop//2),radius=16,fill=fill,outline=color if focused else (_blend(muted, bg0, 0.35) if future else None),width=3 if focused else 1)
            if word_sync and (str(node.get("id")) == word_sync.get("target") or str(node.get("label", "")).lower().find(str(word_sync.get("term", "")).lower()) >= 0 or (focused and not word_sync.get("target"))):
                pulse = float(word_sync.get("intensity", .7))
                ring = int(width * (.018 + .026 * pulse))
                d.ellipse((x-box_w//2-ring, y-box_h//2-ring, x+box_w//2+ring, y+box_h//2+ring), outline=(*a3, int(90 + 140 * pulse)), width=max(2, int(width*.003)))
                d.rounded_rectangle((x-box_w//2, y-box_h//2-int(height*.032), x-box_w//2+int(width*.16), y-box_h//2-int(height*.008)), radius=8, fill=(*a3, int(120 + 100*pulse)))
                sync_font = font(max(9, int(width*.009)), True)
                sync_text = _fit_pixels(d, str(word_sync.get("term")), sync_font, int(width * .14), 28)
                d.text((x-box_w//2+int(width*.08), y-box_h//2-int(height*.020)), sync_text, anchor="mm", font=sync_font, fill=white)
            stage_lbl = str(node.get("label") or "Stage")
            n_ic_sz = max(14, min(18, int(box_h * 0.44)))
            ic_cx = x - box_w // 2 + n_ic_sz // 2 + 8
            img, drew_n_ic = _draw_card_node_badge(img, stage_lbl, ic_cx, y, n_ic_sz, color, allow_domain_fallback=False)
            d = ImageDraw.Draw(img)
            if not drew_n_ic:
                d.ellipse((x - box_w // 2 + 9, y - 6, x - box_w // 2 + 21, y + 6), fill=color)
            node_font = font(max(11, int(width * .0115)), focused)
            text_left = (ic_cx + n_ic_sz // 2 + 8) if drew_n_ic else (x - box_w // 2 + 26)
            avail_w = max(24, (x + box_w // 2 - 6) - text_left)
            node_label = _fit_pixels(d, stage_lbl, node_font, avail_w, 20)
            d.text((text_left, y), node_label, anchor="lm", font=node_font, fill=white)
            payload=str(node.get("payload") or node.get("detail") or "")
            lower_gap = min((other_y - y - box_h for _, other_y in positions.values() if other_y > y), default=height)
            used_lower = 0
            if payload:
                payload_font=font(max(9,int(width*.009)),False)
                payload_label=_fit_pixels(d,payload,payload_font,box_w+int(width*.025),28)
                payload_height = d.textbbox((0, 0), payload_label, font=payload_font)[3] - d.textbbox((0, 0), payload_label, font=payload_font)[1] if payload_label else 0
                if payload_label and lower_gap >= payload_height + 14:
                    d.text((x,y+box_h//2+7),payload_label,anchor="mt",font=payload_font,fill=muted)
                    used_lower = payload_height + 8
            warning_text = ""
            if focused and state in {"failed", "error", "warning", "retry"}:
                warning_text = "RETRY / SAFE ROUTE"
            elif focused and state == "quarantine":
                warning_text = "CORRUPT → ISOLATED"
            if warning_text:
                warning_font = font(max(10, int(width * .0095)), True)
                warning_text = _fit_pixels(d, warning_text, warning_font, box_w + int(width * .025), 28)
                warning_height = d.textbbox((0, 0), warning_text, font=warning_font)[3] - d.textbbox((0, 0), warning_text, font=warning_font)[1] if warning_text else 0
                if warning_text and lower_gap >= used_lower + warning_height + 16:
                    d.text((x, y + box_h // 2 + used_lower + 10), warning_text, anchor="mt", font=warning_font, fill=color)

    if (is_star_hub or is_normalized_chain or is_file_transfer) and archetype != "hero_alert_card":
        # Floating Shapes & Callouts (Panel 2): subtle semantic pill tags + dashed connectors
        d = ImageDraw.Draw(img)
        cx0, cy0, cx1, cy1 = card_panel
        c_tag = "PII SAFE" if str(vd.get("domain") or "") == "security" else ("LIVE SYNC" if is_file_transfer else "INFO")
        c_col = (52, 211, 153) if is_file_transfer or str(vd.get("domain") or "") == "security" else a1
        pf = font(max(9, int(width * .0095)), True)
        pw_c = max(62, int(d.textlength(c_tag, font=pf)) + 20)
        ph_c = max(22, int(height * .022))
        px_c0, py_c0 = cx0 + 18, cy1 - ph_c - 12
        if is_file_transfer:
            py_c0 = cy0 + 14 + int((cy1 - cy0) * 0.16)
        img = _clay_card(img, (px_c0, py_c0, px_c0 + pw_c, py_c0 + ph_c), _blend(bg0, c_col, 0.30), c_col, _shade(c_col, 0.45), radius=ph_c // 2, depth=4, shadow_blur=5)
        d = ImageDraw.Draw(img)
        d.text((px_c0 + pw_c // 2, py_c0 + ph_c // 2), c_tag, anchor="mm", font=pf, fill=white)
        d.line((px_c0 + pw_c + 4, py_c0 + ph_c // 2, px_c0 + pw_c + 24, py_c0 + ph_c // 2), fill=c_col, width=2)

    beats = scene.get("beats") if isinstance(scene.get("beats"), list) and scene.get("beats") else []
    if not beats:
        beats = [{"focus_id": label, "callout_text": label, "camera_target": {"x": .28 + .44 * i / max(1, min(4, len(node_labels)) - 1), "y": .48}} for i, label in enumerate(node_labels[:4])]
    beat_count = max(1, min(5, len(beats)))
    beat_idx = int(scene.get("_voice_beat_index", int(p * beat_count)))
    beat_idx = max(0, min(beat_count - 1, beat_idx))
    beat = beats[beat_idx]
    resolved = scene.get("_resolved_focus") if isinstance(scene.get("_resolved_focus"), dict) else {}
    camera_target = resolved or (beat.get("camera_target") if isinstance(beat.get("camera_target"), dict) else scene.get("focus_coordinates") or {"x": .5, "y": .48})
    # Keep centered card archetypes stable on X while still allowing smooth depth motion
    stage_scene = scene
    if (
        is_star_hub or is_normalized_chain or is_side_by_side or is_file_transfer or is_laptop_demo or is_page_scroll
        or is_before_after_slider or is_marker_draw or is_bento_grid or is_tunnel_helix or is_browser_highlight or is_extrude_stat or _any_new_modern_card
        or is_code_scene or is_sql_table or is_venn or is_tree or is_funnel or is_mistake_diff or metrics
        or archetype in {"hero_alert_card", "split_vs_hook", "terminal_log_view", "checklist_takeaway", "cta_summary_card", "compare"}
    ):
        stage_scene = dict(scene)
        stage_scene["zoom_start"] = 1.0
        stage_scene["zoom_end"] = 1.03
        stage_scene["_resolved_focus"] = {"x": 0.5, "y": 0.48}
    img = _camera_focus_crop(img, stage_scene, p)
    motion_profile = str(vd.get("motion_profile") or "")
    bg_layer = bg_img
    if vd.get("interactive_motion"):
        im_art = _raster_svg(str(vd["interactive_motion"]), int(width * .92), int(height * .52))
        if im_art is not None:
            im_alpha = int(42 + 24 * (0.5 + 0.5 * math.sin(2 * math.pi * phase)))
            bg_layer = _paste_scaled(bg_layer, im_art, width // 2, int(height * .46), target_w=int(width * .92), alpha=im_alpha)
    if vd.get("extended_visual") and vd.get("extended_visual") != scene_visual_asset:
        ev_art = _raster_svg(str(vd["extended_visual"]), int(width * .86), int(height * .46))
        if ev_art is not None:
            bg_layer = _paste_scaled(bg_layer, ev_art, width // 2, int(height * .47), target_w=int(width * .86), alpha=26)
    if motion_profile in MOTION_PRIMITIVES:
        bg_layer = _apply_scene_motion(bg_layer, motion_profile, accents, p, scene_idx, width, height)
    bg_rgba = bg_layer.convert("RGBA")
    bg_rgba.alpha_composite(img)
    img = bg_rgba.convert("RGB")
    if isinstance(vd.get("alert_popup"), Mapping) and archetype != "hero_alert_card":
        img = _draw_alert_popup_toast(img, card_panel, vd["alert_popup"], p, bg0, white, font, width, height).convert("RGB")
    elapsed_sec = _safe_float(scene.get("_elapsed_sec"), p * max(.05, _safe_float(scene.get("duration"), 1.0)))
    img = _apply_beat_transition(img, transition_asset, elapsed_sec, scene_idx, accents, width, height)
    d = ImageDraw.Draw(img)

    # Render the topic icons cleanly without repeating icons/labels when fewer blocks exist.
    if icons:
        slot_count = max(1, min(4, len(icons), len(node_labels) if node_labels else len(icons)))
        act_icon = min(active_step, max(0, slot_count - 1))
        rail_w = int(width * .90)
        gap = max(6, int(width * .014))
        slot_w = (rail_w - gap * max(0, slot_count - 1)) // slot_count
        rail_x = (width - rail_w) // 2
        rail_y, rail_h = _bottom_icon_rail_geometry(height)
        for icon_idx, icon_path in enumerate(icons[:slot_count]):
            x0 = rail_x + icon_idx * (slot_w + gap)
            color = accents[icon_idx % len(accents)]
            icon_focused = icon_idx == act_icon
            icon_future = icon_idx > act_icon
            icon_size = max(14, min(int(width * .036), int(slot_w * .24)))
            pad_r = max(10, icon_size // 2 + (8 if icon_focused else 6))
            icon_cx = x0 + pad_r + 2
            icon_cy = rail_y + rail_h // 2
            is_brand_svg = any(tok in str(icon_path).lower() for tok in ("logos_", "devicon", "simple-icons"))
            d.ellipse(
                (icon_cx - pad_r, icon_cy - pad_r, icon_cx + pad_r, icon_cy + pad_r),
                fill=(26, 36, 56) if is_brand_svg else _blend(bg0, color, .42 if icon_focused else (.24 if not icon_future else .12)),
                outline=color if icon_focused else None,
                width=2 if icon_focused else 0,
            )
            art = _raster_svg(icon_path, icon_size, icon_size, None if is_brand_svg else ("#%02X%02X%02X" % color))
            if art is not None:
                img = _paste_scaled(img, art, icon_cx, icon_cy, target_w=icon_size, alpha=255 if not icon_future else 160)
                d = ImageDraw.Draw(img)
            raw_lbl = node_labels[icon_idx % len(node_labels)] if node_labels else f"ICON {icon_idx + 1}"
            label_x = icon_cx + pad_r + max(6, int(width * .009))
            label_w = max(30, x0 + slot_w - label_x - 2)
            lbl_lines, lbl_font, lbl_lh, _ = _fit_text_block(d, font, raw_lbl, max(12, int(width * .013)), label_w, rail_h - 4, 2)
            ly0 = icon_cy - (len(lbl_lines) - 1) * lbl_lh / 2
            ic_txt_col = white if icon_focused else (_blend(white, muted, 0.35) if not icon_future else _blend(muted, bg0, 0.25))
            for li, ltext in enumerate(lbl_lines):
                d.text((label_x, ly0 + li * lbl_lh), ltext, anchor="lm", font=lbl_font, fill=ic_txt_col)

    # Bottom karaoke zone: keep completely borderless (no repetitive bordered checklist boxes);
    if not scene.get("_ass_karaoke_active"):
        panel_w = int(width * .86)
        panel_h = max(36, int(height * .064))
        panel_y = int(height * .816)
        caption_text = str(beat.get("trigger_text") or beat.get("callout_text") or scene.get("narration") or subtitle).strip()
        caption_font = font(max(13, int(width * .018)), True)
        caption_text = _fit_pixels(d, caption_text, caption_font, int(panel_w * .88), 72)
        tw = max(140, int(d.textlength(caption_text, font=caption_font)) + 44)
        px0_c = max(int(width * .06), width // 2 - tw // 2)
        px1_c = min(int(width * .94), width // 2 + tw // 2)
        d.rounded_rectangle((px0_c, panel_y, px1_c, panel_y + panel_h), radius=panel_h // 2, fill=(8, 14, 28))
        d.text((width // 2, panel_y + panel_h // 2), caption_text, anchor="mm", font=caption_font, fill=white)

    # Left-side hardcoded @MangeshDataAI watermark ONLY (all extra header/footer/rail/grid overlays removed)
    wm_font = font(max(16, int(width * .018)), True)
    d.text((inner, int(height * .050)), "@MangeshDataAI", font=wm_font, fill=(226, 236, 248))

    spr_reserve = 0
    if clay_asset and archetype != "hero_alert_card":
        hdr_spr = _cached_clay_sprite(clay_asset, int(width * .165))
        if hdr_spr is not None:
            sx = width - inner - hdr_spr.width
            sy = int(height * .038) + bob_y
            img_rgba = img.convert("RGBA")
            img_rgba.alpha_composite(hdr_spr, (sx, sy))
            img = img_rgba.convert("RGB")
            d = ImageDraw.Draw(img)
            spr_reserve = hdr_spr.width + 16

    title_avail = max(120, width - 2 * inner - spr_reserve)
    title_font = font(max(24, int(width * .025)), True)
    for cand_sz in (max(24, int(width * .025)), max(20, int(width * .021)), max(17, int(width * .018))):
        tf = font(cand_sz, True)
        title_font = tf
        if d.textlength(title, font=tf) <= title_avail:
            break
    if not vd.get("_full_canvas_visual_rendered"):
        d.text((inner, int(height * .092)), _fit_pixels(d, title, title_font, title_avail, 48), font=title_font, fill=white)
        if subtitle:
            subtitle_font = font(max(15, int(width * .0165)))
            sub_col = _blend(muted, white, 0.72)
            d.text((inner, int(height * .146)), _fit_pixels(d, subtitle, subtitle_font, title_avail, 52), font=subtitle_font, fill=sub_col)

    if vd.get("brand_icon") and not vd.get("public_brand_icon_svg") and archetype != "hero_alert_card":
        brand_size = max(18, int(width * .028))
        brand_art = _raster_svg(str(vd["brand_icon"]), brand_size, brand_size, tint=None)
        if brand_art is not None:
            blab = str(vd.get("brand_label") or "").strip()[:14]
            bf = font(max(10, int(width * .0105)), True)
            lbl_w = (int(d.textlength(blab, font=bf)) + 10) if blab else 0
            pill_w = brand_size + 16 + lbl_w
            pill_h = brand_size + 10
            bx1 = width - inner
            bx0 = bx1 - pill_w
            by0_em = int(height * .176)
            img = _clay_card(img, (bx0, by0_em, bx1, by0_em + pill_h), (20, 30, 50), a1, _shade(a1, 0.48), radius=pill_h // 2, depth=4, shadow_blur=5)
            img = _paste_scaled(img, brand_art, bx0 + 8 + brand_size // 2, by0_em + pill_h // 2, target_w=brand_size, alpha=245)
            d = ImageDraw.Draw(img)
            if blab:
                d.text((bx0 + 12 + brand_size, by0_em + pill_h // 2), blab, anchor="lm", font=bf, fill=white)

    repo_asset = str(vd.get("public_hero_asset") or "").strip()
    repo_assets = [item for item in (vd.get("repository_visual_assets") or []) if isinstance(item, Mapping) and str(item.get("local_path") or "").strip()]
    if not repo_assets and repo_asset:
        repo_assets = [{"local_path": repo_asset, "path": str(vd.get("public_hero_asset_path") or ""), "asset_kind": str(vd.get("repository_asset_kind") or "hero"), "visual_role": "hero"}]
    repo_assets = repo_assets[:3]
    if vd.get("repository_visual_layer") and repo_assets:
        # A compact editorial collage keeps the native diagram visible while
        # showing one large topic asset, two supporting visuals, labels, and
        # animated relationship lines in the same scene.
        pad = max(7, int(width * .009))
        gap = max(7, int(width * .009))
        hero_w, hero_h = max(116, int(width * .225)), max(116, int(height * .135))
        support_w = max(84, int(width * .125))
        support_h = max(56, (hero_h - gap) // 2)
        card_w, card_h = pad * 2 + hero_w + gap + support_w, pad * 2 + hero_h
        card_x = width - inner - card_w
        card_y = int(height * .695 + math.sin(2 * math.pi * p) * height * .003)
        pulse_alpha = int(125 + 100 * (0.5 + 0.5 * math.sin(2 * math.pi * p)))
        img = _clay_card(img, (card_x - 4, card_y - 4, card_x + card_w + 4, card_y + card_h + 4), (10, 20, 38), a1, _shade(a1, .42), radius=16, depth=6, shadow_blur=7)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((card_x - 2, card_y - 2, card_x + card_w + 2, card_y + card_h + 2), radius=14, outline=(*a1, pulse_alpha), width=2)

        def asset_label(asset: Mapping[str, Any], fallback: str) -> str:
            raw = Path(str(asset.get("path") or asset.get("local_path") or fallback)).stem
            words = re.sub(r"[_-]+", " ", raw).strip()
            return (words[:21].rstrip() + "…") if len(words) > 22 else (words or fallback)

        def draw_asset_tile(asset: Mapping[str, Any], x: int, y: int, tile_w: int, tile_h: int, primary: bool) -> None:
            nonlocal img, d
            label_h = max(18, int(tile_h * (.19 if primary else .25)))
            tile = _clay_card(img, (x, y, x + tile_w, y + tile_h), (17, 29, 48), a1 if primary else _shade(a1, .58), _shade(a1, .32), radius=10, depth=3, shadow_blur=3)
            img = tile
            d = ImageDraw.Draw(img)
            local = str(asset.get("local_path") or "")
            kind = str(asset.get("asset_kind") or asset.get("kind") or "").lower()
            art = _repository_3d_preview(local, tile_w - 8, tile_h - label_h - 6, p, a1) if kind == "3d" else _repository_raster_asset(local, tile_w - 8, tile_h - label_h - 6, int(max(0.0, p) * 18))
            if art is not None:
                art.thumbnail((tile_w - 8, tile_h - label_h - 6), Image.Resampling.LANCZOS)
                rgba = img.convert("RGBA")
                rgba.alpha_composite(art, (x + (tile_w - art.width) // 2, y + 3 + (tile_h - label_h - art.height) // 2))
                img = rgba
                d = ImageDraw.Draw(img)
            d.rounded_rectangle((x + 3, y + tile_h - label_h, x + tile_w - 3, y + tile_h - 3), radius=5, fill=(8, 16, 30, 225))
            label_font = font(max(9, int(width * (.009 if primary else .008))))
            label = asset_label(asset, "PRIMARY VISUAL" if primary else "SUPPORT VISUAL")
            d.text((x + 7, y + tile_h - label_h // 2), _fit_pixels(d, label, label_font, tile_w - 14, 26), anchor="lm", font=label_font, fill=white)

        hero_x, hero_y = card_x + pad, card_y + pad
        support_x = hero_x + hero_w + gap
        # Draw relationship traces before tiles so the assets feel connected
        # without obscuring the imagery or its labels.
        d.line((hero_x + hero_w - 2, hero_y + hero_h // 2, support_x + 4, hero_y + hero_h // 2), fill=(*a2, 150), width=max(2, int(width * .002)))
        for index in range(min(2, max(0, len(repo_assets) - 1))):
            sy = hero_y + index * (support_h + gap)
            center_y = sy + support_h // 2
            d.line((hero_x + hero_w - 2, hero_y + hero_h // 2, support_x + 3, center_y), fill=(*a2, 130), width=max(2, int(width * .0018)))
        draw_asset_tile(repo_assets[0], hero_x, hero_y, hero_w, hero_h, True)
        for index, asset in enumerate(repo_assets[1:3]):
            draw_asset_tile(asset, support_x, hero_y + index * (support_h + gap), support_w, support_h, False)

        # A bright travelling dot makes the relation motion visible at a glance.
        d = ImageDraw.Draw(img)
        phase = (p * 2.0) % 1.0
        dot_x = int(hero_x + hero_w + phase * max(1, support_w * .3))
        dot_y = int(hero_y + hero_h * .5)
        radius = max(3, int(width * .004))
        d.ellipse((dot_x - radius, dot_y - radius, dot_x + radius, dot_y + radius), fill=(*a2, 245))
        public_icon_path = _scene_public_icon_path(vd, str(vd.get("topic") or title), scene_idx - 1)
        public_icon = _raster_svg(public_icon_path, max(16, int(width * .035)), max(16, int(width * .035)), tint="#F1F5F9") if public_icon_path else None
        if public_icon is not None:
            icon_size = max(16, int(width * .035))
            icon_x, icon_y = card_x + card_w - icon_size // 2, card_y + card_h - icon_size // 2
            img = _clay_card(img, (icon_x - icon_size // 2 - 3, icon_y - icon_size // 2 - 3, icon_x + icon_size // 2 + 3, icon_y + icon_size // 2 + 3), (18, 30, 52), a1, _shade(a1, .48), radius=icon_size // 2, depth=2, shadow_blur=3)
            img = _paste_scaled(img, public_icon, icon_x, icon_y, target_w=icon_size)

    return img.convert("RGB")


def _safe_save_frame(img: Image.Image, target: Path, ext: str) -> bool:
    """Persist one frame, returning False instead of raising on a write/encode error."""
    try:
        if ext == "jpg":
            img.convert("RGB").save(target, quality=92)
        else:
            img.convert("RGB").save(target, compress_level=1)
        return True
    except Exception:
        return False


def _fallback_frame(width: int, height: int, scene_idx: int, total_scenes: int, note: str = "") -> Image.Image:
    """Neutral, clean fallback frame with left-side @MangeshDataAI watermark."""
    img = Image.new("RGB", (width, height), (9, 16, 30))
    d = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(1, height - 1)
        d.line((0, y, width, y), fill=(10 + int(12 * t), 22 + int(18 * t), 42 + int(26 * t)))
    d.text((int(width * .08), int(height * .050)), "@MangeshDataAI", font=_font(max(16, int(width * .018)), True), fill=(226, 236, 248))
    d.text((int(width * .08), int(height * .105)), "NanoPro", font=_font(max(24, int(width * .03)), True), fill=(226, 240, 255))
    d.text((int(width * .08), int(height * .16)), _fit(note or "Rendering fallback frame", 40), font=_font(max(15, int(width * .019))), fill=(150, 182, 214))
    return img


def _scene_frame_count(duration: float, fps: int) -> int:
    return max(2, int(round(max(0.05, float(duration or 1.0)) * max(1, int(fps)))))


def _word_node_sync(scene: Dict[str, Any], scene_words: Optional[List[Dict[str, Any]]], elapsed: float, duration: float) -> Dict[str, Any]:
    """Resolve a spoken technical term to a short-lived visual pulse target."""
    terms = ("oom", "partition", "index", "retry", "reconcile", "dlq", "watermark", "cache")
    if not scene_words:
        return {}
    scene_start = float(scene.get("start_time") or 0.0)
    now = scene_start + max(0.0, min(float(duration), float(elapsed)))
    active = None
    for word in scene_words:
        start = float(word.get("start", scene_start) or scene_start)
        end = float(word.get("end", start + .22) or start + .22)
        if start - .035 <= now <= end + .12:
            clean = "".join(ch for ch in str(word.get("word") or word.get("text") or "").lower() if ch.isalnum())
            if clean in terms or any(term in clean for term in terms):
                active = (clean, start, end)
                break
    if not active:
        return {}
    term, start, end = active
    beats = scene.get("beats") if isinstance(scene.get("beats"), list) else []
    target = ""
    for beat in beats:
        if not isinstance(beat, dict):
            continue
        text = " ".join(str(beat.get(k) or "") for k in ("focus_id", "trigger_text", "callout_text", "visual_hint")).lower()
        if term in text:
            target = str(beat.get("focus_id") or "")
            break
    if not target and beats:
        index = max(0, min(len(beats) - 1, int(scene.get("_voice_beat_index", 0))))
        target = str(beats[index].get("focus_id") or "")
    local = max(0.0, min(1.0, (now - start) / max(.08, end - start)))
    pulse = math.sin(math.pi * local)
    return {"term": term.upper(), "target": target, "intensity": round(.45 + .55 * pulse, 4)}


def _word_motion_cue(scene: Dict[str, Any], scene_words: Optional[List[Dict[str, Any]]], elapsed: float, duration: float) -> Dict[str, Any]:
    """Resolve the currently spoken word to a deterministic semantic motion cue."""
    if not scene_words:
        return {}
    start_time = float(scene.get("start_time") or 0.0)
    now = start_time + max(0.0, min(float(duration), float(elapsed)))
    active = None
    for word in scene_words:
        word_start = float(word.get("start", start_time) or start_time)
        word_end = float(word.get("end", word_start + .18) or word_start + .18)
        if word_start - .035 <= now <= word_end + .09:
            raw = str(word.get("word") or word.get("text") or "").strip()
            clean = "".join(ch for ch in raw.lower() if ch.isalnum())
            if clean:
                active = (raw, clean, word_start, word_end)
                break
    if not active:
        return {}
    raw, clean, word_start, word_end = active
    groups = {
        "forward": {"send", "publish", "produce", "push", "write", "emit", "ingest", "flow", "forward"},
        "reverse": {"consume", "consumer", "read", "pull", "fetch", "process", "receive", "output"},
        "split": {"partition", "partitions", "分区", "split", "route", "topic", "topics"},
        "warning": {"lag", "error", "fail", "retry", "drop", "loss", "slow", "backpressure", "alert"},
        "connect": {"connect", "link", "join", "sync", "replicate", "cluster", "broker"},
    }
    action = "focus"
    for candidate, terms in groups.items():
        if clean in terms or any(term in clean for term in terms if len(term) > 3):
            action = candidate
            break
    local = max(0.0, min(1.0, (now - word_start) / max(.08, word_end - word_start)))
    pulse = math.sin(math.pi * local)
    return {"word": raw[:24], "action": action, "pulse": round(pulse, 4), "intensity": round(.35 + .65 * pulse, 4)}


def _voice_beat_index(scene: Dict[str, Any], scene_words: Optional[List[Dict[str, Any]]], elapsed: float, duration: float) -> int:
    """Select a 2–5 step visual beat using aligned phrase bounds when available."""
    beats = scene.get("beats") if isinstance(scene.get("beats"), list) else []
    count = max(2,min(5,len(beats))) if beats else 4
    t=max(0.0,min(max(.05,duration),float(elapsed)))
    if beats and all(isinstance(b,dict) and "start_sec" in b for b in beats):
        idx=0
        for i,beat in enumerate(beats):
            if t >= float(beat.get("start_sec",0.0)):
                idx=i
        return min(count-1,idx)
    if not scene_words:
        return min(count-1,int(max(0.0,min(.999,t/max(.05,duration)))*count))
    triggers=(scene.get("choreography") or {}).get("triggers",[])
    start=float(scene.get("start_time") or 0.0)
    matched=[]; cursor=0
    for trigger in triggers[:count-1]:
        keyword="".join(c for c in str(trigger.get("keyword","")).lower() if c.isalnum() or "\u0900"<=c<="\u097f")
        if not keyword: continue
        for i in range(cursor,len(scene_words)):
            word="".join(c for c in str(scene_words[i].get("word","")).lower() if c.isalnum() or "\u0900"<=c<="\u097f")
            if keyword in word or word in keyword:
                matched.append(max(0.0,float(scene_words[i].get("start",start))-start)); cursor=i+1; break
    if len(matched) >= 2:
        return min(count-1,sum(t>=x for x in matched[1:]))
    spoken=sum(float(w.get("start",start))<=start+t for w in scene_words)
    return min(count-1,int((spoken/max(1,len(scene_words)))*count))


def _ease_camera(value: float, name: str = "ease_in_out") -> float:
    """Use a small, deterministic easing vocabulary for camera paths."""
    p = max(0.0, min(1.0, float(value)))
    key = str(name or "ease_in_out").lower().replace("-", "_")
    if key in {"linear", "none"}:
        return p
    if key in {"ease_in", "in"}:
        return p * p
    if key in {"ease_out", "out"}:
        return 1.0 - (1.0 - p) * (1.0 - p)
    # cubic smoothstep: zero velocity at both ends, without a robotic snap
    return p * p * (3.0 - 2.0 * p)


def _camera_focus_crop(img: Image.Image, scene: Dict[str, Any], progress: float) -> Image.Image:
    """Apply the active beat's pan/zoom only to the visual stage.

    Header and caption bands are never cropped. Beat camera values are treated as
    a path: the current beat eases toward the next beat, then clamps the crop to
    the stage bounds so important content cannot escape the safe frame.
    """
    width, height = img.size
    y0, y1 = int(height * .19), int(height * .79)  # header and captions remain untouched
    active_beats = scene.get("beats") if isinstance(scene.get("beats"), list) else []
    active_index = max(0,min(len(active_beats)-1,int(scene.get("_voice_beat_index",0)))) if active_beats else -1
    active = active_beats[active_index] if active_index >= 0 and isinstance(active_beats[active_index], dict) else {}
    next_beat = active_beats[active_index + 1] if active_index >= 0 and active_index + 1 < len(active_beats) and isinstance(active_beats[active_index + 1], dict) else active
    beat_target = active.get("camera_target") if isinstance(active.get("camera_target"), dict) else {}
    next_target = next_beat.get("camera_target") if isinstance(next_beat.get("camera_target"), dict) else beat_target
    beat_start = float(active.get("start_sec", 0.0) or 0.0)
    beat_end = max(beat_start + .01, float(active.get("end_sec", 1.0) or 1.0))
    local = _ease_camera((float(progress) * max(.05, float(scene.get("duration") or 1.0)) - beat_start) / (beat_end - beat_start), str((active.get("camera") or {}).get("easing", "ease_in_out")))
    target = {"x": float(beat_target.get("x", .5)) + (float(next_target.get("x", beat_target.get("x", .5))) - float(beat_target.get("x", .5))) * local,
              "y": float(beat_target.get("y", .48)) + (float(next_target.get("y", beat_target.get("y", .48))) - float(beat_target.get("y", .48))) * local}
    focus = scene.get("_resolved_focus") or target or scene.get("focus_coordinates") or (scene.get("visual_data") or {}).get("focus_coordinates") or {}
    fx = max(0.0, min(1.0, float(focus.get("x", .5))))
    fy = max(0.0, min(1.0, float(focus.get("y", .5))))
    p = 0.5 if scene.get("_beat_hold") else max(0.0, min(1.0, float(progress)))
    ease = _ease_camera(p, "ease_in_out")
    start = max(1.0, float(scene.get("zoom_start", 1.0) or 1.0))
    end = max(1.0, float(scene.get("zoom_end", 1.08) or 1.08))
    camera = active.get("camera") if isinstance(active.get("camera"), dict) else {}
    next_camera = next_beat.get("camera") if isinstance(next_beat.get("camera"), dict) else camera
    beat_zoom = float(camera.get("zoom", 1.0)) + (float(next_camera.get("zoom", camera.get("zoom", 1.0))) - float(camera.get("zoom", 1.0))) * local
    pan_x = float(camera.get("pan_x", 0.0)) + (float(next_camera.get("pan_x", camera.get("pan_x", 0.0))) - float(camera.get("pan_x", 0.0))) * local
    pan_y = float(camera.get("pan_y", 0.0)) + (float(next_camera.get("pan_y", camera.get("pan_y", 0.0))) - float(camera.get("pan_y", 0.0))) * local
    zoom = max(1.0, min(1.045, 1.0 + 0.042 * ease + (beat_zoom - 1.0) * 0.12))
    crop_w = max(2, int(width / zoom))
    stage_h = y1 - y0
    crop_h = max(2, int(stage_h / zoom))
    cx = width * .5 + (fx - .5) * width * .12 * ease
    cy = (y0 + y1) * .5 + (fy - .5) * stage_h * .12 * ease
    left = max(0, min(width - crop_w, int(cx - crop_w / 2)))
    top = max(y0, min(y1 - crop_h, int(cy - crop_h / 2)))
    crop = img.crop((left, top, left + crop_w, top + crop_h)).resize((width, stage_h), Image.Resampling.BICUBIC)
    result = img.copy()
    result.paste(crop, (0, y0))
    return result


def _write_frames(out_dir: Path, ext: str, frames: List[Path], count: int, base: Image.Image) -> List[Path]:
    """Write ``count`` fallback frames unless the directory already has usable frames."""
    if not frames:
        for frame_no in range(count):
            target = out_dir / f"frame_{frame_no:05d}.{ext}"
            if not _safe_save_frame(base, target, ext):
                target.unlink(missing_ok=True)
                continue
            frames.append(target)
    return frames


def render_fallback_scene_frames(
    scene_idx: int,
    total_scenes: int,
    duration: float = 2.0,
    fps: int = 30,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    note: str = "",
) -> List[Path]:
    """Emit neutral placeholder frames for a scene whose real render failed.

    Keeps the concat timeline and audio sync intact (frame count tracks ``duration``)
    and upholds the 9:16 contract without any topic-specific content.
    """
    spec = FORMAT_SPECS.get("9:16", FORMAT_SPECS["9:16"])
    scale = max(0.5, float(res_scale or 1.0))
    width = int(round(spec["width"] * scale))
    height = int(round(spec["height"] * scale))
    ext = "png" if str(frame_ext).lower() == "png" else "jpg"
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        old.unlink(missing_ok=True)
    base = _fallback_frame(width, height, scene_idx, total_scenes, note or "scene fallback")
    return _write_frames(out_dir, ext, [], _scene_frame_count(duration, fps), base)


def _render_topic_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    fps: int,
    res_scale: float,
    frame_ext: str,
    scene_words: Optional[List[Dict[str, Any]]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> List[Path]:
    """Render one topic-driven 9:16 scene to a fresh frame directory."""
    spec = FORMAT_SPECS.get("9:16", FORMAT_SPECS["9:16"])
    scale = max(0.5, float(res_scale or 1.0))
    width = int(round(spec["width"] * scale))
    height = int(round(spec["height"] * scale))
    duration = max(0.05, float(scene.get("audio_duration_sec") or scene.get("duration") or 1.0))
    count = _scene_frame_count(duration, fps)
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        old.unlink(missing_ok=True)
    ext = "png" if str(frame_ext).lower() == "png" else "jpg"
    frames: List[Path] = []
    prev_target: Optional[Path] = None
    prev_beat: int = -1
    stride = 2 if (fps >= 48 and count > 36) else 1
    for frame_no in range(count):
        target = out_dir / f"frame_{frame_no:05d}.{ext}"
        try:
            progress = frame_no / max(1, count - 1)
            beat_index = _voice_beat_index(scene, scene_words, progress * duration, duration)
            has_cut_fx = scene_idx > 1 and bool((scene.get("visual_data") or {}).get("transition")) and (progress * duration) <= 0.26
            # Frames inside one voice beat differ only by camera micro-zoom (<4.5%),
            # so reuse the previous encoded frame when the beat and hold state match.
            # This is the main wall-clock saver: a 43s reel drops from ~1300 full
            # canvas renders to roughly one render per beat.
            beat_list = scene.get("beats") if isinstance(scene.get("beats"), list) else []
            in_hold = False
            if beat_list and beat_index < len(beat_list):
                current_beat = beat_list[beat_index]
                in_hold = progress * duration >= float(current_beat.get("end_sec", duration)) - float(current_beat.get("hold_sec", 0.0))
            if (
                not has_cut_fx and frame_no < count - 1 and prev_target is not None
                and beat_index == prev_beat and not in_hold
            ):
                try:
                    import os
                    os.link(prev_target, target)
                    frames.append(target)
                    continue
                except OSError:
                    try:
                        import shutil
                        shutil.copyfile(prev_target, target)
                        frames.append(target)
                        continue
                    except OSError:
                        pass
            scene_for_frame = dict(scene)
            scene_for_frame["_scene_words"] = scene_words or []
            scene_for_frame["_elapsed_sec"] = progress * duration
            scene_for_frame["_voice_beat_index"] = beat_index
            if beat_list and beat_index < len(beat_list):
                current_beat = beat_list[beat_index]
                scene_for_frame["_beat_hold"] = progress * duration >= float(current_beat.get("end_sec", duration)) - float(current_beat.get("hold_sec", 0.0))
            img = _topic_canvas(scene_for_frame, progress, scene_idx, total_scenes, width, height)
            prev_beat = beat_index
        except Exception:
            img = _fallback_frame(width, height, scene_idx, total_scenes, "canvas recovery")
        if not _safe_save_frame(img, target, ext):
            if not _safe_save_frame(_fallback_frame(width, height, scene_idx, total_scenes, "frame recovery"), target, ext):
                target.unlink(missing_ok=True)
                continue
        prev_target = target
        frames.append(target)
        if progress_callback and ((frame_no + 1) % max(1, int(fps) // 2) == 0 or frame_no + 1 == count):
            progress_callback(frame_no + 1, count)
    if not frames:
        frames = _write_frames(
            out_dir, ext, frames, count,
            _fallback_frame(width, height, scene_idx, total_scenes, "scene recovery"),
        )
    return frames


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


def _banking_vector_canvas(scene: Dict[str, Any], progress: float, scene_idx: int, total_scenes: int, width: int, height: int) -> Image.Image:
    """Draw the banking ETL scene from independent animated primitives.

    The supplied reference is used only as a style constraint; no reference pixels
    are pasted into this canvas. Pipes, databases, cards, nodes, checks, bars and
    stage lights are separate shapes with their own animation phase.
    """
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    profile = str(data.get("motion_profile") or "etl_extract")
    labels = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (data.get("blocks") or [])]
    labels = [x for x in labels if x][:4] or ["Source", "Stage", "Transform", "Target"]
    p = float(progress)
    phase = (p + scene_idx * 0.083) % 1.0
    cyan = (40, 190, 220)
    violet = (132, 92, 226)
    mint = (42, 184, 144)
    amber = (234, 157, 48)
    ink = (28, 53, 79)
    bg = Image.new("RGB", (width, height), (239, 246, 250))
    d = ImageDraw.Draw(bg)
    for y in range(height):
        t = y / max(1, height - 1)
        d.line((0, y, width, y), fill=(239 - int(16 * t), 247 - int(12 * t), 251 - int(7 * t)))

    def shadow_box(box, radius=24):
        shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        x1, y1, x2, y2 = box
        sd.rounded_rectangle((x1 + 10, y1 + 14, x2 + 10, y2 + 14), radius=radius, fill=(63, 94, 120, 35))
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))
        bg.paste(shadow, (0, 0), shadow)

    def glow(x, y, r, color):
        gl = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.ellipse((x - r * 4, y - r * 4, x + r * 4, y + r * 4), fill=(*color, 75))
        gl = gl.filter(ImageFilter.GaussianBlur(max(6, r * 2)))
        bg.paste(gl, (0, 0), gl)
        ImageDraw.Draw(bg).ellipse((x-r, y-r, x+r, y+r), fill=color)

    def database(cx, cy, w, h, color, label, lift):
        cx += int(8 * math.sin(2 * math.pi * (phase + lift)))
        cy += int(7 * math.sin(2 * math.pi * (phase * .7 + lift)))
        x1, x2 = cx - w // 2, cx + w // 2
        y1, y2 = cy - h // 2, cy + h // 2
        shadow_box((x1, y1, x2, y2), 18)
        d.rounded_rectangle((x1, y1 + 18, x2, y2 - 18), radius=14, fill=(255, 255, 255), outline=(*color, 205), width=4)
        d.ellipse((x1, y1, x2, y1 + 36), fill=(255, 255, 255), outline=(*color, 220), width=4)
        d.arc((x1, y2 - 36, x2, y2), 0, 180, fill=(*color, 200), width=3)
        d.text((cx, cy + 3), _fit(label, 15), anchor="mm", font=_font(max(14, int(width*.015)), bold=True), fill=ink)

    def card(cx, cy, w, h, color, label, lift):
        dy = int(10 * math.sin(2 * math.pi * (phase + lift)))
        cx += int(7 * math.cos(2 * math.pi * (phase * .8 + lift)))
        box = (cx-w//2, cy-h//2+dy, cx+w//2, cy+h//2+dy)
        shadow_box(box, 18)
        d.rounded_rectangle(box, radius=18, fill=(255,255,255), outline=(*color, 220), width=4)
        d.rounded_rectangle((box[0]+12, box[1]+12, box[2]-12, box[1]+30), radius=7, fill=(*color, 55))
        d.text((cx, cy+dy), _fit(label, 16), anchor="mm", font=_font(max(14, int(width*.014)), bold=True), fill=ink)
        d.line((box[0]+18, box[3]-22, box[2]-18, box[3]-22), fill=(*color, 150), width=3)

    def pipe(points, color, dash_phase):
        d.line(points, fill=(*color, 105), width=max(8, int(width*.012)), joint="curve")
        d.line(points, fill=(*color, 210), width=max(3, int(width*.004)), joint="curve")
        # independent packets travel along each segment
        for j in range(3):
            t = (phase * (1.15 + .08*j) + dash_phase + j*.29) % 1.0
            seg = min(len(points)-2, int(t*(len(points)-1)))
            local = t*(len(points)-1)-seg
            x = int(points[seg][0] + (points[seg+1][0]-points[seg][0])*local)
            y = int(points[seg][1] + (points[seg+1][1]-points[seg][1])*local)
            glow(x, y, max(7, int(width*.009)), color)

    d.rounded_rectangle((int(width*.07), int(height*.055), int(width*.93), int(height*.945)), radius=30, outline=(116, 166, 190), width=3)
    d.text((int(width*.11), int(height*.085)), "REFERENCE-STYLE BANKING ETL · LIVE COMPONENTS", font=_font(max(16,int(width*.017)), bold=True), fill=(39, 143, 164))
    d.text((int(width*.11), int(height*.125)), _fit(str(data.get("title") or "Banking data flow"), 34), font=_font(max(25,int(width*.031)), bold=True), fill=ink)
    d.text((int(width*.11), int(height*.17)), _fit(str(data.get("subtitle") or "Independent components · animated records · controlled flow"), 52), font=_font(max(16,int(width*.019)),), fill=(83, 119, 148))

    y = int(height*.38)
    xs = [int(width*v) for v in (.19, .40, .61, .81)]
    colors = [cyan, violet, mint, amber]
    for i in range(3):
        pipe([(xs[i]+int(width*.06), y), (xs[i]+int(width*.09), y), (xs[i+1]-int(width*.09), y), (xs[i+1]-int(width*.06), y)], colors[i], i*.17)
    for i, x in enumerate(xs):
        if i % 2 == 0:
            database(x, y, int(width*.14), int(height*.12), colors[i], labels[i], i*.21)
        else:
            card(x, y, int(width*.16), int(height*.11), colors[i], labels[i], i*.17)
        glow(x, y, max(6, int(width*.008)), colors[i])

    # Actual records/cards move on a separate lower route, not with the camera.
    route_y = int(height*.57)
    d.line((int(width*.15), route_y, int(width*.85), route_y), fill=(96, 151, 176, 115), width=max(5,int(width*.006)))
    for i in range(5):
        t = (phase*1.2 + i*.2) % 1.0
        rx = int(width*(.16 + .68*t))
        ry = route_y + int(16*math.sin(2*math.pi*(phase+i*.13)))
        packet_color = cyan if i % 2 == 0 else violet
        d.rounded_rectangle((rx-32, ry-20, rx+32, ry+20), radius=8, fill=(255,255,255), outline=(*packet_color, 220), width=3)
        d.line((rx-18,ry-5,rx+18,ry-5), fill=(*mint,210), width=3)
        d.line((rx-12,ry+6,rx+12,ry+6), fill=(*amber,190), width=3)

    # Per-scene mechanics are actual shapes with independent timing.
    if profile in {"etl_validate","bank_reconcile","batch_rows","batch_amounts","key_check","key_notnull","key_unique"}:
        cx, cy = int(width*.72), int(height*.68)
        r = int(width*(.035 + .012*(.5+.5*math.sin(2*math.pi*phase))))
        d.ellipse((cx-r,cy-r,cx+r,cy+r), outline=(*mint,230), width=6)
        d.line((cx-r//2,cy,cx-4,cy+r//2), fill=(*mint,245), width=6)
        d.line((cx-4,cy+r//2,cx+r//2,cy-r//2), fill=(*mint,245), width=6)
    elif profile in {"batch_retry","etl_watermark","etl_cdc"}:
        cx, cy = int(width*.27), int(height*.69)
        rr = int(width*.043)
        d.arc((cx-rr,cy-rr,cx+rr,cy+rr), 25, 335, fill=(*amber,235), width=7)
        d.polygon([(cx+rr-8,cy-rr+12),(cx+rr+14,cy-rr+5),(cx+rr+4,cy-rr+27)], fill=(*amber,235))
    else:
        for i in range(5):
            bar_h = int(height*(.035 + .04*(.5+.5*math.sin(2*math.pi*(phase+i*.18)))))
            bx = int(width*(.32+i*.07)); by = int(height*.70)
            d.rounded_rectangle((bx,by-bar_h,bx+24,by), radius=6, fill=(*amber,205), outline=(*ink,100), width=2)

    # Stage lights and scene progress animate independently from every other part.
    for i, color in enumerate((cyan, mint, violet)):
        lx = int(width*(.35+i*.15)); ly = int(height*.80)
        active = (phase*1.4 + i*.28) % 1.0 < .45
        d.rounded_rectangle((lx-32,ly-18,lx+32,ly+18), radius=10, fill=(*color,180 if active else 50), outline=(*color,220), width=3)
        if active: glow(lx,ly,7,color)
    d.text((int(width*.11), int(height*.895)), f"Scene {scene_idx}/{total_scenes} · vector components animate independently · {profile}", font=_font(max(14,int(width*.015))), fill=(65, 114, 141))
    return bg


def _banking_3d_canvas(scene: Dict[str, Any], progress: float, scene_idx: int, total_scenes: int, width: int, height: int) -> Image.Image:
    """Procedural 3D-style ETL stage: independent objects, depth layers and pipes."""
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    profile = str(data.get("motion_profile") or "etl_extract")
    labels = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (data.get("blocks") or [])]
    labels = [x for x in labels if x][:4] or ["Source", "Stage", "Transform", "Target"]
    p = float(progress)
    phase = (p + scene_idx * .091) % 1.0
    cyan, violet, mint, amber = (35, 195, 231), (128, 82, 226), (55, 194, 157), (239, 158, 48)
    navy, ink, white = (19, 39, 70), (37, 61, 91), (249, 253, 255)
    bg = Image.new("RGB", (width, height), (239, 247, 252))
    d = ImageDraw.Draw(bg)
    for yy in range(height):
        t = yy / max(1, height-1)
        d.line((0, yy, width, yy), fill=(244-int(22*t), 249-int(18*t), 253-int(9*t)))

    def glow(x, y, r, color):
        layer = Image.new("RGBA", (width, height), (0,0,0,0)); ld = ImageDraw.Draw(layer)
        ld.ellipse((x-r*5, y-r*5, x+r*5, y+r*5), fill=(*color, 72))
        layer = layer.filter(ImageFilter.GaussianBlur(max(8, r*2)))
        bg.paste(layer, (0,0), layer); ImageDraw.Draw(bg).ellipse((x-r,y-r,x+r,y+r), fill=color)

    def platform(x, y, w, h, accent, lift=0):
        dy = int(7 * math.sin(2*math.pi*(phase+lift)))
        x1, x2 = int(x-w/2), int(x+w/2); y1, y2 = int(y-h/2+dy), int(y+h/2+dy)
        # cast shadow and three dimensional base
        d.rounded_rectangle((x1+12,y1+18,x2+15,y2+24), radius=18, fill=(63,93,126))
        d.polygon([(x1,y2),(x2,y2),(x2+10,y2+18),(x1+10,y2+18)], fill=tuple(max(0,c-35) for c in accent))
        d.polygon([(x2,y1+18),(x2+10,y1+35),(x2+10,y2+18),(x2,y2)], fill=tuple(max(0,c-55) for c in accent))
        d.rounded_rectangle((x1,y1,x2,y2), radius=18, fill=white, outline=accent, width=4)
        d.line((x1+12,y1+12,x2-12,y1+12), fill=(*accent,130), width=3)
        return y1, y2

    def pipe(points, color, speed=1.0):
        # translucent tube, dark rim and specular highlight
        d.line(points, fill=(*color,65), width=max(22,int(width*.022)), joint="curve")
        d.line(points, fill=(*color,180), width=max(12,int(width*.012)), joint="curve")
        d.line([(x,y-3) for x,y in points], fill=(225,255,255), width=max(2,int(width*.003)), joint="curve")
        for j in range(3):
            t=(phase*speed + j*.31) % 1.0; seg=min(len(points)-2,int(t*(len(points)-1))); local=t*(len(points)-1)-seg
            x=int(points[seg][0]+(points[seg+1][0]-points[seg][0])*local); y=int(points[seg][1]+(points[seg+1][1]-points[seg][1])*local)
            glow(x,y,max(8,int(width*.009)),color)

    def db(x, y, s, color, label, lift):
        y += int(8*math.sin(2*math.pi*(phase+lift))); w=int(width*.12*s); h=int(height*.095*s)
        platform(x,y+int(h*.22),w*1.15,h*.30,color,lift)
        x1,x2=int(x-w/2),int(x+w/2); y1,y2=int(y-h/2),int(y+h/2)
        d.rounded_rectangle((x1,y1+16,x2,y2-16),radius=12,fill=(217,238,250),outline=color,width=4)
        d.ellipse((x1,y1,x2,y1+32),fill=(235,250,255),outline=color,width=4)
        d.ellipse((x1+8,y1+25,x2-8,y1+48),fill=(*color,70),outline=(*color,160),width=2)
        d.text((x,y+4),_fit(label,13),anchor="mm",font=_font(max(13,int(width*.013)),bold=True),fill=ink)

    def module(x,y,s,color,label,lift):
        y += int(9*math.sin(2*math.pi*(phase*.8+lift))); w=int(width*.11*s); h=int(height*.09*s)
        platform(x,y+int(h*.25),w*1.2,h*.30,color,lift)
        x1,x2=int(x-w/2),int(x+w/2); y1,y2=int(y-h/2),int(y+h/2)
        d.rounded_rectangle((x1,y1,x2,y2),radius=14,fill=white,outline=color,width=4)
        d.rounded_rectangle((x1+12,y1+12,x2-12,y1+38),radius=7,fill=(*color,200))
        for k in range(3): d.line((x1+18,y1+55+k*18,x2-18,y1+55+k*18),fill=(*color,145),width=4)
        d.text((x,y2-19),_fit(label,12),anchor="mm",font=_font(max(12,int(width*.012)),bold=True),fill=ink)

    # studio frame and soft floor grid
    d.rounded_rectangle((int(width*.055),int(height*.045),int(width*.945),int(height*.95)),radius=34,outline=(126,178,199),width=3)
    for gx in range(int(width*.08),int(width*.94),int(width*.11)):
        d.line((gx,int(height*.73),int(width*.5+(gx-width*.5)*.6),int(height*.91)),fill=(194,220,232),width=2)
    d.text((int(width*.095),int(height*.075)),"BANKING ETL · 3D COMPONENT PIPELINE",font=_font(max(16,int(width*.017)),bold=True),fill=(33,142,165))
    d.text((int(width*.095),int(height*.115)),_fit(str(data.get("title") or "Banking data flow"),32),font=_font(max(24,int(width*.03)),bold=True),fill=ink)
    d.text((int(width*.095),int(height*.16)),_fit(str(data.get("subtitle") or "Independent objects · live records · controlled flow"),52),font=_font(max(15,int(width*.018))),fill=(80,116,145))

    # back layer: source, staging and reporting platforms
    db(int(width*.20),int(height*.31),.95,cyan,labels[0],.11)
    db(int(width*.80),int(height*.29),.88,violet,labels[3],.32)
    module(int(width*.35),int(height*.30),.72,violet,labels[1],.23)
    module(int(width*.66),int(height*.30),.72,mint,labels[2],.41)

    # central processor is a substantial independent object
    cx, cy = int(width*.51), int(height*.43 + 10*math.sin(2*math.pi*(phase*.55)))
    pw, ph = int(width*.25), int(height*.18)
    d.rounded_rectangle((cx-pw//2+16,cy-ph//2+20,cx+pw//2+20,cy+ph//2+26),radius=28,fill=(64,84,120))
    d.polygon([(cx+pw//2,cy-ph//2+22),(cx+pw//2+20,cy-ph//2+42),(cx+pw//2+20,cy+ph//2+26),(cx+pw//2,cy+ph//2)],fill=(31,52,90))
    d.rounded_rectangle((cx-pw//2,cy-ph//2,cx+pw//2,cy+ph//2),radius=28,fill=(24,48,85),outline=(88,128,183),width=5)
    d.rounded_rectangle((cx-pw//2+22,cy-ph//2+22,cx+pw//2-22,cy+ph//2-24),radius=14,fill=(10,28,54),outline=(77,192,221),width=3)
    # processor screen icons animate on independent phases
    d.ellipse((cx-38,cy-30,cx-18,cy-10),outline=cyan,width=4); d.line((cx-28,cy-10,cx-28,cy+12),fill=cyan,width=4)
    d.line((cx-52,cy+35,cx-15,cy+35),fill=mint,width=5); d.line((cx-52,cy+49,cx-5,cy+49),fill=violet,width=5)
    d.ellipse((cx+15,cy-18,cx+55,cy+22),outline=mint,width=4); d.line((cx+21,cy+3,cx+32,cy+14),fill=mint,width=4); d.line((cx+32,cy+14,cx+50,cy-8),fill=mint,width=4)
    for k in range(5):
        indicator_color = cyan if k % 2 == 0 else mint
        d.rounded_rectangle((cx-55+k*27,cy+ph//2-17,cx-42+k*27,cy+ph//2-7),radius=3,fill=(*indicator_color,220))
    glow(cx,cy,max(8,int(width*.012)),cyan)

    # curved transparent routes connect actual modules to the processor
    pipe([(int(width*.26),int(height*.34)),(int(width*.34),int(height*.37)),(cx-int(width*.13),cy-int(height*.02))],cyan,1.05)
    pipe([(int(width*.39),int(height*.35)),(int(width*.45),int(height*.39)),(cx-int(width*.12),cy+int(height*.02))],violet,1.2)
    pipe([(cx+int(width*.13),cy-int(height*.01)),(int(width*.62),int(height*.37)),(int(width*.73),int(height*.32))],mint,.9)
    pipe([(cx+int(width*.12),cy+int(height*.03)),(int(width*.65),int(height*.43)),(int(width*.77),int(height*.36))],violet,1.15)

    # foreground conveyor with independently moving record blocks
    fy=int(height*.68); d.line((int(width*.12),fy,int(width*.88),fy+int(height*.04)),fill=(82,123,166),width=max(12,int(width*.012)))
    d.line((int(width*.12),fy-16,int(width*.88),fy+int(height*.04)-16),fill=(236,250,255),width=max(5,int(width*.005)))
    for i in range(5):
        t=(phase*1.1+i*.21)%1.0; rx=int(width*(.14+.72*t)); ry=fy+int((rx-width*.12)*.055)
        col=(amber,violet,cyan,mint,amber)[i]
        d.rounded_rectangle((rx-45,ry-24,rx+45,ry+24),radius=12,fill=(*col,220),outline=white,width=3)
        d.rounded_rectangle((rx-25,ry-16,rx+25,ry+2),radius=5,fill=(255,255,255),outline=(*col,200),width=2)
        d.line((rx-24,ry+11,rx+28,ry+11),fill=navy,width=4)
        glow(rx,ry,7,col)

    # scene mechanic in a separate lower-right station
    sx, sy=int(width*.72),int(height*.77)
    if profile in {"etl_validate","bank_reconcile","batch_rows","batch_amounts","key_check","key_notnull","key_unique"}:
        d.rounded_rectangle((sx-86,sy-48,sx+86,sy+48),radius=16,fill=(234,251,247),outline=mint,width=4)
        d.ellipse((sx-24,sy-22,sx+24,sy+26),outline=mint,width=6); d.line((sx-12,sy+1,sx-2,sy+13),fill=mint,width=6); d.line((sx-2,sy+13,sx+17,sy-13),fill=mint,width=6)
    elif profile in {"etl_cdc","etl_watermark","batch_retry"}:
        d.rounded_rectangle((sx-86,sy-48,sx+86,sy+48),radius=16,fill=(255,248,231),outline=amber,width=4)
        d.arc((sx-30,sy-29,sx+30,sy+31),25,335,fill=amber,width=7)
    else:
        for k in range(5):
            bh=int(height*(.025+.035*(.5+.5*math.sin(2*math.pi*(phase+k*.2))))); bx=sx-70+k*30
            d.rounded_rectangle((bx,sy-bh,bx+18,sy),radius=5,fill=amber,outline=white,width=2)
    d.text((int(width*.095),int(height*.895)),f"Scene {scene_idx}/{total_scenes} · depth layers + independent objects · {profile}",font=_font(max(14,int(width*.015))),fill=(65,114,141))
    return bg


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

    out = Image.alpha_composite(img.convert("RGBA"), layer)
    return out if img.mode == "RGBA" else out.convert("RGB")


def _render_banking_three_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    format_ratio: str,
    fps: int,
    res_scale: float,
    frame_ext: str,
    scene_words: Optional[List[Dict[str, Any]]],
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> Optional[List[Path]]:
    """Render banking scenes as actual animated Three.js/WebGL frames.

    This is intentionally scoped to the New NanoPro banking route. The existing
    generic renderer remains the fallback so a missing browser/WebGL dependency
    cannot break the app.
    """
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    # New NanoPro is the universal Data Engineer route. Keep the real
    # component-level Three.js world even when reference images are disabled;
    # the legacy flat topic-card renderer must not be used for this flow.
    try:
        from core.cinema_2026_three import build_three_cinema_html
        from core.web_generative_engine import render_web_generative_frames

        spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
        scale = max(0.5, float(res_scale or 1.0))
        width = int(round(spec["width"] * scale))
        height = int(round(spec["height"] * scale))

        # Map the banking explainer vocabulary onto the proven cinematic 3D
        # pipeline world: source/transform/validation/reporting labels are
        # projected onto independently animated meshes and HUD callouts.
        state = dict(scene)
        state_vd = dict(vd)
        profile = str(vd.get("motion_profile") or "")
        family_style = {
            "views_indexes": ("decision_matrix", "INDEX / VIEW", "SQL PLAN", "REPORT MASK"),
            "joins_aggregations": ("parallel_victory", "CUSTOMER", "JOIN GRAPH", "DAILY TOTALS"),
            "types_keys_nulls": ("checkpoint_lab", "KEYS / TYPES", "NULL GATE", "CLEAN ROWS"),
            "etl_errors_reconcile": ("snapshot_rollback", "BAD ROWS", "RETRY LOOP", "RECONCILE"),
            "requirements_mapping_rca": ("breach_clock", "REQUIREMENT", "FIELD MAP", "RCA TRACE"),
        }
        profile_key = next((key for key in family_style if profile.startswith(key.split("_")[0])), None)
        # Use explicit topic-family metadata when available; the prefix fallback
        # keeps this compatible with the stable scene dictionaries.
        topic_family = str(vd.get("topic_family") or "")
        if "views_indexes" in topic_family or profile.startswith(("view_", "index_", "stored_", "trigger_")):
            profile_key = "views_indexes"
        elif "joins_aggregations" in topic_family or profile.startswith("join_"):
            profile_key = "joins_aggregations"
        elif "types_keys_nulls" in topic_family or profile.startswith(("type_", "null_")):
            profile_key = "types_keys_nulls"
        elif "etl_errors_reconcile" in topic_family or profile.startswith(("error_", "recon_")):
            profile_key = "etl_errors_reconcile"
        elif "requirements_mapping_rca" in topic_family or profile.startswith("rca_"):
            profile_key = "requirements_mapping_rca"
        stage_kind, left_label, mid_label, right_label = family_style.get(
            profile_key, ("pipeline_trap", "OLTP / SOURCE", "ETL PROCESSOR", "WAREHOUSE / REPORTS")
        )
        asset_map = {
            "view_select": "view", "view_mask": "mask", "index_scan": "index", "index_btree": "index",
            "index_composite": "index", "stored_proc": "code", "trigger_caution": "trap", "view_ship": "save",
            "join_grain": "schema", "join_inner": "join", "join_left": "join", "join_where": "filter",
            "join_group": "aggregate", "join_having": "aggregate", "join_reconcile": "reconcile", "join_ship": "save",
            "type_pk": "database", "type_fk": "schema", "type_unique": "key", "type_money": "code",
            "null_sum": "warning", "null_count": "warning", "null_notin": "trap", "null_ship": "protip",
            "error_quarantine": "staging", "error_stage": "staging", "error_idempotent": "retry", "error_retry": "retry",
            "recon_rows": "reconcile", "recon_amounts": "reconcile", "error_audit": "logs", "error_ship": "save",
            "rca_requirement": "question", "rca_mapping": "mapping", "rca_rules": "code", "rca_trace": "lookup",
            "rca_compare": "aggregate", "rca_cause": "trap", "rca_fix": "protip", "rca_ship": "save",
            "etl_extract": "extract", "etl_stage": "staging", "etl_watermark": "badge", "etl_cdc": "cdc",
            "etl_transform": "gears", "etl_validate": "reconcile", "etl_load": "load", "etl_ship": "save",
            "batch_sod": "badge", "batch_bod": "staging", "batch_process": "extract", "batch_rows": "reconcile",
            "batch_amounts": "reconcile", "batch_logs": "logs", "batch_retry": "retry", "batch_eod": "save",
            "bank_oltp": "database", "bank_staging": "staging", "bank_aggregate": "aggregate",
            "bank_warehouse": "warehouse", "bank_reporting": "comparison", "bank_reconcile": "reconcile", "bank_ship": "save",
            "sql_select": "code", "sql_filter": "filter", "sql_join": "join", "sql_group": "aggregate",
            "sql_null": "warning", "sql_distinct": "schema", "sql_validate": "reconcile", "sql_ship": "save",
            "view_select": "materialized_view", "view_mask": "pii_mask", "stored_proc": "stored_procedure",
            "trigger_caution": "trigger", "view_ship": "share", "join_inner": "hash_join", "join_left": "merge_join",
            "join_where": "nested_loop", "join_group": "hash_join", "join_having": "merge_join",
            "type_pk": "constraint", "type_fk": "fk_chain", "type_unique": "validator", "type_money": "transaction",
            "null_sum": "schema_drift", "null_count": "dedup", "null_notin": "trap", "null_ship": "protip",
            "error_quarantine": "dlq", "error_stage": "scheduler", "error_idempotent": "dedup", "error_retry": "replay",
            "error_audit": "audit", "error_ship": "reconcile_report", "rca_requirement": "interview",
            "rca_mapping": "lineage", "rca_rules": "audit", "rca_trace": "lineage", "rca_compare": "reconcile_report",
            "rca_cause": "trap", "rca_fix": "protip", "rca_ship": "share",
            "bank_oltp": "transaction", "bank_acid": "constraint", "bank_staging": "scheduler",
            "bank_aggregate": "query_cache", "bank_warehouse": "data_warehouse", "bank_reporting": "lineage",
            "bank_reconcile": "reconcile_report", "bank_ship": "share", "etl_cdc": "kafka_stream",
            "etl_watermark": "sequence", "etl_validate": "validator", "etl_load": "data_warehouse",
            "batch_sod": "scheduler", "batch_bod": "sla_stopwatch", "batch_rows": "validator",
            "batch_amounts": "reconcile_report", "batch_retry": "replay", "batch_eod": "share",
        }
        # The banking reference composition is the stable visual anchor. Topic
        # variation is carried by labels, accents and the scene-specific
        # packets/gates, while the cylinders, raised platforms, glass routes and
        # central processor remain visible in every reel.
        if profile_key:
            stage_kind = "pipeline_trap"
        universal_canvas = vd.get("layout") in TOPIC_CANVAS_LAYOUTS
        generic_blocks = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (vd.get("blocks") or [])]
        generic_blocks = [x for x in generic_blocks if x]
        generic_title = str(vd.get("title") or "")
        topic_text = " ".join(str(vd.get("topic") or "").split())
        title_words = [w for w in re.split(r"\s+", generic_title.strip()) if w]
        split_at = max(1, len(title_words) // 2)
        title_white = " ".join(title_words[:split_at])[:22]
        title_accent = " ".join(title_words[split_at:])[:22]
        topic_kicker = f"TOPIC · {topic_text[:42]}" if topic_text and scene_idx == 1 else None
        state_vd.update({
            "style_key": "banking_reference_world",
            "stage_kind": stage_kind,
            "accent_color": ["cyan", "purple", "mint", "amber"][max(0, scene_idx - 1) % 4],
            "kicker": topic_kicker or str(vd.get("kicker") or ""),
            "headline_white": title_white,
            "headline_accent": title_accent,
            "left_label": (generic_blocks[0][:22] if universal_canvas and len(generic_blocks) > 0 else str(vd.get("left_label") or "")),
            "mid_label": (generic_blocks[1][:22] if universal_canvas and len(generic_blocks) > 1 else str(vd.get("mid_label") or "")),
            "right_label": (generic_blocks[2][:22] if universal_canvas and len(generic_blocks) > 2 else str(vd.get("right_label") or "")),
            "fault_label": str(vd.get("fault_label") or "").replace("_", " ").upper(),
            "asset_kind": asset_map.get(profile, "pipeline"),
            "asset_label": asset_map.get(profile, "pipeline").upper(),
            "badge": f"SCENE {scene_idx}/{total_scenes}",
            "watermark": str(vd.get("watermark") or ""),
            "platform_safe_zone": str(vd.get("platform_safe_zone") or "instagram_reels"),
            "show_safe_guides": bool(vd.get("show_safe_guides", False)),
            "_scene_idx": scene_idx - 1,
            "_total_scenes": total_scenes,
        })
        state["visual_data"] = state_vd
        state_vd["html"] = build_three_cinema_html(state, width, height)
        return render_web_generative_frames(
            state,
            scene_idx=scene_idx,
            total_scenes=total_scenes,
            format_ratio=format_ratio,
            fps=fps,
            res_scale=res_scale,
            frame_ext=frame_ext,
            scene_words=scene_words,
            tone="auto_2026_director",
            progress_callback=progress_callback,
        )
    except Exception as exc:
        # Never hide a broken Enterprise cinema render by silently switching to
        # the basic HTML card route: that produced the exact flat gallery the
        # studio UI was showing. Legacy scenes may still use the old fallback,
        # but artifact-backed v2.5 scenes must fail loudly with the real cause.
        visual_mode = str(vd.get("visual_mode") or scene.get("visual_mode") or "").lower()
        renderer_mode = str(vd.get("studio_renderer_mode") or scene.get("studio_renderer_mode") or "").lower()
        enterprise_scene = (
            renderer_mode in {"html25d", "cinematic_3d", "webgl"}
            or visual_mode.startswith("html25d")
            or bool(str(vd.get("html") or vd.get("web_code") or vd.get("css") or vd.get("svg") or "").strip())
        )
        print(f"[Enterprise Cinema] scene {scene_idx} failed: {type(exc).__name__}: {exc}")
        if enterprise_scene:
            raise RuntimeError(f"Enterprise cinematic 3D render failed for scene {scene_idx}: {exc}") from exc
        return None


def render_new_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    format_ratio: str = "9:16",
    fps: int = 30,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> List[Path]:
    if format_ratio != "9:16":
        raise ValueError("New NanoPro renderer only supports its continuous 9:16 canvas")
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    _hcd_bl = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), dict) else {}
    # -----------------------------------------------------------------------
    # Blender 3D (bpy) route — when enabled for this scene AND local Blender
    # is dynamically detected, render real EEVEE 3D frames into scene_XX_frames.
    # -----------------------------------------------------------------------
    _bl_active_list = list(_hcd_bl.get("active_engines") or data.get("active_engines") or [])
    _host_bl = scene.get("host_blender_enabled")
    _wants_blender = bool(
        (_host_bl is not False)
        and (
            _hcd_bl.get("use_blender_3d")
            or data.get("use_blender_3d")
            or "blender_py" in _bl_active_list
        )
    )
    if _wants_blender:
        from core.blender_engine import detect_blender as _det_bl, render_blender_scene_frames as _rnd_bl
        from core.render_control import RenderCancelled, get_current_cancel
        if _det_bl().get("available"):
            _bl_spec = FORMAT_SPECS["9:16"]
            _bl_w = int(round(_bl_spec["width"] * max(0.5, float(res_scale or 1.0))))
            _bl_h = int(round(_bl_spec["height"] * max(0.5, float(res_scale or 1.0))))
            try:
                _bl_frames = _rnd_bl(
                    scene, scene_idx, total_scenes=total_scenes,
                    width=_bl_w, height=_bl_h, fps=fps, frame_ext=frame_ext,
                    cancel_event=get_current_cancel(),
                    progress_callback=progress_callback,
                )
                if _bl_frames:
                    return _bl_frames
            except RenderCancelled:
                raise
            except Exception as _bl_exc:
                print(f"[Blender] Scene {scene_idx} failed ({_bl_exc}); falling back to HTML 2.5D/canvas.")
    # -----------------------------------------------------------------------
    # HTML 2.5D Card mode — Playwright renders the AI-authored HTML/CSS/SVG/
    # Lottie bundle as one full-bleed document per scene. Resolve this route
    # *before* the cinematic WebGL stage: the 3D route mounts the card as a
    # small clipped plane (overflow:hidden), which hides its lower flow nodes,
    # code panel and motion and leaves only a sparse title card in the MP4.
    # -----------------------------------------------------------------------
    _visual_mode = str(data.get("visual_mode") or scene.get("visual_mode") or "")
    _renderer_mode = str(scene.get("studio_renderer_mode") or data.get("studio_renderer_mode") or "").strip().lower()
    # -----------------------------------------------------------------------
    # AI Cinema 3D route — generates or loads a 9:16 cinema keyframe per scene
    # (Gemini Nano Banana -> OpenRouter -> Eden AI, or local keyframe_image)
    # and animates it with smooth Ken Burns zoom/pan motion. Falls through
    # gracefully to Studio Templates when no image API credits are available.
    # -----------------------------------------------------------------------
    if _renderer_mode == "ai_cinema" or bool(str(data.get("keyframe_image") or scene.get("keyframe_image") or "").strip()):
        try:
            from core.ai_cinema_frames import generate_scene_keyframe, render_ken_burns_frames
            _kf_topic = str(scene.get("topic") or data.get("topic") or data.get("title") or "")
            _kf_path, _kf_src = generate_scene_keyframe(scene, topic=_kf_topic, scene_idx=scene_idx)
            if _kf_path and _kf_path.exists():
                print(f"[AI Cinema] Scene {scene_idx} keyframe ready via {_kf_src}: {_kf_path.name}")
                _kb_frames = render_ken_burns_frames(
                    _kf_path,
                    scene_idx,
                    duration=float(scene.get("audio_duration_sec") or scene.get("duration") or 4.0),
                    fps=fps,
                    format_ratio=format_ratio,
                    res_scale=res_scale,
                    frame_ext=frame_ext,
                    progress_callback=progress_callback,
                )
                if _kb_frames:
                    return _kb_frames
            else:
                print(f"[AI Cinema] Scene {scene_idx} unavailable ({_kf_src}); falling back to Studio Templates.")
        except Exception as _ac_exc:
            print(f"[AI Cinema] Scene {scene_idx} failed ({_ac_exc}); falling back to Studio Templates.")
    if _renderer_mode in {"advance_50", "advance_engines", "hybrid_auto", "html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "ai_cinema", "legacy_static"}:
        _is_html25d = _renderer_mode in {"advance_50", "advance_engines", "hybrid_auto", "html25d", "studio_template", "living_diagram", "ai_direct_code", "radial_universe", "ai_cinema"}
    else:
        _is_html25d = (
            _visual_mode.startswith("html25d")
            or str(scene.get("visual_type") or "") == "web_scene"
            or bool(str(data.get("html") or data.get("web_code") or "").strip())
        )
    if _is_html25d:
        try:
            from core.web_generative_engine import render_web_generative_frames, detect_web_engine
            _pw_ok, _ = detect_web_engine()
            if not _pw_ok:
                raise RuntimeError("Playwright Chromium is unavailable for HTML 2.5D rendering")
            _web_frames = render_web_generative_frames(
                scene, scene_idx, total_scenes, format_ratio,
                watermark="@MangeshDataAI",
                scene_words=scene_words, fps=fps,
                res_scale=res_scale, frame_ext=frame_ext,
                progress_callback=progress_callback,
            )
            if not _web_frames:
                raise RuntimeError("Playwright returned no frames")
            return _web_frames
        except Exception as exc:
            from core.render_control import RenderCancelled
            if isinstance(exc, RenderCancelled):
                raise
            raise RuntimeError(
                f"HTML 2.5D Playwright render failed for scene {scene_idx}; refusing mixed Pillow fallback: {exc}"
            ) from exc
    # Every other (legacy / cinematic) scene keeps the WebGL depth stage.
    three_frames = _render_banking_three_frames(
        scene, scene_idx, total_scenes, format_ratio, fps, res_scale, frame_ext, scene_words,
        progress_callback=progress_callback,
    )
    if three_frames:
        return three_frames
    # -----------------------------------------------------------------------
    # Public hero / repository cards are drawn inside the topic canvas stage.
    # They must never fall through to the 3D-WebGL or flat-card routes, which
    # would drop the selected asset and render an empty scene.
    _is_public_hero_scene = str(data.get("visual_mode") or "").startswith("public_hero_")
    if str(data.get("layout") or "") in TOPIC_CANVAS_LAYOUTS or _is_public_hero_scene:
        return _render_topic_frames(
            scene, scene_idx, total_scenes, fps, res_scale, frame_ext, scene_words,
            progress_callback=progress_callback,
        )
    spec = FORMAT_SPECS["9:16"]
    width = int(round(spec["width"] * max(0.5, float(res_scale or 1.0))))
    height = int(round(spec["height"] * max(0.5, float(res_scale or 1.0))))
    duration = max(0.05, float(scene.get("audio_duration_sec") or scene.get("duration") or 1.0))
    count = _scene_frame_count(duration, fps)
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
    # These assets are static for the whole scene. Rebuilding the background
    # gradient and reopening the reference image for every frame scales this
    # setup work by duration * FPS (1,260 times for a 42s reel at 30 FPS).
    reference_path = str(data.get("reference_asset") or "")
    reference = _reference_image(reference_path) if reference_path else None
    is_banking_vector = str(data.get("topic_family") or "") == "banking_data_engineering"
    base_gradient = None
    if reference is None and not is_banking_vector:
        base_gradient = Image.new("RGB", (width, height), (6, 15, 29))
        gradient_draw = ImageDraw.Draw(base_gradient)
        for y in range(height):
            mix = y / max(1, height - 1)
            gradient_draw.line((0, y, width, y), fill=(7, int(17 + 14 * mix), int(34 + 23 * mix)))

    def _finish(img_obj: Image.Image, target: Path) -> None:
        """Persist a composed frame, substituting a fallback if the write fails."""
        if _safe_save_frame(img_obj, target, ext):
            frames.append(target)
        elif _safe_save_frame(_fallback_frame(width, height, scene_idx, total_scenes, "frame recovery"), target, ext):
            frames.append(target)
        else:
            target.unlink(missing_ok=True)

    for frame_no in range(count):
        target = out_dir / f"frame_{frame_no:05d}.{ext}"
        try:
            p = frame_no / max(1, count - 1)
            zoom = zoom_a + (zoom_b - zoom_a) * (0.5 - 0.5 * math.cos(math.pi * p))
            if is_banking_vector:
                img = _banking_3d_canvas(scene, p, scene_idx, total_scenes, width, height)
            elif reference is not None:
                img = _reference_canvas(reference, width, height, p, focus)
            else:
                img = base_gradient.copy()
            if is_banking_vector:
                _finish(img, target)
                continue
            draw = ImageDraw.Draw(img)
            rail = int(width * 0.08)
            draw.rounded_rectangle((rail, int(height * .06), width - rail, int(height * .94)), radius=28, outline=(37, 72, 111), width=3)
            mode_label = "REFERENCE-LOCKED ETL EXPLAINER" if reference is not None else "NEW NANOPRO · AUTO TOPIC-MATCHED"
            draw.text((rail + 26, int(height * .085)), mode_label, font=small_font, fill=(125, 218, 225))
            draw.text((rail + 26, int(height * .125)), _fit(str(data.get("title") or "Topic flow"), 34), font=title_font, fill=(228, 241, 255))
            draw.text((rail + 26, int(height * .17)), _fit(str(data.get("subtitle") or "Continuous canvas"), 48), font=body_font, fill=(147, 178, 214))
            # Legacy reference scenes keep the approved visual as the anchor while motion overlays
            # animate data pulses, nodes, records, checks, bars and stage transitions. Banking scenes
            # use the vector canvas above so the approved image is never the moving subject.
            if reference is not None and not is_banking_vector:
                img = _draw_motion_overlays(img, str(data.get("motion_profile") or "etl_signal"), p, scene_idx, width, height)
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle((rail + 18, int(height * .72), width - rail - 18, int(height * .84)), radius=18, fill=(3, 12, 24), outline=(52, 127, 158), width=2)
                draw.text((rail + 42, int(height * .745)), _fit(str(data.get("title") or "ETL change"), 42), font=body_font, fill=(240, 250, 255))
                draw.text((rail + 42, int(height * .795)), _fit(str(data.get("subtitle") or "Controlled impact assessment"), 58), font=small_font, fill=(164, 218, 235))

            # Surrounding blocks stay visible but dimmed in the generic mode.
            if reference is not None and not is_banking_vector:
                draw.text((rail + 26, int(height * .895)), f"Scene {scene_idx}/{total_scenes} · reference locked · camera zoom synced", font=small_font, fill=(104, 190, 210))
                _finish(img, target)
                continue

            center_x, center_y = width * fx, height * (0.30 + 0.42 * fy)
            gap = width * 0.045
            block_w, block_h = width * 0.68, height * 0.105
            start_y = center_y - (len(labels) - 1) * (block_h + gap) / 2
            for idx, label in enumerate(labels):
                y = start_y + idx * (block_h + gap)
                is_focus = idx == (scene_idx - 1) % len(labels)
                fill = (20, 126, 190) if is_focus else (18, 42, 66)
                outline = (95, 224, 255) if is_focus else (40, 76, 110)
                # Pillow RGB has no alpha compositing need here; dimmed colors express focus.
                draw.rounded_rectangle((center_x - block_w / 2, y - block_h / 2, center_x + block_w / 2, y + block_h / 2), radius=18, fill=fill, outline=outline, width=4 if is_focus else 2)
                draw.text((center_x, y - 12), _fit(label, 30), anchor="mm", font=body_font, fill=(238, 249, 255) if is_focus else (106, 132, 159))
                if idx < len(labels) - 1:
                    draw.line((center_x, y + block_h / 2 + 5, center_x, y + block_h / 2 + gap - 5), fill=(66, 112, 155) if is_focus else (28, 53, 78), width=3)
            # Dynamic, scene-aware metadata — derived from this scene's own
            # layout/role/domain instead of a fixed HUD string.
            label = str(data.get("archetype") or data.get("motion_profile") or scene.get("visual_type") or "flow").replace("_", " ").upper()
            role = str(scene.get("role") or "content").replace("_", " ").title()
            detail = str(data.get("subtitle") or data.get("domain_label") or data.get("kicker") or "").strip()
            draw.text((rail + 26, int(height * .86)), _fit(f"{label} · {role} beat · {zoom:.2f}× zoom", 48), font=small_font, fill=(152, 193, 228))
            draw.text((rail + 26, int(height * .895)), _fit(detail or f"scene {scene_idx}/{total_scenes} · {duration:.2f}s audio", 64), font=small_font, fill=(104, 143, 180))
            _finish(img, target)
        except Exception:
            _finish(_fallback_frame(width, height, scene_idx, total_scenes, "scene recovery"), target)
        finally:
            if progress_callback and ((frame_no + 1) % max(1, int(fps) // 2) == 0 or frame_no + 1 == count):
                progress_callback(frame_no + 1, count)
    if not frames:
        frames = _write_frames(
            out_dir, ext, frames, count,
            _fallback_frame(width, height, scene_idx, total_scenes, "scene recovery"),
        )
    return frames
