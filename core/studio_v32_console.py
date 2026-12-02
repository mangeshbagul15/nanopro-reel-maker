"""
Studio V32 — Official Console & Product Walkthrough Simulator.
Simulates authentic, non-destructive walkthrough tutorials inside official product UIs:
  - AWS Management Console (Glue / S3 / Lambda / IAM)
  - Snowflake Snowsight (SQL Worksheet / DB / Schema / Warehouse / Results Grid)
  - Apache Airflow UI (DAG Schedule Cron Add/Modify/Remove · Toggle · Task Graph · Alert Toast)
  - Oracle Cloud / SQL Developer Web (Source Extraction & Wallet Settings)
  - Antigravity / AI IDE Workspace (New Feature Discovery, Settings Toggles, Prompts & Tool Run)
  - Databricks / GCP BigQuery / GitHub Actions / General SaaS Console

Supports live character-by-character typing, dropdown selection, toggle switch flipping,
button click ripples with exact mouse targeting, V/H scrollbars, and notification alert toasts.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, GEMINI_API_KEY, GROQ_API_KEY, OUTPUT_DIR, VIDEO_FPS
from core.svg_engine import fetch_iconify_svg_data_uri
from core.tone_engine import get_tone_profile

CONSOLE_V32_MODE = "v32_official_console"

_PLATFORM_SKINS: Dict[str, Dict[str, Any]] = {
    "aws": {
        "brand": "AWS Glue Studio",
        "domain": "us-east-1.console.aws.amazon.com/gluestudio/home",
        "header_bg": "#232F3E",
        "sidebar_bg": "#1B2430",
        "page_bg": "#0F141A",
        "card_bg": "#161E27",
        "border": "#2E3B4E",
        "accent": "#FF9900",
        "btn_bg": "#FF9900",
        "btn_fg": "#0F141A",
        "icon": "aws",
        "badge": "us-east-1 · Production",
        "default_nav": ["Visual ETL", "Script Editor", "Job Details", "Runs & Logs", "Data Catalog"],
    },
    "snowflake": {
        "brand": "Snowflake Snowsight",
        "domain": "app.snowflake.com/prod-org/analytics/#/workspaces",
        "header_bg": "#0E1C2F",
        "sidebar_bg": "#0B1626",
        "page_bg": "#0D1520",
        "card_bg": "#132033",
        "border": "#23395B",
        "accent": "#29B5E8",
        "btn_bg": "#29B5E8",
        "btn_fg": "#061424",
        "icon": "snowflake",
        "badge": "COMPUTE_WH · SYSADMIN",
        "default_nav": ["Worksheets", "Databases", "Schemas", "Warehouse", "Query History"],
    },
    "airflow": {
        "brand": "Apache Airflow",
        "domain": "airflow.data-platform.internal/dags/etl_pipeline/grid",
        "header_bg": "#0C2133",
        "sidebar_bg": "#091A28",
        "page_bg": "#0B131E",
        "card_bg": "#111D2C",
        "border": "#1F3B57",
        "accent": "#01CEE1",
        "btn_bg": "#059669",
        "btn_fg": "#FFFFFF",
        "icon": "airflow",
        "badge": "Scheduler Healthy · v2.10",
        "default_nav": ["DAGs", "Grid & Graph", "Schedule Config", "Variables", "Alert Callbacks"],
    },
    "oracle": {
        "brand": "Oracle SQL Developer",
        "domain": "cloud.oracle.com/db/autonomous/sql-worksheet",
        "header_bg": "#2B1412",
        "sidebar_bg": "#1F100F",
        "page_bg": "#120D0D",
        "card_bg": "#1C1414",
        "border": "#4A2724",
        "accent": "#F80000",
        "btn_bg": "#C74634",
        "btn_fg": "#FFFFFF",
        "icon": "sql",
        "badge": "ORCL_PROD · Read-Only CDC",
        "default_nav": ["Connections", "Tables & Views", "Extract Query", "Wallet TLS", "Export Log"],
    },
    "antigravity": {
        "brand": "Google Antigravity",
        "domain": "antigravity.google/workspace/features",
        "header_bg": "#141824",
        "sidebar_bg": "#10131C",
        "page_bg": "#0C0F17",
        "card_bg": "#151A26",
        "border": "#2A344B",
        "accent": "#60A5FA",
        "btn_bg": "#3B82F6",
        "btn_fg": "#FFFFFF",
        "icon": "gemini",
        "badge": "v2.5 · Agent Mode",
        "default_nav": ["Features", "Agents & Skills", "MCP Servers", "Settings", "Run Output"],
    },
    "gcp": {
        "brand": "Google Cloud BigQuery",
        "domain": "console.cloud.google.com/bigquery?project=prod-analytics",
        "header_bg": "#172133",
        "sidebar_bg": "#111827",
        "page_bg": "#0D131F",
        "card_bg": "#151E2E",
        "border": "#2B3B55",
        "accent": "#4285F4",
        "btn_bg": "#4285F4",
        "btn_fg": "#FFFFFF",
        "icon": "gcp",
        "badge": "prod-analytics",
        "default_nav": ["SQL Studio", "Explorer", "Transfers", "Scheduled Queries", "Monitoring"],
    },
    "databricks": {
        "brand": "Databricks Lakehouse",
        "domain": "adb-928410.azuredatabricks.net/explore/data",
        "header_bg": "#1F1716",
        "sidebar_bg": "#161110",
        "page_bg": "#0F0D0D",
        "card_bg": "#1A1615",
        "border": "#3B2D2B",
        "accent": "#FF3621",
        "btn_bg": "#FF3621",
        "btn_fg": "#FFFFFF",
        "icon": "databricks",
        "badge": "Unity Catalog · DBR 15",
        "default_nav": ["Workspace", "Catalog", "Workflows", "Delta Live", "SQL Editor"],
    },
}


def _highlight_snippet(line: str) -> str:
    esc = html.escape(str(line or ""))
    if not esc.strip():
        return "&nbsp;"
    # Highlight SQL/Python keywords & strings cleanly inside console script card
    esc = re.sub(
        r"('(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\")",
        r'<span class="c-str">\1</span>',
        esc,
    )
    esc = re.sub(
        r"\b(SELECT|FROM|WHERE|JOIN|CREATE|OR|REPLACE|SCHEMA|TABLE|INTO|VALUES|GRANT|WITH|SCHEDULE|CRON|IMPORT|DEF|RETURN|IF|ELSE|ON|USING|AS)\b",
        r'<span class="c-kw">\1</span>',
        esc,
        flags=re.IGNORECASE,
    )
    return esc


def _build_console_html(
    scene: Dict[str, Any],
    width: int,
    height: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    raw_wm = str(vd.get("watermark") or DEFAULT_WATERMARK).strip() or DEFAULT_WATERMARK
    wm_html = (
        f'<span class="at">@</span>{html.escape(raw_wm[1:])}'
        if raw_wm.startswith("@")
        else html.escape(raw_wm)
    )

    plat_key = str(vd.get("platform") or "aws").strip().lower()
    if plat_key not in _PLATFORM_SKINS:
        plat_key = "aws"
    skin = dict(_PLATFORM_SKINS[plat_key])
    accent_hex = skin["accent"]
    logo_uri = fetch_iconify_svg_data_uri(skin["icon"], tint_hex=accent_hex, timeout_s=1.8)

    h_white = html.escape(str(vd.get("headline_white") or skin["brand"]))
    h_accent = html.escape(str(vd.get("headline_accent") or "Live Walkthrough"))

    brand_name = html.escape(str(vd.get("brand_label") or skin["brand"]))
    domain_url = html.escape(str(vd.get("url") or skin["domain"]))
    badge_txt = html.escape(str(vd.get("env_badge") or skin["badge"]))
    panel_title = html.escape(str(vd.get("panel_title") or "Configuration & Script"))

    nav_items = list(vd.get("nav_items") or skin["default_nav"])[:5]
    active_nav = str(vd.get("active_nav") or (nav_items[1] if len(nav_items) > 1 else nav_items[0]))
    nav_html = "".join(
        f'<div class="nav-item{" active" if str(item).lower() == active_nav.lower() else ""}">{html.escape(str(item))}</div>'
        for item in nav_items
    )

    # Interactive UI Settings (Inputs, Select Dropdowns, Toggles with live state changes!)
    raw_fields = list(vd.get("settings_fields") or [])[:4]
    fields_html_parts: List[str] = []
    js_fields_state: List[Dict[str, Any]] = []
    for f_idx, fld in enumerate(raw_fields):
        if not isinstance(fld, dict):
            continue
        f_kind = str(fld.get("kind") or "input").lower()
        f_label = html.escape(str(fld.get("label") or f"Setting {f_idx + 1}"))
        f_val = str(fld.get("value") or "")
        f_p = float(fld.get("p", 0.14 + f_idx * 0.14))
        fid = f"fld_{f_idx}"
        if f_kind == "toggle":
            start_on = bool(fld.get("start_on", False))
            end_on = bool(fld.get("end_on", True))
            on_txt = html.escape(str(fld.get("on_label") or "ENABLED"))
            off_txt = html.escape(str(fld.get("off_label") or "PAUSED"))
            fields_html_parts.append(
                f'<div class="f-card" id="{fid}">'
                f'  <span class="f-lbl">{f_label}</span>'
                f'  <div class="f-toggle{" on" if start_on else ""}" id="{fid}_ctrl">'
                f'    <span class="tg-pill"></span>'
                f'    <span class="tg-txt" id="{fid}_txt">{on_txt if start_on else off_txt}</span>'
                f'  </div>'
                f'</div>'
            )
            js_fields_state.append({
                "id": fid, "kind": "toggle", "p": f_p,
                "start_on": start_on, "end_on": end_on,
                "on_label": str(fld.get("on_label") or "ENABLED"),
                "off_label": str(fld.get("off_label") or "PAUSED"),
            })
        elif f_kind == "select":
            before_val = str(fld.get("before_value") or f_val)
            fields_html_parts.append(
                f'<div class="f-card" id="{fid}">'
                f'  <span class="f-lbl">{f_label}</span>'
                f'  <div class="f-select" id="{fid}_ctrl"><span id="{fid}_txt">{html.escape(before_val)}</span><span class="sel-caret">▾</span></div>'
                f'</div>'
            )
            js_fields_state.append({
                "id": fid, "kind": "select", "p": f_p,
                "before_value": before_val, "value": f_val,
            })
        else:
            typed_flag = bool(fld.get("animate_type", True))
            init_show = "" if typed_flag else html.escape(f_val)
            fields_html_parts.append(
                f'<div class="f-card" id="{fid}">'
                f'  <span class="f-lbl">{f_label}</span>'
                f'  <div class="f-input" id="{fid}_ctrl"><span id="{fid}_txt">{init_show}</span><span class="type-caret" id="{fid}_caret">|</span></div>'
                f'</div>'
            )
            js_fields_state.append({
                "id": fid, "kind": "input", "p": f_p,
                "value": f_val, "animate_type": typed_flag,
            })

    code_lines = [str(x) for x in (vd.get("code_lines") or [])][:10]
    code_html = ""
    if code_lines:
        rows_c = "".join(
            f'<div class="c-row" id="cline_{ci + 1}"><span class="c-ln">{ci + 1:02d}</span><span class="c-code">{_highlight_snippet(ln)}</span></div>'
            for ci, ln in enumerate(code_lines)
        )
        code_title = html.escape(str(vd.get("code_title") or "Script / Query"))
        code_html = (
            f'<div class="code-card" id="codeCard">'
            f'  <div class="code-hdr"><span>{code_title}</span><span class="code-tag">LIVE EDITOR</span></div>'
            f'  <div class="code-scroll" id="codeScroll">{rows_c}</div>'
            f'</div>'
        )

    action_label = html.escape(str(vd.get("action_btn") or "▶ Save & Run"))
    action_p = float(vd.get("action_p", 0.56))

    # Verified Output Table / Run Status / Airflow Task Pipeline Strip
    drawer = dict(vd.get("output_drawer") or {})
    d_title = html.escape(str(drawer.get("title") or "EXECUTION OUTPUT"))
    d_badge = html.escape(str(drawer.get("metric") or "SUCCEEDED ✓"))
    d_open_p = float(drawer.get("open_p", min(0.68, action_p + 0.05)))
    d_mode = str(drawer.get("mode") or "table").lower()

    if d_mode == "dag_tasks":
        tasks = list(drawer.get("tasks") or [
            {"name": "oracle_extract", "state": "success"},
            {"name": "aws_glue_etl", "state": "success"},
            {"name": "snowflake_load", "state": "success"},
            {"name": "slack_alert", "state": "success"},
        ])[:5]
        task_pills = "".join(
            f'<div class="dag-task drawer-row" data-p="{min(0.88, d_open_p + 0.04 + ti * 0.07):.2f}">'
            f'  <span class="dt-dot">✓</span><span class="dt-name">{html.escape(str(tk.get("name") or "task"))}</span>'
            f'  <span class="dt-st">{html.escape(str(tk.get("state") or "success").upper())}</span>'
            f'</div>'
            for ti, tk in enumerate(tasks)
        )
        out_inner = f'<div class="dag-row">{task_pills}</div>'
    elif d_mode == "table":
        tbl = dict(drawer.get("table") or {})
        hdrs = [html.escape(str(h)) for h in (tbl.get("headers") or ["stage", "status", "rows"])[:5]]
        trows = list(tbl.get("rows") or [["PROD.ORDERS", "SYNCED", "12,480"], ["PROD.USERS", "SYNCED", "4,120"]])[:6]
        th_s = "".join(f"<th>{h}</th>" for h in hdrs)
        tr_s = "".join(
            f'<tr class="drawer-row" data-p="{min(0.88, d_open_p + 0.04 + ri * 0.06):.2f}">'
            + "".join(f"<td>{html.escape(str(c))}</td>" for c in list(rw)[:len(hdrs)])
            + "</tr>"
            for ri, rw in enumerate(trows)
        )
        out_inner = f'<div class="out-scroll" id="outScroll"><table class="con-tbl"><thead><tr>{th_s}</tr></thead><tbody>{tr_s}</tbody></table></div>'
    else:
        tlines = [str(l) for l in (drawer.get("lines") or ["✓ Job applied successfully", "✓ Pipeline verification complete"])][:6]
        out_inner = '<div class="out-scroll" id="outScroll">' + "".join(
            f'<div class="out-ln drawer-row" data-p="{min(0.88, d_open_p + 0.04 + li * 0.06):.2f}">{html.escape(ln)}</div>'
            for li, ln in enumerate(tlines)
        ) + "</div>"

    toast_txt = html.escape(str(vd.get("notification_toast") or "").strip())
    is_wide = width > height
    sc = min(width, height) / 1080.0
    pad_x = int((28 if not is_wide else 64) * sc)
    hl_px = int((44 if not is_wide else 34) * sc)

    # Interactive steps timeline for cursor trajectory
    steps = list(vd.get("console_steps") or [])
    if not steps:
        for idx_s, jf in enumerate(js_fields_state):
            steps.append({"target": jf["id"], "p": jf["p"], "click": True})
        if code_lines and not js_fields_state:
            steps.append({"target": "codeCard", "p": 0.22, "click": True})
        steps.append({"target": "actionBtn", "p": action_p, "click": True})
        if toast_txt:
            steps.append({"target": "toastBanner", "p": min(0.90, d_open_p + 0.14), "click": False})

    state_json = json.dumps({
        "fields": js_fields_state,
        "steps": steps,
        "action_p": action_p,
        "drawer_open_p": d_open_p,
        "has_toast": bool(toast_txt),
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: radial-gradient(circle at 50% 10%, {accent_hex}1E 0%, #090C14 55%, #04060B 100%);
    color: #F8FAFC;
    font-family: "Inter", "Segoe UI", "Nirmala UI", sans-serif;
  }}
  .root {{
    position: relative; width: 100%; height: 100%;
    display: flex; flex-direction: column;
    padding: {int(24*sc)}px {pad_x}px {int(26*sc)}px;
    gap: {int(12*sc)}px;
  }}
  .top-row {{ display: flex; align-items: center; justify-content: flex-start; }}
  .wm-pill {{
    padding: {int(7*sc)}px {int(18*sc)}px; border-radius: 999px;
    background: rgba(15,23,42,0.92); border: 1.5px solid rgba(148,163,184,0.30);
    font-size: {int(21*sc)}px; font-weight: 800; color: #FFFFFF;
  }}
  .wm-pill .at {{ color: #FB923C; }}
  .headline {{
    text-align: center; font-size: {hl_px}px; font-weight: 900; line-height: 1.12;
    color: #FFFFFF; text-shadow: 0 4px 18px rgba(0,0,0,0.65);
  }}
  .headline .acc {{ color: {accent_hex}; }}

  /* Real Official Console Browser Shell */
  .browser-shell {{
    flex: 1; min-height: 0; display: flex; flex-direction: column;
    background: {skin["page_bg"]};
    border: 2px solid {skin["border"]};
    border-radius: {int(18*sc)}px; overflow: hidden;
    box-shadow: 0 24px 70px rgba(0,0,0,0.78), 0 0 36px {accent_hex}18;
  }}
  .browser-bar {{
    display: flex; align-items: center; gap: 12px;
    padding: {int(10*sc)}px {int(16*sc)}px;
    background: #0A0D14; border-bottom: 1px solid {skin["border"]};
  }}
  .win-dots {{ display: flex; gap: 7px; flex-shrink: 0; }}
  .wdot {{ width: {int(12*sc)}px; height: {int(12*sc)}px; border-radius: 50%; }}
  .url-pill {{
    flex: 1; display: flex; align-items: center; gap: 8px;
    padding: {int(6*sc)}px {int(14*sc)}px; border-radius: 9px;
    background: #131926; border: 1px solid #263147;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: {int(16*sc)}px; color: #94A3B8; white-space: nowrap; overflow: hidden;
  }}
  .url-lock {{ color: #34D399; font-size: {int(15*sc)}px; }}

  /* Official Product Navbar */
  .prod-header {{
    display: flex; align-items: center; justify-content: space-between;
    padding: {int(12*sc)}px {int(18*sc)}px;
    background: {skin["header_bg"]}; border-bottom: 1.5px solid {skin["border"]};
  }}
  .prod-brand {{
    display: flex; align-items: center; gap: 10px;
    font-size: {int(22*sc)}px; font-weight: 900; color: #FFFFFF;
  }}
  .prod-logo {{ width: {int(30*sc)}px; height: {int(30*sc)}px; object-fit: contain; }}
  .prod-badge {{
    padding: {int(5*sc)}px {int(12*sc)}px; border-radius: 8px;
    background: rgba(255,255,255,0.08); border: 1px solid {accent_hex}66;
    font-family: "Cascadia Code", monospace;
    font-size: {int(15*sc)}px; font-weight: 700; color: {accent_hex};
  }}

  /* Console Body: Optional Left Nav + Main Workspace */
  .console-body {{
    flex: 1; min-height: 0; display: flex; overflow: hidden;
  }}
  .left-nav {{
    width: {int((175 if not is_wide else 235)*sc)}px; flex-shrink: 0;
    background: {skin["sidebar_bg"]}; border-right: 1px solid {skin["border"]};
    padding: {int(14*sc)}px {int(8*sc)}px;
    display: flex; flex-direction: column; gap: {int(8*sc)}px;
  }}
  .nav-item {{
    padding: {int(10*sc)}px {int(10*sc)}px; border-radius: 8px;
    font-size: {int(17*sc)}px; font-weight: 700; color: #94A3B8;
    border-left: 3px solid transparent;
  }}
  .nav-item.active {{
    background: {accent_hex}22; color: #FFFFFF; border-left-color: {accent_hex};
  }}
  .main-pane {{
    flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: flex-start;
    padding: {int(18*sc)}px {int(18*sc)}px; gap: {int(16*sc)}px;
    overflow: hidden;
  }}
  .pane-top {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
  }}
  .pane-title {{
    font-size: {int(24*sc)}px; font-weight: 900; color: #F8FAFC;
  }}
  .action-btn {{
    padding: {int(10*sc)}px {int(20*sc)}px; border-radius: 9px;
    background: {skin["btn_bg"]}; color: {skin["btn_fg"]};
    font-size: {int(19*sc)}px; font-weight: 900; flex-shrink: 0;
    box-shadow: 0 4px 14px rgba(0,0,0,0.35);
    transition: transform 0.12s ease;
  }}
  .action-btn.clicked {{
    transform: scale(0.95);
    box-shadow: 0 0 26px {accent_hex};
    outline: 3px solid #FFFFFF;
  }}

  /* Settings Cards (Inputs / Dropdowns / Toggle Switches) */
  .fields-grid {{
    display: flex; flex-direction: column; gap: {int(9*sc)}px;
  }}
  .f-card {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: {int(11*sc)}px {int(14*sc)}px; border-radius: 10px;
    background: {skin["card_bg"]}; border: 1.5px solid {skin["border"]};
  }}
  .f-card.active-fld {{
    border-color: {accent_hex}; box-shadow: 0 0 18px {accent_hex}28;
  }}
  .f-lbl {{
    font-size: {int(18*sc)}px; font-weight: 700; color: #CBD5E1; flex-shrink: 0;
  }}
  .f-input, .f-select {{
    flex: 1; max-width: {int(460*sc)}px;
    padding: {int(7*sc)}px {int(12*sc)}px; border-radius: 7px;
    background: #0A0E17; border: 1.4px solid #334155;
    font-family: "Cascadia Code", monospace;
    font-size: {int(18*sc)}px; font-weight: 700; color: #F8FAFC;
    display: flex; align-items: center; justify-content: space-between;
    overflow: hidden; white-space: nowrap;
  }}
  .type-caret {{ color: {accent_hex}; font-weight: 900; margin-left: 2px; }}
  .sel-caret {{ color: {accent_hex}; font-size: {int(16*sc)}px; margin-left: 8px; }}
  .f-toggle {{
    display: inline-flex; align-items: center; gap: 9px;
    padding: {int(5*sc)}px {int(12*sc)}px; border-radius: 999px;
    background: #1E293B; border: 1.5px solid #475569;
  }}
  .f-toggle.on {{
    background: rgba(52,211,153,0.18); border-color: #34D399;
  }}
  .tg-pill {{
    width: {int(16*sc)}px; height: {int(16*sc)}px; border-radius: 50%;
    background: #94A3B8;
  }}
  .f-toggle.on .tg-pill {{ background: #34D399; box-shadow: 0 0 10px #34D399; }}
  .tg-txt {{ font-size: {int(16*sc)}px; font-weight: 900; color: #F8FAFC; }}

  /* Embedded Code / Script Card */
  .code-card {{
    flex: 0 1 auto; display: flex; flex-direction: column;
    background: #0B1018; border: 1.5px solid {skin["border"]}; border-radius: 12px;
    overflow: hidden;
  }}
  .code-hdr {{
    display: flex; align-items: center; justify-content: space-between;
    padding: {int(9*sc)}px {int(14*sc)}px; background: #141B29;
    border-bottom: 1px solid {skin["border"]};
    font-size: {int(17*sc)}px; font-weight: 800; color: #E2E8F0;
  }}
  .code-tag {{ color: {accent_hex}; font-family: "Cascadia Code", monospace; font-size: {int(14*sc)}px; }}
  .code-scroll {{
    overflow: auto; max-height: {int((380 if not is_wide else 220)*sc)}px;
    padding: {int(14*sc)}px {int(14*sc)}px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: {int(22*sc)}px; line-height: 1.5;
  }}
  .c-row {{ display: flex; gap: 10px; white-space: pre-wrap; word-break: break-word; padding: 4px 4px; }}
  .c-ln {{ color: #64748B; min-width: 28px; text-align: right; user-select: none; flex-shrink: 0; }}
  .c-code {{ color: #E2E8F0; font-weight: 600; flex: 1; }}
  .c-kw {{ color: #C084FC; font-weight: 800; }}
  .c-str {{ color: #86EFAC; }}

  /* Output Verification Drawer / Airflow Tasks / Table */
  .output-card {{
    flex: 1 1 auto; display: flex; flex-direction: column; justify-content: flex-start; gap: {int(12*sc)}px;
    background: #080C14; border: 1.8px solid #34D399; border-radius: 12px;
    padding: {int(14*sc)}px {int(16*sc)}px;
  }}
  .out-hdr {{
    display: flex; align-items: center; justify-content: space-between;
    font-size: {int(16*sc)}px; font-weight: 900; color: #CBD5E1;
  }}
  .out-badge {{
    padding: 3px 10px; border-radius: 999px;
    background: rgba(52,211,153,0.2); border: 1.5px solid #34D399;
    color: #6EE7B7; font-size: {int(15*sc)}px; font-weight: 900;
  }}
  .out-scroll {{ overflow: auto; max-height: {int((210 if not is_wide else 140)*sc)}px; }}
  .con-tbl {{ width: 100%; border-collapse: collapse; font-family: "Cascadia Code", monospace; font-size: {int(18*sc)}px; }}
  .con-tbl th {{ text-align: left; padding: 6px 8px; color: {accent_hex}; border-bottom: 1.5px solid {accent_hex}55; }}
  .con-tbl td {{ padding: 6px 8px; color: #F8FAFC; border-bottom: 1px solid rgba(148,163,184,0.18); font-weight: 700; }}
  .out-ln {{ font-family: "Cascadia Code", monospace; font-size: {int(18*sc)}px; color: #6EE7B7; padding: 3px 0; }}
  .dag-row {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .dag-task {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 7px 11px; border-radius: 8px;
    background: rgba(16,185,129,0.16); border: 1.5px solid #10B981;
    font-family: "Cascadia Code", monospace; font-size: {int(16*sc)}px; font-weight: 800; color: #ECFDF5;
  }}
  .dt-dot {{ color: #34D399; font-weight: 900; }}
  .dt-st {{ font-size: {int(13*sc)}px; color: #6EE7B7; }}

  /* Notification Alert Toast Banner */
  .toast-banner {{
    padding: {int(10*sc)}px {int(16*sc)}px; border-radius: 10px;
    background: linear-gradient(90deg, rgba(16,185,129,0.22), rgba(56,189,248,0.18));
    border: 2px solid #34D399; color: #FFFFFF;
    font-size: {int(19*sc)}px; font-weight: 800;
    box-shadow: 0 10px 26px rgba(0,0,0,0.45);
  }}

  /* Mouse Pointer & Dual Click Ripple */
  .ripple-ring {{
    position: absolute; border-radius: 50%; pointer-events: none; z-index: 25;
    border: 4px solid {accent_hex}; background: {accent_hex}28;
    box-shadow: 0 0 24px {accent_hex}; transform: translate(-50%, -50%); opacity: 0;
  }}
  .mouse-cursor {{
    position: absolute; width: {int(44*sc)}px; height: {int(44*sc)}px; z-index: 30;
    pointer-events: none; filter: drop-shadow(0 8px 16px rgba(0,0,0,0.85));
    transform: translate(-14%, -11%);
  }}
</style>
</head>
<body>
  <div class="root">
    <div class="top-row"><div class="wm-pill">{wm_html}</div></div>
    <div class="headline">{h_white} <span class="acc">{h_accent}</span></div>

    <div class="browser-shell" id="browserShell">
      <div class="browser-bar">
        <div class="win-dots">
          <div class="wdot" style="background:#FF5F56"></div>
          <div class="wdot" style="background:#FFBD2E"></div>
          <div class="wdot" style="background:#27C93F"></div>
        </div>
        <div class="url-pill"><span class="url-lock">🔒</span><span>{domain_url}</span></div>
      </div>

      <div class="prod-header">
        <div class="prod-brand">
          {f'<img class="prod-logo" src="{logo_uri}"/>' if logo_uri else ''}
          <span>{brand_name}</span>
        </div>
        <div class="prod-badge">{badge_txt}</div>
      </div>

      <div class="console-body">
        <div class="left-nav">{nav_html}</div>
        <div class="main-pane">
          <div class="pane-top">
            <div class="pane-title">{panel_title}</div>
            <div class="action-btn" id="actionBtn">{action_label}</div>
          </div>
          {f'<div class="fields-grid">{"".join(fields_html_parts)}</div>' if fields_html_parts else ''}
          {code_html}
          {f'<div class="toast-banner" id="toastBanner">{toast_txt}</div>' if toast_txt else ''}
          <div class="output-card" id="outputCard">
            <div class="out-hdr"><span>{d_title}</span><span class="out-badge">{d_badge}</span></div>
            {out_inner}
          </div>
        </div>
      </div>
    </div>
  </div>

  <div class="ripple-ring" id="ripple1"></div>
  <div class="ripple-ring" id="ripple2"></div>
  <svg class="mouse-cursor" id="mouseCursor" viewBox="0 0 28 28">
    <path d="M4 3 L22 14 L13 16 L17 24 L13.5 25.5 L9.5 17.5 L4 22 Z"
          fill="#FFFFFF" stroke="#0B1324" stroke-width="2.4" stroke-linejoin="round"/>
  </svg>

  <script>
    const STATE = {state_json};

    function getTargetXY(targetId) {{
      const sh = document.getElementById('browserShell').getBoundingClientRect();
      if (targetId === 'rest') {{
        return [sh.left + sh.width * 0.52, sh.top + sh.height * 0.25];
      }}
      const el = document.getElementById(targetId + '_ctrl') || document.getElementById(targetId);
      if (el) {{
        const r = el.getBoundingClientRect();
        return [r.left + r.width * 0.5, r.top + r.height * 0.52];
      }}
      return [sh.left + sh.width * 0.65, sh.top + sh.height * 0.35];
    }}

    window.__setStudioProgress = function(wp, lp) {{
      const p = Math.max(0, Math.min(1, Number(wp) || 0));
      const t = Math.max(0, Math.min(1, Number(lp !== undefined ? lp : p) || 0));

      // Drive live typing, dropdown selection & toggle flips!
      (STATE.fields || []).forEach(f => {{
        const card = document.getElementById(f.id);
        const ctrl = document.getElementById(f.id + '_ctrl');
        const txtEl = document.getElementById(f.id + '_txt');
        const caret = document.getElementById(f.id + '_caret');
        const fp = Number(f.p || 0.2);
        const isActive = Math.abs(t - fp) < 0.13;
        if (card) card.classList.toggle('active-fld', isActive);

        if (f.kind === 'input' && f.animate_type && txtEl) {{
          const full = String(f.value || '');
          const frac = Math.max(0, Math.min(1, (t - fp + 0.02) / 0.16));
          const chars = Math.round(full.length * frac);
          txtEl.textContent = full.slice(0, chars);
          if (caret) caret.style.opacity = (frac > 0.01 && frac < 0.99) ? '1' : '0';
        }} else if (f.kind === 'select' && txtEl) {{
          txtEl.textContent = t >= fp ? String(f.value || '') : String(f.before_value || '');
        }} else if (f.kind === 'toggle' && ctrl && txtEl) {{
          const isOn = t >= fp ? Boolean(f.end_on) : Boolean(f.start_on);
          ctrl.classList.toggle('on', isOn);
          txtEl.textContent = isOn ? f.on_label : f.off_label;
        }}
      }});

      const ab = document.getElementById('actionBtn');
      const aP = Number(STATE.action_p || 0.56);
      if (ab) ab.classList.toggle('clicked', t >= aP && t <= aP + 0.16);

      const oc = document.getElementById('outputCard');
      const dOpenP = Number(STATE.drawer_open_p || 0.60);
      const dF = Math.max(0, Math.min(1, (t - dOpenP + 0.10) / 0.16));
      if (oc) {{
        oc.style.opacity = (0.35 + 0.65 * dF).toFixed(3);
        oc.style.transform = `translateY(${{(12 * (1 - dF)).toFixed(1)}}px)`;
      }}
      document.querySelectorAll('.drawer-row').forEach(el => {{
        const dp = parseFloat(el.dataset.p || '0.62');
        const rf = Math.max(0, Math.min(1, (p - dp + 0.08) / 0.12));
        el.style.opacity = rf.toFixed(3);
      }});

      const tb = document.getElementById('toastBanner');
      if (tb) {{
        const tf = Math.max(0, Math.min(1, (t - dOpenP - 0.05) / 0.12));
        tb.style.opacity = tf.toFixed(3);
        tb.style.transform = `translateY(${{(10 * (1 - tf)).toFixed(1)}}px)`;
      }}

      // Pre-arrival smooth cursor glide + ripple click
      const steps = (STATE.steps || []).slice().sort((a, b) => Number(a.p || 0) - Number(b.p || 0));
      if (steps.length > 0) {{
        const glideDur = 0.10;
        let fromT = 'rest';
        let toT = steps[0].target;
        let segP = 1.0;
        const ni = steps.findIndex(s => t < Number(s.p || 0));
        if (ni === -1) {{
          fromT = toT = steps[steps.length - 1].target;
        }} else {{
          toT = steps[ni].target;
          fromT = ni > 0 ? steps[ni - 1].target : 'rest';
          const tp = Number(steps[ni].p || 0);
          if (t <= tp - glideDur) segP = 0.0;
          else {{
            const g = Math.max(0, Math.min(1, (t - (tp - glideDur)) / glideDur));
            segP = g < 0.5 ? 2 * g * g : 1 - Math.pow(-2 * g + 2, 2) / 2;
          }}
        }}
        const [x0, y0] = getTargetXY(fromT);
        const [x1, y1] = getTargetXY(toT);
        const cur = document.getElementById('mouseCursor');
        cur.style.left = (x0 + (x1 - x0) * segP).toFixed(1) + 'px';
        cur.style.top = (y0 + (y1 - y0) * segP).toFixed(1) + 'px';

        let clickStep = null;
        for (let i = 0; i < steps.length; i++) {{
          const s = steps[i];
          const age = t - Number(s.p || 0);
          if (s.click !== false && age >= 0 && age <= 0.34) clickStep = s;
        }}
        const r1 = document.getElementById('ripple1');
        const r2 = document.getElementById('ripple2');
        if (clickStep) {{
          const rp = (t - Number(clickStep.p || 0)) / 0.34;
          const [rx, ry] = getTargetXY(clickStep.target);
          [r1, r2].forEach((ri, idx_r) => {{
            const sz = (idx_r === 0 ? 18 : 10) + rp * (idx_r === 0 ? 96 : 56);
            ri.style.left = rx.toFixed(1) + 'px';
            ri.style.top = ry.toFixed(1) + 'px';
            ri.style.width = sz.toFixed(1) + 'px';
            ri.style.height = sz.toFixed(1) + 'px';
            ri.style.opacity = ((1 - rp) * (idx_r === 0 ? 1.0 : 0.85)).toFixed(3);
          }});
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


def render_v32_console_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
) -> Path:
    """Renders all FPS frames for Studio V32 Official Console Walkthrough scenes."""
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

    html_doc = _build_console_html(scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="wp_lp",
    ):
        return out_dir

    from PIL import Image, ImageDraw
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (12, 16, 24))
    draw = ImageDraw.Draw(img)
    draw.text((70, 120), f"{vd.get('headline_white','')} {vd.get('headline_accent','')}", fill=(248, 250, 252))
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.jpg", quality=90)
    return out_dir


def _fallback_v32_console(
    topic: str,
    watermark: str,
    tone: str,
    cta_style: str,
    cta_keyword: str,
) -> Dict[str, Any]:
    """Multi-platform authentic console walkthroughs matching Oracle, AWS Glue, Snowflake, Airflow, Antigravity & SaaS topics."""
    low = str(topic or "").lower()
    cta_note = f"Comment '{cta_keyword.strip().upper()}' 👇" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this walkthrough!"

    has_multi_etl = (
        sum(1 for k in ("oracle", "aws", "glue", "snowflake", "airflow") if k in low) >= 2
        or "pipeline" in low
    )

    if has_multi_etl or ("oracle" in low and "snowflake" in low):
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "key_tick",
                "narration": "Step 1: Oracle Cloud SQL Developer मध्ये जाऊन production orders table मधून incremental CDC extract query टेस्ट करूया.",
                "visual_data": {
                    "platform": "oracle",
                    "headline_white": "Step 1: Oracle",
                    "headline_accent": "Source Extract",
                    "panel_title": "Oracle CDC Source Settings",
                    "active_nav": "Extract Query",
                    "settings_fields": [
                        {"kind": "select", "label": "Connection Wallet", "before_value": "Choose DB...", "value": "ORCL_PROD_CDC (TLS)", "p": 0.16},
                        {"kind": "input", "label": "Watermark Col", "value": "UPDATED_AT > :last_sync", "p": 0.34, "animate_type": True},
                    ],
                    "code_title": "extract_orders.sql",
                    "code_lines": [
                        "SELECT order_id, cust_id, total_inr, updated_at",
                        "FROM HR.ORDERS_PROD",
                        "WHERE updated_at >= SYSTIMESTAMP - INTERVAL '15' MINUTE;",
                    ],
                    "action_btn": "▶ Test Extract",
                    "action_p": 0.56,
                    "output_drawer": {
                        "mode": "table", "title": "ORACLE SOURCE PREVIEW", "metric": "12,480 rows ready ✓", "open_p": 0.60,
                        "table": {"headers": ["ORDER_ID", "TOTAL_INR", "UPDATED_AT"], "rows": [["9014", "18,500", "15:20:01"], ["9015", "42,900", "15:21:14"]]},
                    },
                },
            },
            {
                "role": "problem",
                "sfx_cue": "pop_snap",
                "narration": "Step 2: आता AWS Glue Studio उघडून Python PySpark script आणि worker DPU settings सेट करूया, जे Oracle डेटा S3 वर clean करते.",
                "visual_data": {
                    "platform": "aws",
                    "headline_white": "Step 2: AWS Glue",
                    "headline_accent": "ETL Config & Code",
                    "panel_title": "Glue Job: oracle_to_s3_bronze",
                    "active_nav": "Script Editor",
                    "settings_fields": [
                        {"kind": "select", "label": "Worker Type", "before_value": "G.1X (Default)", "value": "G.2X · Auto-Scale (10 DPU)", "p": 0.16},
                        {"kind": "input", "label": "S3 Target Path", "value": "s3://lakehouse-prod/orders/", "p": 0.34, "animate_type": True},
                    ],
                    "code_title": "glue_oracle_etl.py",
                    "code_lines": [
                        "df = glueContext.read.format('jdbc').option('url', ORCL_URL).load()",
                        "clean_df = df.dropDuplicates(['order_id']).na.fill({'status':'PAID'})",
                        "clean_df.write.mode('append').parquet('s3://lakehouse-prod/orders/')",
                    ],
                    "action_btn": "▶ Save & Run Job",
                    "action_p": 0.56,
                    "output_drawer": {
                        "mode": "terminal", "title": "GLUE RUN LOGS", "metric": "SUCCEEDED · 24s ✓", "open_p": 0.60,
                        "lines": ["✓ Read 12,480 rows from ORCL_PROD", "✓ Deduplicated 14 records · Wrote Parquet to S3"],
                    },
                },
            },
            {
                "role": "solution",
                "sfx_cue": "success_chime",
                "narration": "Step 3: Snowflake Snowsight मध्ये database, schema आणि ORDERS_GOLD table तयार करून COPY INTO ने डेटा लोड करूया!",
                "visual_data": {
                    "platform": "snowflake",
                    "headline_white": "Step 3: Snowflake",
                    "headline_accent": "Schema & Load",
                    "panel_title": "ANALYTICS_DW.PROD Worksheet",
                    "active_nav": "Worksheets",
                    "settings_fields": [
                        {"kind": "select", "label": "Warehouse", "before_value": "X-SMALL", "value": "COMPUTE_WH (MEDIUM)", "p": 0.16},
                        {"kind": "toggle", "label": "Auto-Suspend", "start_on": False, "end_on": True, "on_label": "60s ON", "off_label": "OFF", "p": 0.34},
                    ],
                    "code_title": "snowflake_schema.sql",
                    "code_lines": [
                        "CREATE SCHEMA IF NOT EXISTS ANALYTICS_DW.PROD;",
                        "COPY INTO ANALYTICS_DW.PROD.ORDERS_GOLD",
                        "FROM @S3_BRONZE_STAGE/orders/ FILE_FORMAT=(TYPE=PARQUET);",
                    ],
                    "action_btn": "▶ Execute All",
                    "action_p": 0.56,
                    "output_drawer": {
                        "mode": "table", "title": "SNOWSIGHT QUERY RESULT", "metric": "12,466 rows loaded ✓", "open_p": 0.60,
                        "table": {"headers": ["file", "status", "rows_loaded"], "rows": [["part-000.parquet", "LOADED", "12,466"]]},
                    },
                },
            },
            {
                "role": "cta",
                "sfx_cue": "sticky_pop",
                "narration": f"Step 4: शेवटी Apache Airflow मध्ये Cron schedule सेट करून DAG ON करूया आणि Slack/Email alert जोडूया! {cta_note}",
                "visual_data": {
                    "platform": "airflow",
                    "headline_white": "Step 4: Airflow",
                    "headline_accent": "Schedule & Alerts",
                    "panel_title": "DAG: oracle_aws_snowflake_sync",
                    "active_nav": "Schedule Config",
                    "settings_fields": [
                        {"kind": "input", "label": "Cron Schedule", "value": "0 */2 * * *  (Every 2h)", "p": 0.16, "animate_type": True},
                        {"kind": "toggle", "label": "DAG State", "start_on": False, "end_on": True, "on_label": "ACTIVE", "off_label": "PAUSED", "p": 0.36},
                    ],
                    "action_btn": "▶ Trigger DAG",
                    "action_p": 0.56,
                    "notification_toast": "🔔 Alert Sent to #data-alerts & Ops Email: 12,466 rows synced ✓",
                    "output_drawer": {
                        "mode": "dag_tasks", "title": "AIRFLOW LIVE TASK GRAPH", "metric": "4/4 Green ✓", "open_p": 0.60,
                        "tasks": [
                            {"name": "oracle_cdc", "state": "success"},
                            {"name": "glue_etl", "state": "success"},
                            {"name": "snowflake_load", "state": "success"},
                            {"name": "slack_notify", "state": "success"},
                        ],
                    },
                },
            },
        ]
    elif "antigravity" in low:
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "key_tick",
                "narration": "Antigravity मध्ये नवीन Agent Feature वापरायला Settings उघडा, Agent Mode ON करा आणि MCP/Skills कनेक्ट करा.",
                "visual_data": {
                    "platform": "antigravity",
                    "headline_white": "Antigravity:",
                    "headline_accent": "New Feature Setup",
                    "panel_title": "Workspace Feature Settings",
                    "active_nav": "Settings",
                    "settings_fields": [
                        {"kind": "select", "label": "Model Engine", "before_value": "Standard", "value": "Gemini 3 Flash · Agentic", "p": 0.16},
                        {"kind": "toggle", "label": "Browser + Shell Subagent", "start_on": False, "end_on": True, "on_label": "ENABLED", "off_label": "OFF", "p": 0.34},
                        {"kind": "input", "label": "Task Goal", "value": "Build & verify pipeline", "p": 0.46, "animate_type": True},
                    ],
                    "action_btn": "▶ Apply & Launch",
                    "action_p": 0.62,
                    "notification_toast": "✅ Agent Mode + Live Tools Activated!",
                    "output_drawer": {
                        "mode": "terminal", "title": "ANTIGRAVITY AGENT TRACE", "metric": "Ready ✓", "open_p": 0.66,
                        "lines": ["✓ Loaded workspace rules & MCP schemas", "✓ Verified subagent browser + test runner"],
                    },
                },
            },
            {
                "role": "solution",
                "sfx_cue": "success_chime",
                "narration": "आता prompt लिहून Execute करताच Agent आपोआप code लिहितो, टेस्ट चालवतो आणि live verification देतो!",
                "visual_data": {
                    "platform": "antigravity",
                    "headline_white": "Run & Verify",
                    "headline_accent": "In 1 Click!",
                    "panel_title": "Live Agent Run Console",
                    "active_nav": "Run Output",
                    "code_title": "agent_workflow.py",
                    "code_lines": [
                        "plan = agent.plan(topic='Oracle -> Snowflake')",
                        "checks = agent.verify_sandbox(plan)",
                        "assert checks.passed == True",
                    ],
                    "action_btn": "▶ Run Workflow",
                    "action_p": 0.52,
                    "output_drawer": {
                        "mode": "terminal", "title": "VERIFIED OUTPUT", "metric": "ALL PASS ✓", "open_p": 0.56,
                        "lines": ["✓ 0 Syntax Errors · 4/4 Checks Green", f"✓ Ready to ship! {cta_note}"],
                    },
                },
            },
        ]
    elif "airflow" in low:
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "key_tick",
                "narration": "Airflow मध्ये DAG चं schedule बदलायचं किंवा Pause/Remove करायचं असेल तर Schedule Config मध्ये cron ताबडतोब edit करता येते.",
                "visual_data": {
                    "platform": "airflow",
                    "headline_white": "Airflow:",
                    "headline_accent": "Schedule Modify",
                    "panel_title": "DAG Schedule & Alerts Editor",
                    "active_nav": "Schedule Config",
                    "settings_fields": [
                        {"kind": "input", "label": "Schedule Interval", "value": "30 2 * * *  (02:30 AM)", "p": 0.16, "animate_type": True},
                        {"kind": "toggle", "label": "DAG Active Toggle", "start_on": False, "end_on": True, "on_label": "UNPAUSED", "off_label": "PAUSED", "p": 0.34},
                        {"kind": "input", "label": "On Failure Email", "value": "data-ops@company.com", "p": 0.46, "animate_type": True},
                    ],
                    "action_btn": "▶ Save & Trigger",
                    "action_p": 0.62,
                    "notification_toast": "🔔 Schedule Updated: Runs Daily at 02:30 UTC ✓",
                    "output_drawer": {
                        "mode": "dag_tasks", "title": "NEXT RUN SCHEDULED", "metric": "Active ✓", "open_p": 0.66,
                        "tasks": [{"name": "extract", "state": "success"}, {"name": "transform", "state": "success"}, {"name": "notify", "state": "success"}],
                    },
                },
            },
            {
                "role": "cta",
                "sfx_cue": "success_chime",
                "narration": f"Schedule remove करायचं असल्यास `schedule=None` ठेवा जेणेकरून DAG फक्त manual trigger वर चालेल! {cta_note}",
                "visual_data": {
                    "platform": "airflow",
                    "headline_white": "Manual Mode:",
                    "headline_accent": "schedule=None",
                    "panel_title": "DAG Code Configuration",
                    "active_nav": "Schedule Config",
                    "code_title": "my_dag.py",
                    "code_lines": [
                        "with DAG('daily_sync',",
                        "         schedule=None,  # remove cron schedule",
                        "         catchup=False) as dag:",
                    ],
                    "action_btn": "▶ Validate DAG",
                    "action_p": 0.54,
                    "output_drawer": {
                        "mode": "terminal", "title": "DAG PARSER CHECK", "metric": "Valid ✓", "open_p": 0.58,
                        "lines": ["✓ schedule=None -> Manual trigger only", "✓ Zero import errors"],
                    },
                },
            },
        ]
    else:
        # Topic-adaptive official console picker (Snowflake / AWS / GCP / Databricks)
        p_choice = (
            "snowflake" if "snowflake" in low or "warehouse" in low or "sql" in low
            else ("gcp" if "gcp" in low or "bigquery" in low
            else ("databricks" if "databricks" in low or "spark" in low else "aws"))
        )
        short_t = " ".join(str(topic or "Cloud Pipeline").strip().split()[:4])
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "key_tick",
                "narration": f"Official console मध्ये जाऊन `{short_t}` साठी आवश्यक settings आणि configuration कसे सेट करायचे ते live बघा.",
                "visual_data": {
                    "platform": p_choice,
                    "headline_white": f"{p_choice.upper()}:",
                    "headline_accent": short_t[:20],
                    "panel_title": f"{short_t} Settings",
                    "settings_fields": [
                        {"kind": "select", "label": "Environment", "before_value": "Select Env...", "value": "Production (Auto-Scale)", "p": 0.16},
                        {"kind": "input", "label": "Target Resource", "value": re.sub(r"[^a-zA-Z0-9_]+", "_", short_t.lower()), "p": 0.34, "animate_type": True},
                        {"kind": "toggle", "label": "Alerts & Monitoring", "start_on": False, "end_on": True, "on_label": "ENABLED", "off_label": "OFF", "p": 0.48},
                    ],
                    "action_btn": "▶ Apply & Run",
                    "action_p": 0.62,
                    "notification_toast": f"✅ {short_t} applied safely in {p_choice.upper()}!",
                    "output_drawer": {
                        "mode": "terminal", "title": "CONSOLE VERIFICATION", "metric": "ACTIVE ✓", "open_p": 0.66,
                        "lines": [f"✓ Applied settings for {short_t}", "✓ Health check passed (0 warnings)"],
                    },
                },
            },
            {
                "role": "cta",
                "sfx_cue": "success_chime",
                "narration": f"आता worksheet/script मध्ये query run करून verified output तपासूया! {cta_note}",
                "visual_data": {
                    "platform": p_choice,
                    "headline_white": "Live Script &",
                    "headline_accent": "Verified Output",
                    "panel_title": f"{short_t} Execution",
                    "code_title": "run_pipeline.sql" if p_choice in ("snowflake", "gcp") else "job_script.py",
                    "code_lines": [
                        f"-- Official {p_choice.upper()} execution for {short_t}",
                        "SELECT status, COUNT(*) AS processed_rows",
                        "FROM prod_pipeline_audit GROUP BY status;",
                    ],
                    "action_btn": "▶ Execute",
                    "action_p": 0.54,
                    "output_drawer": {
                        "mode": "table", "title": "EXECUTION RESULT", "metric": "Verified ✓", "open_p": 0.58,
                        "table": {"headers": ["stage", "status", "processed_rows"], "rows": [[short_t[:16], "SUCCESS", "10,240"]]},
                    },
                },
            },
        ]

    # Ensure minimum 3 scenes so pacing stays natural
    if len(scenes) == 2:
        mid = dict(scenes[1])
        mid["role"] = "proof"
        scenes.append(mid)

    from core.studio_v2_director import _normalize_v2_scenes
    return {
        "topic": topic,
        "v2_engine": CONSOLE_V32_MODE,
        "art_style": "v2_midnight_navy",
        "header_brand": watermark,
        "scenes": _normalize_v2_scenes(scenes, tone, watermark, "official_console", topic=topic),
    }


def generate_v32_console_timeline(
    topic: str,
    tone: str = "auto_2026_director",
    duration_mode: str = "auto",
    voice: str = "mr-IN-AarohiNeural",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "general",
    hook_style: str = "pattern_interrupt",
    cta_style: str = "clean_zero_cta",
    cta_keyword: str = "",
) -> Dict[str, Any]:
    """AI Director planner for Studio V32 Official Console & Product Walkthroughs."""
    from core.studio_v2_director import _extract_json_block, _language_rule, _normalize_v2_scenes, _scene_count_guidance

    lang_instr = _language_rule(voice, topic, tone=tone)
    sc_guide = _scene_count_guidance(duration_mode, "official_console")
    cta_note = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Save this tutorial!"

    prompt = f"""You are Studio V32 Official Console & Product Walkthrough Director.
