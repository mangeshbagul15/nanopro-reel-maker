"""
Bespoke Visual Widgets & Custom AI Vector SVG Renderer for Studio V41
======================================================================
Replaces the single repetitive 3-box layout with 9 topic-adaptive visual widgets:
  1. custom_svg       - AI-authored or domain-tailored crisp vector architecture diagram
  2. versus_matrix    - Side-by-side A vs B comparison table with winner callout
  3. code_diff        - Broken/Slow (Red) vs Optimized/Fixed (Green) code + speedup badge
  4. data_table       - Sample Input rows -> Query/Transform -> Output result preview
  5. metric_bars      - Quantitative Latency / Memory / Cost benchmark comparison bars
  6. incident_trace   - Production Alert / Error log -> Surgical Root-Cause & Guardrail
  7. code             - Syntax-highlighted SQL/Python/Spark/CLI code + output strip
  8. process_flow     - Pipeline Step 1 -> Step 2 -> Step 3 flow diagram + memory hooks
  9. theory / mcq     - Structured conceptual pillars or 4-option MCQ with countdown
"""

from __future__ import annotations

import html
import re
from typing import Any, Dict, List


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


def highlight_code_html(code_text: str) -> str:
    src = str(code_text or "").strip()
    if not src:
        return ""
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


def sanitize_custom_svg(svg_raw: str) -> str:
    """Safely validates & normalizes AI-generated inline SVG diagrams for 4K Playwright rendering."""
    raw = str(svg_raw or "").strip()
    if "<svg" not in raw.lower() or "</svg>" not in raw.lower():
        return ""
    m = re.search(r"<svg[\s\S]*?</svg>", raw, flags=re.IGNORECASE)
    if not m:
        return ""
    svg = m.group(0)
    # Strip any active scripts, foreign objects, external links, or inline event handlers
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<foreignObject[\s\S]*?</foreignObject>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"\son\w+\s*=\s*(['\"])[\s\S]*?\1", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"https?://[^\s'\"]+", "", svg, flags=re.IGNORECASE)
    if 'viewBox=' not in svg and 'viewbox=' not in svg.lower():
        svg = re.sub(r"<svg\b", '<svg viewBox="0 0 860 320"', svg, count=1, flags=re.IGNORECASE)
    svg = re.sub(r"<svg\b([^>]*)>", lambda mm: _normalize_svg_root(mm.group(1)), svg, count=1, flags=re.IGNORECASE)
    # Enforce minimum readable label sizing on AI-generated SVG text
    svg = re.sub(
        r'font-size\s*=\s*"(\d+(?:\.\d+)?)"',
        lambda fm: f'font-size="{max(15, int(float(fm.group(1))))}"',
        svg,
        flags=re.IGNORECASE,
    )
    if len(svg) < 120:
        return ""
    return svg


def _normalize_svg_root(attrs: str) -> str:
    cleaned = re.sub(r'\b(width|height)\s*=\s*"[^"]*"', "", attrs, flags=re.IGNORECASE).strip()
    return f'<svg {cleaned} width="100%" height="auto" style="display:block;max-height:360px;">'


