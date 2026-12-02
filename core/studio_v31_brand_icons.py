"""
Studio V31 — Brand Vector Glyphs, Icon-Connected ETL Pipelines, SAP 3-Tier & Parquet Cubes.

Also provides `svg_fit_text` auto-scaling / 2-line wrapping helper so long technical
titles never truncate or overflow SVG container bounds.
"""

from __future__ import annotations

import html
import math
from typing import Any, Callable, Dict, List, Optional


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def svg_fit_text(
    cx: int,
    cy: int,
    text: str,
    max_w: int,
    base_fs: int = 21,
    min_fs: int = 13,
    fill: str = "#F8FAFC",
    anchor: str = "middle",
    max_lines: int = 2,
    family: str = "Consolas,monospace",
) -> str:
    """Render SVG text that auto-scales or wraps cleanly to 2 lines so labels never clip."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    # Approximate monospace glyph width = 0.60 * font_size
    est_chars_per_line = max(8, int(max_w / max(8.0, base_fs * 0.60)))
    if len(raw) <= est_chars_per_line or max_lines <= 1:
        fs = base_fs
        while fs > min_fs and len(raw) * fs * 0.60 > max_w:
            fs -= 1
        return (
            f'<text x="{cx}" y="{cy}" text-anchor="{anchor}" fill="{fill}" '
            f'font-size="{fs}" font-weight="900" font-family="{family}">{_esc(raw)}</text>'
        )

    words = raw.split()
    l1, l2 = [], []
    cur = 0
    for w in words:
        if cur + len(w) <= est_chars_per_line or not l1:
            l1.append(w)
            cur += len(w) + 1
        else:
            l2.append(w)
    s1 = " ".join(l1)
    s2 = " ".join(l2)
    if not s2:
        mid = len(raw) // 2
        s1, s2 = raw[:mid], raw[mid:]
    longest = max(len(s1), len(s2))
    fs = base_fs - 2
    while fs > min_fs and longest * fs * 0.60 > max_w:
        fs -= 1
    dy = int(fs * 1.15)
    return (
        f'<text x="{cx}" y="{cy - dy // 3}" text-anchor="{anchor}" fill="{fill}" '
        f'font-size="{fs}" font-weight="900" font-family="{family}">'
        f'<tspan x="{cx}" dy="0">{_esc(s1)}</tspan>'
        f'<tspan x="{cx}" dy="{dy}">{_esc(s2)}</tspan>'
        f'</text>'
    )


def brand_glyph_svg(kind: str, cx: int, cy: int, scale: float = 1.0) -> str:
    """Crisp inline vector glyph for Claude, ChatGPT, Gemini, AWS, GCP, SAP, Snowflake, Oracle, Python, Airflow & ETL icons."""
    k = str(kind or "").lower()
    tr = f'transform="translate({cx},{cy}) scale({scale:.2f})"'
    if "claude_code" in k or "claudecode" in k:
        return (
            f'<g {tr}>'
            '<rect x="-26" y="-22" width="52" height="44" rx="9" fill="#18121E" stroke="#F97316" stroke-width="2.5"/>'
            '<text x="-14" y="4" fill="#FB923C" font-size="18" font-weight="900" font-family="Consolas">&gt;_</text>'
            '<circle cx="14" cy="2" r="10" fill="rgba(249,115,22,0.22)" stroke="#FB923C" stroke-width="2"/>'
            '<path d="M14 -7 V11 M5 2 H23 M8 -4 L20 8 M20 -4 L8 8" stroke="#FDBA74" stroke-width="2.2" stroke-linecap="round"/>'
            '</g>'
        )
    if "claude" in k:
        spokes = "".join(
            f'<line x1="0" y1="0" x2="{int(22*math.cos(i*math.pi/6))}" y2="{int(22*math.sin(i*math.pi/6))}" stroke="#FB923C" stroke-width="3.5" stroke-linecap="round"/>'
            for i in range(12)
        )
        return f'<g {tr}>{spokes}<circle cx="0" cy="0" r="6" fill="#FED7AA"/></g>'
    if "chatgpt" in k or "openai" in k:
        petals = "".join(
            f'<ellipse cx="{int(9*math.cos(i*math.pi/3))}" cy="{int(9*math.sin(i*math.pi/3))}" rx="12" ry="7" fill="none" stroke="#34D399" stroke-width="2.5" transform="rotate({i*60},{int(9*math.cos(i*math.pi/3))},{int(9*math.sin(i*math.pi/3))})"/>'
            for i in range(6)
        )
        return f'<g {tr}>{petals}</g>'
    if "gemini" in k:
        return (
            f'<g {tr}>'
            '<path d="M0 -25 Q4 -4 25 0 Q4 4 0 25 Q-4 4 -25 0 Q-4 -4 0 -25 Z" fill="#38BDF8" stroke="#C084FC" stroke-width="2"/>'
            '<circle cx="0" cy="0" r="5" fill="#FDE68A"/>'
            '</g>'
        )
    if "aws" in k:
        return (
            f'<g {tr}>'
            '<path d="M-24 10 H24 A11 11 0 0 0 22 -10 A16 15 0 0 0 -10 -14 A13 13 0 0 0 -24 10 Z" fill="rgba(249,115,22,0.22)" stroke="#FB923C" stroke-width="2.5"/>'
            '<path d="M-16 17 Q0 25 18 16" fill="none" stroke="#FBBF24" stroke-width="3" stroke-linecap="round"/>'
            '</g>'
        )
    if "gcp" in k:
        return (
            f'<g {tr}>'
            '<polygon points="-14,-22 14,-22 26,0 14,22 -14,22 -26,0" fill="#0F1D3B" stroke="#38BDF8" stroke-width="2.5"/>'
            '<polygon points="0,-13 11,-6 11,7 0,14 -11,7 -11,-6" fill="#FBBF24" opacity="0.88"/>'
            '<circle cx="0" cy="0" r="5" fill="#0B162C"/>'
            '</g>'
        )
    if "sap" in k:
        return (
            f'<g {tr}>'
            '<polygon points="-28,-16 28,-16 12,16 -28,16" fill="#0284C7" stroke="#38BDF8" stroke-width="2"/>'
            '<text x="-5" y="6" text-anchor="middle" fill="#FFF" font-size="16" font-weight="900" font-family="Segoe UI,sans-serif">SAP</text>'
            '</g>'
        )
    if "snowflake" in k:
        sp = "".join(
            f'<line x1="{-int(16*math.cos(i*math.pi/3))}" y1="{-int(16*math.sin(i*math.pi/3))}" x2="{int(16*math.cos(i*math.pi/3))}" y2="{int(16*math.sin(i*math.pi/3))}" stroke="#BAE6FD" stroke-width="2.5"/>'
            for i in range(3)
        )
        return (
            f'<g {tr}>'
            '<path d="M-24 12 H24 A11 11 0 0 0 22 -8 A15 14 0 0 0 -9 -12 A12 12 0 0 0 -24 12 Z" fill="rgba(56,189,248,0.22)" stroke="#38BDF8" stroke-width="2.2"/>'
            f'{sp}</g>'
        )
    if "oracle" in k or "db" in k or "sql" in k or "source" in k:
        col = "#F43F5E" if "oracle" in k else "#38BDF8"
        return (
            f'<g {tr}>'
            f'<ellipse cx="0" cy="-14" rx="20" ry="7" fill="#172A4E" stroke="{col}" stroke-width="2.4"/>'
            f'<path d="M-20 -14 V14 A20 7 0 0 0 20 14 V-14" fill="rgba(56,189,248,0.20)" stroke="{col}" stroke-width="2.4"/>'
            f'<ellipse cx="0" cy="-1" rx="20" ry="6" fill="none" stroke="{col}" stroke-width="1.5"/>'
            '</g>'
        )
    if "python" in k:
        return (
            f'<g {tr}>'
            '<rect x="-20" y="-20" width="24" height="22" rx="7" fill="#2563EB" stroke="#60A5FA" stroke-width="2"/>'
            '<rect x="-4" y="-2" width="24" height="22" rx="7" fill="#EAB308" stroke="#FDE047" stroke-width="2"/>'
            '<circle cx="-11" cy="-12" r="2.5" fill="#FFF"/><circle cx="11" cy="12" r="2.5" fill="#0F172A"/>'
            '</g>'
        )
    if "airflow" in k:
        return (
            f'<g {tr}>'
            '<path d="M0 0 Q14 -22 22 -4 Q6 4 0 0 Z" fill="#10B981"/><path d="M0 0 Q22 14 4 22 Q-4 6 0 0 Z" fill="#38BDF8"/>'
            '<path d="M0 0 Q-14 22 -22 4 Q-6 -4 0 0 Z" fill="#F43F5E"/><path d="M0 0 Q-22 -14 -4 -22 Q4 -6 0 0 Z" fill="#A855F7"/>'
            '</g>'
        )
    if "dual_gear" in k or "transform" in k:
        return (
            f'<g {tr}>'
            '<circle cx="-9" cy="7" r="13" fill="rgba(251,146,60,0.24)" stroke="#FB923C" stroke-width="3.5" stroke-dasharray="6 4"/>'
            '<circle cx="-9" cy="7" r="5" fill="#FB923C"/>'
            '<circle cx="12" cy="-10" r="10" fill="rgba(251,191,36,0.24)" stroke="#FBBF24" stroke-width="3" stroke-dasharray="5 3"/>'
            '<circle cx="12" cy="-10" r="4" fill="#FBBF24"/>'
            '</g>'
        )
    if "gear" in k or "extract" in k:
        return (
            f'<g {tr}>'
            '<circle cx="0" cy="0" r="18" fill="rgba(168,85,247,0.25)" stroke="#A855F7" stroke-width="6" stroke-dasharray="7 5"/>'
            '<circle cx="0" cy="0" r="9" fill="#0B162C" stroke="#C084FC" stroke-width="2.5"/>'
            '</g>'
        )
    if "building" in k or "warehouse" in k or "load" in k:
        return (
            f'<g {tr}>'
            '<rect x="-22" y="-18" width="32" height="38" rx="4" fill="rgba(20,184,166,0.26)" stroke="#2DD4BF" stroke-width="2.2"/>'
            '<rect x="-15" y="-10" width="7" height="7" fill="#5EEAD4"/><rect x="-3" y="-10" width="7" height="7" fill="#5EEAD4"/>'
            '<rect x="-15" y="2" width="7" height="7" fill="#5EEAD4"/><rect x="-3" y="2" width="7" height="7" fill="#5EEAD4"/>'
            '<ellipse cx="14" cy="4" rx="11" ry="4" fill="#0F2A2E" stroke="#2DD4BF" stroke-width="2"/>'
            '<path d="M3 4 V20 A11 4 0 0 0 25 20 V4" fill="rgba(45,212,191,0.28)" stroke="#2DD4BF" stroke-width="2"/>'
            '</g>'
        )
    # Bar Chart / Analytics / Data Sink
    return (
        f'<g {tr}>'
        '<path d="M-22 -20 V18 H24" fill="none" stroke="#FB7185" stroke-width="2.5"/>'
        '<rect x="-16" y="0" width="7" height="16" rx="2" fill="#FDA4AF"/>'
        '<rect x="-5" y="-12" width="7" height="28" rx="2" fill="#FB7185"/>'
        '<rect x="6" y="-4" width="7" height="20" rx="2" fill="#FDA4AF"/>'
        '<rect x="17" y="-18" width="7" height="34" rx="2" fill="#F43F5E"/>'
        '</g>'
    )


# ---------------------------------------------------------------------------
# 1. ICON-CONNECTED ETL / PIPELINE ARCHETYPE (User Image 1 & 3 Inspired!)
# ---------------------------------------------------------------------------

def _render_icon_etl_pipeline(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    slabs = [str(s).strip() for s in (vd.get("slabs") or []) if str(s).strip()]
    if len(slabs) < 4:
        slabs = ["Source Systems", "Extract", "Transform", "Load", "Data Sink"]
    nodes_5 = slabs[:5]
    default_icons = ["source", "extract", "dual_gear", "building", "chart"]
    icon_keys = vd.get("icons") or default_icons
    cols = ["#38BDF8", "#A855F7", "#FB923C", "#2DD4BF", "#F43F5E"]

    # Two-row crisp zigzag layout on 9:16 canvas so 5 clean large icons + directional arrows NEVER cramp!
    # Row 1: 0 -> 1 -> 2  (Left to Right) | Row 2: -> 3 -> 4 (Clean L-bend downward)
    coords = [(185, 235), (470, 235), (755, 235), (310, 545), (650, 545)] if len(nodes_5) >= 5 else [(185, 250), (755, 250), (185, 550), (755, 550)]
    links = [(0, 1), (1, 2), (2, 3), (3, 4)] if len(nodes_5) >= 5 else [(0, 1), (1, 2), (2, 3)]

    lines_svg, pkts_svg, cards_svg = [], [], []
    for idx, (a, b) in enumerate(links):
        x1, y1 = coords[a]
        x2, y2 = coords[b]
        c = cols[idx % len(cols)]
        if abs(y1 - y2) < 20:
            sx, ex = x1 + 92, x2 - 92
            lines_svg.append(
                f'<line x1="{sx}" y1="{y1}" x2="{ex}" y2="{y2}" stroke="{c}" stroke-width="5" data-scan="line" data-rev="{0.14+idx*0.12:.2f}"/>'
                f'<polygon points="{ex},{y2} {ex-14},{y2-9} {ex-14},{y2+9}" fill="{c}" data-rev="{0.14+idx*0.12:.2f}"/>'
            )
            pkts_svg.append(f'<circle cx="{sx}" cy="{y1}" r="7.5" fill="{c}" stroke="#FFF" stroke-width="1.6" data-pkt="{sx},{y1},{ex},{y2},{idx*0.2:.2f}"/>')
        else:
            # Smooth zig-zag drop from node 2 (right top) down to node 3 (left bottom)
            path_d = f"M {x1} {y1+92} C {x1} {y1+195}, {x2} {y2-175}, {x2} {y2-92}"
            lines_svg.append(
                f'<path d="{path_d}" fill="none" stroke="{c}" stroke-width="4.5" data-scan="line" data-rev="{0.14+idx*0.12:.2f}"/>'
                f'<polygon points="{x2},{y2-92} {x2-9},{y2-106} {x2+9},{y2-106}" fill="{c}" data-rev="{0.14+idx*0.12:.2f}"/>'
            )
            pkts_svg.append(f'<circle cx="{x1}" cy="{y1+92}" r="7.5" fill="{c}" stroke="#FFF" stroke-width="1.6" data-pkt="{x1},{y1+92},{x2},{y2-92},{idx*0.2:.2f}"/>')

    sub_badges = ("CDC / REST", "STREAM EXTRACT", "DBT / SPARK", "BULK UPSERT", "OLAP / BI")
    for i, lbl in enumerate(nodes_5):
        cx, cy = coords[i]
        c = cols[i % len(cols)]
        ic = str(icon_keys[i]) if i < len(icon_keys) else default_icons[i % len(default_icons)]
        sb = sub_badges[i % len(sub_badges)]
        cards_svg.append(
            f'<g data-rev="{0.08 + i * 0.12:.2f}">'
            f'<polygon points="{cx-78},{cy+98} {cx+88},{cy+98} {cx+78},{cy+110} {cx-88},{cy+110}" fill="#040D1E" stroke="{c}" stroke-width="1.6"/>'
            f'<rect x="{cx-88}" y="{cy-90}" width="176" height="188" rx="22" fill="rgba(11,24,48,0.96)" stroke="{c}" stroke-width="3"/>'
            f'{brand_glyph_svg(ic, cx, cy - 26, scale=1.4)}'
            f'{svg_fit_text(cx, cy + 36, lbl, max_w=156, base_fs=18, min_fs=13, fill="#F8FAFC")}'
            f'<rect x="{cx-66}" y="{cy+68}" width="132" height="22" rx="7" fill="#071329" stroke="{c}" stroke-width="1.2"/>'
            f'<text x="{cx}" y="{cy+83}" text-anchor="middle" fill="{c}" font-size="12" font-weight="900" font-family="Consolas,monospace">{sb}</text>'
            f'</g>'
        )

    footer_bar = (
        f'<g data-rev="0.58">'
        f'<rect x="75" y="704" width="790" height="58" rx="14" fill="rgba(8,20,44,0.94)" stroke="{acc}" stroke-width="2"/>'
        f'<text x="470" y="739" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">'
        f'END-TO-END SYNC • SLA 99.99% • ZERO DATA LOSS ✓</text>'
        f'</g>'
    )
    return f"""
    <div class="stage-svg-box">
      <svg viewBox="0 0 940 800">
        <text x="470" y="64" text-anchor="middle" fill="{acc}" font-size="23" font-weight="900" font-family="Consolas,monospace">{_esc(str(vd.get("gate_label") or "CLEAN ICON PIPELINE FLOW")[:36])}</text>
        {"".join(lines_svg)}{"".join(pkts_svg)}{"".join(cards_svg)}{footer_bar}
      </svg>
    </div>"""


# ---------------------------------------------------------------------------
# 2. BRAND ECOSYSTEM GRID & SAP 3-TIER + PARQUET 3D CUBES (User Image 2 Inspired!)
# ---------------------------------------------------------------------------

def _render_brand_ecosystem_and_sap(arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    if arch == "sap_3tier_enterprise_stack":
        tiers = [
            ("Presentation Layer", "SAP GUI / Fiori Web Browser", "#22D3EE", "building"),
            ("Application Layer", "ABAP Dispatcher • SAP NetWeaver", "#38BDF8", "dual_gear"),
            ("Database Layer", "SAP HANA In-Memory Column DB", "#A855F7", "oracle"),
        ]
        custom = [str(s) for s in (vd.get("slabs") or []) if str(s).strip()]
        cards = []
        for i, (t_title, t_sub, col, ic) in enumerate(tiers):
            y = 100 + i * 195
            lbl_sub = custom[i] if i < len(custom) else t_sub
            proto = "OData / HTTPS" if i == 0 else "RFC / ADBC"
            conn = (
                f'<line x1="305" y1="{y+138}" x2="305" y2="{y+192}" stroke="{col}" stroke-width="4.5" data-scan="line"/>'
                f'<rect x="318" y="{y+150}" width="136" height="24" rx="8" fill="#071329" stroke="{col}" stroke-width="1.3"/>'
                f'<text x="386" y="{y+166}" text-anchor="middle" fill="{col}" font-size="13" font-weight="900" font-family="Consolas,monospace">{proto}</text>'
                f'<circle cx="305" cy="{y+138}" r="7" fill="{col}" stroke="#FFF" stroke-width="1.5" data-pkt="305,{y+138},305,{y+192},{i*0.25:.2f}"/>'
                if i < 2 else ""
            )
            cards.append(
                f'<g data-rev="{0.10 + i * 0.16:.2f}">'
                f'{conn}'
                f'<polygon points="75,{y+122} 535,{y+122} 515,{y+142} 55,{y+142}" fill="#040D1E" stroke="{col}" stroke-width="2"/>'
                f'<rect x="55" y="{y}" width="480" height="122" rx="18" fill="rgba(12,28,58,0.95)" stroke="{col}" stroke-width="3"/>'
                f'{brand_glyph_svg("sap" if i == 0 else ic, 128, y + 61, scale=1.2)}'
                f'<text x="335" y="{y+52}" text-anchor="middle" fill="#FFF" font-size="22" font-weight="900">{_esc(t_title)}</text>'
                f'{svg_fit_text(335, y + 88, lbl_sub, max_w=320, base_fs=17, min_fs=13, fill=col)}'
                f'<line x1="535" y1="{y+61}" x2="595" y2="{y+61}" stroke="{col}" stroke-width="3"/>'
                f'<rect x="595" y="{y+26}" width="295" height="70" rx="12" fill="#071329" stroke="{col}" stroke-width="2"/>'
                f'<text x="742" y="{y+68}" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">TIER 0{i+1} ACTIVE ✓</text>'
                f'</g>'
            )
        sap_footer = '<rect x="55" y="704" width="835" height="54" rx="14" fill="rgba(8,20,44,0.94)" stroke="#22D3EE" stroke-width="2"/><text x="472" y="737" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">CODE-TO-DATA PUSHDOWN • CDS + HANA IN-MEMORY ✓</text>'
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="60" text-anchor="middle" fill="{acc}" font-size="23" font-weight="900" font-family="Consolas,monospace">SAP 3-TIER ENTERPRISE ARCHITECTURE</text>{"".join(cards)}{sap_footer}</svg></div>'

    if arch == "de_parquet_columnar_cubes":
        rg_box = '<rect x="85" y="135" width="490" height="535" rx="22" fill="rgba(8,19,40,0.45)" stroke="#38BDF8" stroke-width="2" stroke-dasharray="10 7"/><text x="115" y="162" fill="#38BDF8" font-size="16" font-weight="900" font-family="Consolas,monospace">PARQUET ROW GROUP 01</text>'
        cubes = []
        for idx in range(9):
            r_i, c_i = divmod(idx, 3)
            x, y = 115 + c_i * 155, 205 + r_i * 155
            skip = c_i == 2
            col = "#475569" if skip else ("#22D3EE" if c_i == 0 else "#10B981")
            fill = "rgba(30,41,59,0.55)" if skip else ("rgba(34,211,238,0.22)" if c_i == 0 else "rgba(16,185,129,0.22)")
            cubes.append(
                f'<g data-rev="{0.08 + idx * 0.05:.2f}">'
                f'<polygon points="{x},{y} {x+115},{y} {x+135},{y-20} {x+20},{y-20}" fill="#0D2244" stroke="{col}" stroke-width="2"/>'
                f'<polygon points="{x+115},{y} {x+135},{y-20} {x+135},{y+85} {x+115},{y+105}" fill="#071329" stroke="{col}" stroke-width="2"/>'
                f'<rect x="{x}" y="{y}" width="115" height="105" rx="8" fill="{fill}" stroke="{col}" stroke-width="2.5"/>'
                f'<text x="{x+57}" y="{y+58}" text-anchor="middle" fill="{"#94A3B8" if skip else "#FFF"}" font-size="19" font-weight="900" font-family="Consolas,monospace">{"PRUNED" if skip else f"COL_{c_i+1}"}</text>'
                f'</g>'
            )
        notes = [
            ("Micro-Partitions", "#22D3EE", 258),
            ("Column Chunks", "#10B981", 412),
            ("Pruning Skipped Blocks", "#F43F5E", 566),
        ]
        n_svg = "".join(
            f'<g data-rev="{0.36 + i * 0.10:.2f}">'
            f'<line x1="575" y1="{y}" x2="640" y2="{y}" stroke="{c}" stroke-width="3.5" data-scan="line"/>'
            f'<rect x="640" y="{y-30}" width="262" height="60" rx="12" fill="#0B1B38" stroke="{c}" stroke-width="2.5"/>'
            f'<text x="771" y="{y+7}" text-anchor="middle" fill="{c}" font-size="18" font-weight="900" font-family="Consolas,monospace">{lbl}</text>'
            f'</g>'
            for i, (lbl, c, y) in enumerate(notes)
        )
        pq_footer = '<rect x="85" y="704" width="817" height="54" rx="14" fill="rgba(8,20,44,0.94)" stroke="#10B981" stroke-width="2"/><text x="493" y="737" text-anchor="middle" fill="#A7F3D0" font-size="18" font-weight="900" font-family="Consolas,monospace">PREDICATE PUSHDOWN • -78% SCAN I/O • ZSTD + RLE ✓</text>'
        return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="68" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">PARQUET COLUMNAR STORAGE CUBES</text>{rg_box}{"".join(cubes)}{n_svg}{pq_footer}</svg></div>'

    # Brand Ecosystems Showcase / Connected Stack Map (Claude, ChatGPT, Gemini, AWS, GCP, Snowflake, Oracle, Python, SAP)
    brands = [
        ("Claude", "claude", "#FB923C", "LLM AGENT"), ("Claude Code", "claude_code", "#F97316", "CLI DEV"), ("ChatGPT", "chatgpt", "#34D399", "REASONING"),
        ("Gemini", "gemini", "#38BDF8", "MULTIMODAL"), ("AWS Cloud", "aws", "#FBBF24", "INFRA / S3"), ("GCP Cloud", "gcp", "#60A5FA", "BIGQUERY"),
        ("SAP ERP", "sap", "#0EA5E9", "ENTERPRISE"), ("Snowflake", "snowflake", "#38BDF8", "DATA CLOUD"), ("Python", "python", "#FACC15", "RUNTIME"),
    ]
    custom_labels = [str(s) for s in (vd.get("slabs") or []) if str(s).strip()]
    bus_lines = "".join(
        f'<line x1="120" y1="{210 + r * 185}" x2="820" y2="{210 + r * 185}" stroke="#1E3A5F" stroke-width="3" stroke-dasharray="10 6"/>'
        for r in range(3)
    ) + '<line x1="470" y1="210" x2="470" y2="580" stroke="#1E3A5F" stroke-width="3" stroke-dasharray="10 6"/>'
    cells = []
    for i, (bname, bicon, col, role_tag) in enumerate(brands):
        r_i, c_i = divmod(i, 3)
        cx, cy = 190 + c_i * 280, 210 + r_i * 185
        disp = custom_labels[i] if i < len(custom_labels) else bname
        cells.append(
            f'<g data-rev="{0.06 + i * 0.06:.2f}">'
            f'<polygon points="{cx-108},{cy+72} {cx+118},{cy+72} {cx+108},{cy+84} {cx-118},{cy+84}" fill="#040D1E" stroke="{col}" stroke-width="1.6"/>'
            f'<rect x="{cx-118}" y="{cy-74}" width="236" height="148" rx="18" fill="rgba(11,24,48,0.96)" stroke="{col}" stroke-width="2.5"/>'
            f'<text x="{cx+104}" y="{cy-52}" text-anchor="end" fill="{col}" font-size="11" font-weight="900" font-family="Consolas,monospace">{role_tag}</text>'
            f'{brand_glyph_svg(bicon, cx, cy - 14, scale=1.25)}'
            f'{svg_fit_text(cx, cy + 48, disp, max_w=210, base_fs=19, min_fs=13, fill="#F8FAFC")}'
            f'</g>'
        )
    eco_footer = '<rect x="72" y="704" width="796" height="54" rx="14" fill="rgba(8,20,44,0.94)" stroke="#38BDF8" stroke-width="2"/><text x="470" y="737" text-anchor="middle" fill="#BAE6FD" font-size="18" font-weight="900" font-family="Consolas,monospace">UNIFIED AI AGENTS • MULTI-CLOUD • ENTERPRISE DATA STACK</text>'
    return f'<div class="stage-svg-box"><svg viewBox="0 0 940 800"><text x="470" y="64" text-anchor="middle" fill="{acc}" font-size="24" font-weight="900" font-family="Consolas,monospace">CONNECTED TECH ECOSYSTEM STACK</text>{bus_lines}{"".join(cells)}{eco_footer}</svg></div>'


def render_brand_and_icon_archetype(
    arch: str, vd: Dict[str, Any], acc: str, esc: Callable[[Any], str],
) -> Optional[str]:
    """Dispatch Icon-Connected Pipelines, Brand Ecosystem Stacks, SAP 3-Tier & Parquet 3D Cubes."""
    if arch in ("de_etl_icon_pipeline", "de_elt_modern_icon_flow", "ai_rag_icon_pipeline", "cloud_cicd_icon_conveyor"):
        return _render_icon_etl_pipeline(arch, vd, acc, esc)
    if arch in ("sap_3tier_enterprise_stack", "de_parquet_columnar_cubes", "brand_ai_cloud_ecosystem_grid"):
        return _render_brand_ecosystem_and_sap(arch, vd, acc, esc)
    return None
