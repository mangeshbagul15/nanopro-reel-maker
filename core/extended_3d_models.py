"""Six non-overlapping, topic-agnostic 3D visual models for NanoPro 8502."""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence, Tuple
from PIL import Image, ImageDraw, ImageFont

MODEL_IDS = (
    "3d_human_in_loop_review", "3d_uncertainty_confidence_field",
    "3d_time_series_anomaly_river", "3d_policy_simulation_matrix",
    "3d_spatial_route_map", "3d_resource_lifecycle",
)
MODEL_LABELS = {
    "3d_human_in_loop_review": "3D Human-in-the-Loop Review",
    "3d_uncertainty_confidence_field": "3D Uncertainty / Confidence Field",
    "3d_time_series_anomaly_river": "3D Time-Series Anomaly River",
    "3d_policy_simulation_matrix": "3D Policy Simulation Matrix",
    "3d_spatial_route_map": "3D Spatial Route Map",
    "3d_resource_lifecycle": "3D Resource Lifecycle",
}
PALETTES = {
    MODEL_IDS[0]: (56, 189, 248), MODEL_IDS[1]: (167, 139, 250),
    MODEL_IDS[2]: (34, 211, 153), MODEL_IDS[3]: (251, 191, 36),
    MODEL_IDS[4]: (244, 114, 182), MODEL_IDS[5]: (251, 146, 60),
}


def _font(size: int, bold: bool = False):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        try: return ImageFont.truetype(path, max(10, size))
        except OSError: pass
    return ImageFont.load_default()


def _safe(value: Any, limit: int = 44, fallback: str = "Step") -> str:
    text = " ".join(str(value or "").split())
    text = "".join(c for c in text if ("\x20" <= c <= "\x7e") or ("\u0900" <= c <= "\u097f"))
    return (text[:limit].rstrip() or fallback)


def _items(scene: Mapping[str, Any]) -> list[str]:
    raw = scene.get("steps") or scene.get("blocks") or scene.get("nodes") or scene.get("items") or []
    if not isinstance(raw, list): raw = [raw]
    values = []
    for item in raw[:6]:
        values.append(_safe(item.get("label") if isinstance(item, Mapping) else item, 22, f"Step {len(values)+1}"))
    return values or [_safe(scene.get("title") or scene.get("topic"), 22, "Input"), "Decision", "Result"]


def _smooth_phase(frame: int, fps: float, scene: Mapping[str, Any]) -> float:
    """Use a looped smoothstep clock so camera and objects ease rather than snap."""
    period = max(1.0, float(scene.get("motion_period_sec") or 3.6) * max(1.0, float(fps)))
    raw = (float(frame) % period) / period
    return 0.5 - 0.5 * math.cos(raw * math.tau)


def _focus(scene: Mapping[str, Any], items: Sequence[str], width: int, height: int) -> tuple[float, float, int]:
    """Resolve a topic/beat-derived focus point without requiring a topic catalog."""
    active = scene.get("_active_step", scene.get("active_step", 0))
    try: active_index = max(0, min(len(items) - 1, int(active)))
    except (TypeError, ValueError): active_index = 0
    coords = scene.get("focus_coordinates") if isinstance(scene.get("focus_coordinates"), Mapping) else {}
    x = float(coords.get("x", 0.22 + 0.56 * (active_index / max(1, len(items) - 1))))
    y = float(coords.get("y", 0.48))
    return max(.12, min(.88, x)) * width, max(.28, min(.70, y)) * height, active_index


def _depth_overlay(d: ImageDraw.ImageDraw, width: int, height: int, accent: tuple[int, int, int], phase: float, focus: tuple[float, float]) -> None:
    """Perspective floor, depth rails and a soft focus reticle for cinematic camera motion."""
    fx, fy = focus
    horizon = int(height * .34)
    for i in range(8):
        x = int(width * (0.08 + i * .12 + .012 * math.sin(phase * math.tau + i)))
        d.line((width // 2, horizon, x, height - 245), fill=(*accent, 24), width=2)
    for i in range(5):
        yy = int(horizon + (height - 260 - horizon) * ((i + .4 + phase * .18) / 5.2))
        d.line((70, yy, width - 70, yy), fill=(*accent, 18), width=2)
    radius = int(width * (.09 + .012 * math.sin(phase * math.tau)))
    d.ellipse((fx-radius, fy-radius, fx+radius, fy+radius), outline=(*accent, 105), width=3)
    d.ellipse((fx-5, fy-5, fx+5, fy+5), fill=(*accent, 190))


def _base(scene: Mapping[str, Any], frame: int, size: Tuple[int, int], model: str):
    w, h = size; accent = PALETTES[model]
    image = Image.new("RGB", (w, h), (7, 11, 20)); d = ImageDraw.Draw(image, "RGBA")
    for y in range(h):
        t = y / max(1, h - 1); c = tuple(int((7, 11, 20)[i] * (1-t) + (11, 18, 32)[i] * t) for i in range(3))
        d.line((0, y, w, y), fill=(*c, 255))
    phase = _smooth_phase(frame, 30.0, scene)
    focus_x, focus_y, _ = _focus(scene, _items(scene), w, h)
    drift = int(w * .018 * math.sin(phase * math.tau))
    for x in range(64 + drift, w - 64, max(60, w // 8)): d.line((x, 120, x + drift // 2, h - 200), fill=(120, 150, 190, 18))
    for y in range(120, h - 200, max(60, w // 8)): d.line((64, y, w - 64, y), fill=(120, 150, 190, 18))
    _depth_overlay(d, w, h, accent, phase, (focus_x, focus_y))
    d.text((64, 110), "@MangeshDataAI", font=_font(max(18, w // 34), True), fill=(235, 241, 255, 240))
    d.text((64, 175), _safe(scene.get("title") or scene.get("topic"), 54, MODEL_LABELS[model]), font=_font(max(23, w // 24), True), fill=(248, 250, 252, 255))
    return image, d, accent, _items(scene)


def _node(d, x, y, r, accent, label, active=False):
    d.ellipse((x-r+10, y+r-2, x+r+22, y+r+22), fill=(0, 0, 0, 75))
    d.ellipse((x-r-8, y-r-8, x+r+8, y+r+8), fill=(*accent, 34 if active else 18))
    d.ellipse((x-r, y-r, x+r, y+r), fill=(15, 27, 46, 245), outline=(*accent, 235 if active else 120), width=4)
    d.arc((x-r+7, y-r+7, x+r-7, y+r-7), 205, 320, fill=(255, 255, 255, 115), width=max(2, r // 12))
    d.text((x, y), label, anchor="mm", font=_font(max(11, r // 3), True), fill=(242, 247, 255, 245))


def _footer(d, scene, accent, model, h):
    label = _safe(scene.get("narration") or scene.get("subtitle") or MODEL_LABELS[model], 104)
    d.rounded_rectangle((64, h-190, 1016, h-82), radius=24, fill=(*accent, 28), outline=(*accent, 140), width=2)
    d.text((88, h-136), label, font=_font(19), fill=(218, 228, 243, 245))


def render_extended(scene: Mapping[str, Any], frame: int, fps: float, size: Tuple[int, int], model: str) -> Image.Image:
    image, d, accent, items = _base(scene, frame, size, model); w, h = size; n = len(items)
    phase = _smooth_phase(frame, fps, scene)
    _focus_x, _focus_y, active_index = _focus(scene, items, w, h)
    if model == "3d_human_in_loop_review":
        xs = [150, 390, 660, 930]; labels = (items + ["Review", "Approve", "Output"])[:4]
        for a, b in zip(xs, xs[1:]): d.line((a+62, 610, b-62, 610), fill=(*accent, 180), width=8)
        for i, x in enumerate(xs): _node(d, x, 610, 62, accent, labels[i][:10], i == active_index or i == int(phase*4)%4)
        d.line((660, 673, 660, 760), fill=(*accent, 180), width=6); d.rounded_rectangle((560, 760, 760, 830), 24, fill=(*accent, 48), outline=(*accent, 200), width=3); d.text((660,795), "HUMAN GATE", anchor="mm", font=_font(19, True), fill="white")
    elif model == "3d_uncertainty_confidence_field":
        for i in range(9):
            x = 110 + i*105; height = 90 + int(180 * (0.5 + 0.5*math.sin(i*.9+phase*6)))
            d.rounded_rectangle((x, 760-height, x+62, 760), 18, fill=(*accent, 55), outline=(*accent, 170), width=3)
            d.ellipse((x+18, 760-height-12, x+44, 760-height+14), fill=(*accent, 235))
        d.line((100, 760, 970, 760), fill=(230, 240, 250, 110), width=3); d.text((100, 430), "CONFIDENCE FIELD", font=_font(19, True), fill=(*accent, 235))
    elif model == "3d_time_series_anomaly_river":
        pts = []
        for i in range(13):
            x = 90+i*72; y = 650-int(100*math.sin(i*.72+phase*5))-int(32*math.sin(i*2.1)); pts.append((x,y))
        d.line(pts, fill=(*accent, 240), width=9, joint="curve")
        for i, (x,y) in enumerate(pts):
            anomaly = i in (4, 9); d.ellipse((x-16,y-16,x+16,y+16), fill=(248,113,113,230) if anomaly else (*accent,220));
            if anomaly: d.text((x,y-42), "ANOMALY", anchor="mm", font=_font(13, True), fill=(255,180,180,240))
        d.text((90, 430), "TIME → SIGNAL → DRIFT", font=_font(19, True), fill=(*accent, 235))
    elif model == "3d_policy_simulation_matrix":
        for r in range(3):
            for c in range(4):
                x,y=110+c*220,470+r*115; allowed=(r+c+int(phase*4))%3 != 0
                d.rounded_rectangle((x,y,x+150,y+74), 16, fill=(*accent, 42 if allowed else 20), outline=(*accent, 200 if allowed else 90), width=3)
                d.text((x+75,y+37), _safe(items[(r+c)%n], 13), anchor="mm", font=_font(13, True), fill="white")
                d.text((x+142,y+12), "ALLOW" if allowed else "DENY", anchor="ra", font=_font(10, True), fill=(120,240,180,230) if allowed else (255,130,130,230))
        d.text((110, 405), "POLICY × CONTEXT × OUTCOME", font=_font(19, True), fill=(*accent, 235))
    elif model == "3d_spatial_route_map":
        points=[(150,700),(360,510),(560,680),(770,460),(930,640)]
        for a,b in zip(points,points[1:]): d.line((a,b), fill=(*accent,190), width=7)
        for i,(x,y) in enumerate(points): _node(d,x,y,42,accent,items[i%n][:8],i==active_index or i==int(phase*5)%5)
        d.text((110, 400), "ORIGIN · ROUTE · DESTINATION", font=_font(19, True), fill=(*accent,235))
    else:  # resource lifecycle
        states=(items+["Active","Degraded","Retired"])[:5]
        for i,label in enumerate(states):
            x=120+i*205; y=620+int(38*math.sin(i+phase*math.tau)); _node(d,x,y,55,accent,label[:9],i==active_index or i==int(phase*5)%5)
            if i < len(states)-1: d.line((x+58,y,x+145,y), fill=(*accent,180), width=7)
        d.text((110, 405), "PROVISION → ACTIVE → RETIRE", font=_font(19, True), fill=(*accent,235))
    _footer(d, scene, accent, model, h)
    return image


def make_renderer(model: str):
    return lambda scene, frame, fps, size: render_extended(scene, frame, fps, size, model)

RENDERERS = {model: make_renderer(model) for model in MODEL_IDS}
for _model, _renderer in RENDERERS.items():
    globals()[f"render_{_model}"] = _renderer