def build_domain_svg_fallback(topic: str, flow_steps: Optional[List[Dict[str, Any]]] = None) -> str:
    """Builds a crisp, topic-tailored vector architecture SVG when no custom SVG was returned."""
    low = f" {str(topic or '').lower()} "

    if any(k in low for k in ("snowflake", "micro-partition", "pruning", "warehouse", "clustering")):
        return (
            '<svg viewBox="0 0 860 300" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;font-family:\'Segoe UI\',Arial,sans-serif;">'
            '<rect width="860" height="300" rx="16" fill="#071426"/>'
            '<rect x="24" y="24" width="230" height="252" rx="14" fill="#0F2744" stroke="#38BDF8" stroke-width="2"/>'
            '<text x="139" y="58" text-anchor="middle" fill="#38BDF8" font-size="18" font-weight="700">SQL QUERY + METADATA</text>'
            '<rect x="44" y="84" width="190" height="58" rx="10" fill="#163A63"/>'
            '<text x="139" y="110" text-anchor="middle" fill="#F8FAFC" font-size="16" font-weight="600">WHERE date = Nov 25</text>'
            '<text x="139" y="132" text-anchor="middle" fill="#7DD3FC" font-size="14">Min/Max Header Check</text>'
            '<rect x="44" y="160" width="190" height="90" rx="10" fill="#064E3B" stroke="#10B981" stroke-width="1.5"/>'
            '<text x="139" y="196" text-anchor="middle" fill="#6EE7B7" font-size="17" font-weight="700">92% SKIPPED</text>'
            '<text x="139" y="222" text-anchor="middle" fill="#ECFDF5" font-size="15">Zero Cold Storage I/O</text>'
            '<path d="M262 150 L318 150" stroke="#FACC15" stroke-width="4" stroke-linecap="round"/>'
            '<polygon points="318,142 334,150 318,158" fill="#FACC15"/>'
            '<rect x="342" y="24" width="494" height="252" rx="14" fill="#0B1B30" stroke="#29B5E8" stroke-width="2"/>'
            '<text x="589" y="58" text-anchor="middle" fill="#29B5E8" font-size="18" font-weight="700">MICRO-PARTITION PRUNING (50-500MB)</text>'
            '<rect x="368" y="86" width="132" height="156" rx="12" fill="#1E293B" stroke="#475569" stroke-dasharray="6,4" stroke-width="2"/>'
            '<text x="434" y="148" text-anchor="middle" fill="#94A3B8" font-size="17" font-weight="700">Part P1</text>'
            '<text x="434" y="176" text-anchor="middle" fill="#64748B" font-size="14">Nov 01-10</text>'
            '<text x="434" y="204" text-anchor="middle" fill="#94A3B8" font-size="14">PRUNED X</text>'
            '<rect x="524" y="86" width="132" height="156" rx="12" fill="#1E293B" stroke="#475569" stroke-dasharray="6,4" stroke-width="2"/>'
            '<text x="590" y="148" text-anchor="middle" fill="#94A3B8" font-size="17" font-weight="700">Part P2</text>'
            '<text x="590" y="176" text-anchor="middle" fill="#64748B" font-size="14">Nov 11-20</text>'
            '<text x="590" y="204" text-anchor="middle" fill="#94A3B8" font-size="14">PRUNED X</text>'
            '<rect x="680" y="86" width="132" height="156" rx="12" fill="#064E3B" stroke="#22C55E" stroke-width="3"/>'
            '<text x="746" y="148" text-anchor="middle" fill="#4ADE80" font-size="18" font-weight="700">Part P3</text>'
            '<text x="746" y="176" text-anchor="middle" fill="#ECFDF5" font-size="15">Nov 21-30</text>'
            '<text x="746" y="206" text-anchor="middle" fill="#FACC15" font-size="15" font-weight="700">SCANNED OK</text>'
            '</svg>'
        )

    if any(k in low for k in ("aws", "s3", "glue", "athena", "redshift", "ec2", "lambda", "lake")):
        return (
            '<svg viewBox="0 0 860 300" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;font-family:\'Segoe UI\',Arial,sans-serif;">'
            '<rect width="860" height="300" rx="16" fill="#0E1420"/>'
            '<rect x="26" y="62" width="176" height="176" rx="14" fill="#1E293B" stroke="#F59E0B" stroke-width="2.5"/>'
            '<text x="114" y="114" text-anchor="middle" fill="#FBBF24" font-size="19" font-weight="700">S3 DATA LAKE</text>'
            '<text x="114" y="146" text-anchor="middle" fill="#E2E8F0" font-size="15">Parquet / Snappy</text>'
            '<text x="114" y="174" text-anchor="middle" fill="#94A3B8" font-size="14">Partitioned dt=...</text>'
            '<text x="114" y="206" text-anchor="middle" fill="#4ADE80" font-size="14" font-weight="700">$0.023 / GB</text>'
            '<path d="M210 150 L256 150" stroke="#FACC15" stroke-width="4"/><polygon points="256,142 272,150 256,158" fill="#FACC15"/>'
            '<rect x="280" y="62" width="176" height="176" rx="14" fill="#172554" stroke="#38BDF8" stroke-width="2.5"/>'
            '<text x="368" y="114" text-anchor="middle" fill="#38BDF8" font-size="19" font-weight="700">AWS GLUE</text>'
            '<text x="368" y="146" text-anchor="middle" fill="#E2E8F0" font-size="15">Crawler + Catalog</text>'
            '<text x="368" y="174" text-anchor="middle" fill="#94A3B8" font-size="14">Serverless PySpark</text>'
            '<text x="368" y="206" text-anchor="middle" fill="#7DD3FC" font-size="14" font-weight="700">Schema Registry</text>'
            '<path d="M464 150 L510 150" stroke="#FACC15" stroke-width="4"/><polygon points="510,142 526,150 510,158" fill="#FACC15"/>'
            '<rect x="534" y="62" width="300" height="176" rx="14" fill="#064E3B" stroke="#22C55E" stroke-width="2.5"/>'
            '<text x="684" y="114" text-anchor="middle" fill="#4ADE80" font-size="19" font-weight="700">ATHENA / REDSHIFT</text>'
            '<text x="684" y="146" text-anchor="middle" fill="#ECFDF5" font-size="15">Columnar Scan + Pushdown</text>'
            '<text x="684" y="176" text-anchor="middle" fill="#A7F3D0" font-size="14">90% Less Bytes Scanned</text>'
            '<text x="684" y="208" text-anchor="middle" fill="#FACC15" font-size="15" font-weight="700">BI &amp; SQL Analytics</text>'
            '</svg>'
        )

    if any(k in low for k in ("airflow", "dag", "orchestr", "scheduler", "sensor")):
        return (
            '<svg viewBox="0 0 860 300" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
            'style="display:block;font-family:\'Segoe UI\',Arial,sans-serif;">'
            '<rect width="860" height="300" rx="16" fill="#071824"/>'
            '<rect x="26" y="34" width="210" height="232" rx="14" fill="#0F293A" stroke="#06B6D4" stroke-width="2.5"/>'
            '<text x="131" y="76" text-anchor="middle" fill="#22D3EE" font-size="18" font-weight="700">SCHEDULER + DAG</text>'
            '<text x="131" y="118" text-anchor="middle" fill="#F8FAFC" font-size="15">1. Deferrable Sensor</text>'
            '<text x="131" y="154" text-anchor="middle" fill="#94A3B8" font-size="14">Zero Idle Worker Slot</text>'
            '<text x="131" y="200" text-anchor="middle" fill="#4ADE80" font-size="15" font-weight="700">Idempotent Run-ID</text>'
            '<text x="131" y="230" text-anchor="middle" fill="#CBD5E1" font-size="14">Retries + SLA Alert</text>'
            '<path d="M244 102 L322 86" stroke="#38BDF8" stroke-width="3.5"/><path d="M244 198 L322 214" stroke="#38BDF8" stroke-width="3.5"/>'
            '<rect x="330" y="38" width="220" height="92" rx="12" fill="#172554" stroke="#3B82F6" stroke-width="2"/>'
            '<text x="440" y="78" text-anchor="middle" fill="#93C5FD" font-size="17" font-weight="700">EXTRACT + VALIDATE</text>'
            '<text x="440" y="106" text-anchor="middle" fill="#E2E8F0" font-size="14">Schema &amp; Row DQ Gate</text>'
            '<rect x="330" y="168" width="220" height="92" rx="12" fill="#1E1B4B" stroke="#8B5CF6" stroke-width="2"/>'
            '<text x="440" y="208" text-anchor="middle" fill="#C4B5FD" font-size="17" font-weight="700">CHECKPOINT STATE</text>'
            '<text x="440" y="236" text-anchor="middle" fill="#E2E8F0" font-size="14">XCom Key / Metadata DB</text>'
            '<path d="M558 86 L626 144" stroke="#22C55E" stroke-width="3.5"/><path d="M558 214 L626 158" stroke="#22C55E" stroke-width="3.5"/>'
            '<rect x="634" y="88" width="200" height="124" rx="14" fill="#064E3B" stroke="#22C55E" stroke-width="2.5"/>'
            '<text x="734" y="138" text-anchor="middle" fill="#4ADE80" font-size="18" font-weight="700">ATOMIC LOAD</text>'
            '<text x="734" y="168" text-anchor="middle" fill="#ECFDF5" font-size="14">Safe Backfill &amp; Zero Dupes</text>'
            '</svg>'
        )

    # Generic clean 3-stage pipeline vector diagram populated from flow_steps if provided
    st = list(flow_steps or [])
    s0 = _esc((st[0] if len(st) > 0 else {}).get("title") or "1. Ingest & Validate")
    d0 = _esc((st[0] if len(st) > 0 else {}).get("desc") or "Schema & DQ Checks")
    s1 = _esc((st[1] if len(st) > 1 else {}).get("title") or "2. Transform / Partition")
    d1 = _esc((st[1] if len(st) > 1 else {}).get("desc") or "Idempotent Compute")
    s2 = _esc((st[2] if len(st) > 2 else {}).get("title") or "3. Atomic Serve")
    d2 = _esc((st[2] if len(st) > 2 else {}).get("desc") or "Zero Dupes & SLA Safe")
    return (
        '<svg viewBox="0 0 860 280" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
        'style="display:block;font-family:\'Segoe UI\',Arial,sans-serif;">'
        '<rect width="860" height="280" rx="16" fill="#091324"/>'
        '<rect x="24" y="54" width="236" height="172" rx="14" fill="#2A1215" stroke="#F43F5E" stroke-width="2.5"/>'
        f'<text x="142" y="114" text-anchor="middle" fill="#FB7185" font-size="18" font-weight="700">{s0[:24]}</text>'
        f'<text x="142" y="152" text-anchor="middle" fill="#F8FAFC" font-size="15">{d0[:28]}</text>'
        '<path d="M268 140 L306 140" stroke="#FACC15" stroke-width="4"/><polygon points="306,132 320,140 306,148" fill="#FACC15"/>'
        '<rect x="324" y="54" width="236" height="172" rx="14" fill="#172554" stroke="#38BDF8" stroke-width="2.5"/>'
        f'<text x="442" y="114" text-anchor="middle" fill="#38BDF8" font-size="18" font-weight="700">{s1[:24]}</text>'
        f'<text x="442" y="152" text-anchor="middle" fill="#F8FAFC" font-size="15">{d1[:28]}</text>'
        '<path d="M568 140 L606 140" stroke="#FACC15" stroke-width="4"/><polygon points="606,132 620,140 606,148" fill="#FACC15"/>'
        '<rect x="624" y="54" width="212" height="172" rx="14" fill="#064E3B" stroke="#22C55E" stroke-width="2.5"/>'
        f'<text x="730" y="114" text-anchor="middle" fill="#4ADE80" font-size="18" font-weight="700">{s2[:24]}</text>'
        f'<text x="730" y="152" text-anchor="middle" fill="#ECFDF5" font-size="15">{d2[:28]}</text>'
        '</svg>'
    )