Create a step-by-step screen walkthrough reel JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

CONCEPT: Instead of abstract boxes, render authentic OFFICIAL PRODUCT CONSOLES UI screens where a mouse pointer moves, clicks dropdowns, types cron schedules/configs, flips toggles ON, writes & executes real SQL/code, and displays verified outputs + alert toasts!
Supported official `platform` values (choose whichever matches each step of "{topic}" — e.g. Oracle -> AWS Glue -> Snowflake -> Airflow, OR Antigravity, GCP BigQuery, Databricks):
  `"aws"`, `"snowflake"`, `"airflow"`, `"oracle"`, `"antigravity"`, `"gcp"`, `"databricks"`

For EVERY scene's `visual_data`, provide:
- `platform`: one of the 7 platforms above
- `headline_white` (max 3 words), `headline_accent` (max 3 words)
- `panel_title`, `active_nav` (matches UI menu item), `url` (realistic official console URL)
- `settings_fields`: 1 to 3 UI controls shown live:
  - `{{"kind": "input", "label": "...", "value": "text typed live", "p": 0.16, "animate_type": true}}`
  - `{{"kind": "select", "label": "...", "before_value": "Default", "value": "Selected Opt", "p": 0.28}}`
  - `{{"kind": "toggle", "label": "...", "start_on": false, "end_on": true, "on_label": "ACTIVE", "off_label": "PAUSED", "p": 0.38}}`
