"""Dynamic, data-driven 9:16 kinetic motion templates (zero hardcoded topic rules).

Every color, label, metric, code snippet, and template choice comes strictly
from the AI Director's scene JSON (``visual_data`` / ``palette_meta`` /
``metrics`` / ``code_line`` / ``blocks`` / ``title`` / ``subtitle`` / ``role``).
There are:
  - NO hardcoded topic-keyword lookup tables
  - NO hardcoded placeholder percentages (``metric_bars`` runs only with real metrics)
  - NO hardcoded filler taglines (no fake "Core pillar #1", "Fast & Managed", etc.)
  - NO static stock/AI images (100% programmatic, copyright-free motion graphics)
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple


# Structural surface presets (polarity/geometry only — colors come from AI/palette)
_SURFACE_STYLES: List[Dict[str, str]] = [
    {"id": "sharp_grid", "radius": "6px", "font": "'JetBrains Mono','Cascadia Code','Segoe UI','Noto Sans Devanagari',monospace", "overlay": "grid"},
    {"id": "soft_glass", "radius": "28px", "font": "'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif", "overlay": "dots"},
    {"id": "editorial", "radius": "14px", "font": "'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif", "overlay": "lines"},
    {"id": "vault_serif", "radius": "20px", "font": "'Georgia','Segoe UI','Noto Sans Devanagari',serif", "overlay": "diagonal"},
    {"id": "rounded_pill", "radius": "36px", "font": "'Inter','Segoe UI','Noto Sans Devanagari',system-ui,sans-serif", "overlay": "bokeh"},
]


def _hex_valid(val: Any) -> Optional[str]:
    s = str(val or "").strip()
    return s if re.match(r"^#[0-9a-fA-F]{6}$", s) else None


def _luminance(hex_col: str) -> float:
    s = hex_col.lstrip("#")
    r, g, b = int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def resolve_dynamic_theme(scene: Mapping[str, Any], topic: str = "") -> Dict[str, Any]:
    """Build a visual theme strictly from AI scene palette metadata + topic hash."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    meta = vd.get("palette_meta") if isinstance(vd.get("palette_meta"), Mapping) else {}
    pal = [c for c in (vd.get("palette") or []) if _hex_valid(c)]

    seed = int(hashlib.sha1(str(topic or vd.get("title") or scene.get("title") or "reel").encode("utf-8")).hexdigest()[:8], 16)
    surface = _SURFACE_STYLES[seed % len(_SURFACE_STYLES)]

    bg0 = _hex_valid(meta.get("base")) or (pal[0] if len(pal) >= 1 else None)
    card_bg = _hex_valid(meta.get("surface")) or (pal[1] if len(pal) >= 2 else None)
    primary = _hex_valid(meta.get("primary")) or _hex_valid(vd.get("accent")) or (pal[2] if len(pal) >= 3 else None)
    secondary = _hex_valid(meta.get("secondary")) or (pal[3] if len(pal) >= 4 else None)
    glow = _hex_valid(meta.get("accent")) or (pal[4] if len(pal) >= 5 else primary)

    # Neutral algorithmic fallback using golden-angle hue derived solely from topic hash
    def _hsl_hex(h: float, s: float, l: float) -> str:
        import colorsys
        r, g, b = colorsys.hls_to_rgb((h % 360.0) / 360.0, l, s)
        return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"

    base_hue = float(seed % 360)
    if not primary:
        primary = _hsl_hex(base_hue, 0.78, 0.56)
    if not secondary:
        secondary = _hsl_hex(base_hue + 137.5, 0.72, 0.58)
    if not glow:
        glow = _hsl_hex(base_hue + 35.0, 0.85, 0.66)
    if not bg0:
        is_light = (seed % 5 == 0)
        bg0 = _hsl_hex(base_hue, 0.14, 0.96) if is_light else _hsl_hex(base_hue, 0.36, 0.06)
    if not card_bg:
        light_bg = _luminance(bg0) > 0.5
        card_bg = "#ffffff" if light_bg else _hsl_hex(base_hue, 0.32, 0.11)

    is_light = _luminance(bg0) > 0.5
    text = "#0f172a" if is_light else "#f8fafc"
    muted = "#475569" if is_light else "#b8c7de"
    border = "#0f172a" if is_light else primary
    shadow = f"10px 10px 0px {text}" if is_light else "0 22px 54px rgba(0,0,0,0.46)"
    bg_css = (
        f"radial-gradient(ellipse 80% 48% at 20% 10%, {primary}28, transparent 62%), "
        f"radial-gradient(ellipse 75% 44% at 85% 75%, {secondary}22, transparent 64%), "
        f"{bg0}"
    )

    ov_kind = surface["overlay"]
    if ov_kind == "grid":
        line_c = "rgba(15,23,42,0.06)" if is_light else f"{primary}1c"
        overlay = f"background-image:linear-gradient({line_c} 1.5px,transparent 1.5px),linear-gradient(90deg,{line_c} 1.5px,transparent 1.5px);background-size:64px 64px;"
    elif ov_kind == "dots":
        dot_c = "rgba(15,23,42,0.10)" if is_light else "rgba(226,232,240,0.16)"
        overlay = f"background-image:radial-gradient({dot_c} 1.5px,transparent 1.5px);background-size:40px 40px;"
    elif ov_kind == "lines":
        ln_c = "rgba(15,23,42,0.05)" if is_light else f"{primary}14"
        overlay = f"background-image:repeating-linear-gradient(0deg,{ln_c} 0 1px,transparent 1px 12px);"
    elif ov_kind == "diagonal":
        dg_c = "rgba(15,23,42,0.05)" if is_light else f"{secondary}14"
        overlay = f"background-image:repeating-linear-gradient(135deg,{dg_c} 0 2px,transparent 2px 32px);"
    else:
        overlay = f"background-image:radial-gradient(circle at 22% 28%, {primary}1c 0 120px, transparent 122px), radial-gradient(circle at 82% 62%, {secondary}1a 0 140px, transparent 142px);"

    return {
        "style_id": surface["id"],
        "bg0": bg0,
        "bg_css": bg_css,
        "overlay": overlay,
        "text": text,
        "muted": muted,
        "card_bg": card_bg,
        "card_border": border,
        "card_shadow": shadow,
        "radius": surface["radius"],
        "font": surface["font"],
        "primary": primary,
        "secondary": secondary,
        "glow": glow,
        "term_bg": "#0b1120",
        "term_fg": glow,
        "pill_bg": text if is_light else f"{card_bg}e6",
        "pill_fg": "#ffffff" if is_light else glow,
        "title_grad": f"linear-gradient(110deg, {text} 15%, {primary} 85%)" if is_light else f"linear-gradient(110deg, #ffffff 10%, {primary} 65%, {secondary} 100%)",
    }


