"""
Bespoke Crystal-Glass Visual Widgets & Safe Vector SVG Renderer for Studio V41
==============================================================================
Pure-Black OLED Crystal Glass edition with large, normal-weight, zero-clipping
typography (`>= 20px` on-screen, `>= 20px` SVG labels, max 3 spacious diagram nodes)
and simple readable code snippets.
"""

from __future__ import annotations

import base64
import html
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.config import ASSETS_DIR


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


_CODE_KW = {
    "SELECT", "FROM", "WHERE", "GROUP", "BY", "HAVING", "ORDER", "LIMIT", "JOIN", "LEFT",
    "RIGHT", "INNER", "ON", "AS", "AND", "OR", "NOT", "IS", "NULL", "IN", "EXISTS",
    "CASE", "WHEN", "THEN", "ELSE", "END", "WITH", "OVER", "PARTITION", "MERGE", "USING",
    "def", "class", "return", "yield", "for", "while", "if", "elif", "else", "in", "not",
    "and", "or", "is", "None", "True", "False", "with", "as", "try", "except", "raise",
    "import", "from", "async", "await", "broadcast", "cache", "repartition", "coalesce",
}
_CODE_FN = {
    "COUNT", "SUM", "AVG", "MIN", "MAX", "ROW_NUMBER", "RANK", "DENSE_RANK", "COALESCE",
    "CURRENT_DATE", "DATEADD", "len", "range", "open", "print", "next", "set", "dict",
    "list", "S3KeySensor", "PythonOperator", "SparkSession", "spark", "F", "col",
}


def highlight_code_html(code_text: str, max_lines: int = 6) -> str:
    src_lines = [ln.rstrip() for ln in str(code_text or "").strip().splitlines() if ln.strip()]
    if not src_lines:
        return ""
    src = "\n".join(src_lines[:max_lines])
    token_re = re.compile(
        r"(#[^\n]*|--[^\n]*|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)"
    )
    out: List[str] = []
    pos = 0
    for m in token_re.finditer(src):
        if m.start() > pos:
            out.append(_esc(src[pos : m.start()]))
        tok = m.group(0)
        if tok.startswith("#") or tok.startswith("--"):
            out.append(f'<span class="cm">{_esc(tok)}</span>')
        elif tok.startswith("'") or tok.startswith('"'):
            out.append(f'<span class="st">{_esc(tok)}</span>')
        elif tok[0].isdigit():
            out.append(f'<span class="nm">{_esc(tok)}</span>')
        elif tok in _CODE_KW or tok.upper() in _CODE_KW:
            out.append(f'<span class="kw">{_esc(tok)}</span>')
        elif tok in _CODE_FN or tok.upper() in _CODE_FN:
            out.append(f'<span class="fn">{_esc(tok)}</span>')
        else:
            out.append(_esc(tok))
        pos = m.end()
    if pos < len(src):
        out.append(_esc(src[pos:]))
    return "".join(out)


def _normalize_svg_root(attrs: str) -> str:
    cleaned = re.sub(r'\b(width|height)\s*=\s*"[^"]*"', "", attrs, flags=re.IGNORECASE).strip()
    return f'<svg {cleaned} width="100%" height="auto" style="display:block;max-height:310px;font-family:\'Arial\',\'Roboto\',\'Segoe UI\',sans-serif;">'


def sanitize_custom_svg(svg_raw: str) -> str:
    """
    Safely validates AI-generated SVG diagrams and prevents unreadable micro-text
    or box-edge clipping (if cramped >3 horizontal boxes or overflowing text, returns ''
    so clean 3-node Crystal Glass SVG fallback renders instead).
    """
    raw = str(svg_raw or "").strip()
    if "<svg" not in raw.lower() or "</svg>" not in raw.lower():
        return ""
    m = re.search(r"<svg[\s\S]*?</svg>", raw, flags=re.IGNORECASE)
    if not m:
        return ""
    svg = m.group(0)
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<foreignObject[\s\S]*?</foreignObject>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"\son\w+\s*=\s*(['\"])[\s\S]*?\1", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"https?://[^\s'\"]+", "", svg, flags=re.IGNORECASE)

    # Reject cramped SVGs (>4 rectangles or very narrow boxes where phone downscale turns text zigzag)
    rect_widths = [float(w) for w in re.findall(r'<rect\b[^>]*\bwidth\s*=\s*"(\d+(?:\.\d+)?)"', svg, flags=re.I)]
    narrow_boxes = [w for w in rect_widths if 40.0 <= w < 190.0]
    if len(narrow_boxes) >= 4 or len(rect_widths) > 6:
        return ""

    # Reject if any text label is overly long inside small box (prevents text overflowing rect border)
    txt_contents = re.findall(r"<text\b[^>]*>([\s\S]*?)</text>", svg, flags=re.I)
    if any(len(re.sub(r"<[^>]+>", "", t).strip()) > 28 for t in txt_contents):
        return ""

    if "viewBox=" not in svg and "viewbox=" not in svg.lower():
        svg = re.sub(r"<svg\b", '<svg viewBox="0 0 860 220"', svg, count=1, flags=re.IGNORECASE)
    svg = re.sub(r"<svg\b([^>]*)>", lambda mm: _normalize_svg_root(mm.group(1)), svg, count=1, flags=re.IGNORECASE)

    # Enforce readable SVG font sizes >= 23px and clean medium stroke weights
    svg = re.sub(
        r'font-size\s*=\s*"(\d+(?:\.\d+)?)"',
        lambda fm: f'font-size="{max(23, int(float(fm.group(1))))}"',
        svg,
        flags=re.IGNORECASE,
    )
    svg = re.sub(
        r'font-weight\s*=\s*"(500|600|700|800|900|bold)"',
        'font-weight="400"',
        svg,
        flags=re.IGNORECASE,
    )
    if len(svg) < 120:
        return ""
    return svg