def render_center_widget_html(card: Dict[str, Any], beat_idx: int, topic_hint: str = "") -> str:
    """
    Renders the active AI-chosen rich visual widget (`custom_svg`, `versus_matrix`, `code_diff`,
    `data_table`, `metric_bars`, `incident_trace`, `code`, `process_flow`, `theory`, `mcq`)
    cleanly without forcing every video into a single 3-box template.
    """
    ans_mode = str(card.get("answer_mode") or "theory").lower().strip()
    intro = _esc(card.get("answer_intro") or "")
    intro_html = f'<div class="msg">{intro}</div>' if intro else ""

    if ans_mode == "custom_svg":
        svg_clean = sanitize_custom_svg(card.get("custom_svg") or "")
        if not svg_clean:
            svg_clean = build_domain_svg_fallback(topic_hint or card.get("domain_label") or "", card.get("flow_steps"))
        svg_title = _esc(card.get("svg_title") or "LIVE ARCHITECTURE DIAGRAM")
        mem_kw = list(card.get("memory_keywords") or [])[:3]
        chips = (
            '<div class="chip-bar">' + "".join(f'<span class="mchip"><b>{_esc(m.get("key") or "")}:</b> {_esc(m.get("note") or "")}</span>' for m in mem_kw) + "</div>"
            if mem_kw and beat_idx <= 2
            else ""
        )
        return f'{intro_html}<div class="svg-stage"><div class="svg-hdr"><span>{svg_title}</span><span>VECTOR 4K</span></div><div class="svg-wrap">{svg_clean}</div></div>{chips}'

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
        bad_c = highlight_code_html(card.get("bad_code") or card.get("code_snippet") or "# Slow full scan\ndf.collect()")
        good_c = highlight_code_html(card.get("good_code") or "# Fast pruned stream\ndf.filter(dt).write()")
        sp_badge = _esc(card.get("speedup_badge") or "10x Faster")
        return (
            f'{intro_html}'
            f'<div class="diff-wrap">'
            f'<div class="diff-box bad"><div class="d-bar"><span>&#10007; BROKEN / SLOW</span><span>AVOID</span></div><pre class="cw-pre">{bad_c}</pre></div>'
            f'<div class="diff-box good"><div class="d-bar"><span>&#10003; PRODUCTION FIX</span><span class="sp-pill">{sp_badge}</span></div><pre class="cw-pre">{good_c}</pre></div>'
            f'</div>'
        )

    if ans_mode == "data_table":
        th_l = list(card.get("table_headers") or ["ID", "CUST", "AMT"])[:4]
        tr_l = list(card.get("table_rows") or [["101", "Asha", "5000"], ["102", "Ravi", "2000"]])[:4]
        ths = "".join(f"<th>{_esc(h)}</th>" for h in th_l)
        rows = "".join("<tr>" + "".join(f"<td>{_esc(v)}</td>" for v in list(r)[:4]) + "</tr>" for r in tr_l)
        q_code = highlight_code_html(card.get("code_snippet") or "SELECT * FROM txns WHERE amt > 3000;")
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
        tr_lines = list(card.get("trace_lines") or ["ERR 10:14 Executor OOM on skewed key=NULL", "FIX: Salt join keys + enable AQE skewJoin"])[:3]
        t_html = "".join(f'<div class="tr-ln">{_esc(ln)}</div>' for ln in tr_lines)
        fix_pts = list(card.get("theory_points") or [])[:2]
        f_html = "".join(f'<div class="pt"><b>{_esc(p.get("title") or "Fix")}:</b> {_esc(p.get("desc") or "")}</div>' for p in fix_pts)
        return f'{intro_html}<div class="inc-box"><div class="inc-hdr">&#9888; {a_title}</div><div class="inc-logs">{t_html}</div></div>{f_html}'

    if ans_mode == "code":
        c_fn = _esc(card.get("code_filename") or "solution.py")
        c_lg = _esc(card.get("code_lang") or "Code")
        c_html = highlight_code_html(card.get("code_snippet") or "")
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
    m_html = f'<div class="mem"><div class="mem-t">&#129504; BRAIN MEMORY MAPPING KEYWORDS</div><div class="mem-g">{m_cards}</div></div>' if mem_kw else ""
    return f'{intro_html}<div class="pts">{pt_html}</div>{m_html}'


