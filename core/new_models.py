# NanoPro Reel Maker - New Visual Model Renderers (v2.5.0 compatible)
# Models: pie_donut_chart, network_graph, isometric_3d_card, glowing_timeline_chart
#
# DROP-IN ADDON renderers for the NanoPro Reel Maker Streamlit app.
# Contract: (scene: dict, frame: int, fps: float, size: (W, H)) -> PIL RGB Image
#
#     from core.new_models import render_pie_donut_chart, render_network_graph
#
# Safe fallbacks everywhere (fonts, missing keys, empty data), so an
# improperly configured scene can never crash a render batch.

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

__all__ = [
    "render_pie_donut_chart",
    "render_network_graph",
    "render_isometric_3d_card",
    "render_glowing_timeline_chart",
    "render_terminal_typing",
    "render_git_branch_flow",
    "render_data_pipeline_3d",
    "render_heatmap_grid",
    "render_database_schema_3d",
    "render_security_lock_matrix",
    "render_3d_pipeline_flow", "render_3d_database_explorer",
    "render_isometric_3d_architecture", "render_holographic_terminal",
    "render_3d_security_command_center", "render_orbiting_3d_system",
    "render_3d_git_universe", "render_split_screen_3d_compare",
    "PIE_DONUT_CHART_MODEL",
    "NETWORK_GRAPH_MODEL",
    "ISOMETRIC_3D_CARD_MODEL",
    "GLOWING_TIMELINE_CHART_MODEL",
    "TERMINAL_TYPING_MODEL",
    "GIT_BRANCH_FLOW_MODEL",
    "DATA_PIPELINE_3D_MODEL",
    "HEATMAP_GRID_MODEL",
    "DATABASE_SCHEMA_3D_MODEL",
    "SECURITY_LOCK_MATRIX_MODEL",
    "THREE_D_PIPELINE_FLOW_MODEL", "THREE_D_DATABASE_EXPLORER_MODEL",
    "ISOMETRIC_3D_ARCHITECTURE_MODEL", "HOLOGRAPHIC_TERMINAL_MODEL",
    "THREE_D_SECURITY_COMMAND_CENTER_MODEL", "ORBITING_3D_SYSTEM_MODEL",
    "THREE_D_GIT_UNIVERSE_MODEL", "SPLIT_SCREEN_3D_COMPARE_MODEL",
]

PIE_DONUT_CHART_MODEL = "pie_donut_chart"
NETWORK_GRAPH_MODEL = "network_graph"
ISOMETRIC_3D_CARD_MODEL = "isometric_3d_card"
GLOWING_TIMELINE_CHART_MODEL = "glowing_timeline_chart"
TERMINAL_TYPING_MODEL = "terminal_typing"
GIT_BRANCH_FLOW_MODEL = "git_branch_flow"
DATA_PIPELINE_3D_MODEL = "data_pipeline_3d"
HEATMAP_GRID_MODEL = "heatmap_grid"
DATABASE_SCHEMA_3D_MODEL = "database_schema_3d"
SECURITY_LOCK_MATRIX_MODEL = "security_lock_matrix"
THREE_D_PIPELINE_FLOW_MODEL = "3d_pipeline_flow"
THREE_D_DATABASE_EXPLORER_MODEL = "3d_database_explorer"
ISOMETRIC_3D_ARCHITECTURE_MODEL = "isometric_3d_architecture"
HOLOGRAPHIC_TERMINAL_MODEL = "holographic_terminal"
THREE_D_SECURITY_COMMAND_CENTER_MODEL = "3d_security_command_center"
ORBITING_3D_SYSTEM_MODEL = "orbiting_3d_system"
THREE_D_GIT_UNIVERSE_MODEL = "3d_git_universe"
SPLIT_SCREEN_3D_COMPARE_MODEL = "split_screen_3d_compare"

# ---------------------------------------------------------------- utilities --

FontSpec = Optional[Tuple[str, int]]

_font_cache: Dict[Tuple[str, int], ImageFont.FreeTypeFont] = {}


def _load_font(spec: FontSpec = None, default_size: int = 32) -> ImageFont.ImageFont:
    """Load a truetype font with graceful fallback to PIL's bitmap default."""
    if spec:
        name, size = spec
    else:
        name, size = "", default_size
    key = (name, size)
    if key in _font_cache:
        return _font_cache[key]
    font = None
    if name:
        try:
            font = ImageFont.truetype(name, size)
        except OSError:
            font = None
    if font is None:
        for candidate in (
            "DejaVuSans-Bold.ttf",
            "DejaVuSans.ttf",
            "LiberationSans-Bold.ttf",
            "LiberationSans-Regular.ttf",
        ):
            try:
                font = ImageFont.truetype(candidate, size)
                break
            except OSError:
                continue
    if font is None:
        font = ImageFont.load_default()
    _font_cache[key] = font
    return font


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _ease_out_cubic(t: float) -> float:
    t = _clamp(t)
    return 1.0 - (1.0 - t) ** 3


def _fit_text(draw: ImageDraw.ImageDraw, text: str, max_width: float,
              font_name: str, base_size: int) -> ImageFont.ImageFont:
    size = base_size
    while size > 10:
        font = _load_font((font_name, size)) if font_name else _load_font(None, size)
        if draw.textlength(text, font=font) <= max_width:
            return font
        size -= 2
    return _load_font(None, 10)


def _text_size(draw: ImageDraw.ImageDraw, text: str,
               font: ImageFont.ImageFont) -> Tuple[float, float]:
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    return right - left, bottom - top


def _hex_or_rgb(color):
    if isinstance(color, str):
        return tuple(int(color.lstrip("#")[j:j + 2], 16) for j in (0, 2, 4))
    return color


