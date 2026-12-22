"""Radial Infinite-Canvas Camera Engine (Ref5-style zoom/pan hub & spoke universe).

Instead of cutting between disconnected flat slides, the entire reel lives on
ONE giant infinite 2D dot-grid canvas:
  - Central glowing Topic Hub
  - N color-coded radial spoke branches (one per AI scene/pillar, evenly
    distributed around 360 degrees) with numbered badges and glowing icons
  - Sub-nodes + faint frosted mini UI preview cards branching off every node
  - Smooth camera flight:
      * Hook (scene 1)     -> zoomed-out full hub overview
      * Middle scenes      -> zooms IN (scale ~1.58) onto Branch #i, cross-fades
                              the ambient radial spotlight aura to Branch #i's
                              vibrant neon color, and reveals its sub-nodes
      * Final scene (last) -> zooms all the way BACK OUT showing the entire
                              completed glowing architecture universe!

100% programmatic HTML/CSS/SVG — zero hardcoded topic labels, zero static
images, zero copyright risk. Works for ANY topic with 3-8 AI scenes.
"""
from __future__ import annotations

import json
import math
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple


# High-contrast studio neon branch spectrum (colors only — zero topic strings)
_BRANCH_COLORS: List[str] = [
    "#38bdf8",  # cyan-blue
    "#f59e0b",  # amber-gold
    "#a855f7",  # violet
    "#ec4899",  # magenta-pink
    "#10b981",  # emerald
    "#fb7185",  # coral-rose
    "#22d3ee",  # bright teal
    "#818cf8",  # indigo
]


def _clean(v: Any, limit: int = 34) -> str:
    return " ".join(str(v or "").replace("\r", " ").replace("\n", " ").split())[:limit]


def _icon_svg(kind: str, color: str) -> str:
    k = kind.lower()
    if any(w in k for w in ("search", "discover", "query", "scan", "bronze", "raw", "read")):
        return f'<circle cx="22" cy="22" r="10" stroke="{color}" stroke-width="3.5" fill="none"/><line x1="30" y1="30" x2="39" y2="39" stroke="{color}" stroke-width="3.5" stroke-linecap="round"/>'
    if any(w in k for w in ("check", "verify", "approve", "audit", "security", "pii", "iam", "lock", "gold")):
        return f'<path d="M24 8 L38 14 L36 28 L24 40 L12 28 L10 14 Z" stroke="{color}" stroke-width="3.2" fill="none"/><path d="M17 24 L22 29 L31 19" stroke="{color}" stroke-width="3.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    if any(w in k for w in ("video", "render", "stream", "play", "event", "trigger", "lambda", "flow")):
        return f'<rect x="8" y="13" width="22" height="22" rx="5" stroke="{color}" stroke-width="3.2" fill="none"/><path d="M30 20 L40 14 L40 34 L30 28 Z" stroke="{color}" stroke-width="3.2" fill="none" stroke-linejoin="round"/>'
    if any(w in k for w in ("upload", "deploy", "publish", "sync", "export", "push", "s3", "bucket")):
        return f'<path d="M12 30 A10 10 0 0 1 16 12 A13 13 0 0 1 38 18 A8 8 0 0 1 36 30 Z" stroke="{color}" stroke-width="3" fill="none"/><path d="M24 34 L24 20 M19 25 L24 20 L29 25" stroke="{color}" stroke-width="3.2" fill="none" stroke-linecap="round"/>'
    if any(w in k for w in ("edit", "cut", "code", "transform", "clean", "silver", "etl", "spark", "sql")):
        return f'<path d="M17 16 L9 24 L17 32 M31 16 L39 24 L31 32 M27 12 L21 36" stroke="{color}" stroke-width="3.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    if any(w in k for w in ("cost", "metric", "chart", "bench", "scale", "tier", "price", "lifecycle")):
        return f'<rect x="10" y="26" width="6" height="12" rx="2" fill="{color}"/><rect x="21" y="16" width="6" height="22" rx="2" fill="{color}"/><rect x="32" y="10" width="6" height="28" rx="2" fill="{color}"/>'
    if any(w in k for w in ("compare", "vs", "eye", "monitor", "analysis", "iceberg", "parquet")):
        return f'<path d="M6 24 Q24 9 42 24 Q24 39 6 24 Z" stroke="{color}" stroke-width="3.2" fill="none"/><circle cx="24" cy="24" r="6" fill="{color}"/>'
    return f'<polygon points="24,8 38,16 38,32 24,40 10,32 10,16" stroke="{color}" stroke-width="3.2" fill="none"/><circle cx="24" cy="24" r="5" fill="{color}"/>'


def build_radial_universe_html(
    topic: str,
    scenes: List[Mapping[str, Any]],
    active_scene_idx: int = 1,
    *,
    width: int = 1080,
    height: int = 1920,
    center_label: str = "",
) -> str:
    """Build ONE giant radial mind-map canvas focused on ``active_scene_idx``.

    - ``active_scene_idx == 1``: zoomed-out overview of the entire radial hub
    - ``2 <= active_scene_idx < total``: smoothly zooms onto Branch ``i`` with
      its color aura & sub-nodes revealed
    - ``active_scene_idx == total``: smoothly zooms back OUT revealing all
      completed branches glowing together!
    """
    total = max(1, len(scenes))
    hub_lbl = _clean(center_label or topic.split("—")[0].split(":")[0].split("?")[0], 20)
    top_headline = _clean(topic.split("—")[0].split("?")[0], 38).upper()

    # Build branch nodes strictly from the real AI scenes (skip hook/outro if > 4 scenes)
    branch_sources = list(scenes[1:-1]) if len(scenes) >= 5 else list(scenes)
    branch_sources = branch_sources[:6]
    n_branches = max(1, len(branch_sources))

    # Map scene_idx (1-based) -> focused branch index (0-based), or None for overview
    if active_scene_idx <= 1:
        focus_branch = None
        is_outro = False
    elif active_scene_idx >= total and len(scenes) >= 4:
        focus_branch = None
        is_outro = True
    else:
        raw_bi = (active_scene_idx - 2) if len(scenes) >= 5 else (active_scene_idx - 1)
        focus_branch = max(0, min(n_branches - 1, raw_bi))
        is_outro = False

    CX, CY = 1200.0, 1200.0
    SPOKE_R = 490.0
    SUB_R = 290.0

    branches: List[Dict[str, Any]] = []
    for bi, sc in enumerate(branch_sources):
        vd = sc.get("visual_data") if isinstance(sc.get("visual_data"), Mapping) else {}
        col = _BRANCH_COLORS[bi % len(_BRANCH_COLORS)]
        ang = -math.pi / 2.0 + (bi / n_branches) * math.pi * 2.0
        bx = CX + math.cos(ang) * SPOKE_R
        by = CY + math.sin(ang) * SPOKE_R
        btitle = _clean(vd.get("title") or sc.get("title") or f"Step {bi+1}", 24)
        sub_raw = [
            _clean(b.get("label") if isinstance(b, Mapping) else b, 20)
            for b in (vd.get("blocks") or [])[:3]
            if _clean(b.get("label") if isinstance(b, Mapping) else b, 20)
        ]
        subs: List[Dict[str, Any]] = []
        spread = 0.72
        for si, slbl in enumerate(sub_raw):
            sa = ang + (si - (len(sub_raw) - 1) / 2.0) * spread
            sx = bx + math.cos(sa) * SUB_R
            sy = by + math.sin(sa) * SUB_R
            subs.append({"label": slbl, "x": round(sx, 1), "y": round(sy, 1)})
        branches.append({
            "idx": bi + 1,
            "title": btitle,
            "color": col,
            "x": round(bx, 1),
            "y": round(by, 1),
            "ang": round(ang, 4),
            "icon": _icon_svg(f"{btitle} {sc.get('role') or ''}", col),
            "subs": subs,
        })

    # Active metadata for top badge + spotlight aura
    if focus_branch is not None:
        fb = branches[focus_branch]
        badge_txt = f"{fb['idx']:02d} / {n_branches:02d} · {fb['title'].upper()}"
        badge_col = fb["color"]
        target_x, target_y, target_scale = fb["x"], fb["y"], 1.18
        prev_x, prev_y, prev_scale = (
            (branches[focus_branch - 1]["x"], branches[focus_branch - 1]["y"], 1.18)
            if focus_branch > 0
            else (CX, CY, 0.78)
        )
    elif is_outro:
        badge_txt = f"COMPLETE · {n_branches} CONNECTED LAYERS"
        badge_col = "#f97316"
        target_x, target_y, target_scale = CX, CY, 0.68
        prev_x, prev_y, prev_scale = branches[-1]["x"], branches[-1]["y"], 1.16
    else:
        badge_txt = f"{n_branches} CORE PILLARS"
        badge_col = "#f97316"
        target_x, target_y, target_scale = CX, CY, 0.78
        prev_x, prev_y, prev_scale = CX, CY, 0.56

    payload = {
        "cx": CX, "cy": CY, "w": width, "h": height,
        "hub": hub_lbl,
        "headline": top_headline,
        "badge": badge_txt,
        "badgeCol": badge_col,
        "branches": branches,
        "focus": focus_branch,
        "isOutro": is_outro,
        "camFrom": [prev_x, prev_y, prev_scale],
        "camTo": [target_x, target_y, target_scale],
    }
    p_json = json.dumps(payload, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width={width},initial-scale=1"/>
<style>
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  html, body {{
    width:{width}px; height:{height}px; overflow:hidden;
    background:#06080d; color:#f1f5f9;
    font-family:'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif;
    font-variant-numeric:tabular-nums lining-nums;
  }}
  /* Calm obsidian precision dot-matrix canvas (70%+ quiet negative space) */
  .dots {{
    position:fixed; inset:0; z-index:0;
    background-image:radial-gradient(rgba(226,232,240,0.11) 1px, transparent 1px);
    background-size:48px 48px;
    mask-image:radial-gradient(ellipse 84% 78% at 50% 50%, #000 28%, transparent 94%);
    -webkit-mask-image:radial-gradient(ellipse 84% 78% at 50% 50%, #000 28%, transparent 94%);
  }}
  /* Restrained single-accent optical spotlight (zero halation blowout) */
  .aura {{
    position:fixed; inset:0; z-index:1; pointer-events:none;
    background:radial-gradient(circle at 50% 52%, {badge_col}1e 0%, {badge_col}09 32%, transparent 62%);
  }}
  /* Precision corner registration ticks */
  .reg-tick {{ position:fixed; width:14px; height:14px; z-index:18; pointer-events:none; border-color:rgba(226,232,240,0.20); border-style:solid; border-width:0; }}
  .reg-tl {{ top:36px; left:36px; border-top-width:1px; border-left-width:1px; }}
  .reg-tr {{ top:36px; right:36px; border-top-width:1px; border-right-width:1px; }}
  .reg-bl {{ bottom:36px; left:36px; border-bottom-width:1px; border-left-width:1px; }}
  .reg-br {{ bottom:36px; right:36px; border-bottom-width:1px; border-right-width:1px; }}
  /* Locked top headline + hairline smoked-glass step pill */
  .top-hdr {{
    position:fixed; top:76px; left:64px; right:64px; z-index:20;
    display:flex; flex-direction:column; align-items:center; gap:16px; text-align:center;
    background:linear-gradient(180deg, rgba(6,8,13,0.94) 0%, rgba(6,8,13,0.58) 76%, transparent 100%);
    padding-bottom:26px;
  }}
  .top-title {{
    font-size:56px; font-weight:800; line-height:1.06; letter-spacing:-0.03em;
    color:#f8fafc; text-transform:uppercase;
  }}
  .top-pill {{
    display:inline-flex; align-items:center; gap:10px;
    padding:9px 22px; border-radius:999px;
    background:rgba(12,17,25,0.86);
    border:1px solid rgba(226,232,240,0.16);
    box-shadow:inset 0 1px 0 rgba(255,255,255,0.10), 0 10px 28px rgba(0,0,0,0.48);
    color:#e2e8f0; font-size:19px; font-weight:700; letter-spacing:0.10em;
    backdrop-filter:blur(16px);
  }}
  .pill-dot {{ width:8px; height:8px; border-radius:50%; background:{badge_col}; }}

  /* Giant 2400x2400 camera-tracked infinite canvas */
  .cam-wrap {{ position:fixed; inset:0; z-index:5; overflow:hidden; }}
  #world {{
    position:absolute; left:0; top:0; width:2400px; height:2400px;
    transform-origin:0 0; will-change:transform;
  }}
  svg#edgesSvg {{ position:absolute; inset:0; width:2400px; height:2400px; overflow:visible; pointer-events:none; }}

  /* Machined obsidian-ceramic central hub core */
  .hub {{
    position:absolute; left:{CX - 118}px; top:{CY - 118}px;
    width:236px; height:236px; border-radius:50%;
    background:radial-gradient(circle at 32% 28%, #1f2937 0%, #0d121c 62%, #070a10 100%);
    border:1.5px solid rgba(226,232,240,0.22);
    display:flex; flex-direction:column; align-items:center; justify-content:center;
    text-align:center; padding:20px;
    box-shadow:0 28px 70px rgba(0,0,0,0.72), inset 0 1px 0 rgba(255,255,255,0.18), 0 0 0 10px rgba(255,255,255,0.025);
    z-index:8;
  }}
  .hub-title {{ font-size:26px; font-weight:800; color:#f8fafc; line-height:1.15; letter-spacing:-0.015em; }}

  /* Smoked-glass chamfered branch slabs with 1px hairline bezels */
  .bnode {{
    position:absolute; width:146px; height:146px; margin-left:-73px; margin-top:-73px;
    border-radius:30px;
    background:linear-gradient(180deg, rgba(20,27,39,0.92) 0%, rgba(10,14,22,0.95) 100%);
    display:flex; align-items:center; justify-content:center;
    backdrop-filter:blur(18px); z-index:9;
  }}
  .blabel {{
    position:absolute; top:160px; left:50%; transform:translateX(-50%);
    width:250px; text-align:center; font-size:26px; font-weight:700; line-height:1.18;
    color:#f1f5f9; letter-spacing:-0.01em;
  }}
  .spoke-num {{
    position:absolute; width:40px; height:40px; margin-left:-20px; margin-top:-20px;
    border-radius:50%; background:#0a0e16; border:1.5px solid rgba(226,232,240,0.22);
    display:grid; place-items:center; font-size:18px; font-weight:700; color:#cbd5e1; z-index:10;
    font-variant-numeric:tabular-nums;
  }}

  /* Smoked-glass sub-nodes branching cleanly off each main node */
  .snode {{
    position:absolute; min-width:190px; max-width:236px; margin-left:-102px; margin-top:-36px;
    padding:14px 20px; border-radius:16px;
    background:linear-gradient(180deg, rgba(19,27,39,0.90) 0%, rgba(11,15,23,0.94) 100%);
    text-align:center; font-size:22px; font-weight:600; color:#e2e8f0;
    box-shadow:inset 0 1px 0 rgba(255,255,255,0.10), 0 16px 36px rgba(0,0,0,0.58); z-index:7;
  }}
</style>
</head>
<body>
  <div class="dots"></div>
  <div class="aura" id="aura"></div>
  <div class="reg-tick reg-tl"></div><div class="reg-tick reg-tr"></div>
  <div class="reg-tick reg-bl"></div><div class="reg-tick reg-br"></div>
  <div class="top-hdr">
    <div class="top-title" id="topTitle"></div>
    <div class="top-pill"><span class="pill-dot"></span><span id="topPill"></span></div>
  </div>
  <div class="cam-wrap">
    <div id="world">
      <svg id="edgesSvg" viewBox="0 0 2400 2400"></svg>
      <div class="hub"><div class="hub-title" id="hubTxt"></div></div>
    </div>
  </div>

<script>
const P = {p_json};
const NS = 'http://www.w3.org/2000/svg';
const world = document.getElementById('world');
const svg = document.getElementById('edgesSvg');

document.getElementById('topTitle').textContent = P.headline;
document.getElementById('topPill').textContent = P.badge;
document.getElementById('hubTxt').textContent = P.hub;

function mk(tag, attrs, parent) {{
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {{}})) el.setAttribute(k, String(v));
  if (parent) parent.appendChild(el);
  return el;
}}

// Soft multi-color radial halos behind every branch (exact ref5 glow signature!)
const branchItems = [];
P.branches.forEach((b, bi) => {{
  const isFocused = (P.focus === bi);
  const isDim = (P.focus !== null && !isFocused);

  // Subtle restrained spotlight pool (no neon washout)
  const halo = mk('circle', {{ cx: b.x, cy: b.y, r: isFocused ? 290 : 160, fill: b.color, opacity: isFocused ? 0.11 : (isDim ? 0.01 : 0.05) }}, svg);

  // Precision hairline conduit from center hub -> branch node
  const spoke = mk('line', {{
    x1: P.cx, y1: P.cy, x2: b.x, y2: b.y,
    stroke: isFocused ? b.color : 'rgba(226,232,240,0.22)', 'stroke-width': isFocused ? 3.5 : 2,
    opacity: isDim ? 0.18 : 0.90,
  }}, svg);
  const pkt = mk('circle', {{ r: 6, fill: '#f8fafc', stroke: b.color, 'stroke-width': 2.5, opacity: isDim ? 0 : 1 }}, svg);

  // Number badge midway on spoke
  const mx = (P.cx + b.x) / 2, my = (P.cy + b.y) / 2;
  const numEl = document.createElement('div');
  numEl.className = 'spoke-num';
  numEl.style.left = mx + 'px'; numEl.style.top = my + 'px';
  numEl.style.borderColor = b.color; numEl.style.color = b.color;
  numEl.style.opacity = isDim ? '0.25' : '1';
  numEl.textContent = String(b.idx);
  world.appendChild(numEl);

  // Branch smoked-glass chamfered slab (depth-of-field blur on unfocused nodes!)
  const bn = document.createElement('div');
  bn.className = 'bnode';
  bn.style.left = b.x + 'px'; bn.style.top = b.y + 'px';
  bn.style.border = isFocused ? `1.5px solid ${{b.color}}` : '1px solid rgba(226,232,240,0.14)';
  bn.style.boxShadow = isFocused
    ? `inset 0 1px 0 rgba(255,255,255,0.16), 0 24px 54px rgba(0,0,0,0.68), 0 0 36px ${{b.color}}2a`
    : 'inset 0 1px 0 rgba(255,255,255,0.08), 0 14px 32px rgba(0,0,0,0.52)';
  bn.style.opacity = isDim ? '0.28' : '1';
  if (isDim) bn.style.filter = 'blur(1.2px)';
  bn.innerHTML = `<svg width="64" height="64" viewBox="0 0 48 48">${{b.icon}}</svg><div class="blabel">${{b.title}}</div>`;
  world.appendChild(bn);

  // Sub-nodes + precision hairline Bezier connectors
  const subEls = [];
  const subLines = [];
  b.subs.forEach((s) => {{
    const sl = mk('path', {{
      d: `M ${{b.x}} ${{b.y}} Q ${{(b.x + s.x)/2}} ${{b.y}} ${{s.x}} ${{s.y}}`,
      fill: 'none', stroke: b.color, 'stroke-width': 2, opacity: (isFocused || P.isOutro) ? 0.65 : 0.0,
    }}, svg);
    const sn = document.createElement('div');
    sn.className = 'snode';
    sn.style.left = s.x + 'px'; sn.style.top = s.y + 'px';
    sn.style.border = `1px solid rgba(226,232,240,0.16)`;
    sn.style.borderTop = `2px solid ${{b.color}}aa`;
    sn.textContent = s.label;
    sn.style.opacity = (isFocused || P.isOutro) ? '1' : '0';
    world.appendChild(sn);
    subEls.push(sn); subLines.push(sl);
  }});

  branchItems.push({{ b, bn, halo, spoke, pkt, numEl, subEls, subLines, isFocused, isDim }});
}});

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function springSettle(t, stiff = 7.0, damp = 5.4) {{ const x = clamp(t, 0, 1); if (x === 0 || x === 1) return x; return 1 - Math.exp(-damp * x) * Math.cos(stiff * x); }}
function easeInOutQuart(t) {{ t = clamp(t, 0, 1); return t < 0.5 ? 8*t*t*t*t : 1 - Math.pow(-2*t + 2, 4)/2; }}

window.__setStudioProgress = function(p) {{
  p = clamp(Number(p) || 0, 0, 1);

  // Optical camera flight with overdamped spring inertia settle
  const ct = easeInOutQuart(p / 0.44);
  const [fx, fy, fs] = P.camFrom;
  const [tx, ty, ts] = P.camTo;
  const camX = fx + (tx - fx) * ct;
  const camY = fy + (ty - fy) * ct;
  const camS = fs + (ts - fs) * ct + Math.sin(p * Math.PI) * 0.014;
  const screenCx = P.w / 2;
  const screenCy = P.h * 0.53;
  world.style.transform = `translate(${{(screenCx - camX * camS).toFixed(1)}}px, ${{(screenCy - camY * camS).toFixed(1)}}px) scale(${{camS.toFixed(4)}})`;

  // Animate crisp optical packets + damped spring sub-node detent!
  branchItems.forEach((it, bi) => {{
    const q = ((p * 1.45) + bi * 0.17) % 1;
    const px = P.cx + (it.b.x - P.cx) * q;
    const py = P.cy + (it.b.y - P.cy) * q;
    it.pkt.setAttribute('cx', px.toFixed(1));
    it.pkt.setAttribute('cy', py.toFixed(1));

    if (it.isFocused) {{
      it.subEls.forEach((sn, si) => {{
        const raw = (p - (0.30 + si * 0.13)) / 0.28;
        const st = springSettle(raw);
        const vis = clamp(raw / 0.18, 0, 1);
        sn.style.opacity = String(vis.toFixed(3));
        sn.style.transform = `scale(${{(0.84 + 0.16 * st).toFixed(3)}})`;
        it.subLines[si].setAttribute('opacity', String((vis * 0.72).toFixed(3)));
      }});
    }} else if (P.isOutro) {{
      it.subEls.forEach((sn, si) => {{
        sn.style.opacity = '0.92';
        sn.style.transform = 'scale(1)';
        it.subLines[si].setAttribute('opacity', '0.52');
      }});
    }}
  }});
}};

window.__setStudioProgress(0.86);
</script>
</body>
</html>
"""
