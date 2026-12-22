"""Living Diagram Studio v2 — Studio 2.5D Cinema-Grade Motion Engine.

Combines four programmatic, 100% copyright-free layers (zero static stock/AI
images, zero hardcoded topic tables, zero fake percentages):
  - Layer 0: Live Canvas ambient depth particles + drifting volumetric spotlight
             + subtle film grain texture (eliminates dead flat backgrounds).
  - Layer 1: Multi-layer shaded 2.5D vector actors with gradients, drop shadows,
             glossy top specular rims, blinking server LEDs, spinning gears,
             isometric 3-face cubes, live mini sparklines, and pulsing rings.
  - Layer 2: Self-drawing curved SVG arrows with glowing packet trails,
             syntax-highlighted code editor with animated red strike-through
             draw, glowing emerald fix highlight, glossy 3D metric bars, and
             a live pulsing cluster heatmap matrix.
  - Layer 3: Smooth camera pan/zoom + gentle handheld drift + animated mouse
             cursor with click ripple + micro-shake on alert stamp slam.
"""
from __future__ import annotations

import colorsys
import hashlib
import json
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple


def _valid_hex(v: Any) -> Optional[str]:
    s = str(v or "").strip()
    return s if re.match(r"^#[0-9a-fA-F]{6}$", s) else None


def _lum(hx: str) -> float:
    s = hx.lstrip("#")
    return 0.2126 * (int(s[0:2], 16) / 255) + 0.7152 * (int(s[2:4], 16) / 255) + 0.0722 * (int(s[4:6], 16) / 255)