def _clean_text(value: Any, limit: int = 120) -> str:
    return " ".join(str(value or "").replace("\r", " ").replace("\n", " ").split())[:limit]


def _extract_blocks(scene: Mapping[str, Any], vd: Mapping[str, Any], limit: int = 4) -> List[str]:
    out: List[str] = []
    for raw in (vd.get("blocks") or vd.get("nodes") or vd.get("bullets") or vd.get("items") or []):
        lbl = _clean_text(raw.get("label") or raw.get("title") or raw.get("name") if isinstance(raw, Mapping) else raw, 40)
        if lbl and lbl.lower() not in {x.lower() for x in out}:
            out.append(lbl)
        if len(out) >= limit:
            break
    return out[:limit]


def _extract_code(vd: Mapping[str, Any]) -> str:
    raw = str(vd.get("code_line") or vd.get("command") or vd.get("sql") or "").strip()
    if not raw:
        cs = str(vd.get("code_snippet") or "").strip()
        if cs and not re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", cs, re.I):
            raw = cs
    if re.search(r"^(code_snippets|assets|charts_graphs|scene_visuals)/|\.(svg|png|jpe?g|webp|json)$", raw, re.I):
        return ""
    return raw[:260]


def _extract_real_metrics(vd: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Return ONLY real metrics supplied by the AI Director — never invent numbers."""
    out: List[Dict[str, Any]] = []
    for item in (vd.get("metrics") or vd.get("bars") or [])[:4]:
        if not isinstance(item, Mapping):
            continue
        lbl = _clean_text(item.get("label") or item.get("name") or item.get("title"), 28)
        raw_val = item.get("value") if item.get("value") is not None else item.get("score")
        if not lbl or raw_val is None:
            continue
        try:
            val = float(raw_val)
        except (TypeError, ValueError):
            continue
        unit = _clean_text(item.get("unit") or "", 10)
        out.append({"label": lbl, "value": max(0.0, val), "unit": unit})
    return out


def choose_studio_template(scene: Mapping[str, Any], scene_idx: int, total_scenes: int, topic: str = "") -> str:
    """Route strictly from actual scene structure & AI payload fields."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    role = str(scene.get("role") or "").strip().lower()
    vmode = str(vd.get("visual_mode") or scene.get("visual_mode") or "").lower()
    grammar = str(vd.get("visual_grammar") or scene.get("visual_grammar") or "").lower()
    code = _extract_code(vd)
    metrics = _extract_real_metrics(vd)
    blocks = _extract_blocks(scene, vd, limit=4)

    if scene_idx == 1 or role == "hook":
        return "hook_hero"
    if scene_idx == total_scenes or role in {"summary", "cta"}:
        return "summary_checklist"
    if metrics:
        return "metric_bars"
    if code:
        return "code_terminal"
    if grammar == "comparison" or any(k in vmode for k in ("vs", "compare", "split", "diff")):
        return "vs_split"
    if grammar in {"flow", "architecture", "timeline", "pipeline"}:
        return "pipeline_flow"
    if len(blocks) == 4:
        return "kpi_grid"
    cycle = ["pipeline_flow", "vs_split", "kpi_grid", "hook_hero"]
    shift = int(hashlib.sha1(str(topic or "").encode("utf-8")).hexdigest()[:4], 16) % len(cycle)
    return cycle[(scene_idx - 2 + shift) % len(cycle)]


def build_studio_template_html(
    scene: Mapping[str, Any],
    scene_idx: int,
    total_scenes: int = 7,
    width: int = 1080,
    height: int = 1920,
    watermark: str = "@MangeshDataAI",
    template_override: Optional[str] = None,
    topic: str = "",
) -> str:
    """Return a complete, self-contained, 100% data-driven 9:16 HTML5 document."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    eff_topic = str(topic or scene.get("topic") or vd.get("domain") or vd.get("title") or scene.get("title") or "").strip()
    w = resolve_dynamic_theme(scene, topic=eff_topic)
    tpl = template_override or choose_studio_template(scene, scene_idx, total_scenes, topic=eff_topic)

    title = _clean_text(vd.get("title") or scene.get("title") or f"Scene {scene_idx}", 48)
    subtitle = _clean_text(vd.get("subtitle") or scene.get("narration") or "", 96)
    role = _clean_text(scene.get("role") or f"S{scene_idx}", 18).upper()
    blocks = _extract_blocks(scene, vd, limit=4)
    code_text = _extract_code(vd)
    metrics = _extract_real_metrics(vd)
    if tpl == "metric_bars" and not metrics:
        tpl = "pipeline_flow"
    if tpl == "code_terminal" and not code_text:
        tpl = "pipeline_flow"

    sub_safe = 400 if height >= 1600 else 190
    pad_x = max(36, int(width * 0.056))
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
        "primary": w["primary"],
        "secondary": w["secondary"],
    }
    payload_json = json.dumps(payload, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width={width},initial-scale=1"/>
<style>
  :root {{
    --p:{w['primary']}; --s:{w['secondary']}; --g:{w['glow']};
    --text:{w['text']}; --muted:{w['muted']};
    --card:{w['card_bg']}; --border:{w['card_border']};
    --shadow:{w['card_shadow']}; --r:{w['radius']};
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  html, body {{
    width:{width}px; height:{height}px; overflow:hidden;
    background:{w['bg0']}; color:var(--text);
    font-family:{w['font']};
  }}
  .bg {{ position:fixed; inset:0; z-index:0; background:{w['bg_css']}; }}
  .overlay {{ position:fixed; inset:0; z-index:0; {w['overlay']} }}
  .progress-rail {{ position:fixed; top:0; left:0; right:0; height:10px; z-index:12; background:rgba(128,128,128,0.18); }}
  .progress-fill {{ height:100%; width:100%; transform-origin:left center; transform:scaleX(0.05); background:linear-gradient(90deg, var(--p), var(--s)); }}
  .hud-top {{ position:fixed; top:56px; left:{pad_x}px; right:{pad_x}px; z-index:10; display:flex; align-items:center; justify-content:flex-start; }}
  .step-pill {{
    display:inline-flex; align-items:center; gap:12px;
    padding:10px 24px; border-radius:var(--r);
    background:{w['pill_bg']}; color:{w['pill_fg']};
    border:2px solid var(--p); font-size:21px; font-weight:800; letter-spacing:0.08em;
  }}
  .step-dot {{ width:11px; height:11px; border-radius:50%; background:var(--p); }}
  .stage {{
    position:relative; z-index:3; width:100%; height:100%;
    padding:152px {pad_x}px {sub_safe}px;
    display:flex; flex-direction:column; justify-content:space-between; gap:26px;
  }}
  .hdr {{ display:flex; flex-direction:column; gap:16px; }}
  .accent-bar {{ width:168px; height:10px; border-radius:var(--r); background:linear-gradient(90deg, var(--p), var(--s)); }}
  .title {{
    font-size:72px; line-height:1.06; font-weight:900; letter-spacing:-0.025em;
    background:{w['title_grad']}; -webkit-background-clip:text; -webkit-text-fill-color:transparent;
  }}
  .subtitle {{ font-size:31px; line-height:1.34; font-weight:500; color:var(--muted); max-width:96%; }}
  #body {{ flex:1; display:flex; flex-direction:column; justify-content:center; gap:24px; min-height:0; }}

  .card, .hero-item, .pipe-node, .kpi-tile, .chk-row, .vs-card {{
    background:var(--card); border:2.5px solid var(--border);
    border-radius:var(--r); box-shadow:var(--shadow);
    will-change:transform, opacity;
  }}
  .hero-stack {{ display:flex; flex-direction:column; gap:24px; }}
  .hero-item {{ display:flex; align-items:center; gap:26px; padding:30px 34px; }}
  .hero-num {{
    min-width:80px; height:80px; border-radius:var(--r);
    display:grid; place-items:center; font-size:34px; font-weight:900; color:#fff;
    background:linear-gradient(135deg, var(--p), var(--s));
  }}
  .hero-lbl {{ font-size:38px; font-weight:800; color:var(--text); line-height:1.18; }}

  .vs-wrap {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
  .vs-card {{ display:flex; flex-direction:column; gap:18px; padding:34px 28px; min-height:400px; border-color:var(--c, var(--p)); }}
  .vs-tag {{ font-size:21px; font-weight:900; letter-spacing:0.1em; color:var(--c, var(--p)); }}
  .vs-name {{ font-size:40px; font-weight:900; line-height:1.14; color:var(--text); }}
  .vs-pill {{
    margin-top:auto; padding:14px 18px; border-radius:var(--r);
    background:color-mix(in srgb, var(--c, var(--p)) 14%, transparent);
    border:2px solid var(--c, var(--p)); font-size:24px; font-weight:700; color:var(--text);
  }}
  .vs-badge {{
    align-self:center; padding:12px 36px; border-radius:var(--r);
    background:var(--p); color:#fff; font-size:26px; font-weight:900; letter-spacing:0.12em;
  }}

  .term {{ border-radius:var(--r); overflow:hidden; background:{w['term_bg']}; border:3px solid var(--p); box-shadow:var(--shadow); }}
  .term-bar {{ display:flex; align-items:center; gap:12px; padding:22px 28px; background:rgba(255,255,255,0.06); border-bottom:1.5px solid rgba(255,255,255,0.14); }}
  .tl {{ width:16px; height:16px; border-radius:50%; }}
  .term-body {{
    padding:34px 32px; font-family:'JetBrains Mono','Cascadia Code',Consolas,monospace;
    font-size:30px; line-height:1.55; color:{w['term_fg']};
    white-space:pre-wrap; overflow-wrap:anywhere; word-break:break-word; min-height:240px;
  }}
  .cursor {{ display:inline-block; width:14px; height:32px; background:var(--p); vertical-align:middle; margin-left:4px; }}

  .chart-card {{ display:flex; flex-direction:column; gap:26px; padding:38px 34px; }}
  .bar-row {{ display:flex; flex-direction:column; gap:12px; }}
  .bar-meta {{ display:flex; justify-content:space-between; align-items:baseline; }}
  .bar-lbl {{ font-size:33px; font-weight:800; color:var(--text); }}
  .bar-val {{ font-size:36px; font-weight:900; color:var(--p); font-variant-numeric:tabular-nums; }}
  .bar-track {{ width:100%; height:36px; border-radius:var(--r); background:rgba(128,128,128,0.20); overflow:hidden; }}
  .bar-fill {{ height:100%; width:0%; border-radius:var(--r); background:linear-gradient(90deg, var(--p), var(--s)); }}

  .pipe-wrap {{ display:flex; flex-direction:column; align-items:stretch; }}
  .pipe-node {{ display:flex; align-items:center; gap:24px; padding:26px 32px; }}
  .pipe-badge {{
    min-width:68px; height:68px; border-radius:var(--r); display:grid; place-items:center;
    background:linear-gradient(135deg, var(--p), var(--s)); color:#fff; font-size:28px; font-weight:900;
  }}
  .pipe-txt {{ font-size:36px; font-weight:800; color:var(--text); }}
  .pipe-conn {{ height:44px; display:flex; justify-content:center; align-items:center; }}
  .pipe-line {{ width:6px; height:100%; background:linear-gradient(180deg, var(--p), var(--s)); position:relative; transform-origin:top center; transform:scaleY(0); }}
  .pipe-dot {{ position:absolute; left:50%; transform:translateX(-50%); width:18px; height:18px; border-radius:50%; background:var(--p); opacity:0; }}

  .kpi-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
  .kpi-tile {{ padding:34px 28px; min-height:240px; display:flex; flex-direction:column; justify-content:space-between; }}
  .kpi-idx {{ font-size:22px; font-weight:900; color:var(--p); letter-spacing:0.08em; }}
  .kpi-val {{ font-size:36px; font-weight:900; color:var(--text); line-height:1.15; }}

  .chk-list {{ display:flex; flex-direction:column; gap:22px; }}
  .chk-row {{ display:flex; align-items:center; gap:24px; padding:30px 32px; }}
  .chk-icon {{ min-width:64px; height:64px; border-radius:var(--r); display:grid; place-items:center; font-size:32px; font-weight:900; background:var(--p); color:#fff; }}
  .chk-txt {{ font-size:36px; font-weight:800; color:var(--text); }}
</style>
</head>
<body>
  <div class="bg"></div>
  <div class="overlay"></div>
  <div class="progress-rail"><div class="progress-fill" id="pFill"></div></div>
  <div class="hud-top">
    <div class="step-pill"><span class="step-dot"></span><span id="roleTxt"></span></div>
  </div>
  <div class="stage">
    <div class="hdr">
      <div class="accent-bar"></div>
      <div class="title" id="titleTxt"></div>
      <div class="subtitle" id="subTxt"></div>
    </div>
    <div id="body"></div>
  </div>

<script>
const P = {payload_json};
document.getElementById('roleTxt').textContent = `${{P.role}} · ${{P.sceneIdx}}/${{P.totalScenes}}`;
document.getElementById('titleTxt').textContent = P.title;
document.getElementById('subTxt').textContent = P.subtitle;

const body = document.getElementById('body');
const items = [];
const bars = [];
const lines = [];
const dots = [];
let termEl = null;
let vsBadge = null;
let vsCards = [];

if (P.tpl === 'hook_hero') {{
  const wrap = document.createElement('div'); wrap.className = 'hero-stack';
  P.blocks.slice(0, 4).forEach((b, i) => {{
    const el = document.createElement('div'); el.className = 'hero-item';
    el.innerHTML = `<div class="hero-num">0${{i+1}}</div><div class="hero-lbl">${{b}}</div>`;
    wrap.appendChild(el); items.push(el);
  }});
  body.appendChild(wrap);
}} else if (P.tpl === 'vs_split') {{
  const wrap = document.createElement('div'); wrap.className = 'vs-wrap';
  const colors = [P.primary, P.secondary];
  P.blocks.slice(0, 2).forEach((b, i) => {{
    const el = document.createElement('div'); el.className = 'vs-card';
    el.style.setProperty('--c', colors[i]);
    const sub = P.blocks[i + 2] || '';
    el.innerHTML = `<div class="vs-tag">0${{i+1}}</div><div class="vs-name">${{b}}</div>${{sub ? `<div class="vs-pill">${{sub}}</div>` : ''}}`;
    wrap.appendChild(el); items.push(el); vsCards.push(el);
  }});
  body.appendChild(wrap);
  const vsb = document.createElement('div'); vsb.className = 'vs-badge'; vsb.textContent = 'VS';
  body.appendChild(vsb); vsBadge = vsb;
}} else if (P.tpl === 'code_terminal') {{
  const t = document.createElement('div'); t.className = 'term';
  t.innerHTML = `<div class="term-bar"><span class="tl" style="background:#fb7185"></span><span class="tl" style="background:#fbbf24"></span><span class="tl" style="background:#34d399"></span></div><div class="term-body" id="termBody"></div>`;
  body.appendChild(t); items.push(t);
  termEl = t.querySelector('#termBody');
}} else if (P.tpl === 'metric_bars') {{
  const card = document.createElement('div'); card.className = 'card chart-card';
  const maxV = Math.max(1, ...P.metrics.map(m => m.value));
  P.metrics.slice(0, 4).forEach((m) => {{
    const row = document.createElement('div'); row.className = 'bar-row';
    const pct = Math.max(8, Math.min(100, (m.value / maxV) * 100));
    row.innerHTML = `<div class="bar-meta"><span class="bar-lbl">${{m.label}}</span><span class="bar-val">0${{m.unit}}</span></div><div class="bar-track"><div class="bar-fill"></div></div>`;
    card.appendChild(row); items.push(row);
    bars.push({{ el: row.querySelector('.bar-fill'), valEl: row.querySelector('.bar-val'), pct, target: m.value, unit: m.unit }});
  }});
  body.appendChild(card);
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
      lines.push(conn.querySelector('.pipe-line'));
      dots.push(conn.querySelector('.pipe-dot'));
    }}
  }});
  body.appendChild(wrap);
}} else if (P.tpl === 'kpi_grid') {{
  const grid = document.createElement('div'); grid.className = 'kpi-grid';
  P.blocks.slice(0, 4).forEach((b, i) => {{
    const tile = document.createElement('div'); tile.className = 'kpi-tile';
    tile.innerHTML = `<div class="kpi-idx">0${{i+1}}</div><div class="kpi-val">${{b}}</div>`;
    grid.appendChild(tile); items.push(tile);
  }});
  body.appendChild(grid);
}} else {{
  const wrap = document.createElement('div'); wrap.className = 'chk-list';
  P.blocks.slice(0, 4).forEach((b) => {{
    const row = document.createElement('div'); row.className = 'chk-row';
    row.innerHTML = `<div class="chk-icon">✓</div><div class="chk-txt">${{b}}</div>`;
    wrap.appendChild(row); items.push(row);
  }});
  body.appendChild(wrap);
}}

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutBack(t) {{
  t = clamp(t, 0, 1);
  const c1 = 1.45, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}}
function easeOutCubic(t) {{ return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }}
const hdrEl = document.querySelector('.hdr');

window.__setStudioProgress = function(p) {{
  p = clamp(Number(p) || 0, 0, 1);
  const pf = document.getElementById('pFill');
  if (pf) pf.style.transform = `scaleX(${{Math.max(0.02, p)}})`;
  const ht = easeOutBack(p / 0.14);
  if (hdrEl) {{
    hdrEl.style.opacity = String(clamp(p / 0.10, 0, 1));
    hdrEl.style.transform = `translateY(${{(1 - ht) * -28}}px)`;
  }}
  const n = Math.max(1, items.length);
  const stepSpan = 0.68 / n;
  const activeIdx = Math.min(n - 1, Math.max(0, Math.floor((p - 0.10) / Math.max(0.08, stepSpan))));

  if (P.tpl === 'vs_split' && vsCards.length >= 2) {{
    const tL = easeOutBack((p - 0.12) / 0.22);
    vsCards[0].style.opacity = String(clamp((p - 0.12) / 0.10, 0, 1));
    vsCards[0].style.transform = `translateX(${{(1 - tL) * -180}}px) scale(${{0.92 + 0.08 * tL}})`;
    const tV = easeOutBack((p - 0.30) / 0.18);
    if (vsBadge) {{
      vsBadge.style.opacity = String(clamp((p - 0.30) / 0.08, 0, 1));
      vsBadge.style.transform = `scale(${{2.1 - 1.1 * tV}})`;
    }}
    const tR = easeOutBack((p - 0.42) / 0.22);
    vsCards[1].style.opacity = String(clamp((p - 0.42) / 0.10, 0, 1));
    vsCards[1].style.transform = `translateX(${{(1 - tR) * 180}}px) scale(${{0.92 + 0.08 * tR}})`;
  }} else {{
    items.forEach((el, i) => {{
      const start = 0.10 + i * stepSpan;
      const enter = easeOutBack((p - start) / 0.20);
      const vis = clamp((p - start) / 0.08, 0, 1);
      const isActive = (p >= start && i === activeIdx && p < 0.88);
      el.style.opacity = String(vis);
      el.style.transform = `translateY(${{(1 - enter) * 48}}px) scale(${{isActive ? 1.03 : (0.94 + 0.06 * enter)}})`;
    }});
  }}
  lines.forEach((ln, i) => {{
    const lt = easeOutCubic((p - (0.16 + i * stepSpan + stepSpan * 0.32)) / 0.16);
    ln.style.transform = `scaleY(${{lt.toFixed(3)}})`;
  }});
  dots.forEach((d, i) => {{
    const lStart = 0.16 + i * stepSpan + stepSpan * 0.38;
    const active = p >= lStart;
    d.style.opacity = active ? '1' : '0';
    if (active) d.style.top = `${{(((p - lStart) * 2.8) % 1 * 80).toFixed(1)}}%`;
  }});
  bars.forEach((b, i) => {{
    const t = easeOutCubic((p - (0.12 + i * stepSpan)) / 0.36);
    b.el.style.width = `${{(b.pct * t).toFixed(1)}}%`;
    const curVal = b.target * t;
    b.valEl.textContent = `${{Number.isInteger(b.target) ? Math.round(curVal) : curVal.toFixed(1)}}${{b.unit}}`;
  }});
  if (termEl && P.code) {{
    const count = Math.max(0, Math.round(P.code.length * clamp((p - 0.14) / 0.62, 0, 1)));
    termEl.textContent = P.code.slice(0, count);
    const cur = document.createElement('span');
    cur.className = 'cursor';
    cur.style.opacity = (Math.floor(p * 16) % 2 === 0) ? '1' : '0.15';
    termEl.appendChild(cur);
  }}
}};

window.__setStudioProgress(0.8);
</script>
</body>
</html>
"""
