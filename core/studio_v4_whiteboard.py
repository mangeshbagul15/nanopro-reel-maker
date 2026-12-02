"""
Studio V4 — Blueprint Whiteboard Studio Renderer (ByteByteGo / Excalidraw Style).
Renders authentic hand-drawn dark blueprint diagrams via Playwright Chromium:
  - Engineering dark blueprint grid (#0B1120) + drafting outer border
  - Handwritten typography ("Ink Free", "Segoe Print", "Caveat", "Nirmala UI")
  - Top Blueprint Panel (code/formula card + marker highlighter underlines + sky-blue comic speech cloud)
  - 10+ Sketchy Excalidraw node shapes (box, cylinder, bucket, cloud, server, lock/shield, trash, diamond, queue, trophy)
  - Live free internet SVG icons fetched & cached via Iconify (`core.svg_engine.fetch_iconify_svg_data_uri`)
  - Live stroke-dashoffset hand-drawing animation + glowing moving Marker Pen tip
  - Animated dashed flow arrows + traveling data packets + tilted red-pinned Post-it Sticky Notes
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, OUTPUT_DIR, VIDEO_FPS
from core.svg_engine import ICON_ALIASES, fetch_iconify_svg_data_uri
from core.tone_engine import get_tone_profile

_ACCENT_HEX = {
    "cyan": "#38BDF8",
    "emerald": "#34D399",
    "amber": "#FBBF24",
    "rose": "#F43F5E",
    "purple": "#C084FC",
    "blue": "#60A5FA",
    "white": "#F8FAFC",
}

_AUTO_ICON_KEYWORDS = (
    ("kafka", "kafka"), ("redis", "redis"), ("postgres", "postgres"), ("mysql", "mysql"),
    ("sqlite", "sqlite"), ("mongo", "mongodb"), ("snowflake", "snowflake"), ("spark", "spark"),
    ("airflow", "airflow"), ("dbt", "dbt"), ("docker", "docker"), ("k8s", "kubernetes"),
    ("kubernetes", "kubernetes"), ("aws", "aws"), ("s3", "aws_s3"), ("lambda", "aws_lambda"),
    ("gcp", "gcp"), ("bigquery", "bigquery"), ("azure", "azure"), ("nginx", "nginx"),
    ("graphql", "graphql"), ("python", "python"), ("pandas", "pandas"), ("pytorch", "pytorch"),
    ("openai", "openai"), ("llm", "llm"), ("rag", "rag"), ("agent", "ai"),
    ("security", "shield"), ("auth", "lock"), ("jwt", "lock"), ("oauth", "lock"),
    ("lock", "lock"), ("shield", "shield"), ("cloud", "cloud"), ("server", "server"),
    ("queue", "workflow"), ("bucket", "parquet"), ("sql", "sql"), ("db", "sql"),
    ("database", "sql"), ("table", "parquet"), ("filter", "search"), ("api", "network"),
    ("gateway", "router"), ("worker", "cpu"), ("trophy", "emoji_trophy"),
)


def _infer_node_icon_query(node: Dict[str, Any]) -> str:
    explicit = str(node.get("icon") or "").strip()
    if explicit:
        return explicit
    blob = f"{node.get('label', '')} {node.get('sublabel', '')}".lower()
    for kw, alias in _AUTO_ICON_KEYWORDS:
        if kw in blob and alias in ICON_ALIASES:
            return alias
    kind = str(node.get("kind") or "").lower()
    return {
        "cylinder": "sql",
        "cloud": "cloud",
        "server": "server",
        "lock": "lock",
        "shield": "shield",
        "queue": "workflow",
        "trophy": "emoji_trophy",
    }.get(kind, "")


def _format_board_line_html(line: str, highlights: List[str]) -> str:
    esc = html.escape(line)
    for term in highlights:
        clean_t = str(term or "").strip()
        if not clean_t or len(clean_t) < 2:
            continue
        pat = re.compile(re.escape(html.escape(clean_t)), re.IGNORECASE)
        esc = pat.sub(lambda m: f'<span class="hl-stroke">{m.group(0)}</span>', esc, count=1)
    return esc


def _tone_whiteboard_style(tone: str, role: str, scene_tone: Optional[str]) -> Dict[str, Any]:
    prof = get_tone_profile(tone, scene_tone=scene_tone, role=role)
    t_key = prof.get("key", "whiteboard_analogy")
    accent = prof.get("accent_key", "cyan")
    if t_key in ("fireship_octane", "youth_friend_turbo", "cage_match_vs"):
        return {"draw_speed": 1.35, "wobble": 2.8, "tone_accent": accent}
    if t_key in ("war_story_postmortem", "dramatic_performance"):
        return {"draw_speed": 1.05, "wobble": 3.4, "tone_accent": "rose"}
    return {"draw_speed": 1.15, "wobble": 2.9, "tone_accent": accent}


def _build_whiteboard_html(
    scene: Dict[str, Any],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    wb_style = _tone_whiteboard_style(tone, str(scene.get("role") or ""), scene.get("scene_tone"))
    accent_key = str(vd.get("accent_color") or wb_style["tone_accent"] or "cyan")
    accent_hex = _ACCENT_HEX.get(accent_key, "#38BDF8")

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))

    raw_nodes = list(vd.get("diagram_nodes") or [])[:7]
    # Enrich each node with a cached/fetched free internet SVG icon data-URI when applicable
    nodes: List[Dict[str, Any]] = []
    for idx_n, raw_n in enumerate(raw_nodes):
        if not isinstance(raw_n, dict):
            continue
        nc = dict(raw_n)
        col_hex = _ACCENT_HEX.get(str(nc.get("color") or "cyan"), "#38BDF8")
        icon_q = _infer_node_icon_query(nc)
        if icon_q:
            uri = fetch_iconify_svg_data_uri(icon_q, tint_hex=col_hex, timeout_s=1.8)
            if uri:
                nc["icon_uri"] = uri
        if "step" not in nc:
            nc["step"] = idx_n + 1
        nodes.append(nc)

    edges = list(vd.get("diagram_edges") or [])[:8]
    stickies = list(vd.get("sticky_notes") or [])[:2]
    top_board = dict(vd.get("top_board") or {})
    cloud_callouts = list(vd.get("callout_clouds") or [])[:2]
    footer_note = html.escape(str(vd.get("footer_pill") or ""))

    is_wide = width > height
    sc = min(width, height) / 1080.0
    pad_x = int((34 if not is_wide else 80) * sc)
    hl_px = int((50 if not is_wide else 38) * sc)

    # Top Blueprint Whiteboard Inset Card (Code / Architecture Equation + Highlighter + Speech Cloud)
    has_top_board = bool(top_board.get("lines") or top_board.get("title"))
    tb_html = ""
    if has_top_board:
        tb_title = html.escape(str(top_board.get("title") or "BLUEPRINT SPEC"))
        tb_hl_terms = [str(t) for t in (top_board.get("highlights") or [])]
        tb_lines = [str(l) for l in (top_board.get("lines") or [])][:5]
        lines_markup = "".join(
            f'<div class="tb-line">{_format_board_line_html(ln, tb_hl_terms)}</div>'
            for ln in tb_lines
        )
        tb_cloud = html.escape(str(top_board.get("cloud_note") or "").strip())
        cloud_markup = (
            f'<div class="thought-cloud tb-cloud" id="tbCloud">'
            f'  <span class="tc-txt">{tb_cloud}</span>'
            f'  <svg class="tc-tail" viewBox="0 0 40 28"><path d="M 36 4 Q 18 14 4 24" fill="none" stroke="#BAE6FD" stroke-width="3.2" stroke-linecap="round"/><path d="M 11 16 L 3 24 L 14 25" fill="none" stroke="#BAE6FD" stroke-width="3" stroke-linecap="round"/></svg>'
            f'</div>'
            if tb_cloud
            else ""
        )
        tb_html = (
            f'<div class="top-board" id="topBoard">'
            f'  <div class="tb-title"><span class="tb-bolt">⚡</span>{tb_title}</div>'
            f'  <div class="tb-body">{lines_markup}</div>'
            f'  {cloud_markup}'
            f'</div>'
        )

    # Adjust SVG virtual coordinate space so top-board + nodes + sticky dock never crowd each other
    if is_wide:
        vb_w, vb_h = 1320, (520 if has_top_board else 680)
    elif width == height:
        vb_w, vb_h = 1000, (720 if has_top_board else 900)
    else:
        vb_w, vb_h = 960, (980 if has_top_board else 1280)

    wb_state = {
        "vb_w": vb_w,
        "vb_h": vb_h,
        "has_sticky": len(stickies) > 0,
        "has_top_board": has_top_board,
        "nodes": nodes,
        "edges": edges,
        "stickies": stickies,
        "clouds": cloud_callouts,
        "wobble": wb_style["wobble"],
        "draw_speed": wb_style["draw_speed"],
    }

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: radial-gradient(circle at 50% 16%, #0F2347 0%, #0B1120 55%, #060A14 100%);
    color: #F8FAFC;
    font-family: "Segoe Print", "Ink Free", "Nirmala UI", "Noto Sans Devanagari", cursive, sans-serif;
  }}
  .bp-grid {{
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(56,189,248,0.085) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56,189,248,0.085) 1px, transparent 1px),
      linear-gradient(rgba(56,189,248,0.19) 1.5px, transparent 1.5px),
      linear-gradient(90deg, rgba(56,189,248,0.19) 1.5px, transparent 1.5px);
    background-size: 28px 28px, 28px 28px, 140px 140px, 140px 140px;
  }}
  /* Engineering Drafting Outer Frame */
  .draft-frame {{
    position: absolute; inset: {int(14*sc)}px;
    border: 1.8px solid rgba(56,189,248,0.28);
    border-radius: {int(16*sc)}px; pointer-events: none; z-index: 1;
  }}
  .root {{
    position: relative; width: 100%; height: 100%; z-index: 2;
    display: flex; flex-direction: column;
    padding: {int(28*sc)}px {pad_x}px {int(32*sc)}px;
    gap: {int(10*sc)}px;
  }}
  .top-row {{ display: flex; align-items: center; justify-content: flex-start; }}
  .wm-pill {{
    padding: {int(7*sc)}px {int(18*sc)}px; border-radius: 999px;
    background: rgba(15,23,42,0.92); border: 1.5px solid rgba(148,163,184,0.32);
    font-family: "Inter", "Segoe UI", sans-serif;
    font-size: {int(21*sc)}px; font-weight: 800; color: #FFFFFF;
  }}
  .wm-pill .at {{ color: #FB923C; }}
  .headline {{
    text-align: center; line-height: 1.12; color: #FFFFFF;
    font-size: {hl_px}px; font-weight: 900; margin: {int(2*sc)}px 0;
    text-shadow: 0 5px 20px rgba(0,0,0,0.65);
    letter-spacing: 0.4px;
  }}
  .headline .acc {{
    color: {accent_hex}; display: inline-block; position: relative;
    padding-bottom: {int(3*sc)}px;
    border-bottom: 4px dashed {accent_hex};
  }}

  /* Top Chalkboard / Blueprint Spec Card with Highlighter Underline & Thought Cloud */
  .top-board {{
    position: relative;
    background: rgba(9, 17, 36, 0.88);
    border: 2.2px solid rgba(186,230,253,0.45);
    border-radius: {int(18*sc)}px;
    padding: {int(14*sc)}px {int(24*sc)}px {int(16*sc)}px;
    box-shadow: 0 14px 36px rgba(0,0,0,0.52), inset 0 0 28px rgba(56,189,248,0.08);
  }}
  .tb-title {{
    font-size: {int(24*sc)}px; font-weight: 900; color: #F8FAFC;
    margin-bottom: {int(8*sc)}px; display: flex; align-items: center; gap: 8px;
    border-bottom: 2px dashed rgba(148,163,184,0.28); padding-bottom: {int(6*sc)}px;
    padding-right: {int(215*sc)}px;
  }}
  .tb-bolt {{ color: #FBBF24; }}
  .tb-body {{
    font-family: "Segoe Print", "Ink Free", "Cascadia Code", monospace;
    font-size: {int(23*sc)}px; font-weight: 800; line-height: 1.44; color: #E2E8F0;
    padding-right: {int(210*sc)}px;
  }}
  .tb-line {{ white-space: pre-wrap; }}
  .hl-stroke {{
    color: #FDE047; font-weight: 900;
    background: linear-gradient(180deg, transparent 58%, rgba(250,204,21,0.34) 58%, rgba(74,222,128,0.34) 95%, transparent 95%);
    padding: 0 4px; border-radius: 4px;
  }}
  .thought-cloud {{
    background: #BAE6FD; color: #0F172A;
    border: 2.8px solid #0284C7; border-radius: 999px;
    padding: {int(9*sc)}px {int(18*sc)}px;
    font-family: "Segoe Print", "Ink Free", sans-serif;
    font-size: {int(19*sc)}px; font-weight: 900; line-height: 1.2;
    box-shadow: 0 10px 26px rgba(0,0,0,0.45);
    text-align: center;
  }}
  .tb-cloud {{
    position: absolute; right: {int(18*sc)}px; top: {int(46*sc)}px;
    max-width: {int(210*sc)}px;
  }}
  .tc-tail {{
    position: absolute; left: -{int(32*sc)}px; bottom: -{int(16*sc)}px;
    width: {int(38*sc)}px; height: {int(28*sc)}px; pointer-events: none;
  }}

  /* Whiteboard Sketch Stage */
  .board-stage {{
    flex: 1; position: relative; min-height: 0; border-radius: {int(20*sc)}px;
    border: 2px dashed rgba(56,189,248,0.36);
    background: rgba(8, 15, 34, 0.56);
    box-shadow: inset 0 0 54px rgba(8,20,48,0.72), 0 18px 50px rgba(0,0,0,0.5);
    overflow: hidden;
  }}
  svg#wbSvg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}

  /* Tilted Red-Pinned Authentic Post-it Sticky Notes (Bottom Dock) */
  #stickyLayer {{
    position: absolute; left: {int(22*sc)}px; right: {int(22*sc)}px; bottom: {int(16*sc)}px;
    z-index: 8; display: flex; align-items: flex-end; justify-content: center; gap: {int(18*sc)}px;
    pointer-events: none;
  }}
  .sticky-note {{
    flex: 1; max-width: {int(680*sc)}px; min-width: {int(240*sc)}px;
    padding: {int(16*sc)}px {int(22*sc)}px {int(14*sc)}px;
    border-radius: 6px 6px 14px 6px;
    position: relative; text-align: left;
    border: 2.4px solid #D97706;
    background: linear-gradient(155deg, #FEF08A 0%, #FDE047 100%);
    color: #1E293B;
    box-shadow: 0 16px 34px rgba(0,0,0,0.68);
  }}
  .sticky-note.pink {{
    background: linear-gradient(155deg, #FECDD3 0%, #FDA4AF 100%);
    border-color: #E11D48;
  }}
  .sticky-note.mint {{
    background: linear-gradient(155deg, #BBF7D0 0%, #86EFAC 100%);
    border-color: #059669;
  }}
  .sticky-pin {{
    position: absolute; left: 50%; top: -{int(11*sc)}px; transform: translateX(-50%);
    width: {int(20*sc)}px; height: {int(20*sc)}px; border-radius: 50%;
    background: radial-gradient(circle at 35% 30%, #FCA5A5 0%, #EF4444 55%, #991B1B 100%);
    border: 2px solid #FFFFFF; box-shadow: 0 4px 8px rgba(0,0,0,0.55);
  }}
  .sticky-title {{
    font-size: {int(18*sc)}px; font-weight: 900; letter-spacing: 0.6px;
    color: #991B1B; margin-bottom: 3px;
  }}
  .sticky-note.mint .sticky-title {{ color: #065F46; }}
  .sticky-txt {{
    font-size: {int(22*sc)}px; font-weight: 900; color: #0F172A; line-height: 1.28;
  }}

  .footer-pill {{
    align-self: center;
    padding: {int(10*sc)}px {int(28*sc)}px; border-radius: 12px;
    background: rgba(15,23,42,0.94); border: 2px dashed {accent_hex};
    color: #FFFFFF; font-size: {int(22*sc)}px; font-weight: 900; text-align: center;
  }}
</style>
</head>
<body>
  <div class="bp-grid"></div>
  <div class="draft-frame"></div>
  <div class="root">
    <div class="top-row">
      <div class="wm-pill">{wm_html}</div>
    </div>
    <div class="headline">{h_white} <span class="acc">{h_accent}</span></div>
    {tb_html}

    <div class="board-stage" id="boardStage">
      <svg id="wbSvg" viewBox="0 0 {vb_w} {vb_h}" preserveAspectRatio="xMidYMid meet"></svg>
      <div id="stickyLayer"></div>
    </div>

    {f'<div class="footer-pill" id="footerPill">{footer_note}</div>' if footer_note else ''}
  </div>

  <script>
    const STATE = {json.dumps(wb_state, ensure_ascii=False)};
    const VBW = STATE.vb_w || 960;
    const VBH = STATE.vb_h || 1280;
    const PAL = {{
      cyan: '#38BDF8', emerald: '#34D399', amber: '#FBBF24',
      rose: '#F43F5E', purple: '#C084FC', blue: '#60A5FA', white: '#F8FAFC'
    }};
    const svg = document.getElementById('wbSvg');
    const stickyLayer = document.getElementById('stickyLayer');
    const NS = 'http://www.w3.org/2000/svg';

    function mapX(x) {{ return (Number(x || 500) / 1000.0) * VBW; }}
    function mapY(y) {{ return (Number(y || 500) / 1000.0) * VBH; }}

    function prng(seed) {{
      let s = (seed * 9301 + 49297) % 233280;
      return () => {{ s = (s * 9301 + 49297) % 233280; return (s / 233280) - 0.5; }};
    }}

    function sketchLinePath(x1, y1, x2, y2, seed, wob) {{
      const r = prng(seed);
      const mx = (x1 + x2) / 2 + r() * wob * 2.5;
      const my = (y1 + y2) / 2 + r() * wob * 2.5;
      return `M ${{x1.toFixed(1)}} ${{y1.toFixed(1)}} Q ${{mx.toFixed(1)}} ${{my.toFixed(1)}} ${{x2.toFixed(1)}} ${{y2.toFixed(1)}}`;
    }}

    function sketchRectPaths(x, y, w, h, seed, wob) {{
      const r = prng(seed);
      const j = () => r() * wob * 2.1;
      const d1 = [
        sketchLinePath(x + j(), y + j(), x + w + j(), y + j(), seed + 1, wob),
        sketchLinePath(x + w + j(), y + j(), x + w + j(), y + h + j(), seed + 2, wob),
        sketchLinePath(x + w + j(), y + h + j(), x + j(), y + h + j(), seed + 3, wob),
        sketchLinePath(x + j(), y + h + j(), x + j(), y + j(), seed + 4, wob),
      ].join(' ');
      const d2 = [
        sketchLinePath(x + 2 + j(), y - 1 + j(), x + w - 1 + j(), y + 2 + j(), seed + 11, wob * 0.75),
        sketchLinePath(x + w + 1 + j(), y + 2 + j(), x + w - 2 + j(), y + h + j(), seed + 12, wob * 0.75),
        sketchLinePath(x + w + j(), y + h + 2 + j(), x + 2 + j(), y + h - 1 + j(), seed + 13, wob * 0.75),
        sketchLinePath(x - 1 + j(), y + h + j(), x + 1 + j(), y + 1 + j(), seed + 14, wob * 0.75),
      ].join(' ');
      return [d1, d2];
    }}

    function boundaryPoint(node, tx, ty, pad = 10) {{
      const dx = tx - node.cx;
      const dy = ty - node.cy;
      if (Math.abs(dx) < 1e-4 && Math.abs(dy) < 1e-4) return [node.cx, node.cy];
      const hw = node.w * 0.5 + pad;
      const hh = node.h * 0.5 + pad;
      let t;
      if (String(node.data.kind || '').toLowerCase() === 'diamond') {{
        t = 1.0 / (Math.abs(dx) / hw + Math.abs(dy) / hh);
      }} else {{
        const tx_b = Math.abs(dx) > 1e-4 ? hw / Math.abs(dx) : 1e9;
        const ty_b = Math.abs(dy) > 1e-4 ? hh / Math.abs(dy) : 1e9;
        t = Math.min(tx_b, ty_b);
      }}
      return [node.cx + dx * t, node.cy + dy * t];
    }}

    function makeEl(tag, attrs) {{
      const el = document.createElementNS(NS, tag);
      Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, String(v)));
      return el;
    }}

    const animatedPaths = [];
    const revealGroups = [];
    const edgePackets = [];
    const labelGroups = [];

    const _mCanvas = document.createElement('canvas');
    const _mCtx = _mCanvas.getContext('2d');
    function measureTextPx(txt, fontSpec) {{
      _mCtx.font = fontSpec;
      return _mCtx.measureText(String(txt || '')).width;
    }}
    function wrapTextLines(rawText, maxLineW, fontSpec, maxLines = 2) {{
      const words = String(rawText || '').trim().split(/\s+/).filter(Boolean);
      if (!words.length) return [''];
      const lines = [];
      let cur = words[0];
      for (let i = 1; i < words.length; i++) {{
        const cand = cur + ' ' + words[i];
        if (measureTextPx(cand, fontSpec) <= maxLineW) {{
          cur = cand;
        }} else {{
          lines.push(cur);
          cur = words[i];
          if (lines.length >= maxLines - 1) {{
            let trimmed = [cur, ...words.slice(i + 1)].join(' ');
            while (trimmed.length > 6 && measureTextPx(trimmed, fontSpec) > maxLineW) {{
              trimmed = trimmed.slice(0, -4) + '...';
            }}
            lines.push(trimmed);
            return lines.slice(0, maxLines);
          }}
        }}
      }}
      lines.push(cur);
      return lines.slice(0, maxLines);
    }}

    // 1. Measure nodes & keep room for step badges, real internet SVG icons, and sticky dock
    const rawNodes = STATE.nodes || [];
    const isPortrait = VBW < VBH;
    const stickyReserve = STATE.has_sticky ? (isPortrait ? 195 : 135) : 44;
    const usableTop = 44;
    const usableBot = VBH - stickyReserve;
    const maxNodeTextW = isPortrait ? 330 : 250;

    const nodeEntries = rawNodes.map((n, idx) => {{
      const kind = String(n.kind || 'box').toLowerCase();
      const lblFont = '900 31px "Segoe Print", "Ink Free", sans-serif';
      const subFont = '800 21px "Cascadia Code", monospace';
      const lblLines = wrapTextLines(n.label || 'Node', maxNodeTextW, lblFont, 2);
      const subLines = n.sublabel ? wrapTextLines(n.sublabel, maxNodeTextW, subFont, 2) : [];
      const lblMaxW = Math.max(...lblLines.map(l => measureTextPx(l, lblFont)), 110);
      const subMaxW = subLines.length ? Math.max(...subLines.map(l => measureTextPx(l, subFont)), 80) : 0;
      const contentW = Math.max(lblMaxW, subMaxW);
      const contentH = lblLines.length * 36 + (subLines.length ? 8 + subLines.length * 26 : 0);
      const hasIcon = Boolean(n.icon_uri);

      let boxW = Math.max(265, Math.min(isPortrait ? 470 : 365, contentW + (hasIcon ? 104 : 74)));
      let boxH = Math.max(138, contentH + (kind === 'cylinder' || kind === 'bucket' ? 94 : 56));
      if (kind === 'diamond') {{
        boxW = Math.max(boxW + 88, contentW * 1.46 + 78);
        boxH = Math.max(boxH + 48, contentH * 1.50 + 62);
      }} else if (kind === 'cloud' || kind === 'trash' || kind === 'lock' || kind === 'shield') {{
        boxW = Math.max(boxW + 76, contentW + 132);
        boxH = Math.max(boxH + 34, contentH + 92);
      }}
      return {{
        cx: mapX(n.x),
        cy: mapY(n.y),
        w: Math.round(boxW),
        h: Math.round(boxH),
        lblLines,
        subLines,
        data: n,
        dp: Number(n.dp !== undefined ? n.dp : 0.05 + idx * 0.10),
      }};
    }});

    // 2. Smart Portrait Spread + AABB Overlap Solver
    if (isPortrait && nodeEntries.length >= 2 && nodeEntries.length <= 4) {{
      const ys = nodeEntries.map(nd => nd.cy);
      if (Math.max(...ys) - Math.min(...ys) < 160) {{
        const usableH = usableBot - usableTop;
        nodeEntries.forEach((nd, i) => {{
          const frac = (i + 0.5) / nodeEntries.length;
          nd.cy = usableTop + frac * usableH;
          nd.cx = VBW * (nodeEntries.length === 2 ? (i === 0 ? 0.36 : 0.64) : (i % 2 === 0 ? 0.32 : 0.68));
        }});
      }}
    }}

    for (let iter = 0; iter < 24; iter++) {{
      for (let i = 0; i < nodeEntries.length; i++) {{
        for (let j = i + 1; j < nodeEntries.length; j++) {{
          const a = nodeEntries[i], b = nodeEntries[j];
          const minDx = (a.w + b.w) * 0.5 + 78;
          const minDy = (a.h + b.h) * 0.5 + 88;
          const dx = b.cx - a.cx;
          const dy = b.cy - a.cy;
          if (Math.abs(dx) < minDx && Math.abs(dy) < minDy) {{
            const penX = minDx - Math.abs(dx);
            const penY = minDy - Math.abs(dy);
            if (penY <= penX || isPortrait) {{
              const s = (dy >= 0 ? 1 : -1) || 1;
              a.cy -= s * penY * 0.45;
              b.cy += s * penY * 0.45;
            }} else {{
              const s = (dx >= 0 ? 1 : -1) || 1;
              a.cx -= s * penX * 0.45;
              b.cx += s * penX * 0.45;
            }}
          }}
        }}
      }}
      nodeEntries.forEach(nd => {{
        const padX = nd.w * 0.5 + 30;
        const padY = nd.h * 0.5 + 22;
        nd.cx = Math.max(padX, Math.min(VBW - padX, nd.cx));
        nd.cy = Math.max(usableTop + padY, Math.min(usableBot - padY, nd.cy));
      }});
    }}

    const nodeMap = {{}};
    nodeEntries.forEach((nd, idx) => {{
      nodeMap[String(nd.data.id || idx)] = nd;
    }});

    // 3. Animated Curved Arrows (stroke-dashoffset) + Glowing Data Packets + Edge Notes
    (STATE.edges || []).forEach((e, idx) => {{
      const a = nodeMap[String(e.from)], b = nodeMap[String(e.to)];
      if (!a || !b) return;
      const col = PAL[e.color] || '#38BDF8';
      const dp = Number(e.dp !== undefined ? e.dp : 0.16 + idx * 0.10);
      const [x1, y1] = boundaryPoint(a, b.cx, b.cy, 8);
      const [x2, y2] = boundaryPoint(b, a.cx, a.cy, 12);
      const dx = x2 - x1, dy = y2 - y1;
      const dist = Math.hypot(dx, dy) || 1;
      const ux = dx / dist, uy = dy / dist;
      const bend = dist < 160 ? 52 : (dist > 220 ? 28 : 36);
      const mx = (x1 + x2) * 0.5 - uy * bend;
      const my = (y1 + y2) * 0.5 + ux * bend;
      const d = `M ${{x1.toFixed(1)}} ${{y1.toFixed(1)}} Q ${{mx.toFixed(1)}} ${{my.toFixed(1)}} ${{x2.toFixed(1)}} ${{y2.toFixed(1)}}`;

      const pEl = makeEl('path', {{
        d, fill: 'none', stroke: col, 'stroke-width': 4.6, 'stroke-linecap': 'round'
      }});
      if (e.dashed) pEl.setAttribute('stroke-dasharray', '13 9');
      svg.appendChild(pEl);
      const len = pEl.getTotalLength ? pEl.getTotalLength() : 250;
      if (!e.dashed) {{
        pEl.style.strokeDasharray = String(len);
        pEl.style.strokeDashoffset = String(len);
        animatedPaths.push({{ el: pEl, len, dp }});
      }} else {{
        pEl.style.opacity = '0';
        revealGroups.push({{ el: pEl, dp }});
      }}

      const ang = Math.atan2(y2 - my, x2 - mx);
      const ah = 18;
      const ax1 = x2 - ah * Math.cos(ang - 0.45), ay1 = y2 - ah * Math.sin(ang - 0.45);
      const ax2 = x2 - ah * Math.cos(ang + 0.45), ay2 = y2 - ah * Math.sin(ang + 0.45);
      const head = makeEl('path', {{
        d: `M ${{ax1.toFixed(1)}} ${{ay1.toFixed(1)}} L ${{x2.toFixed(1)}} ${{y2.toFixed(1)}} L ${{ax2.toFixed(1)}} ${{ay2.toFixed(1)}}`,
        fill: 'none', stroke: col, 'stroke-width': 4.6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'
      }});
      svg.appendChild(head);
      revealGroups.push({{ el: head, dp: dp + 0.06 }});

      const pkt = makeEl('circle', {{ r: 6.5, fill: col, stroke: '#FFFFFF', 'stroke-width': 2, opacity: 0 }});
      svg.appendChild(pkt);
      edgePackets.push({{ el: pkt, x1, y1, mx, my, x2, y2, dp: dp + 0.06 }});

      if (e.label) {{
        const tg = makeEl('g', {{ opacity: 0 }});
        let lblTxt = String(e.label).trim();
        const eFont = '800 20px "Segoe Print", "Ink Free", sans-serif';
        while (lblTxt.length > 8 && measureTextPx(lblTxt, eFont) > 240) {{
          lblTxt = lblTxt.slice(0, -4) + '...';
        }}
        const tw = Math.max(108, measureTextPx(lblTxt, eFont) + 32);
        let lx = 0.25 * x1 + 0.5 * mx + 0.25 * x2;
        let ly = 0.25 * y1 + 0.5 * my + 0.25 * y2;
        lx = Math.max(tw * 0.5 + 14, Math.min(VBW - tw * 0.5 - 14, lx));
        ly = Math.max(usableTop + 22, Math.min(usableBot - 22, ly));
        tg.appendChild(makeEl('rect', {{
          x: lx - tw / 2, y: ly - 20, width: tw, height: 40, rx: 12,
          fill: '#081022', stroke: col, 'stroke-width': 2.2, 'stroke-dasharray': '6 4'
        }}));
        const txt = makeEl('text', {{
          x: lx, y: ly + 7, 'text-anchor': 'middle', fill: '#F8FAFC',
          'font-size': 20, 'font-weight': '800', 'font-family': 'Segoe Print, Ink Free, sans-serif'
        }});
        txt.textContent = lblTxt;
        tg.appendChild(txt);
        labelGroups.push({{ el: tg, dp: dp + 0.04 }});
      }}
    }});

    // 4. Helper: Sketchy Decorative System Icon Silhouettes + Stroke Registration
    function addAnimatedStroke(group, tag, attrs, dp) {{
      const el = makeEl(tag, attrs);
      group.appendChild(el);
      try {{
        const len = el.getTotalLength ? el.getTotalLength() : 0;
        if (len > 4) {{
          el.style.strokeDasharray = String(len);
          el.style.strokeDashoffset = String(len);
          animatedPaths.push({{ el, len, dp }});
        }}
      }} catch (_err) {{}}
      return el;
    }}

    // 5. Render 10 Sketchy Excalidraw Node Shapes + Real Internet SVGs + Step Badges
    Object.values(nodeMap).forEach((nd, idx) => {{
      const n = nd.data;
      const col = PAL[n.color] || '#38BDF8';
      const kind = String(n.kind || 'box').toLowerCase();
      const x = nd.cx - nd.w * 0.5, y = nd.cy - nd.h * 0.5, w = nd.w, h = nd.h;
      const g = makeEl('g', {{ opacity: 0 }});

      if (kind === 'cylinder') {{
        g.appendChild(makeEl('path', {{
          d: `M ${{x}} ${{y + 20}} v ${{h - 40}} c 0 22 ${{w}} 22 ${{w}} 0 v -${{h - 40}} z`,
          fill: '#0C1933', stroke: 'none'
        }}));
        addAnimatedStroke(g, 'path', {{
          d: `M ${{x}} ${{y + 20}} v ${{h - 40}} c 0 22 ${{w}} 22 ${{w}} 0 v -${{h - 40}}`,
          fill: 'none', stroke: col, 'stroke-width': 4.2, 'stroke-linecap': 'round'
        }}, nd.dp);
        addAnimatedStroke(g, 'ellipse', {{
          cx: nd.cx, cy: y + 20, rx: w * 0.5, ry: 20,
          fill: '#122548', stroke: col, 'stroke-width': 4.2
        }}, nd.dp);
        g.appendChild(makeEl('path', {{
          d: `M ${{x}} ${{y + 36}} c 0 15 ${{w}} 15 ${{w}} 0`,
          fill: 'none', stroke: col + '66', 'stroke-width': 2.0, 'stroke-dasharray': '7 5'
        }}));
      }} else if (kind === 'bucket') {{
        const pts = `${{x + 10}},${{y + 18}} ${{x + w - 10}},${{y + 18}} ${{x + w - 34}},${{y + h - 8}} ${{x + 34}},${{y + h - 8}}`;
        g.appendChild(makeEl('polygon', {{ points: pts, fill: '#0C1933', stroke: 'none' }}));
        addAnimatedStroke(g, 'polygon', {{ points: pts, fill: 'none', stroke: col, 'stroke-width': 4.2, 'stroke-linejoin': 'round' }}, nd.dp);
        addAnimatedStroke(g, 'ellipse', {{ cx: nd.cx, cy: y + 18, rx: (w - 20) * 0.5, ry: 12, fill: '#122548', stroke: col, 'stroke-width': 3.5 }}, nd.dp);
      }} else if (kind === 'cloud') {{
        const cPath = `M ${{x + w*0.24}} ${{y + h*0.82}} C ${{x + 6}} ${{y + h*0.82}} ${{x + 6}} ${{y + h*0.42}} ${{x + w*0.24}} ${{y + h*0.36}} C ${{x + w*0.28}} ${{y + 6}} ${{x + w*0.64}} ${{y + 6}} ${{x + w*0.72}} ${{y + h*0.32}} C ${{x + w - 6}} ${{y + h*0.34}} ${{x + w - 6}} ${{y + h*0.82}} ${{x + w*0.76}} ${{y + h*0.82}} Z`;
        g.appendChild(makeEl('path', {{ d: cPath, fill: '#0C1933', stroke: 'none' }}));
        addAnimatedStroke(g, 'path', {{ d: cPath, fill: 'none', stroke: col, 'stroke-width': 4.4, 'stroke-linejoin': 'round' }}, nd.dp);
      }} else if (kind === 'server') {{
        g.appendChild(makeEl('rect', {{ x, y, width: w, height: h, rx: 14, fill: '#0C1933' }}));
        const [d1, d2] = sketchRectPaths(x, y, w, h, (idx + 1) * 41, STATE.wobble || 2.8);
        addAnimatedStroke(g, 'path', {{ d: d1, fill: 'none', stroke: col, 'stroke-width': 4.4, 'stroke-linecap': 'round' }}, nd.dp);
        g.appendChild(makeEl('path', {{ d: d2, fill: 'none', stroke: col + '88', 'stroke-width': 2.1 }}, ));
        // Server rack horizontal bay ticks & status LEDs
        [0.34, 0.66].forEach(ry => {{
          g.appendChild(makeEl('line', {{ x1: x + 16, y1: y + h * ry, x2: x + w - 16, y2: y + h * ry, stroke: col + '44', 'stroke-width': 2, 'stroke-dasharray': '6 5' }}));
          g.appendChild(makeEl('circle', {{ cx: x + w - 26, cy: y + h * ry - 12, r: 5, fill: '#34D399' }}));
        }});
      }} else if (kind === 'lock' || kind === 'shield') {{
        const sPath = `M ${{nd.cx}} ${{y}} L ${{x + w - 10}} ${{y + h*0.24}} V ${{y + h*0.62}} C ${{x + w - 10}} ${{y + h*0.86}} ${{nd.cx}} ${{y + h}} ${{nd.cx}} ${{y + h}} C ${{nd.cx}} ${{y + h}} ${{x + 10}} ${{y + h*0.86}} ${{x + 10}} ${{y + h*0.62}} V ${{y + h*0.24}} Z`;
        g.appendChild(makeEl('path', {{ d: sPath, fill: '#0C1933', stroke: 'none' }}));
        addAnimatedStroke(g, 'path', {{ d: sPath, fill: 'none', stroke: col, 'stroke-width': 4.4, 'stroke-linejoin': 'round' }}, nd.dp);
      }} else if (kind === 'trash' || kind === 'filter') {{
        const tPts = `${{x + 12}},${{y + 18}} ${{x + w - 12}},${{y + 18}} ${{x + w - 34}},${{y + h}} ${{x + 34}},${{y + h}}`;
        g.appendChild(makeEl('polygon', {{ points: tPts, fill: '#1C1020', stroke: 'none' }}));
        addAnimatedStroke(g, 'polygon', {{ points: tPts, fill: 'none', stroke: col, 'stroke-width': 4.2, 'stroke-linejoin': 'round' }}, nd.dp);
        addAnimatedStroke(g, 'line', {{ x1: x + 4, y1: y + 18, x2: x + w - 4, y2: y + 18, stroke: col, 'stroke-width': 5, 'stroke-linecap': 'round' }}, nd.dp);
      }} else if (kind === 'diamond') {{
        const pts = `${{nd.cx}},${{nd.cy - h * 0.5}} ${{nd.cx + w * 0.5}},${{nd.cy}} ${{nd.cx}},${{nd.cy + h * 0.5}} ${{nd.cx - w * 0.5}},${{nd.cy}}`;
        g.appendChild(makeEl('polygon', {{ points: pts, fill: '#0C1933', stroke: 'none' }}));
        addAnimatedStroke(g, 'polygon', {{ points: pts, fill: 'none', stroke: col, 'stroke-width': 4.4, 'stroke-linejoin': 'round' }}, nd.dp);
      }} else {{
        g.appendChild(makeEl('rect', {{ x, y, width: w, height: h, rx: kind === 'queue' ? 30 : 16, fill: '#0C1933' }}));
        g.appendChild(makeEl('rect', {{ x, y, width: w, height: h, rx: kind === 'queue' ? 30 : 16, fill: col + '1D' }}));
        const [d1, d2] = sketchRectPaths(x, y, w, h, (idx + 1) * 37, STATE.wobble || 2.8);
        addAnimatedStroke(g, 'path', {{ d: d1, fill: 'none', stroke: col, 'stroke-width': 4.4, 'stroke-linecap': 'round' }}, nd.dp);
        g.appendChild(makeEl('path', {{ d: d2, fill: 'none', stroke: col + '99', 'stroke-width': 2.1, 'stroke-linecap': 'round' }}));
      }}

      // Embedded Real Internet Vector Icon Badge (top-right inside node) when resolved via Iconify
      const iconW = n.icon_uri ? 46 : 0;
      if (n.icon_uri) {{
        g.appendChild(makeEl('circle', {{
          cx: x + w - 34, cy: y + 34, r: 24,
          fill: '#081022', stroke: col + '99', 'stroke-width': 2.0
        }}));
        const imEl = makeEl('image', {{
          href: n.icon_uri, x: x + w - 50, y: y + 18, width: 32, height: 32,
          preserveAspectRatio: 'xMidYMid meet'
        }});
        g.appendChild(imEl);
      }}

      // Hand-drawn Circled Step Badge (top-left corner like ByteByteGo diagrams)
      if (n.step) {{
        g.appendChild(makeEl('circle', {{
          cx: x + 10, cy: y + 10, r: 19,
          fill: col, stroke: '#0B1120', 'stroke-width': 3.2
        }}));
        const stTxt = makeEl('text', {{
          x: x + 10, y: y + 17, 'text-anchor': 'middle',
          fill: '#0B1120', 'font-size': 21, 'font-weight': '900',
          'font-family': 'Segoe UI, sans-serif'
        }});
        stTxt.textContent = String(n.step);
        g.appendChild(stTxt);
      }}

      const textCenterX = iconW ? nd.cx - 14 : nd.cx;
      const lblCount = nd.lblLines.length;
      const subCount = nd.subLines.length;
      const totalBlockH = lblCount * 36 + (subCount ? 8 + subCount * 26 : 0);
      const yOffset = (kind === 'cylinder' || kind === 'bucket') ? 16 : 0;
      let curY = nd.cy + yOffset - totalBlockH * 0.5 + 25;

      nd.lblLines.forEach(line => {{
        const lbl = makeEl('text', {{
          x: textCenterX, y: curY, 'text-anchor': 'middle',
          fill: '#FFFFFF', 'font-size': 31, 'font-weight': '900',
          'font-family': 'Segoe Print, Ink Free, sans-serif'
        }});
        lbl.textContent = line;
        g.appendChild(lbl);
        curY += 36;
      }});

      if (subCount) {{
        curY += 3;
        nd.subLines.forEach(line => {{
          const sub = makeEl('text', {{
            x: textCenterX, y: curY, 'text-anchor': 'middle',
            fill: col, 'font-size': 21, 'font-weight': '800', 'font-family': 'Cascadia Code, monospace'
          }});
          sub.textContent = line;
          g.appendChild(sub);
          curY += 26;
        }});
      }}

      svg.appendChild(g);
      revealGroups.push({{ el: g, dp: nd.dp }});
    }});

    labelGroups.forEach(lg => {{
      svg.appendChild(lg.el);
      revealGroups.push(lg);
    }});

    // Glowing Live Marker Pen Tip that traces currently drawing edges/boxes
    const markerPen = makeEl('g', {{ id: 'markerPen', opacity: 0 }});
    markerPen.appendChild(makeEl('circle', {{ cx: 0, cy: 0, r: 10, fill: '#FDE047', opacity: 0.45 }}));
    markerPen.appendChild(makeEl('path', {{
      d: 'M 0 0 L 14 -26 L 24 -16 Z',
      fill: '#F8FAFC', stroke: '#38BDF8', 'stroke-width': 2.2, 'stroke-linejoin': 'round'
    }}));
    svg.appendChild(markerPen);

    // 6. Tilted 3D Red-Pinned Post-it Sticky Notes (Yellow / Pink / Mint)
    const stickyEls = [];
    (STATE.stickies || []).forEach((stRaw, idx) => {{
      const st = (typeof stRaw === 'string') ? {{ title: '⚠️ TRAP RULE', text: stRaw, color: 'amber' }} : (stRaw || {{}});
      const toneStr = String(st.color || 'amber').toLowerCase();
      const toneCls = toneStr === 'rose' || toneStr === 'pink' ? 'pink' : (toneStr === 'emerald' || toneStr === 'mint' ? 'mint' : '');
      const rot = (STATE.stickies || []).length === 1 ? -1.4 : (idx % 2 === 0 ? -1.8 : 1.5);
      const dp = Number(st.dp !== undefined ? st.dp : 0.28 + idx * 0.16);
      const card = document.createElement('div');
      card.className = `sticky-note ${{toneCls}}`;
      card.style.transform = `rotate(${{rot}}deg) scale(0.94)`;
      card.innerHTML = `<div class="sticky-pin"></div>` +
        `<div class="sticky-title">${{String(st.title || '📌 PRO TIP').replace(/</g,'&lt;')}}</div>` +
        `<div class="sticky-txt">${{String(st.text || '').replace(/</g,'&lt;')}}</div>`;
      stickyLayer.appendChild(card);
      stickyEls.push({{ el: card, dp, rot }});
    }});

    window.__setStudioProgress = function(wp, lp) {{
      const p = Math.max(0, Math.min(1, Number(wp) || 0));
      const t = Math.max(0, Math.min(1, Number(lp !== undefined ? lp : p) || 0));
      const spd = Number(STATE.draw_speed || 1.15);

      revealGroups.forEach(item => {{
        const f = Math.max(0, Math.min(1, (p - item.dp + 0.08) / 0.11));
        item.el.setAttribute('opacity', f.toFixed(3));
        item.el.style.opacity = f.toFixed(3);
      }});

      let activePenPt = null;
      animatedPaths.forEach(ap => {{
        const local = Math.max(0, Math.min(1, ((t - ap.dp + 0.06) * spd) / 0.24));
        ap.el.style.strokeDashoffset = (ap.len * (1 - local)).toFixed(1);
        if (local > 0.02 && local < 0.97 && ap.el.getPointAtLength) {{
          try {{
            const pt = ap.el.getPointAtLength(ap.len * local);
            activePenPt = [pt.x, pt.y];
          }} catch (_e) {{}}
        }}
      }});

      if (activePenPt) {{
        markerPen.setAttribute('transform', `translate(${{activePenPt[0].toFixed(1)}}, ${{activePenPt[1].toFixed(1)}})`);
        markerPen.setAttribute('opacity', '0.95');
      }} else {{
        markerPen.setAttribute('opacity', '0');
      }}

      edgePackets.forEach(pk => {{
        if (t < pk.dp) {{ pk.el.setAttribute('opacity', '0'); return; }}
        const u = ((t - pk.dp) * 1.9) % 1.0;
        const imu = 1 - u;
        const bx = imu * imu * pk.x1 + 2 * imu * u * pk.mx + u * u * pk.x2;
        const by = imu * imu * pk.y1 + 2 * imu * u * pk.my + u * u * pk.y2;
        pk.el.setAttribute('cx', bx.toFixed(1));
        pk.el.setAttribute('cy', by.toFixed(1));
        pk.el.setAttribute('opacity', '0.96');
      }});

      stickyEls.forEach(s => {{
        const f = Math.max(0, Math.min(1, (p - s.dp + 0.08) / 0.12));
        s.el.style.opacity = f.toFixed(3);
        s.el.style.transform = `rotate(${{s.rot}}deg) scale(${{(0.92 + 0.08 * f).toFixed(3)}}) translateY(${{(10 * (1 - f)).toFixed(1)}}px)`;
      }});

      const tbCloud = document.getElementById('tbCloud');
      if (tbCloud) {{
        const cf = Math.max(0, Math.min(1, (p - 0.14) / 0.16));
        tbCloud.style.opacity = cf.toFixed(3);
        tbCloud.style.transform = `scale(${{(0.9 + 0.1 * cf).toFixed(3)}})`;
      }}

      const fp = document.getElementById('footerPill');
      if (fp) {{
        const ff = Math.max(0, Math.min(1, (p - 0.58) / 0.14));
        fp.style.opacity = ff.toFixed(3);
      }}
    }};
    window.__setStudioProgress(1.0, 1.0);
  </script>
</body>
</html>"""


def render_v4_whiteboard_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
) -> Path:
    """Renders all FPS frames for a Studio V4 Blueprint Whiteboard Studio scene."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    duration = max(1.2, float(scene.get("duration", 4.5)))
    total_frames = max(18, int(round(duration * max(15, int(fps or VIDEO_FPS)))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        try:
            old.unlink()
        except Exception:
            pass

    html_doc = _build_whiteboard_html(scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="wp_lp",
    ):
        return out_dir

    # Graceful headless Pillow fallback
    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (11, 17, 32))
    draw = ImageDraw.Draw(img)
    draw.rectangle([48, 220, w - 48, h - 220], outline=(56, 189, 248), width=3)
    draw.text((76, 110), f"{vd.get('headline_white','')} {vd.get('headline_accent','')}", fill=(248, 250, 252))
    for i, nd in enumerate(list(vd.get("diagram_nodes") or [])[:6]):
        draw.text((90, 280 + i * 56), f"[{nd.get('label', 'Node')}] - {nd.get('sublabel', '')}", fill=(56, 189, 248))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir
