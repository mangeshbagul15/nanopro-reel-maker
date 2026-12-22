"""Shared Premium Studio Look-Dev tokens, physics curves, and safe zones.

Centralizes the industrial-design visual language across Blender 5.3 EEVEE,
Radial Camera Universe, Living Vector Diagrams, and Studio Templates:
  - 3-tier neutral obsidian surfaces (70%+ calm negative space)
  - Physical materials: brushed anodized aluminum, dark smoked glass, matte ceramic
  - Restrained single-accent budget (zero rainbow neon spam)
  - Real damped spring physics & micro camera inertia
  - Optical typography (Devanagari + Latin balance, tabular numerals)
  - 9:16 Reels/Shorts safe-zone margins
"""
from __future__ import annotations

from typing import Dict

# ---------------------------------------------------------------------------
# 3-tier neutral obsidian surface hierarchy (Linear / Apple / Stripe grade)
# ---------------------------------------------------------------------------
SURFACES: Dict[str, str] = {
    "void": "#06080d",           # Level 0 — calm 70% dark negative space
    "slab": "#0c1119",           # Level 1 — dark smoked glass slab
    "bezel": "#131b27",          # Level 2 — elevated machined bezel
    "hairline": "rgba(226,232,240,0.11)",
    "hairline_strong": "rgba(226,232,240,0.20)",
    "specular_top": "rgba(255,255,255,0.13)",
    "text_primary": "#f1f5f9",
    "text_secondary": "#94a3b8",
    "text_muted": "#64748b",
}

# 9:16 Reels / Shorts safe-zone buffers (1080x1920 reference)
SAFE_ZONES_1080: Dict[str, int] = {
    "top_header_px": 78,         # Clear of notch / status bar / watermark
    "side_margin_px": 64,        # Precision side gutter
    "right_rail_px": 116,        # Clear of Instagram Like/Comment/Share icons
    "bottom_caption_px": 400,    # Clear of burned word-sync captions + UI chrome
}

# Optical typography CSS fragment (Devanagari + Latin + tabular numerals)
OPTICAL_TYPE_CSS: str = """
  .tabular { font-variant-numeric: tabular-nums lining-nums; }
  .hairline-card {
    background: linear-gradient(180deg, rgba(19,27,39,0.86) 0%, rgba(11,15,23,0.92) 100%);
    border: 1px solid rgba(226,232,240,0.12);
    box-shadow:
      inset 0 1px 0 rgba(255,255,255,0.12),
      0 24px 60px rgba(0,0,0,0.58),
      0 2px 6px rgba(0,0,0,0.42);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
  }
  .reg-tick {
    position: absolute; width: 10px; height: 10px; pointer-events: none;
    border-color: rgba(226,232,240,0.22); border-style: solid; border-width: 0;
  }
  .reg-tl { top: 28px; left: 28px; border-top-width: 1px; border-left-width: 1px; }
  .reg-tr { top: 28px; right: 28px; border-top-width: 1px; border-right-width: 1px; }
  .reg-bl { bottom: 28px; left: 28px; border-bottom-width: 1px; border-left-width: 1px; }
  .reg-br { bottom: 28px; right: 28px; border-bottom-width: 1px; border-right-width: 1px; }
"""

# Shared JS damped spring physics helpers (overdamped / crisp detent feel)
SPRING_PHYSICS_JS: str = """
function springSettle(t, stiffness = 7.2, damping = 5.4) {
  const x = Math.max(0, Math.min(1, t));
  if (x === 0 || x === 1) return x;
  return 1 - Math.exp(-damping * x) * Math.cos(stiffness * x);
}
function smoothOut(t) {
  const x = Math.max(0, Math.min(1, t));
  return 1 - Math.pow(1 - x, 3.2);
}
function easeInOutQuart(t) {
  const x = Math.max(0, Math.min(1, t));
  return x < 0.5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2;
}
"""