def _background(canvas: ImageDraw.ImageDraw, w: int, h: int, t: float) -> None:
    """Dark cinematic backdrop with a soft animated radial glow."""
    canvas.rectangle([0, 0, w, h], fill=(10, 12, 20))
    cx, cy = w * 0.5, h * 0.42
    glow_r = max(w, h) * (0.55 + 0.05 * math.sin(t * 2.0))
    steps = 28
    for i in range(steps, 0, -1):
        f = i / steps
        r = glow_r * f
        alpha_col = int(28 * (1 - f) ** 1.6)
        canvas.ellipse(
            [cx - r, cy - r, cx + r, cy + r],
            fill=(12 + alpha_col, 16 + alpha_col, 26 + alpha_col),
        )


def _entry_pop(t: float, delay: float = 0.0, duration: float = 0.45) -> float:
    """Staggered entrance easing, 0 -> 1."""
    return _ease_out_cubic(_clamp((t - delay) / duration))


# ------------------------------------------------------- pie_donut_chart ----

def render_pie_donut_chart(scene: dict, frame: int, fps: float,
                           size: Tuple[int, int]) -> Image.Image:
    """Animated percentage/market-share donut chart.

    Scene keys (all optional, with defaults):
      title            : str            -> chart heading
      data             : list of dicts  -> [{"label": str, "value": float,
                                           "color": (r,g,b) or "#hex"}, ...]
      center_stat      : str            -> big text in the hole (e.g. "68%")
      center_sub       : str            -> small text under center_stat
      accent           : (r,g,b)        -> highlight color (default cyan)
    """
    w, h = size
    t = (frame / fps) if fps else 0.0
    img = Image.new("RGB", (w, h), (10, 12, 20))
    draw = ImageDraw.Draw(img)
    _background(draw, w, h, t)

    accent = _hex_or_rgb(scene.get("accent")) or (56, 189, 248)
    title = str(scene.get("title", "Market Share"))
    raw_data = scene.get("data") or [
        {"label": "NanoPro", "value": 42},
        {"label": "Rival A", "value": 28},
        {"label": "Rival B", "value": 18},
        {"label": "Others", "value": 12},
    ]
    palette = [
        accent,
        (74, 222, 128),
        (251, 191, 36),
        (248, 113, 113),
        (167, 139, 250),
        (94, 234, 212),
        (255, 154, 60),
    ]
    # Normalize values -> percentages (guard against zero/empty data)
    values = [max(0.0, float(d.get("value", 0))) for d in raw_data]
    total = sum(values)
    if total <= 0:
        values = [1.0] * len(raw_data)
        total = float(len(raw_data))

    # Layout: donut left, legend right (portrait reel friendly)
    cx = w * 0.34
    cy = h * 0.52
    outer_r = min(w * 0.26, h * 0.30)
    ring_w = max(18, int(outer_r * 0.34))
    title_font = _load_font(None, max(20, int(h * 0.052)))
    title_w, _ = _text_size(draw, title, title_font)
    draw.text(((w - title_w) / 2, h * 0.06), title, font=title_font,
              fill=(238, 242, 255))

    legend_x = w * 0.62
    legend_top = h * 0.28
    row_h = min(h * 0.09, 64)

    grow = _ease_out_cubic(_clamp(t / 0.8))           # ring sweep
    sweep = grow * 2.0 * math.pi * 0.9999
    start = -math.pi / 2
    angle_cursor = start
    for i, item in enumerate(raw_data):
        frac = values[i] / total
        seg_sweep = frac * sweep
        color = _hex_or_rgb(item.get("color")) or palette[i % len(palette)]
        delay = 0.35 + i * 0.12
        seg_pop = _entry_pop(t, delay)
        if seg_pop <= 0:
            continue
        # Donut segment drawn as thick arc; grows outward as it enters
        seg_r = outer_r * (0.75 + 0.25 * seg_pop)
        seg_w = int(ring_w * seg_pop)
        if seg_sweep > 0.02 and seg_w > 1:
            draw.arc(
                [cx - seg_r, cy - seg_r, cx + seg_r, cy + seg_r],
                start=math.degrees(angle_cursor),
                end=math.degrees(angle_cursor + seg_sweep),
                fill=color,
                width=seg_w,
            )
        angle_cursor += frac * 2.0 * math.pi

    # Center hole + stat
    hole_r = outer_r - ring_w * 0.65
    draw.ellipse([cx - hole_r, cy - hole_r, cx + hole_r, cy + hole_r],
                 fill=(10, 12, 20))
    stat = str(scene.get("center_stat", f"{int(round(values[0] / total * 100))}%"))
    sub = str(scene.get("center_sub", raw_data[0].get("label", "")))
    stat_pop = _entry_pop(t, 0.7)
    if stat_pop > 0:
        stat_font = _fit_text(draw, stat, hole_r * 1.4, "", int(hole_r * 0.8))
        sw, sh = _text_size(draw, stat, stat_font)
        draw.text((cx - sw / 2, cy - sh * 0.62 - (1 - stat_pop) * 14), stat,
                  font=stat_font, fill=(238, 242, 255))
        sub_font = _load_font(None, max(14, int(h * 0.028)))
        uw, _ = _text_size(draw, sub, sub_font)
        draw.text((cx - uw / 2, cy + sh * 0.82), sub, font=sub_font,
                  fill=(148, 163, 184))

    # Legend rows with staggered slide-in + percent labels
    for i, item in enumerate(raw_data):
        pop = _entry_pop(t, 0.5 + i * 0.1)
        if pop <= 0:
            continue
        y = legend_top + i * row_h + (1 - pop) * 18
        color = _hex_or_rgb(item.get("color")) or palette[i % len(palette)]
        draw.ellipse([legend_x, y + row_h * 0.22,
                      legend_x + 14, y + row_h * 0.22 + 14], fill=color)
        label = str(item.get("label", f"Item {i + 1}"))
        pct = f"{values[i] / total * 100:.0f}%"
        label_font = _fit_text(
            draw,
            label,
            max(80, w * 0.16),
            "",
            max(16, int(h * 0.034)),
        )
        draw.text((legend_x + 26, y + row_h * 0.18), label, font=label_font,
                  fill=(226, 232, 240))
        pct_font = _load_font(None, max(15, int(h * 0.031)))
        pw, _ = _text_size(draw, pct, pct_font)
        draw.text((w * 0.92 - pw, y + row_h * 0.20), pct, font=pct_font,
                  fill=color)

    return img


# ----------------------------------------------------------- network_graph --

def render_network_graph(scene: dict, frame: int, fps: float,
                         size: Tuple[int, int]) -> Image.Image:
    """Animated microservices / mesh-topology network graph.

    Scene keys (all optional, with defaults):
      title    : str  -> heading
      nodes    : list -> [{"id": str, "label": str, "color": (r,g,b),
                          "hub": bool}, ...]   (first node becomes the hub
                          if no node has hub=True)
      edges    : list -> [["nodeA", "nodeB"], ...]  (default: full star from hub)
      accent   : (r,g,b)
    """
    w, h = size
    t = (frame / fps) if fps else 0.0
    img = Image.new("RGB", (w, h), (10, 12, 20))
    draw = ImageDraw.Draw(img)
    _background(draw, w, h, t)

    accent = _hex_or_rgb(scene.get("accent")) or (56, 189, 248)
    title = str(scene.get("title", "Service Mesh"))
    raw_nodes: List[dict] = scene.get("nodes") or [
        {"id": "gateway", "label": "API Gateway", "hub": True},
        {"id": "auth", "label": "Auth"},
        {"id": "users", "label": "Users"},
        {"id": "orders", "label": "Orders"},
        {"id": "billing", "label": "Billing"},
        {"id": "notify", "label": "Notify"},
    ]
    hub_color = _hex_or_rgb(scene.get("hub_color")) or accent
    default_node_color = (148, 163, 184)

    ids = [str(n.get("id", n.get("label", f"n{i}"))) for i, n in enumerate(raw_nodes)]
    hub_index = next((i for i, n in enumerate(raw_nodes) if n.get("hub")), 0)
    hub_id = ids[hub_index]
    edges: List[Tuple[str, str]] = []
    for e in (scene.get("edges") or []):
        if isinstance(e, (list, tuple)) and len(e) == 2:
            edges.append((str(e[0]), str(e[1])))
    if not edges:
        edges = [(hub_id, nid) for nid in ids if nid != hub_id]

    # Deterministic radial layout, hub at center
    cx, cy = w * 0.5, h * 0.54
    layout_radius = min(w * 0.33, h * 0.30)
    n = max(1, len(ids))
    positions: Dict[str, Tuple[float, float]] = {}
    for i, nid in enumerate(ids):
        if i == hub_index:
            positions[nid] = (cx, cy)
        else:
            ang = -math.pi / 2 + (2.0 * math.pi * (i if i < hub_index else i - 1)) / max(1, n - 1)
            positions[nid] = (cx + layout_radius * math.cos(ang),
                              cy + layout_radius * math.sin(ang))

    title_font = _load_font(None, max(20, int(h * 0.052)))
    tw, _ = _text_size(draw, title, title_font)
    draw.text(((w - tw) / 2, h * 0.07), title, font=title_font,
              fill=(238, 242, 255))

    hub_pop = _entry_pop(t, 0.15)
    pulse_phase = t * 2.0

    # Edges first (under nodes): staggered draw-on + traveling packet
    for i, (a, b) in enumerate(edges):
        if a not in positions or b not in positions:
            continue
        pop = _entry_pop(t, 0.75 + i * 0.07)
        if pop <= 0.02:
            continue
        ax, ay = positions[a]
        bx, by = positions[b]
        # partial line grows from hub outward
        ex = ax + (bx - ax) * pop
        ey = ay + (by - ay) * pop
        # soft glow pass
        draw.line([ax, ay, ex, ey], fill=(56, 78, 110), width=6)
        draw.line([ax, ay, ex, ey], fill=(96, 128, 170), width=2)
        if pop >= 1.0:
            # data packet traveling a -> b
            prog = (pulse_phase + i * 0.35) % 1.0
            px = ax + (bx - ax) * prog
            py = ay + (by - ay) * prog
            pr = 4 + 2 * math.sin(pulse_phase * 3.0 + i)
            draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=accent)

    # Nodes: breathing glow discs with labels
    label_font = _load_font(None, max(14, int(h * 0.030)))
    for i, item in enumerate(raw_nodes):
        nid = ids[i]
        pop = hub_pop if i == hub_index else _entry_pop(t, 0.45 + i * 0.09)
        if pop <= 0.02:
            continue
        nx, ny = positions[nid]
        color = _hex_or_rgb(item.get("color")) or (hub_color if i == hub_index else default_node_color)
        is_hub = i == hub_index
        base_r = (w * 0.055 if is_hub else w * 0.035) * pop
        breathe = 1.0 + 0.06 * math.sin(pulse_phase * 1.4 + i * 0.8)
        r = base_r * breathe
        glow = tuple(min(255, int(c * (0.35 if is_hub else 0.22))) for c in color)
        draw.ellipse([nx - r * 1.9, ny - r * 1.9, nx + r * 1.9, ny + r * 1.9], fill=glow)
        draw.ellipse([nx - r, ny - r, nx + r, ny + r], fill=color)
        inner = tuple(max(0, c - 40) for c in color)
        draw.ellipse([nx - r * 0.45, ny - r * 0.45, nx + r * 0.45, ny + r * 0.45],
                     fill=inner)
        label = str(item.get("label", nid))
        lw, lh = _text_size(draw, label, label_font)
        ly = ny + r + 8
        draw.text((nx - lw / 2, ly), label, font=label_font,
                  fill=(226, 232, 240))

    return img