WIDGET_CSS = """
.svg-stage{background:#071121;border:2px solid #1E3A5F;border-radius:14px;overflow:hidden}
.svg-hdr{background:#0F213B;padding:8px 15px;display:flex;justify-content:space-between;align-items:center;font-size:15.5px;font-weight:700;color:#7DD3FC;border-bottom:1px solid #1E3A5F}
.svg-wrap{padding:10px;display:flex;justify-content:center;align-items:center}
.chip-bar{display:flex;flex-wrap:wrap;gap:8px}
.mchip{background:#F0FDF4;border:1px solid #86EFAC;border-radius:9px;padding:7px 12px;font-size:17.5px;font-weight:500;color:#065F46}
.tbl-card{background:#FFF;border:1.5px solid #CBD5E1;border-radius:12px;overflow:hidden}
table.v-tbl{width:100%;border-collapse:collapse;font-size:19.5px}
table.v-tbl th{background:#EFF6FF;color:#1D4ED8;font-weight:700;text-align:left;padding:9px 12px;border-bottom:2px solid #BFDBFE}
table.v-tbl td{padding:8px 12px;color:#0F172A;font-weight:500;border-bottom:1px solid #E2E8F0;line-height:1.3}
table.v-tbl td.c-key{font-weight:700;color:#1E3A8A;background:#F8FAFC}
table.v-tbl tr:last-child td{border-bottom:none}
.win-note{background:#ECFDF5;border-left:4px solid #10B981;border-radius:8px;padding:9px 13px;font-size:20px;font-weight:500;color:#065F46}
.diff-wrap{display:flex;flex-direction:column;gap:9px}
.diff-box{border-radius:12px;overflow:hidden;border:2px solid #30363D;background:#0D1117}
.diff-box.bad{border-color:#EF4444}.diff-box.good{border-color:#22C55E}
.d-bar{padding:7px 14px;font-size:15.5px;font-weight:700;display:flex;justify-content:space-between;align-items:center}
.diff-box.bad .d-bar{background:#2A1215;color:#FCA5A5}.diff-box.good .d-bar{background:#063B27;color:#86EFAC}
.sp-pill{background:#22C55E;color:#052E16;padding:2px 10px;border-radius:999px;font-size:14.5px;font-weight:800}
.dt-grid{display:flex;flex-direction:column;gap:9px}
.out-bar{background:#052E16;color:#86EFAC;font-family:'Consolas',monospace;font-size:18px;font-weight:500;padding:8px 14px;border-top:1px solid #14532D}
.mbar-box{background:#0A1221;border:1.5px solid #334155;border-radius:12px;padding:13px 16px;display:flex;flex-direction:column;gap:11px}
.mbar-row{display:flex;flex-direction:column;gap:5px}
.mbar-top{display:flex;justify-content:space-between;font-size:19px;font-weight:500;color:#F8FAFC}
.mbar-top b{color:#FACC15;font-weight:700}
.mbar-tr{height:14px;background:#1E293B;border-radius:999px;overflow:hidden}
.mbar-fl{height:100%;border-radius:999px}.mbar-fl.warn{background:#F43F5E}.mbar-fl.ok{background:#22C55E}
.inc-box{background:#1F0D10;border:2px solid #F43F5E;border-radius:12px;overflow:hidden}
.inc-hdr{background:#991B1B;color:#FEE2E2;padding:8px 14px;font-size:16.5px;font-weight:700}
.inc-logs{padding:10px 14px;font-family:'Consolas',monospace;font-size:18px;color:#FECACA;display:flex;flex-direction:column;gap:5px}
"""
