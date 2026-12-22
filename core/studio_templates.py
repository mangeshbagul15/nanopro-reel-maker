"""Studio-grade, pixel-perfect 9:16 HTML5 motion templates (Option A).

Instead of asking small/fast LLMs to invent raw HTML/CSS/SVG/JS from scratch on
every reel (which breaks layouts or falls back to one repetitive wireframe
torus), these 7 cohesive, animated templates consume only structured scene JSON
(title, subtitle, role, blocks, code_line, metrics, narration) and always render
crisp, full-bleed, high-contrast 9:16 frames inside Playwright Chromium.

Each template exposes ``window.__setStudioProgress(p)`` (0.0 -> 1.0) so frame
capture is 100% deterministic with smooth entrances, glowing active states,
animated chart bars, and typewriter code reveals.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple


_ACCENT_SCHEMES: List[Tuple[str, str, str]] = [
    ("#38bdf8", "#818cf8", "#22d3ee"),  # electric cyan / indigo
    ("#fb7185", "#f59e0b", "#fda4af"),  # coral / amber
    ("#34d399", "#38bdf8", "#6ee7b7"),  # emerald / cyan
    ("#a78bfa", "#38bdf8", "#c4b5fd"),  # violet / sky
    ("#fbbf24", "#fb7185", "#fde68a"),  # amber / rose
    ("#22d3ee", "#34d399", "#67e8f9"),  # teal / emerald
    ("#60a5fa", "#a78bfa", "#93c5fd"),  # royal blue / violet
]


def _clean_text(value: Any, limit: int = 80) -> str:
    txt = " ".join(str(value or "").replace("\r", " ").replace("\n", " ").split())
    return txt[:limit]


def _extract_blocks(scene: Mapping[str, Any], vd: Mapping[str, Any], limit: int = 4) -> List[str]:
    out: List[str] = []
    for raw in (vd.get("blocks") or vd.get("nodes") or vd.get("bullets") or vd.get("items") or []):
        lbl = _clean_text(raw.get("label") or raw.get("title") or raw.get("name") if isinstance(raw, Mapping) else raw, 34)
        if lbl and lbl.lower() not in {x.lower() for x in out}:
            out.append(lbl)
        if len(out) >= limit:
            break
    if not out:
        title = _clean_text(vd.get("title") or scene.get("title") or "Topic", 48)
        words = [w.strip(".,:;()[]{}") for w in title.split() if len(w.strip(".,:;()[]{}")) > 2]
        out = words[:3] or ["Input", "Engine", "Output"]
    return out[:limit]


def _extract_code(vd: Mapping[str, Any]) -> str:
    raw = str(vd.get("code_line") or vd.get("command") or vd.get("sql") or "").strip()
    if not raw:
        cs = str(vd.get("code_snippet") or "").strip()
        if cs and not re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", cs, re.I):
            raw = cs
    if re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", raw, re.I):
        return ""
    return raw[:220]


def _extract_metrics(vd: Mapping[str, Any], blocks: List[str]) -> List[Dict[str, Any]]:
    raw_m = vd.get("metrics") or vd.get("bars") or []
    out: List[Dict[str, Any]] = []
    for item in raw_m[:4]:
        if isinstance(item, Mapping):
            lbl = _clean_text(item.get("label") or item.get("name") or item.get("title"), 24)
            try:
                val = float(item.get("value") or item.get("score") or item.get("pct") or 70)
            except (TypeError, ValueError):
                val = 70.0
            unit = _clean_text(item.get("unit") or "", 10)
            if lbl:
                out.append({"label": lbl, "value": max(1.0, val), "unit": unit})
    if not out:
        # Derive clean visual comparison bars from the scene's own block labels.
        defaults = [88, 72, 95, 64]
        for i, b in enumerate(blocks[:4]):
            out.append({"label": b[:22], "value": float(defaults[i % len(defaults)]), "unit": "%"})
    return out


def choose_studio_template(scene: Mapping[str, Any], scene_idx: int, total_scenes: int) -> str:
    """Pick a diverse, content-accurate template for each scene (no repeats)."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    role = str(scene.get("role") or "").strip().lower()
    title = f"{vd.get('title') or scene.get('title') or ''}".lower()
    vmode = str(vd.get("visual_mode") or scene.get("visual_mode") or "").lower()
    code = _extract_code(vd)
    has_metrics = bool(vd.get("metrics") or vd.get("bars"))

    if scene_idx == 1 or role == "hook":
        return "hook_hero"
    if scene_idx == total_scenes or role in {"summary", "cta"} or any(k in title for k in ("summary", "takeaway", "wrap", "verdict", "final")):
        return "summary_checklist"
    if code and not has_metrics and any(k in vmode + " " + title for k in ("code", "sql", "terminal", "cli", "glue", "emr", "spark", "script", "query")):
        return "code_terminal"
    if has_metrics or any(k in title + " " + vmode for k in ("cost", "price", "metric", "speed", "bench", "chart", "scale", "performance", "economy")):
        return "metric_bars"
    if any(k in title + " " + vmode for k in (" vs ", "vs.", "compare", "comparison", "difference", "tradeoff", "choose", "which")):
        return "vs_split"
    if any(k in title + " " + vmode for k in ("pipeline", "flow", "arch", "stream", "etl", "process", "step", "journey", "workflow")):
        return "pipeline_flow"

    cycle = ["pipeline_flow", "vs_split", "kpi_grid", "metric_bars", "code_terminal"]
    return cycle[(scene_idx - 2) % len(cycle)]