def _build_3box_crystal_svg(nodes: List[Dict[str, str]]) -> str:
    """Renders 3 spacious matte charcoal SVG boxes with soft, glare-free regular typography."""
    n0 = nodes[0] if len(nodes) > 0 else {"title": "STAGE 1", "sub1": "Ingest Raw", "sub2": "Schema Check", "stroke": "#8A743B", "fg": "#D2BC7E"}
    n1 = nodes[1] if len(nodes) > 1 else {"title": "STAGE 2", "sub1": "Transform", "sub2": "Idempotent", "stroke": "#396D8C", "fg": "#8EC0DB"}
    n2 = nodes[2] if len(nodes) > 2 else {"title": "STAGE 3", "sub1": "Serve BI", "sub2": "Zero Dupes", "stroke": "#34725B", "fg": "#85C2AB"}

    _MATTE_STROKE = {
        "#FBBF24": "#8A743B", "#38BDF8": "#396D8C", "#34D399": "#34725B",
        "#A78BFA": "#685894", "#FB7185": "#8A4754",
    }
    _MATTE_FG = {
        "#FDE68A": "#D2BC7E", "#7DD3FC": "#8EC0DB", "#6EE7B7": "#85C2AB",
        "#DDD6FE": "#B8ADE0", "#FECDD3": "#D49BA6", "#E0F2FE": "#C6D5E6",
    }

    def _box(x: int, w_b: int, n: Dict[str, str]) -> str:
        cx = x + w_b // 2
        st = _MATTE_STROKE.get(n.get("stroke", ""), n.get("stroke", "#396D8C"))
        fg = _MATTE_FG.get(n.get("fg", ""), n.get("fg", "#C6D5E6"))
        t = _esc((n.get("title") or "")[:16])
        s1 = _esc((n.get("sub1") or "")[:20])
        s2 = _esc((n.get("sub2") or "")[:20])
        return (
            f'<rect x="{x}" y="12" width="{w_b}" height="188" rx="20" fill="#151A24" stroke="{st}" stroke-width="2"/>'
            f'<text x="{cx}" y="68" text-anchor="middle" fill="{fg}" font-size="27" font-weight="400">{t}</text>'
            f'<text x="{cx}" y="116" text-anchor="middle" fill="#D2D9E3" font-size="24" font-weight="400">{s1}</text>'
            f'<text x="{cx}" y="158" text-anchor="middle" fill="#B2BECE" font-size="23" font-weight="400">{s2}</text>'
        )

    return (
        '<svg viewBox="0 0 860 212" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
        'style="display:block;max-height:290px;font-family:\'Arial\',\'Roboto\',\'Segoe UI\',sans-serif;">'
        + _box(12, 236, n0)
        + '<line x1="254" y1="106" x2="294" y2="106" stroke="#396D8C" stroke-width="2.5"/>'
        + '<polygon points="294,97 310,106 294,115" fill="#4D8BB0"/>'
        + '<circle cx="276" cy="106" r="9" fill="#1B2A38"/><circle cx="276" cy="106" r="4.5" fill="#5D9DC2"/>'
        + _box(314, 232, n1)
        + '<line x1="552" y1="106" x2="592" y2="106" stroke="#34725B" stroke-width="2.5"/>'
        + '<polygon points="592,97 608,106 592,115" fill="#4B9177"/>'
        + '<circle cx="574" cy="106" r="9" fill="#182C26"/><circle cx="574" cy="106" r="4.5" fill="#5BB090"/>'
        + _box(612, 236, n2)
        + '</svg>'
    )


def build_domain_svg_fallback(topic: str, flow_steps: Optional[List[Dict[str, Any]]] = None) -> str:
    """Builds a spacious 3-box Crystal Glass SVG diagram that never clips or blurs at mobile width."""
    low = f" {str(topic or '').lower()} "

    if any(k in low for k in ("snowflake", "micro-partition", "pruning", "clustering")):
        return _build_3box_crystal_svg([
            {"title": "SQL FILTER", "sub1": "WHERE dt = Nov 25", "sub2": "Header Check", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "PRUNED 92%", "sub1": "Part P1..P9 Skipped", "sub2": "Zero Cold Scan", "stroke": "#FBBF24", "fg": "#FDE68A"},
            {"title": "PART P10 HIT", "sub1": "Nov 21-30 Only", "sub2": "Fast Sub-Second", "stroke": "#34D399", "fg": "#6EE7B7"},
        ])

    if any(k in low for k in ("aws", "s3", "glue", "athena", "redshift", "ec2", "lambda", "lake")):
        return _build_3box_crystal_svg([
            {"title": "S3 DATA LAKE", "sub1": "Parquet + Snappy", "sub2": "Partition dt=...", "stroke": "#FBBF24", "fg": "#FDE68A"},
            {"title": "AWS GLUE", "sub1": "Serverless Spark", "sub2": "Schema Registry", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "ATHENA SQL", "sub1": "Columnar Pushdown", "sub2": "90% Less Scan", "stroke": "#34D399", "fg": "#6EE7B7"},
        ])

    if any(k in low for k in ("airflow", "dag", "orchestr", "scheduler", "sensor")):
        return _build_3box_crystal_svg([
            {"title": "AIRFLOW DAG", "sub1": "Deferrable Sensor", "sub2": "Zero Worker Hold", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "DQ + STATE", "sub1": "Schema & Row Gate", "sub2": "Checkpoint Run-ID", "stroke": "#A78BFA", "fg": "#DDD6FE"},
            {"title": "ATOMIC LOAD", "sub1": "Safe Idempotent", "sub2": "Zero Dupes / SLA", "stroke": "#34D399", "fg": "#6EE7B7"},
        ])

    if any(k in low for k in ("ci/cd", "cicd", "deploy", "git", "banking", "pii", "security")):
        return _build_3box_crystal_svg([
            {"title": "GIT + SCAN", "sub1": "SQL Lint & PII", "sub2": "Unit Check Gate", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "SHADOW UAT", "sub1": "Masked Prod Data", "sub2": "Great Expectations", "stroke": "#FBBF24", "fg": "#FDE68A"},
            {"title": "BLUE-GREEN", "sub1": "Instant Switch", "sub2": "Safe Rollback", "stroke": "#34D399", "fg": "#6EE7B7"},
        ])

    st = list(flow_steps or [])
    if len(st) >= 3:
        return _build_3box_crystal_svg([
            {"title": str(st[0].get("title") or "1. Ingest"), "sub1": str(st[0].get("desc") or "Validate Input"), "sub2": "Stage Ready", "stroke": "#FB7185", "fg": "#FECDD3"},
            {"title": str(st[1].get("title") or "2. Process"), "sub1": str(st[1].get("desc") or "Transform Safe"), "sub2": "Checkpoint", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": str(st[2].get("title") or "3. Serve"), "sub1": str(st[2].get("desc") or "Atomic Output"), "sub2": "Zero Dupes", "stroke": "#34D399", "fg": "#6EE7B7"},
        ])

    return _build_3box_crystal_svg([
        {"title": "1. INGEST", "sub1": "Schema & DQ Gate", "sub2": "Reject Bad Rows", "stroke": "#FB7185", "fg": "#FECDD3"},
        {"title": "2. COMPUTE", "sub1": "Pruned Partition", "sub2": "Idempotent Run", "stroke": "#38BDF8", "fg": "#7DD3FC"},
        {"title": "3. SERVE SLA", "sub1": "Atomic Snapshot", "sub2": "Zero Duplicates", "stroke": "#34D399", "fg": "#6EE7B7"},
    ])


def render_center_widget_html(card: Dict[str, Any], beat_idx: int, topic_hint: str = "") -> str:
    """Renders any of the 9 topic-adaptive Crystal Glass visual widgets with spacious non-clipping text."""
    ans_mode = str(card.get("answer_mode") or "theory").lower().strip()
    intro = _esc(card.get("answer_intro") or "")
    intro_html = f'<div class="msg">{intro}</div>' if intro else ""

    if ans_mode == "custom_svg":
        svg_nodes = card.get("svg_nodes")
        if isinstance(svg_nodes, list) and len(svg_nodes) >= 3:
            svg_clean = _build_3box_crystal_svg([
                {
                    "title": str(svg_nodes[0].get("title") or "STAGE 1"),
                    "sub1": str(svg_nodes[0].get("sub1") or ""),
                    "sub2": str(svg_nodes[0].get("sub2") or ""),
                    "stroke": "#FBBF24",
                    "fg": "#FDE68A",
                },
                {
                    "title": str(svg_nodes[1].get("title") or "STAGE 2"),
                    "sub1": str(svg_nodes[1].get("sub1") or ""),
                    "sub2": str(svg_nodes[1].get("sub2") or ""),
                    "stroke": "#38BDF8",
                    "fg": "#7DD3FC",
                },
                {
                    "title": str(svg_nodes[2].get("title") or "STAGE 3"),
                    "sub1": str(svg_nodes[2].get("sub1") or ""),
                    "sub2": str(svg_nodes[2].get("sub2") or ""),
                    "stroke": "#34D399",
                    "fg": "#6EE7B7",
                },
            ])
        else:
            svg_clean = sanitize_custom_svg(card.get("custom_svg") or "")
            if not svg_clean:
                svg_clean = build_domain_svg_fallback(topic_hint or card.get("domain_label") or "", card.get("flow_steps"))
        svg_title = _esc(card.get("svg_title") or "LIVE CRYSTAL BLUEPRINT")
        mem_kw = list(card.get("memory_keywords") or [])[:3]
        chips = (
            '<div class="chip-bar">' + "".join(f'<span class="mchip"><b>{_esc(m.get("key") or "")}:</b> {_esc(m.get("note") or "")}</span>' for m in mem_kw) + "</div>"
            if mem_kw and beat_idx <= 2
            else ""
        )
        return f'{intro_html}<div class="svg-stage"><div class="svg-hdr"><span>{svg_title}</span><span>&#9679; LIVE FLOW</span></div><div class="svg-wrap">{svg_clean}</div></div>{chips}'

    if ans_mode == "versus_matrix":
        vh = list(card.get("versus_headers") or ["Criteria", "Option A", "Option B"])[:3]
        vr = list(card.get("versus_rows") or [["Latency", "Fast OLTP", "Analytical Scan"], ["Use Case", "Daily Ops", "BI / ML"]])[:4]
        ths = "".join(f"<th>{_esc(h)}</th>" for h in vh)
        rows = "".join(
            "<tr>" + "".join(f'<td class="c-key">{_esc(v)}</td>' if ci == 0 else f"<td>{_esc(v)}</td>" for ci, v in enumerate(list(r)[:3])) + "</tr>"
            for r in vr
        )
        win = _esc(card.get("versus_winner") or "")
        win_html = f'<div class="win-note"><b>Winner Rule:</b> {win}</div>' if win else ""
        return f'{intro_html}<div class="tbl-card"><table class="v-tbl"><thead><tr>{ths}</tr></thead><tbody>{rows}</tbody></table></div>{win_html}'

    if ans_mode == "code_diff":
        bad_c = highlight_code_html(card.get("bad_code") or card.get("code_snippet") or "# Slow full scan\ndf.collect()", max_lines=3)
        good_c = highlight_code_html(card.get("good_code") or "# Fast pruned write\ndf.filter(dt).write()", max_lines=3)
        sp_badge = _esc(card.get("speedup_badge") or "10x Faster")
        return (
            f'{intro_html}'
            f'<div class="diff-wrap">'
            f'<div class="diff-box bad"><div class="d-bar"><span>&#10007; BROKEN / SLOW</span><span>AVOID</span></div><pre class="cw-pre">{bad_c}</pre></div>'
            f'<div class="diff-box good"><div class="d-bar"><span>&#10003; SIMPLE FIX</span><span class="sp-pill">{sp_badge}</span></div><pre class="cw-pre">{good_c}</pre></div>'
            f'</div>'
        )

    if ans_mode == "data_table":
        th_l = list(card.get("table_headers") or ["ID", "CUST", "AMT"])[:4]
        tr_l = list(card.get("table_rows") or [["101", "Asha", "5000"], ["102", "Ravi", "2000"]])[:3]
        ths = "".join(f"<th>{_esc(h)}</th>" for h in th_l)
        rows = "".join("<tr>" + "".join(f"<td>{_esc(v)}</td>" for v in list(r)[:4]) + "</tr>" for r in tr_l)
        q_code = highlight_code_html(card.get("code_snippet") or "SELECT * FROM txns WHERE amt > 3000;", max_lines=4)
        out_res = _esc(card.get("code_output") or "-> Output: 101 | Asha | 5000")
        return (
            f'{intro_html}'
            f'<div class="dt-grid">'
            f'<div class="tbl-card"><table class="v-tbl"><thead><tr>{ths}</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<div class="code-w"><pre class="cw-pre">{q_code}</pre><div class="out-bar">{out_res}</div></div>'
            f'</div>'
        )

    if ans_mode == "metric_bars":
        bars = list(card.get("metric_bars") or [
            {"label": "Unpartitioned Full Scan", "value_text": "18.4 sec (4 TB)", "pct": 94, "tone": "warn"},
            {"label": "Clustered + Pruned", "value_text": "1.1 sec (120 GB)", "pct": 22, "tone": "ok"},
        ])[:4]
        bar_divs = []
        for b in bars:
            pct = min(100, max(12, int(b.get("pct") or 50)))
            t_cls = "ok" if str(b.get("tone") or "").lower() in ("ok", "good", "green") else "warn"
            bar_divs.append(
                f'<div class="mbar-row"><div class="mbar-top"><span>{_esc(b.get("label") or "")}</span><b>{_esc(b.get("value_text") or "")}</b></div>'
                f'<div class="mbar-tr"><div class="mbar-fl {t_cls}" style="width:{pct}%"></div></div></div>'
            )
        return f'{intro_html}<div class="mbar-box">{"".join(bar_divs)}</div>'

    if ans_mode == "incident_trace":
        a_title = _esc(card.get("alert_title") or "P1 PROD ALERT: SLA BREACH / OOM")
        tr_lines = list(card.get("trace_lines") or ["ERR 10:14 Executor OOM on skewed key", "FIX: Salt join keys + enable AQE"])[:3]
        t_html = "".join(f'<div class="tr-ln">{_esc(ln)}</div>' for ln in tr_lines)
        fix_pts = list(card.get("theory_points") or [])[:2]
        f_html = "".join(f'<div class="pt"><b>{_esc(p.get("title") or "Fix")}:</b> {_esc(p.get("desc") or "")}</div>' for p in fix_pts)
        return f'{intro_html}<div class="inc-box"><div class="inc-hdr">&#9888; {a_title}</div><div class="inc-logs">{t_html}</div></div>{f_html}'

    if ans_mode == "code":
        c_fn = _esc(card.get("code_filename") or "solution.py")
        c_lg = _esc(card.get("code_lang") or "Code")
        c_html = highlight_code_html(card.get("code_snippet") or "", max_lines=5)
        c_out = _esc(card.get("code_output") or "")
        out_html = f'<div class="out-bar">{c_out}</div>' if c_out else ""
        return f'{intro_html}<div class="code-w"><div class="cw-bar"><span>{c_fn}</span><span>{c_lg}</span></div><pre class="cw-pre">{c_html}</pre>{out_html}</div>'

    if ans_mode == "process_flow":
        steps = list(card.get("flow_steps") or [])[:3]
        f_nodes = []
        for s_i, st_d in enumerate(steps):
            stt = str(st_d.get("state") or "info").lower()
            s_cls = "fbox ok" if stt == "ok" else ("fbox warn" if stt == "warn" else "fbox")
            f_nodes.append(f'<div class="{s_cls}"><div class="ft">{_esc(st_d.get("title") or "")}</div><div class="fd">{_esc(st_d.get("desc") or "")}</div></div>')
            if s_i < len(steps) - 1:
                f_nodes.append('<div class="farr">&rarr;</div>')
        mem_kw = list(card.get("memory_keywords") or [])[:3]
        m_html = ""
        if mem_kw and beat_idx <= 2:
            m_cards = "".join(f'<div class="mnode"><b>{_esc(m.get("key") or "")}</b>{_esc(m.get("note") or "")}</div>' for m in mem_kw)
            m_html = f'<div class="mem"><div class="mem-t">&#129504; KEY MEMORY HOOKS</div><div class="mem-g">{m_cards}</div></div>'
        return f'{intro_html}<div class="flow"><div class="frow">{"".join(f_nodes)}</div></div>{m_html}'

    # Default: theory
    pts = list(card.get("theory_points") or [])[:2]
    pt_html = "".join(f'<div class="pt"><b>{_esc(p.get("title") or "Point")}:</b> {_esc(p.get("desc") or "")}</div>' for p in pts)
    mem_kw = list(card.get("memory_keywords") or [])[:3]
    m_cards = "".join(f'<div class="mnode"><b>{_esc(m.get("key") or "")}</b>{_esc(m.get("note") or "")}</div>' for m in mem_kw)
    m_html = f'<div class="mem"><div class="mem-t">&#129504; MEMORY KEYWORDS</div><div class="mem-g">{m_cards}</div></div>' if mem_kw else ""
    return f'{intro_html}<div class="pts">{pt_html}</div>{m_html}'


def _detect_hook_archetype(hint: str) -> str:
    low = f" {str(hint or '').lower()} "
    if any(k in low for k in ("snowflake", "micro-partition", "prun", "cluster", "cache", "warehouse")):
        return "pruning"
    if any(k in low for k in ("sql", "join", "window", "cte", "rank", "having", "group", "index", "query")):
        return "sql"
    if any(k in low for k in ("ci/cd", "cicd", "airflow", "dag", "batch", "eod", "bod", "sla", "rollback", "checkpoint", "restart", "etl", "pipeline")):
        return "pipeline"
    if any(k in low for k in ("aws", "s3", "glue", "athena", "lake", "spark", "kafka", "stream", "iceberg", "delta")):
        return "lakehouse"
    return "code"


def render_opening_hook_visual_html(card: Dict[str, Any], phase: float = 0.62, anim_eased: float = 1.0) -> str:
    """
    Renders a rich, cinematic Beat-0 Topic Visual Hook with real Brand Logos, Alert/Issue callout,
    camera push-in zoom, multi-shape geometric objects, and topic-specific animated motion.
    Automatically disappears once Candidate begins Beat 1, and syncs directly into Cover Thumbnails.
    """
    ph = max(0.0, min(1.0, float(phase)))
    ae = max(0.0, min(1.0, float(anim_eased)))
    hv = card.get("hook_visual") if isinstance(card.get("hook_visual"), dict) else {}
    topic_ctx = " ".join([
        str(card.get("domain_label") or ""),
        str(card.get("q_text") or ""),
        str(hv.get("title") or ""),
        str(hv.get("archetype") or ""),
    ])
    arch = str(hv.get("archetype") or "").strip().lower()
    if arch not in ("pruning", "pipeline", "sql", "lakehouse", "code"):
        arch = _detect_hook_archetype(topic_ctx)

    icon_cache = Path(ASSETS_DIR) / "icons_cache"

    @lru_cache(maxsize=48)
    def _icon_uri(fname: str) -> str:
        p = icon_cache / fname
        if p.exists():
            return "data:image/svg+xml;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
        return ""

    low_ctx = f" {topic_ctx.lower()} "
    brand_picks: List[Tuple[str, str]] = []
    for kw_list, fname, lbl in (
        (("spark", "pyspark"), "logos_apache-spark.svg", "Apache Spark"),
        (("snowflake", "micro-partition", "time travel", "warehouse"), "logos_snowflake-icon.svg", "Snowflake"),
        (("s3", "bucket"), "logos_aws-s3.svg", "Amazon S3"),
        (("lambda", "serverless"), "logos_aws-lambda.svg", "AWS Lambda"),
        (("aws", "glue", "athena", "redshift", "ec2"), "logos_aws.svg", "AWS Cloud"),
        (("airflow", "dag", "sensor"), "logos_airflow-icon.svg", "Airflow"),
        (("kafka", "stream", "event"), "logos_kafka-icon.svg", "Kafka"),
        (("flink",), "simple-icons_apacheflink.svg", "Flink"),
        (("dbt",), "logos_dbt-icon.svg", "dbt"),
        (("sql", "postgres", "query", "join", "window", "having", "index"), "logos_postgresql.svg", "SQL Engine"),
        (("python", "pandas", "yield", "generator", "async"), "logos_python.svg", "Python"),
        (("docker", "container"), "logos_docker-icon.svg", "Docker"),
        (("k8s", "kubernetes", "eks"), "logos_kubernetes.svg", "Kubernetes"),
        (("ci/cd", "cicd", "git", "deploy"), "logos_git-icon.svg", "Git CI/CD"),
        (("redis", "cache"), "logos_redis.svg", "Redis"),
        (("trino",), "simple-icons_trino.svg", "Trino"),
        (("duckdb",), "simple-icons_duckdb.svg", "DuckDB"),
    ):
        if any(k in low_ctx for k in kw_list):
            uri = _icon_uri(fname)
            if uri and all(b[1] != lbl for b in brand_picks):
                brand_picks.append((uri, lbl))
        if len(brand_picks) >= 2:
            break

    # Add contextual engineering / rocket / alert helper icons cleanly
    fallback_by_arch = {
        "pruning": [("logos_snowflake-icon.svg", "Warehouse"), ("lucide_database-zap.svg", "Partition Scan")],
        "pipeline": [("logos_airflow-icon.svg", "Orchestrator"), ("lucide_shield-check.svg", "Checkpoint Gate")],
        "sql": [("logos_postgresql.svg", "SQL Engine"), ("lucide_table-2.svg", "Query Plan")],
        "lakehouse": [("logos_aws-s3.svg", "Data Lake"), ("logos_apache-spark.svg", "Compute")],
        "code": [("logos_python.svg", "Runtime"), ("fluent-emoji-flat_rocket.svg", "Optimization")],
    }
    for fn_fb, lb_fb in fallback_by_arch[arch]:
        if len(brand_picks) >= 2:
            break
        u = _icon_uri(fn_fb)
        if u and all(b[1] != lb_fb for b in brand_picks):
            brand_picks.append((u, lb_fb))

    alert_icon_uri = _icon_uri("lucide_zap.svg") or _icon_uri("lucide_shield-check.svg")
    rocket_uri = _icon_uri("fluent-emoji-flat_rocket.svg") or _icon_uri("lucide_rocket.svg")
    brain_uri = _icon_uri("fluent-emoji-flat_brain.svg") or _icon_uri("lucide_brain-circuit.svg")
    primary_uri = brand_picks[0][0] if brand_picks else alert_icon_uri
    primary_lbl = brand_picks[0][1] if brand_picks else "Core Stack"
    secondary_uri = brand_picks[1][0] if len(brand_picks) > 1 else rocket_uri
    secondary_lbl = brand_picks[1][1] if len(brand_picks) > 1 else "Scale Engine"

    defaults = {
        "pruning": {
            "alert": "COST & SCAN SPIKE RISK",
            "stat": "-92% SCAN",
            "title": "Micro-Partition Pruning Engine",
            "sub": "Metadata radar isolates hot target block without cold table scan",
            "shapes": ["Header Filter", "90% Cold Skip", "Instant Hot Hit"],
        },
        "pipeline": {
            "alert": "SLA BREACH & DUPLICATE RISK",
            "stat": "ZERO DUPES",
            "title": "Checkpoint & Recovery Pipeline",
            "sub": "Replay-safe state gates catch bad batches before production",
            "shapes": ["Quarantine Trap", "Checkpoint Lock", "Auto Recovery"],
        },
        "sql": {
            "alert": "QUERY LOCK & LATENCY TRAP",
            "stat": "12x FASTER",
            "title": "Query Optimizer & Key Flow",
            "sub": "Early row filter + indexed hash match avoids full table shuffle",
            "shapes": ["Predicate Pushdown", "Hash Key Match", "Sorted Frame"],
        },
        "lakehouse": {
            "alert": "SMALL FILES & SKEW BOTTLENECK",
            "stat": "ACID SAFE",
            "title": "Multi-Tier Lakehouse Stream",
            "sub": "Ingests high-velocity events into compacted ACID analytical tables",
            "shapes": ["Event Stream", "ACID Compaction", "BI Sub-Second"],
        },
        "code": {
            "alert": "MEMORY SPIKE & OOM CRASH RISK",
            "stat": "O(1) RAM",
            "title": "High-Throughput Runtime Core",
            "sub": "Streaming execution + bounded state under 10x traffic spikes",
            "shapes": ["Lazy Stream", "Bounded Buffer", "Fault Isolation"],
        },
    }[arch]

    hv_title = _esc(str(hv.get("title") or defaults["title"])[:46])
    hv_sub = _esc(str(hv.get("subtitle") or defaults["sub"])[:84])
    hv_alert = _esc(str(hv.get("alert_text") or card.get("hook_badge") or defaults["alert"])[:34].upper())
    hv_stat = _esc(str(hv.get("shock_stat") or defaults["stat"])[:16].upper())
    raw_shapes = [str(x).strip() for x in (hv.get("shapes") or defaults["shapes"]) if str(x).strip()][:3]
    while len(raw_shapes) < 3:
        raw_shapes.append(defaults["shapes"][len(raw_shapes)])

    # Smooth Beat-0 Camera Zoom + Kinetic Geometry Coordinates
    cam_zoom = round(0.95 + 0.06 * ph + 0.02 * (1.0 - ae), 3)
    bob_a = round(8.0 * math.sin(ph * math.pi * 2), 1)
    bob_b = round(7.0 * math.cos(ph * math.pi * 2), 1)
    rot_deg = round(ph * 180.0, 1)
    dash_off = int(-ph * 72)
    pulse_r = round(14 + 14 * abs(math.sin(ph * math.pi * 2)), 1)
    sweep_x = int(95 + 620 * (0.5 - 0.5 * math.cos(ph * math.pi)))
    pkt1 = (ph * 1.35) % 1.0
    pkt2 = (ph * 1.35 + 0.38) % 1.0
    pkt3 = (ph * 1.35 + 0.72) % 1.0

    # Reusable inline Alert triangle glyph
    alert_tri = (
        '<g transform="translate(0,0)">'
        '<polygon points="0,-16 15,12 -15,12" fill="rgba(224,96,112,0.22)" stroke="#D97282" stroke-width="2" stroke-linejoin="round"/>'
        '<line x1="0" y1="-7" x2="0" y2="3" stroke="#E8B2BA" stroke-width="2.4" stroke-linecap="round"/>'
        '<circle cx="0" cy="8" r="1.6" fill="#E8B2BA"/>'
        '</g>'
    )
    img_primary_node = f'<image href="{primary_uri}" x="-22" y="-22" width="44" height="44"/>' if primary_uri else ""
    img_sec_node = f'<image href="{secondary_uri}" x="-20" y="-20" width="40" height="40"/>' if secondary_uri else ""
    img_brain_node = f'<image href="{brain_uri}" x="-18" y="-18" width="36" height="36"/>' if brain_uri else ""

    cam_wrap_start = f'<g transform="translate(430,138) scale({cam_zoom:.3f}) translate(-430,-138)">'
    cam_wrap_end = "</g>"

    if arch == "pruning":
        # Concentric Radar + Isometric Storage Vaults + Sweeping Scan Beam + Telemetry Wave
        wave_pts = " ".join(
            f"{60 + i * 24},{236 + round(9 * math.sin(i * 0.65 + ph * math.pi * 2), 1)}"
            for i in range(32)
        )
        svg_inner = (
            '<defs>'
            '<linearGradient id="hvG1" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#1E4A6E" stop-opacity="0.45"/>'
            '<stop offset="100%" stop-color="#111C2B" stop-opacity="0.85"/>'
            '</linearGradient>'
            '<linearGradient id="hvG2" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#1E5C48" stop-opacity="0.52"/>'
            '<stop offset="100%" stop-color="#10221C" stop-opacity="0.88"/>'
            '</linearGradient>'
            '</defs>'
            f'<circle cx="670" cy="126" r="{48 + pulse_r}" fill="none" stroke="rgba(76,168,132,0.22)" stroke-width="1.5" stroke-dasharray="8 6"/>'
            f'<circle cx="670" cy="126" r="{74 + pulse_r * 0.6:.1f}" fill="none" stroke="rgba(92,168,224,0.18)" stroke-width="1.2"/>'
            # Brand emblem floating Hexagon on left
            f'<g transform="translate(132,{116 + bob_a})">'
            '<polygon points="0,-54 47,-27 47,27 0,54 -47,27 -47,-27" fill="url(#hvG1)" stroke="#5393BF" stroke-width="2"/>'
            '<circle cx="0" cy="0" r="27" fill="rgba(226,232,240,0.14)"/>'
            f'{img_primary_node}'
            '<text x="0" y="76" text-anchor="middle" fill="#A6C8E0" font-size="16" font-weight="400">QUERY IN</text>'
            '</g>'
            # Curved dual transport rails with skipping vs pruned packets
            f'<path d="M 185 110 Q 345 48 535 110" fill="none" stroke="#4D88AD" stroke-width="2.2" stroke-dasharray="9 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 185 136 Q 345 198 535 136" fill="none" stroke="#3E856B" stroke-width="2.5" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
            # Skipped Ice Shards / Alert hexagon center-top
            f'<g transform="translate(362,{66 + bob_b * 0.5:.1f})">'
            '<polygon points="-64,0 -48,-24 48,-24 64,0 48,24 -48,24" fill="rgba(168,68,84,0.22)" stroke="#B55B6C" stroke-width="1.6"/>'
            f'<g transform="translate(-42,0) scale(0.72)">{alert_tri}</g>'
            '<text x="12" y="6" text-anchor="middle" fill="#DCAAB3" font-size="16" font-weight="400">90% SKIP</text>'
            '</g>'
            # 3D Isometric Partition Cylinder (dimmed) + Hot Target Cylinder
            '<g transform="translate(362,174)">'
            '<ellipse cx="0" cy="-16" rx="56" ry="13" fill="#1C2432" stroke="#4D627D" stroke-width="1.4"/>'
            '<path d="M-56 -16 V16 A56 13 0 0 0 56 16 V-16" fill="rgba(30,40,56,0.72)" stroke="#4D627D" stroke-width="1.4"/>'
            '<text x="0" y="10" text-anchor="middle" fill="#98A8BD" font-size="15" font-weight="400">COLD P1..P9</text>'
            '</g>'
            # Target Emerald Cylinder + Scan Radar
            f'<g transform="translate(670,{118 + bob_b * 0.7:.1f})">'
            '<ellipse cx="0" cy="-34" rx="76" ry="20" fill="#17382D" stroke="#52A889" stroke-width="2"/>'
            '<path d="M-76 -34 V26 A76 20 0 0 0 76 26 V-34" fill="url(#hvG2)" stroke="#52A889" stroke-width="2"/>'
            '<ellipse cx="0" cy="-6" rx="76" ry="18" fill="none" stroke="rgba(138,196,173,0.32)" stroke-width="1.2"/>'
            f'<g transform="translate(0,-34) scale(0.68)">{img_sec_node}</g>'
            '<text x="0" y="16" text-anchor="middle" fill="#B6DEC9" font-size="20" font-weight="400">HOT P10</text>'
            '</g>'
            # Moving laser line & glowing particle packet
            f'<line x1="{sweep_x}" y1="24" x2="{sweep_x}" y2="210" stroke="rgba(111,170,204,0.42)" stroke-width="2" stroke-dasharray="5 5"/>'
            f'<circle cx="{int(185 + 350 * pkt1)}" cy="{int(136 + 30 * math.sin(pkt1 * math.pi))}" r="7" fill="#6EC2A0"/>'
            f'<circle cx="{int(185 + 350 * pkt2)}" cy="{int(110 - 30 * math.sin(pkt2 * math.pi))}" r="5.5" fill="#77B6DB"/>'
            f'<polyline points="{wave_pts}" fill="none" stroke="rgba(105,168,208,0.42)" stroke-width="2" stroke-linecap="round"/>'
        )
    elif arch == "pipeline":
        # Curved Bezier Pipeline + Alert Hazard Diamond + Rotating Gear Ring + Shield Target
        orb_px = int(146 + 568 * pkt1)
        orb_py = int(134 - 44 * math.sin(pkt1 * math.pi))
        orb2_px = int(146 + 568 * pkt2)
        orb2_py = int(134 + 44 * math.sin(pkt2 * math.pi))
        svg_inner = (
            '<defs>'
            '<linearGradient id="hvP1" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#224C72" stop-opacity="0.48"/>'
            '<stop offset="100%" stop-color="#121A26" stop-opacity="0.86"/>'
            '</linearGradient>'
            '</defs>'
            # Orbital radar background rings
            f'<circle cx="430" cy="134" r="{68 + pulse_r * 0.5:.1f}" fill="none" stroke="rgba(212,152,68,0.22)" stroke-width="1.5" stroke-dasharray="7 6"/>'
            f'<path d="M 146 134 Q 430 46 714 134" fill="none" stroke="#4D88AD" stroke-width="2.5" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 146 134 Q 430 222 714 134" fill="none" stroke="#3E856B" stroke-width="2.5" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
            # Node 1: Brand Emblem Circle
            f'<g transform="translate(146,{134 + bob_a * 0.7:.1f})">'
            '<circle cx="0" cy="0" r="52" fill="url(#hvP1)" stroke="#5393BF" stroke-width="2"/>'
            '<circle cx="0" cy="0" r="62" fill="none" stroke="rgba(92,168,224,0.28)" stroke-width="1.2" stroke-dasharray="5 5"/>'
            f'{img_primary_node}'
            '<text x="0" y="40" text-anchor="middle" fill="#B8CEE0" font-size="14" font-weight="400">TRIGGER</text>'
            '</g>'
            # Center Rotating Gear Ring + Alert Diamond Gate
            f'<g transform="translate(430,{134 + bob_b * 0.6:.1f})">'
            f'<circle cx="0" cy="0" r="58" fill="rgba(168,112,38,0.16)" stroke="#B8873D" stroke-width="4" stroke-dasharray="10 8" transform="rotate({rot_deg})"/>'
            '<polygon points="0,-46 54,0 0,46 -54,0" fill="#1D1A16" stroke="#C99A4E" stroke-width="2"/>'
            f'<g transform="translate(0,-14) scale(0.85)">{alert_tri}</g>'
            '<text x="0" y="24" text-anchor="middle" fill="#DEC48C" font-size="16" font-weight="400">GATE CHECK</text>'
            '</g>'
            # Node 3: Shield Target Capsule
            f'<g transform="translate(714,{134 - bob_a * 0.6:.1f})">'
            '<polygon points="0,-54 48,-32 42,24 0,56 -42,24 -48,-32" fill="rgba(26,96,74,0.34)" stroke="#4FA686" stroke-width="2"/>'
            f'{img_sec_node}'
            '<text x="0" y="41" text-anchor="middle" fill="#A6D4C0" font-size="14" font-weight="400">SAFE SLA</text>'
            '</g>'
            # Moving energy packets on both curved arcs
            f'<circle cx="{orb_px}" cy="{orb_py}" r="{8 + pulse_r * 0.2:.1f}" fill="rgba(111,170,204,0.28)" stroke="#7BB8DC" stroke-width="1.5"/>'
            f'<circle cx="{orb_px}" cy="{orb_py}" r="5" fill="#A3D3ED"/>'
            f'<polygon points="{orb2_px},{orb2_py - 8} {orb2_px + 8},{orb2_py} {orb2_px},{orb2_py + 8} {orb2_px - 8},{orb2_py}" fill="#6FC4A2"/>'
        )
    elif arch == "sql":
        # Intersecting Glowing Glass Venn Circles + Diamond Index Tree + Query Stream
        dx = round(14 * math.sin(ph * math.pi * 2), 1)
        svg_inner = (
            f'<circle cx="{218 + dx}" cy="134" r="{84 + pulse_r * 0.25:.1f}" fill="rgba(45,112,168,0.20)" stroke="#5393BF" stroke-width="2"/>'
            f'<circle cx="{328 - dx}" cy="134" r="{84 + pulse_r * 0.25:.1f}" fill="rgba(38,128,96,0.20)" stroke="#4FA686" stroke-width="2"/>'
            # Overlap Lens Hexagon Highlight
            f'<g transform="translate(273,{134 + bob_a * 0.5:.1f})">'
            '<polygon points="0,-42 32,0 0,42 -32,0" fill="rgba(182,148,68,0.26)" stroke="#C9A452" stroke-width="1.8"/>'
            f'<g transform="scale(0.75)">{img_primary_node}</g>'
            '</g>'
            '<text x="172" y="140" text-anchor="middle" fill="#A6C8E0" font-size="18" font-weight="400">LEFT</text>'
            '<text x="374" y="140" text-anchor="middle" fill="#9CD1BB" font-size="18" font-weight="400">RIGHT</text>'
            # Flowing stepped index path
            f'<path d="M 412 134 C 468 72 508 196 574 134" fill="none" stroke="#6FAACC" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            f'<circle cx="{int(412 + 162 * pkt1)}" cy="{int(134 - 36 * math.sin(pkt1 * math.pi * 2))}" r="7" fill="#DEC48C"/>'
            # Output Ranked Pyramid / Crystal Card
            f'<g transform="translate(692,{134 + bob_b * 0.6:.1f})">'
            '<polygon points="0,-60 72,-18 72,38 0,66 -72,38 -72,-18" fill="rgba(46,96,138,0.26)" stroke="#629EC9" stroke-width="2"/>'
            f'<g transform="translate(0,-16) scale(0.8)">{img_sec_node}</g>'
            '<text x="0" y="24" text-anchor="middle" fill="#DCE2EC" font-size="19" font-weight="400">FAST PLAN</text>'
            '<text x="0" y="46" text-anchor="middle" fill="#8AC4AD" font-size="15" font-weight="400">ZERO FULL SCAN</text>'
            '</g>'
        )
    elif arch == "lakehouse":
        # 3D Concentric Lake Cylinder + 3 Curved Speed Streams + Spark Transform Prism
        s1x, s1y = int(170 + 230 * pkt1), int(84 + 46 * pkt1)
        s2x, s2y = int(170 + 230 * pkt2), int(134)
        s3x, s3y = int(170 + 230 * pkt3), int(184 - 46 * pkt3)
        svg_inner = (
            # Multi-lane curved data streams
            f'<path d="M 168 82 Q 285 82 402 130" fill="none" stroke="#C78A58" stroke-width="2" stroke-dasharray="8 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 168 134 L 402 134" fill="none" stroke="#5393BF" stroke-width="2.5" stroke-dasharray="8 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 168 186 Q 285 186 402 138" fill="none" stroke="#4FA686" stroke-width="2" stroke-dasharray="8 6" stroke-dashoffset="{dash_off}"/>'
            f'<circle cx="{s1x}" cy="{s1y}" r="6.5" fill="#D49B6A"/>'
            f'<rect x="{s2x - 6}" y="{s2y - 6}" width="12" height="12" rx="3" fill="#77B6DB"/>'
            f'<polygon points="{s3x},{s3y - 7} {s3x + 7},{s3y} {s3x},{s3y + 7} {s3x - 7},{s3y}" fill="#6FC4A2"/>'
            # Left Lake Storage Cylinder
            f'<g transform="translate(120,{134 + bob_a * 0.6:.1f})">'
            '<ellipse cx="0" cy="-34" rx="56" ry="15" fill="#291E16" stroke="#BA8454" stroke-width="2"/>'
            '<path d="M-56 -34 V28 A56 15 0 0 0 56 28 V-34" fill="rgba(168,108,58,0.22)" stroke="#BA8454" stroke-width="2"/>'
            f'<g transform="translate(0,-4) scale(0.85)">{img_primary_node}</g>'
            '<text x="0" y="56" text-anchor="middle" fill="#D4A67D" font-size="14" font-weight="400">RAW LAKE</text>'
            '</g>'
            # Center Diamond Transform Prism
            f'<g transform="translate(454,{134 + bob_b * 0.6:.1f})">'
            f'<circle cx="0" cy="0" r="{54 + pulse_r * 0.4:.1f}" fill="none" stroke="rgba(92,168,224,0.26)" stroke-width="1.5"/>'
            '<polygon points="0,-52 58,0 0,52 -58,0" fill="#152030" stroke="#5D9EC4" stroke-width="2"/>'
            f'<g transform="scale(0.85)">{img_sec_node}</g>'
            '</g>'
            # Right Gold Serving Stack
            f'<path d="M 516 134 L 620 134" fill="none" stroke="#4FA686" stroke-width="3" stroke-dasharray="9 5" stroke-dashoffset="{dash_off}"/>'
            '<polygon points="620,125 636,134 620,143" fill="#52A889"/>'
            f'<g transform="translate(718,{134 - bob_a * 0.5:.1f})">'
            '<polygon points="0,-54 64,-22 64,28 0,58 -64,28 -64,-22" fill="rgba(26,96,74,0.32)" stroke="#4FA686" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#9CD1BB" font-size="20" font-weight="400">GOLD BI</text>'
            '<text x="0" y="22" text-anchor="middle" fill="#D2D9E3" font-size="15" font-weight="400">ACID SERVE</text>'
            '</g>'
        )
    else:
        # Orbital Atom Constellation + Brand Core + Sinusoidal Load Wave + Rocket
        ang1 = ph * math.pi * 2
        ang2 = ang1 + 2.094
        ang3 = ang1 + 4.188
        o1x, o1y = round(430 + 210 * math.cos(ang1), 1), round(128 + 68 * math.sin(ang1), 1)
        o2x, o2y = round(430 + 210 * math.cos(ang2), 1), round(128 + 68 * math.sin(ang2), 1)
        o3x, o3y = round(430 + 210 * math.cos(ang3), 1), round(128 + 68 * math.sin(ang3), 1)
        svg_inner = (
            '<ellipse cx="430" cy="128" rx="224" ry="74" fill="none" stroke="rgba(92,168,224,0.28)" stroke-width="1.6" stroke-dasharray="8 6"/>'
            '<ellipse cx="430" cy="128" rx="154" ry="52" fill="none" stroke="rgba(154,124,228,0.28)" stroke-width="1.4" transform="rotate(-14 430 128)"/>'
            f'<circle cx="430" cy="128" r="{54 + pulse_r * 0.5:.1f}" fill="rgba(77,136,173,0.14)" stroke="#5393BF" stroke-width="1.6"/>'
            # Central Octagon / Hexagon Core with Brand Logo
            f'<g transform="translate(430,{128 + bob_a * 0.4:.1f})">'
            '<polygon points="0,-54 48,-26 48,26 0,54 -48,26 -48,-26" fill="#161E2E" stroke="#7A6BB5" stroke-width="2"/>'
            f'{img_primary_node}'
            '</g>'
            # Orbiting Feature Nodes (Diamond / Circle / Hexagon)
            f'<g transform="translate({o1x},{o1y})">'
            '<circle cx="0" cy="0" r="30" fill="#172434" stroke="#5D9EC4" stroke-width="1.8"/>'
            f'<g transform="scale(0.68)">{img_sec_node}</g>'
            '</g>'
            f'<g transform="translate({o2x},{o2y})">'
            '<polygon points="0,-30 32,0 0,30 -32,0" fill="#21171D" stroke="#B85C6E" stroke-width="1.8"/>'
            f'<g transform="scale(0.75)">{alert_tri}</g>'
            '</g>'
            f'<g transform="translate({o3x},{o3y})">'
            '<polygon points="0,-30 26,-15 26,15 0,30 -26,15 -26,-15" fill="#142620" stroke="#4FA686" stroke-width="1.8"/>'
            f'<g transform="scale(0.72)">{img_brain_node}</g>'
            '</g>'
        )

    svg = (
        '<svg viewBox="0 0 860 256" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
        'style="display:block;max-height:262px;font-family:\'Arial\',\'Roboto\',sans-serif;">'
        + cam_wrap_start
        + svg_inner
        + cam_wrap_end
        + '</svg>'
    )

    brand_badges = "".join(
        f'<span class="hv-brand">{(f"<img src={chr(39)}{u}{chr(39)}/>" if u else "")}<span>{_esc(lbl)}</span></span>'
        for u, lbl in [(primary_uri, primary_lbl), (secondary_uri, secondary_lbl)]
    )
    alert_img_html = f'<img src="{alert_icon_uri}"/>' if alert_icon_uri else "&#9888;"
    pills = "".join(f'<span class="hv-pill">&#9670; {_esc(s[:22])}</span>' for s in raw_shapes)
    return (
        f'<div class="hook-stage">'
        f'<div class="hv-top">'
        f'<span class="hv-alert">{alert_img_html}<span>{hv_alert}</span></span>'
        f'<span class="hv-stat">{hv_stat}</span>'
        f'</div>'
        f'<div class="hv-title-row">'
        f'<div><div class="hv-title">{hv_title}</div><div class="hv-sub">{hv_sub}</div></div>'
        f'<div class="hv-brands">{brand_badges}</div>'
        f'</div>'
        f'<div class="hv-svg">{svg}</div>'
        f'<div class="hv-shapes">{pills}</div>'
        f'</div>'
    )


WIDGET_CSS = """
.svg-stage{background:#10141C;border:1px solid rgba(148,163,184,0.22);border-radius:16px;overflow:hidden}
.svg-hdr{background:#181F2C;padding:9px 18px;display:flex;justify-content:space-between;align-items:center;font-size:18.5px;font-weight:400;color:#9FB0C7;border-bottom:1px solid rgba(148,163,184,0.16)}
.svg-wrap{padding:8px;display:flex;justify-content:center;align-items:center}
.chip-bar{display:flex;flex-wrap:wrap;gap:9px}
.mchip{background:#13211D;border:1px solid #2A5B4B;border-radius:10px;padding:8px 14px;font-size:24px;font-weight:400;color:#D2D9E3;overflow-wrap:anywhere}
.mchip b{color:#8AC4AD;font-weight:400}
.tbl-card{background:#10141C;border:1px solid rgba(148,163,184,0.22);border-radius:14px;overflow:hidden}
table.v-tbl{width:100%;border-collapse:collapse;font-size:23.5px;table-layout:fixed}
table.v-tbl th{background:#182130;color:#9EBED6;font-weight:400;text-align:left;padding:10px 14px;border-bottom:1px solid rgba(148,163,184,0.18);word-break:break-word}
table.v-tbl td{padding:9px 14px;color:#D2D9E3;font-weight:400;border-bottom:1px solid rgba(148,163,184,0.10);line-height:1.32;word-break:break-word}
table.v-tbl td.c-key{font-weight:400;color:#DCE2EC;background:#151B26}
table.v-tbl tr:last-child td{border-bottom:none}
.win-note{background:#13211D;border-left:3px solid #3C826A;border-radius:10px;padding:9px 15px;font-size:23px;font-weight:400;color:#D2D9E3;line-height:1.34;overflow-wrap:break-word}
.win-note b{color:#8AC4AD;font-weight:400}
.diff-wrap{display:flex;flex-direction:column;gap:9px}
.diff-box{border-radius:14px;overflow:hidden;border:1px solid rgba(148,163,184,0.22);background:#10141C}
.diff-box.bad{border-color:#693542}.diff-box.good{border-color:#2A5E4D}
.d-bar{padding:8px 15px;font-size:18.5px;font-weight:400;color:#B8C4D4;display:flex;justify-content:space-between;align-items:center}
.diff-box.bad .d-bar{background:#211419;color:#D4A5AE}.diff-box.good .d-bar{background:#12221D;color:#97C7B4}
.sp-pill{background:#1D4F40;color:#D2E6DE;padding:3px 12px;border-radius:999px;font-size:18.5px;font-weight:400}
.dt-grid{display:flex;flex-direction:column;gap:9px}
.out-bar{background:#12201C;color:#BDDBD0;font-family:'Consolas',monospace;font-size:22px;font-weight:400;padding:8px 15px;border-top:1px solid rgba(60,130,106,0.35);overflow-wrap:anywhere}
.mbar-box{background:#10141C;border:1px solid rgba(148,163,184,0.22);border-radius:14px;padding:12px 16px;display:flex;flex-direction:column;gap:12px}
.mbar-row{display:flex;flex-direction:column;gap:6px}
.mbar-top{display:flex;justify-content:space-between;font-size:23px;font-weight:400;color:#D2D9E3;gap:10px}
.mbar-top b{color:#D4BE7E;font-weight:400;flex-shrink:0}
.mbar-tr{height:14px;background:#1C2330;border-radius:999px;overflow:hidden}
.mbar-fl{height:100%;border-radius:999px}.mbar-fl.warn{background:#A65A68}.mbar-fl.ok{background:#3F8F73}
.inc-box{background:#191115;border:1px solid #693542;border-radius:14px;overflow:hidden}
.inc-hdr{background:#26151B;color:#D4A5AE;padding:9px 15px;font-size:18.5px;font-weight:400}
.inc-logs{padding:11px 15px;font-family:'Consolas',monospace;font-size:22.5px;font-weight:400;color:#D2D9E3;display:flex;flex-direction:column;gap:6px;overflow-wrap:anywhere}
.hook-stage{background:linear-gradient(155deg,rgba(24,52,82,0.34),rgba(17,32,46,0.52),rgba(20,52,44,0.30));border:1px solid rgba(92,168,224,0.34);box-shadow:inset 0 1px 0 rgba(255,255,255,0.12);border-radius:20px;padding:13px 17px;display:flex;flex-direction:column;gap:9px;overflow:hidden}
.hv-top{display:flex;justify-content:space-between;align-items:center;gap:10px}
.hv-alert{display:inline-flex;align-items:center;gap:8px;background:rgba(168,54,74,0.22);border:1px solid rgba(217,114,130,0.45);border-radius:999px;padding:5px 14px;font-size:17.5px;font-weight:400;color:#E2B4BC;letter-spacing:.3px}
.hv-alert img{width:20px;height:20px;display:block}
.hv-stat{background:rgba(36,118,88,0.24);border:1px solid rgba(82,168,137,0.45);border-radius:999px;padding:5px 14px;font-size:17.5px;font-weight:400;color:#A8DAC5}
.hv-title-row{display:flex;justify-content:space-between;align-items:center;gap:12px}
.hv-title{font-size:29px;font-weight:400;color:#DCE2EC;line-height:1.18}
.hv-sub{font-size:20px;font-weight:400;color:#9FB2C9;line-height:1.28;margin-top:3px}
.hv-brands{display:flex;align-items:center;gap:8px;flex-shrink:0}
.hv-brand{display:inline-flex;align-items:center;gap:7px;background:rgba(255,255,255,0.05);border:1px solid rgba(148,163,184,0.28);border-radius:12px;padding:6px 12px;font-size:17.5px;font-weight:400;color:#CBD6E4}
.hv-brand img{width:26px;height:26px;object-fit:contain;display:block;background:rgba(226,232,240,0.88);border-radius:7px;padding:3px}
.hv-svg{background:linear-gradient(160deg,rgba(12,18,28,0.88),rgba(14,22,32,0.88));border:1px solid rgba(111,170,204,0.22);border-radius:16px;padding:4px;overflow:hidden}
.hv-shapes{display:flex;flex-wrap:wrap;gap:9px;padding-top:2px}
.hv-pill{background:rgba(28,44,64,0.42);border:1px solid rgba(92,168,224,0.34);border-radius:999px;padding:6px 14px;font-size:19px;font-weight:400;color:#BFD3E6}
"""