- Optional `code_title` & `code_lines` (2 to 5 crisp SQL/Python lines matching that console!)
- `action_btn`: e.g. `"▶ Save & Run Job"`, `"▶ Execute SQL"`, `"▶ Trigger DAG"`, `"action_p": 0.56`
- Optional `notification_toast`: e.g. `"🔔 Slack #data-alerts notified ✓"`
- `output_drawer`: EITHER
  - `{{"mode": "table", "title": "...", "metric": "... ✓", "open_p": 0.60, "table": {{"headers": [...], "rows": [[...]]}}}}`
  - OR `{{"mode": "dag_tasks", "title": "...", "metric": "4/4 ✓", "open_p": 0.60, "tasks": [{{"name": "...", "state": "success"}}]}}`
  - OR `{{"mode": "terminal", "title": "...", "metric": "SUCCEEDED ✓", "open_p": 0.60, "lines": ["✓ ..."]}}`

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|problem|solution|proof|cta", "sfx_cue": "key_tick|pop_snap|sticky_pop|success_chime", "narration": "...", "visual_data": {{...}} }} ] }}"""

    raw_text = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
                try:
                    res = client.models.generate_content(model=m, contents=prompt)
                    cand = str(getattr(res, "text", "") or "").strip()
                    if cand:
                        raw_text = cand
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_text and GROQ_API_KEY:
        try:
            from groq import Groq
            gc = Groq(api_key=GROQ_API_KEY)
            res = gc.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.35,
                timeout=22,
            )
            raw_text = res.choices[0].message.content.strip() if res.choices else ""
        except Exception:
            pass

    parsed = _extract_json_block(raw_text)
    if parsed and isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 2:
        norm = _normalize_v2_scenes(parsed["scenes"], tone, watermark, "official_console", topic=topic)
        if len(norm) >= 2:
            return {
                "topic": topic,
                "v2_engine": CONSOLE_V32_MODE,
                "art_style": "v2_midnight_navy",
                "header_brand": watermark,
                "scenes": norm,
            }

    return _fallback_v32_console(topic, watermark, tone, cta_style, cta_keyword)