def build_studio_template_html(
    scene: Mapping[str, Any],
    scene_idx: int,
    total_scenes: int = 7,
    width: int = 1080,
    height: int = 1920,
    watermark: str = "@MangeshDataAI",
    template_override: Optional[str] = None,
) -> str:
    """Return a complete, self-contained 9:16 HTML5 document for the scene."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    tpl = template_override or choose_studio_template(scene, scene_idx, total_scenes)
    primary, secondary, glow = _ACCENT_SCHEMES[(scene_idx - 1) % len(_ACCENT_SCHEMES)]

    title = _clean_text(vd.get("title") or scene.get("title") or f"Scene {scene_idx}", 44)
    subtitle = _clean_text(vd.get("subtitle") or scene.get("narration") or "", 78)
    role = _clean_text(scene.get("role") or "KEY POINT", 16).upper()
    blocks = _extract_blocks(scene, vd, limit=4)
    code_text = _extract_code(vd)
    metrics = _extract_metrics(vd, blocks)
    sub_safe = 400 if height >= 1600 else 190
    pad_x = max(36, int(width * 0.056))
    wm = _clean_text(watermark or "@MangeshDataAI", 28)

    payload = {
        "tpl": tpl,
        "sceneIdx": scene_idx,
        "totalScenes": total_scenes,
        "title": title,
        "subtitle": subtitle,
        "role": role,
        "blocks": blocks,
        "code": code_text,
        "metrics": metrics,
        "primary": primary,
        "secondary": secondary,
        "glow": glow,
        "wm": wm,
    }
    payload_json = json.dumps(payload, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width={width},initial-scale=1"/>
<style>
  :root {{
    --bg0:#050812; --bg1:#0b1224; --card:rgba(15,23,42,0.78);
    --line:rgba(148,163,184,0.22); --text:#f8fafc; --muted:#9fb2cc;
    --p:{primary}; --s:{secondary}; --g:{glow};
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  html, body {{
    width:{width}px; height:{height}px; overflow:hidden;
    background:var(--bg0); color:var(--text);
    font-family:'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif;
  }}
  .bg {{
    position:fixed; inset:0; z-index:0;
    background:
      radial-gradient(ellipse 85% 48% at 22% 10%, color-mix(in srgb, var(--p) 28%, transparent), transparent 62%),
      radial-gradient(ellipse 75% 44% at 86% 68%, color-mix(in srgb, var(--s) 24%, transparent), transparent 65%),
      linear-gradient(172deg, #070d1e 0%, #040711 58%, #070b18 100%);
  }}
  .grid-floor {{
    position:fixed; left:-20%; right:-20%; bottom:-6%; height:36%; z-index:0; opacity:0.32;
    background-image:
      linear-gradient(color-mix(in srgb, var(--p) 45%, transparent) 1.5px, transparent 1.5px),
      linear-gradient(90deg, color-mix(in srgb, var(--s) 38%, transparent) 1.5px, transparent 1.5px);
    background-size:64px 64px;
    transform:perspective(560px) rotateX(68deg); transform-origin:bottom center;
    mask-image:linear-gradient(to top, rgba(0,0,0,0.9), transparent 88%);
    -webkit-mask-image:linear-gradient(to top, rgba(0,0,0,0.9), transparent 88%);
  }}
  .dots {{
    position:fixed; inset:0; z-index:0; opacity:0.28;
    background-image:radial-gradient(rgba(226,232,240,0.22) 1.5px, transparent 1.5px);
    background-size:42px 42px;
    mask-image:radial-gradient(ellipse 90% 80% at 50% 42%, #000 30%, transparent 92%);
  }}
  .hud-top {{
    position:fixed; top:56px; left:{pad_x}px; right:{pad_x}px; z-index:10;
    display:flex; align-items:center; justify-content:space-between;
  }}
  .step-pill {{
    display:inline-flex; align-items:center; gap:12px;
    padding:10px 22px; border-radius:999px;
    background:rgba(15,23,42,0.82); border:1.5px solid color-mix(in srgb, var(--p) 60%, transparent);
    font-size:21px; font-weight:800; letter-spacing:0.08em; color:var(--g);
    box-shadow:0 0 28px color-mix(in srgb, var(--p) 25%, transparent);
  }}
  .step-dot {{
    width:11px; height:11px; border-radius:50%; background:var(--p);
    box-shadow:0 0 14px var(--p);
  }}
  .wm {{
    font-size:21px; font-weight:700; color:rgba(226,232,240,0.78);
    padding:8px 18px; border-radius:999px; background:rgba(15,23,42,0.65);
    border:1px solid rgba(148,163,184,0.25);
  }}
  .progress-rail {{
    position:fixed; top:0; left:0; right:0; height:8px; z-index:12;
    background:rgba(255,255,255,0.08);
  }}
  .progress-fill {{
    height:100%; width:100%; transform-origin:left center; transform:scaleX(0.15);
    background:linear-gradient(90deg, var(--p), var(--s), var(--g));
    box-shadow:0 0 20px var(--p);
  }}
  .stage {{
    position:relative; z-index:3; width:100%; height:100%;
    padding:146px {pad_x}px {sub_safe}px;
    display:flex; flex-direction:column; justify-content:space-between; gap:28px;
  }}
  .hdr {{ display:flex; flex-direction:column; gap:16px; }}
  .title {{
    font-size:74px; line-height:1.06; font-weight:900; letter-spacing:-0.03em;
    background:linear-gradient(110deg, #ffffff 10%, var(--g) 75%, var(--s) 100%);
    -webkit-background-clip:text; -webkit-text-fill-color:transparent;
    filter:drop-shadow(0 8px 28px color-mix(in srgb, var(--p) 28%, transparent));
  }}
  .subtitle {{
    font-size:31px; line-height:1.34; font-weight:500; color:var(--muted);
    max-width:96%;
  }}
  .accent-bar {{
    width:150px; height:8px; border-radius:999px;
    background:linear-gradient(90deg, var(--p), var(--s));
    box-shadow:0 0 22px color-mix(in srgb, var(--p) 55%, transparent);
  }}
  #body {{
    flex:1; display:flex; flex-direction:column; justify-content:center; gap:24px; min-height:0;
  }}
  /* Shared rich cards */
  .card {{
    background:var(--card); backdrop-filter:blur(18px);
    border:2px solid var(--line); border-radius:30px; padding:32px 36px;
    box-shadow:0 24px 60px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.08);
    will-change:transform, opacity;
  }}
  .card.hot {{
    border-color:color-mix(in srgb, var(--p) 80%, transparent);
    box-shadow:0 0 42px color-mix(in srgb, var(--p) 28%, transparent), 0 24px 60px rgba(0,0,0,0.5);
  }}
  /* HOOK HERO */
  .hero-stack {{ display:flex; flex-direction:column; gap:22px; }}
  .hero-item {{
    display:flex; align-items:center; gap:26px; padding:30px 34px;
    border-radius:28px; background:linear-gradient(135deg, rgba(15,23,42,0.92), rgba(15,23,42,0.68));
    border:2px solid color-mix(in srgb, var(--p) 45%, rgba(148,163,184,0.22));
  }}
  .hero-num {{
    min-width:78px; height:78px; border-radius:22px;
    display:grid; place-items:center; font-size:34px; font-weight:900; color:#04111f;
    background:linear-gradient(135deg, var(--p), var(--g));
    box-shadow:0 0 28px color-mix(in srgb, var(--p) 45%, transparent);
  }}
  .hero-lbl {{ font-size:38px; font-weight:800; color:#f8fafc; line-height:1.18; }}
  .hero-sub {{ font-size:24px; color:var(--muted); margin-top:4px; }}
  /* VS SPLIT */
  .vs-wrap {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
  .vs-card {{
    display:flex; flex-direction:column; gap:18px; padding:34px 28px; min-height:420px;
    border-radius:30px; background:rgba(15,23,42,0.88);
    border:2.5px solid var(--c, var(--p));
    box-shadow:0 0 36px color-mix(in srgb, var(--c, var(--p)) 24%, transparent), 0 20px 50px rgba(0,0,0,0.45);
  }}
  .vs-tag {{
    font-size:21px; font-weight:900; letter-spacing:0.1em; text-transform:uppercase;
    color:var(--c, var(--p));
  }}
  .vs-name {{ font-size:40px; font-weight:900; line-height:1.12; color:#fff; }}
  .vs-pill {{
    margin-top:auto; padding:14px 18px; border-radius:16px;
    background:color-mix(in srgb, var(--c, var(--p)) 16%, transparent);
    border:1.5px solid color-mix(in srgb, var(--c, var(--p)) 45%, transparent);
    font-size:24px; font-weight:700; color:#e2e8f0;
  }}
  .vs-badge {{
    align-self:center; margin-top:-6px; padding:12px 34px; border-radius:999px;
    background:linear-gradient(90deg, var(--p), var(--s)); color:#04101f;
    font-size:26px; font-weight:900; letter-spacing:0.12em;
  }}
  /* CODE TERMINAL */
  .term {{
    border-radius:28px; overflow:hidden; background:#070c17;
    border:2px solid color-mix(in srgb, var(--p) 75%, transparent);
    box-shadow:0 0 46px color-mix(in srgb, var(--p) 22%, transparent), 0 28px 66px rgba(0,0,0,0.62);
  }}
  .term-bar {{
    display:flex; align-items:center; gap:12px; padding:22px 28px;
    background:rgba(30,41,59,0.88); border-bottom:1px solid rgba(148,163,184,0.22);
  }}
  .tl {{ width:18px; height:18px; border-radius:50%; }}
  .term-title {{ margin-left:12px; font-family:'JetBrains Mono',Consolas,monospace; font-size:23px; color:#cbd5e1; font-weight:700; }}
  .term-body {{
    padding:34px 32px; font-family:'JetBrains Mono','Cascadia Code',Consolas,monospace;
    font-size:30px; line-height:1.55; color:#7dd3fc;
    white-space:pre-wrap; overflow-wrap:anywhere; word-break:break-word; min-height:240px;
  }}
  .cursor {{ display:inline-block; width:14px; height:32px; background:var(--g); vertical-align:middle; margin-left:4px; }}
  /* METRIC BARS */
  .chart-card {{ display:flex; flex-direction:column; gap:26px; padding:38px 34px; }}
  .bar-row {{ display:flex; flex-direction:column; gap:12px; }}
  .bar-meta {{ display:flex; justify-content:space-between; align-items:baseline; }}
  .bar-lbl {{ font-size:33px; font-weight:800; color:#f1f5f9; }}
  .bar-val {{ font-size:36px; font-weight:900; color:var(--g); }}
  .bar-track {{
    width:100%; height:34px; border-radius:999px; background:rgba(148,163,184,0.16);
    overflow:hidden; border:1px solid rgba(148,163,184,0.22);
  }}
  .bar-fill {{
    height:100%; border-radius:999px; width:0%;
    background:linear-gradient(90deg, var(--p), var(--s));
    box-shadow:0 0 24px color-mix(in srgb, var(--p) 55%, transparent);
  }}
  /* PIPELINE FLOW */
  .pipe-wrap {{ display:flex; flex-direction:column; align-items:stretch; gap:0; }}
  .pipe-node {{
    display:flex; align-items:center; gap:24px; padding:28px 32px;
    border-radius:26px; background:rgba(15,23,42,0.9);
    border:2px solid color-mix(in srgb, var(--p) 55%, transparent);
  }}
  .pipe-badge {{
    min-width:68px; height:68px; border-radius:20px; display:grid; place-items:center;
    background:linear-gradient(135deg, var(--p), var(--s));
    color:#04101f; font-size:28px; font-weight:900;
  }}
  .pipe-txt {{ font-size:36px; font-weight:800; color:#f8fafc; }}
  .pipe-conn {{
    height:48px; display:flex; justify-content:center; align-items:center;
  }}
  .pipe-line {{
    width:6px; height:100%; border-radius:999px; position:relative;
    background:linear-gradient(180deg, var(--p), var(--s));
    box-shadow:0 0 18px var(--p);
  }}
  .pipe-dot {{
    position:absolute; left:50%; transform:translateX(-50%); width:18px; height:18px;
    border-radius:50%; background:#fff; box-shadow:0 0 22px var(--g);
  }}
  /* KPI GRID */
  .kpi-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
  .kpi-tile {{
    padding:34px 28px; border-radius:28px; min-height:240px;
    display:flex; flex-direction:column; justify-content:space-between;
    background:linear-gradient(155deg, rgba(15,23,42,0.92), rgba(15,23,42,0.68));
    border:2px solid color-mix(in srgb, var(--p) 45%, rgba(148,163,184,0.22));
  }}
  .kpi-idx {{ font-size:22px; font-weight:900; color:var(--g); letter-spacing:0.08em; }}
  .kpi-val {{ font-size:36px; font-weight:900; color:#fff; line-height:1.15; }}
  /* SUMMARY CHECKLIST */
  .chk-list {{ display:flex; flex-direction:column; gap:22px; }}
  .chk-row {{
    display:flex; align-items:center; gap:24px; padding:30px 32px;
    border-radius:26px; background:rgba(15,23,42,0.9);
    border:2px solid color-mix(in srgb, #34d399 65%, transparent);
    box-shadow:0 0 30px rgba(52,211,153,0.16);
  }}
  .chk-icon {{
    min-width:64px; height:64px; border-radius:50%;
    display:grid; place-items:center; font-size:32px; font-weight:900;
    background:linear-gradient(135deg, #34d399, #22d3ee); color:#032016;
  }}
  .chk-txt {{ font-size:36px; font-weight:800; color:#f8fafc; }}
  /* Bottom info chips */
  .chip-row {{ display:flex; flex-wrap:wrap; gap:14px; }}
  .chip {{
    padding:12px 24px; border-radius:999px; font-size:24px; font-weight:700;
    background:rgba(15,23,42,0.82); border:1.5px solid color-mix(in srgb, var(--p) 50%, transparent);
    color:#e2e8f0;
  }}
</style>
</head>
<body>
  <div class="bg"></div>
  <div class="dots"></div>
  <div class="grid-floor"></div>
  <div class="progress-rail"><div class="progress-fill" id="pFill"></div></div>
  <div class="hud-top">
    <div class="step-pill"><span class="step-dot"></span><span id="roleTxt"></span></div>
    <div class="wm" id="wmTxt"></div>
  </div>
  <div class="stage">
    <div class="hdr">
      <div class="accent-bar"></div>
      <div class="title" id="titleTxt"></div>
      <div class="subtitle" id="subTxt"></div>
    </div>
    <div id="body"></div>
    <div class="chip-row" id="chipRow"></div>
  </div>

<script>
const P = {payload_json};
document.getElementById('roleTxt').textContent = `${{P.role}} · ${{P.sceneIdx}}/${{P.totalScenes}}`;
document.getElementById('wmTxt').textContent = P.wm;
document.getElementById('titleTxt').textContent = P.title;
document.getElementById('subTxt').textContent = P.subtitle;

const body = document.getElementById('body');
const chipRow = document.getElementById('chipRow');
const items = [];
const bars = [];
const dots = [];
let termEl = null;
let fullCode = '';

function addChip(txt) {{
  const c = document.createElement('div');
  c.className = 'chip';
  c.textContent = txt;
  chipRow.appendChild(c);
}}

if (P.tpl === 'hook_hero') {{
  const wrap = document.createElement('div'); wrap.className = 'hero-stack';
  P.blocks.slice(0, 3).forEach((b, i) => {{
    const el = document.createElement('div'); el.className = 'hero-item';
    el.innerHTML = `<div class="hero-num">0${{i+1}}</div><div><div class="hero-lbl">${{b}}</div><div class="hero-sub">Option ${{i+1}} · Key architecture path</div></div>`;
    wrap.appendChild(el); items.push(el);
  }});
  body.appendChild(wrap);
  addChip('⚡ Quick Decision Guide');
  addChip('🎯 Real Tradeoffs');
}} else if (P.tpl === 'vs_split') {{
  const wrap = document.createElement('div'); wrap.className = 'vs-wrap';
  const colors = ['#38bdf8', '#fb7185', '#34d399', '#a78bfa'];
  const pair = P.blocks.slice(0, 2);
  if (pair.length < 2) pair.push('Managed / Serverless');
  pair.forEach((b, i) => {{
    const el = document.createElement('div'); el.className = 'vs-card';
    el.style.setProperty('--c', colors[i]);
    const sub = P.blocks[i + 2] || (i === 0 ? 'Low Ops · Fast Start' : 'Deep Tuning · Full Control');
    el.innerHTML = `<div class="vs-tag">PATH ${{i+1}}</div><div class="vs-name">${{b}}</div><div class="vs-pill">${{sub}}</div>`;
    wrap.appendChild(el); items.push(el);
  }});
  body.appendChild(wrap);
  const vsb = document.createElement('div'); vsb.className = 'vs-badge'; vsb.textContent = 'COMPARE';
  body.appendChild(vsb); items.push(vsb);
}} else if (P.tpl === 'code_terminal') {{
  const t = document.createElement('div'); t.className = 'term';
  t.innerHTML = `<div class="term-bar"><span class="tl" style="background:#fb7185"></span><span class="tl" style="background:#fbbf24"></span><span class="tl" style="background:#34d399"></span><span class="term-title">production_job.py</span></div><div class="term-body" id="termBody"></div>`;
  body.appendChild(t); items.push(t);
  termEl = t.querySelector('#termBody');
  fullCode = P.code || P.blocks.map((b, i) => `# Step ${{i+1}}: ${{b}}`).join('\\n');
  P.blocks.slice(0, 3).forEach(addChip);
}} else if (P.tpl === 'metric_bars') {{
  const card = document.createElement('div'); card.className = 'card hot chart-card';
  const maxV = Math.max(100, ...P.metrics.map(m => m.value));
  P.metrics.slice(0, 4).forEach((m, i) => {{
    const row = document.createElement('div'); row.className = 'bar-row';
    const pct = Math.max(14, Math.min(100, (m.value / maxV) * 100));
    const displayVal = Number.isInteger(m.value) ? m.value : m.value.toFixed(1);
    row.innerHTML = `<div class="bar-meta"><span class="bar-lbl">${{m.label}}</span><span class="bar-val">${{displayVal}}${{m.unit}}</span></div><div class="bar-track"><div class="bar-fill"></div></div>`;
    card.appendChild(row); items.push(row);
    bars.push({{ el: row.querySelector('.bar-fill'), pct }});
  }});
  body.appendChild(card);
  addChip('📊 Relative Comparison');
}} else if (P.tpl === 'pipeline_flow') {{
  const wrap = document.createElement('div'); wrap.className = 'pipe-wrap';
  P.blocks.slice(0, 4).forEach((b, i) => {{
    const n = document.createElement('div'); n.className = 'pipe-node';
    n.innerHTML = `<div class="pipe-badge">${{i+1}}</div><div class="pipe-txt">${{b}}</div>`;
    wrap.appendChild(n); items.push(n);
    if (i < Math.min(4, P.blocks.length) - 1) {{
      const conn = document.createElement('div'); conn.className = 'pipe-conn';
      conn.innerHTML = `<div class="pipe-line"><span class="pipe-dot"></span></div>`;
      wrap.appendChild(conn);
      dots.push(conn.querySelector('.pipe-dot'));
    }}
  }});
  body.appendChild(wrap);
  addChip('🔄 End-to-End Flow');
}} else if (P.tpl === 'kpi_grid') {{
  const grid = document.createElement('div'); grid.className = 'kpi-grid';
  P.blocks.slice(0, 4).forEach((b, i) => {{
    const tile = document.createElement('div'); tile.className = 'kpi-tile';
    tile.innerHTML = `<div class="kpi-idx">NODE 0${{i+1}}</div><div class="kpi-val">${{b}}</div>`;
    grid.appendChild(tile); items.push(tile);
  }});
  body.appendChild(grid);
  addChip('🧩 Architecture Breakdown');
}} else {{
  const wrap = document.createElement('div'); wrap.className = 'chk-list';
  P.blocks.slice(0, 4).forEach((b) => {{
    const row = document.createElement('div'); row.className = 'chk-row';
    row.innerHTML = `<div class="chk-icon">✓</div><div class="chk-txt">${{b}}</div>`;
    wrap.appendChild(row); items.push(row);
  }});
  body.appendChild(wrap);
  addChip('✅ Final Takeaway');
  addChip('Save for Reference');
}}

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOut(t) {{ return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }}

window.__setStudioProgress = function(p) {{
  p = clamp(Number(p) || 0, 0, 1);
  const pf = document.getElementById('pFill');
  if (pf) pf.style.transform = `scaleX(${{Math.max(0.06, p)}})`;

  const n = Math.max(1, items.length);
  items.forEach((el, i) => {{
    const start = (i / n) * 0.55;
    const t = easeOut((p - start) / 0.28);
    el.style.opacity = String(0.18 + t * 0.82);
    el.style.transform = `translateY(${{(1 - t) * 34}}px) scale(${{0.96 + t * 0.04}})`;
    if (p >= start + 0.05 && p <= start + (0.95 / n)) {{
      el.classList.add('hot');
    }} else {{
      el.classList.remove('hot');
    }}
  }});

  bars.forEach((b, i) => {{
    const start = i * 0.08;
    const t = easeOut((p - start) / 0.55);
    b.el.style.width = `${{(b.pct * t).toFixed(1)}}%`;
  }});

  dots.forEach((d, i) => {{
    const dp = ((p * 2.1) - i * 0.25) % 1;
    const y = dp < 0 ? dp + 1 : dp;
    d.style.top = `${{(y * 80).toFixed(1)}}%`;
  }});

  if (termEl && fullCode) {{
    const count = Math.max(1, Math.round(fullCode.length * easeOut(p / 0.72)));
    termEl.textContent = fullCode.slice(0, count);
    const cur = document.createElement('span');
    cur.className = 'cursor';
    cur.style.opacity = (Math.floor(p * 12) % 2 === 0) ? '1' : '0.2';
    termEl.appendChild(cur);
  }}
}};

window.__setStudioProgress(0.65);
</script>
</body>
</html>
"""
