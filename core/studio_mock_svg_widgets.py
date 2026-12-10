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


def _est_svg_text_units(s: str) -> float:
    """Estimates horizontal width in em-units with realistic uppercase/symbol metrics."""
    u = 0.0
    for ch in s:
        if ch in " ilI1.,:;'|![]()/\\":
            u += 0.36
        elif ch in "mwMW@%#&_=":
            u += 0.88
        elif ch.isupper() or ch in "+-<>~":
            u += 0.74
        elif ch.isdigit():
            u += 0.62
        else:
            u += 0.56
    return max(u, 0.5)


def _split_svg_label(text: str, max_lines: int = 2) -> List[str]:
    """Splits long identifiers on delimiter boundaries (_, =, -, /, space) into balanced lines."""
    t = " ".join(str(text or "").strip().split())
    if not t:
        return []
    if max_lines <= 1 or len(t) <= 12:
        return [t]
    mid = len(t) / 2.0
    best_i = -1
    best_score = 999.0
    for i, ch in enumerate(t):
        if i < 3 or i > len(t) - 3:
            continue
        if ch in " _=-/:+":
            dist = abs((i + 0.5) - mid)
            pen = 0.0 if ch == " " else 1.2
            if dist + pen < best_score:
                best_score = dist + pen
                best_i = i
    if best_i > 0:
        ch = t[best_i]
        if ch == " ":
            l1, l2 = t[:best_i].strip(), t[best_i + 1:].strip()
        else:
            l1, l2 = t[:best_i + 1].strip(), t[best_i + 1:].strip()
        if l1 and l2:
            return [l1, l2]
    cut = max(4, len(t) // 2)
    return [t[:cut], t[cut:]]


def _clamp_svg_line(line: str, fs: float, max_w: float) -> str:
    if _est_svg_text_units(line) * fs <= max_w:
        return line
    s = line
    while len(s) > 3 and _est_svg_text_units(s + "…") * fs > max_w:
        s = s[:-1]
    return (s + "…") if s != line else line


def _svg_fit_label(
    text: str,
    cx: float,
    y: float,
    max_w: float,
    max_fs: float,
    min_fs: float,
    fill: str,
    max_lines: int = 2,
) -> str:
    """Renders centered 1- or 2-line SVG <text> guaranteed to stay strictly inside max_w."""
    t = " ".join(str(text or "").strip().split())
    if not t:
        return ""
    u1 = _est_svg_text_units(t)
    fs_single = (max_w - 2.0) / u1
    # Single line only if generous (>= 88% of target font), otherwise prefer clean 2-line wrap
    if max_lines <= 1 or fs_single >= max(min_fs + 2.0, max_fs * 0.88):
        fs = math.floor(min(max_fs, max(min_fs, fs_single)) * 10.0) / 10.0
        safe = _esc(_clamp_svg_line(t, fs, max_w))
        return f'<text x="{cx}" y="{y:.1f}" text-anchor="middle" fill="{fill}" font-size="{fs}" font-weight="400">{safe}</text>'
    lines = _split_svg_label(t, max_lines=max_lines)
    if len(lines) == 1:
        fs = math.floor(min(max_fs, max(min_fs, fs_single)) * 10.0) / 10.0
        safe = _esc(_clamp_svg_line(lines[0], fs, max_w))
        return f'<text x="{cx}" y="{y:.1f}" text-anchor="middle" fill="{fill}" font-size="{fs}" font-weight="400">{safe}</text>'
    l1, l2 = lines[0], lines[1]
    max_u = max(_est_svg_text_units(l1), _est_svg_text_units(l2))
    fs = math.floor(min(max_fs * 0.90, max(min_fs, (max_w - 2.0) / max_u)) * 10.0) / 10.0
    s1 = _esc(_clamp_svg_line(l1, fs, max_w))
    s2 = _esc(_clamp_svg_line(l2, fs, max_w))
    dy1 = round(y - fs * 0.44, 1)
    dy2 = round(y + fs * 0.72, 1)
    return (
        f'<text x="{cx}" y="{dy1}" text-anchor="middle" fill="{fill}" font-size="{fs}" font-weight="400">{s1}</text>'
        f'<text x="{cx}" y="{dy2}" text-anchor="middle" fill="{fill}" font-size="{fs}" font-weight="400">{s2}</text>'
    )


def _build_3box_crystal_svg(nodes: List[Dict[str, str]]) -> str:
    """Renders 3 spacious matte charcoal SVG boxes with auto-fitted typography that never overflows."""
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
        safe_w = w_b - 26
        t_svg = _svg_fit_label(n.get("title") or "", cx, 54, safe_w, 24.0, 14.0, fg, max_lines=2)
        s1_svg = _svg_fit_label(n.get("sub1") or "", cx, 110, safe_w, 20.5, 13.0, "#D2D9E3", max_lines=2)
        s2_svg = _svg_fit_label(n.get("sub2") or "", cx, 162, safe_w, 19.0, 12.5, "#B2BECE", max_lines=2)
        return (
            f'<rect x="{x}" y="12" width="{w_b}" height="194" rx="20" fill="#151A24" stroke="{st}" stroke-width="2"/>'
            f'{t_svg}{s1_svg}{s2_svg}'
        )

    return (
        '<svg viewBox="0 0 860 218" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
        'style="display:block;max-height:295px;font-family:\'Arial\',\'Roboto\',\'Segoe UI\',sans-serif;">'
        + _box(8, 244, n0)
        + '<line x1="256" y1="109" x2="292" y2="109" stroke="#396D8C" stroke-width="2.5"/>'
        + '<polygon points="292,100 306,109 292,118" fill="#4D8BB0"/>'
        + '<circle cx="276" cy="109" r="9" fill="#1B2A38"/><circle cx="276" cy="109" r="4.5" fill="#5D9DC2"/>'
        + _box(308, 244, n1)
        + '<line x1="556" y1="109" x2="592" y2="109" stroke="#34725B" stroke-width="2.5"/>'
        + '<polygon points="592,100 606,109 592,118" fill="#4B9177"/>'
        + '<circle cx="576" cy="109" r="9" fill="#182C26"/><circle cx="576" cy="109" r="4.5" fill="#5BB090"/>'
        + _box(608, 244, n2)
        + '</svg>'
    )


def _highlight_intro_html(intro_raw: str, phase: float, beat_idx: int) -> str:
    """Highlights the active spoken concept inside `answer_intro` on Beat 1 without adding extra lines."""
    txt = str(intro_raw or "").strip()
    if not txt:
        return ""
    if beat_idx != 1:
        return _esc(txt)
    words = txt.split()
    stops = {"aur", "hai", "hain", "mein", "se", "ko", "ka", "ki", "ke", "toh", "the", "and", "for", "with", "that", "this", "from", "into"}
    cands = [
        i for i, w in enumerate(words)
        if (re.sub(r"[^A-Za-z0-9]", "", w).lower() not in stops) and len(re.sub(r"[^A-Za-z0-9]", "", w)) >= 4
    ]
    if not cands:
        return _esc(txt)
    pick_i = cands[min(len(cands) - 1, max(0, int(max(0.0, min(0.99, phase)) * len(cands))))]
    out_p = []
    for i, w in enumerate(words):
        if i == pick_i:
            out_p.append(f'<span class="k-hi">{_esc(w)}</span>')
        else:
            out_p.append(_esc(w))
    return " ".join(out_p)


def _get_domain_3nodes(topic: str, flow_steps: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, str]]:
    """Returns 3 crisp topic-matched stage definitions for Beat-1 Architecture & Dataflow cinema."""
    low = f" {str(topic or '').lower()} "

    if any(k in low for k in ("snowflake", "micro-partition", "pruning", "clustering")):
        return [
            {"title": "SQL FILTER", "sub1": "WHERE dt = Nov 25", "sub2": "Header Check", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "PRUNED 92%", "sub1": "Part P1..P9 Skipped", "sub2": "Zero Cold Scan", "stroke": "#FBBF24", "fg": "#FDE68A"},
            {"title": "PART P10 HIT", "sub1": "Nov 21-30 Only", "sub2": "Fast Sub-Second", "stroke": "#34D399", "fg": "#6EE7B7"},
        ]

    if any(k in low for k in ("aws", "s3", "glue", "athena", "redshift", "ec2", "lambda", "lake")):
        return [
            {"title": "S3 DATA LAKE", "sub1": "Parquet + Snappy", "sub2": "Partition dt=...", "stroke": "#FBBF24", "fg": "#FDE68A"},
            {"title": "AWS GLUE", "sub1": "Serverless Spark", "sub2": "Schema Registry", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "ATHENA SQL", "sub1": "Columnar Pushdown", "sub2": "90% Less Scan", "stroke": "#34D399", "fg": "#6EE7B7"},
        ]

    if any(k in low for k in ("airflow", "dag", "orchestr", "scheduler", "sensor")):
        return [
            {"title": "AIRFLOW DAG", "sub1": "Deferrable Sensor", "sub2": "Zero Worker Hold", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "DQ + STATE", "sub1": "Schema & Row Gate", "sub2": "Checkpoint Run-ID", "stroke": "#A78BFA", "fg": "#DDD6FE"},
            {"title": "ATOMIC LOAD", "sub1": "Safe Idempotent", "sub2": "Zero Dupes / SLA", "stroke": "#34D399", "fg": "#6EE7B7"},
        ]

    if any(k in low for k in ("agent", "rag", "llm", "vector", "hallucin")):
        return [
            {"title": "VECTOR RAG", "sub1": "Semantic Top-K", "sub2": "Embed Match", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "HOP GUARD", "sub1": "Budget & Schema", "sub2": "Grounded Check", "stroke": "#FBBF24", "fg": "#FDE68A"},
            {"title": "TOOL ACTION", "sub1": "Verified Output", "sub2": "Zero Loop SLA", "stroke": "#34D399", "fg": "#6EE7B7"},
        ]

    if any(k in low for k in ("ci/cd", "cicd", "deploy", "git", "banking", "pii", "security")):
        return [
            {"title": "GIT + SCAN", "sub1": "SQL Lint & PII", "sub2": "Unit Check Gate", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": "SHADOW UAT", "sub1": "Masked Prod Data", "sub2": "Great Expectations", "stroke": "#FBBF24", "fg": "#FDE68A"},
            {"title": "BLUE-GREEN", "sub1": "Instant Switch", "sub2": "Safe Rollback", "stroke": "#34D399", "fg": "#6EE7B7"},
        ]

    st = list(flow_steps or [])
    if len(st) >= 3:
        return [
            {"title": str(st[0].get("title") or "1. Ingest"), "sub1": str(st[0].get("desc") or "Validate Input"), "sub2": "Stage Ready", "stroke": "#FB7185", "fg": "#FECDD3"},
            {"title": str(st[1].get("title") or "2. Process"), "sub1": str(st[1].get("desc") or "Transform Safe"), "sub2": "Checkpoint", "stroke": "#38BDF8", "fg": "#7DD3FC"},
            {"title": str(st[2].get("title") or "3. Serve"), "sub1": str(st[2].get("desc") or "Atomic Output"), "sub2": "Zero Dupes", "stroke": "#34D399", "fg": "#6EE7B7"},
        ]

    return [
        {"title": "1. INGEST", "sub1": "Schema & DQ Gate", "sub2": "Reject Bad Rows", "stroke": "#FB7185", "fg": "#FECDD3"},
        {"title": "2. COMPUTE", "sub1": "Pruned Partition", "sub2": "Idempotent Run", "stroke": "#38BDF8", "fg": "#7DD3FC"},
        {"title": "3. SERVE SLA", "sub1": "Atomic Snapshot", "sub2": "Zero Duplicates", "stroke": "#34D399", "fg": "#6EE7B7"},
    ]


def build_domain_svg_fallback(topic: str, flow_steps: Optional[List[Dict[str, Any]]] = None) -> str:
    """Builds a spacious 3-box Crystal Glass SVG diagram that never clips or blurs at mobile width."""
    return _build_3box_crystal_svg(_get_domain_3nodes(topic, flow_steps))


def _build_live_cinema_svg(
    nodes: List[Dict[str, str]],
    phase: float = 0.65,
    mem_kw: Optional[List[Dict[str, str]]] = None,
) -> str:
    """
    Renders Beat-1 Live Packet & Node Cinema SVG:
    - Left Cylinder Vault -> Center Rotating-Halo Engine -> Right Hexagon Atomic Target
    - Traveling packets riding smooth quadratic Bezier pipes synced to `phase`
    - Active stage spotlight + dynamic callout banner inside zero-clipping viewBox
    """
    ph = max(0.0, min(1.0, float(phase)))
    act_stage = 0 if ph < 0.34 else (1 if ph < 0.67 else 2)
    dash_off = int(-ph * 96)
    bob_a = round(4.5 * math.sin(ph * math.pi * 2), 1)
    bob_b = round(4.0 * math.cos(ph * math.pi * 2), 1)
    rot_deg = round(ph * 180.0, 1)

    # Smooth quadratic Bezier packet positions: leg1 (204,118)->(268,68)->(332,118) & leg2 (528,118)->(588,168)->(648,118)
    p1 = (ph * 1.45) % 1.0
    p2 = (ph * 1.45 + 0.48) % 1.0
    q1x = (1 - p1) ** 2 * 204 + 2 * (1 - p1) * p1 * 268 + p1 ** 2 * 332
    q1y = (1 - p1) ** 2 * 118 + 2 * (1 - p1) * p1 * 68 + p1 ** 2 * 118
    q2x = (1 - p2) ** 2 * 528 + 2 * (1 - p2) * p2 * 588 + p2 ** 2 * 648
    q2y = (1 - p2) ** 2 * 118 + 2 * (1 - p2) * p2 * 168 + p2 ** 2 * 118

    n0 = nodes[0] if len(nodes) > 0 else {"title": "SOURCE", "sub1": "Ingest Stream", "sub2": "Validated"}
    n1 = nodes[1] if len(nodes) > 1 else {"title": "ENGINE", "sub1": "Transform + DQ", "sub2": "Checkpoint"}
    n2 = nodes[2] if len(nodes) > 2 else {"title": "ATOMIC SERVE", "sub1": "Zero Dupes", "sub2": "SLA Ready"}

    kw_list = list(mem_kw or [])
    if act_stage < len(kw_list) and kw_list[act_stage].get("key"):
        callout = f"LIVE STAGE {act_stage + 1} · {kw_list[act_stage].get('key')}: {kw_list[act_stage].get('note') or nodes[act_stage].get('sub1', '')}"
    else:
        callout = f"ACTIVE STAGE {act_stage + 1} · {nodes[act_stage].get('title', '')}: {nodes[act_stage].get('sub1', '')}"

    w0 = "3.0" if act_stage == 0 else "2.0"
    w1 = "3.0" if act_stage == 1 else "2.0"
    w2 = "3.0" if act_stage == 2 else "2.0"
    halo0 = '<ellipse cx="0" cy="-2" rx="96" ry="65" fill="none" stroke="rgba(92,168,224,0.34)" stroke-width="2" stroke-dasharray="7 5"/>' if act_stage == 0 else ""
    halo2 = '<circle cx="0" cy="0" r="99" fill="none" stroke="rgba(82,209,162,0.36)" stroke-width="2" stroke-dasharray="7 5"/>' if act_stage == 2 else ""

    n0_t = _svg_fit_label(n0.get("title"), 0, -10, 144, 17.5, 11.5, "#DCE8F5", max_lines=2)
    n0_s1 = _svg_fit_label(n0.get("sub1"), 0, 26, 144, 15.0, 11.0, "#9BC8E8", max_lines=2)
    n1_t = _svg_fit_label(n1.get("title"), 0, -30, 162, 17.0, 11.5, "#F2D78E", max_lines=2)
    n1_s1 = _svg_fit_label(n1.get("sub1"), 0, 4, 162, 14.5, 11.0, "#DCE8F5", max_lines=2)
    n1_s2 = _svg_fit_label(n1.get("sub2"), 0, 38, 156, 12.5, 10.5, "#9CB2C8", max_lines=1)
    n2_t = _svg_fit_label(n2.get("title"), 0, -28, 156, 17.0, 11.5, "#C4F0DF", max_lines=2)
    n2_s1 = _svg_fit_label(n2.get("sub1"), 0, 6, 164, 14.5, 11.0, "#F2D78E", max_lines=2)
    n2_s2 = _svg_fit_label(n2.get("sub2"), 0, 38, 130, 12.5, 10.5, "#9EDAC4", max_lines=1)
    callout_svg = _svg_fit_label(callout, 430, 249, 788, 17.5, 12.5, "#C4DCF0", max_lines=2)

    return (
        '<svg viewBox="0 0 860 286" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
        'style="display:block;max-height:295px;font-family:\'Arial\',\'Roboto\',\'Segoe UI\',sans-serif;">'
        '<defs><linearGradient id="cFlow" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#5D9EC4"/><stop offset="100%" stop-color="#52D1A2"/>'
        '</linearGradient></defs>'
        f'<path d="M 204 118 Q 268 68 332 118" fill="none" stroke="url(#cFlow)" stroke-width="3" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
        f'<path d="M 528 118 Q 588 168 648 118" fill="none" stroke="#52D1A2" stroke-width="3" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
        f'<circle cx="{q1x:.1f}" cy="{q1y:.1f}" r="7.5" fill="#78C2EC"/>'
        f'<circle cx="{q2x:.1f}" cy="{q2y:.1f}" r="7.5" fill="#6BE0B8"/>'
        # Stage 1: Cylinder Source (rx=86 wide, zero overflow)
        f'<g transform="translate(114,{118 + bob_a * 0.45:.1f})">'
        f'{halo0}'
        f'<ellipse cx="0" cy="-46" rx="86" ry="18" fill="#172A40" stroke="#5D9EC4" stroke-width="{w0}"/>'
        f'<path d="M-86 -46 V42 A86 18 0 0 0 86 42 V-46" fill="rgba(36,88,136,0.28)" stroke="#5D9EC4" stroke-width="{w0}"/>'
        f'{n0_t}{n0_s1}'
        '</g>'
        # Stage 2: Rotating Halo Capsule Engine (188x108, zero overflow or vertical crowding)
        f'<g transform="translate(430,118)">'
        f'<circle cx="0" cy="0" r="84" fill="none" stroke="rgba(222,192,120,{0.45 if act_stage == 1 else 0.22})" stroke-width="2" stroke-dasharray="9 6" transform="rotate({rot_deg:.1f})"/>'
        f'<rect x="-94" y="-54" width="188" height="108" rx="22" fill="#141F2E" stroke="#DEC078" stroke-width="{w1}"/>'
        f'{n1_t}{n1_s1}{n1_s2}'
        '</g>'
        # Stage 3: Hexagon Serve Target (196x136, zero overflow or vertical crowding)
        f'<g transform="translate(744,{118 + bob_b * 0.45:.1f})">'
        f'{halo2}'
        f'<polygon points="0,-68 98,-32 98,32 0,68 -98,32 -98,-32" fill="rgba(24,104,76,0.30)" stroke="#52D1A2" stroke-width="{w2}"/>'
        f'{n2_t}{n2_s1}{n2_s2}'
        '</g>'
        # Dynamic Kinetic Callout Pill at bottom of SVG
        '<rect x="20" y="220" width="820" height="52" rx="13" fill="rgba(255,255,255,0.04)" stroke="rgba(148,163,184,0.22)"/>'
        f'{callout_svg}'
        '</svg>'
    )


def _build_theory_mini_radar_svg(phase: float, mem_kw: List[Dict[str, str]]) -> str:
    """Compact live SVG radar synced to Beat-1 theory narration."""
    ph = max(0.0, min(1.0, float(phase)))
    hit_idx = min(3, max(0, int(ph * 4)))
    beam_x = 46 + hit_idx * 74
    blocks = []
    for bi in range(4):
        bx = 16 + bi * 74
        is_hit = (bi == hit_idx)
        fill = "rgba(42,154,114,0.30)" if is_hit else ("rgba(32,96,154,0.20)" if bi < hit_idx else "#171F2C")
        strk = "#58D1A4" if is_hit else ("#4D88AD" if bi < hit_idx else "#3E4F66")
        dash = "" if bi <= hit_idx else ' stroke-dasharray="4 3"'
        tc = "#E6FAF2" if is_hit else "#7F93AC"
        lbl = f"S{bi + 1}"
        sub = "HIT" if is_hit else ("DONE" if bi < hit_idx else "SKIP")
        blocks.append(
            f'<rect x="{bx}" y="44" width="60" height="58" rx="11" fill="{fill}" stroke="{strk}" stroke-width="{"2.2" if is_hit else "1.4"}"{dash}/>'
            f'<text x="{bx + 30}" y="69" text-anchor="middle" fill="{tc}" font-size="14">{lbl}</text>'
            f'<text x="{bx + 30}" y="89" text-anchor="middle" fill="{"#F2D78E" if is_hit else tc}" font-size="13">{sub}</text>'
        )
    kw_i = min(len(mem_kw) - 1, int(ph * len(mem_kw))) if mem_kw else -1
    stat_title_raw = str(mem_kw[kw_i].get("key") or "OPTIMIZED").upper() if kw_i >= 0 else "METADATA FIRST"
    stat_sub_raw = str(mem_kw[kw_i].get("note") or "Active stage synced") if kw_i >= 0 else "Synced To Voice Progress"
    stat_title_svg = _svg_fit_label(stat_title_raw, 160, 154, 264, 20.5, 12.0, "#94DFC2", max_lines=1)
    stat_sub_svg = _svg_fit_label(stat_sub_raw, 160, 182, 268, 14.0, 11.0, "#BDD0E2", max_lines=1)
    return (
        '<svg viewBox="0 0 320 218" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg" '
        'style="display:block;font-family:\'Arial\',\'Roboto\',\'Segoe UI\',sans-serif;">'
        '<text x="160" y="21" text-anchor="middle" fill="#8BC4E6" font-size="14">LIVE SIGNAL RADAR</text>'
        f'<line x1="36" y1="33" x2="{beam_x}" y2="33" stroke="#F2C864" stroke-width="2.4" stroke-dasharray="6 4"/>'
        f'<circle cx="{beam_x}" cy="33" r="4.5" fill="#F2C864"/>'
        + "".join(blocks)
        + '<rect x="16" y="122" width="288" height="78" rx="13" fill="rgba(26,96,74,0.22)" stroke="#3C826A" stroke-width="1.5"/>'
        f'{stat_title_svg}{stat_sub_svg}'
        '</svg>'
    )


def render_center_widget_html(card: Dict[str, Any], beat_idx: int, topic_hint: str = "", phase: float = 0.65) -> str:
    """Renders Beat-1 topic-adaptive Crystal Glass widgets with Beat-1 Motion Graphics for Theory/Flow/Cinema."""
    ans_mode = str(card.get("answer_mode") or "theory").lower().strip()
    ph = max(0.0, min(1.0, float(phase)))
    intro_html_raw = _highlight_intro_html(card.get("answer_intro") or "", ph, beat_idx)
    intro_html = f'<div class="msg">{intro_html_raw}</div>' if intro_html_raw else ""

    if ans_mode == "custom_svg":
        svg_nodes = card.get("svg_nodes")
        if isinstance(svg_nodes, list) and len(svg_nodes) >= 3:
            nodes_3 = [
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
            ]
        else:
            nodes_3 = _get_domain_3nodes(topic_hint or card.get("domain_label") or "", card.get("flow_steps"))
        mem_kw = list(card.get("memory_keywords") or [])[:3]
        if beat_idx == 1:
            svg_clean = _build_live_cinema_svg(nodes_3, phase=ph, mem_kw=mem_kw)
        else:
            svg_clean = sanitize_custom_svg(card.get("custom_svg") or "") if not (isinstance(svg_nodes, list) and len(svg_nodes) >= 3) else ""
            if not svg_clean:
                svg_clean = _build_3box_crystal_svg(nodes_3)
        svg_title = _esc(card.get("svg_title") or "LIVE CRYSTAL BLUEPRINT")
        chips = (
            '<div class="chip-bar">' + "".join(f'<span class="mchip"><b>{_esc(m.get("key") or "")}:</b> {_esc(m.get("note") or "")}</span>' for m in mem_kw) + "</div>"
            if mem_kw and beat_idx <= 2
            else ""
        )
        live_tag = "&#9679; LIVE PACKETS" if beat_idx == 1 else "&#9679; FLOW"
        return f'{intro_html}<div class="svg-stage"><div class="svg-hdr"><span>{svg_title}</span><span>{live_tag}</span></div><div class="svg-wrap">{svg_clean}</div></div>{chips}'

    if ans_mode == "versus_matrix":
        vh = list(card.get("versus_headers") or ["Criteria", "Option A", "Option B"])[:3]
        vr = list(card.get("versus_rows") or [["Latency", "Fast OLTP", "Analytical Scan"], ["Use Case", "Daily Ops", "BI / ML"]])[:4]
        win = _esc(card.get("versus_winner") or "Combine reliability with optimal cost.")
        if beat_idx == 1 and vr:
            win_unlocked = ph >= 0.78
            act_r = len(vr) if win_unlocked else min(len(vr) - 1, max(0, int((ph / 0.78) * len(vr))))
            hdr_cells = "".join(f"<span>{_esc(h)}</span>" for h in vh)
            row_divs = []
            for ri, r in enumerate(vr):
                vals = list(r)[: len(vh)]
                while len(vals) < len(vh):
                    vals.append("")
                if ri < act_r:
                    r_cls, tag = "mrow done", '<span class="rtag chk">&#10003;</span>'
                elif ri == act_r:
                    r_cls, tag = "mrow act", '<span class="rtag">&#9654; LIVE</span>'
                else:
                    r_cls, tag = "mrow dim", ""
                c0 = f'<span class="mkey"><span>{_esc(vals[0])}</span>{tag}</span>'
                crest = "".join(f"<span>{_esc(v)}</span>" for v in vals[1:])
                row_divs.append(f'<div class="{r_cls}">{c0}{crest}</div>')
            win_block = (
                f'<div class="win-pop"><span><b>Winner Rule:</b> {win}</span><span class="win-b">&#127942; BEST PICK</span></div>'
                if win_unlocked
                else '<div class="win-pop wait"><span>&#9203; Winner Rule unlocking after row comparison...</span></div>'
            )
            return f'{intro_html}<div class="mtbl"><div class="mhdr">{hdr_cells}</div>{"".join(row_divs)}</div>{win_block}'
        ths = "".join(f"<th>{_esc(h)}</th>" for h in vh)
        rows = "".join(
            "<tr>" + "".join(f'<td class="c-key">{_esc(v)}</td>' if ci == 0 else f"<td>{_esc(v)}</td>" for ci, v in enumerate(list(r)[:3])) + "</tr>"
            for r in vr
        )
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
        q_code = highlight_code_html(card.get("code_snippet") or "SELECT * FROM txns WHERE amt > 3000;", max_lines=4)
        out_res = _esc(card.get("code_output") or "-> Output: 101 | Asha | 5000")
        if beat_idx == 1 and tr_l:
            cols_css = f"grid-template-columns:repeat({max(2, len(th_l))},minmax(0,1fr));"
            out_ready = ph >= 0.72
            act_r = len(tr_l) if out_ready else min(len(tr_l) - 1, max(0, int((ph / 0.72) * len(tr_l))))
            hdr_cells = "".join(f"<span>{_esc(h)}</span>" for h in th_l)
            row_divs = []
            for ri, r in enumerate(tr_l):
                vals = list(r)[: len(th_l)]
                while len(vals) < len(th_l):
                    vals.append("")
                if ri < act_r:
                    r_cls, tag = "mrow done", '<span class="rtag chk">&#10003;</span>'
                elif ri == act_r:
                    r_cls, tag = "mrow act", '<span class="rtag">&#9654; SCAN</span>'
                else:
                    r_cls, tag = "mrow dim", ""
                c0 = f'<span class="mkey"><span>{_esc(vals[0])}</span>{tag}</span>'
                crest = "".join(f"<span>{_esc(v)}</span>" for v in vals[1:])
                row_divs.append(f'<div class="{r_cls}" style="{cols_css}">{c0}{crest}</div>')
            out_block = (
                f'<div class="out-pop"><span>{out_res}</span><span class="win-b">&#10003; {len(tr_l)} ROWS</span></div>'
                if out_ready
                else '<div class="out-bar">&#9203; Evaluating rows &amp; filtering output...</div>'
            )
            return (
                f'{intro_html}'
                f'<div class="dt-grid">'
                f'<div class="mtbl"><div class="mhdr" style="{cols_css}">{hdr_cells}</div>{"".join(row_divs)}</div>'
                f'<div class="code-w"><pre class="cw-pre">{q_code}</pre>{out_block}</div>'
                f'</div>'
            )
        ths = "".join(f"<th>{_esc(h)}</th>" for h in th_l)
        rows = "".join("<tr>" + "".join(f"<td>{_esc(v)}</td>" for v in list(r)[:4]) + "</tr>" for r in tr_l)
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
        act_tr = min(len(tr_lines) - 1, int(ph * len(tr_lines))) if beat_idx == 1 else len(tr_lines) - 1
        t_html = "".join(
            f'<div class="tr-ln{" act" if (beat_idx == 1 and li == act_tr) else ""}">{_esc(ln)}</div>'
            for li, ln in enumerate(tr_lines)
        )
        fix_pts = list(card.get("theory_points") or [])[:2]
        act_pt = 0 if (beat_idx == 1 and ph < 0.50) else 1
        f_html = "".join(
            f'<div class="pt{" dim" if (beat_idx == 1 and pi > act_pt) else ""}"><b>{_esc(p.get("title") or "Fix")}:</b> {_esc(p.get("desc") or "")}</div>'
            for pi, p in enumerate(fix_pts)
        )
        return f'{intro_html}<div class="inc-box"><div class="inc-hdr">&#9888; {a_title}</div><div class="inc-logs">{t_html}</div></div>{f_html}'

    if ans_mode == "code":
        c_fn = _esc(card.get("code_filename") or "solution.py")
        c_lg = _esc(card.get("code_lang") or "Code")
        c_html = highlight_code_html(card.get("code_snippet") or "", max_lines=5)
        c_out = _esc(card.get("code_output") or "")
        out_html = f'<div class="out-bar">{c_out}</div>' if c_out else ""
        # SQL / Python Code stays static & crystal-clear (requested: motion only for theory/flow/cinema)
        plain_intro = _esc(card.get("answer_intro") or "")
        p_intro_html = f'<div class="msg">{plain_intro}</div>' if plain_intro else ""
        return f'{p_intro_html}<div class="code-w"><div class="cw-bar"><span>{c_fn}</span><span>{c_lg}</span></div><pre class="cw-pre">{c_html}</pre>{out_html}</div>'

    if ans_mode == "process_flow":
        steps = list(card.get("flow_steps") or [])[:3]
        if len(steps) < 2:
            steps = [
                {"title": "1. Validate", "desc": "Isolate & Gate Input", "state": "warn"},
                {"title": "2. Recover", "desc": "Atomic Run-ID Fix", "state": "info"},
                {"title": "3. Resume", "desc": "Commit Safe SLA", "state": "ok"},
            ]
        act_idx = (0 if ph < 0.34 else (1 if ph < 0.67 else 2)) if beat_idx == 1 else max(0, len(steps) - 1)
        f_nodes = []
        if beat_idx == 1 and len(steps) >= 2:
            for s_i, st_d in enumerate(steps):
                if s_i < act_idx:
                    s_cls, bdg = "st-card done", f"&#10003; STEP {s_i + 1}"
                elif s_i == act_idx:
                    s_cls, bdg = "st-card now", "&#9679; ACTIVE PULSE"
                else:
                    s_cls, bdg = "st-card", f"NEXT {s_i + 1}"
                f_nodes.append(
                    f'<div class="{s_cls}"><div class="st-badge">{bdg}</div>'
                    f'<div class="st-title">{_esc(st_d.get("title") or "")}</div>'
                    f'<div class="st-desc">{_esc(st_d.get("desc") or "")}</div></div>'
                )
                if s_i < len(steps) - 1:
                    a_cls = "st-arr on" if s_i < act_idx else "st-arr"
                    f_nodes.append(f'<div class="{a_cls}">&rarr;</div>')
            flow_inner = f'<div class="st-row">{"".join(f_nodes)}</div>'
        else:
            for s_i, st_d in enumerate(steps):
                stt = str(st_d.get("state") or "info").lower()
                s_cls = "fbox ok" if stt == "ok" else ("fbox warn" if stt == "warn" else "fbox")
                f_nodes.append(f'<div class="{s_cls}"><div class="ft">{_esc(st_d.get("title") or "")}</div><div class="fd">{_esc(st_d.get("desc") or "")}</div></div>')
                if s_i < len(steps) - 1:
                    f_nodes.append('<div class="farr">&rarr;</div>')
            flow_inner = f'<div class="flow"><div class="frow">{"".join(f_nodes)}</div></div>'
        mem_kw = list(card.get("memory_keywords") or [])[:3]
        m_html = ""
        if mem_kw and beat_idx <= 2:
            hi_m = min(len(mem_kw) - 1, int(ph * len(mem_kw))) if beat_idx == 1 else -1
            m_cards = "".join(
                f'<div class="mnode{" act" if mi == hi_m else ""}"><b>{_esc(m.get("key") or "")}</b>{_esc(m.get("note") or "")}</div>'
                for mi, m in enumerate(mem_kw)
            )
            m_html = f'<div class="mem"><div class="mem-t">&#129504; KEY MEMORY HOOKS</div><div class="mem-g">{m_cards}</div></div>'
        return f'{intro_html}{flow_inner}{m_html}'

    # Default: theory — Kinetic Stagger + Live Signal Radar SVG on Beat 1
    pts = list(card.get("theory_points") or [])[:2]
    mem_kw = list(card.get("memory_keywords") or [])[:3]
    if not pts:
        pts = (
            [{"title": str(m.get("key") or "Key Concept"), "desc": str(m.get("note") or "Production best practice")} for m in mem_kw[:2]]
            if mem_kw
            else [
                {"title": "Core Mechanism", "desc": "Eliminates unnecessary scan & bottlenecks cleanly."},
                {"title": "Production Safe", "desc": "Maintains atomic consistency under peak load."},
            ]
        )
    if beat_idx == 1:
        act_pt = 0 if ph < 0.48 else 1
        pt_divs = []
        for pi, p in enumerate(pts):
            if pi < act_pt:
                cls, tag = "pt", "&#10003; DONE"
            elif pi == act_pt:
                cls, tag = "pt act-pt", "&#9654; LIVE"
            else:
                cls, tag = "pt dim", "NEXT"
            pt_divs.append(
                f'<div class="{cls}"><div class="pt-top"><span>0{pi + 1} &bull; {_esc(p.get("title") or "Point")}</span><span>{tag}</span></div>'
                f'<div>{_esc(p.get("desc") or "")}</div></div>'
            )
        radar_svg = _build_theory_mini_radar_svg(ph, mem_kw)
        hi_m = min(len(mem_kw) - 1, int(ph * len(mem_kw))) if mem_kw else -1
        m_cards = "".join(
            f'<div class="mnode{" act" if mi == hi_m else ""}"><b>{_esc(m.get("key") or "")}</b>{_esc(m.get("note") or "")}</div>'
            for mi, m in enumerate(mem_kw)
        )
        m_html = f'<div class="mem"><div class="mem-t">&#129504; MEMORY KEYWORDS</div><div class="mem-g">{m_cards}</div></div>' if mem_kw else ""
        return f'{intro_html}<div class="k-grid"><div class="pts">{"".join(pt_divs)}</div><div class="k-viz">{radar_svg}</div></div>{m_html}'

    pt_html = "".join(f'<div class="pt"><b>{_esc(p.get("title") or "Point")}:</b> {_esc(p.get("desc") or "")}</div>' for p in pts)
    m_cards = "".join(f'<div class="mnode"><b>{_esc(m.get("key") or "")}</b>{_esc(m.get("note") or "")}</div>' for m in mem_kw)
    m_html = f'<div class="mem"><div class="mem-t">&#129504; MEMORY KEYWORDS</div><div class="mem-g">{m_cards}</div></div>' if mem_kw else ""
    return f'{intro_html}<div class="pts">{pt_html}</div>{m_html}'


def _detect_hook_candidates(hint: str) -> List[str]:
    """Returns ordered candidate Beat-0 visual archetypes matching the FULL scenario story."""
    low = f" {str(hint or '').lower()} "
    picks: List[str] = []
    if any(k in low for k in ("agent", "rag", "llm", "ai ", "hallucin", "vector", "embedding", "tool", "mcp")):
        picks.extend(["ai_agent_orbit", "ab_split_compare"])
    if any(k in low for k in ("security", "pii", "mask", "encrypt", "iam", "firewall", "auth", "token", "gdpr", "compliance")):
        picks.extend(["security_firewall", "cicd_bluegreen"])
    if any(k in low for k in ("packet", "network", "tcp", "dns", "latency", "drop", "retry", "dlq", "pagerduty", "alert", "monitor", "error handl", "eod", "bod", "sla")):
        picks.extend(["airflow_retry_dlq", "snowflake_timetravel"])
    if any(k in low for k in ("ci/cd", "cicd", "git", "deploy", "rollback", "canary", "blue-green", "code manage", "branch", "release")):
        picks.extend(["cicd_bluegreen", "airflow_retry_dlq"])
    if any(k in low for k in ("time travel", "zero-copy", "clone", "snapshot", "restore", "fail-safe")):
        picks.extend(["snowflake_timetravel", "snowflake_pruning"])
    if any(k in low for k in ("snowflake", "micro-partition", "prun", "cluster", "warehouse")):
        picks.extend(["snowflake_pruning", "snowflake_timetravel", "ab_split_compare"])
    if any(k in low for k in ("dormant", "left join", "null", "reconcil", "audit", "bank", "transaction", "account", "fraud")):
        picks.extend(["sql_audit_vault", "sql_window_rank", "sql_btree_index"])
    if any(k in low for k in ("window", "row_number", "rank", "dense_rank", "top ", "second-highest", "highest", "leaderboard", "salary", "partition by")):
        picks.extend(["sql_window_rank", "sql_audit_vault", "sql_btree_index"])
    if any(k in low for k in ("index", "btree", "b-tree", "subquery", "nested", "slow query", "explain", "sql")):
        picks.extend(["sql_btree_index", "sql_window_rank", "sql_audit_vault"])
    if any(k in low for k in ("aws", "s3", "glue", "athena", "lake", "spark", "kafka", "stream", "iceberg", "delta", "small file", "transfer", "ingest")):
        picks.extend(["aws_lakehouse_stream", "airflow_retry_dlq", "ab_split_compare"])
    if any(k in low for k in ("python", "generator", "yield", "memory", "oom", "gil", "async", "pandas", "ram")):
        picks.extend(["python_stream_ram", "ai_agent_orbit", "ab_split_compare"])
    if any(k in low for k in ("vs ", "versus", "compare", "difference", "monolith", "olap", "oltp", "lakehouse")):
        picks.extend(["ab_split_compare", "aws_lakehouse_stream"])
    if not picks:
        picks = ["aws_lakehouse_stream", "cicd_bluegreen", "ai_agent_orbit", "sql_btree_index", "python_stream_ram"]
    # Deduplicate preserving relevance order
    return list(dict.fromkeys(picks))


def _detect_hook_archetype(hint: str) -> str:
    return _detect_hook_candidates(hint)[0]


def render_opening_hook_visual_html(
    card: Dict[str, Any],
    phase: float = 0.62,
    anim_eased: float = 1.0,
    hook_exit: float = 0.0,
) -> str:
    """
    Renders a rich, scenario-aware Beat-0 Visual Hook across 12 distinct multi-object topologies
    with real Brand Logos, Alert/Issue callouts, non-clipping geometry, dynamic anti-repeat
    variation seeding, camera push-in zoom, and smooth exit morph into Beat 1.
    """
    ph = max(0.0, min(1.0, float(phase)))
    ae = max(0.0, min(1.0, float(anim_eased)))
    hx = max(0.0, min(1.0, float(hook_exit)))
    hv = card.get("hook_visual") if isinstance(card.get("hook_visual"), dict) else {}
    var_seed = int(card.get("_variation_seed") or 0)

    topic_ctx = " ".join([
        str(card.get("domain_label") or ""),
        str(card.get("q_text") or ""),
        str(hv.get("title") or ""),
        str(hv.get("subtitle") or ""),
    ])
    candidates = _detect_hook_candidates(topic_ctx)
    llm_arch = str(hv.get("archetype") or "").strip().lower()
    valid_archs = {
        "sql_audit_vault", "sql_window_rank", "sql_btree_index",
        "snowflake_pruning", "snowflake_timetravel", "airflow_retry_dlq",
        "cicd_bluegreen", "ai_agent_orbit", "aws_lakehouse_stream",
        "security_firewall", "python_stream_ram", "ab_split_compare",
    }
    alias_map = {
        "pruning": "snowflake_pruning",
        "pipeline": "airflow_retry_dlq",
        "sql": candidates[0] if candidates[0].startswith("sql_") else "sql_window_rank",
        "lakehouse": "aws_lakehouse_stream",
        "code": "python_stream_ram",
    }
    llm_arch = alias_map.get(llm_arch, llm_arch)
    # Honor card's explicit/anti-repeat chosen archetype if valid, else pick candidate with seed rotation
    arch = str(card.get("_resolved_hook_arch") or "").strip().lower()
    if arch not in valid_archs:
        if llm_arch in valid_archs:
            arch = llm_arch
        else:
            arch = candidates[var_seed % min(len(candidates), 2)] if len(candidates) > 1 else candidates[0]

    icon_cache = Path(ASSETS_DIR) / "icons_cache"

    @lru_cache(maxsize=64)
    def _icon_uri(fname: str) -> str:
        p = icon_cache / fname
        if p.exists():
            return "data:image/svg+xml;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
        return ""

    low_ctx = f" {topic_ctx.lower()} "
    brand_picks: List[Tuple[str, str]] = []
    for kw_list, fname, lbl in (
        (("agent", "rag", "llm", "openai", "gpt", "hallucin"), "simple-icons_openai.svg", "AI Agent"),
        (("brain", "neural", "semantic"), "fluent-emoji-flat_brain.svg", "Reasoning"),
        (("spark", "pyspark"), "logos_apache-spark.svg", "Apache Spark"),
        (("snowflake", "micro-partition", "time travel", "zero-copy", "warehouse"), "logos_snowflake-icon.svg", "Snowflake"),
        (("s3", "bucket"), "logos_aws-s3.svg", "Amazon S3"),
        (("lambda", "serverless"), "logos_aws-lambda.svg", "AWS Lambda"),
        (("aws", "glue", "athena", "redshift", "ec2"), "logos_aws.svg", "AWS Cloud"),
        (("airflow", "dag", "sensor", "orcastr", "orchestr"), "logos_airflow-icon.svg", "Airflow"),
        (("kafka", "stream", "event", "transfer"), "logos_kafka-icon.svg", "Kafka"),
        (("flink",), "simple-icons_apacheflink.svg", "Flink"),
        (("dbt",), "logos_dbt-icon.svg", "dbt"),
        (("sql", "postgres", "query", "join", "window", "rank", "having", "index", "salary", "bank", "dormant"), "logos_postgresql.svg", "SQL Engine"),
        (("python", "pandas", "yield", "generator", "async", "memory"), "logos_python.svg", "Python"),
        (("docker", "container"), "logos_docker-icon.svg", "Docker"),
        (("k8s", "kubernetes", "eks"), "logos_kubernetes.svg", "Kubernetes"),
        (("ci/cd", "cicd", "git", "deploy", "rollback", "code manage"), "logos_git-icon.svg", "Git CI/CD"),
        (("network", "packet", "tcp", "routing"), "lucide_network.svg", "Packet Mesh"),
        (("security", "pii", "mask", "firewall", "encrypt", "audit"), "lucide_shield-check.svg", "Security"),
        (("redis", "cache"), "logos_redis.svg", "Redis"),
    ):
        if any(k in low_ctx for k in kw_list):
            uri = _icon_uri(fname)
            if uri and all(b[1] != lbl for b in brand_picks):
                brand_picks.append((uri, lbl))
        if len(brand_picks) >= 2:
            break

    fallback_by_arch = {
        "sql_audit_vault": [("logos_postgresql.svg", "SQL Ledger"), ("lucide_shield-check.svg", "Audit Check")],
        "sql_window_rank": [("logos_postgresql.svg", "Window SQL"), ("lucide_table-2.svg", "Ranked Frame")],
        "sql_btree_index": [("logos_postgresql.svg", "SQL Planner"), ("lucide_database-zap.svg", "B-Tree Index")],
        "snowflake_pruning": [("logos_snowflake-icon.svg", "Snowflake"), ("lucide_database-zap.svg", "Partition Scan")],
        "snowflake_timetravel": [("logos_snowflake-icon.svg", "Time Travel"), ("lucide_shield-check.svg", "Zero-Copy")],
        "airflow_retry_dlq": [("logos_airflow-icon.svg", "Airflow"), ("lucide_network.svg", "Retry Mesh")],
        "cicd_bluegreen": [("logos_git-icon.svg", "Git CI/CD"), ("lucide_shield-check.svg", "Canary Gate")],
        "ai_agent_orbit": [("simple-icons_openai.svg", "AI Agent"), ("fluent-emoji-flat_brain.svg", "Guardrail")],
        "aws_lakehouse_stream": [("logos_aws-s3.svg", "Amazon S3"), ("logos_apache-spark.svg", "Spark Engine")],
        "security_firewall": [("lucide_shield-check.svg", "Zero-Trust"), ("lucide_lock.svg", "PII Guard")],
        "python_stream_ram": [("logos_python.svg", "Python"), ("fluent-emoji-flat_rocket.svg", "O(1) Stream")],
        "ab_split_compare": [("logos_snowflake-icon.svg", "Warehouse"), ("logos_aws-s3.svg", "Lakehouse")],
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
    shield_uri = _icon_uri("lucide_shield-check.svg")
    primary_uri = brand_picks[0][0] if brand_picks else alert_icon_uri
    primary_lbl = brand_picks[0][1] if brand_picks else "Core Stack"
    secondary_uri = brand_picks[1][0] if len(brand_picks) > 1 else rocket_uri
    secondary_lbl = brand_picks[1][1] if len(brand_picks) > 1 else "Scale Engine"

    defaults_map = {
        "sql_audit_vault": {"alert": "SILENT WRONG-DATE FILTER TRAP", "stat": "100% AUDIT", "title": "Ledger Null-Audit Detector", "sub": "Filters activity inside JOIN before flagging dormant rows", "shapes": ["Customer Vault", "ON Date Join", "Null Flagged"]},
        "sql_window_rank": {"alert": "SUBQUERY BLOAT & TIE BUG", "stat": "1-PASS O(N)", "title": "Window Rank Partition Flow", "sub": "Eliminates nested self-joins with sorted window frames", "shapes": ["Partition Bucket", "Dense Rank Ties", "Offset Filter"]},
        "sql_btree_index": {"alert": "FULL TABLE SCAN LATENCY", "stat": "15x FASTER", "title": "B-Tree Index Seek Engine", "sub": "Jumps directly to matching keys instead of scanning all pages", "shapes": ["Key Tree Root", "Leaf Pointer", "Sub-ms Hit"]},
        "snowflake_pruning": {"alert": "COST & COLD SCAN SPIKE", "stat": "-92% SCAN", "title": "Micro-Partition Pruning", "sub": "Metadata radar skips cold partitions & reads exact target", "shapes": ["Header Filter", "90% Cold Skip", "Target P10 Hit"]},
        "snowflake_timetravel": {"alert": "CORRUPT WRITE ROLLBACK", "stat": "ZERO-COPY", "title": "Time-Travel Snapshot Rewind", "sub": "Rewinds table pointer cleanly without cloning TBs of storage", "shapes": ["Bad Run Flag", "Offset Rewind", "Clean Pointer"]},
        "airflow_retry_dlq": {"alert": "PACKET DROP & RETRY STORM", "stat": "ACK + DLQ", "title": "Packet Mesh & Alert Recovery", "sub": "Backoff retries + Dead-Letter Queue + instant P1 routing", "shapes": ["Idempotent ACK", "Jitter Retry", "P1 Alert Gate"]},
        "cicd_bluegreen": {"alert": "BROKEN PROD DEPLOY RISK", "stat": "0 DOWNTIME", "title": "Blue-Green DQ Gate Switch", "sub": "Automated SQL lint + shadow UAT before swapping prod pointer", "shapes": ["Git PR Lint", "Shadow UAT", "Atomic Swap"]},
        "ai_agent_orbit": {"alert": "INFINITE TOOL LOOP RISK", "stat": "99% GROUNDED", "title": "Agent RAG & Guardrail Orbit", "sub": "Vector retrieval + hop budget + hallucination verification", "shapes": ["Vector Top-K", "Hop Cap", "Grounding Gate"]},
        "aws_lakehouse_stream": {"alert": "SMALL FILES & OOM SKEW", "stat": "14x FASTER", "title": "Multi-Tier Lakehouse Stream", "sub": "Compacts high-speed streams into governed ACID Gold tables", "shapes": ["Event Stream", "Spark Compact", "Gold ACID"]},
        "security_firewall": {"alert": "RAW PII LEAK EXPOSURE", "stat": "ZERO TRUST", "title": "Encrypted Masking Perimeter", "sub": "Tokenizes sensitive fields before analytics compute reads data", "shapes": ["TLS Inspect", "PII Tokenize", "Vault Serve"]},
        "python_stream_ram": {"alert": "10GB FILE OOM CRASH RISK", "stat": "O(1) RAM", "title": "Lazy Stream Yield Engine", "sub": "Processes huge datasets row-by-row with flat memory footprint", "shapes": ["Yield Stream", "Bounded RAM", "Single Pass"]},
        "ab_split_compare": {"alert": "WRONG ENGINE PICK COST", "stat": "TRADE-OFF", "title": "Dual Architecture Benchmark", "sub": "Balances storage cost vs ACID BI query SLA cleanly", "shapes": ["Lakehouse Tier", "ACID Latency", "Cost Matrix"]},
    }
    d_meta = defaults_map[arch]
    hv_title = _esc(str(hv.get("title") or d_meta["title"])[:44])
    hv_sub = _esc(str(hv.get("subtitle") or d_meta["sub"])[:80])
    hv_alert = _esc(str(hv.get("alert_text") or card.get("hook_badge") or d_meta["alert"])[:32].upper())
    hv_stat = _esc(str(hv.get("shock_stat") or d_meta["stat"])[:14].upper())
    raw_shapes = [str(x).strip() for x in (hv.get("shapes") or d_meta["shapes"]) if str(x).strip()][:3]
    while len(raw_shapes) < 3:
        raw_shapes.append(d_meta["shapes"][len(raw_shapes)])

    # Camera Push-In / Subtle Variation Motion + Smooth Beat-0 Exit Morph
    cam_dir = 1 if (var_seed % 2 == 0) else -1
    cam_zoom = round((0.95 + 0.06 * ph) if cam_dir > 0 else (1.03 - 0.05 * ph), 3)
    bob_a = round(7.0 * math.sin(ph * math.pi * 2), 1)
    bob_b = round(6.5 * math.cos(ph * math.pi * 2), 1)
    rot_deg = round(ph * 180.0 * cam_dir, 1)
    dash_off = int(-ph * 78)
    pulse_r = round(12 + 13 * abs(math.sin(ph * math.pi * 2)), 1)
    sweep_x = int(95 + 620 * (0.5 - 0.5 * math.cos(ph * math.pi)))
    pkt1 = (ph * 1.35) % 1.0
    pkt2 = (ph * 1.35 + 0.36) % 1.0
    pkt3 = (ph * 1.35 + 0.70) % 1.0

    # Adaptive Icon Badges inside SVG nodes (safe crisp light disk behind dark brand logos)
    def _svg_icon(uri: str, sz: int = 34, y_off: int = 0) -> str:
        if not uri:
            return ""
        r_bg = (sz // 2) + 5
        return (
            f'<circle cx="0" cy="{y_off}" r="{r_bg}" fill="rgba(232,238,247,0.92)"/>'
            f'<image href="{uri}" x="{-sz // 2}" y="{y_off - sz // 2}" width="{sz}" height="{sz}"/>'
        )

    alert_tri = (
        '<g transform="translate(0,0)">'
        '<polygon points="0,-16 15,12 -15,12" fill="rgba(224,96,112,0.24)" stroke="#D97282" stroke-width="2" stroke-linejoin="round"/>'
        '<line x1="0" y1="-7" x2="0" y2="3" stroke="#E8B2BA" stroke-width="2.4" stroke-linecap="round"/>'
        '<circle cx="0" cy="8" r="1.6" fill="#E8B2BA"/>'
        '</g>'
    )

    cam_start = f'<g transform="translate(430,136) scale({cam_zoom:.3f}) translate(-430,-136)">'
    cam_end = "</g>"

    # 12 Bespoke Non-Clipping SVG Topologies
    if arch == "sql_audit_vault":
        svg_inner = (
            f'<g transform="translate(136,{132 + bob_a * 0.5:.1f})">'
            '<ellipse cx="0" cy="-42" rx="68" ry="17" fill="#18314A" stroke="#5D9EC4" stroke-width="2"/>'
            '<path d="M-68 -42 V36 A68 17 0 0 0 68 36 V-42" fill="rgba(36,88,136,0.28)" stroke="#5D9EC4" stroke-width="2"/>'
            f'{_svg_icon(primary_uri, 34, -42)}'
            '<text x="0" y="10" text-anchor="middle" fill="#DCE8F5" font-size="17">LEDGER DB</text>'
            '<text x="0" y="72" text-anchor="middle" fill="#9BC8E8" font-size="15">CUSTOMERS</text>'
            '</g>'
            f'<path d="M 212 110 Q 320 48 416 106" fill="none" stroke="#4FA686" stroke-width="2.4" stroke-dasharray="9 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 212 154 Q 320 216 416 158" fill="none" stroke="#D46E80" stroke-width="2.4" stroke-dasharray="7 6" stroke-dashoffset="{dash_off}"/>'
            f'<circle cx="{int(212 + 204 * pkt1)}" cy="{int(108 - 28 * math.sin(pkt1 * math.pi))}" r="6.5" fill="#6FC4A2"/>'
            f'<polygon points="{int(212 + 204 * pkt2)},{int(156 + 28 * math.sin(pkt2 * math.pi)) - 7} {int(212 + 204 * pkt2) + 7},{int(156 + 28 * math.sin(pkt2 * math.pi))} {int(212 + 204 * pkt2)},{int(156 + 28 * math.sin(pkt2 * math.pi)) + 7} {int(212 + 204 * pkt2) - 7},{int(156 + 28 * math.sin(pkt2 * math.pi))}" fill="#E07C8E"/>'
            f'<g transform="translate(474,132)">'
            f'<circle cx="0" cy="0" r="{68 + pulse_r * 0.2:.1f}" fill="none" stroke="rgba(92,168,224,0.24)" stroke-width="1.5" stroke-dasharray="6 5"/>'
            '<rect x="-72" y="-38" width="144" height="76" rx="22" fill="#132236" stroke="#629EC9" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#DCE8F5" font-size="18">LEFT JOIN</text>'
            '<text x="0" y="20" text-anchor="middle" fill="#9BC8E8" font-size="15">IS NULL?</text>'
            '</g>'
            f'<path d="M 552 132 L 622 132" fill="none" stroke="#D46E80" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            f'<g transform="translate(718,{132 + bob_b * 0.5:.1f})">'
            '<polygon points="0,-60 88,-24 88,28 0,60 -88,28 -88,-24" fill="rgba(168,52,72,0.22)" stroke="#D46E80" stroke-width="2"/>'
            f'<g transform="translate(0,-24) scale(0.85)">{alert_tri}</g>'
            '<text x="0" y="14" text-anchor="middle" fill="#F2C4CC" font-size="18">DORMANT</text>'
            '<text x="0" y="36" text-anchor="middle" fill="#D8A0AA" font-size="14">30D · 0 TXN</text>'
            '</g>'
        )
    elif arch == "sql_window_rank":
        # Ascending Rank Stairs + Sliding Partition Cursor + Top-N Crown
        sy = round(10 * abs(math.sin(ph * math.pi * 2)), 1)
        svg_inner = (
            f'<g transform="translate(132,{132 + bob_a * 0.5:.1f})">'
            '<polygon points="-68,-44 68,-44 48,44 -48,44" fill="rgba(45,105,162,0.24)" stroke="#5D9EC4" stroke-width="2"/>'
            f'{_svg_icon(primary_uri, 32, -40)}'
            '<text x="0" y="10" text-anchor="middle" fill="#DCE8F5" font-size="16">PARTITION</text>'
            '<text x="0" y="30" text-anchor="middle" fill="#9BC8E8" font-size="14">ORDER BY</text>'
            '</g>'
            f'<path d="M 196 132 Q 268 78 336 132" fill="none" stroke="#5D9EC4" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            f'<circle cx="{int(196 + 140 * pkt1)}" cy="{int(132 - 26 * math.sin(pkt1 * math.pi))}" r="6.5" fill="#DEC078"/>'
            # 3 Crisp Ranked Step Cards (Wide Rounded Rectangles — Zero Clip)
            '<rect x="348" y="140" width="142" height="72" rx="14" fill="rgba(30,42,60,0.68)" stroke="#4D6E8F" stroke-width="1.6"/>'
            '<text x="419" y="172" text-anchor="middle" fill="#9EB8D4" font-size="16">#3 RANK</text>'
            '<text x="419" y="196" text-anchor="middle" fill="#B8CCE0" font-size="15">ROW SKIP</text>'
            f'<rect x="506" y="{94 - sy * 0.6:.1f}" width="154" height="118" rx="16" fill="rgba(26,112,84,0.30)" stroke="#52B08C" stroke-width="2.2"/>'
            f'<text x="583" y="{134 - sy * 0.6:.1f}" text-anchor="middle" fill="#9CD8C0" font-size="19">#2 TARGET</text>'
            f'<text x="583" y="{162 - sy * 0.6:.1f}" text-anchor="middle" fill="#DCE8F5" font-size="15">DENSE_RANK</text>'
            f'<text x="583" y="{188 - sy * 0.6:.1f}" text-anchor="middle" fill="#DEC078" font-size="14">NO GAPS</text>'
            '<rect x="676" y="54" width="142" height="158" rx="16" fill="rgba(148,104,28,0.22)" stroke="#C99A4E" stroke-width="1.8"/>'
            '<text x="747" y="102" text-anchor="middle" fill="#DEC288" font-size="18">#1 TOP</text>'
            '<text x="747" y="132" text-anchor="middle" fill="#D2D9E3" font-size="15">1-PASS</text>'
            '<text x="747" y="158" text-anchor="middle" fill="#8AC4AD" font-size="14">WINDOW</text>'
        )
    elif arch == "sql_btree_index":
        # Slow Full Scan Bar vs Cascading B-Tree Index Nodes
        svg_inner = (
            # Top-Left: Slow Nested Scan Trap
            '<rect x="54" y="42" width="290" height="68" rx="16" fill="rgba(168,54,74,0.22)" stroke="#C96476" stroke-width="1.8"/>'
            f'<g transform="translate(86,76) scale(0.8)">{alert_tri}</g>'
            '<text x="204" y="70" text-anchor="middle" fill="#F0C0C8" font-size="17">FULL TABLE SCAN</text>'
            '<text x="204" y="94" text-anchor="middle" fill="#D8A0AA" font-size="14">O(N^2) NESTED SLOW</text>'
            # Bottom-Left: Indexed Seek Capsule
            '<rect x="54" y="142" width="290" height="72" rx="16" fill="rgba(26,114,84,0.28)" stroke="#52B08C" stroke-width="2"/>'
            f'<g transform="translate(88,178)">{_svg_icon(primary_uri, 28, 0)}</g>'
            '<text x="208" y="172" text-anchor="middle" fill="#A6E0C8" font-size="18">INDEXED SEEK</text>'
            '<text x="208" y="196" text-anchor="middle" fill="#DCE8F5" font-size="14">O(LOG N) FAST HIT</text>'
            # Right: 3-Node B-Tree Pyramid
            '<line x1="590" y1="68" x2="495" y2="148" stroke="#5393BF" stroke-width="2"/>'
            '<line x1="590" y1="68" x2="685" y2="148" stroke="#52B08C" stroke-width="2.4"/>'
            f'<circle cx="{int(590 + 95 * pkt1)}" cy="{int(68 + 80 * pkt1)}" r="6.5" fill="#78D4B0"/>'
            '<rect x="526" y="40" width="128" height="48" rx="14" fill="#172436" stroke="#5D9EC4" stroke-width="1.8"/>'
            '<text x="590" y="70" text-anchor="middle" fill="#DCE8F5" font-size="17">ROOT KEY</text>'
            '<rect x="424" y="144" width="132" height="58" rx="14" fill="#151D2B" stroke="#4D6E8F" stroke-width="1.5"/>'
            '<text x="490" y="179" text-anchor="middle" fill="#9BB8D4" font-size="16">BRANCH A</text>'
            f'<rect x="614" y="{140 + bob_a * 0.4:.1f}" width="176" height="68" rx="16" fill="rgba(26,114,84,0.30)" stroke="#52B08C" stroke-width="2"/>'
            f'<text x="702" y="{170 + bob_a * 0.4:.1f}" text-anchor="middle" fill="#B6E6D2" font-size="18">FAST LEAF</text>'
            f'<text x="702" y="{194 + bob_a * 0.4:.1f}" text-anchor="middle" fill="#DEC078" font-size="14">SUB-MS PLAN</text>'
        )
    elif arch == "snowflake_pruning":
        wave_pts = " ".join(f"{60 + i * 24},{238 + round(8 * math.sin(i * 0.65 + ph * math.pi * 2), 1)}" for i in range(32))
        svg_inner = (
            f'<circle cx="672" cy="126" r="{52 + pulse_r}" fill="none" stroke="rgba(76,168,132,0.22)" stroke-width="1.5" stroke-dasharray="8 6"/>'
            f'<circle cx="672" cy="126" r="{78 + pulse_r * 0.5:.1f}" fill="none" stroke="rgba(92,168,224,0.18)" stroke-width="1.2"/>'
            f'<g transform="translate(132,{116 + bob_a * 0.7:.1f})">'
            '<polygon points="0,-54 52,-26 52,26 0,54 -52,26 -52,-26" fill="rgba(30,78,120,0.32)" stroke="#5393BF" stroke-width="2"/>'
            f'{_svg_icon(primary_uri, 34, 0)}'
            '<text x="0" y="76" text-anchor="middle" fill="#A6C8E0" font-size="15">QUERY IN</text>'
            '</g>'
            f'<path d="M 192 108 Q 345 48 530 108" fill="none" stroke="#4D88AD" stroke-width="2.2" stroke-dasharray="9 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 192 134 Q 345 194 530 134" fill="none" stroke="#3E856B" stroke-width="2.5" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
            f'<g transform="translate(362,{64 + bob_b * 0.4:.1f})">'
            '<rect x="-74" y="-24" width="148" height="48" rx="24" fill="rgba(168,68,84,0.22)" stroke="#B55B6C" stroke-width="1.6"/>'
            f'<g transform="translate(-46,0) scale(0.70)">{alert_tri}</g>'
            '<text x="16" y="6" text-anchor="middle" fill="#DCAAB3" font-size="16">90% SKIP</text>'
            '</g>'
            '<g transform="translate(362,174)">'
            '<ellipse cx="0" cy="-16" rx="64" ry="13" fill="#1C2432" stroke="#4D627D" stroke-width="1.4"/>'
            '<path d="M-64 -16 V16 A64 13 0 0 0 64 16 V-16" fill="rgba(30,40,56,0.72)" stroke="#4D627D" stroke-width="1.4"/>'
            '<text x="0" y="10" text-anchor="middle" fill="#98A8BD" font-size="15">COLD P1..P9</text>'
            '</g>'
            f'<g transform="translate(672,{118 + bob_b * 0.6:.1f})">'
            '<ellipse cx="0" cy="-34" rx="82" ry="20" fill="#17382D" stroke="#52A889" stroke-width="2"/>'
            '<path d="M-82 -34 V28 A82 20 0 0 0 82 28 V-34" fill="rgba(26,96,74,0.34)" stroke="#52A889" stroke-width="2"/>'
            f'{_svg_icon(secondary_uri, 28, -34)}'
            '<text x="0" y="14" text-anchor="middle" fill="#B6DEC9" font-size="19">HOT P10</text>'
            '</g>'
            f'<line x1="{sweep_x}" y1="24" x2="{sweep_x}" y2="210" stroke="rgba(111,170,204,0.40)" stroke-width="2" stroke-dasharray="5 5"/>'
            f'<circle cx="{int(192 + 338 * pkt1)}" cy="{int(134 + 28 * math.sin(pkt1 * math.pi))}" r="6.5" fill="#6EC2A0"/>'
            f'<polyline points="{wave_pts}" fill="none" stroke="rgba(105,168,208,0.40)" stroke-width="2"/>'
        )
    elif arch == "snowflake_timetravel":
        # Bad Run Fault vs Rewind Time-Travel Arc -> Clean Snapshot Capsule
        svg_inner = (
            '<path d="M 210 156 Q 430 42 650 144" fill="none" stroke="#9C7EE0" stroke-width="2.6" stroke-dasharray="9 6"/>'
            f'<circle cx="{int(650 - 440 * pkt1)}" cy="{int(146 - 58 * math.sin(pkt1 * math.pi))}" r="7.5" fill="#B8A4EA"/>'
            f'<g transform="translate(154,{150 + bob_a * 0.4:.1f})">'
            '<rect x="-78" y="-38" width="156" height="76" rx="20" fill="rgba(168,54,74,0.24)" stroke="#D46E80" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#F2C4CC" font-size="17">BAD RUN ID</text>'
            '<text x="0" y="20" text-anchor="middle" fill="#D8A0AA" font-size="14">CORRUPTED</text>'
            '</g>'
            f'<g transform="translate(430,{92 + bob_b * 0.4:.1f})">'
            f'<circle cx="0" cy="0" r="46" fill="rgba(98,64,172,0.24)" stroke="#9C7EE0" stroke-width="2" stroke-dasharray="8 5" transform="rotate({rot_deg})"/>'
            f'{_svg_icon(primary_uri, 32, 0)}'
            '<text x="0" y="66" text-anchor="middle" fill="#C4B4EC" font-size="15">OFFSET -15M REWIND</text>'
            '</g>'
            f'<g transform="translate(706,{150 - bob_a * 0.4:.1f})">'
            '<rect x="-86" y="-42" width="172" height="84" rx="22" fill="rgba(26,114,84,0.30)" stroke="#52B08C" stroke-width="2"/>'
            '<text x="0" y="-6" text-anchor="middle" fill="#B6E6D2" font-size="18">v418 CLEAN</text>'
            '<text x="0" y="20" text-anchor="middle" fill="#DEC078" font-size="14">ZERO-COPY RESTORE</text>'
            '</g>'
        )
    elif arch == "airflow_retry_dlq":
        orb_px = int(146 + 568 * pkt1)
        orb_py = int(134 - 44 * math.sin(pkt1 * math.pi))
        orb2_px = int(146 + 568 * pkt2)
        orb2_py = int(134 + 44 * math.sin(pkt2 * math.pi))
        svg_inner = (
            f'<circle cx="430" cy="134" r="{68 + pulse_r * 0.4:.1f}" fill="none" stroke="rgba(212,152,68,0.24)" stroke-width="1.5" stroke-dasharray="7 6"/>'
            f'<path d="M 146 134 Q 430 46 714 134" fill="none" stroke="#4D88AD" stroke-width="2.5" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 146 134 Q 430 222 714 134" fill="none" stroke="#3E856B" stroke-width="2.5" stroke-dasharray="10 6" stroke-dashoffset="{dash_off}"/>'
            f'<g transform="translate(146,{134 + bob_a * 0.6:.1f})">'
            '<circle cx="0" cy="0" r="52" fill="rgba(34,88,136,0.28)" stroke="#5393BF" stroke-width="2"/>'
            f'{_svg_icon(primary_uri, 34, 0)}'
            '<text x="0" y="72" text-anchor="middle" fill="#B8CEE0" font-size="15">STREAM IN</text>'
            '</g>'
            f'<g transform="translate(286,52)">{alert_tri}<rect x="-42" y="18" width="84" height="21" rx="7" fill="#141822" stroke="rgba(230,166,176,0.45)" stroke-width="1"/><text x="0" y="33" text-anchor="middle" fill="#E6A6B0" font-size="13">DROP/ERR</text></g>'
            f'<g transform="translate(430,{134 + bob_b * 0.5:.1f})">'
            f'<circle cx="0" cy="0" r="56" fill="rgba(168,112,38,0.16)" stroke="#B8873D" stroke-width="3.5" stroke-dasharray="10 8" transform="rotate({rot_deg})"/>'
            f'<rect x="-74" y="-32" width="148" height="64" rx="20" fill="#1B1815" stroke="#C99A4E" stroke-width="2"/>'
            f'{_svg_icon(secondary_uri, 28, -32)}'
            '<text x="0" y="8" text-anchor="middle" fill="#DEC48C" font-size="16">RETRY + DLQ</text>'
            '</g>'
            f'<g transform="translate(714,{134 - bob_a * 0.5:.1f})">'
            '<polygon points="0,-54 68,-26 62,28 0,58 -62,28 -68,-26" fill="rgba(26,96,74,0.32)" stroke="#4FA686" stroke-width="2"/>'
            f'{_svg_icon(shield_uri, 28, -16)}'
            '<text x="0" y="24" text-anchor="middle" fill="#A6D4C0" font-size="16">SAFE SLA</text>'
            '</g>'
            f'<circle cx="{orb_px}" cy="{orb_py}" r="6.5" fill="#8BC4E6"/>'
            f'<polygon points="{orb2_px},{orb2_py - 7} {orb2_px + 7},{orb2_py} {orb2_px},{orb2_py + 7} {orb2_px - 7},{orb2_py}" fill="#6FC4A2"/>'
        )
    elif arch == "cicd_bluegreen":
        svg_inner = (
            f'<line x1="170" y1="134" x2="360" y2="134" stroke="#5393BF" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 480 120 Q 560 72 640 82" fill="none" stroke="#4D6E8F" stroke-width="2"/>'
            f'<path d="M 480 144 Q 560 192 640 182" fill="none" stroke="#52B08C" stroke-width="2.8" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            f'<g transform="translate(126,{134 + bob_a * 0.5:.1f})">'
            '<circle cx="0" cy="0" r="48" fill="rgba(42,96,158,0.28)" stroke="#5D9EC4" stroke-width="2"/>'
            f'{_svg_icon(primary_uri, 34, 0)}'
            '<text x="0" y="70" text-anchor="middle" fill="#B8CEE0" font-size="15">GIT PR</text>'
            '</g>'
            f'<g transform="translate(415,134)">'
            '<rect x="-78" y="-40" width="156" height="80" rx="20" fill="#172030" stroke="#C99A4E" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#DEC48C" font-size="17">DQ + PII</text>'
            '<text x="0" y="20" text-anchor="middle" fill="#DCE8F5" font-size="15">UAT GATE</text>'
            '</g>'
            '<rect x="636" y="48" width="166" height="64" rx="16" fill="rgba(30,48,72,0.52)" stroke="#4D88AD" stroke-width="1.6"/>'
            '<text x="719" y="86" text-anchor="middle" fill="#9BC8E8" font-size="17">BLUE IDLE</text>'
            f'<rect x="636" y="{146 + bob_b * 0.4:.1f}" width="166" height="72" rx="16" fill="rgba(26,114,84,0.32)" stroke="#52B08C" stroke-width="2.2"/>'
            f'<text x="719" y="{178 + bob_b * 0.4:.1f}" text-anchor="middle" fill="#B6E6D2" font-size="18">GREEN LIVE</text>'
            f'<text x="719" y="{202 + bob_b * 0.4:.1f}" text-anchor="middle" fill="#DEC078" font-size="14">INSTANT SWAP</text>'
        )
    elif arch == "ai_agent_orbit":
        # Wide Orbital Capsules + Wide Core Hexagon (NO clipped borders!)
        svg_inner = (
            '<ellipse cx="430" cy="136" rx="280" ry="88" fill="none" stroke="rgba(158,128,232,0.28)" stroke-width="1.8" stroke-dasharray="8 6"/>'
            '<ellipse cx="430" cy="136" rx="192" ry="64" fill="none" stroke="rgba(214,158,68,0.26)" stroke-width="1.4" transform="rotate(-10 430 136)"/>'
            f'<circle cx="430" cy="136" r="{68 + pulse_r * 0.3:.1f}" fill="rgba(98,64,172,0.16)" stroke="#9C7EE0" stroke-width="1.8"/>'
            '<line x1="216" y1="126" x2="346" y2="136" stroke="#5CB2C7" stroke-width="2.2" stroke-dasharray="7 5"/>'
            '<line x1="514" y1="126" x2="612" y2="92" stroke="#DC7888" stroke-width="2.2" stroke-dasharray="7 5"/>'
            '<line x1="514" y1="148" x2="612" y2="188" stroke="#52B08C" stroke-width="2.2" stroke-dasharray="7 5"/>'
            f'<g transform="translate(430,{136 + bob_a * 0.3:.1f})">'
            '<polygon points="0,-58 84,-24 84,26 0,58 -84,26 -84,-24" fill="#18132B" stroke="#B69EEB" stroke-width="2"/>'
            f'{_svg_icon(brain_uri, 34, -12)}'
            '<text x="0" y="34" text-anchor="middle" fill="#E6E0F5" font-size="17">AGENT CORE</text>'
            '</g>'
            f'<g transform="translate(136,{122 + bob_b * 0.4:.1f})">'
            '<rect x="-78" y="-36" width="156" height="72" rx="20" fill="rgba(34,118,136,0.28)" stroke="#5CB2C7" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#B8E4EE" font-size="17">VECTOR RAG</text>'
            '<text x="0" y="20" text-anchor="middle" fill="#D8ECF0" font-size="14">TOP-K HITS</text>'
            '</g>'
            '<g transform="translate(702,84)">'
            '<rect x="-86" y="-34" width="172" height="68" rx="20" fill="rgba(176,56,78,0.24)" stroke="#DC7888" stroke-width="2"/>'
            '<text x="0" y="-3" text-anchor="middle" fill="#F2C4CC" font-size="16">GUARD RAIL</text>'
            '<text x="0" y="19" text-anchor="middle" fill="#E4A8B2" font-size="14">ZERO LOOP</text>'
            '</g>'
            '<g transform="translate(702,190)">'
            '<rect x="-86" y="-32" width="172" height="64" rx="20" fill="rgba(26,114,84,0.28)" stroke="#52B08C" stroke-width="2"/>'
            f'{_svg_icon(rocket_uri, 24, -12)}'
            '<text x="0" y="20" text-anchor="middle" fill="#C4E8D8" font-size="16">TOOL ACTION</text>'
            '</g>'
        )
    elif arch == "aws_lakehouse_stream":
        s1x, s1y = int(196 + 196 * pkt1), int(84 + 44 * pkt1)
        s2x, s2y = int(196 + 196 * pkt2), int(134)
        s3x, s3y = int(196 + 196 * pkt3), int(184 - 44 * pkt3)
        svg_inner = (
            f'<path d="M 192 82 Q 290 82 390 130" fill="none" stroke="#C78A58" stroke-width="2" stroke-dasharray="8 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 192 134 L 390 134" fill="none" stroke="#5393BF" stroke-width="2.5" stroke-dasharray="8 6" stroke-dashoffset="{dash_off}"/>'
            f'<path d="M 192 186 Q 290 186 390 138" fill="none" stroke="#4FA686" stroke-width="2" stroke-dasharray="8 6" stroke-dashoffset="{dash_off}"/>'
            f'<circle cx="{s1x}" cy="{s1y}" r="6.5" fill="#D49B6A"/>'
            f'<rect x="{s2x - 6}" y="{s2y - 6}" width="12" height="12" rx="3" fill="#77B6DB"/>'
            f'<polygon points="{s3x},{s3y - 7} {s3x + 7},{s3y} {s3x},{s3y + 7} {s3x - 7},{s3y}" fill="#6FC4A2"/>'
            f'<g transform="translate(126,{134 + bob_a * 0.5:.1f})">'
            '<ellipse cx="0" cy="-34" rx="62" ry="15" fill="#291E16" stroke="#BA8454" stroke-width="2"/>'
            '<path d="M-62 -34 V28 A62 15 0 0 0 62 28 V-34" fill="rgba(168,108,58,0.22)" stroke="#BA8454" stroke-width="2"/>'
            f'{_svg_icon(primary_uri, 30, -4)}'
            '<text x="0" y="64" text-anchor="middle" fill="#D4A67D" font-size="14">RAW LAKE</text>'
            '</g>'
            f'<g transform="translate(454,{134 + bob_b * 0.5:.1f})">'
            f'<circle cx="0" cy="0" r="{58 + pulse_r * 0.3:.1f}" fill="none" stroke="rgba(92,168,224,0.26)" stroke-width="1.5"/>'
            '<polygon points="0,-52 64,0 0,52 -64,0" fill="#152030" stroke="#5D9EC4" stroke-width="2"/>'
            f'{_svg_icon(secondary_uri, 34, 0)}'
            '</g>'
            f'<path d="M 522 134 L 614 134" fill="none" stroke="#4FA686" stroke-width="3" stroke-dasharray="9 5" stroke-dashoffset="{dash_off}"/>'
            '<polygon points="614,125 630,134 614,143" fill="#52A889"/>'
            f'<g transform="translate(722,{134 - bob_a * 0.4:.1f})">'
            '<polygon points="0,-56 86,-22 86,28 0,58 -86,28 -86,-22" fill="rgba(26,96,74,0.32)" stroke="#4FA686" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#9CD1BB" font-size="20">GOLD BI</text>'
            '<text x="0" y="22" text-anchor="middle" fill="#D2D9E3" font-size="15">ACID SERVE</text>'
            '</g>'
        )
    elif arch == "security_firewall":
        svg_inner = (
            f'<line x1="186" y1="134" x2="360" y2="134" stroke="#D46E80" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            f'<line x1="490" y1="134" x2="640" y2="134" stroke="#52B08C" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            '<g transform="translate(122,134)">'
            '<rect x="-66" y="-38" width="132" height="76" rx="18" fill="rgba(168,54,74,0.22)" stroke="#D46E80" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#F2C4CC" font-size="17">RAW PII</text>'
            '<text x="0" y="20" text-anchor="middle" fill="#D8A0AA" font-size="14">EXPOSED</text>'
            '</g>'
            f'<g transform="translate(425,{134 + bob_a * 0.4:.1f})">'
            f'<circle cx="0" cy="0" r="{58 + pulse_r * 0.4:.1f}" fill="none" stroke="rgba(92,168,224,0.25)" stroke-width="1.8" stroke-dasharray="7 5"/>'
            '<polygon points="0,-56 76,-22 76,26 0,58 -76,26 -76,-22" fill="#152030" stroke="#5D9EC4" stroke-width="2"/>'
            f'{_svg_icon(shield_uri, 30, -14)}'
            '<text x="0" y="28" text-anchor="middle" fill="#DCE8F5" font-size="16">MASK + TLS</text>'
            '</g>'
            f'<g transform="translate(722,{134 - bob_a * 0.4:.1f})">'
            '<rect x="-82" y="-40" width="164" height="80" rx="20" fill="rgba(26,114,84,0.30)" stroke="#52B08C" stroke-width="2"/>'
            '<text x="0" y="-4" text-anchor="middle" fill="#B6E6D2" font-size="18">SAFE VAULT</text>'
            '<text x="0" y="20" text-anchor="middle" fill="#D2D9E3" font-size="14">ZERO LEAK</text>'
            '</g>'
        )
    elif arch == "python_stream_ram":
        # Heavy Memory OOM Stack vs Spinning Yield Generator + Flat O(1) RAM Bar
        svg_inner = (
            '<rect x="64" y="48" width="236" height="168" rx="18" fill="rgba(168,54,74,0.20)" stroke="#C96476" stroke-width="1.8"/>'
            f'<g transform="translate(106,86) scale(0.85)">{alert_tri}</g>'
            '<text x="196" y="92" text-anchor="middle" fill="#F2C4CC" font-size="18">LIST LOAD</text>'
            '<rect x="92" y="122" width="180" height="24" rx="8" fill="#5E2934"/>'
            '<text x="182" y="176" text-anchor="middle" fill="#E4A8B2" font-size="16">10GB OOM CRASH!</text>'
            f'<line x1="316" y1="132" x2="404" y2="132" stroke="#5D9EC4" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            f'<g transform="translate(468,{132 + bob_a * 0.4:.1f})">'
            f'<circle cx="0" cy="0" r="56" fill="rgba(42,96,158,0.22)" stroke="#5D9EC4" stroke-width="4" stroke-dasharray="11 7" transform="rotate({rot_deg})"/>'
            f'{_svg_icon(primary_uri, 34, 0)}'
            '<text x="0" y="78" text-anchor="middle" fill="#B8CEE0" font-size="15">YIELD STREAM</text>'
            '</g>'
            f'<line x1="534" y1="132" x2="606" y2="132" stroke="#52B08C" stroke-width="2.5" stroke-dasharray="8 5" stroke-dashoffset="{dash_off}"/>'
            '<rect x="614" y="68" width="188" height="128" rx="20" fill="rgba(26,114,84,0.28)" stroke="#52B08C" stroke-width="2"/>'
            '<text x="708" y="112" text-anchor="middle" fill="#B6E6D2" font-size="20">O(1) RAM</text>'
            '<rect x="644" y="136" width="128" height="14" rx="7" fill="#183229"/>'
            f'<rect x="644" y="136" width="{int(28 + 30 * abs(math.sin(ph * math.pi * 2)))}" height="14" rx="7" fill="#52B08C"/>'
            '<text x="708" y="174" text-anchor="middle" fill="#DEC078" font-size="14">FLAT FOOTPRINT</text>'
        )
    else:
        # ab_split_compare: Dynamic Trade-off Balance between Stack A vs Stack B
        tilt = round(4.0 * math.sin(ph * math.pi * 2), 1)
        svg_inner = (
            f'<line x1="168" y1="{118 - tilt:.1f}" x2="692" y2="{118 + tilt:.1f}" stroke="#6FAACC" stroke-width="3"/>'
            '<polygon points="430,126 456,196 404,196" fill="rgba(92,168,224,0.24)" stroke="#5D9EC4" stroke-width="2"/>'
            f'<g transform="translate(152,{138 - tilt:.1f})">'
            '<rect x="-92" y="-44" width="184" height="88" rx="20" fill="rgba(32,96,158,0.28)" stroke="#5D9EC4" stroke-width="2"/>'
            f'{_svg_icon(primary_uri, 28, -14)}'
            '<text x="0" y="28" text-anchor="middle" fill="#DCE8F5" font-size="16">OPTION A · SLA</text>'
            '</g>'
            '<g transform="translate(430,82)">'
            '<rect x="-66" y="-24" width="132" height="44" rx="16" fill="#1A2232" stroke="#C99A4E" stroke-width="1.8"/>'
            '<text x="0" y="4" text-anchor="middle" fill="#DEC48C" font-size="16">TRADE-OFF</text>'
            '</g>'
            f'<g transform="translate(708,{138 + tilt:.1f})">'
            '<rect x="-92" y="-44" width="184" height="88" rx="20" fill="rgba(26,114,84,0.28)" stroke="#52B08C" stroke-width="2"/>'
            f'{_svg_icon(secondary_uri, 28, -14)}'
            '<text x="0" y="28" text-anchor="middle" fill="#B6E6D2" font-size="16">OPTION B · COST</text>'
            '</g>'
        )

    svg = (
        '<svg viewBox="0 0 860 256" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg" '
        'style="display:block;max-height:262px;font-family:\'Arial\',\'Roboto\',sans-serif;">'
        + cam_start
        + svg_inner
        + cam_end
        + '</svg>'
    )

    brand_badges = "".join(
        f'<span class="hv-brand">{(f"<img src={chr(39)}{u}{chr(39)}/>" if u else "")}<span>{_esc(lbl)}</span></span>'
        for u, lbl in [(primary_uri, primary_lbl), (secondary_uri, secondary_lbl)]
    )
    alert_img_html = f'<img src="{alert_icon_uri}"/>' if alert_icon_uri else "&#9888;"
    pills = "".join(f'<span class="hv-pill">&#9670; {_esc(s[:22])}</span>' for s in raw_shapes)
    exit_op = round(max(0.0, 1.0 - 0.82 * hx), 3)
    exit_y = round(18.0 * hx, 1)
    exit_sc = round(1.0 - 0.06 * hx, 3)
    hook_style = f' style="opacity:{exit_op};transform:translateY({exit_y}px) scale({exit_sc});"' if hx > 0.01 else ""
    return (
        f'<div class="hook-stage"{hook_style}>'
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
.svg-stage{background:#10141C;border:1px solid rgba(148,163,184,0.22);border-radius:16px;overflow:hidden;max-width:100%}
.svg-hdr{background:#181F2C;padding:9px 18px;display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:18.5px;font-weight:400;color:#9FB0C7;border-bottom:1px solid rgba(148,163,184,0.16);min-width:0}
.svg-hdr span{min-width:0;overflow-wrap:anywhere}
.svg-wrap{padding:8px;display:flex;justify-content:center;align-items:center;overflow:hidden}
.svg-wrap svg,.hv-svg svg,.k-viz svg{max-width:100%;display:block;overflow:hidden}
.chip-bar{display:flex;flex-wrap:wrap;gap:9px;max-width:100%}
.mchip{background:#13211D;border:1px solid #2A5B4B;border-radius:10px;padding:8px 14px;font-size:24px;font-weight:400;color:#D2D9E3;min-width:0;max-width:100%;overflow-wrap:anywhere;word-break:break-word}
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
.hv-alert{display:inline-flex;align-items:center;gap:8px;background:rgba(168,54,74,0.22);border:1px solid rgba(217,114,130,0.45);border-radius:999px;padding:5px 15px;font-size:19.5px;font-weight:400;color:#EAD0D5;letter-spacing:.2px}
.hv-alert img{width:21px;height:21px;display:block}
.hv-stat{background:rgba(36,118,88,0.24);border:1px solid rgba(82,168,137,0.45);border-radius:999px;padding:5px 15px;font-size:19.5px;font-weight:400;color:#BAE4D2}
.hv-title-row{display:flex;justify-content:space-between;align-items:center;gap:12px;min-width:0}
.hv-title{font-size:30px;font-weight:400;color:#DCE2EC;line-height:1.18;min-width:0;overflow-wrap:anywhere;word-break:break-word}
.hv-sub{font-size:20.5px;font-weight:400;color:#AABBD0;line-height:1.28;margin-top:3px;min-width:0;overflow-wrap:anywhere;word-break:break-word}
.hv-brands{display:flex;align-items:center;gap:8px;flex-shrink:0}
.hv-brand{display:inline-flex;align-items:center;gap:8px;background:rgba(255,255,255,0.06);border:1px solid rgba(148,163,184,0.30);border-radius:12px;padding:6px 13px;font-size:19.5px;font-weight:400;color:#D6E0EC}
.hv-brand img{width:26px;height:26px;object-fit:contain;display:block;background:rgba(226,232,240,0.88);border-radius:7px;padding:3px}
.hv-svg{background:linear-gradient(160deg,rgba(12,18,28,0.88),rgba(14,22,32,0.88));border:1px solid rgba(111,170,204,0.22);border-radius:16px;padding:4px;overflow:hidden}
.hv-shapes{display:flex;flex-wrap:wrap;gap:9px;padding-top:2px;max-width:100%}
.hv-pill{background:rgba(28,44,64,0.42);border:1px solid rgba(92,168,224,0.34);border-radius:999px;padding:6px 15px;font-size:20px;font-weight:400;color:#C8D9EA;max-width:100%;overflow-wrap:anywhere;word-break:break-word}
.conn-bridge{display:flex;align-items:center;gap:10px;padding:0 10px;height:28px;flex-shrink:0}
.conn-line{flex:1;height:2px;background:linear-gradient(90deg,rgba(92,168,224,0.42),rgba(82,168,137,0.68));border-radius:2px;position:relative;overflow:hidden}
.conn-tag{font-size:18.5px;letter-spacing:.3px;color:#98CFB8;padding:3px 12px;border-radius:999px;background:rgba(24,112,86,0.24);border:1px solid rgba(82,168,137,0.42)}
.k-hi{background:rgba(242,200,100,0.18);border-bottom:2.5px solid #F2C864;color:#F8E7B4;padding:1px 7px;border-radius:6px}
.k-grid{display:grid;grid-template-columns:1.14fr 0.86fr;gap:11px;align-items:stretch}
.k-viz{background:#0E141E;border:1px solid rgba(92,168,224,0.28);border-radius:14px;padding:8px;display:flex;align-items:center;justify-content:center}
.pt.act-pt{border-left:4px solid #52D1A2;background:#16222E}
.pt.dim{opacity:0.52;border-left-color:#35465C}
.pt-top{font-size:18.5px;color:#8ED6BA;margin-bottom:4px;display:flex;justify-content:space-between;gap:8px;text-transform:uppercase;letter-spacing:.3px}
.mnode.act{border-color:#DEC078;background:#19232E}
.tr-ln.act{color:#F2C864;background:rgba(242,200,100,0.08);border-radius:6px;padding:2px 6px}
.st-row{display:flex;align-items:stretch;gap:8px}
.st-card{flex:1;background:#121A26;border:1.5px solid #355D7A;border-radius:14px;padding:11px 10px;text-align:center;min-width:0;overflow-wrap:break-word}
.st-card.done{background:#12211C;border-color:#3C826A}
.st-card.now{background:linear-gradient(155deg,rgba(36,118,88,0.34),rgba(18,32,46,0.88));border:2px solid #58D1A4}
.st-badge{font-size:15.5px;padding:3px 10px;border-radius:999px;background:rgba(255,255,255,0.07);color:#9FD6C2;display:inline-block;margin-bottom:5px}
.st-title{font-size:23px;color:#E6EEF7;margin-bottom:4px;overflow-wrap:break-word}
.st-desc{font-size:19.5px;color:#B2C2D4;line-height:1.28;overflow-wrap:break-word}
.st-arr{display:flex;align-items:center;font-size:26px;color:#5D748E;flex-shrink:0}
.st-arr.on{color:#58D1A4}
.mtbl{display:flex;flex-direction:column;gap:8px}
.mhdr{display:grid;grid-template-columns:0.86fr 1.07fr 1.07fr;gap:10px;padding:8px 14px;font-size:18.5px;color:#8FC3DF;letter-spacing:.35px;text-transform:uppercase;background:#121A26;border-radius:11px;border:1px solid rgba(148,163,184,0.18)}
.mhdr span{min-width:0;overflow-wrap:break-word}
.mrow{display:grid;grid-template-columns:0.86fr 1.07fr 1.07fr;gap:10px;align-items:center;padding:11px 14px;border-radius:13px;background:#111722;border:1px solid rgba(148,163,184,0.16);font-size:23px;color:#B8C7D9;line-height:1.28}
.mrow span{min-width:0;overflow-wrap:break-word}
.mrow.dim{opacity:0.54}
.mrow.done{opacity:0.90;border-color:rgba(74,182,142,0.28);background:#121E1B}
.mrow.act{opacity:1;background:linear-gradient(95deg,rgba(32,96,154,0.28),rgba(24,112,86,0.28));border:1.5px solid #58D1A4;box-shadow:inset 4px 0 0 #58D1A4;color:#EDF6FA}
.mkey{color:#93C5FD;display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.mrow.act .mkey{color:#F2D78E}
.rtag{font-size:14.5px;padding:2px 8px;border-radius:999px;background:rgba(88,209,164,0.20);border:1px solid rgba(88,209,164,0.45);color:#A8F0D4;white-space:nowrap}
.rtag.chk{background:rgba(88,209,164,0.12);border-color:rgba(88,209,164,0.30);color:#79C4A8}
.win-pop{border-radius:14px;padding:12px 16px;display:flex;justify-content:space-between;align-items:center;gap:10px;background:linear-gradient(95deg,rgba(24,112,86,0.34),rgba(214,158,68,0.16));border:1.5px solid #58D1A4;font-size:23px;color:#E6FAF2;line-height:1.3;min-width:0;max-width:100%;overflow:hidden;overflow-wrap:anywhere;word-break:break-word}
.win-pop b{color:#8CE0C2;font-weight:400}
.win-pop.wait{background:rgba(20,28,38,0.65);border:1px dashed rgba(148,163,184,0.24);color:#7B8DA3;font-size:20.5px}
.win-b{font-size:16.5px;padding:4px 12px;border-radius:999px;background:rgba(242,200,100,0.20);border:1px solid rgba(242,200,100,0.45);color:#F7DF9C;flex-shrink:0;white-space:nowrap}
.out-pop{background:#12241E;border-top:1.5px solid #58D1A4;color:#C8F2E2;padding:9px 15px;font-family:'Consolas',monospace;font-size:22px;display:flex;justify-content:space-between;align-items:center;gap:10px;min-width:0;max-width:100%;overflow:hidden;overflow-wrap:anywhere;word-break:break-word}
"""
