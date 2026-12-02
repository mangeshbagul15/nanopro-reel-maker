"""
Studio V3 — Live IDE & SQL/Python Simulator Renderer.
Renders a high-contrast, mobile-first VS Code / DataGrip dark IDE canvas via Playwright Chromium:
  - Large, razor-sharp syntax-highlighted Python / SQL code + active line focus + +/- diff marks
  - Unobstructed Line-anchored Callout Card (zero overlap with code lines)
  - Smooth mouse cursor glide + bright dual-ring click ripple (Line Click -> Run Button Click)
  - Expanded Live Output Drawer (SQL Result Table OR Live Profiler / Traceback / Execution Status)
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, OUTPUT_DIR, VIDEO_FPS
from core.tone_engine import compute_synced_visual_progress, get_tone_profile

_ACCENT_HEX = {
    "cyan": "#38BDF8",
    "emerald": "#34D399",
    "amber": "#FBBF24",
    "rose": "#F43F5E",
    "purple": "#C084FC",
    "blue": "#60A5FA",
}

_PY_KEYWORDS = {
    "def", "class", "return", "import", "from", "as", "if", "elif", "else",
    "for", "while", "in", "not", "and", "or", "with", "try", "except",
    "finally", "async", "await", "yield", "lambda", "pass", "break",
    "continue", "raise", "True", "False", "None", "is", "assert",
}

_SQL_KEYWORDS = {
    "SELECT", "FROM", "WHERE", "JOIN", "INNER", "LEFT", "RIGHT", "FULL",
    "OUTER", "ON", "GROUP", "BY", "ORDER", "HAVING", "LIMIT", "INSERT",
    "INTO", "VALUES", "UPDATE", "SET", "DELETE", "CREATE", "TABLE",
    "INDEX", "CONCURRENTLY", "EXPLAIN", "ANALYZE", "OVER", "PARTITION",
    "DENSE_RANK", "ROW_NUMBER", "RANK", "AS", "AND", "OR", "NOT", "IN",
    "WITH", "DISTINCT", "COUNT", "SUM", "AVG", "MAX", "MIN", "CASE",
    "WHEN", "THEN", "ELSE", "END", "DESC", "ASC", "INTERVAL", "NOW",
}


def _highlight_code_line(line: str, lang: str = "python") -> str:
    """Produces high-contrast syntax-highlighted HTML spans for Python or SQL lines."""
    raw = str(line or "")
    if not raw.strip():
        return "&nbsp;"

    low_lang = str(lang or "python").lower()
    comment_part = ""
    code_part = raw
    if low_lang == "sql":
        m_com = re.search(r"(--.*)$", raw)
        if m_com and raw[:m_com.start()].count("'") % 2 == 0:
            code_part = raw[:m_com.start()]
            comment_part = m_com.group(1)
    else:
        m_com = re.search(r"(#.*)$", raw)
        if m_com and raw[:m_com.start()].count("'") % 2 == 0 and raw[:m_com.start()].count('"') % 2 == 0:
            code_part = raw[:m_com.start()]
            comment_part = m_com.group(1)

    token_re = re.compile(
        r"('(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)"
    )
    out: List[str] = []
    pos = 0
    for m in token_re.finditer(code_part):
        if m.start() > pos:
            out.append(html.escape(code_part[pos:m.start()]))
        tok = m.group(0)
        esc = html.escape(tok)
        if tok.startswith(("'", '"')):
            out.append(f'<span class="tok-str">{esc}</span>')
        elif re.fullmatch(r"\d+(?:\.\d+)?", tok):
            out.append(f'<span class="tok-num">{esc}</span>')
        elif (low_lang == "sql" and tok.upper() in _SQL_KEYWORDS) or (low_lang != "sql" and tok in _PY_KEYWORDS):
            out.append(f'<span class="tok-kw">{esc}</span>')
        elif m.end() < len(code_part) and code_part[m.end():m.end() + 1] == "(":
            out.append(f'<span class="tok-fn">{esc}</span>')
        else:
            out.append(f'<span class="tok-id">{esc}</span>')
        pos = m.end()
    if pos < len(code_part):
        out.append(html.escape(code_part[pos:]))
    if comment_part:
        out.append(f'<span class="tok-com">{html.escape(comment_part)}</span>')
    return "".join(out)


def _tone_ide_motion(tone: str, role: str, scene_tone: Optional[str]) -> Dict[str, Any]:
    prof = get_tone_profile(tone, scene_tone=scene_tone, role=role)
    t_key = prof.get("key", "live_debug_pair")
    accent = prof.get("accent_key", "cyan")
    if t_key in ("fireship_octane", "youth_friend_turbo", "cage_match_vs", "myth_buster_contrarian"):
        return {"ripple_dur": 0.32, "tone_accent": accent}
    if t_key in ("war_story_postmortem", "dramatic_performance"):
        return {"ripple_dur": 0.40, "tone_accent": "rose"}
    return {"ripple_dur": 0.36, "tone_accent": accent}


def _build_ide_html(
    scene: Dict[str, Any],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    tone_cfg = _tone_ide_motion(tone, str(scene.get("role") or ""), scene.get("scene_tone"))
    accent_key = str(vd.get("accent_color") or tone_cfg["tone_accent"] or "cyan")
    accent_hex = _ACCENT_HEX.get(accent_key, "#38BDF8")

    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))

    lang = str(vd.get("language") or "python").lower()
    if lang not in ("python", "sql", "bash"):
        lang = "python"
    lang_badge = "SQL" if lang == "sql" else ("BASH" if lang == "bash" else "PY")
    runtime_badge = "SQLite 3 · Verified" if lang == "sql" else ("Bash Sandbox" if lang == "bash" else "Python 3.12 · AST Safe")
    file_name = html.escape(str(vd.get("file_name") or ("query.sql" if lang == "sql" else "main.py")))
    tab_secondary = html.escape(str(vd.get("tab_secondary") or ("schema.sql" if lang == "sql" else "tests.py")))

    # Theory + Concept Mix Panel (ensures every V3 coding reel pairs Code with clear Theory!)
    theory_title = html.escape(str(vd.get("theory_title") or "").strip())
    raw_tpoints = [str(p).strip() for p in (vd.get("theory_points") or []) if str(p).strip()][:2]
    theory_points = [html.escape(p[:92]) for p in raw_tpoints]
    has_theory = bool(theory_title or theory_points)

    code_lines = [str(x) for x in (vd.get("code_lines") or [])][:18]
    if not code_lines:
        code_lines = [
            "SELECT u.id, u.name, COUNT(*) AS total",
            "FROM users u",
            "INNER JOIN orders o ON o.user_id = u.id",
            "GROUP BY u.id, u.name;",
        ] if lang == "sql" else [
            "users = db.fetch_active_users()",
            "for user in users:",
            "    orders = db.fetch_orders(user.id)  # N+1!",
        ]

    raw_focus = list(vd.get("focus_lines") or [min(2, len(code_lines))])
    focus_lines = {int(x) for x in raw_focus if isinstance(x, (int, float)) or str(x).isdigit()}
    if not focus_lines:
        focus_lines = {min(2, len(code_lines))}

    line_status = str(vd.get("line_status") or ("error" if scene.get("role") in ("problem", "misconception", "edge_case") else "active")).lower()
    diff_marks = dict(vd.get("diff_marks") or {})

    primary_ln = sorted(focus_lines)[0]
    steps = list(vd.get("ide_steps") or [])
    if not steps:
        steps = [
            {"line": primary_ln, "p": 0.12, "click": True},
            {"target": "run_btn", "p": 0.48, "click": True},
        ]

    # Big mobile-first monospace size so code ALWAYS reads effortlessly on 9:16 & 16:9
    max_chars = max((len(ln) for ln in code_lines), default=30)
    is_wide = width > height
    sc = min(width, height) / 1080.0
    _pad_est = (38 if not is_wide else 82) * sc
    _avail_w = max(260.0, float(width) - 2 * _pad_est - 88 * sc)
    _width_cap = int(_avail_w / (max(20, min(max_chars, 50)) * 0.56))
    if is_wide:
        base_font = max(21, min(28, int(1020 / max(26, max_chars) * 1.38)))
    elif max_chars <= 34:
        base_font = 41
    elif max_chars <= 44:
        base_font = 36
    else:
        base_font = 31
    if len(code_lines) <= 4:
        base_font += 4
    elif len(code_lines) <= 6:
        base_font += 2
    base_font = max(21, min(base_font, max(24, _width_cap)))
    code_font_px = int(base_font * sc)

    # Adaptive row padding: expand the code rows to fill the editor panel neatly,
    # accounting cleanly for Theory Panel height when present so nothing clips.
    _n_rows = len(code_lines)
    if not is_wide:
        _est_editor_h = height * (0.31 if has_theory else 0.42)
        _free = _est_editor_h - 32 * sc - 9 * sc * max(0, _n_rows - 1)
        _pad = (_free / max(1, _n_rows) - code_font_px * 1.45) / 2.0
        row_pad_px = int(max(7 * sc, min(20 * sc, _pad)))
    else:
        row_pad_px = int((8 if has_theory else 11) * sc)

    row_max_h = int(max(120 * sc, code_font_px * 7.2))

    code_rows_html: List[str] = []
    for idx_l, raw_line in enumerate(code_lines, start=1):
        is_foc = idx_l in focus_lines
        dm = str(diff_marks.get(str(idx_l)) or "")
        cls = ["code-line"]
        if is_foc:
            cls.append("focus-err" if line_status in ("error", "bug", "warn") else "focus-ok")
        if dm == "-":
            cls.append("diff-del")
        elif dm == "+":
            cls.append("diff-add")
        hl_html = _highlight_code_line(raw_line, lang=lang)
        badge_mark = f'<span class="diff-sym">{html.escape(dm) if dm in ("+", "-") else ""}</span>'
        focus_tag = ""
        if is_foc and idx_l == primary_ln:
            ft_lbl = "HOTSPOT" if line_status in ("error", "bug", "warn") else "FOCUS"
            ft_cls = "ft-err" if line_status in ("error", "bug", "warn") else "ft-ok"
            focus_tag = f'<span class="focus-pill {ft_cls}">{ft_lbl}</span>'
        code_rows_html.append(
            f'<div class="{" ".join(cls)}" id="line_{idx_l}" data-ln="{idx_l}" data-focus="{1 if is_foc else 0}">'
            f'<span class="ln-num">{idx_l:02d}</span>{badge_mark}<span class="ln-txt">{hl_html}</span>{focus_tag}'
            f'</div>'
        )

    # Context Callout Bubble (anchored cleanly below the code rows — zero overlap!)
    callout = dict(vd.get("callout") or {})
    c_title = html.escape(str(callout.get("title") or ("⚠️ BOTTLENECK" if line_status in ("error", "bug") else "💡 INSIGHT")))
    c_body = html.escape(str(callout.get("text") or "Highlighted execution hotspot"))
    c_tone = str(callout.get("color") or ("rose" if line_status in ("error", "bug") else "amber"))
    c_hex = _ACCENT_HEX.get(c_tone, "#FBBF24")
    c_line = int(callout.get("line") or primary_ln)
    c_dp = float(callout.get("delay_p", 0.14))

    # Live Output Drawer (SQL Table OR Terminal Output)
    drawer = dict(vd.get("output_drawer") or {})
    d_mode = str(drawer.get("mode") or ("sql_table" if lang == "sql" else "terminal")).lower()
    d_title = html.escape(str(drawer.get("title") or ("SQL RESULT SET" if d_mode == "sql_table" else "TERMINAL OUTPUT")))
    d_metric = html.escape(str(drawer.get("metric") or ("3 rows · 1.2ms" if d_mode == "sql_table" else "exit 0 · 8ms")))
    d_metric_tone = str(drawer.get("metric_color") or ("rose" if line_status in ("error", "bug") else "emerald"))
    d_metric_hex = _ACCENT_HEX.get(d_metric_tone, "#34D399")
    d_open_p = min(0.32, float(drawer.get("open_p", 0.28)))

    if d_mode == "sql_table":
        tbl = dict(drawer.get("table") or {})
        headers = [html.escape(str(h)) for h in (tbl.get("headers") or ["id", "status", "latency"])[:6]]
        rows = list(tbl.get("rows") or [["101", "SYNCED", "0.8ms"], ["102", "SYNCED", "1.1ms"], ["103", "CACHED", "0.3ms"]])[:12]
        th_html = "".join(f"<th>{h}</th>" for h in headers)
        tr_html_list = []
        for r_i, row in enumerate(rows):
            cells = "".join(f"<td>{html.escape(str(c))}</td>" for c in list(row)[:len(headers)])
            tr_html_list.append(
                f'<tr class="drawer-row" id="drow_{r_i}" data-p="{min(0.86, d_open_p + 0.04 + r_i * 0.055):.2f}">{cells}</tr>'
            )
        drawer_body_html = f'<div class="drawer-scroll-box" id="drawerScroll"><table class="sql-tbl"><thead><tr>{th_html}</tr></thead><tbody>{"".join(tr_html_list)}</tbody></table></div>'
    else:
        term_lines = list(drawer.get("lines") or [
            "$ python pipeline.py",
            "✓ Processed 10,000 rows in 14ms (batch JOIN)",
        ])[:12]
        t_rows = []
        for t_i, tl in enumerate(term_lines):
            txt_s = str(tl)
            low_t = txt_s.lower()
            l_cls = "term-err" if any(k in low_t for k in ("err", "fail", "timeout", "n+1", "1,001", "dropped", "✗")) else (
                "term-ok" if any(k in low_t for k in ("✓", "pass", "ok", "fast", "saved", "fixed", "1.2 ms", "8.1 ms")) else "term-norm"
            )
            t_rows.append(
                f'<div class="term-ln {l_cls} drawer-row" id="drow_{t_i}" data-p="{min(0.86, d_open_p + 0.04 + t_i * 0.055):.2f}">{html.escape(txt_s)}</div>'
            )
        drawer_body_html = f'<div class="drawer-scroll-box" id="drawerScroll"><div class="term-wrap">{"".join(t_rows)}</div></div>'

    theory_html = ""
    if has_theory:
        pts_html = "".join(f'<div class="theory-pt"><span class="tp-dot">◆</span><span>{p}</span></div>' for p in theory_points)
        pts_wrap = f'<div class="theory-pts">{pts_html}</div>' if pts_html else ""
        t_head = theory_title or "CONCEPT MECHANISM"
        theory_html = (
            f'<div class="theory-panel" id="theoryPanel">'
            f'  <div class="theory-hdr"><span class="th-tag">💡 CONCEPT &amp; THEORY</span><span class="th-title">{t_head}</span></div>'
            f'  {pts_wrap}'
            f'</div>'
        )

    footer_pill = html.escape(str(vd.get("footer_pill") or ""))

    pad_x = int((38 if not is_wide else 82) * sc)
    hl_px = int((56 if not is_wide else 40) * sc)

    state_json = json.dumps({
        "steps": steps,
        "callout_line": c_line,
        "callout_p": c_dp,
        "drawer_open_p": d_open_p,
        "ripple_dur": tone_cfg["ripple_dur"],
        "line_count": len(code_lines),
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: radial-gradient(circle at 50% 8%, {accent_hex}1B 0%, #090C12 45%, #05070B 100%);
    color: #F3F4F6;
    font-family: "Inter", "Nirmala UI", "Segoe UI", "Noto Sans Devanagari", system-ui, sans-serif;
  }}
  .grid-bg {{
    position: absolute; inset: 0; opacity: 0.10;
    background-image:
      linear-gradient(rgba(148,163,184,0.18) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148,163,184,0.18) 1px, transparent 1px);
    background-size: 36px 36px;
  }}
  .root {{
    position: relative; width: 100%; height: 100%; z-index: 2;
    display: flex; flex-direction: column;
    padding: {int(30*sc)}px {pad_x}px {int(36*sc)}px;
    gap: {int(14*sc)}px;
  }}
  .top-row {{ display: flex; align-items: center; justify-content: flex-start; }}
  .wm-pill {{
    display: inline-flex; align-items: center;
    padding: {int(8*sc)}px {int(20*sc)}px; border-radius: 999px;
    background: rgba(22,27,34,0.94); border: 1.5px solid rgba(148,163,184,0.28);
    font-size: {int(23*sc)}px; font-weight: 800; color: #FFFFFF;
  }}
  .wm-pill .at {{ color: #FB923C; }}
  .headline {{
    text-align: center; line-height: 1.12;
    font-size: {hl_px}px; font-weight: 900; margin: {int(2*sc)}px 0 {int(4*sc)}px;
    color: #FFFFFF; text-shadow: 0 6px 24px rgba(0,0,0,0.65);
  }}
  .headline .acc {{ color: {accent_hex}; }}

  /* Authentic VS Code / DataGrip Window Shell */
  .ide-shell {{
    flex: 1; display: flex; flex-direction: column; position: relative; min-height: 0;
    background: #0D1117; border: 1.8px solid rgba(139,148,158,0.28);
    border-radius: {int(20*sc)}px; overflow: hidden;
    box-shadow: 0 28px 80px rgba(0,0,0,0.78), 0 0 42px {accent_hex}18;
  }}
  .ide-titlebar {{
    display: flex; align-items: center; justify-content: space-between;
    padding: {int(13*sc)}px {int(20*sc)}px; background: #161B22;
    border-bottom: 1.5px solid rgba(139,148,158,0.20);
  }}
  .win-dots {{ display: flex; gap: 9px; align-items: center; }}
  .wdot {{ width: {int(14*sc)}px; height: {int(14*sc)}px; border-radius: 50%; }}
  .ide-tabs {{ display: flex; gap: 8px; align-items: center; }}
  .ide-tab {{
    display: inline-flex; align-items: center; gap: 8px;
    padding: {int(7*sc)}px {int(15*sc)}px; border-radius: 9px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: {int(19*sc)}px; font-weight: 700; color: #8B949E; background: #0D1117;
    border: 1px solid transparent;
  }}
  .ide-tab.active {{
    color: #F0F6FC; background: #0D1117; border: 1.6px solid {accent_hex}88;
    box-shadow: inset 0 2px 0 {accent_hex};
  }}
  .lang-chip {{
    font-size: {int(13*sc)}px; font-weight: 900; padding: 2px 7px; border-radius: 5px;
    background: {accent_hex}24; color: {accent_hex}; letter-spacing: 0.5px;
  }}
  .run-btn {{
    padding: {int(8*sc)}px {int(20*sc)}px; border-radius: 9px;
    background: #238636; border: 1.6px solid #2EA043;
    color: #FFFFFF; font-size: {int(19*sc)}px; font-weight: 800; letter-spacing: 0.4px;
  }}
  .run-btn.clicked {{
    background: #2EA043; color: #FFFFFF; box-shadow: 0 0 26px rgba(46,160,67,0.85);
  }}
  .ide-breadcrumb {{
    display: flex; align-items: center; justify-content: space-between;
    padding: {int(7*sc)}px {int(20*sc)}px; background: #0D1117;
    border-bottom: 1px solid rgba(139,148,158,0.14);
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: {int(16*sc)}px; color: #8B949E;
  }}
  .ide-breadcrumb .bc-ok {{ color: #3FB950; font-weight: 700; }}

  /* Concept & Theory Rule Panel (Theory + Code Balanced Mix) */
  .theory-panel {{
    margin: {int(12*sc)}px {int(18*sc)}px 0;
    padding: {int(12*sc)}px {int(18*sc)}px;
    border-radius: 12px;
    background: linear-gradient(135deg, rgba(22,27,34,0.96) 0%, rgba(17,24,39,0.94) 100%);
    border: 1.5px solid {accent_hex}55;
    border-left: 5px solid {accent_hex};
    display: flex; flex-direction: column; gap: {int(6*sc)}px;
  }}
  .theory-hdr {{
    display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  }}
  .th-tag {{
    padding: 3px 9px; border-radius: 6px; font-size: {int(14*sc)}px; font-weight: 900;
    background: {accent_hex}24; color: {accent_hex}; letter-spacing: 1px; flex-shrink: 0;
  }}
  .th-title {{
    font-size: {int(21*sc)}px; font-weight: 800; color: #F9FAFB; line-height: 1.25;
  }}
  .theory-pts {{ display: flex; flex-direction: column; gap: {int(4*sc)}px; }}
  .theory-pt {{
    display: flex; align-items: flex-start; gap: 8px;
    font-size: {int(18*sc)}px; font-weight: 600; color: #D1D5DB; line-height: 1.32;
  }}
  .tp-dot {{ color: {accent_hex}; font-size: {int(14*sc)}px; margin-top: 2px; flex-shrink: 0; }}

  /* Authentic VS Code / DataGrip Scrollbars for Editor & Output Drawer */
  .ide-shell ::-webkit-scrollbar {{ width: {int(11*sc)}px; height: {int(11*sc)}px; }}
  .ide-shell ::-webkit-scrollbar-track {{ background: #0A0F17; border-radius: 6px; }}
  .ide-shell ::-webkit-scrollbar-thumb {{
    background: #334155; border-radius: 6px; border: 2px solid #0A0F17;
  }}
  .ide-shell ::-webkit-scrollbar-corner {{ background: #0A0F17; }}

  /* Code Editor Viewport + Smooth Camera Zoom, Auto-Scroll & Focus Spotlight */
  .editor-viewport {{
    flex: 1 1 auto; min-height: 0; overflow: auto;
    max-height: {int((740 if not is_wide else 410)*sc)}px;
    display: flex; flex-direction: column;
    justify-content: {"flex-start" if len(code_lines) > 8 else "center"};
    background: #0D1117; position: relative;
    scrollbar-gutter: stable both-edges;
  }}
  .editor-area {{
    width: max-content; min-width: 100%;
    padding: {int(16*sc)}px {int(28*sc)}px {int(16*sc)}px;
    font-family: "Cascadia Code", "Fira Code", "Consolas", monospace;
    font-size: {code_font_px}px; line-height: 1.46;
    display: flex; flex-direction: column; justify-content: center;
    gap: {int(10*sc)}px;
    background: #0D1117;
    transform-origin: 48% 50%;
    will-change: transform;
  }}
  .ide-statusbar {{
    display: flex; align-items: center; justify-content: space-between;
    padding: {int(6*sc)}px {int(20*sc)}px; background: #161B22;
    border-top: 1px solid rgba(139,148,158,0.18);
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: {int(15*sc)}px; color: #8B949E; font-weight: 600;
  }}
  .code-line {{
    flex: 0 0 auto;
    display: flex; align-items: center; gap: {int(10*sc)}px;
    padding: {int(12*sc)}px {int(16*sc)}px; border-radius: 12px;
    border-left: 5px solid transparent; white-space: pre;
    transition: opacity 0.12s ease;
  }}
  .code-line.spot-dim {{ opacity: 0.34; filter: saturate(0.75); }}
  .code-line.spot-soft {{ opacity: 0.78; }}
  .code-line.spot-active.focus-err {{
    background: rgba(244,63,94,0.26); border-left-color: #F43F5E;
    box-shadow: 0 6px 26px rgba(244,63,94,0.25), inset 0 0 0 2px rgba(244,63,94,0.58);
  }}
  .code-line.spot-active.focus-ok {{
    background: rgba(56,189,248,0.22); border-left-color: {accent_hex};
    box-shadow: 0 6px 26px {accent_hex}2E, inset 0 0 0 2px {accent_hex}88;
  }}
  .code-line.focus-err {{
    background: rgba(244,63,94,0.20); border-left-color: #F43F5E;
    box-shadow: inset 0 0 0 1.5px rgba(244,63,94,0.45);
  }}
  .code-line.focus-ok {{
    background: rgba(56,189,248,0.18); border-left-color: {accent_hex};
    box-shadow: inset 0 0 0 1.5px {accent_hex}66;
  }}
  .code-line.diff-del {{ background: rgba(244,63,94,0.20); border-left-color: #F43F5E; }}
  .code-line.diff-add {{ background: rgba(52,211,153,0.18); border-left-color: #34D399; }}
  .ln-num {{
    min-width: {int(40*sc)}px; text-align: right; color: #64748B;
    font-size: {int(code_font_px * 0.85)}px; font-weight: 700; user-select: none; flex-shrink: 0;
  }}
  .diff-sym {{ font-weight: 900; width: 18px; color: #FACC15; flex-shrink: 0; }}
  .ln-txt {{ flex: 1; color: #F1F5F9; font-weight: 600; }}
  .focus-pill {{
    padding: 3px 10px; border-radius: 8px; font-size: {int(15*sc)}px; font-weight: 900;
    font-family: "Nirmala UI", "Segoe UI", sans-serif; letter-spacing: 1px; flex-shrink: 0;
  }}
  .ft-err {{ background: #F43F5E; color: #FFFFFF; }}
  .ft-ok {{ background: {accent_hex}; color: #061224; }}
  .tok-kw {{ color: #C678DD; font-weight: 800; }}
  .tok-fn {{ color: #61AFEF; font-weight: 800; }}
  .tok-str {{ color: #98C379; }}
  .tok-num {{ color: #D19A66; font-weight: 700; }}
  .tok-com {{ color: #7F848E; font-style: italic; }}
  .tok-id {{ color: #ABB2BF; }}

  /* Context Callout Card (cleanly sits between code and drawer) */
  .callout-wrap {{
    padding: 0 {int(20*sc)}px {int(14*sc)}px;
    background: #0D1117;
    border-bottom: 1px solid rgba(139,148,158,0.18);
  }}
  .callout-bubble {{
    background: #161B22; border: 2px solid {c_hex};
    border-radius: 14px; padding: {int(13*sc)}px {int(20*sc)}px;
    box-shadow: 0 10px 26px rgba(0,0,0,0.48), 0 0 20px {c_hex}22;
  }}
  .callout-title {{
    font-size: {int(18*sc)}px; font-weight: 900; color: {c_hex};
    letter-spacing: 1.2px; margin-bottom: 4px;
  }}
  .callout-body {{
    font-size: {int(24*sc)}px; font-weight: 800; color: #FFFFFF; line-height: 1.28;
  }}

  /* Live Output Drawer — authentic terminal / result grid */
  .output-drawer {{
    flex: 0 0 auto; display: flex; flex-direction: column; justify-content: flex-start;
    background: #090D13; border-top: 2.2px solid {d_metric_hex};
    padding: {int(16*sc)}px {int(22*sc)}px {int(18*sc)}px;
    gap: {int(12*sc)}px;
  }}
  .drawer-head {{
    display: flex; align-items: center; justify-content: space-between;
    padding-bottom: {int(12*sc)}px; border-bottom: 1px solid rgba(148,163,184,0.20);
  }}
  .drawer-title {{
    display: flex; align-items: center; gap: 10px;
    font-size: {int(21*sc)}px; font-weight: 900; letter-spacing: 1.8px; color: #CBD5E1;
  }}
  .drawer-dot {{ width: 11px; height: 11px; border-radius: 50%; background: {d_metric_hex}; box-shadow: 0 0 12px {d_metric_hex}; }}
  .drawer-badge {{
    padding: {int(6*sc)}px {int(18*sc)}px; border-radius: 999px;
    background: {d_metric_hex}28; border: 2px solid {d_metric_hex};
    color: #FFFFFF; font-size: {int(20*sc)}px; font-weight: 900;
  }}
  .drawer-scroll-box {{
    width: 100%; overflow: auto;
    max-height: {int((300 if not is_wide else 190)*sc)}px;
    scrollbar-gutter: stable;
  }}
  .sql-tbl {{
    width: max-content; min-width: 100%; border-collapse: collapse;
    font-family: "Cascadia Code", "Consolas", monospace; font-size: {int(24*sc)}px;
  }}
  .sql-tbl th {{
    position: sticky; top: 0; z-index: 2;
    text-align: left; padding: {int(11*sc)}px {int(14*sc)}px; color: #38BDF8; font-weight: 900;
    border-bottom: 2px solid rgba(56,189,248,0.45); background: #0E1729;
  }}
  .sql-tbl td {{
    padding: {int(11*sc)}px {int(14*sc)}px; color: #F8FAFC; font-weight: 700; white-space: nowrap;
    border-bottom: 1px solid rgba(148,163,184,0.22);
  }}
  .sql-tbl tbody tr:nth-child(odd) {{ background: rgba(30,41,59,0.34); }}
  .term-wrap {{
    width: max-content; min-width: 100%;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: {int(24*sc)}px; line-height: 1.5; display: flex; flex-direction: column; gap: {int(10*sc)}px;
  }}
  .term-ln {{
    padding: {int(10*sc)}px {int(16*sc)}px; border-radius: 10px;
    background: rgba(15,23,42,0.72); border-left: 4px solid rgba(148,163,184,0.35);
  }}
  .term-err {{ color: #FDA4AF; border-left-color: #F43F5E; background: rgba(244,63,94,0.12); font-weight: 800; }}
  .term-ok {{ color: #6EE7B7; border-left-color: #34D399; background: rgba(52,211,153,0.12); font-weight: 800; }}
  .term-norm {{ color: #F1F5F9; font-weight: 700; }}

  .footer-pill {{
    align-self: center; padding: {int(12*sc)}px {int(32*sc)}px; border-radius: 14px;
    background: rgba(250,204,21,0.14); border: 2.2px solid #FACC15;
    color: #FEF08A; font-size: {int(24*sc)}px; font-weight: 900; text-align: center;
  }}

  /* Mouse Pointer & Dual Click Ripple Overlay */
  .ripple-ring {{
    position: absolute; border-radius: 50%; pointer-events: none; z-index: 25;
    border: 4px solid {accent_hex}; background: {accent_hex}28;
    box-shadow: 0 0 26px {accent_hex};
    transform: translate(-50%, -50%); opacity: 0;
  }}
  .mouse-cursor {{
    position: absolute; width: {int(46*sc)}px; height: {int(46*sc)}px; z-index: 30;
    pointer-events: none; filter: drop-shadow(0 8px 16px rgba(0,0,0,0.85));
    transform: translate(-14%, -11%);
  }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="root">
    <div class="top-row">
      <div class="wm-pill">{wm_html}</div>
    </div>
    <div class="headline">{h_white} <span class="acc">{h_accent}</span></div>

    <div class="ide-shell" id="ideShell">
      <div class="ide-titlebar">
        <div class="win-dots">
          <div class="wdot" style="background:#FF5F56"></div>
          <div class="wdot" style="background:#FFBD2E"></div>
          <div class="wdot" style="background:#27C93F"></div>
        </div>
        <div class="ide-tabs">
          <div class="ide-tab active"><span class="lang-chip">{lang_badge}</span>{file_name}</div>
          <div class="ide-tab">{tab_secondary}</div>
        </div>
        <div class="run-btn" id="runBtn">▶ Execute</div>
      </div>
      <div class="ide-breadcrumb">
        <span>workspace / src / {file_name}</span>
        <span class="bc-ok">● {runtime_badge}</span>
      </div>
      {theory_html}

      <div class="editor-viewport" id="editorViewport">
        <div class="editor-area" id="editorArea">
          {"".join(code_rows_html)}
        </div>
      </div>

      <div class="callout-wrap">
        <div class="callout-bubble" id="calloutBubble">
          <div class="callout-title">↳ LINE {c_line:02d} · {c_title}</div>
          <div class="callout-body">{c_body}</div>
        </div>
      </div>

      <div class="output-drawer" id="outputDrawer">
        <div class="drawer-head">
          <div class="drawer-title"><span class="drawer-dot"></span>{d_title}</div>
          <div class="drawer-badge">{d_metric}</div>
        </div>
        {drawer_body_html}
      </div>
      <div class="ide-statusbar">
        <span>main* · Ln {primary_ln}, Col 1</span>
        <span>UTF-8 · {runtime_badge}</span>
      </div>
    </div>
    {f'<div class="footer-pill" id="footerPill">{footer_pill}</div>' if footer_pill else ''}
  </div>

  <div class="ripple-ring" id="ripple1"></div>
  <div class="ripple-ring" id="ripple2"></div>
  <svg class="mouse-cursor" id="mouseCursor" viewBox="0 0 28 28">
    <path d="M4 3 L22 14 L13 16 L17 24 L13.5 25.5 L9.5 17.5 L4 22 Z"
          fill="#FFFFFF" stroke="#0B1324" stroke-width="2.4" stroke-linejoin="round"/>
  </svg>

  <script>
    const STATE = {state_json};

    function getTargetXY(step) {{
      const shell = document.getElementById('ideShell').getBoundingClientRect();
      if (step.target === 'rest') {{
        return [shell.left + shell.width * 0.72, shell.top + Math.min(130, shell.height * 0.14)];
      }}
      if (step.target === 'run_btn') {{
        const rb = document.getElementById('runBtn').getBoundingClientRect();
        return [rb.left + rb.width * 0.45, rb.top + rb.height * 0.54];
      }}
      if (step.target === 'drawer_row') {{
        const ds = document.getElementById('drawerScroll') || document.getElementById('outputDrawer');
        if (ds) {{
          const rr = ds.getBoundingClientRect();
          return [rr.left + Math.min(rr.width * 0.36, 260), rr.top + Math.min(rr.height * 0.56, 140)];
        }}
      }}
      const lnNum = Math.max(1, Math.min(STATE.line_count, Number(step.line || STATE.callout_line || 1)));
      const el = document.getElementById('line_' + lnNum);
      if (el) {{
        const txtSpan = el.querySelector('.ln-txt');
        if (txtSpan && txtSpan.firstChild) {{
          try {{
            const rng = document.createRange();
            rng.selectNodeContents(txtSpan);
            const tr = rng.getBoundingClientRect();
            const rr = el.getBoundingClientRect();
            const frac = Number(step.x_frac !== undefined ? step.x_frac : 0.62);
            const tx = tr.left + Math.max(22, Math.min(tr.width - 12, tr.width * frac));
            return [Math.max(rr.left + 44, Math.min(rr.right - 24, tx)), rr.top + rr.height * 0.52];
          }} catch (_e) {{}}
        }}
        const r = el.getBoundingClientRect();
        return [r.left + Math.min(r.width * 0.46, 300), r.top + r.height * 0.52];
      }}
      return [shell.left + shell.width * 0.5, shell.top + shell.height * 0.35];
    }}

    window.__setStudioProgress = function(wp, lp) {{
      const p = Math.max(0, Math.min(1, Number(wp) || 0));
      const t = Math.max(0, Math.min(1, Number(lp !== undefined ? lp : p) || 0));

      const rawSteps = (STATE.steps || []).slice().sort((a, b) => Number(a.p || 0) - Number(b.p || 0));
      const lineSteps = rawSteps.filter(s => s.line);
      const firstLineStep = lineSteps[0] || {{ line: STATE.callout_line || 1, p: 0.14 }};
      const runStep = rawSteps.find(s => s.target === 'run_btn') || {{ target: 'run_btn', p: 0.50 }};
      const lP = Number(firstLineStep.p || 0.14);
      const rP = Number(runStep.p || 0.50);

      // Active line tracking for progressive vertical/horizontal editor scroll + zoom
      let curFocusLineStep = firstLineStep;
      for (let i = 0; i < lineSteps.length; i++) {{
        if (t >= Number(lineSteps[i].p || 0) - 0.08) curFocusLineStep = lineSteps[i];
      }}
      const edVp = document.getElementById('editorViewport');
      const edArea = document.getElementById('editorArea');
      const targetLineEl = document.getElementById('line_' + Math.max(1, Math.min(STATE.line_count, Number(curFocusLineStep.line || STATE.callout_line || 1))));

      // Progressive Editor Auto-Scroll (drives visible V & H scrollbars cleanly!)
      if (edVp && edArea) {{
        const maxSY = Math.max(0, edVp.scrollHeight - edVp.clientHeight);
        const maxSX = Math.max(0, edVp.scrollWidth - edVp.clientWidth);
        if (targetLineEl && maxSY > 4) {{
          const rawSY = targetLineEl.offsetTop - edVp.clientHeight * 0.45 + targetLineEl.offsetHeight * 0.5;
          edVp.scrollTop = Math.max(0, Math.min(maxSY, rawSY));
        }}
        if (maxSX > 4) {{
          const hx = t < rP ? Math.max(0, Math.min(1, (t - lP * 0.5) / Math.max(0.2, rP - lP * 0.5))) : 0;
          edVp.scrollLeft = Math.round(maxSX * Math.sin(hx * Math.PI) * 0.42);
        }}
      }}

      // Smooth Camera Zoom + Pan onto focused code line synchronized with narration `p`
      let zoomAmt = 0.0;
      if (t >= lP * 0.65 && t < rP + 0.08) {{
        const zin = Math.max(0, Math.min(1, (t - lP * 0.65) / 0.14));
        const zout = Math.max(0, Math.min(1, (t - (rP - 0.06)) / 0.14));
        zoomAmt = Math.max(0, zin * (1 - zout));
      }}
      const zScale = 1.0 + 0.068 * zoomAmt;
      let panY = 0;
      if (edVp && edArea && targetLineEl && zoomAmt > 0.01) {{
        const vpRect = edVp.getBoundingClientRect();
        const lnRect = targetLineEl.getBoundingClientRect();
        const rawDelta = (vpRect.top + vpRect.height * 0.5) - (lnRect.top + lnRect.height * 0.5);
        panY = Math.max(-52, Math.min(52, rawDelta * 0.52 * zoomAmt));
      }}
      if (edArea) {{
        edArea.style.transform = `translateY(${{panY.toFixed(1)}}px) scale(${{zScale.toFixed(3)}})`;
      }}

      // Progressive Spotlight Highlighting: focus lines glow bright, rest dim during zoom
      const isSpotWindow = t >= lP * 0.72;
      const isStrongSpot = t >= lP * 0.72 && t <= rP + 0.06;
      document.querySelectorAll('.code-line').forEach(el => {{
        const isFoc = el.dataset.focus === '1';
        el.classList.remove('spot-dim', 'spot-soft', 'spot-active');
        if (isFoc && isSpotWindow) {{
          el.classList.add('spot-active');
        }} else if (isStrongSpot && !isFoc) {{
          el.classList.add('spot-dim');
        }} else if (!isFoc && isSpotWindow) {{
          el.classList.add('spot-soft');
        }}
      }});

      const cb = document.getElementById('calloutBubble');
      const cf = Math.max(0, Math.min(1, (p - (STATE.callout_p || 0.14) + 0.08) / 0.12));
      cb.style.opacity = (0.35 + 0.65 * cf).toFixed(3);
      cb.style.transform = `translateY(${{(8 * (1 - cf)).toFixed(1)}}px) scale(${{(0.97 + 0.03 * cf).toFixed(3)}})`;

      const dr = document.getElementById('outputDrawer');
      const dOpenP = Number(STATE.drawer_open_p || 0.42);
      const dOpen = Math.max(0, Math.min(1, (t - dOpenP + 0.14) / 0.18));
      dr.style.opacity = (0.42 + 0.58 * dOpen).toFixed(3);
      dr.style.transform = `translateY(${{(16 * (1 - dOpen)).toFixed(1)}}px)`;

      // Progressive Output Drawer Scroll (scrolls large SQL tables & terminal traces V + H!)
      const dScroll = document.getElementById('drawerScroll');
      if (dScroll) {{
        const dMaxSY = Math.max(0, dScroll.scrollHeight - dScroll.clientHeight);
        const dMaxSX = Math.max(0, dScroll.scrollWidth - dScroll.clientWidth);
        const scrollProg = Math.max(0, Math.min(1, (t - (dOpenP + 0.12)) / Math.max(0.18, 0.90 - dOpenP)));
        if (dMaxSY > 2) dScroll.scrollTop = Math.round(dMaxSY * scrollProg);
        if (dMaxSX > 2) dScroll.scrollLeft = Math.round(dMaxSX * Math.sin(scrollProg * Math.PI) * 0.85);
      }}

      document.querySelectorAll('.drawer-row').forEach(el => {{
        const dp = parseFloat(el.dataset.p || '0.38');
        const rf = Math.max(0, Math.min(1, (p - dp + 0.10) / 0.12));
        el.style.opacity = rf.toFixed(3);
        el.style.transform = `translateY(${{(5 * (1 - rf)).toFixed(1)}}px)`;
      }});

      const fp = document.getElementById('footerPill');
      if (fp) {{
        const ff = Math.max(0, Math.min(1, (p - 0.65) / 0.14));
        fp.style.opacity = ff.toFixed(3);
      }}

      // Pre-Arrival Smooth Pointer Glide (glides leading up to step.p, arrives ON target, fires ripple AT step.p!)
      if (rawSteps.length > 0) {{
        const glideDur = 0.11;
        let fromStep = {{ target: 'rest' }};
        let toStep = rawSteps[0];
        let segP = 1.0;

        let nextIdx = rawSteps.findIndex(s => t < Number(s.p || 0));
        if (nextIdx === -1) {{
          fromStep = rawSteps[rawSteps.length - 1];
          toStep = rawSteps[rawSteps.length - 1];
          segP = 1.0;
        }} else {{
          toStep = rawSteps[nextIdx];
          fromStep = nextIdx > 0 ? rawSteps[nextIdx - 1] : {{ target: 'rest' }};
          const tp = Number(toStep.p || 0);
          const gStart = tp - glideDur;
          if (t <= gStart) {{
            segP = 0.0;
          }} else {{
            const g = Math.max(0, Math.min(1, (t - gStart) / glideDur));
            segP = g < 0.5 ? 2 * g * g : 1 - Math.pow(-2 * g + 2, 2) / 2;
          }}
        }}

        const [x0, y0] = getTargetXY(fromStep);
        const [x1, y1] = getTargetXY(toStep);
        const cx = x0 + (x1 - x0) * segP;
        const cy = y0 + (y1 - y0) * segP;

        const cursorEl = document.getElementById('mouseCursor');
        cursorEl.style.left = cx.toFixed(1) + 'px';
        cursorEl.style.top = cy.toFixed(1) + 'px';

        const runBtn = document.getElementById('runBtn');
        if (t >= rP) {{
          runBtn.classList.add('clicked');
        }} else {{
          runBtn.classList.remove('clicked');
        }}

        // Fire click ripple strictly centered at the clicked target right when t >= step.p
        const rDur = Number(STATE.ripple_dur || 0.36);
        let activeClickStep = null;
        for (let i = 0; i < rawSteps.length; i++) {{
          const s = rawSteps[i];
          const age = t - Number(s.p || 0);
          if (s.click !== false && age >= 0 && age <= rDur) {{
            activeClickStep = s;
          }}
        }}
        const r1 = document.getElementById('ripple1');
        const r2 = document.getElementById('ripple2');
        if (activeClickStep) {{
          const age = t - Number(activeClickStep.p || 0);
          const rp = age / rDur;
          const [rx, ry] = getTargetXY(activeClickStep);
          const sz1 = 20 + rp * 108;
          const sz2 = 10 + rp * 64;
          r1.style.left = rx.toFixed(1) + 'px';
          r1.style.top = ry.toFixed(1) + 'px';
          r1.style.width = sz1.toFixed(1) + 'px';
          r1.style.height = sz1.toFixed(1) + 'px';
          r1.style.opacity = (1 - rp).toFixed(3);

          r2.style.left = rx.toFixed(1) + 'px';
          r2.style.top = ry.toFixed(1) + 'px';
          r2.style.width = sz2.toFixed(1) + 'px';
          r2.style.height = sz2.toFixed(1) + 'px';
          r2.style.opacity = ((1 - rp) * 0.9).toFixed(3);
        }} else {{
          r1.style.opacity = '0';
          r2.style.opacity = '0';
        }}
      }}
    }};
    window.__setStudioProgress(1.0, 1.0);
  </script>
</body>
</html>"""


