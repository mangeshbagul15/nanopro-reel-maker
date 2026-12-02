"""
Studio V31 — Developer & Cloud UI Workbench Engines (7 Panels + Callout Overlay).

Implements high-precision, zero-blur-CSS UI panels with Callout Bubbles, Arrows,
and Focus Highlights:
  1. `ui_ide_editor_focus`: Code Editor / IDE frame (line numbers, active line, cursor, callout)
  2. `ui_terminal_cli_runner`: Dark Terminal / CLI emulator (`$ python`, `$ claude`, logs, output)
  3. `ui_sql_worksheet_grid`: SQL Query Worksheet + live RUN badge + Result Table Grid
  4. `ui_cloud_console_dashboard`: AWS / Snowflake-style Control Plane UI & Settings toggles
  5. `ui_diff_before_after_panel`: Red (`-`) vs Green (`+`) Before/After Diff Viewer
  6. `ui_agent_trace_inspector`: AI Agent Thought -> JSON Tool Call -> Observation Trace Panel
  7. `ui_focus_callout_spotlight`: Spotlight zoom card + Callout Bubble + Pointer Arrow
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional


def render_callout_overlay(vd: Dict[str, Any], acc: str, esc: Callable[[Any], str], force_default: str = "") -> str:
    """Floating neon Callout Bubble + Pointer Arrow drawing viewer focus to a critical line or button."""
    co = vd.get("callout")
    if isinstance(co, dict):
        title = str(co.get("title") or co.get("badge") or "FOCUS HERE").strip()
        detail = str(co.get("detail") or co.get("text") or "").strip()
    elif isinstance(co, str) and co.strip():
        title, detail = "KEY INSIGHT", co.strip()
    elif force_default:
        title, detail = "KEY FOCUS", force_default
    else:
        return ""
    if not detail and not title:
        return ""
    return (
        f'<div data-rev="0.52" style="flex-shrink:0;position:relative;align-self:stretch;'
        f'padding:12px 16px;border-radius:14px;background:rgba(15,23,42,0.97);border:2.2px solid #FBBF24;'
        f'display:flex;align-items:center;gap:12px">'
        f'<span style="flex-shrink:0;padding:4px 10px;border-radius:8px;background:#FBBF24;color:#0A0F1E;font:900 15px Consolas,monospace">↖ {esc(title[:18])}</span>'
        f'<span style="font:800 18px Segoe UI,sans-serif;color:#FEF3C7">{esc(detail[:58])}</span>'
        f'</div>'
    )


def _ide_editor_panel(
    vd: Dict[str, Any], acc: str, esc: Callable[[Any], str], hl_fn: Callable[[str], str],
) -> str:
    fname = str(vd.get("filename") or "pipeline_worker.py")
    code = str(vd.get("code") or (
        "def process_orders(rows):\n"
        "    valid = [r for r in rows if r.amount > 0]\n"
        "    cache.set_batch(valid, ttl=300)  # ← CRITICAL FIX\n"
        "    return len(valid)"
    ))
    lines = code.splitlines()[:9]
    co = vd.get("callout") if isinstance(vd.get("callout"), dict) else {}
    active_line = int(co.get("line") or vd.get("active_line") or min(3, len(lines)))

    line_rows = []
    for idx, ln in enumerate(lines, start=1):
        is_act = idx == active_line
        bg = "rgba(56,189,248,0.16)" if is_act else "transparent"
        bdr = f"border-left:4px solid {acc};" if is_act else "border-left:4px solid transparent;"
        cursor = "<span style='display:inline-block;width:11px;height:24px;background:#22D3EE;vertical-align:middle;margin-left:4px'></span>" if is_act else ""
        line_rows.append(
            f'<div data-rev="{0.08 + idx * 0.06:.2f}" style="display:flex;align-items:center;gap:14px;padding:6px 12px;'
            f'background:{bg};{bdr}border-radius:6px;font:700 22px/1.45 Consolas,monospace">'
            f'<span style="width:32px;text-align:right;color:{"#38BDF8" if is_act else "#475569"};user-select:none">{idx}</span>'
            f'<span style="color:#E2E8F0;white-space:pre-wrap;flex:1">{hl_fn(ln) if ln.strip() else "&nbsp;"}{cursor}</span>'
            f'</div>'
        )
    callout_html = render_callout_overlay(vd, acc, esc, force_default=f"Line {active_line}: O(1) batched cache prevents N+1 stall!")
    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:12px">
      <div class="ed" data-rev="0.04" style="flex:1 1 0;min-height:0">
        <div class="edbar">
          <span>● ● ● &nbsp; {esc(fname)} &nbsp; (UTF-8)</span>
          <span style="padding:4px 12px;border-radius:8px;background:rgba(16,185,129,0.18);color:#34D399;border:1px solid #10B981">Ln {active_line} FOCUSED</span>
        </div>
        <div style="flex:1 1 0;padding:14px 10px;display:flex;flex-direction:column;justify-content:center;gap:4px;overflow:hidden">
          {"".join(line_rows)}
        </div>
      </div>
      {callout_html}
    </div>"""


def _terminal_cli_panel(vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    cmd = str(vd.get("gate_label") or vd.get("code") or "$ python benchmark_pipeline.py --workers 6").splitlines()[0]
    if not cmd.startswith(("$", ">", "#")):
        cmd = "$ " + cmd
    out_lines = [str(l) for l in (vd.get("output_lines") or [
        "[INFO] Initializing worker pool (threads=6)...",
        "[EXEC] Processing 50,000 rows in vectorized batch...",
        "[WARN] Skipped 2 NULL records cleanly",
        "[OK ✓] Completed in 0.42s • Exit Code: 0",
    ])][:6]

    logs_html = []
    for i, line in enumerate(out_lines):
        low = line.lower()
        col = "#F43F5E" if any(k in low for k in ("err", "fail", "exception")) else (
            "#FBBF24" if any(k in low for k in ("warn", "skip", "retry")) else (
            "#34D399" if any(k in low for k in ("ok", "pass", "✓", "done", "exit code: 0")) else "#BAE6FD"
        ))
        logs_html.append(
            f'<div data-rev="{0.18 + i * 0.10:.2f}" style="color:{col};font:700 21px/1.45 Consolas,monospace;padding:4px 0">{esc(line)}</div>'
        )
    callout_html = render_callout_overlay(vd, acc, esc, force_default="Clean Exit 0 — verified live in CLI!")
    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:12px">
      <div data-rev="0.04" style="flex:1 1 0;min-height:0;background:#040812;border:2px solid #1E3A5F;border-radius:18px;display:flex;flex-direction:column;overflow:hidden">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 18px;background:#071020;border-bottom:1.5px solid #1E3556;font:800 18px Consolas,monospace;color:#94A3B8">
          <span>● ● ● &nbsp; bash — cyber-terminal</span>
          <span style="color:#10B981">● LIVE STDOUT</span>
        </div>
        <div style="flex:1 1 0;padding:20px;display:flex;flex-direction:column;gap:10px;overflow:hidden">
          <div data-rev="0.08" style="padding:12px 16px;border-radius:12px;background:rgba(34,211,238,0.10);border:1.5px solid rgba(34,211,238,0.35);font:900 22px Consolas,monospace;color:#67E8F9">
            {esc(cmd)} <span style="display:inline-block;width:10px;height:20px;background:#22D3EE;vertical-align:middle"></span>
          </div>
          <div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:6px;padding-left:6px">
            {"".join(logs_html)}
          </div>
        </div>
      </div>
      {callout_html}
    </div>"""


def _sql_worksheet_grid_panel(
    vd: Dict[str, Any], acc: str, esc: Callable[[Any], str], hl_fn: Callable[[str], str],
) -> str:
    query = str(vd.get("code") or (
        "SELECT dept, COUNT(*) AS total_rows,\n"
        "       COUNT(bonus) AS non_null_bonus\n"
        "FROM employees\n"
        "GROUP BY dept ORDER BY total_rows DESC;"
    ))
    q_lines = "".join(
        f'<div data-rev="{0.06 + i * 0.06:.2f}" style="display:flex;gap:12px;font:700 21px/1.45 Consolas,monospace">'
        f'<span style="color:#475569;width:24px;text-align:right">{i+1}</span>'
        f'<span style="color:#E2E8F0;flex:1">{hl_fn(ln)}</span></div>'
        for i, ln in enumerate(query.splitlines()[:6])
    )
    rows = [r for r in (vd.get("rows") or []) if isinstance(r, dict)][:4]
    if not rows:
        rows = [
            {"id": "1", "k": "IT", "v": "55000", "status": "pass"},
            {"id": "2", "k": "SALES", "v": "48000", "status": "pass"},
            {"id": "3", "k": "HR", "v": "NULL", "status": "drop"},
        ]
    tr_html = "".join(
        f'<tr data-rev="{0.38 + i * 0.08:.2f}" style="background:{"rgba(244,63,94,0.14)" if str(r.get("status","")).lower() in ("drop","null","fail") else ("rgba(15,32,64,0.85)" if i%2==0 else "rgba(10,22,46,0.9)")}">'
        f'<td style="padding:10px 14px;border-bottom:1px solid #1E3556;color:#94A3B8">{esc(r.get("id", i+1))}</td>'
        f'<td style="padding:10px 14px;border-bottom:1px solid #1E3556;color:#F8FAFC;font-weight:800">{esc(r.get("k",""))}</td>'
        f'<td style="padding:10px 14px;border-bottom:1px solid #1E3556;color:{"#FDA4AF" if "null" in str(r.get("v","")).lower() else "#34D399"};font-weight:900">{esc(r.get("v",""))}</td>'
        f'</tr>'
        for i, r in enumerate(rows)
    )
    callout_html = render_callout_overlay(vd, acc, esc)
    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:12px">
      <div class="ed" data-rev="0.04" style="flex:0 0 auto">
        <div class="edbar">
          <span>🗄️ worksheet_01.sql</span>
          <span style="padding:5px 14px;border-radius:8px;background:#10B981;color:#03150E;font-weight:900">▶ RUN (0.4ms)</span>
        </div>
        <div style="padding:14px 16px;display:flex;flex-direction:column;gap:4px">{q_lines}</div>
      </div>
      <div data-rev="0.32" style="flex:1 1 0;min-height:0;background:#071224;border:1.8px solid rgba(56,189,248,0.4);border-radius:16px;overflow:hidden;display:flex;flex-direction:column">
        <div style="padding:10px 16px;background:#0A1830;border-bottom:1.5px solid #1E3556;font:800 17px Consolas,monospace;color:{acc};display:flex;justify-content:space-between">
          <span>RESULT GRID ({len(rows)} rows)</span><span style="color:#6EE7B7">✓ QUERY SUCCEEDED</span>
        </div>
        <table style="width:100%;border-collapse:collapse;font:700 20px Consolas,monospace">
          <thead><tr style="background:#0C1D3A;color:#BAE6FD;text-align:left">
            <th style="padding:10px 14px;border-bottom:1.5px solid #234066">#</th>
            <th style="padding:10px 14px;border-bottom:1.5px solid #234066">{esc(vd.get("left_label") or "KEY / ENTITY")}</th>
            <th style="padding:10px 14px;border-bottom:1.5px solid #234066">{esc(vd.get("right_label") or "VALUE / METRIC")}</th>
          </tr></thead>
          <tbody>{tr_html}</tbody>
        </table>
      </div>
      {callout_html}
    </div>"""


def _cloud_console_panel(vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    rows = [r for r in (vd.get("rows") or []) if isinstance(r, dict)][:4]
    if not rows:
        rows = [
            {"id": "01", "k": "Auto-Scaling (HPA)", "v": "ENABLED ✓", "status": "pass"},
            {"id": "02", "k": "Cross-Region CRR", "v": "ACTIVE ✓", "status": "pass"},
            {"id": "03", "k": "Public S3 Access", "v": "BLOCKED ✓", "status": "drop"},
            {"id": "04", "k": "KMS Rotation", "v": "90 DAYS", "status": "pass"},
        ]
    cards = []
    for i, r in enumerate(rows):
        bad = str(r.get("status", "")).lower() in ("drop", "fail")
        pill_bg = "rgba(244,63,94,0.22)" if bad else "rgba(16,185,129,0.22)"
        pill_c = "#FDA4AF" if bad else "#34D399"
        cards.append(
            f'<div data-rev="{0.14 + i * 0.11:.2f}" style="display:flex;justify-content:space-between;align-items:center;'
            f'padding:16px 18px;border-radius:14px;background:#0B1C38;border:1.8px solid {"#FBBF24" if i==1 else "#1E3A5F"}">'
            f'<div><div style="font:800 21px Segoe UI,sans-serif;color:#F8FAFC">{esc(r.get("k",""))}</div>'
            f'<div style="font:700 15px Consolas,monospace;color:#64748B;margin-top:3px">CONTROL PLANE POLICY #{i+1}</div></div>'
            f'<span style="padding:7px 14px;border-radius:999px;background:{pill_bg};border:1.5px solid {pill_c};color:{pill_c};font:900 17px Consolas,monospace">{esc(r.get("v",""))}</span>'
            f'</div>'
        )
    callout_html = render_callout_overlay(vd, acc, esc, force_default="Focus: Toggle policy before deploying to Production!")
    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:12px">
      <div data-rev="0.04" style="flex:1 1 0;min-height:0;background:#061022;border:2px solid #234066;border-radius:18px;display:flex;flex-direction:column;overflow:hidden">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 18px;background:#0A1833;border-bottom:1.5px solid #1E3556">
          <span style="font:900 19px Consolas,monospace;color:#FBBF24">☁ CLOUD CONTROL PLANE • {esc(vd.get("source_label") or "PROD-US-EAST-1")}</span>
          <span style="padding:5px 12px;border-radius:8px;background:#10B981;color:#03150E;font:900 15px Consolas,monospace">APPLY CHANGES ✓</span>
        </div>
        <div style="flex:1 1 0;padding:16px;display:flex;flex-direction:column;justify-content:space-evenly;gap:10px">
          {"".join(cards)}
        </div>
      </div>
      {callout_html}
    </div>"""


def _diff_viewer_panel(vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    wrong = [ln for ln in str(vd.get("trap_wrong") or "cur.execute(f\"SELECT * FROM users WHERE id={uid}\")\nopen('data.txt', 'w')").splitlines() if ln.strip()][:4]
    right = [ln for ln in str(vd.get("trap_right") or "cur.execute(\"SELECT * FROM users WHERE id=%s\", (uid,))\nwith open('data.txt', 'a') as f:").splitlines() if ln.strip()][:4]

    rem_html = "".join(
        f'<div data-rev="{0.10 + i * 0.08:.2f}" style="display:flex;gap:12px;padding:10px 14px;background:rgba(244,63,94,0.18);border-left:5px solid #F43F5E;border-radius:8px;font:700 20px Consolas,monospace;color:#FECDD3">'
        f'<span style="color:#F43F5E;font-weight:900">-</span><span>{esc(ln)}</span></div>'
        for i, ln in enumerate(wrong)
    )
    add_html = "".join(
        f'<div data-rev="{0.34 + i * 0.08:.2f}" style="display:flex;gap:12px;padding:10px 14px;background:rgba(16,185,129,0.18);border-left:5px solid #10B981;border-radius:8px;font:700 20px Consolas,monospace;color:#A7F3D0">'
        f'<span style="color:#10B981;font-weight:900">+</span><span>{esc(ln)}</span></div>'
        for i, ln in enumerate(right)
    )
    callout_html = render_callout_overlay(vd, acc, esc, force_default="Green diff eliminates silent bugs & security risks!")
    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:12px">
      <div data-rev="0.04" style="flex:1 1 0;min-height:0;background:#071122;border:2px solid #234066;border-radius:18px;display:flex;flex-direction:column;overflow:hidden">
        <div class="edbar">
          <span>⇄ DIFF VIEWER &nbsp; {esc(vd.get("filename") or "patch.diff")}</span>
          <span style="color:#34D399">-{len(wrong)} &nbsp; +{len(right)}</span>
        </div>
        <div style="flex:1 1 0;padding:16px;display:flex;flex-direction:column;justify-content:space-evenly;gap:12px">
          <div style="display:flex;flex-direction:column;gap:6px">
            <div style="font:900 16px Consolas,monospace;color:#FDA4AF">✕ BEFORE (BUGGY / SLOW)</div>
            {rem_html}
          </div>
          <div style="display:flex;flex-direction:column;gap:6px">
            <div style="font:900 16px Consolas,monospace;color:#6EE7B7">✓ AFTER (FIXED / OPTIMAL)</div>
            {add_html}
          </div>
        </div>
      </div>
      {callout_html}
    </div>"""


def _agent_trace_panel(vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    slabs = [str(s) for s in (vd.get("slabs") or []) if str(s).strip()]
    thought = slabs[0] if len(slabs) > 0 else "Need real DB row count before answering user."
    obs = slabs[2] if len(slabs) > 2 else "Query returned 3 non-NULL rows in 0.4ms ✓"
    final_ans = slabs[3] if len(slabs) > 3 else "Grounded answer generated with zero hallucination."
    tool_json = str(vd.get("code") or json.dumps({"tool": "run_sql", "args": {"table": "employees", "limit": 5}}, indent=2))

    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;justify-content:space-evenly;gap:10px">
      <div data-rev="0.08" style="padding:14px 18px;border-radius:14px;background:rgba(168,85,247,0.16);border:2px solid #A855F7">
        <div style="font:900 16px Consolas,monospace;color:#D8B4FE;margin-bottom:4px">🧠 1. AGENT THOUGHT</div>
        <div style="font:700 20px Segoe UI,sans-serif;color:#F8FAFC">{esc(thought)}</div>
      </div>
      <div data-rev="0.24" style="padding:14px 18px;border-radius:14px;background:#071224;border:2px solid #22D3EE">
        <div style="font:900 16px Consolas,monospace;color:#67E8F9;margin-bottom:6px">🔧 2. MCP TOOL CALL (JSON)</div>
        <pre style="font:700 18px/1.35 Consolas,monospace;color:#BAE6FD;white-space:pre-wrap;margin:0">{esc(tool_json[:180])}</pre>
      </div>
      <div data-rev="0.42" style="padding:14px 18px;border-radius:14px;background:rgba(16,185,129,0.16);border:2px solid #10B981">
        <div style="font:900 16px Consolas,monospace;color:#6EE7B7;margin-bottom:4px">👁 3. OBSERVATION</div>
        <div style="font:700 20px Consolas,monospace;color:#A7F3D0">{esc(obs)}</div>
      </div>
      <div data-rev="0.58" style="padding:12px 18px;border-radius:14px;background:rgba(251,191,36,0.14);border:2px solid #FBBF24">
        <div style="font:900 16px Consolas,monospace;color:#FDE68A;margin-bottom:4px">✅ 4. VERIFIED OUTPUT</div>
        <div style="font:800 19px Segoe UI,sans-serif;color:#FEF3C7">{esc(final_ans)}</div>
      </div>
    </div>"""


def _focus_callout_spotlight(vd: Dict[str, Any], acc: str, esc: Callable[[Any], str]) -> str:
    slabs = [str(s) for s in (vd.get("slabs") or ["Target Element Isolated", "Zoom & Highlight Applied ✓"])][:3]
    callout_html = render_callout_overlay(vd, acc, esc, force_default=slabs[1] if len(slabs) > 1 else "Look at this exact mechanism!")
    return f"""
    <div style="flex:1 1 0;min-height:0;display:flex;flex-direction:column;justify-content:center;gap:18px">
      <div data-rev="0.10" style="padding:26px 24px;border-radius:22px;background:#081730;border:3px solid #FBBF24;box-shadow:0 0 28px rgba(251,191,36,0.22);text-align:center">
        <div style="font:900 18px Consolas,monospace;color:#FBBF24;letter-spacing:2px;margin-bottom:10px">🎯 SPOTLIGHT ZOOM TARGET</div>
        <div style="font:900 32px/1.25 Consolas,monospace;color:#FFFFFF">{esc(slabs[0][:40])}</div>
      </div>
      {callout_html}
    </div>"""


def render_ui_panel_archetype(
    arch: str,
    vd: Dict[str, Any],
    acc: str,
    esc: Callable[[Any], str],
    hl_fn: Callable[[str], str],
) -> Optional[str]:
    """Dispatch all 7 interactive UI Workbench panels cleanly; returns None otherwise."""
    if arch == "ui_ide_editor_focus":
        return _ide_editor_panel(vd, acc, esc, hl_fn)
    if arch == "ui_terminal_cli_runner":
        return _terminal_cli_panel(vd, acc, esc)
    if arch == "ui_sql_worksheet_grid":
        return _sql_worksheet_grid_panel(vd, acc, esc, hl_fn)
    if arch == "ui_cloud_console_dashboard":
        return _cloud_console_panel(vd, acc, esc)
    if arch == "ui_diff_before_after_panel":
        return _diff_viewer_panel(vd, acc, esc)
    if arch == "ui_agent_trace_inspector":
        return _agent_trace_panel(vd, acc, esc)
    if arch == "ui_focus_callout_spotlight":
        return _focus_callout_spotlight(vd, acc, esc)
    return None