# --------------------------------------------------------- isometric_3d_card --

def render_isometric_3d_card(scene: dict, frame: int, fps: float,
                             size: Tuple[int, int]) -> Image.Image:
    """Render a layered isometric card with animated depth and content tiles.

    Optional scene keys: ``title``, ``subtitle``, ``blocks`` (strings or
    objects with ``label``), ``accent`` and ``depth``.
    """
    w, h = size
    t = frame / fps if fps else 0.0
    img = Image.new("RGB", (w, h), (8, 11, 20))
    draw = ImageDraw.Draw(img)
    _background(draw, w, h, t)
    accent = _hex_or_rgb(scene.get("accent")) or (56, 189, 248)
    title = str(scene.get("title") or "Isometric Data Card")
    subtitle = str(scene.get("subtitle") or "Layered system overview")
    raw_blocks = scene.get("blocks") or ["SOURCE", "TRANSFORM", "VALIDATE", "DELIVER"]
    labels = [str(item.get("label") if isinstance(item, dict) else item) for item in raw_blocks[:4]]
    title_font = _fit_text(draw, title, w * .90, "", max(20, int(h * .052)))
    tw, _ = _text_size(draw, title, title_font)
    draw.text(((w - tw) / 2, h * .065), title, font=title_font, fill=(238, 242, 255))
    sub_font = _load_font(None, max(14, int(h * .025)))
    sw, _ = _text_size(draw, subtitle, sub_font)
    draw.text(((w - sw) / 2, h * .135), subtitle, font=sub_font, fill=(148, 163, 184))

    cx, top = w * .5, h * .32
    card_w, card_h = w * .68, h * .25
    skew = w * .10
    depth = max(3, min(12, int(scene.get("depth") or 7)))
    pop = _ease_out_cubic(_clamp(t / .9))
    pulse = .5 + .5 * math.sin(t * 3.0)

    def poly(y: float, lift: float = 0.0):
        x0, x1 = cx - card_w / 2, cx + card_w / 2
        return [(x0 + skew, y - lift), (x1 + skew, y - lift), (x1 - skew, y + card_h - lift), (x0 - skew, y + card_h - lift)]

    for layer in range(depth, 0, -1):
        offset = layer * pop * max(2, h * .006)
        pts = poly(top + offset, layer * pop * max(2, h * .003))
        shade = tuple(max(0, int(c * (.28 + .035 * (depth - layer)))) for c in accent)
        draw.polygon(pts, fill=shade)
        draw.line(pts + [pts[0]], fill=tuple(min(255, c + 20) for c in shade), width=max(1, int(w * .004)))

    front = poly(top, 0)
    draw.polygon(front, fill=(18, 25, 42), outline=accent)
    draw.line([front[0], front[1]], fill=tuple(min(255, c + 45) for c in accent), width=max(2, int(w * .006)))
    draw.line([front[1], front[2]], fill=tuple(max(0, c // 2) for c in accent), width=max(2, int(w * .004)))

    inner_x = cx - card_w * .36
    tile_w = card_w * .15
    gap = card_w * .035
    tile_y = top + card_h * .28
    for i, label in enumerate(labels):
        entry = _entry_pop(t, .35 + i * .12)
        x = inner_x + i * (tile_w + gap)
        tile_h = card_h * .30 * entry
        if tile_h <= 1:
            continue
        color = accent if i == int((t * 1.6) % max(1, len(labels))) else (74, 222, 128)
        draw.rounded_rectangle([x, tile_y + card_h * .30 - tile_h, x + tile_w, tile_y + card_h * .30], radius=max(4, int(w * .012)), fill=tuple(int(c * .34) for c in color), outline=color, width=max(1, int(w * .003)))
        lf = _fit_text(draw, label.upper(), tile_w - 8, "", max(10, int(h * .018)))
        lw, lh = _text_size(draw, label.upper(), lf)
        draw.text((x + (tile_w - lw) / 2, tile_y + card_h * .39), label.upper(), font=lf, fill=(226, 232, 240))

    node_r = max(5, int(w * .012 + pulse * w * .004))
    draw.ellipse([cx - node_r, top + card_h * .74 - node_r, cx + node_r, top + card_h * .74 + node_r], fill=accent)
    return img


# ----------------------------------------------------- glowing_timeline_chart --

def render_glowing_timeline_chart(scene: dict, frame: int, fps: float,
                                  size: Tuple[int, int]) -> Image.Image:
    """Render a neon timeline chart with progressive line draw and active glow."""
    w, h = size
    t = frame / fps if fps else 0.0
    img = Image.new("RGB", (w, h), (8, 11, 20))
    draw = ImageDraw.Draw(img)
    _background(draw, w, h, t)
    accent = _hex_or_rgb(scene.get("accent")) or (168, 85, 247)
    title = str(scene.get("title") or "Release Timeline")
    events = scene.get("events") or [
        {"label": "Plan", "value": 24}, {"label": "Build", "value": 48},
        {"label": "Test", "value": 72}, {"label": "Ship", "value": 94},
    ]
    events = [e if isinstance(e, dict) else {"label": str(e), "value": (i + 1) * 25} for i, e in enumerate(events[:8])]
    values = [max(0.0, min(100.0, float(e.get("value", (i + 1) * 25)))) for i, e in enumerate(events)]
    title_font = _load_font(None, max(20, int(h * .052)))
    tw, _ = _text_size(draw, title, title_font)
    draw.text(((w - tw) / 2, h * .07), title, font=title_font, fill=(238, 242, 255))
    x0, x1 = w * .12, w * .90
    y0, y1 = h * .28, h * .72
    draw.line((x0, y1, x1, y1), fill=(55, 65, 90), width=max(2, int(w * .004)))
    points = []
    for i, value in enumerate(values):
        x = x0 + (x1 - x0) * (i / max(1, len(values) - 1))
        y = y1 - (y1 - y0) * value / 100.0
        points.append((x, y))
    reveal = _ease_out_cubic(_clamp(t / 1.1))
    for i in range(1, len(points)):
        progress = _clamp(reveal * len(points) - i)
        if progress <= 0:
            continue
        ax, ay = points[i - 1]
        bx, by = points[i]
        ex, ey = ax + (bx - ax) * min(1.0, progress), ay + (by - ay) * min(1.0, progress)
        draw.line((ax, ay, ex, ey), fill=tuple(int(c * .28) for c in accent), width=max(8, int(w * .018)))
        draw.line((ax, ay, ex, ey), fill=accent, width=max(2, int(w * .006)))
    active = min(len(points) - 1, max(0, int(t * 1.4))) if points else 0
    for i, (x, y) in enumerate(points):
        pop = _entry_pop(t, .25 + i * .10)
        if pop <= 0:
            continue
        r = max(5, int(w * (.014 + .008 * (i == active))))
        glow = tuple(int(c * (.25 + .12 * (i == active))) for c in accent)
        draw.ellipse((x - r * 2.2, y - r * 2.2, x + r * 2.2, y + r * 2.2), fill=glow)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=accent if i == active else (226, 232, 240))
        label = str(events[i].get("label") or f"Step {i + 1}")
        lf = _fit_text(draw, label, max(60, w * .16), "", max(12, int(h * .026)))
        lw, _ = _text_size(draw, label, lf)
        draw.text((x - lw / 2, y + r + h * .025), label, font=lf, fill=(226, 232, 240))
        value = str(events[i].get("detail") or f"{values[i]:.0f}%")
        vf = _load_font(None, max(12, int(h * .022)))
        vw, vh = _text_size(draw, value, vf)
        draw.text((x - vw / 2, y - r - vh - h * .015), value, font=vf, fill=accent)
    return img


# ---------------------------------------------------------- advanced models --

def _advanced_canvas(scene: dict, frame: int, fps: float, size: Tuple[int, int], title: str, accent):
    w, h = size
    t = frame / fps if fps else 0.0
    img = Image.new("RGB", (w, h), (8, 11, 20))
    draw = ImageDraw.Draw(img)
    _background(draw, w, h, t)
    accent = _hex_or_rgb(scene.get("accent")) or accent
    heading = str(scene.get("title") or title)
    tf = _fit_text(draw, heading, w * .90, "", max(20, int(h * .052)))
    tw, _ = _text_size(draw, heading, tf)
    draw.text(((w - tw) / 2, h * .065), heading, font=tf, fill=(238, 242, 255))
    return img, draw, t, accent


def render_terminal_typing(scene: dict, frame: int, fps: float, size: Tuple[int, int]) -> Image.Image:
    img, draw, t, accent = _advanced_canvas(scene, frame, fps, size, "Terminal", (74, 222, 128))
    w, h = size
    x0, y0, x1, y1 = w * .10, h * .24, w * .90, h * .76
    draw.rounded_rectangle((x0, y0, x1, y1), radius=int(w * .025), fill=(12, 18, 29), outline=(45, 65, 82), width=max(2, int(w * .004)))
    draw.rectangle((x0, y0, x1, y0 + h * .055), fill=(22, 32, 46))
    for i, col in enumerate(((248, 113, 113), (251, 191, 36), (74, 222, 128))):
        draw.ellipse((x0 + 20 + i * 24, y0 + 16, x0 + 32 + i * 24, y0 + 28), fill=col)
    lines = scene.get("lines") or ["$ nanopro render --scene pipeline", "loading visual model...", "✓ frames encoded successfully"]
    lines = [str(x) for x in lines[:7]]
    chars = int(max(0, t - .35) * 42)
    body_font = _load_font(None, max(13, int(h * .026)))
    for i, line in enumerate(lines):
        text = line[:max(0, chars - i * 18)]
        if not text:
            continue
        color = accent if i == 0 else ((226, 232, 240) if i < len(lines) - 1 else (74, 222, 128))
        draw.text((x0 + 28, y0 + h * (.095 + i * .065)), text, font=body_font, fill=color)
    cursor_x = x0 + 28 + draw.textlength(lines[0][:max(0, chars)], font=body_font)
    if int(t * 3) % 2 == 0:
        draw.rectangle((cursor_x, y0 + h * .098, cursor_x + 10, y0 + h * .13), fill=accent)
    return img


def render_git_branch_flow(scene: dict, frame: int, fps: float, size: Tuple[int, int]) -> Image.Image:
    img, draw, t, accent = _advanced_canvas(scene, frame, fps, size, "Git Branch Flow", (251, 191, 36))
    w, h = size
    branches = scene.get("branches") or [{"label": "main", "color": "#38BDF8"}, {"label": "feature", "color": "#A855F7"}, {"label": "release", "color": "#4ADE80"}]
    x0, x1 = w * .16, w * .84
    ys = [h * .34 + i * h * .13 for i in range(min(4, len(branches)))]
    font = _load_font(None, max(13, int(h * .025)))
    for bi, branch in enumerate(branches[:4]):
        color = _hex_or_rgb(branch.get("color")) or accent
        y = ys[bi]
        draw.line((x0, y, x1, y), fill=tuple(int(c * .28) for c in color), width=max(8, int(w * .018)))
        draw.line((x0, y, x1, y), fill=color, width=max(2, int(w * .005)))
        label = str(branch.get("label") or f"branch-{bi + 1}")
        draw.text((x0 - 8, y - h * .05), label, font=font, fill=(226, 232, 240))
        for ci in range(4):
            p = _entry_pop(t, .25 + (bi + ci) * .12)
            if p <= 0:
                continue
            x = x0 + (x1 - x0) * ((ci + .5) / 4)
            r = max(7, int(w * .016))
            draw.ellipse((x - r * 2, y - r * 2, x + r * 2, y + r * 2), fill=tuple(int(c * .25) for c in color))
            draw.ellipse((x - r, y - r, x + r, y + r), fill=color)
    merge_x = x0 + (x1 - x0) * .70
    draw.line((merge_x, ys[1], merge_x, ys[0]), fill=(226, 232, 240), width=max(2, int(w * .004)))
    draw.text((merge_x + 12, ys[0] - h * .09), "merge", font=font, fill=(226, 232, 240))
    return img


def render_data_pipeline_3d(scene: dict, frame: int, fps: float, size: Tuple[int, int]) -> Image.Image:
    img, draw, t, accent = _advanced_canvas(scene, frame, fps, size, "Data Pipeline 3D", (56, 189, 248))
    w, h = size
    labels = [str(x.get("label") if isinstance(x, dict) else x) for x in (scene.get("stages") or ["SOURCE", "STREAM", "PROCESS", "WAREHOUSE"])[:5]]
    x0, y = w * .16, h * .48
    gap = w * .17
    font = _load_font(None, max(11, int(h * .022)))
    for i, label in enumerate(labels):
        x = x0 + gap * i
        p = _entry_pop(t, .25 + i * .14)
        if p <= 0:
            continue
        bw, bh = w * .19, h * .105
        top = y - bh / 2 - p * 8
        skew = w * .025
        pts = [(x - bw / 2 + skew, top), (x + bw / 2 + skew, top), (x + bw / 2 - skew, top + bh), (x - bw / 2 - skew, top + bh)]
        draw.polygon(pts, fill=tuple(int(c * .40) for c in accent), outline=accent)
        draw.line((pts[0], pts[1]), fill=(226, 232, 240), width=2)
        stage_font = _fit_text(draw, label, bw - 10, "", max(9, int(h * .018)))
        tw, th = _text_size(draw, label, stage_font)
        draw.text((x - tw / 2, top + bh / 2 - th / 2), label, font=stage_font, fill=(238, 242, 255))
        if i < len(labels) - 1:
            nx = x + gap
            draw.line((x + bw / 2, y, nx - bw / 2, y), fill=tuple(int(c * .30) for c in accent), width=8)
            draw.line((x + bw / 2, y, nx - bw / 2, y), fill=accent, width=3)
            packet = (t * .55 + i * .21) % 1.0
            px = x + bw / 2 + (nx - bw) * packet
            draw.ellipse((px - 6, y - 6, px + 6, y + 6), fill=(238, 242, 255))
    return img


def render_heatmap_grid(scene: dict, frame: int, fps: float, size: Tuple[int, int]) -> Image.Image:
    img, draw, t, accent = _advanced_canvas(scene, frame, fps, size, "Heatmap Grid", (248, 113, 113))
    w, h = size
    matrix = scene.get("matrix") or [[(r * 3 + c * 5) % 10 for c in range(6)] for r in range(7)]
    rows, cols = min(9, len(matrix)), min(8, max((len(row) for row in matrix), default=1))
    x0, y0 = w * .12, h * .25
    cw, ch = w * .76 / cols, h * .46 / rows
    font = _load_font(None, max(10, int(h * .018)))
    for r in range(rows):
        for c in range(cols):
            value = float(matrix[r][c]) if c < len(matrix[r]) else 0.0
            intensity = max(0.0, min(1.0, value / 10.0))
            pulse = .92 + .08 * math.sin(t * 2 + r + c)
            color = (int(30 + 220 * intensity), int(35 + 55 * (1 - intensity)), int(70 + 80 * (1 - intensity)))
            rect = (x0 + c * cw, y0 + r * ch, x0 + (c + 1) * cw - 4, y0 + (r + 1) * ch - 4)
            if _entry_pop(t, .15 + (r + c) * .025) > 0:
                draw.rounded_rectangle(rect, radius=5, fill=tuple(min(255, int(v * pulse)) for v in color), outline=(90, 110, 140), width=1)
                txt = str(int(value))
                tw, th = _text_size(draw, txt, font)
                draw.text((rect[0] + (cw - tw) / 2, rect[1] + (ch - th) / 2), txt, font=font, fill=(248, 250, 252))
    draw.text((x0, y0 + rows * ch + 20), "LOW ACTIVITY", font=font, fill=(148, 163, 184))
    draw.text((x0 + w * .52, y0 + rows * ch + 20), "HIGH ACTIVITY", font=font, fill=(248, 113, 113))
    return img


def render_database_schema_3d(scene: dict, frame: int, fps: float, size: Tuple[int, int]) -> Image.Image:
    img, draw, t, accent = _advanced_canvas(scene, frame, fps, size, "Database Schema 3D", (167, 139, 250))
    w, h = size
    tables = scene.get("tables") or [{"name": "USERS", "fields": ["id", "email"]}, {"name": "ORDERS", "fields": ["id", "user_id"]}, {"name": "EVENTS", "fields": ["id", "type"]}]
    centers = [(w * .28, h * .42), (w * .68, h * .42), (w * .48, h * .68)]
    font = _load_font(None, max(11, int(h * .021)))
    for i, table in enumerate(tables[:3]):
        x, y = centers[i]
        p = _entry_pop(t, .25 + i * .16)
        tw = w * .28
        th = h * .15
        skew = w * .018
        pts = [(x - tw / 2 + skew, y - th / 2 - p * 10), (x + tw / 2 + skew, y - th / 2 - p * 10), (x + tw / 2 - skew, y + th / 2 - p * 10), (x - tw / 2 - skew, y + th / 2 - p * 10)]
        draw.polygon(pts, fill=(25, 25, 54), outline=accent)
        name = str(table.get("name") or "TABLE")
        draw.text((x - draw.textlength(name, font=font) / 2, pts[0][1] + 12), name, font=font, fill=(238, 242, 255))
        fields = [str(f) for f in (table.get("fields") or [])[:3]]
        for fi, field in enumerate(fields):
            draw.text((pts[0][0] + 14, pts[0][1] + 42 + fi * 22), "• " + field, font=font, fill=(148, 163, 184))
        if i:
            px, py = centers[0]
            draw.line((px, py, x, y), fill=tuple(int(c * .32) for c in accent), width=8)
            draw.line((px, py, x, y), fill=accent, width=2)
    return img


def render_security_lock_matrix(scene: dict, frame: int, fps: float, size: Tuple[int, int]) -> Image.Image:
    img, draw, t, accent = _advanced_canvas(scene, frame, fps, size, "Security Lock Matrix", (74, 222, 128))
    w, h = size
    rows = scene.get("rows") or [{"label": "Admin", "read": True, "write": True, "pii": True}, {"label": "Analyst", "read": True, "write": False, "pii": False}, {"label": "Guest", "read": False, "write": False, "pii": False}]
    headers = ["ROLE", "READ", "WRITE", "PII"]
    x0, y0 = w * .10, h * .27
    col_w, row_h = w * .20, h * .105
    font = _load_font(None, max(11, int(h * .022)))
    for ci, head in enumerate(headers):
        draw.text((x0 + ci * col_w, y0), head, font=font, fill=accent)
    for ri, row in enumerate(rows[:5]):
        y = y0 + (ri + 1) * row_h
        draw.line((x0, y + row_h * .72, x0 + col_w * 4, y + row_h * .72), fill=(45, 60, 80), width=2)
        draw.text((x0, y), str(row.get("label") or f"Role {ri + 1}"), font=font, fill=(226, 232, 240))
        for ci, key in enumerate(("read", "write", "pii"), 1):
            allowed = bool(row.get(key))
            col = (74, 222, 128) if allowed else (248, 113, 113)
            symbol = "ALLOW" if allowed else "LOCK"
            draw.rounded_rectangle((x0 + ci * col_w, y - 4, x0 + (ci + 1) * col_w - 14, y + row_h * .56), radius=6, fill=tuple(int(c * .25) for c in col), outline=col, width=2)
            draw.text((x0 + ci * col_w + 12, y + 8), symbol, font=font, fill=col)
    footer = "POLICY ENGINE · REAL-TIME ACCESS CHECK"
    footer_font = _fit_text(draw, footer, w * .80, "", max(10, int(h * .018)))
    draw.text((x0, y0 + (len(rows[:5]) + 1.8) * row_h), footer, font=footer_font, fill=(148, 163, 184))
    return img


# Advanced 3D visual family ----------------------------------------------------
def _box3(draw, x, y, w, h, skew, label, font, color):
    pts=[(x-w/2+skew,y-h/2),(x+w/2+skew,y-h/2),(x+w/2-skew,y+h/2),(x-w/2-skew,y+h/2)]
    draw.polygon(pts,fill=tuple(int(c*.28) for c in color),outline=color)
    bb=draw.textbbox((0,0),label,font=font); draw.text((x-(bb[2]-bb[0])/2,y-(bb[3]-bb[1])/2),label,font=font,fill=(238,242,255))
    return pts


def render_3d_pipeline_flow(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"3D Pipeline Flow",(56,189,248)); w,h=size; f=_load_font(None,max(10,int(h*.021)))
    # Controls are scene-level values so they work from the editor, AI Director
    # JSON, and direct renderer calls without changing the renderer contract.
    camera_angle=max(-45.0,min(45.0,float(scene.get("camera_angle",0.0) or 0.0)))
    light_intensity=max(0.15,min(2.0,float(scene.get("lighting_intensity",1.0) or 1.0)))
    light_angle=math.radians(float(scene.get("lighting_angle",35.0) or 35.0)%360.0)
    camera_skew=w*.025*(1.0+abs(camera_angle)/35.0)
    labels=[str(x.get("label") if isinstance(x,dict) else x) for x in (scene.get("stages") or ["INGEST","STREAM","PROCESS","SERVE"])[:5]]; y=h*.48; gap=w*.18
    for i,label in enumerate(labels):
        x=w*.14+i*gap; y_i=y+(i-len(labels)/2)*math.sin(math.radians(camera_angle))*h*.045
        shade=max(.18,min(.72,.28*light_intensity*(.72+.28*math.cos(light_angle-i*.55))))
        face=tuple(max(0,min(255,int(c*shade/.28))) for c in a)
        _box3(d,x,y_i,w*.18,h*.12,camera_skew,label,f,face)
        if i<len(labels)-1:
            nx=x+gap; y_n=y+(i+1-len(labels)/2)*math.sin(math.radians(camera_angle))*h*.045; d.line((x+w*.09,y_i,nx-w*.09,y_n),fill=a,width=3); q=(t*.6+i*.23)%1; px=x+w*.09+(nx-x-w*.18)*q; py=y_i+(y_n-y_i)*q; d.ellipse((px-6,py-6,px+6,py+6),fill=(238,242,255))
    meta=_load_font(None,max(9,int(h*.016))); d.text((w*.10,h*.80),f"CAM {camera_angle:+.0f}°  ·  LIGHT {light_intensity:.1f}  ·  AZ {math.degrees(light_angle):.0f}°",font=meta,fill=(148,163,184))
    return img


def render_3d_database_explorer(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"3D Database Explorer",(167,139,250)); w,h=size; f=_load_font(None,max(10,int(h*.02))); tables=scene.get("tables") or [{"name":"USERS"},{"name":"ORDERS"},{"name":"EVENTS"}]; centers=[(w*.28,h*.38),(w*.72,h*.38),(w*.50,h*.68)]
    for i,table in enumerate(tables[:3]):
        x,y=centers[i]; pts=_box3(d,x,y,w*.29,h*.16,w*.025,str(table.get("name") or "TABLE"),f,a); small=_load_font(None,max(9,int(h*.016)))
        for j,field in enumerate((table.get("fields") or ["id","key"])[:3]): d.text((pts[0][0]+10,pts[0][1]+24+j*18),str(field),font=small,fill=(148,163,184))
        if i: d.line((centers[0][0],centers[0][1],x,y),fill=a,width=2)
    return img


def render_isometric_3d_architecture(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"Isometric 3D Architecture",(74,222,128)); w,h=size; f=_load_font(None,max(10,int(h*.021))); layers=scene.get("layers") or ["CLIENT","API","SERVICES","DATA"]
    for i,label in enumerate(layers[:5]):
        x=w*.50+(i%2-.5)*w*.25; y=h*.34+i*h*.10; _box3(d,x,y,w*.36,h*.085,w*.03,str(label),f,a)
        if i: d.line((x,y-h*.055,x-w*.10,y-h*.10),fill=a,width=2)
    return img


def render_holographic_terminal(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"Holographic Terminal",(34,211,238)); w,h=size; f=_load_font(None,max(11,int(h*.022))); x0,y0,x1,y1=w*.10,h*.25,w*.90,h*.75
    d.rounded_rectangle((x0,y0,x1,y1),radius=18,fill=(8,28,42),outline=a,width=3); lines=scene.get("lines") or ["> initialize_hologram()","scan services...","STATUS: ONLINE"]; count=max(1,int(max(0,t-.2)*42))
    for i,line in enumerate(lines[:7]): d.text((x0+20,y0+h*(.11+i*.065)),str(line)[:max(0,count-i*12)],font=f,fill=a if i==0 else (226,232,240))
    return img


def render_3d_security_command_center(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"3D Security Command Center",(248,113,113)); w,h=size; cx,cy=w*.5,h*.52; f=_load_font(None,max(10,int(h*.019))); d.ellipse((cx-w*.17,cy-w*.17,cx+w*.17,cy+w*.17),outline=a,width=3); d.ellipse((cx-w*.09,cy-w*.09,cx+w*.09,cy+w*.09),outline=(251,191,36),width=3)
    labels=scene.get("alerts") or ["THREAT","IAM","PII","AUDIT"]; pos=[(w*.2,h*.35),(w*.8,h*.35),(w*.2,h*.7),(w*.8,h*.7)]
    for label,(x,y) in zip(labels[:4],pos): d.line((cx,cy,x,y),fill=tuple(int(c*.35) for c in a),width=3); d.ellipse((x-14,y-14,x+14,y+14),fill=tuple(int(c*.35) for c in a),outline=a); d.text((x-28,y+22),str(label),font=f,fill=(226,232,240))
    return img


def render_orbiting_3d_system(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"Orbiting 3D System",(251,191,36)); w,h=size; cx,cy=w*.5,h*.53; f=_load_font(None,max(10,int(h*.019))); d.ellipse((cx-w*.24,cy-h*.12,cx+w*.24,cy+h*.12),outline=a,width=3); d.ellipse((cx-w*.15,cy-h*.20,cx+w*.15,cy+h*.20),outline=tuple(int(c*.45) for c in a),width=3); d.ellipse((cx-25,cy-25,cx+25,cy+25),fill=tuple(int(c*.45) for c in a),outline=a)
    nodes=scene.get("nodes") or ["API","AUTH","DATA","AI","EDGE"]
    for i,node in enumerate(nodes[:7]):
        ang=t*.9+i*2*math.pi/max(1,len(nodes)); x=cx+w*.30*math.cos(ang); y=cy+h*.25*math.sin(ang); d.line((cx,cy,x,y),fill=tuple(int(c*.25) for c in a),width=2); d.ellipse((x-9,y-9,x+9,y+9),fill=a); d.text((x-25,y+14),str(node),font=f,fill=(226,232,240))
    return img


def render_3d_git_universe(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"3D Git Universe",(168,85,247)); w,h=size; cx,cy=w*.5,h*.54; f=_load_font(None,max(10,int(h*.019))); d.ellipse((cx-30,cy-30,cx+30,cy+30),fill=a,outline=(238,242,255),width=2); branches=scene.get("branches") or ["main","feature","release","hotfix"]
    for i,label in enumerate(branches[:5]):
        ang=-math.pi/2+i*2*math.pi/max(1,len(branches)); ex,ey=cx+w*.30*math.cos(ang),cy+h*.25*math.sin(ang); d.line((cx,cy,ex,ey),fill=tuple(int(c*.4) for c in a),width=3)
        for j in range(3): q=(t*.5+j*.25+i*.1)%1; x=cx+(ex-cx)*q; y=cy+(ey-cy)*q; d.ellipse((x-7,y-7,x+7,y+7),fill=a)
        d.text((ex-28,ey+12),str(label.get("label") if isinstance(label,dict) else label),font=f,fill=(226,232,240))
    return img


def render_split_screen_3d_compare(scene: dict, frame: int, fps: float, size: Tuple[int,int]) -> Image.Image:
    img,d,t,a=_advanced_canvas(scene,frame,fps,size,"Split Screen 3D Compare",(56,189,248)); w,h=size; mid=w*.5; f=_load_font(None,max(10,int(h*.021))); d.line((mid,h*.25,mid,h*.78),fill=(148,163,184),width=2)
    for side,title,col in ((.27,scene.get("left_title") or "BEFORE",(248,113,113)),(.73,scene.get("right_title") or "AFTER",(74,222,128))):
        x=w*side; d.text((x-d.textlength(str(title),font=f)/2,h*.28),str(title),font=f,fill=col)
        for i in range(3): _box3(d,x,h*(.40+i*.11),w*.28*(.72 if side<.5 else .92),h*.075,w*.025,f"LAYER {i+1}",f,col)
    d.text((mid-12,h*.49),"→",font=_load_font(None,max(24,int(h*.05))),fill=a); return img