def _sync_ide_steps_with_words(
    scene: Dict[str, Any],
    scene_words: Optional[List[Dict[str, Any]]],
    duration: float,
) -> Dict[str, Any]:
    """Builds multi-step pointer path (focus lines -> Run -> Output Drawer) synced to real Whisper words."""
    if not scene_words or duration <= 0.1:
        return scene
    sc_copy = dict(scene)
    vd = dict(sc_copy.get("visual_data") or {})
    n_words = len(scene_words)
    if n_words < 3:
        return scene

    _run_cues = {"run", "execute", "output", "result", "rows", "ms", "fast", "speedup", "boom", "error", "crash", "count", "sum", "verified", "time", "latency"}
    _result_cues = {"output", "result", "table", "rows", "calls", "trace", "verified", "score", "ms", "pass"}
    raw_fl = [int(x) for x in (vd.get("focus_lines") or [1]) if isinstance(x, (int, float)) or str(x).isdigit()]
    if not raw_fl:
        raw_fl = [1]
    code_lines = [str(x).lower() for x in (vd.get("code_lines") or [])]

    line_1 = raw_fl[0]
    line_2 = raw_fl[1] if len(raw_fl) > 1 and raw_fl[1] != line_1 else None
    p1 = 0.14
    p2 = None
    run_p = 0.50
    drawer_p = None

    for wi, wobj in enumerate(scene_words):
        wt = re.sub(r"[^a-z0-9_]+", "", str(wobj.get("word") or "").lower())
        if not wt:
            continue
        wp = round(max(0.08, min(0.88, (wi + 0.5) / n_words)), 3)
        if p1 == 0.14 and line_1 <= len(code_lines) and len(wt) >= 3 and wt in code_lines[line_1 - 1]:
            p1 = max(0.10, min(0.28, wp))
        elif line_2 and p2 is None and line_2 <= len(code_lines) and len(wt) >= 3 and wt in code_lines[line_2 - 1] and wp > p1 + 0.10:
            p2 = max(p1 + 0.12, min(0.42, wp))
        elif wt in _run_cues and wp > (p2 or p1) + 0.16 and run_p == 0.50:
            run_p = max((p2 or p1) + 0.18, min(0.66, wp))
        elif wt in _result_cues and wp > run_p + 0.12 and drawer_p is None:
            drawer_p = max(run_p + 0.14, min(0.86, wp))

    steps_out: List[Dict[str, Any]] = [{"line": line_1, "p": p1, "x_frac": 0.58, "click": True}]
    if line_2:
        steps_out.append({"line": line_2, "p": p2 or round(min(run_p - 0.14, p1 + 0.16), 3), "x_frac": 0.62, "click": True})
    steps_out.append({"target": "run_btn", "p": run_p, "click": True})
    if drawer_p or True:
        steps_out.append({"target": "drawer_row", "p": drawer_p or round(min(0.84, run_p + 0.18), 3), "click": False})

    vd["ide_steps"] = steps_out
    callout = dict(vd.get("callout") or {})
    callout["delay_p"] = round(min(0.40, p1 + 0.04), 3)
    vd["callout"] = callout
    drawer = dict(vd.get("output_drawer") or {})
    drawer["open_p"] = round(min(0.68, run_p + 0.04), 3)
    vd["output_drawer"] = drawer
    sc_copy["visual_data"] = vd
    return sc_copy


def render_v3_ide_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
) -> Path:
    """Renders all FPS frames for a Studio V3 Live IDE & SQL/Python Simulator scene."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    duration = max(1.2, float(scene.get("duration", 4.5)))
    synced_scene = _sync_ide_steps_with_words(scene, scene_words, duration)
    total_frames = max(18, int(round(duration * max(15, int(fps or VIDEO_FPS)))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        try:
            old.unlink()
        except Exception:
            pass

    html_doc = _build_ide_html(synced_scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="wp_lp",
    ):
        return out_dir

    # Graceful headless Pillow fallback
    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (11, 18, 32))
    draw = ImageDraw.Draw(img)
    draw.rectangle([48, 220, w - 48, h - 220], outline=(56, 189, 248), width=3)
    draw.text((76, 110), f"{vd.get('headline_white','')} {vd.get('headline_accent','')}", fill=(248, 250, 252))
    for i, ln in enumerate(list(vd.get("code_lines") or [])[:8]):
        draw.text((84, 280 + i * 44), f"{i+1:02d}  {str(ln)[:54]}", fill=(226, 232, 240))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir
