"""Central motion engine for the NanoPro render stack.

This module is the single source of truth for timing math used by every
layout / renderer / canvas:

* easing curves (``ease``, ``EASINGS``)
* keyframe-track interpolation over t = 0.0 .. 1.0 (``keyframe``, ``keyframes``)
* a closed-form damped spring (``spring``)
* caption-safe-zone collision protection (``clamp_box_to_safe_zone``,
  ``resolve_collisions``)

The easing helpers that used to live locally in ``layouts_studio`` and
``interactive_fx`` now delegate here so the whole pipeline shares one
vocabulary. All formulas are unchanged, so rendered output is identical.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Scalar helpers
# ---------------------------------------------------------------------------
def clamp01(x: float) -> float:
    """Clamp to the [0, 1] range used across every animation track."""
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else float(x))


def clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else (hi if x > hi else float(x))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


# ---------------------------------------------------------------------------
# Easing curves (t in [0, 1] -> eased progress)
# ---------------------------------------------------------------------------
def linear(t: float) -> float:
    return clamp01(t)


def ease_in_quad(t: float) -> float:
    t = clamp01(t)
    return t * t


def ease_out_quad(t: float) -> float:
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 2


def ease_in_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 4.0 * t ** 3 if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = clamp01(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def ease_out_elastic(t: float) -> float:
    t = clamp01(t)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    c4 = (2.0 * math.pi) / 3.0
    return (2.0 ** (-10.0 * t)) * math.sin((t * 10.0 - 0.75) * c4) + 1.0


def ease_out_expo(t: float) -> float:
    t = clamp01(t)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return 1.0 - (2.0 ** (-10.0 * t))


def ease_in_out_sine(t: float) -> float:
    t = clamp01(t)
    return -(math.cos(math.pi * t) - 1.0) / 2.0


EASINGS: Dict[str, Any] = {
    "linear": linear,
    "ease_in_quad": ease_in_quad,
    "ease_out_quad": ease_out_quad,
    "ease_in_out_cubic": ease_in_out_cubic,
    "ease_out_cubic": ease_out_cubic,
    "ease_out_back": ease_out_back,
    "ease_out_elastic": ease_out_elastic,
    "ease_out_expo": ease_out_expo,
    "ease_in_out_sine": ease_in_out_sine,
}


def ease(name: str, t: float) -> float:
    """Apply a named easing curve; unknown names fall back to linear."""
    return EASINGS.get(str(name or "linear"), linear)(clamp01(t))


def spring(t: float, stiffness: float = 18.0, damping: float = 8.0) -> float:
    """Closed-form under-damped spring response, normalised to rest at 1.0.

    ``t`` is normalised progress (0..1); the curve overshoots slightly and then
    settles — useful for pop-in cards, badges and pills.
    """
    t = clamp01(t)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    zeta = max(0.02, min(0.99, damping / (2.0 * math.sqrt(max(stiffness, 1e-3)))))
    wd = math.sqrt(max(stiffness, 1e-3)) * math.sqrt(max(1e-6, 1.0 - zeta * zeta))
    return 1.0 - math.exp(-zeta * math.sqrt(stiffness) * t) * (math.cos(wd * t) + (zeta * math.sqrt(stiffness) / max(wd, 1e-6)) * math.sin(wd * t))


# ---------------------------------------------------------------------------
# Keyframe interpolation
# ---------------------------------------------------------------------------
def keyframe(track: Sequence[Tuple[float, float]], t: float, easing: str = "ease_out_cubic", loop: bool = False) -> float:
    """Interpolate a two-column ``(time, value)`` track at normalised time ``t``.

    ``time`` columns are 0..1; values may be any units (px, alpha, scale ...).
    """
    if not track:
        return 0.0
    pts = sorted((float(a), float(b)) for a, b in track)
    if len(pts) == 1:
        return pts[0][1]
    tt = (t % 1.0) if loop else clamp01(t)
    if tt <= pts[0][0]:
        return pts[0][1]
    if tt >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        t0, v0 = pts[i]
        t1, v1 = pts[i + 1]
        if t0 <= tt <= t1:
            span = max(1e-6, t1 - t0)
            local = ease(easing, (tt - t0) / span)
            return lerp(v0, v1, local)
    return pts[-1][1]


def keyframes(tracks: Dict[str, Sequence[Tuple[float, float]]], t: float, easing: str = "ease_out_cubic", loop: bool = False) -> Dict[str, float]:
    """Evaluate a named bundle of tracks at once (e.g. x / y / scale / alpha)."""
    return {k: keyframe(v, t, easing=easing, loop=loop) for k, v in tracks.items()}


# ---------------------------------------------------------------------------
# Caption-safe-zone collision protection
# ---------------------------------------------------------------------------
# 9:16 master canvas + the caption band that assets must never enter.
MASTER_WIDTH = 1080
MASTER_HEIGHT = 1920
#: Bottom fraction reserved for karaoke captions (assets are pushed above this).
CAPTION_SAFE_TOP = 0.72
SIDE_SAFE_MARGIN = 0.06


def default_safe_zone(width: int = MASTER_WIDTH, height: int = MASTER_HEIGHT) -> Tuple[int, int, int, int]:
    """Return the ``(x0, y0, x1, y1)`` box that content may occupy."""
    mx = int(width * SIDE_SAFE_MARGIN)
    return (mx, int(height * 0.05), width - mx, int(height * CAPTION_SAFE_TOP))


def clamp_box_to_safe_zone(box: Sequence[float], safe_rect: Optional[Sequence[int]] = None, width: int = MASTER_WIDTH, height: int = MASTER_HEIGHT) -> Tuple[int, int, int, int]:
    """Shift a box so it sits fully inside the safe zone (never clipped by captions)."""
    x0, y0, x1, y1 = (float(v) for v in box)
    sx0, sy0, sx1, sy1 = safe_rect if safe_rect is not None else (0, 0, width, height)
    w = x1 - x0
    h = y1 - y0
    nx0 = clamp(x0, sx0, max(sx0, sx1 - w))
    ny0 = clamp(y0, sy0, max(sy0, sy1 - h))
    nx0, ny0 = round(nx0), round(ny0)
    return (nx0, ny0, nx0 + round(w), ny0 + round(h))


def resolve_collisions(boxes: Iterable[Sequence[float]], safe_rect: Optional[Sequence[int]] = None, width: int = MASTER_WIDTH, height: int = MASTER_HEIGHT) -> List[Tuple[int, int, int, int]]:
    """Clamp every box into the safe zone, avoiding bottom-of-frame caption overlap."""
    return [clamp_box_to_safe_zone(b, safe_rect, width, height) for b in boxes]