def _hsl_hex(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb((h % 360.0) / 360.0, l, s)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def _theme(scene: Mapping[str, Any], topic: str) -> Dict[str, str]:
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    meta = vd.get("palette_meta") if isinstance(vd.get("palette_meta"), Mapping) else {}
    pal = [str(c).strip() for c in (vd.get("palette") or []) if _valid_hex(c)]
    seed = int(hashlib.sha1(str(topic or vd.get("title") or scene.get("title") or "ld").encode("utf-8")).hexdigest()[:8], 16)
    hue = float(seed % 360)

    is_light = (seed % 4 == 0) if not _valid_hex(meta.get("base")) else (_lum(str(meta.get("base"))) > 0.55)
    bg = _valid_hex(meta.get("base")) or ("#f5f2eb" if is_light else "#060911")
    surface = _valid_hex(meta.get("surface")) or ("#ffffff" if is_light else "#111a2e")
    primary = _valid_hex(meta.get("primary")) or _valid_hex(vd.get("accent")) or (pal[2] if len(pal) >= 3 else _hsl_hex(hue, 0.82, 0.46 if is_light else 0.58))
    secondary = _valid_hex(meta.get("secondary")) or (pal[3] if len(pal) >= 4 else _hsl_hex(hue + 145.0, 0.76, 0.46 if is_light else 0.62))
    text = "#0f172a" if is_light else "#f8fafc"
    muted = "#64748b" if is_light else "#8ba0c2"
    grid_line = "rgba(15,23,42,0.06)" if is_light else "rgba(148,163,184,0.07)"
    return {
        "bg": bg, "surface": surface, "primary": primary, "secondary": secondary,
        "text": text, "muted": muted, "grid": grid_line,
        "ok": "#059669" if is_light else "#34d399",
        "err": "#e11d48" if is_light else "#fb7185",
        "warn": "#d97706" if is_light else "#fbbf24",
        "is_light": "1" if is_light else "0",
        "seed": str(seed),
    }


def _actor_kind(node: Mapping[str, Any], idx: int) -> str:
    combined = f"{node.get('role') or ''} {node.get('label') or ''}".lower()
    if any(k in combined for k in ("app", "mobile", "phone", "client", "user", "browser")):
        return "phone"
    if any(k in combined for k in ("laptop", "dev", "ide", "local", "cli", "terminal")):
        return "laptop"
    if any(k in combined for k in ("db", "sql", "lake", "store", "table", "bucket", "storage", "warehouse", "cache", "redis", "bronze", "silver", "gold")):
        return "database"
    if any(k in combined for k in ("auth", "token", "key", "lock", "pii", "security", "shield", "iam", "policy", "secret", "audit")):
        return "shield"
    if any(k in combined for k in ("container", "pod", "docker", "node", "cluster", "worker", "queue", "broker", "event")):
        return "container"
    if any(k in combined for k in ("cloud", "api", "gateway", "edge", "cdn", "dns", "net")):
        return "cloud"
    if any(k in combined for k in ("server", "host", "engine", "service", "master", "core", "job", "compute")):
        return "server"
    cycle = ["phone", "server", "database", "shield", "container", "cloud"]
    return cycle[idx % len(cycle)]


def _extract_actors_and_edges(scene: Mapping[str, Any], vd: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    df = vd.get("data_flow") if isinstance(vd.get("data_flow"), Mapping) else {}
    raw_nodes = [n for n in (df.get("nodes") or []) if isinstance(n, Mapping)]
    raw_edges = [e for e in (df.get("edges") or []) if isinstance(e, Mapping)]

    actors: List[Dict[str, Any]] = []
    for i, n in enumerate(raw_nodes[:5]):
        lbl = " ".join(str(n.get("label") or n.get("name") or "").split())[:22]
        if not lbl:
            continue
        actors.append({
            "id": str(n.get("id") or f"n{i+1}"),
            "label": lbl,
            "role": str(n.get("role") or "").lower(),
            "state": str(n.get("state") or "active").lower(),
            "kind": _actor_kind(n, i),
        })
    if not actors:
        for i, raw in enumerate((vd.get("blocks") or vd.get("nodes") or [])[:5]):
            lbl = " ".join(str(raw.get("label") if isinstance(raw, Mapping) else raw).split())[:22]
            if lbl:
                actors.append({
                    "id": f"n{i+1}", "label": lbl,
                    "role": str(raw.get("role") or "") if isinstance(raw, Mapping) else "",
                    "state": "active", "kind": _actor_kind({"label": lbl}, i),
                })
    if not actors:
        t = " ".join(str(vd.get("title") or scene.get("title") or "Process").split())
        actors = [{"id": "n1", "label": t[:22], "role": "service", "state": "active", "kind": "server"}]

    id_set = {a["id"] for a in actors}
    edges: List[Dict[str, Any]] = []
    for e in raw_edges:
        fr, to = str(e.get("from") or ""), str(e.get("to") or "")
        if fr in id_set and to in id_set and fr != to:
            edges.append({"from": fr, "to": to, "label": str(e.get("label") or e.get("kind") or "")[:14]})
    if not edges and len(actors) >= 2:
        for i in range(len(actors) - 1):
            edges.append({"from": actors[i]["id"], "to": actors[i + 1]["id"], "label": ""})
    return actors, edges


def _extract_code(vd: Mapping[str, Any]) -> str:
    raw = str(vd.get("code_line") or vd.get("command") or vd.get("sql") or "").strip()
    if re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", raw, re.I):
        return ""
    return raw[:260]


def _extract_metrics(vd: Mapping[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for m in (vd.get("metrics") or vd.get("bars") or [])[:5]:
        if isinstance(m, Mapping) and m.get("value") is not None:
            try:
                lbl = " ".join(str(m.get("label") or "").split())[:16]
                val = float(m.get("value"))
                if lbl:
                    out.append({"label": lbl, "value": max(0.0, val), "unit": str(m.get("unit") or "")[:6]})
            except (TypeError, ValueError):
                pass
    return out


def _pick_mode(scene: Mapping[str, Any], vd: Mapping[str, Any], actors: List[Dict[str, Any]], code: str, metrics: List[Dict[str, Any]]) -> str:
    grammar = str(vd.get("visual_grammar") or scene.get("visual_grammar") or "").lower()
    vmode = str(vd.get("visual_mode") or scene.get("visual_mode") or "").lower()
    if metrics:
        return "prob_bars"
    if code:
        return "code_spotlight"
    if any(k in grammar + " " + vmode for k in ("heatmap", "cluster", "mesh", "neural", "grid", "matrix")):
        return "matrix_stage"
    if len(actors) == 2 or grammar == "comparison":
        return "pair_battle"
    return "living_flow"


def build_living_diagram_html(
    scene: Mapping[str, Any],
    scene_idx: int,
    total_scenes: int = 6,
    width: int = 1080,
    height: int = 1920,
    watermark: str = "@MangeshDataAI",
    topic: str = "",
    mode_override: Optional[str] = None,
) -> str:
    """Return a self-contained Studio 2.5D Cinema-Grade HTML5 document."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    th = _theme(scene, topic or str(vd.get("title") or scene.get("title") or ""))
    actors, edges = _extract_actors_and_edges(scene, vd)
    code = _extract_code(vd)
    metrics = _extract_metrics(vd)
    mode = mode_override or _pick_mode(scene, vd, actors, code, metrics)

    title = " ".join(str(vd.get("title") or scene.get("title") or f"Scene {scene_idx}").split())[:46]
    eyebrow = " ".join(str(vd.get("scene_intent") or scene.get("role") or f"STEP {scene_idx}").split()).upper()[:26]
    subtitle = " ".join(str(vd.get("subtitle") or "").split())[:72]
    beats_raw = [b for b in (scene.get("beats") or []) if isinstance(b, Mapping)]
    beats = [
        {
            "focus_id": str(b.get("focus_id") or ""),
            "action": str(b.get("action") or "highlight").lower(),
            "callout": " ".join(str(b.get("callout_text") or "").split())[:52],
        }
        for b in beats_raw[:5]
    ]
    alert_badge = " ".join(str(vd.get("alert_badge") or "").split())[:22]
    sub_safe = 390 if height >= 1600 else 180

    payload = {
        "mode": mode, "sceneIdx": scene_idx, "totalScenes": total_scenes,
        "title": title, "eyebrow": eyebrow, "subtitle": subtitle,
        "actors": actors, "edges": edges, "beats": beats,
        "code": code, "metrics": metrics, "alert": alert_badge, "th": th,
    }
    p_json = json.dumps(payload, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width={width},initial-scale=1"/>
<style>
  :root {{
    --bg:{th['bg']}; --surf:{th['surface']}; --p:{th['primary']}; --s:{th['secondary']};
    --txt:{th['text']}; --mut:{th['muted']}; --ok:{th['ok']}; --err:{th['err']}; --warn:{th['warn']};
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  html, body {{
    width:{width}px; height:{height}px; overflow:hidden;
    background:var(--bg); color:var(--txt);
    font-family:'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif;
  }}
  canvas#ambientBg {{ position:fixed; inset:0; width:100%; height:100%; z-index:0; pointer-events:none; }}
  .grid {{
    position:fixed; inset:0; z-index:1; pointer-events:none;
    background-image:
      linear-gradient({th['grid']} 1.5px, transparent 1.5px),
      linear-gradient(90deg, {th['grid']} 1.5px, transparent 1.5px);
    background-size:68px 68px;
    mask-image:radial-gradient(ellipse 88% 76% at 50% 45%, #000 32%, transparent 95%);
    -webkit-mask-image:radial-gradient(ellipse 88% 76% at 50% 45%, #000 32%, transparent 95%);
  }}
  .floor-glow {{
    position:fixed; left:-18%; right:-18%; bottom:-4%; height:30%; z-index:1; pointer-events:none;
    opacity:0.26;
    background-image:
      linear-gradient(color-mix(in srgb, var(--p) 55%, transparent) 1.5px, transparent 1.5px),
      linear-gradient(90deg, color-mix(in srgb, var(--s) 45%, transparent) 1.5px, transparent 1.5px);
    background-size:64px 64px;
    transform:perspective(560px) rotateX(68deg); transform-origin:bottom center;
    mask-image:linear-gradient(to top, rgba(0,0,0,0.9), transparent 82%);
    -webkit-mask-image:linear-gradient(to top, rgba(0,0,0,0.9), transparent 82%);
  }}
  .grain {{
    position:fixed; inset:0; z-index:2; pointer-events:none; opacity:0.045;
    background-image:radial-gradient(rgba(255,255,255,0.6) 1px, transparent 0);
    background-size:4px 4px;
  }}
  .top-rail {{
    position:fixed; top:56px; left:64px; right:64px; z-index:20;
    display:flex; align-items:center; gap:18px;
  }}
  .rail-track {{ flex:1; height:6px; border-radius:999px; background:rgba(148,163,184,0.22); overflow:hidden; }}
  .rail-fill {{ height:100%; width:100%; transform-origin:left center; transform:scaleX(0.05); background:linear-gradient(90deg, var(--p), var(--s)); box-shadow:0 0 18px var(--p); }}
  .rail-txt {{ font-size:20px; font-weight:800; letter-spacing:0.12em; color:var(--mut); white-space:nowrap; }}

  .hdr {{ position:fixed; top:108px; left:64px; right:64px; z-index:15; display:flex; flex-direction:column; gap:12px; }}
  .eyebrow {{ font-size:21px; font-weight:900; letter-spacing:0.16em; color:var(--p); display:flex; align-items:center; gap:12px; }}
  .eyebrow::before {{ content:''; width:28px; height:5px; border-radius:4px; background:linear-gradient(90deg, var(--p), var(--s)); box-shadow:0 0 14px var(--p); }}
  .title {{ font-size:66px; line-height:1.06; font-weight:900; letter-spacing:-0.03em; color:var(--txt); text-shadow:0 8px 34px color-mix(in srgb, var(--p) 18%, transparent); }}
  .sub {{ font-size:26px; color:var(--mut); font-weight:500; }}

  .cam-view {{
    position:fixed; left:0; right:0; top:310px; bottom:{sub_safe}px; z-index:6;
    display:flex; align-items:center; justify-content:center; perspective:1400px;
  }}
  #stage {{ position:relative; width:960px; height:1060px; transform-origin:50% 50%; will-change:transform; }}
  svg#sceneSvg {{ position:absolute; inset:0; width:960px; height:1060px; overflow:visible; }}

  .stamp {{
    position:absolute; right:26px; top:18px; z-index:14;
    padding:11px 26px; border-radius:12px;
    background:linear-gradient(135deg, #f43f5e, #be123c); color:#fff;
    font-size:24px; font-weight:900; letter-spacing:0.10em;
    border:2px solid rgba(255,255,255,0.45);
    transform:rotate(6deg) scale(0.4); opacity:0;
    box-shadow:0 16px 40px rgba(244,63,94,0.5);
  }}
  .callout {{ position:fixed; left:64px; right:64px; bottom:{sub_safe - 8}px; z-index:16; display:flex; justify-content:center; }}
  .callout-pill {{
    padding:15px 34px; border-radius:999px;
    background:color-mix(in srgb, var(--surf) 92%, transparent);
    backdrop-filter:blur(16px);
    border:2px solid var(--p); color:var(--p);
    font-size:24px; font-weight:800; letter-spacing:0.03em; opacity:0; transform:translateY(14px);
    box-shadow:0 12px 34px rgba(0,0,0,0.28), 0 0 28px color-mix(in srgb, var(--p) 25%, transparent);
  }}
  /* 2.5D tilted syntax-highlighted code editor */
  .editor {{
    position:absolute; left:30px; right:30px; top:135px;
    border-radius:26px; overflow:hidden;
    background:linear-gradient(165deg, #101829, #080c16);
    border:2px solid rgba(148,163,184,0.34);
    box-shadow:0 36px 86px rgba(0,0,0,0.62), inset 0 1px 0 rgba(255,255,255,0.18), 0 0 42px color-mix(in srgb, var(--p) 18%, transparent);
    transform:rotateX(5deg) rotateY(-2deg);
  }}
  .ed-bar {{
    display:flex; align-items:center; justify-content:space-between; padding:22px 28px;
    background:linear-gradient(180deg, rgba(30,41,59,0.92), rgba(15,23,42,0.85));
    border-bottom:1px solid rgba(148,163,184,0.22);
  }}
  .ed-lights {{ display:flex; align-items:center; gap:12px; }}
  .dot {{ width:16px; height:16px; border-radius:50%; box-shadow:0 0 10px currentColor; }}
  .ed-badge {{ font-family:'JetBrains Mono',Consolas,monospace; font-size:19px; font-weight:700; color:#94a3b8; }}
  .ed-body {{ padding:34px 30px; display:flex; flex-direction:column; gap:16px; font-family:'JetBrains Mono','Cascadia Code',Consolas,monospace; font-size:27px; line-height:1.5; }}
  .ed-line {{ position:relative; padding:14px 20px; border-radius:14px; color:#e2e8f0; white-space:pre-wrap; overflow-wrap:anywhere; border-left:5px solid transparent; opacity:0; transform:translateX(-28px); }}
  .ed-line.fix {{ background:linear-gradient(90deg, rgba(16,185,129,0.22), rgba(16,185,129,0.06)); border-left-color:#34d399; color:#a7f3d0; box-shadow:0 0 26px rgba(16,185,129,0.18); }}
  .ed-line.bad {{ background:linear-gradient(90deg, rgba(244,63,94,0.20), rgba(244,63,94,0.05)); border-left-color:#fb7185; color:#fda4af; }}
  .strike-bar {{ position:absolute; left:14px; right:14px; top:50%; height:4px; border-radius:4px; background:#fb7185; box-shadow:0 0 12px #fb7185; transform-origin:left center; transform:scaleX(0); }}
  .kw {{ color:#c084fc; font-weight:700; }}
  .str {{ color:#fcd34d; }}
  .flg {{ color:#38bdf8; }}
</style>
</head>
<body>
  <canvas id="ambientBg" width="{width}" height="{height}"></canvas>
  <div class="grid"></div>
  <div class="floor-glow"></div>
  <div class="grain"></div>
  <div class="top-rail">
    <div class="rail-track"><div class="rail-fill" id="railFill"></div></div>
    <div class="rail-txt" id="railTxt"></div>
  </div>
  <div class="hdr" id="hdr">
    <div class="eyebrow" id="eyeTxt"></div>
    <div class="title" id="titleTxt"></div>
    <div class="sub" id="subTxt"></div>
  </div>
  <div class="cam-view">
    <div id="stage">
      <svg id="sceneSvg" viewBox="0 0 960 1060"></svg>
      <div class="stamp" id="stampEl"></div>
    </div>
  </div>
  <div class="callout"><div class="callout-pill" id="calloutPill"></div></div>

<script>
const P = {p_json};
const NS = 'http://www.w3.org/2000/svg';
const svg = document.getElementById('sceneSvg');
const stage = document.getElementById('stage');
const th = P.th;
const amb = document.getElementById('ambientBg');
const actx = amb.getContext('2d');
const W = {width}, H = {height};

document.getElementById('railTxt').textContent = `${{P.sceneIdx}} / ${{P.totalScenes}}`;
document.getElementById('eyeTxt').textContent = P.eyebrow;
document.getElementById('titleTxt').textContent = P.title;
document.getElementById('subTxt').textContent = P.subtitle;

// Deterministic floating depth particles (zero flicker across frames!)
let rngState = parseInt(th.seed || '42', 10) || 42;
function rand() {{ rngState = (rngState * 1664525 + 1013904223) >>> 0; return rngState / 4294967296; }}
const particles = Array.from({{ length: 48 }}, (_, i) => ({{
  x: rand() * W, y: rand() * H, r: 1.8 + rand() * 4.8,
  vx: (rand() - 0.5) * 90, vy: -40 - rand() * 110,
  col: i % 2 === 0 ? th.primary : th.secondary,
  alpha: 0.14 + rand() * 0.34,
}}));

function drawAmbient(p) {{
  actx.clearRect(0, 0, W, H);
  // Drifting volumetric spotlight aura
  const sx = W * (0.30 + 0.40 * Math.sin(p * Math.PI));
  const sy = H * (0.24 + 0.18 * Math.cos(p * Math.PI * 1.3));
  const g1 = actx.createRadialGradient(sx, sy, 20, sx, sy, W * 0.72);
  g1.addColorStop(0, th.primary + (th.is_light === '1' ? '2a' : '38'));
  g1.addColorStop(1, 'rgba(0,0,0,0)');
  actx.fillStyle = g1; actx.fillRect(0, 0, W, H);

  const sx2 = W * (0.72 - 0.36 * p);
  const sy2 = H * (0.64 + 0.12 * Math.sin(p * Math.PI * 2));
  const g2 = actx.createRadialGradient(sx2, sy2, 10, sx2, sy2, W * 0.62);
  g2.addColorStop(0, th.secondary + (th.is_light === '1' ? '22' : '2c'));
  g2.addColorStop(1, 'rgba(0,0,0,0)');
  actx.fillStyle = g2; actx.fillRect(0, 0, W, H);

  particles.forEach((pt) => {{
    const px = ((pt.x + pt.vx * p) % W + W) % W;
    const py = ((pt.y + pt.vy * p) % H + H) % H;
    actx.beginPath();
    actx.arc(px, py, pt.r, 0, Math.PI * 2);
    actx.fillStyle = pt.col + Math.round(pt.alpha * 255).toString(16).padStart(2, '0');
    actx.fill();
  }});
}}

function mk(tag, attrs, parent) {{
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {{}})) el.setAttribute(k, String(v));
  if (parent) parent.appendChild(el);
  return el;
}}

// Rich SVG defs: glow, drop shadow, multi-stop gradients
const defs = mk('defs', {{}}, svg);
const fGlow = mk('filter', {{ id:'glow', x:'-45%', y:'-45%', width:'190%', height:'190%' }}, defs);
mk('feGaussianBlur', {{ stdDeviation:'11', result:'b' }}, fGlow);
const fm = mk('feMerge', {{}}, fGlow); mk('feMergeNode', {{ in:'b' }}, fm); mk('feMergeNode', {{ in:'SourceGraphic' }}, fm);

const fShad = mk('filter', {{ id:'shad', x:'-35%', y:'-35%', width:'170%', height:'185%' }}, defs);
mk('feDropShadow', {{ dx:'0', dy:'18', stdDeviation:'16', 'flood-color':'#000000', 'flood-opacity': th.is_light === '1' ? '0.18' : '0.52' }}, fShad);

function makeGrad(id, col) {{
  const lg = mk('linearGradient', {{ id, x1:'0%', y1:'0%', x2:'100%', y2:'100%' }}, defs);
  mk('stop', {{ offset:'0%', 'stop-color': th.is_light === '1' ? '#ffffff' : '#1e293b' }}, lg);
  mk('stop', {{ offset:'100%', 'stop-color': col, 'stop-opacity': th.is_light === '1' ? '0.28' : '0.32' }}, lg);
  return `url(#${{id}})`;
}}
const gradP = makeGrad('gp', th.primary);
const gradS = makeGrad('gs', th.secondary);

const arrMk = mk('marker', {{ id:'arr', viewBox:'0 0 12 12', refX:'9', refY:'6', markerWidth:'10', markerHeight:'10', orient:'auto-start-reverse' }}, defs);
mk('path', {{ d:'M 0 1 L 11 6 L 0 11 z', fill: th.primary }}, arrMk);
const arrErr = mk('marker', {{ id:'arrErr', viewBox:'0 0 12 12', refX:'9', refY:'6', markerWidth:'10', markerHeight:'10', orient:'auto-start-reverse' }}, defs);
mk('path', {{ d:'M 0 1 L 11 6 L 0 11 z', fill: th.err }}, arrErr);

// Shaded multi-layer 2.5D actors with live spinning gears, LEDs & sparklines
const spinners = [];
const blinkers = [];
function drawActor25D(g, kind, col, gradFill, idx) {{
  // Soft radial shadow pedestal underneath actor
  mk('ellipse', {{ cx:0, cy:104, rx:78, ry:16, fill:'#000', opacity: th.is_light === '1' ? 0.14 : 0.42 }}, g);
  // Subtle glowing backlight disc
  mk('circle', {{ cx:0, cy:-2, r:92, fill:col, opacity:0.10 }}, g);

  const grp = mk('g', {{ filter:'url(#shad)' }}, g);
  const st = {{ stroke:col, 'stroke-width':3.5, fill:gradFill, 'stroke-linecap':'round', 'stroke-linejoin':'round' }};

  if (kind === 'phone') {{
    mk('rect', {{ x:-62, y:-96, width:124, height:192, rx:24, ...st }}, grp);
    // Glossy top sheen strip
    mk('rect', {{ x:-52, y:-86, width:104, height:28, rx:12, fill:'#fff', opacity:0.12 }}, grp);
    mk('circle', {{ cx:0, cy:-34, r:23, stroke:col, 'stroke-width':3, fill:'none', opacity:0.45 }}, grp);
    const spinArc = mk('path', {{ d:'M 0 -57 A 23 23 0 0 1 23 -34', fill:'none', stroke:'#fff', 'stroke-width':4, 'stroke-linecap':'round' }}, grp);
    spinners.push({{ el: spinArc, cx:0, cy:-34, speed: 360 }});
    // Live UI skeleton bars
    mk('rect', {{ x:-38, y:8, width:76, height:10, rx:5, fill:col, opacity:0.75 }}, grp);
    mk('rect', {{ x:-38, y:26, width:54, height:10, rx:5, fill:th.muted, opacity:0.45 }}, grp);
    const pill = mk('rect', {{ x:-38, y:52, width:76, height:24, rx:12, fill:th.ok, opacity:0.28, stroke:th.ok, 'stroke-width':2 }}, grp);
    mk('circle', {{ cx:-22, cy:64, r:4.5, fill:th.ok }}, grp);
    blinkers.push(pill);
  }} else if (kind === 'laptop') {{
    mk('rect', {{ x:-82, y:-66, width:164, height:108, rx:14, ...st }}, grp);
    mk('rect', {{ x:-68, y:-52, width:136, height:80, rx:8, fill:'#070b14', stroke:col, 'stroke-width':1.5, opacity:0.85 }}, grp);
    // Mini live spinning gear inside laptop screen
    const gear = mk('g', {{ transform:'translate(-26,-12)' }}, grp);
    mk('circle', {{ cx:0, cy:0, r:14, fill:'none', stroke:col, 'stroke-width':4, 'stroke-dasharray':'6 5' }}, gear);
    mk('circle', {{ cx:0, cy:0, r:5, fill:col }}, gear);
    spinners.push({{ el: gear, cx:-26, cy:-12, speed: 240 }});
    mk('rect', {{ x:2, y:-26, width:54, height:8, rx:4, fill:th.ok, opacity:0.85 }}, grp);
    mk('rect', {{ x:2, y:-10, width:38, height:8, rx:4, fill:col, opacity:0.65 }}, grp);
    mk('rect', {{ x:2, y:6, width:46, height:8, rx:4, fill:th.secondary, opacity:0.65 }}, grp);
    mk('path', {{ d:'M -104 46 L 104 46 L 86 68 L -86 68 Z', fill:gradFill, stroke:col, 'stroke-width':3 }}, grp);
  }} else if (kind === 'database') {{
    for (const [ry, shade] of [[44, 0.22], [2, 0.16], [-40, 0.30]]) {{
      mk('path', {{ d:`M -70 ${{ry}} L -70 ${{ry+34}} A 70 22 0 0 0 70 ${{ry+34}} L 70 ${{ry}}`, ...st }}, grp);
      mk('ellipse', {{ cx:0, cy:ry, rx:70, ry:22, fill:col, opacity:shade, stroke:col, 'stroke-width':3 }}, grp);
      const led = mk('circle', {{ cx:-42, cy:ry+24, r:5, fill:th.ok }}, grp);
      blinkers.push(led);
    }}
    mk('ellipse', {{ cx:0, cy:-40, rx:46, ry:10, fill:'#fff', opacity:0.20 }}, grp);
  }} else if (kind === 'shield') {{
    mk('circle', {{ cx:0, cy:-4, r:76, fill:'none', stroke:col, 'stroke-width':3, 'stroke-dasharray':'12 10', opacity:0.65 }}, grp);
    const orbit = mk('g', {{ transform:'translate(0,-4)' }}, grp);
    mk('circle', {{ cx:76, cy:0, r:7, fill:'#fff', stroke:col, 'stroke-width':3 }}, orbit);
    spinners.push({{ el: orbit, cx:0, cy:-4, speed: 180 }});
    mk('path', {{ d:'M 0 -54 L 46 -34 L 38 18 L 0 54 L -38 18 L -46 -34 Z', ...st }}, grp);
    mk('path', {{ d:'M 0 -46 L 38 -28 L 0 46 Z', fill:'#fff', opacity:0.08 }}, grp);
    mk('path', {{ d:'M -15 2 L -3 15 L 22 -14', fill:'none', stroke:th.ok, 'stroke-width':6, 'stroke-linecap':'round', 'stroke-linejoin':'round', filter:'url(#glow)' }}, grp);
  }} else if (kind === 'container') {{
    // True 3-face shaded isometric cube
    mk('polygon', {{ points:'0,-74 72,-38 0,-2 -72,-38', fill:col, opacity:0.42, stroke:col, 'stroke-width':3 }}, grp);
    mk('polygon', {{ points:'-72,-38 0,-2 0,74 -72,38', fill:gradFill, stroke:col, 'stroke-width':3 }}, grp);
    mk('polygon', {{ points:'72,-38 0,-2 0,74 72,38', fill:col, opacity:0.18, stroke:col, 'stroke-width':3 }}, grp);
    mk('polygon', {{ points:'0,-62 52,-38 0,-14 -52,-38', fill:'#fff', opacity:0.16 }}, grp);
    const led = mk('circle', {{ cx:-36, cy:18, r:6, fill:'#fff', filter:'url(#glow)' }}, grp);
    blinkers.push(led);
  }} else if (kind === 'cloud') {{
    mk('path', {{ d:'M -54 34 H 56 A 36 36 0 0 0 52 -36 A 48 48 0 0 0 -36 -28 A 32 32 0 0 0 -54 34 Z', ...st }}, grp);
    // Live mini sparkline inside cloud
    mk('polyline', {{ points:'-36,12 -18,2 -4,14 14,-10 30,4 42,-8', fill:'none', stroke:'#fff', 'stroke-width':3.5, 'stroke-linecap':'round', opacity:0.9 }}, grp);
  }} else {{
    // Multi-blade server rack with blinking LEDs & mini fan gear
    for (const [ri, ry] of [[-58, -58], [-6, -6], [46, 46]]) {{
      mk('rect', {{ x:-74, y:ry - 20, width:148, height:40, rx:12, ...st }}, grp);
      mk('rect', {{ x:-66, y:ry - 15, width:132, height:10, rx:5, fill:'#fff', opacity:0.10 }}, grp);
      const l1 = mk('circle', {{ cx:-48, cy:ry, r:6, fill: ri === 0 ? th.ok : col }}, grp);
      const l2 = mk('circle', {{ cx:-28, cy:ry, r:5, fill:th.warn }}, grp);
      blinkers.push(l1, l2);
      mk('rect', {{ x:-8, y:ry - 5, width:62, height:10, rx:5, fill:col, opacity:0.45 }}, grp);
    }}
  }}
}}

// Syntax highlighter for code_spotlight (no hardcoding — pure token regex)
function highlightCode(line) {{
  let h = line.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  h = h.replace(/(".*?"|'.*?')/g, '<span class="str">$1</span>');
  h = h.replace(/(\\s--?[a-zA-Z0-9\\-]+)/g, '<span class="flg">$1</span>');
  h = h.replace(/^(FROM|COPY|USER|RUN|CMD|SELECT|CREATE|TABLE|INSERT|DELETE|docker|kubectl|aws|spark-submit)\b/i, '<span class="kw">$1</span>');
  return h;
}}

const actorEls = [];
const edgeEls = [];
const barEls = [];
const cellEls = [];
const edLines = [];
const stampEl = document.getElementById('stampEl');
const calloutPill = document.getElementById('calloutPill');

if (P.mode === 'code_spotlight') {{
  const ed = document.createElement('div'); ed.className = 'editor';
  ed.innerHTML = `<div class="ed-bar"><div class="ed-lights"><span class="dot" style="background:#fb7185;color:#fb7185"></span><span class="dot" style="background:#fbbf24;color:#fbbf24"></span><span class="dot" style="background:#34d399;color:#34d399"></span></div><span class="ed-badge">LIVE DIFF</span></div><div class="ed-body" id="edBody"></div>`;
  stage.appendChild(ed);
  const edBody = ed.querySelector('#edBody');
  const rawLines = (P.code || P.actors.map(a => a.label).join('\\n')).split(/\\n|;\\s*/).map(x => x.trim()).filter(Boolean).slice(0, 6);
  rawLines.forEach((ln, i) => {{
    const isLast = i === rawLines.length - 1;
    const isBad = i === 0 && rawLines.length >= 3;
    const div = document.createElement('div');
    div.className = 'ed-line' + (isLast ? ' fix' : (isBad ? ' bad' : ''));
    div.innerHTML = highlightCode(ln) + (isBad ? '<span class="strike-bar"></span>' : '');
    edBody.appendChild(div);
    edLines.push({{ el: div, strike: div.querySelector('.strike-bar') }});
  }});
}} else if (P.mode === 'prob_bars') {{
  const ms = P.metrics.slice(0, 5);
  const maxV = Math.max(1, ...ms.map(m => m.value));
  const barW = 114, gap = (780 - ms.length * barW) / Math.max(1, ms.length + 1);
  const baseY = 740, maxH = 490;
  mk('line', {{ x1:70, y1:baseY, x2:890, y2:baseY, stroke:th.muted, 'stroke-width':3, opacity:0.5 }}, svg);
  ms.forEach((m, i) => {{
    const x = 90 + gap + i * (barW + gap);
    const h = Math.max(44, (m.value / maxV) * maxH);
    const isTop = m.value === Math.max(...ms.map(x => x.value));
    const col = isTop ? th.primary : th.secondary;
    const gId = `barG_${{i}}`;
    const lg = mk('linearGradient', {{ id:gId, x1:'0%', y1:'0%', x2:'0%', y2:'100%' }}, defs);
    mk('stop', {{ offset:'0%', 'stop-color': col, 'stop-opacity':'1' }}, lg);
    mk('stop', {{ offset:'100%', 'stop-color': col, 'stop-opacity':'0.38' }}, lg);
    const rect = mk('rect', {{ x, y:baseY, width:barW, height:0, rx:16, fill:`url(#${{gId}})`, stroke:col, 'stroke-width':2.5, filter:isTop ? 'url(#glow)' : 'url(#shad)' }}, svg);
    const cap = mk('rect', {{ x:x+8, y:baseY, width:barW-16, height:10, rx:5, fill:'#fff', opacity:0.45 }}, svg);
    const valT = mk('text', {{ x:x + barW/2, y:baseY - 24, 'text-anchor':'middle', fill:col, 'font-size':36, 'font-weight':900 }}, svg);
    valT.textContent = `0${{m.unit}}`;
    const lblT = mk('text', {{ x:x + barW/2, y:baseY + 52, 'text-anchor':'middle', fill:th.text, 'font-size':26, 'font-weight':800 }}, svg);
    lblT.textContent = m.label.slice(0, 12);
    barEls.push({{ rect, cap, valT, baseY, h, target:m.value, unit:m.unit }});
  }});
}} else if (P.mode === 'matrix_stage') {{
  const cols = 10, rows = 6, cw = 54, ch = 54, gx = 20, gy = 20;
  const startX = (960 - (cols * cw + (cols - 1) * gx)) / 2, startY = 205;
  mk('rect', {{ x:startX - 40, y:startY - 44, width:cols * cw + (cols - 1) * gx + 80, height:rows * ch + (rows - 1) * gy + 88, rx:30, fill:th.surface, stroke:th.primary, 'stroke-width':3, filter:'url(#shad)' }}, svg);
  for (let r = 0; r < rows; r++) {{
    for (let c = 0; c < cols; c++) {{
      const isHot = ((r * 7 + c * 3) % 11 === 0);
      const rect = mk('rect', {{ x:startX + c*(cw+gx), y:startY + r*(ch+gy), width:cw, height:ch, rx:12, fill:isHot ? th.err : th.primary, stroke:isHot ? '#fff' : th.primary, 'stroke-width':isHot ? 2 : 1, opacity:0.18, filter:isHot ? 'url(#glow)' : '' }}, svg);
      cellEls.push({{ rect, hot:isHot, idx:r*cols + c }});
    }}
  }}
}} else {{
  const n = P.actors.length;
  const posTemplates = {{
    1: [[480, 480]],
    2: [[235, 470], [725, 470]],
    3: [[235, 310], [725, 310], [480, 725]],
    4: [[245, 290], [715, 290], [245, 735], [715, 735]],
    5: [[245, 245], [715, 245], [480, 520], [245, 795], [715, 795]],
  }};
  const coords = posTemplates[Math.min(5, Math.max(1, n))] || posTemplates[3];
  const idMap = {{}};
  P.actors.forEach((a, i) => {{ idMap[a.id] = coords[i]; }});

  P.edges.forEach((e) => {{
    const a = idMap[e.from], b = idMap[e.to];
    if (!a || !b) return;
    const dx = b[0]-a[0], dy = b[1]-a[1], dist = Math.hypot(dx, dy) || 1;
    const pad = 114;
    const x1 = a[0]+(dx/dist)*pad, y1 = a[1]+(dy/dist)*pad;
    const x2 = b[0]-(dx/dist)*pad, y2 = b[1]-(dy/dist)*pad;
    const cx = (x1+x2)/2 - (dy/dist)*48, cy = (y1+y2)/2 + (dx/dist)*48;
    const dStr = `M ${{x1.toFixed(1)}} ${{y1.toFixed(1)}} Q ${{cx.toFixed(1)}} ${{cy.toFixed(1)}} ${{x2.toFixed(1)}} ${{y2.toFixed(1)}}`;
    const isErr = /fail|err|reject|deny/i.test(e.label);
    const col = isErr ? th.err : th.primary;
    const path = mk('path', {{ d:dStr, fill:'none', stroke:col, 'stroke-width':5.5, 'marker-end':isErr ? 'url(#arrErr)' : 'url(#arr)', filter:'url(#glow)' }}, svg);
    const len = path.getTotalLength ? path.getTotalLength() : 280;
    path.setAttribute('stroke-dasharray', `${{len}} ${{len}}`);
    path.setAttribute('stroke-dashoffset', String(len));
    const pkt = mk('circle', {{ r:11, fill:'#fff', stroke:col, 'stroke-width':4, opacity:0, filter:'url(#glow)' }}, svg);
    edgeEls.push({{ path, pkt, len, x1, y1, cx, cy, x2, y2 }});
  }});

  P.actors.forEach((a, i) => {{
    const [x, y] = coords[i];
    const col = (i % 2 === 0) ? th.primary : th.secondary;
    const gf = (i % 2 === 0) ? gradP : gradS;
    const g = mk('g', {{ transform:`translate(${{x}},${{y}}) scale(0.6)`, opacity:0 }}, svg);
    const ring = mk('circle', {{ cx:0, cy:0, r:118, fill:'none', stroke:col, 'stroke-width':3.5, 'stroke-dasharray':'14 8', opacity:0, filter:'url(#glow)' }}, g);
    drawActor25D(g, a.kind, col, gf, i);
    const lbl = mk('text', {{ x:0, y:140, 'text-anchor':'middle', fill:th.text, 'font-size':30, 'font-weight':900 }}, g);
    lbl.textContent = a.label;
    const stT = mk('text', {{ x:0, y:172, 'text-anchor':'middle', fill:col, 'font-size':18, 'font-weight':800, 'letter-spacing':'0.12em' }}, g);
    stT.textContent = (a.role || a.kind).toUpperCase();
    actorEls.push({{ g, ring, x, y, col }});
  }});
}}

// Animated Mouse Cursor + Click Ripple (Ref3 signature detail!)
const ripple = mk('circle', {{ cx:480, cy:480, r:14, fill:'none', stroke:th.primary, 'stroke-width':4, opacity:0 }}, svg);
const cursor = mk('g', {{ opacity:0, filter:'url(#shad)' }}, svg);
mk('path', {{ d:'M 0 0 L 0 42 L 11 32 L 20 48 L 28 43 L 19 28 L 33 27 Z', fill:'#ffffff', stroke:'#0f172a', 'stroke-width':2.8, 'stroke-linejoin':'round' }}, cursor);

if (P.alert) stampEl.textContent = P.alert.toUpperCase();

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutBack(t) {{ t = clamp(t, 0, 1); const c1 = 1.5, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); }}
function easeOut(t) {{ return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }}

window.__setStudioProgress = function(p) {{
  p = clamp(Number(p) || 0, 0, 1);
  drawAmbient(p);
  document.getElementById('railFill').style.transform = `scaleX(${{Math.max(0.03, p)}})`;

  const ht = easeOutBack(p / 0.14);
  const hdr = document.getElementById('hdr');
  hdr.style.opacity = String(clamp(p / 0.08, 0, 1));
  hdr.style.transform = `translateY(${{(1 - ht) * -24}}px)`;

  // Spin internal gears / arcs & blink server LEDs continuously
  spinners.forEach((sp) => {{
    sp.el.setAttribute('transform', `translate(${{sp.cx}},${{sp.cy}}) rotate(${{(p * sp.speed).toFixed(1)}}) translate(${{-sp.cx}},${{-sp.cy}})`);
    if (sp.cx === 0 && sp.cy === -4) sp.el.setAttribute('transform', `translate(0,-4) rotate(${{(p * sp.speed).toFixed(1)}})`);
    if (sp.cx === -26 && sp.cy === -12) sp.el.setAttribute('transform', `translate(-26,-12) rotate(${{(p * sp.speed).toFixed(1)}})`);
    if (sp.cx === 0 && sp.cy === -34) sp.el.setAttribute('transform', `rotate(${{(p * sp.speed).toFixed(1)}},0,-34)`);
  }});
  blinkers.forEach((bl, bi) => {{
    bl.setAttribute('opacity', (Math.sin(p * 18 + bi * 1.4) > 0 ? '1' : '0.35'));
  }});

  // Gentle continuous handheld drift + impact shake when alert stamp slams!
  let shakeX = 0, shakeY = 0;
  if (P.alert && p > 0.48 && p < 0.60) {{
    const decay = 1 - (p - 0.48) / 0.12;
    shakeX = Math.sin(p * 260) * 10 * decay;
    shakeY = Math.cos(p * 220) * 7 * decay;
  }}
  const driftX = Math.sin(p * Math.PI * 2) * 8;
  const driftY = Math.cos(p * Math.PI * 1.5) * 6;

  if (actorEls.length > 0) {{
    const n = actorEls.length;
    const span = 0.72 / n;
    const actIdx = Math.min(n - 1, Math.max(0, Math.floor((p - 0.08) / Math.max(0.10, span))));

    actorEls.forEach((a, i) => {{
      const start = 0.06 + i * span;
      const enter = easeOutBack((p - start) / 0.20);
      const vis = clamp((p - start) / 0.08, 0, 1);
      const isActive = (p >= start && i === actIdx && p < 0.90);
      const sc = (0.72 + 0.28 * enter) * (isActive ? 1.08 : 1.0);
      a.g.setAttribute('opacity', String(vis));
      a.g.setAttribute('transform', `translate(${{a.x}},${{a.y}}) scale(${{sc.toFixed(3)}})`);
      a.ring.setAttribute('opacity', isActive ? '0.85' : '0.0');
      a.ring.setAttribute('transform', `rotate(${{(p * 140).toFixed(1)}})`);
    }});

    edgeEls.forEach((e, i) => {{
      const es = 0.14 + i * span;
      const t = easeOut((p - es) / 0.20);
      e.path.setAttribute('stroke-dashoffset', String((e.len * (1 - t)).toFixed(1)));
      if (t >= 0.92) {{
        e.pkt.setAttribute('opacity', '1');
        const q = ((p - es) * 2.4) % 1;
        e.pkt.setAttribute('cx', ((1-q)*(1-q)*e.x1 + 2*(1-q)*q*e.cx + q*q*e.x2).toFixed(1));
        e.pkt.setAttribute('cy', ((1-q)*(1-q)*e.y1 + 2*(1-q)*q*e.cy + q*q*e.y2).toFixed(1));
      }} else e.pkt.setAttribute('opacity', '0');
    }});

    // Animated cursor smoothly glides to active actor and clicks!
    const act = actorEls[actIdx];
    const prev = actorEls[Math.max(0, actIdx - 1)];
    const localT = easeOut(((p - (0.08 + actIdx * span)) / Math.max(0.08, span)));
    const cx = prev.x + (act.x - prev.x) * localT + 52;
    const cy = prev.y + (act.y - prev.y) * localT + 46;
    cursor.setAttribute('opacity', p > 0.14 ? '1' : '0');
    cursor.setAttribute('transform', `translate(${{cx.toFixed(1)}},${{cy.toFixed(1)}})`);
    const clickP = Math.max(0, Math.min(1, (localT - 0.55) / 0.35));
    ripple.setAttribute('cx', (act.x + 48).toFixed(1));
    ripple.setAttribute('cy', (act.y + 42).toFixed(1));
    ripple.setAttribute('r', (14 + clickP * 44).toFixed(1));
    ripple.setAttribute('opacity', (clickP > 0 && clickP < 1 ? (1 - clickP) * 0.85 : 0).toFixed(2));

    const camF = (p > 0.12 && p < 0.88 && n >= 2) ? act : null;
    const tx = (camF ? (480 - camF.x) * 0.14 : 0) + driftX + shakeX;
    const ty = (camF ? (500 - camF.y) * 0.12 : 0) + driftY + shakeY;
    const cz = camF ? 1.07 : 1.02;
    stage.style.transform = `translate(${{tx.toFixed(1)}}px, ${{ty.toFixed(1)}}px) scale(${{cz.toFixed(3)}})`;
  }} else {{
    cursor.setAttribute('opacity', '0');
    ripple.setAttribute('opacity', '0');
    stage.style.transform = `translate(${{(driftX + shakeX).toFixed(1)}}px, ${{(driftY + shakeY).toFixed(1)}}px)`;
  }}

  edLines.forEach((item, i) => {{
    const t = easeOutBack((p - (0.12 + i * 0.14)) / 0.18);
    item.el.style.opacity = String(clamp((p - (0.12 + i * 0.14)) / 0.08, 0, 1));
    item.el.style.transform = `translateX(${{(1 - t) * -28}}px)`;
    if (item.strike) {{
      const st = easeOut((p - 0.44) / 0.20);
      item.strike.style.transform = `scaleX(${{st.toFixed(3)}})`;
    }}
  }});

  barEls.forEach((b, i) => {{
    const t = easeOut((p - (0.10 + i * 0.10)) / 0.42);
    const bh = b.h * t;
    b.rect.setAttribute('height', bh.toFixed(1));
    b.rect.setAttribute('y', (b.baseY - bh).toFixed(1));
    b.cap.setAttribute('y', (b.baseY - bh + 6).toFixed(1));
    b.cap.setAttribute('opacity', bh > 20 ? '0.45' : '0');
    b.valT.setAttribute('y', (b.baseY - bh - 24).toFixed(1));
    const v = b.target * t;
    b.valT.textContent = `${{Number.isInteger(b.target) ? Math.round(v) : v.toFixed(1)}}${{b.unit}}`;
  }});

  cellEls.forEach((c) => {{
    const wave = Math.sin((p * 6.5) + c.idx * 0.35) * 0.5 + 0.5;
    const show = p > (c.idx / cellEls.length) * 0.45;
    c.rect.setAttribute('opacity', show ? (c.hot ? (0.50 + 0.50 * wave).toFixed(2) : (0.18 + 0.54 * wave).toFixed(2)) : '0.06');
  }});

  if (P.alert && p > 0.48) {{
    const st = easeOutBack((p - 0.48) / 0.16);
    stampEl.style.opacity = '1';
    stampEl.style.transform = `rotate(6deg) scale(${{(1.75 - 0.75 * st).toFixed(3)}})`;
  }} else stampEl.style.opacity = '0';

  if (P.beats && P.beats.length > 0) {{
    const bi = Math.min(P.beats.length - 1, Math.floor(p * P.beats.length));
    const ct = P.beats[bi].callout;
    if (ct) {{
      calloutPill.textContent = ct;
      calloutPill.style.opacity = '1';
      calloutPill.style.transform = 'translateY(0px)';
    }}
  }}
}};

window.__setStudioProgress(0.84);
</script>
</body>
</html>
"""
