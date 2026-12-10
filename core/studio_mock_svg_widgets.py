"""
Bespoke Crystal-Glass Visual Widgets & Safe Vector SVG Renderer for Studio V41
==============================================================================
Pure-Black OLED Crystal Glass edition with large, normal-weight, zero-clipping
typography (`>= 20px` on-screen, `>= 20px` SVG labels, max 3 spacious diagram nodes)
and simple readable code snippets.
"""

from __future__ import annotations

import html
import math
import re
from typing import Any, Dict, List, Optional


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


def render_opening_hook_visual_html(card: Dict[str, Any], phase: float = 0.62) -> str:
    """
    Renders an animated, topic-specific visual hook (objects, geometric shapes, moving pulse,
    and highlight pills) ONLY during Beat 0 when the Interviewer introduces the question,
    and also drives the Beat-0 Portrait Thumbnail cover.
    """
    ph = max(0.0, min(1.0, float(phase)))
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

    defaults = {
        "pruning": {
            "title": "Micro-Partition Pruning Engine",
            "sub": "Skips cold partitions & targets exact header range",
            "shapes": ["Header Min/Max", "90% Scan Skip", "Target Block Hit"],
        },
        "pipeline": {
            "title": "Fault-Tolerant Pipeline Architecture",
            "sub": "Checkpoint gates protect state & enable fast rollback",
            "shapes": ["Validation Gate", "Checkpoint Lock", "Safe Recovery"],
        },
        "sql": {
            "title": "SQL Execution & Key Matching",
            "sub": "Filter early & compute grouped window frames cleanly",
            "shapes": ["Row Filter Path", "Key Hash Match", "Ranked Output"],
        },
        "lakehouse": {
            "title": "Layered Lakehouse Data Flow",
            "sub": "Streams raw events cleanly into governed gold tables",
            "shapes": ["Bronze Raw", "Silver Clean", "Gold ACID Serve"],
        },
        "code": {
            "title": "Core System Architecture",
            "sub": "Decoupled execution & fault isolation under load",
            "shapes": ["Fast Execution", "Memory Guard", "Scale Ready"],
        },
    }[arch]

    hv_title = _esc(str(hv.get("title") or defaults["title"])[:46])
    hv_sub = _esc(str(hv.get("subtitle") or defaults["sub"])[:84])
    raw_shapes = [str(x).strip() for x in (hv.get("shapes") or defaults["shapes"]) if str(x).strip()][:3]
    while len(raw_shapes) < 3:
        raw_shapes.append(defaults["shapes"][len(raw_shapes)])

    # Animated geometric coordinates driven smoothly by phase [0.0 .. 1.0]
    sweep_x = int(76 + 650 * (0.5 - 0.5 * math.cos(ph * math.pi)))
    orb_x = int(156 + 548 * ph)
    pulse_r = round(10 + 10 * abs(math.sin(ph * math.pi * 2)), 1)
    bob_y = round(6 * math.sin(ph * math.pi * 2), 1)
    flow_t1 = (ph * 1.2) % 1.0
    flow_t2 = (ph * 1.2 + 0.35) % 1.0

    if arch == "pruning":
        svg = (
            '<svg viewBox="0 0 860 250" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;max-height:260px;font-family:\'Arial\',\'Roboto\',sans-serif;">'
            '<rect x="28" y="24" width="804" height="202" rx="18" fill="#10151E" stroke="#293E54" stroke-width="1.5"/>'
            '<rect x="64" y="64" width="144" height="122" rx="14" fill="#151B26" stroke="#2D384A" stroke-width="1.5"/>'
            '<text x="136" y="114" text-anchor="middle" fill="#8D9BB0" font-size="22" font-weight="400">PART 01</text>'
            '<text x="136" y="152" text-anchor="middle" fill="#6F7D91" font-size="19" font-weight="400">SKIPPED</text>'
            '<rect x="234" y="64" width="144" height="122" rx="14" fill="#151B26" stroke="#2D384A" stroke-width="1.5"/>'
            '<text x="306" y="114" text-anchor="middle" fill="#8D9BB0" font-size="22" font-weight="400">PART 02</text>'
            '<text x="306" y="152" text-anchor="middle" fill="#6F7D91" font-size="19" font-weight="400">SKIPPED</text>'
            '<rect x="404" y="64" width="144" height="122" rx="14" fill="#151B26" stroke="#2D384A" stroke-width="1.5"/>'
            '<text x="476" y="114" text-anchor="middle" fill="#8D9BB0" font-size="22" font-weight="400">PART 03</text>'
            '<text x="476" y="152" text-anchor="middle" fill="#6F7D91" font-size="19" font-weight="400">SKIPPED</text>'
            f'<rect x="588" y="{54 + bob_y}" width="212" height="140" rx="16" fill="#13241E" stroke="#3D856B" stroke-width="2"/>'
            f'<line x1="{sweep_x}" y1="36" x2="{sweep_x}" y2="214" stroke="#4D85A6" stroke-width="2" stroke-dasharray="6 5" opacity="0.72"/>'
            f'<circle cx="{sweep_x}" cy="125" r="{pulse_r}" fill="rgba(83,145,181,0.16)" stroke="#5F98BA" stroke-width="1.5"/>'
            f'<text x="694" y="{108 + bob_y}" text-anchor="middle" fill="#8AC4AD" font-size="25" font-weight="400">TARGET P10</text>'
            f'<text x="694" y="{148 + bob_y}" text-anchor="middle" fill="#D2D9E3" font-size="20" font-weight="400">ACTIVE HIT</text>'
            '</svg>'
        )
    elif arch == "pipeline":
        svg = (
            '<svg viewBox="0 0 860 250" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;max-height:260px;font-family:\'Arial\',\'Roboto\',sans-serif;">'
            '<rect x="28" y="24" width="804" height="202" rx="18" fill="#10151E" stroke="#293E54" stroke-width="1.5"/>'
            '<line x1="156" y1="126" x2="704" y2="126" stroke="#2C4259" stroke-width="4" stroke-dasharray="10 7"/>'
            '<circle cx="156" cy="126" r="46" fill="#17202E" stroke="#4D88AD" stroke-width="2"/>'
            '<text x="156" y="133" text-anchor="middle" fill="#B8CEE0" font-size="21" font-weight="400">SOURCE</text>'
            f'<polygon points="430,{64 + bob_y} 494,{126 + bob_y} 430,{188 + bob_y} 366,{126 + bob_y}" fill="#1E1B16" stroke="#8F783D" stroke-width="2"/>'
            f'<text x="430" y="{133 + bob_y}" text-anchor="middle" fill="#D2BC7E" font-size="21" font-weight="400">GATE</text>'
            '<rect x="634" y="76" width="142" height="100" rx="16" fill="#13231E" stroke="#3C7D66" stroke-width="2"/>'
            '<text x="705" y="133" text-anchor="middle" fill="#8AC4AD" font-size="21" font-weight="400">SAFE SLA</text>'
            f'<circle cx="{orb_x}" cy="126" r="{pulse_r}" fill="rgba(100,164,201,0.22)" stroke="#6FAACC" stroke-width="2"/>'
            f'<circle cx="{orb_x}" cy="126" r="7" fill="#9AC7E0"/>'
            '</svg>'
        )
    elif arch == "sql":
        dx = int(12 * math.sin(ph * math.pi * 2))
        svg = (
            '<svg viewBox="0 0 860 250" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;max-height:260px;font-family:\'Arial\',\'Roboto\',sans-serif;">'
            '<rect x="28" y="24" width="804" height="202" rx="18" fill="#10151E" stroke="#293E54" stroke-width="1.5"/>'
            f'<circle cx="{216 + dx}" cy="125" r="72" fill="rgba(53,93,122,0.26)" stroke="#4D88AD" stroke-width="2"/>'
            f'<text x="{192 + dx}" y="132" text-anchor="middle" fill="#B8CEE0" font-size="22" font-weight="400">TABLE A</text>'
            f'<circle cx="{328 - dx}" cy="125" r="72" fill="rgba(52,114,91,0.26)" stroke="#448A70" stroke-width="2"/>'
            f'<text x="{352 - dx}" y="132" text-anchor="middle" fill="#9CC8B7" font-size="22" font-weight="400">TABLE B</text>'
            '<line x1="420" y1="125" x2="532" y2="125" stroke="#4D88AD" stroke-width="2.5"/>'
            '<polygon points="532,116 548,125 532,134" fill="#6FAACC"/>'
            f'<circle cx="{430 + int(96 * flow_t1)}" cy="125" r="6" fill="#D2BC7E"/>'
            f'<rect x="562" y="{66 + bob_y}" width="228" height="118" rx="16" fill="#161D2A" stroke="#7D6C3B" stroke-width="2"/>'
            f'<text x="676" y="{115 + bob_y}" text-anchor="middle" fill="#D2BC7E" font-size="23" font-weight="400">RESULT SET</text>'
            f'<text x="676" y="{152 + bob_y}" text-anchor="middle" fill="#D2D9E3" font-size="20" font-weight="400">FAST KEY PLAN</text>'
            '</svg>'
        )
    elif arch == "lakehouse":
        p1x, p2x = int(170 + 180 * flow_t1), int(170 + 180 * flow_t2)
        svg = (
            '<svg viewBox="0 0 860 250" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;max-height:260px;font-family:\'Arial\',\'Roboto\',sans-serif;">'
            '<rect x="28" y="24" width="804" height="202" rx="18" fill="#10151E" stroke="#293E54" stroke-width="1.5"/>'
            '<rect x="66" y="70" width="128" height="110" rx="16" fill="#1A1614" stroke="#855E3D" stroke-width="1.8"/>'
            '<text x="130" y="132" text-anchor="middle" fill="#D4A47D" font-size="22" font-weight="400">EVENTS</text>'
            '<line x1="202" y1="108" x2="342" y2="108" stroke="#396D8C" stroke-width="2"/>'
            '<line x1="202" y1="142" x2="342" y2="142" stroke="#34725B" stroke-width="2"/>'
            f'<circle cx="{p1x}" cy="108" r="6" fill="#6FAACC"/>'
            f'<circle cx="{p2x}" cy="142" r="6" fill="#60B092"/>'
            f'<rect x="352" y="{54 + bob_y}" width="212" height="142" rx="18" fill="#151D29" stroke="#4D88AD" stroke-width="2"/>'
            f'<text x="458" y="{105 + bob_y}" text-anchor="middle" fill="#9AC7E0" font-size="23" font-weight="400">SILVER / ACID</text>'
            f'<text x="458" y="{146 + bob_y}" text-anchor="middle" fill="#D2D9E3" font-size="20" font-weight="400">COMPACTED</text>'
            '<line x1="572" y1="125" x2="626" y2="125" stroke="#448A70" stroke-width="2.5"/>'
            '<rect x="634" y="68" width="160" height="114" rx="16" fill="#13231E" stroke="#3D856B" stroke-width="2"/>'
            '<text x="714" y="120" text-anchor="middle" fill="#8AC4AD" font-size="23" font-weight="400">GOLD BI</text>'
            '<text x="714" y="152" text-anchor="middle" fill="#D2D9E3" font-size="19" font-weight="400">SUB-SECOND</text>'
            '</svg>'
        )
    else:
        ang = ph * math.pi * 2
        ox = round(430 + 132 * math.cos(ang), 1)
        oy = round(125 + 62 * math.sin(ang), 1)
        svg = (
            '<svg viewBox="0 0 860 250" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;max-height:260px;font-family:\'Arial\',\'Roboto\',sans-serif;">'
            '<rect x="28" y="24" width="804" height="202" rx="18" fill="#10151E" stroke="#293E54" stroke-width="1.5"/>'
            '<ellipse cx="430" cy="125" rx="136" ry="64" fill="none" stroke="#2D4A63" stroke-width="1.8" stroke-dasharray="7 6"/>'
            f'<circle cx="430" cy="125" r="{46 + pulse_r * 0.45:.1f}" fill="rgba(77,136,173,0.14)" stroke="#4D88AD" stroke-width="1.5"/>'
            '<polygon points="430,72 486,104 486,148 430,180 374,148 374,104" fill="#161E2B" stroke="#5391B5" stroke-width="2"/>'
            '<text x="430" y="132" text-anchor="middle" fill="#DCE2EC" font-size="21" font-weight="400">CORE</text>'
            '<rect x="64" y="84" width="136" height="82" rx="14" fill="#151B26" stroke="#396D8C" stroke-width="1.5"/>'
            '<text x="132" y="132" text-anchor="middle" fill="#9AC7E0" font-size="20" font-weight="400">INPUT</text>'
            '<rect x="660" y="84" width="136" height="82" rx="14" fill="#13231E" stroke="#3D856B" stroke-width="1.5"/>'
            '<text x="728" y="132" text-anchor="middle" fill="#8AC4AD" font-size="20" font-weight="400">OUTPUT</text>'
            f'<circle cx="{ox}" cy="{oy}" r="9" fill="#D2BC7E"/>'
            '</svg>'
        )

    pills = "".join(f'<span class="hv-pill">&#9670; {_esc(s[:24])}</span>' for s in raw_shapes)
    return (
        f'<div class="hook-stage">'
        f'<div class="hv-hdr"><span>TOPIC VISUAL HOOK</span><span>CONCEPT PREVIEW</span></div>'
        f'<div class="hv-title">{hv_title}</div>'
        f'<div class="hv-sub">{hv_sub}</div>'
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
.hook-stage{background:#131822;border:1px solid #2C4D66;border-radius:20px;padding:14px 18px;display:flex;flex-direction:column;gap:9px}
.hv-hdr{display:flex;justify-content:space-between;align-items:center;font-size:18px;font-weight:400;color:#9AA9BF;letter-spacing:.4px}
.hv-title{font-size:30px;font-weight:400;color:#DCE2EC;line-height:1.2}
.hv-sub{font-size:21px;font-weight:400;color:#9AA9BF;line-height:1.3}
.hv-svg{background:#0E131B;border:1px solid rgba(148,163,184,0.18);border-radius:14px;padding:6px}
.hv-shapes{display:flex;flex-wrap:wrap;gap:9px;padding-top:2px}
.hv-pill{background:#19202B;border:1px solid #355D7A;border-radius:999px;padding:6px 14px;font-size:19.5px;font-weight:400;color:#B8CEE0}
"""
