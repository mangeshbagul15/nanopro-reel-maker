"""Living Diagram Studio — Ref1/Ref2/Ref3-grade programmatic 9:16 motion engine.

Instead of drawing repetitive rectangular text-box cards, every scene renders
an open, uncluttered canvas with **real animated vector actors** (Phone UI,
Server Rack, Database Cylinder, Cloud Node, Container Cube, Security Shield,
Laptop, Code Diff with red strikethrough / green highlight, Neural/Cluster Grid,
and Vertical Probability Bars) connected by **self-drawing curved SVG arrows**,
**traveling glowing data packets**, **live state transitions** (active -> warn/
rejected -> verified), **slanted stamp badges**, and **smooth camera pan/zoom**
focusing on each beat as the voice speaks.

100% programmatic SVG/CSS/JS — zero stock images, zero copyright risk, zero
hardcoded topic tables or fake percentages.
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

    # Mostly crisp deep slate like ref1/ref2/ref3; light editorial polarity on every 4th hash
    is_light = (seed % 4 == 0) if not _valid_hex(meta.get("base")) else (_lum(str(meta.get("base"))) > 0.55)
    bg = _valid_hex(meta.get("base")) or ("#f7f4ef" if is_light else "#070b14")
    surface = _valid_hex(meta.get("surface")) or ("#ffffff" if is_light else "#0f1729")
    primary = _valid_hex(meta.get("primary")) or _valid_hex(vd.get("accent")) or (pal[2] if len(pal) >= 3 else _hsl_hex(hue, 0.80, 0.48 if is_light else 0.58))
    secondary = _valid_hex(meta.get("secondary")) or (pal[3] if len(pal) >= 4 else _hsl_hex(hue + 145.0, 0.72, 0.48 if is_light else 0.62))
    text = "#0f172a" if is_light else "#f1f5f9"
    muted = "#64748b" if is_light else "#7d92b2"
    grid_line = "rgba(15,23,42,0.06)" if is_light else "rgba(148,163,184,0.065)"
    ok = "#059669" if is_light else "#34d399"
    err = "#e11d48" if is_light else "#fb7185"
    warn = "#d97706" if is_light else "#fbbf24"
    return {
        "bg": bg, "surface": surface, "primary": primary, "secondary": secondary,
        "text": text, "muted": muted, "grid": grid_line, "ok": ok, "err": err, "warn": warn,
        "is_light": "1" if is_light else "0",
    }


def _actor_kind(node: Mapping[str, Any], idx: int) -> str:
    """Map node structural role or label semantics to a clean SVG actor glyph."""
    role = str(node.get("role") or "").lower()
    lbl = str(node.get("label") or "").lower()
    combined = f"{role} {lbl}"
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
            if not lbl:
                continue
            actors.append({
                "id": f"n{i+1}",
                "label": lbl,
                "role": str(raw.get("role") or "") if isinstance(raw, Mapping) else "",
                "state": "active",
                "kind": _actor_kind({"label": lbl}, i),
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
    if code and any(k in grammar + " " + vmode for k in ("terminal", "code", "diff", "cli", "sql", "mistake")):
        return "code_spotlight"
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
    """Return a self-contained Ref1/Ref2/Ref3-style living vector diagram HTML5 document."""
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
            "callout": " ".join(str(b.get("callout_text") or "").split())[:26],
        }
        for b in beats_raw[:5]
    ]
    alert_badge = " ".join(str(vd.get("alert_badge") or "").split())[:22]
    sub_safe = 390 if height >= 1600 else 180

    payload = {
        "mode": mode,
        "sceneIdx": scene_idx,
        "totalScenes": total_scenes,
        "title": title,
        "eyebrow": eyebrow,
        "subtitle": subtitle,
        "actors": actors,
        "edges": edges,
        "beats": beats,
        "code": code,
        "metrics": metrics,
        "alert": alert_badge,
        "th": th,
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
  /* Subtle clean studio lighting + fine architectural grid (ref1/ref2/ref3 style) */
  .bg {{
    position:fixed; inset:0; z-index:0;
    background:
      radial-gradient(ellipse 75% 42% at 50% 18%, color-mix(in srgb, var(--p) 18%, transparent), transparent 68%),
      radial-gradient(ellipse 70% 40% at 50% 72%, color-mix(in srgb, var(--s) 12%, transparent), transparent 70%),
      var(--bg);
  }}
  .grid {{
    position:fixed; inset:0; z-index:0;
    background-image:
      linear-gradient({th['grid']} 1.5px, transparent 1.5px),
      linear-gradient(90deg, {th['grid']} 1.5px, transparent 1.5px);
    background-size:72px 72px;
    mask-image:radial-gradient(ellipse 85% 75% at 50% 44%, #000 35%, transparent 94%);
    -webkit-mask-image:radial-gradient(ellipse 85% 75% at 50% 44%, #000 35%, transparent 94%);
  }}
  .top-rail {{
    position:fixed; top:58px; left:64px; right:64px; z-index:20;
    display:flex; align-items:center; gap:18px;
  }}
  .rail-track {{ flex:1; height:5px; border-radius:999px; background:rgba(148,163,184,0.20); overflow:hidden; }}
  .rail-fill {{ height:100%; width:100%; transform-origin:left center; transform:scaleX(0.05); background:linear-gradient(90deg, var(--p), var(--s)); }}
  .rail-txt {{ font-size:20px; font-weight:800; letter-spacing:0.1em; color:var(--mut); white-space:nowrap; }}

  .hdr {{
    position:fixed; top:112px; left:64px; right:64px; z-index:15;
    display:flex; flex-direction:column; gap:12px;
  }}
  .eyebrow {{
    font-size:22px; font-weight:800; letter-spacing:0.14em; color:var(--warn);
    display:flex; align-items:center; gap:10px;
  }}
  .eyebrow::before {{ content:''; width:24px; height:4px; border-radius:4px; background:var(--p); }}
  .title {{
    font-size:66px; line-height:1.06; font-weight:900; letter-spacing:-0.03em; color:var(--txt);
  }}
  .sub {{ font-size:26px; color:var(--mut); font-weight:500; }}

  /* Camera viewport — smooth pan/zoom over the living diagram canvas */
  .cam-view {{
    position:fixed; left:0; right:0; top:320px; bottom:{sub_safe}px; z-index:5;
    display:flex; align-items:center; justify-content:center; overflow:visible;
  }}
  #stage {{
    position:relative; width:960px; height:1060px;
    transform-origin:50% 50%; will-change:transform;
  }}
  svg#sceneSvg {{ position:absolute; inset:0; width:960px; height:1060px; overflow:visible; }}

  /* Stamp badge (ref2 style: slanted floating pill) */
  .stamp {{
    position:absolute; right:24px; top:16px; z-index:12;
    padding:10px 24px; border-radius:10px;
    background:var(--err); color:#fff; font-size:24px; font-weight:900; letter-spacing:0.08em;
    transform:rotate(6deg) scale(0.4); opacity:0;
    box-shadow:0 12px 32px color-mix(in srgb, var(--err) 45%, transparent);
  }}
  /* Callout pill (bottom of diagram) */
  .callout {{
    position:fixed; left:64px; right:64px; bottom:{sub_safe - 10}px; z-index:16;
    display:flex; justify-content:center;
  }}
  .callout-pill {{
    padding:14px 30px; border-radius:999px;
    background:color-mix(in srgb, var(--surf) 92%, transparent);
    border:2px solid var(--p); color:var(--p);
    font-size:25px; font-weight:800; letter-spacing:0.04em; opacity:0; transform:translateY(14px);
    box-shadow:0 0 30px color-mix(in srgb, var(--p) 22%, transparent);
  }}
  /* Code editor overlay (ref2 style: clean dark editor + green fix / red strike) */
  .editor {{
    position:absolute; left:36px; right:36px; top:150px;
    border-radius:26px; overflow:hidden; background:#0a0f1c;
    border:2.5px solid rgba(148,163,184,0.32);
    box-shadow:0 28px 70px rgba(0,0,0,0.55);
  }}
  .ed-bar {{
    display:flex; align-items:center; gap:12px; padding:22px 28px;
    background:rgba(30,41,59,0.75); border-bottom:1px solid rgba(148,163,184,0.18);
  }}
  .dot {{ width:15px; height:15px; border-radius:50%; }}
  .ed-body {{ padding:34px 30px; display:flex; flex-direction:column; gap:14px; font-family:'JetBrains Mono','Cascadia Code',Consolas,monospace; font-size:28px; line-height:1.5; }}
  .ed-line {{ padding:12px 18px; border-radius:12px; color:#e2e8f0; white-space:pre-wrap; overflow-wrap:anywhere; border-left:5px solid transparent; opacity:0; transform:translateX(-24px); }}
  .ed-line.fix {{ background:rgba(16,185,129,0.16); border-left-color:#34d399; color:#a7f3d0; }}
  .ed-line.bad {{ background:rgba(244,63,94,0.14); border-left-color:#fb7185; color:#fda4af; text-decoration:line-through; }}
</style>
</head>
<body>
  <div class="bg"></div>
  <div class="grid"></div>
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

document.getElementById('railTxt').textContent = `${{P.sceneIdx}} / ${{P.totalScenes}}`;
document.getElementById('eyeTxt').textContent = P.eyebrow;
document.getElementById('titleTxt').textContent = P.title;
document.getElementById('subTxt').textContent = P.subtitle;

function mk(tag, attrs, parent) {{
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {{}})) el.setAttribute(k, String(v));
  if (parent) parent.appendChild(el);
  return el;
}}

// Defs for crisp neon glow filters
const defs = mk('defs', {{}}, svg);
const fGlow = mk('filter', {{ id:'glow', x:'-40%', y:'-40%', width:'180%', height:'180%' }}, defs);
mk('feGaussianBlur', {{ stdDeviation:'10', result:'b' }}, fGlow);
const fm = mk('feMerge', {{}}, fGlow);
mk('feMergeNode', {{ in:'b' }}, fm);
mk('feMergeNode', {{ in:'SourceGraphic' }}, fm);

const arrMk = mk('marker', {{ id:'arr', viewBox:'0 0 12 12', refX:'9', refY:'6', markerWidth:'10', markerHeight:'10', orient:'auto-start-reverse' }}, defs);
mk('path', {{ d:'M 0 1 L 11 6 L 0 11 z', fill: th.primary }}, arrMk);
const arrErr = mk('marker', {{ id:'arrErr', viewBox:'0 0 12 12', refX:'9', refY:'6', markerWidth:'10', markerHeight:'10', orient:'auto-start-reverse' }}, defs);
mk('path', {{ d:'M 0 1 L 11 6 L 0 11 z', fill: th.err }}, arrErr);

// Draw crisp sculpted vector actor icons (ref1 / ref2 / ref3 language)
function drawActorIcon(g, kind, color) {{
  const s = {{ stroke: color, 'stroke-width': 4, fill: th.surface, 'stroke-linecap':'round', 'stroke-linejoin':'round' }};
  if (kind === 'phone') {{
    mk('rect', {{ x:-58, y:-92, width:116, height:184, rx:22, ...s }}, g);
    mk('circle', {{ cx:0, cy:-32, r:20, stroke:color, 'stroke-width':3, fill:'none' }}, g);
    mk('line', {{ x1:-28, y1:12, x2:28, y2:12, stroke:color, 'stroke-width':4, 'stroke-linecap':'round', opacity:0.65 }}, g);
    mk('line', {{ x1:-22, y1:30, x2:22, y2:30, stroke:color, 'stroke-width':4, 'stroke-linecap':'round', opacity:0.45 }}, g);
    mk('rect', {{ x:-34, y:52, width:68, height:22, rx:11, fill:color, opacity:0.25, stroke:color, 'stroke-width':2.5 }}, g);
  }} else if (kind === 'laptop') {{
    mk('rect', {{ x:-76, y:-58, width:152, height:98, rx:12, ...s }}, g);
    mk('line', {{ x1:-50, y1:-22, x2:18, y2:-22, stroke:color, 'stroke-width':4, 'stroke-linecap':'round' }}, g);
    mk('line', {{ x1:-50, y1:-2, x2:44, y2:-2, stroke:color, 'stroke-width':4, 'stroke-linecap':'round', opacity:0.6 }}, g);
    mk('path', {{ d:'M -98 46 L 98 46 L 84 64 L -84 64 Z', fill:color, opacity:0.28, stroke:color, 'stroke-width':3 }}, g);
  }} else if (kind === 'database') {{
    mk('ellipse', {{ cx:0, cy:-46, rx:66, ry:22, ...s }}, g);
    mk('path', {{ d:'M -66 -46 L -66 44 A 66 22 0 0 0 66 44 L 66 -46', ...s }}, g);
    mk('path', {{ d:'M -66 -4 A 66 22 0 0 0 66 -4', fill:'none', stroke:color, 'stroke-width':3, opacity:0.65 }}, g);
    mk('ellipse', {{ cx:0, cy:-46, rx:66, ry:22, fill:color, opacity:0.22 }}, g);
  }} else if (kind === 'shield') {{
    mk('circle', {{ cx:0, cy:0, r:72, fill:color, opacity:0.14, stroke:color, 'stroke-width':4.5 }}, g);
    mk('path', {{ d:'M 0 -46 L 38 -30 L 32 16 L 0 46 L -32 16 L -38 -30 Z', fill:th.surface, stroke:color, 'stroke-width':4 }}, g);
    mk('path', {{ d:'M -12 4 L -2 14 L 18 -10', fill:'none', stroke:color, 'stroke-width':5, 'stroke-linecap':'round', 'stroke-linejoin':'round' }}, g);
  }} else if (kind === 'container') {{
    mk('polygon', {{ points:'0,-66 64,-34 64,34 0,66 -64,34 -64,-34', ...s }}, g);
    mk('polyline', {{ points:'-64,-34 0,-2 64,-34', fill:'none', stroke:color, 'stroke-width':3.5 }}, g);
    mk('line', {{ x1:0, y1:-2, x2:0, y2:66, stroke:color, 'stroke-width':3.5 }}, g);
    mk('polygon', {{ points:'0,-66 64,-34 0,-2 -64,-34', fill:color, opacity:0.24 }}, g);
  }} else if (kind === 'cloud') {{
    mk('path', {{ d:'M -46 32 H 48 A 30 30 0 0 0 46 -28 A 42 42 0 0 0 -32 -22 A 28 28 0 0 0 -46 32 Z', ...s }}, g);
    mk('path', {{ d:'M -46 32 H 48 A 30 30 0 0 0 46 -28 A 42 42 0 0 0 -32 -22 A 28 28 0 0 0 -46 32 Z', fill:color, opacity:0.16 }}, g);
  }} else {{
    // server rack
    for (const ry of [-56, -8, 40]) {{
      mk('rect', {{ x:-68, y:ry - 18, width:136, height:36, rx:10, ...s }}, g);
      mk('circle', {{ cx:-44, cy:ry, r:6, fill:color }}, g);
      mk('line', {{ x1:-22, y1:ry, x2:48, y2:ry, stroke:color, 'stroke-width':3.5, 'stroke-linecap':'round', opacity:0.6 }}, g);
    }}
  }}
}}

// Build mode-specific living stage
const actorEls = [];
const edgeEls = [];
const barEls = [];
const cellEls = [];
const edLines = [];
const actorCoords = [];
const stampEl = document.getElementById('stampEl');
const calloutPill = document.getElementById('calloutPill');

if (P.mode === 'code_spotlight') {{
  const ed = document.createElement('div'); ed.className = 'editor';
  ed.innerHTML = `<div class="ed-bar"><span class="dot" style="background:#fb7185"></span><span class="dot" style="background:#fbbf24"></span><span class="dot" style="background:#34d399"></span></div><div class="ed-body" id="edBody"></div>`;
  stage.appendChild(ed);
  const edBody = ed.querySelector('#edBody');
  const rawLines = (P.code || P.actors.map(a => a.label).join('\\n')).split(/\\n|;\\s*/).map(x => x.trim()).filter(Boolean).slice(0, 6);
  rawLines.forEach((ln, i) => {{
    const div = document.createElement('div');
    const isLast = i === rawLines.length - 1;
    div.className = 'ed-line' + (isLast ? ' fix' : (i === 0 && rawLines.length >= 3 ? ' bad' : ''));
    div.textContent = ln;
    edBody.appendChild(div);
    edLines.push(div);
  }});
}} else if (P.mode === 'prob_bars') {{
  const ms = P.metrics.slice(0, 5);
  const maxV = Math.max(1, ...ms.map(m => m.value));
  const barW = 112, gap = (780 - ms.length * barW) / Math.max(1, ms.length + 1);
  const baseY = 740, maxH = 480;
  mk('line', {{ x1:70, y1:baseY, x2:890, y2:baseY, stroke:th.muted, 'stroke-width':3, opacity:0.45 }}, svg);
  ms.forEach((m, i) => {{
    const x = 90 + gap + i * (barW + gap);
    const h = Math.max(40, (m.value / maxV) * maxH);
    const isTop = m.value === Math.max(...ms.map(x => x.value));
    const col = isTop ? th.primary : th.secondary;
    const rect = mk('rect', {{ x, y: baseY, width: barW, height: 0, rx: 14, fill: col, opacity: isTop ? 1 : 0.65, filter: isTop ? 'url(#glow)' : '' }}, svg);
    const valT = mk('text', {{ x: x + barW/2, y: baseY - 22, 'text-anchor':'middle', fill: col, 'font-size':34, 'font-weight':900 }}, svg);
    valT.textContent = `0${{m.unit}}`;
    const lblT = mk('text', {{ x: x + barW/2, y: baseY + 52, 'text-anchor':'middle', fill: th.text, 'font-size':26, 'font-weight':700 }}, svg);
    lblT.textContent = m.label.slice(0, 12);
    barEls.push({{ rect, valT, baseY, h, target: m.value, unit: m.unit }});
  }});
}} else if (P.mode === 'matrix_stage') {{
  // Ref2-style 10x6 live cluster/node matrix + glowing active cells
  const cols = 10, rows = 6, cw = 54, ch = 54, gx = 20, gy = 20;
  const startX = (960 - (cols * cw + (cols - 1) * gx)) / 2;
  const startY = 210;
  mk('rect', {{ x: startX - 36, y: startY - 40, width: cols * cw + (cols - 1) * gx + 72, height: rows * ch + (rows - 1) * gy + 80, rx: 28, fill: th.surface, stroke: th.primary, 'stroke-width': 3, opacity: 0.9 }}, svg);
  for (let r = 0; r < rows; r++) {{
    for (let c = 0; c < cols; c++) {{
      const rect = mk('rect', {{
        x: startX + c * (cw + gx), y: startY + r * (ch + gy), width: cw, height: ch, rx: 10,
        fill: ((r * 7 + c * 3) % 11 === 0) ? th.err : th.primary,
        opacity: 0.16,
      }}, svg);
      cellEls.push({{ rect, hot: ((r * 7 + c * 3) % 11 === 0), idx: r * cols + c }});
    }}
  }}
}} else {{
  // Living vector flow / pair battle (ref1 style!)
  const n = P.actors.length;
  const posTemplates = {{
    1: [[480, 480]],
    2: [[240, 460], [720, 460]],
    3: [[240, 310], [720, 310], [480, 720]],
    4: [[250, 290], [710, 290], [250, 730], [710, 730]],
    5: [[250, 250], [710, 250], [480, 520], [250, 790], [710, 790]],
  }};
  const coords = posTemplates[Math.min(5, Math.max(1, n))] || posTemplates[3];
  const idMap = {{}};
  P.actors.forEach((a, i) => {{
    const [x, y] = coords[i];
    idMap[a.id] = [x, y];
    actorCoords.push([x, y]);
  }});

  // Draw curved edges FIRST (behind icons)
  P.edges.forEach((e, i) => {{
    const a = idMap[e.from], b = idMap[e.to];
    if (!a || !b) return;
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const dist = Math.hypot(dx, dy) || 1;
    const pad = 108;
    const x1 = a[0] + (dx / dist) * pad, y1 = a[1] + (dy / dist) * pad;
    const x2 = b[0] - (dx / dist) * pad, y2 = b[1] - (dy / dist) * pad;
    const cx = (x1 + x2) / 2 - (dy / dist) * 42;
    const cy = (y1 + y2) / 2 + (dx / dist) * 42;
    const dStr = `M ${{x1.toFixed(1)}} ${{y1.toFixed(1)}} Q ${{cx.toFixed(1)}} ${{cy.toFixed(1)}} ${{x2.toFixed(1)}} ${{y2.toFixed(1)}}`;
    const isErr = e.label.toLowerCase().includes('fail') || e.label.toLowerCase().includes('err') || e.label.toLowerCase().includes('reject');
    const col = isErr ? th.err : th.primary;
    const path = mk('path', {{ d: dStr, fill:'none', stroke:col, 'stroke-width':5, 'marker-end': isErr ? 'url(#arrErr)' : 'url(#arr)', filter:'url(#glow)' }}, svg);
    const len = path.getTotalLength ? path.getTotalLength() : 280;
    path.setAttribute('stroke-dasharray', `${{len}} ${{len}}`);
    path.setAttribute('stroke-dashoffset', String(len));
    const pkt = mk('circle', {{ r:10, fill:'#fff', stroke:col, 'stroke-width':4, opacity:0, filter:'url(#glow)' }}, svg);
    edgeEls.push({{ path, pkt, len, x1, y1, cx, cy, x2, y2 }});
  }});

  // Draw sculpted actor icons
  P.actors.forEach((a, i) => {{
    const [x, y] = coords[i];
    const col = (i % 2 === 0) ? th.primary : th.secondary;
    const g = mk('g', {{ transform:`translate(${{x}},${{y}}) scale(0.6)`, opacity:0 }}, svg);
    const ring = mk('circle', {{ cx:0, cy:0, r:112, fill:'none', stroke:col, 'stroke-width':3.5, opacity:0, filter:'url(#glow)' }}, g);
    drawActorIcon(g, a.kind, col);
    const lbl = mk('text', {{ x:0, y:134, 'text-anchor':'middle', fill:th.text, 'font-size':30, 'font-weight':800 }}, g);
    lbl.textContent = a.label;
    const stT = mk('text', {{ x:0, y:166, 'text-anchor':'middle', fill:col, 'font-size':19, 'font-weight':800, 'letter-spacing':'0.1em' }}, g);
    stT.textContent = (a.role || a.kind).toUpperCase();
    actorEls.push({{ g, ring, x, y, col, stT, state: a.state }});
  }});
}}

if (P.alert) stampEl.textContent = P.alert.toUpperCase();

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutBack(t) {{ t = clamp(t, 0, 1); const c1 = 1.5, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); }}
function easeOut(t) {{ return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }}

window.__setStudioProgress = function(p) {{
  p = clamp(Number(p) || 0, 0, 1);
  document.getElementById('railFill').style.transform = `scaleX(${{Math.max(0.03, p)}})`;

  // Header entrance
  const ht = easeOutBack(p / 0.14);
  const hdr = document.getElementById('hdr');
  hdr.style.opacity = String(clamp(p / 0.08, 0, 1));
  hdr.style.transform = `translateY(${{(1 - ht) * -22}}px)`;

  // Actors + self-drawing edges + traveling packets + camera zoom/pan
  if (actorEls.length > 0) {{
    const n = actorEls.length;
    const span = 0.72 / n;
    const actIdx = Math.min(n - 1, Math.max(0, Math.floor((p - 0.08) / Math.max(0.10, span))));

    actorEls.forEach((a, i) => {{
      const start = 0.06 + i * span;
      const enter = easeOutBack((p - start) / 0.20);
      const vis = clamp((p - start) / 0.08, 0, 1);
      const isActive = (p >= start && i === actIdx && p < 0.90);
      const sc = (0.72 + 0.28 * enter) * (isActive ? 1.07 : 1.0);
      a.g.setAttribute('opacity', String(vis));
      a.g.setAttribute('transform', `translate(${{a.x}},${{a.y}}) scale(${{sc.toFixed(3)}})`);
      a.ring.setAttribute('opacity', isActive ? '0.65' : '0.0');
    }});

    edgeEls.forEach((e, i) => {{
      const es = 0.14 + i * span;
      const t = easeOut((p - es) / 0.20);
      e.path.setAttribute('stroke-dashoffset', String((e.len * (1 - t)).toFixed(1)));
      if (t >= 0.95) {{
        e.pkt.setAttribute('opacity', '1');
        const q = ((p - es) * 2.2) % 1;
        const bx = (1-q)*(1-q)*e.x1 + 2*(1-q)*q*e.cx + q*q*e.x2;
        const by = (1-q)*(1-q)*e.y1 + 2*(1-q)*q*e.cy + q*q*e.y2;
        e.pkt.setAttribute('cx', bx.toFixed(1));
        e.pkt.setAttribute('cy', by.toFixed(1));
      }} else {{
        e.pkt.setAttribute('opacity', '0');
      }}
    }});

    // Smooth camera focus gently tracking active actor (ref3 feel)
    const camF = (p > 0.12 && p < 0.88 && n >= 2) ? actorEls[actIdx] : null;
    const tx = camF ? (480 - camF.x) * 0.14 : 0;
    const ty = camF ? (500 - camF.y) * 0.12 : 0;
    const cz = camF ? 1.07 : 1.0;
    stage.style.transform = `translate(${{tx.toFixed(1)}}px, ${{ty.toFixed(1)}}px) scale(${{cz.toFixed(3)}})`;
  }}

  // Code spotlight lines
  edLines.forEach((el, i) => {{
    const t = easeOutBack((p - (0.12 + i * 0.14)) / 0.18);
    el.style.opacity = String(clamp((p - (0.12 + i * 0.14)) / 0.08, 0, 1));
    el.style.transform = `translateX(${{(1 - t) * -28}}px)`;
  }});

  // Vertical probability / metric bars
  barEls.forEach((b, i) => {{
    const t = easeOut((p - (0.10 + i * 0.10)) / 0.42);
    const bh = b.h * t;
    b.rect.setAttribute('height', bh.toFixed(1));
    b.rect.setAttribute('y', (b.baseY - bh).toFixed(1));
    b.valT.setAttribute('y', (b.baseY - bh - 22).toFixed(1));
    const v = b.target * t;
    b.valT.textContent = `${{Number.isInteger(b.target) ? Math.round(v) : v.toFixed(1)}}${{b.unit}}`;
  }});

  // Cluster / neural matrix live wave
  cellEls.forEach((c) => {{
    const wave = Math.sin((p * 6.5) + c.idx * 0.35) * 0.5 + 0.5;
    const show = p > (c.idx / cellEls.length) * 0.45;
    c.rect.setAttribute('opacity', show ? (c.hot ? (0.45 + 0.55 * wave).toFixed(2) : (0.18 + 0.52 * wave).toFixed(2)) : '0.06');
  }});

  // Stamp slam
  if (P.alert && p > 0.48) {{
    const st = easeOutBack((p - 0.48) / 0.16);
    stampEl.style.opacity = '1';
    stampEl.style.transform = `rotate(6deg) scale(${{(1.7 - 0.7 * st).toFixed(3)}})`;
  }} else {{
    stampEl.style.opacity = '0';
  }}

  // Live beat callout pill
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

window.__setStudioProgress(0.75);
</script>
</body>
</html>
"""
