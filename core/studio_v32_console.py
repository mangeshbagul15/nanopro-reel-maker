"""
Studio V32 — Official Console & Product Walkthrough Simulator (Platform-Native Fidelity).

Unlike generic dark wireframe boxes, Studio V32 renders EACH official cloud/data portal
using its authentic real-world layout architecture, color system, navigation structure,
toolbars, inspectors, and interactive controls:
  - Oracle SQL Developer Web / OCI Redwood (Left DB Navigator Tree + Worksheet Ribbon + Output Tabs)
  - AWS Management Console / Glue Studio Cloudscape (Squid-Ink Header + Breadcrumb Tabs + Visual ETL Canvas / Script + Right Properties Drawer)
  - Snowflake Snowsight (Clean White/Slate Workspace + DB Object Explorer + WH/Role Pills + Blue Play Button + Tabbed Results)
  - Apache Airflow Web UI (Official Light/Teal Header + DAG Toggle Switch + Grid Task Matrix with Green Status Squares + Details/Alert Log)
  - Google Cloud BigQuery / Databricks Lakehouse / Google Antigravity IDE
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import DEFAULT_WATERMARK, FORMAT_SPECS, GEMINI_API_KEY, GROQ_API_KEY, OUTPUT_DIR, VIDEO_FPS
from core.svg_engine import fetch_iconify_svg_data_uri

CONSOLE_V32_MODE = "v32_official_console"


def _hl_code(line: str) -> str:
    esc = html.escape(str(line or ""))
    if not esc.strip():
        return "&nbsp;"
    esc = re.sub(r"('(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\")", r'<span class="tk-s">\1</span>', esc)
    esc = re.sub(
        r"\b(SELECT|FROM|WHERE|JOIN|LEFT|ON|CREATE|OR|REPLACE|SCHEMA|TABLE|STAGE|COPY|INTO|FILE_FORMAT|GROUP|BY|ORDER|DESC|LIMIT|WITH|AS|INTERVAL|SYSTIMESTAMP|MINUTE|IMPORT|DEF|RETURN|IF|ELSE|USING)\b",
        r'<span class="tk-k">\1</span>',
        esc,
        flags=re.IGNORECASE,
    )
    esc = re.sub(r"\b(\d+(?:\.\d+)?)\b", r'<span class="tk-n">\1</span>', esc)
    return esc


def _build_platform_main_markup(
    plat: str,
    vd: Dict[str, Any],
    sc: float,
    is_wide: bool,
) -> Dict[str, Any]:
    """Builds bespoke official HTML + CSS + target map tailored strictly to each official portal."""
    fields = list(vd.get("settings_fields") or [])[:4]
    code_lines = [str(x) for x in (vd.get("code_lines") or [])][:10]
    drawer = dict(vd.get("output_drawer") or {})
    toast_txt = html.escape(str(vd.get("notification_toast") or "").strip())
    panel_title = html.escape(str(vd.get("panel_title") or "Workspace"))
    action_lbl = html.escape(str(vd.get("action_btn") or "Run"))
    action_p = float(vd.get("action_p", 0.56))
    open_p = float(drawer.get("open_p", min(0.68, action_p + 0.05)))
    env_badge = html.escape(str(vd.get("env_badge") or ""))
    url_str = html.escape(str(vd.get("url") or ""))

    js_controls: List[Dict[str, Any]] = []
    steps: List[Dict[str, Any]] = []

    def _register_field(fid: str, fld: Dict[str, Any], idx_f: int) -> None:
        fp = float(fld.get("p", 0.16 + idx_f * 0.16))
        kind = str(fld.get("kind") or "input").lower()
        js_controls.append({
            "id": fid,
            "kind": kind,
            "p": fp,
            "value": str(fld.get("value") or ""),
            "before_value": str(fld.get("before_value") or fld.get("value") or ""),
            "animate_type": bool(fld.get("animate_type", True)),
            "start_on": bool(fld.get("start_on", False)),
            "end_on": bool(fld.get("end_on", True)),
            "on_label": str(fld.get("on_label") or "ON"),
            "off_label": str(fld.get("off_label") or "OFF"),
        })
        steps.append({"target": fid, "p": fp, "click": True})

    # Helper to render compact result table cleanly
    def _render_table_html(hdrs_def: List[str], rows_def: List[List[str]]) -> str:
        tbl = dict(drawer.get("table") or {})
        hdrs = [html.escape(str(h)) for h in (tbl.get("headers") or hdrs_def)[:5]]
        trows = list(tbl.get("rows") or rows_def)[:6]
        ths = "".join(f"<th>{h}</th>" for h in hdrs)
        trs = "".join(
            f'<tr class="res-row" data-p="{min(0.88, open_p + 0.04 + ri * 0.06):.2f}">'
            + "".join(f"<td>{html.escape(str(c))}</td>" for c in list(rw)[:len(hdrs)])
            + "</tr>"
            for ri, rw in enumerate(trows)
        )
        return f'<table class="pt-tbl"><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>'

    # ------------------------------------------------------------------
    # 1. SNOWFLAKE SNOWSIGHT (Official Light Clean UI + Cyan #29B5E8)
    # ------------------------------------------------------------------
    if plat == "snowflake":
        logo = fetch_iconify_svg_data_uri("snowflake", tint_hex="#29B5E8", timeout_s=1.8)
        url_str = url_str or "https://app.snowflake.com/prod-org/analytics/#/workspaces/w/orders_etl"
        wh_fld = fields[0] if fields else {"kind": "select", "label": "Warehouse", "before_value": "XSMALL_WH", "value": "COMPUTE_WH (M)", "p": 0.16}
        tg_fld = fields[1] if len(fields) > 1 else {"kind": "toggle", "label": "Auto-Suspend", "start_on": False, "end_on": True, "on_label": "60s ON", "off_label": "OFF", "p": 0.34}
        _register_field("sf_wh", wh_fld, 0)
        _register_field("sf_tg", tg_fld, 1)
        steps.append({"target": "actionBtn", "p": action_p, "click": True})
        steps.append({"target": "resArea", "p": min(0.86, open_p + 0.14), "click": False})

        sql_rows = "".join(
            f'<div class="sq-ln"><span class="sq-n">{ci + 1}</span><span class="sq-t">{_hl_code(ln)}</span></div>'
            for ci, ln in enumerate(code_lines or ["CREATE SCHEMA IF NOT EXISTS ANALYTICS_DW.PROD;", "COPY INTO ANALYTICS_DW.PROD.ORDERS_GOLD FROM @S3_STAGE;"])
        )
        tbl_html = _render_table_html(["file", "status", "rows_loaded"], [["orders_001.parquet", "LOADED", "12,466"]])
        custom_css = f"""
          .browser-shell {{ background: #F8FAFC; color: #0F172A; border-color: #CBD5E1; }}
          .sf-wrap {{ flex: 1; display: flex; min-height: 0; background: #F8FAFC; color: #0F172A; }}
          .sf-rail {{ width: {int(62*sc)}px; background: #1E252E; display: flex; flex-direction: column; align-items: center; padding: 12px 0; gap: 16px; color: #94A3B8; font-size: {int(11*sc)}px; font-weight: 700; flex-shrink: 0; }}
          .sf-rail .act {{ color: #29B5E8; background: rgba(41,181,232,0.16); padding: 7px 6px; border-radius: 8px; }}
          .sf-tree {{ width: {int((210 if not is_wide else 250)*sc)}px; background: #FFFFFF; border-right: 1px solid #E2E8F0; padding: 12px 10px; font-size: {int(15*sc)}px; color: #334155; display: flex; flex-direction: column; gap: 7px; flex-shrink: 0; }}
          .sf-tree-hdr {{ font-size: {int(13*sc)}px; font-weight: 800; color: #64748B; text-transform: uppercase; letter-spacing: 0.7px; margin-bottom: 4px; }}
          .sf-node {{ padding: 4px 6px; border-radius: 6px; font-weight: 600; }}
          .sf-node.ind1 {{ padding-left: 16px; }} .sf-node.ind2 {{ padding-left: 28px; color: #0284C7; background: #E0F2FE; font-weight: 800; }}
          .sf-main {{ flex: 1; min-width: 0; display: flex; flex-direction: column; background: #FFFFFF; }}
          .sf-toolbar {{ display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; border-bottom: 1px solid #E2E8F0; background: #FFFFFF; gap: 8px; flex-wrap: wrap; }}
          .sf-ws-title {{ font-size: {int(18*sc)}px; font-weight: 800; color: #0F172A; }}
          .sf-pills {{ display: flex; align-items: center; gap: 8px; }}
          .sf-pill {{ display: inline-flex; align-items: center; gap: 6px; padding: 6px 11px; border-radius: 8px; background: #F1F5F9; border: 1px solid #CBD5E1; font-size: {int(15*sc)}px; font-weight: 700; color: #1E293B; }}
          .sf-pill.active-ctl {{ border-color: #29B5E8; background: #E0F2FE; }}
          .sf-tg-dot {{ width: 10px; height: 10px; border-radius: 50%; background: #94A3B8; }}
          .sf-pill.on .sf-tg-dot {{ background: #10B981; }}
          .sf-play {{ width: {int(42*sc)}px; height: {int(42*sc)}px; border-radius: 50%; background: #29B5E8; color: #FFFFFF; display: flex; align-items: center; justify-content: center; font-size: {int(18*sc)}px; font-weight: 900; box-shadow: 0 4px 12px rgba(41,181,232,0.4); }}
          .sf-play.clicked {{ background: #0284C7; transform: scale(0.92); box-shadow: 0 0 20px #29B5E8; }}
          .sf-editor {{ flex: 0 1 auto; padding: 16px 18px; background: #FFFFFF; font-family: "Cascadia Code", monospace; font-size: {int(22*sc)}px; line-height: 1.6; border-bottom: 1px solid #E2E8F0; overflow: auto; min-height: {int(220*sc)}px; }}
          .sq-ln {{ display: flex; gap: 12px; padding: 3px 0; }} .sq-n {{ color: #94A3B8; min-width: 22px; text-align: right; user-select: none; }} .sq-t {{ color: #0F172A; font-weight: 600; }}
          .tk-k {{ color: #0369A1; font-weight: 800; }} .tk-s {{ color: #047857; }} .tk-n {{ color: #B45309; }}
          .sf-res {{ flex: 1; background: #F8FAFC; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }}
          .sf-res-tabs {{ display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #E2E8F0; padding-bottom: 6px; font-size: {int(15*sc)}px; font-weight: 800; color: #475569; }}
          .sf-res-tab.on {{ color: #0284C7; border-bottom: 2.5px solid #29B5E8; padding-bottom: 4px; }}
          .sf-stat {{ color: #059669; background: #D1FAE5; padding: 3px 10px; border-radius: 999px; font-size: {int(14*sc)}px; }}
          .pt-tbl {{ width: 100%; border-collapse: collapse; font-family: "Cascadia Code", monospace; font-size: {int(17*sc)}px; background: #FFFFFF; border: 1px solid #E2E8F0; }}
          .pt-tbl th {{ text-align: left; padding: 7px 10px; background: #F1F5F9; color: #334155; border-bottom: 1.5px solid #CBD5E1; font-weight: 800; }}
          .pt-tbl td {{ padding: 7px 10px; color: #0F172A; border-bottom: 1px solid #E2E8F0; font-weight: 600; }}
        """
        body_html = f"""
          <div class="sf-wrap">
            <div class="sf-rail">
              {f'<img src="{logo}" style="width:{int(28*sc)}px;height:{int(28*sc)}px"/>' if logo else '❄️'}
              <div class="act">SQL</div><div>Data</div><div>Admin</div><div>Monitor</div>
            </div>
            <div class="sf-tree">
              <div class="sf-tree-hdr">Databases</div>
              <div class="sf-node">▾ ANALYTICS_DW</div>
              <div class="sf-node ind1">▾ PROD (Schema)</div>
              <div class="sf-node ind2">▦ ORDERS_GOLD</div>
              <div class="sf-node ind1">▸ @S3_BRONZE_STAGE</div>
              <div class="sf-node">▾ SNOWFLAKE_SAMPLE</div>
            </div>
            <div class="sf-main">
              <div class="sf-toolbar">
                <div class="sf-ws-title">{panel_title}</div>
                <div class="sf-pills">
                  <div class="sf-pill" id="sf_wh"><span id="sf_wh_txt">{html.escape(str(wh_fld.get("before_value") or wh_fld.get("value") or "XSMALL_WH"))}</span> ▾</div>
                  <div class="sf-pill" id="sf_tg"><span class="sf-tg-dot"></span><span id="sf_tg_txt">{html.escape(str(tg_fld.get("off_label") or "OFF"))}</span></div>
                  <div class="sf-play" id="actionBtn" title="Execute SQL">▶</div>
                </div>
              </div>
              <div class="sf-editor">{sql_rows}</div>
              <div class="sf-res" id="resArea">
                <div class="sf-res-tabs">
                  <div style="display:flex;gap:14px;"><span class="sf-res-tab on">Results</span><span>Chart</span><span>Query Details</span></div>
                  <span class="sf-stat">{html.escape(str(drawer.get("metric") or "12,466 rows · 410ms"))}</span>
                </div>
                {tbl_html}
              </div>
            </div>
          </div>
        """
        return {"url": url_str, "css": custom_css, "html": body_html, "accent": "#29B5E8", "controls": js_controls, "steps": steps}

    # ------------------------------------------------------------------
    # 2. APACHE AIRFLOW WEB UI (Official Light/White Grid View + Teal Header)
    # ------------------------------------------------------------------
    if plat == "airflow":
        logo = fetch_iconify_svg_data_uri("airflow", tint_hex="#017CEE", timeout_s=1.8)
        url_str = url_str or "http://airflow.prod.internal:8080/dags/oracle_aws_snowflake_sync/grid"
        tg_fld = next((f for f in fields if f.get("kind") == "toggle"), {"kind": "toggle", "label": "DAG State", "start_on": False, "end_on": True, "on_label": "ACTIVE", "off_label": "PAUSED", "p": 0.20})
        cron_fld = next((f for f in fields if f.get("kind") == "input"), {"kind": "input", "label": "Cron Schedule", "value": "0 */2 * * *", "p": 0.36, "animate_type": True})
        _register_field("af_tg", tg_fld, 0)
        _register_field("af_cron", cron_fld, 1)
        steps.append({"target": "actionBtn", "p": action_p, "click": True})
        if toast_txt:
            steps.append({"target": "afToast", "p": min(0.88, open_p + 0.12), "click": False})

        tasks = list(drawer.get("tasks") or [
            {"name": "oracle_cdc_extract", "state": "success"},
            {"name": "aws_glue_spark_etl", "state": "success"},
            {"name": "snowflake_copy_into", "state": "success"},
            {"name": "slack_ops_alert", "state": "success"},
        ])[:5]
        grid_rows = "".join(
            f'<div class="af-trow res-row" data-p="{min(0.86, open_p + 0.04 + ti * 0.07):.2f}">'
            f'  <div class="af-tname">▾ {html.escape(str(tk.get("name")))}</div>'
            f'  <div class="af-boxes"><span class="sq ok"></span><span class="sq ok"></span><span class="sq ok"></span><span class="sq now"></span></div>'
            f'</div>'
            for ti, tk in enumerate(tasks)
        )
        custom_css = f"""
          .browser-shell {{ background: #FFFFFF; color: #1E293B; border-color: #CBD5E1; }}
          .af-wrap {{ flex: 1; display: flex; flex-direction: column; background: #F8FAFC; color: #1E293B; min-height: 0; }}
          .af-nav {{ display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; background: #FFFFFF; border-bottom: 1px solid #E2E8F0; }}
          .af-brand {{ display: flex; align-items: center; gap: 10px; font-weight: 900; font-size: {int(19*sc)}px; color: #0F172A; }}
          .af-links {{ display: flex; gap: 12px; font-size: {int(15*sc)}px; font-weight: 700; color: #475569; }}
          .af-links .on {{ color: #017CEE; }}
          .af-subhdr {{ display: flex; align-items: center; justify-content: space-between; padding: 14px 16px; background: #FFFFFF; border-bottom: 1px solid #E2E8F0; gap: 10px; flex-wrap: wrap; }}
          .af-title-grp {{ display: flex; align-items: center; gap: 12px; }}
          .af-switch {{ display: inline-flex; align-items: center; gap: 8px; padding: 5px 11px; border-radius: 999px; background: #E2E8F0; cursor: pointer; font-size: {int(14*sc)}px; font-weight: 900; color: #334155; border: 1.5px solid #94A3B8; }}
          .af-switch.on {{ background: #017CEE; color: #FFFFFF; border-color: #0369A1; }}
          .af-knob {{ width: 14px; height: 14px; border-radius: 50%; background: #FFFFFF; }}
          .af-dag-id {{ font-size: {int(21*sc)}px; font-weight: 900; color: #0F172A; }}
          .af-trig {{ padding: 8px 16px; border-radius: 6px; background: #017CEE; color: #FFFFFF; font-size: {int(16*sc)}px; font-weight: 800; }}
          .af-trig.clicked {{ background: #059669; outline: 3px solid #A7F3D0; }}
          .af-tabs {{ display: flex; gap: 18px; padding: 10px 18px 0; background: #FFFFFF; border-bottom: 1px solid #E2E8F0; font-size: {int(16*sc)}px; font-weight: 800; color: #64748B; }}
          .af-tabs .on {{ color: #017CEE; border-bottom: 3px solid #017CEE; padding-bottom: 8px; }}
          .af-sched-bar {{ display: flex; align-items: center; justify-content: space-between; margin: 12px 16px 0; padding: 11px 14px; background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 8px; gap: 10px; }}
          .af-sched-bar.active-ctl {{ border-color: #017CEE; box-shadow: 0 0 0 3px rgba(1,124,238,0.18); }}
          .af-cron-inp {{ font-family: "Cascadia Code", monospace; font-size: {int(18*sc)}px; font-weight: 800; color: #0369A1; background: #EFF6FF; padding: 5px 12px; border-radius: 6px; border: 1px solid #93C5FD; }}
          .af-grid-pane {{ flex: 0 1 auto; margin: 12px 16px 0; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px; display: flex; flex-direction: column; gap: 10px; }}
          .af-meta-bar {{ margin: 12px 16px; padding: 14px; background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 8px; display: flex; flex-direction: column; gap: 8px; font-size: {int(15*sc)}px; color: #334155; flex: 1; }}
          .af-mhdr {{ font-size: {int(15*sc)}px; font-weight: 900; color: #0F172A; border-bottom: 1px solid #E2E8F0; padding-bottom: 6px; }}
          .af-mrow {{ display: flex; justify-content: space-between; font-family: "Cascadia Code", monospace; padding: 4px 0; border-bottom: 1px dashed #E2E8F0; }}
          .af-grid-hdr {{ display: flex; justify-content: space-between; font-size: {int(14*sc)}px; font-weight: 800; color: #64748B; border-bottom: 1px solid #F1F5F9; padding-bottom: 6px; }}
          .af-trow {{ display: flex; align-items: center; justify-content: space-between; padding: 8px 10px; border-radius: 6px; background: #F8FAFC; border: 1px solid #E2E8F0; }}
          .af-tname {{ font-family: "Cascadia Code", monospace; font-size: {int(16*sc)}px; font-weight: 700; color: #0F172A; }}
          .af-boxes {{ display: flex; gap: 6px; }}
          .sq {{ width: {int(20*sc)}px; height: {int(20*sc)}px; border-radius: 4px; display: inline-block; }}
          .sq.ok {{ background: #10B981; }} .sq.now {{ background: #059669; box-shadow: 0 0 8px #10B981; }}
          .af-toast {{ margin: 0 16px 14px; padding: 12px 14px; border-radius: 8px; background: #ECFDF5; border: 1.8px solid #10B981; color: #065F46; font-size: {int(16*sc)}px; font-weight: 800; }}
        """
        body_html = f"""
          <div class="af-wrap">
            <div class="af-nav">
              <div class="af-brand">{f'<img src="{logo}" style="width:{int(24*sc)}px;height:{int(24*sc)}px"/>' if logo else ''}<span>Apache Airflow</span></div>
              <div class="af-links"><span class="on">DAGs</span><span>Datasets</span><span>Browse</span><span>Admin</span></div>
            </div>
            <div class="af-subhdr">
              <div class="af-title-grp">
                <div class="af-switch" id="af_tg"><span class="af-knob"></span><span id="af_tg_txt">{html.escape(str(tg_fld.get("off_label") or "PAUSED"))}</span></div>
                <div class="af-dag-id">{panel_title}</div>
              </div>
              <div class="af-trig" id="actionBtn">{action_lbl}</div>
            </div>
            <div class="af-tabs"><span class="on">Grid</span><span>Graph</span><span>Code</span><span>Calendar</span><span>Audit Log</span></div>
            <div class="af-sched-bar" id="af_cron">
              <span style="font-weight:800;font-size:{int(16*sc)}px;">Schedule Cron Expression:</span>
              <span class="af-cron-inp" id="af_cron_txt"></span>
            </div>
            <div class="af-grid-pane">
              <div class="af-grid-hdr"><span>Tasks (4 Operators)</span><span>Runs: -3d · -2d · -1d · Now</span></div>
              {grid_rows}
            </div>
            <div class="af-meta-bar">
              <div class="af-mhdr">Run Details &amp; Alert Callbacks</div>
              <div class="af-mrow"><span>Latest Run State</span><span style="color:#059669;font-weight:800;">● SUCCESS (24.1s)</span></div>
              <div class="af-mrow"><span>SLA &amp; Catchup</span><span style="font-weight:700;">15m SLA · catchup=False</span></div>
              <div class="af-mrow"><span>on_failure_callback</span><span style="color:#0369A1;font-weight:700;">slack_webhook + ops_email</span></div>
              <div class="af-mrow"><span>Next Scheduled Run</span><span style="font-weight:700;">Auto (Every 2 hours UTC)</span></div>
            </div>
            {f'<div class="af-toast" id="afToast">{toast_txt}</div>' if toast_txt else ''}
          </div>
        """
        return {"url": url_str, "css": custom_css, "html": body_html, "accent": "#01CEE1", "controls": js_controls, "steps": steps}

    # ------------------------------------------------------------------
    # 3. AWS GLUE STUDIO / CLOUDSCAPE OFFICIAL CONSOLE (Squid Ink + Orange #FF9900 + Visual Canvas + Right Inspector)
    # ------------------------------------------------------------------
    if plat == "aws":
        logo = fetch_iconify_svg_data_uri("aws", tint_hex="#FF9900", timeout_s=1.8)
        url_str = url_str or "https://us-east-1.console.aws.amazon.com/gluestudio/home?region=us-east-1#/editor/job/oracle_to_s3"
        w_fld = fields[0] if fields else {"kind": "select", "label": "Worker type", "before_value": "G.1X (4 vCPU)", "value": "G.2X (Auto-Scale 10 DPU)", "p": 0.16}
        p_fld = fields[1] if len(fields) > 1 else {"kind": "input", "label": "S3 Script/Target", "value": "s3://lakehouse-prod/orders/", "p": 0.34, "animate_type": True}
        _register_field("aws_w", w_fld, 0)
        _register_field("aws_p", p_fld, 1)
        steps.append({"target": "actionBtn", "p": action_p, "click": True})

        code_s = "".join(f'<div class="aw-cl">{_hl_code(ln)}</div>' for ln in (code_lines[:4] or ["df = glueContext.read.format('jdbc').load()", "df.write.parquet('s3://lakehouse-prod/orders/')"]))
        out_logs = "<br/>".join(html.escape(str(l)) for l in (drawer.get("lines") or ["✓ Read 12,480 rows from ORCL_PROD", "✓ Parquet committed to s3://lakehouse-prod/orders/"])[:3])
        custom_css = f"""
          .browser-shell {{ background: #F2F3F3; color: #16191F; border-color: #AAB7B8; }}
          .aw-wrap {{ flex: 1; display: flex; flex-direction: column; min-height: 0; background: #F2F3F3; color: #16191F; }}
          .aw-top {{ display: flex; align-items: center; justify-content: space-between; padding: 9px 14px; background: #232F3E; color: #FFFFFF; }}
          .aw-brand {{ display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: {int(17*sc)}px; }}
          .aw-search {{ flex: 1; max-width: {int(300*sc)}px; margin: 0 12px; padding: 5px 10px; border-radius: 4px; background: #0F1B2A; border: 1px solid #414D5C; color: #9BA7B6; font-size: {int(13*sc)}px; }}
          .aw-sub {{ display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; background: #FFFFFF; border-bottom: 1px solid #D5DBDB; }}
          .aw-tabs {{ display: flex; gap: 16px; padding: 8px 16px 0; background: #FFFFFF; border-bottom: 1px solid #D5DBDB; font-size: {int(15*sc)}px; font-weight: 700; color: #545B64; }}
          .aw-tabs .on {{ color: #0972D3; border-bottom: 3px solid #0972D3; padding-bottom: 7px; }}
          .aw-btn {{ padding: 8px 16px; border-radius: 16px; background: #EC7211; color: #FFFFFF; font-size: {int(16*sc)}px; font-weight: 800; }}
          .aw-btn.clicked {{ background: #D95300; outline: 3px solid #FDBA74; }}
          .aw-mid {{ flex: 1; display: flex; min-height: 0; gap: 12px; padding: 12px 14px; }}
          .aw-canvas {{ flex: 1.1; background: #FFFFFF; border: 1px solid #D5DBDB; border-radius: 8px; padding: 12px; display: flex; flex-direction: column; justify-content: space-between; background-image: radial-gradient(#CBD5E1 1px, transparent 1px); background-size: 18px 18px; }}
          .aw-dag {{ display: flex; flex-direction: column; align-items: center; gap: 8px; margin: auto 0; }}
          .aw-node {{ width: 92%; padding: 9px 12px; border-radius: 8px; background: #FFFFFF; border: 2px solid #0972D3; box-shadow: 0 3px 8px rgba(0,0,0,0.08); font-size: {int(15*sc)}px; font-weight: 800; color: #16191F; display: flex; justify-content: space-between; }}
          .aw-node.src {{ border-color: #C74634; }} .aw-node.tr {{ border-color: #EC7211; }} .aw-node.snk {{ border-color: #1D8102; }}
          .aw-arr {{ color: #545B64; font-weight: 900; font-size: {int(16*sc)}px; }}
          .aw-code {{ background: #16191F; color: #F8FAFC; padding: 8px 10px; border-radius: 6px; font-family: "Cascadia Code", monospace; font-size: {int(14*sc)}px; line-height: 1.4; overflow: hidden; }}
          .tk-k {{ color: #7DD3FC; font-weight: 800; }} .tk-s {{ color: #86EFAC; }}
          .aw-props {{ flex: 0.95; background: #FFFFFF; border: 1px solid #D5DBDB; border-radius: 8px; padding: 12px; display: flex; flex-direction: column; gap: 10px; }}
          .aw-phdr {{ font-size: {int(16*sc)}px; font-weight: 900; color: #16191F; border-bottom: 1px solid #EAEDED; padding-bottom: 6px; }}
          .aw-fld {{ display: flex; flex-direction: column; gap: 4px; }}
          .aw-lbl {{ font-size: {int(13*sc)}px; font-weight: 800; color: #545B64; }}
          .aw-ctl {{ padding: 7px 9px; border-radius: 6px; border: 1.5px solid #AAB7B8; background: #FFFFFF; font-family: "Cascadia Code", monospace; font-size: {int(14*sc)}px; font-weight: 700; color: #16191F; }}
          .aw-ctl.active-ctl {{ border-color: #0972D3; box-shadow: 0 0 0 3px rgba(9,114,211,0.18); }}
          .aw-run-log {{ margin-top: auto; padding: 10px; border-radius: 6px; background: #F0FDF4; border: 1.5px solid #1D8102; color: #14532D; font-family: "Cascadia Code", monospace; font-size: {int(14*sc)}px; line-height: 1.4; }}
        """
        body_html = f"""
          <div class="aw-wrap">
            <div class="aw-top">
              <div class="aw-brand">{f'<img src="{logo}" style="width:{int(24*sc)}px;height:{int(24*sc)}px"/>' if logo else ''}<span>AWS Glue Studio</span></div>
              <div class="aw-search">Search AWS Glue jobs, crawlers...</div>
              <span style="font-size:{int(13*sc)}px;color:#FF9900;font-weight:800;">us-east-1</span>
            </div>
            <div class="aw-sub">
              <div><div style="font-size:{int(12*sc)}px;color:#545B64;">AWS Glue › ETL jobs › {panel_title}</div><div style="font-size:{int(19*sc)}px;font-weight:900;">{panel_title}</div></div>
              <div class="aw-btn" id="actionBtn">{action_lbl}</div>
            </div>
            <div class="aw-tabs"><span class="on">Visual ETL</span><span>Script</span><span>Job details</span><span>Runs</span><span>Schedules</span></div>
            <div class="aw-mid">
              <div class="aw-canvas">
                <div class="aw-dag">
                  <div class="aw-node src"><span>Oracle JDBC Source</span><span style="color:#C74634;">HR.ORDERS</span></div>
                  <div class="aw-arr">↓</div>
                  <div class="aw-node tr"><span>PySpark Transform</span><span style="color:#EC7211;">Dedupe</span></div>
                  <div class="aw-arr">↓</div>
                  <div class="aw-node snk"><span>Amazon S3 Target</span><span style="color:#1D8102;">Parquet</span></div>
                </div>
                <div class="aw-code">{code_s}</div>
              </div>
              <div class="aw-props">
                <div class="aw-phdr">Node &amp; Job Properties</div>
                <div class="aw-fld"><span class="aw-lbl">{html.escape(str(w_fld.get("label") or "Worker type"))}</span><div class="aw-ctl" id="aws_w"><span id="aws_w_txt">{html.escape(str(w_fld.get("before_value") or w_fld.get("value") or "G.1X"))}</span></div></div>
                <div class="aw-fld"><span class="aw-lbl">{html.escape(str(p_fld.get("label") or "S3 Target Path"))}</span><div class="aw-ctl" id="aws_p"><span id="aws_p_txt"></span></div></div>
                <div class="aw-fld"><span class="aw-lbl">Glue version &amp; Spark</span><div class="aw-ctl">Glue 4.0 (Spark 3.3, Python 3)</div></div>
                <div class="aw-fld"><span class="aw-lbl">IAM Execution Role</span><div class="aw-ctl">AWSGlueServiceRole-Lakehouse</div></div>
                <div class="aw-fld"><span class="aw-lbl">Job bookmarks</span><div class="aw-ctl" style="color:#1D8102;">Enable (Incremental CDC ✓)</div></div>
                <div class="aw-run-log" id="outBox">{out_logs}</div>
              </div>
            </div>
          </div>
        """
        return {"url": url_str, "css": custom_css, "html": body_html, "accent": "#FF9900", "controls": js_controls, "steps": steps}

    # ------------------------------------------------------------------
    # 4. ORACLE SQL DEVELOPER WEB / OCI REDWOOD (Light Redwood UI + Left DB Navigator Tree + Top Ribbon)
    # ------------------------------------------------------------------
    if plat == "oracle":
        logo = fetch_iconify_svg_data_uri("sql", tint_hex="#C74634", timeout_s=1.8)
        url_str = url_str or "https://cloud.oracle.com/db/autonomous/sql-developer-web"
        f0 = fields[0] if fields else {"kind": "select", "label": "Connection", "before_value": "Select DB...", "value": "ORCL_PROD_CDC (TLS)", "p": 0.16}
        f1 = fields[1] if len(fields) > 1 else {"kind": "input", "label": "CDC Watermark", "value": "UPDATED_AT >= :last_sync", "p": 0.34, "animate_type": True}
        _register_field("or_conn", f0, 0)
        _register_field("or_wm", f1, 1)
        steps.append({"target": "actionBtn", "p": action_p, "click": True})

        sql_rows = "".join(f'<div class="or-ln"><span>{ci + 1}</span><span>{_hl_code(ln)}</span></div>' for ci, ln in enumerate(code_lines or ["SELECT order_id, cust_id, total_inr FROM HR.ORDERS_PROD;"]))
        tbl_html = _render_table_html(["ORDER_ID", "TOTAL_INR", "UPDATED_AT"], [["9014", "18,500", "15:20:01"], ["9015", "42,900", "15:21:14"]])
        custom_css = f"""
          .browser-shell {{ background: #F5F4F1; color: #161513; border-color: #D0CCC5; }}
          .or-wrap {{ flex: 1; display: flex; flex-direction: column; min-height: 0; background: #F5F4F1; color: #161513; }}
          .or-top {{ display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; background: #312D2A; color: #FFFFFF; border-bottom: 3px solid #C74634; }}
          .or-brand {{ display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: {int(18*sc)}px; }}
          .or-ribbon {{ display: flex; align-items: center; justify-content: space-between; padding: 9px 14px; background: #EAE7E1; border-bottom: 1px solid #CFCBC2; gap: 8px; flex-wrap: wrap; }}
          .or-ctl {{ padding: 6px 10px; border-radius: 4px; background: #FFFFFF; border: 1.5px solid #B8B2A8; font-family: "Cascadia Code", monospace; font-size: {int(14*sc)}px; font-weight: 700; color: #161513; }}
          .or-ctl.active-ctl {{ border-color: #C74634; box-shadow: 0 0 0 2px rgba(199,70,52,0.2); }}
          .or-btn {{ padding: 7px 14px; border-radius: 4px; background: #C74634; color: #FFFFFF; font-size: {int(15*sc)}px; font-weight: 800; }}
          .or-btn.clicked {{ background: #9B2C2C; outline: 2px solid #FCA5A5; }}
          .or-body {{ flex: 1; display: flex; min-height: 0; }}
          .or-nav {{ width: {int((190 if not is_wide else 235)*sc)}px; background: #FFFFFF; border-right: 1px solid #D6D2CA; padding: 12px 10px; font-size: {int(14*sc)}px; display: flex; flex-direction: column; gap: 6px; }}
          .or-col {{ padding-left: 14px; color: #57534E; font-family: "Cascadia Code", monospace; font-size: {int(13*sc)}px; }}
          .or-main {{ flex: 1; display: flex; flex-direction: column; min-width: 0; }}
          .or-ed {{ flex: 0 1 auto; padding: 16px; background: #FFFFFF; font-family: "Cascadia Code", monospace; font-size: {int(20*sc)}px; line-height: 1.6; border-bottom: 1px solid #D6D2CA; min-height: {int(220*sc)}px; }}
          .or-ln {{ display: flex; gap: 10px; }} .tk-k {{ color: #B91C1C; font-weight: 800; }} .tk-s {{ color: #047857; }}
          .or-res {{ flex: 1; background: #FAF9F6; padding: 14px; }}
          .pt-tbl {{ width: 100%; border-collapse: collapse; font-family: "Cascadia Code", monospace; font-size: {int(16*sc)}px; background: #FFFFFF; border: 1px solid #D6D2CA; }}
          .pt-tbl th {{ text-align: left; padding: 6px 9px; background: #F1EFEA; color: #312D2A; border-bottom: 1.5px solid #C74634; }}
          .pt-tbl td {{ padding: 6px 9px; border-bottom: 1px solid #E7E5E4; font-weight: 600; }}
        """
        body_html = f"""
          <div class="or-wrap">
            <div class="or-top">
              <div class="or-brand">{f'<img src="{logo}" style="width:{int(22*sc)}px;height:{int(22*sc)}px"/>' if logo else ''}<span>Oracle Database Actions · SQL Worksheet</span></div>
              <span style="font-size:{int(13*sc)}px;color:#FCA5A5;">ORCL_PROD · ap-mumbai-1</span>
            </div>
            <div class="or-ribbon">
              <div style="display:flex;gap:8px;align-items:center;">
                <div class="or-ctl" id="or_conn"><span id="or_conn_txt">{html.escape(str(f0.get("before_value") or f0.get("value") or "ORCL_PROD"))}</span> ▾</div>
                <div class="or-ctl" id="or_wm"><span id="or_wm_txt"></span></div>
              </div>
              <div class="or-btn" id="actionBtn">{action_lbl}</div>
            </div>
            <div class="or-body">
              <div class="or-nav">
                <div style="font-weight:900;color:#C74634;">Navigator · HR</div>
                <div style="font-weight:800;">▾ ORDERS_PROD</div>
                <div class="or-col">🔑 ORDER_ID (NUM)</div>
                <div class="or-col">   CUST_ID (NUM)</div>
                <div class="or-col">   TOTAL_INR (NUM)</div>
                <div class="or-col">   UPDATED_AT (TS)</div>
              </div>
              <div class="or-main">
                <div class="or-ed">{sql_rows}</div>
                <div class="or-res">
                  <div style="font-size:{int(14*sc)}px;font-weight:800;color:#15803D;margin-bottom:6px;">Query Result · {html.escape(str(drawer.get("metric") or "12,480 rows fetched"))}</div>
                  {tbl_html}
                </div>
              </div>
            </div>
          </div>
        """
        return {"url": url_str, "css": custom_css, "html": body_html, "accent": "#C74634", "controls": js_controls, "steps": steps}

    # ------------------------------------------------------------------
    # 5. ANTIGRAVITY / GCP BIGQUERY / DATABRICKS (Clean Product-Specific Views)
    # ------------------------------------------------------------------
    is_ag = plat == "antigravity"
    accent_c = "#3B82F6" if is_ag else ("#4285F4" if plat == "gcp" else "#FF3621")
    logo_name = "gemini" if is_ag else ("gcp" if plat == "gcp" else "databricks")
    logo = fetch_iconify_svg_data_uri(logo_name, tint_hex=accent_c, timeout_s=1.8)
    brand_title = "Google Antigravity Workspace" if is_ag else ("Google Cloud BigQuery Studio" if plat == "gcp" else "Databricks Lakehouse")
    url_str = url_str or ("https://antigravity.google/workspace" if is_ag else ("https://console.cloud.google.com/bigquery" if plat == "gcp" else "https://adb-prod.azuredatabricks.net/sql"))

    f_items_html = []
    for fi, fld in enumerate(fields or [
        {"kind": "select", "label": "Engine / Cluster", "before_value": "Standard", "value": "Gemini 3 Flash · Agentic", "p": 0.16},
        {"kind": "toggle", "label": "Auto-Verify Sandbox", "start_on": False, "end_on": True, "on_label": "ENABLED", "off_label": "OFF", "p": 0.34},
    ]):
        fid = f"gn_{fi}"
        _register_field(fid, fld, fi)
        lbl = html.escape(str(fld.get("label") or f"Option {fi + 1}"))
        init_txt = "" if fld.get("kind") == "input" else html.escape(str(fld.get("off_label") or "OFF") if fld.get("kind") == "toggle" else str(fld.get("before_value") or fld.get("value") or ""))
        f_items_html.append(f'<div class="gn-row" id="{fid}"><span class="gn-l">{lbl}</span><span class="gn-v" id="{fid}_txt">{init_txt}</span></div>')

    steps.append({"target": "actionBtn", "p": action_p, "click": True})
    code_blk = "".join(f'<div class="gn-cl">{_hl_code(ln)}</div>' for ln in (code_lines or ["plan = agent.plan(topic)", "assert agent.verify(plan)"]))
    out_blk = "".join(f'<div class="gn-ol res-row" data-p="{min(0.86, open_p + 0.05 + li*0.06):.2f}">{html.escape(str(l))}</div>' for li, l in enumerate(drawer.get("lines") or ["✓ Verified execution complete"]))

    custom_css = f"""
      .browser-shell {{ background: {"#0F131C" if is_ag else "#FFFFFF"}; color: {"#F8FAFC" if is_ag else "#0F172A"}; border-color: {"#273247" if is_ag else "#CBD5E1"}; }}
      .gn-wrap {{ flex: 1; display: flex; flex-direction: column; min-height: 0; background: {"#0F131C" if is_ag else "#F8FAFC"}; padding: 14px; gap: 12px; }}
      .gn-hdr {{ display: flex; justify-content: space-between; align-items: center; padding-bottom: 10px; border-bottom: 1px solid {"#273247" if is_ag else "#E2E8F0"}; }}
      .gn-brand {{ display: flex; align-items: center; gap: 10px; font-size: {int(20*sc)}px; font-weight: 900; }}
      .gn-btn {{ padding: 8px 16px; border-radius: 8px; background: {accent_c}; color: #FFFFFF; font-size: {int(16*sc)}px; font-weight: 800; }}
      .gn-btn.clicked {{ outline: 3px solid #FFFFFF; transform: scale(0.95); }}
      .gn-row {{ display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; border-radius: 8px; background: {"#171D2B" if is_ag else "#FFFFFF"}; border: 1px solid {"#2E3B52" if is_ag else "#CBD5E1"}; font-size: {int(16*sc)}px; }}
      .gn-row.active-ctl {{ border-color: {accent_c}; box-shadow: 0 0 0 2px {accent_c}44; }}
      .gn-v {{ font-family: "Cascadia Code", monospace; font-weight: 800; color: {accent_c}; }}
      .gn-code {{ background: #0B1018; color: #F8FAFC; padding: 12px; border-radius: 8px; font-family: "Cascadia Code", monospace; font-size: {int(18*sc)}px; line-height: 1.5; }}
      .tk-k {{ color: #C084FC; font-weight: 800; }} .tk-s {{ color: #86EFAC; }}
      .gn-out {{ margin-top: auto; background: rgba(16,185,129,0.12); border: 1.5px solid #10B981; border-radius: 8px; padding: 12px; font-family: "Cascadia Code", monospace; font-size: {int(16*sc)}px; color: {"#6EE7B7" if is_ag else "#065F46"}; }}
    """
    body_html = f"""
      <div class="gn-wrap">
        <div class="gn-hdr">
          <div class="gn-brand">{f'<img src="{logo}" style="width:{int(26*sc)}px;height:{int(26*sc)}px"/>' if logo else ''}<span>{brand_title}</span></div>
          <div class="gn-btn" id="actionBtn">{action_lbl}</div>
        </div>
        <div style="font-size:{int(19*sc)}px;font-weight:800;">{panel_title}</div>
        {"".join(f_items_html)}
        <div class="gn-code">{code_blk}</div>
        {f'<div style="padding:10px;border-radius:8px;background:#ECFDF5;border:1.5px solid #10B981;color:#065F46;font-weight:800;" id="gnToast">{toast_txt}</div>' if toast_txt else ''}
        <div class="gn-out">{out_blk}</div>
      </div>
    """
    return {"url": url_str, "css": custom_css, "html": body_html, "accent": accent_c, "controls": js_controls, "steps": steps}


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
    is_wide = width > height
    sc = min(width, height) / 1080.0
    pad_x = int((24 if not is_wide else 56) * sc)
    hl_px = int((44 if not is_wide else 34) * sc)

    built = _build_platform_main_markup(plat_key, vd, sc, is_wide)
    accent_hex = built["accent"]
    h_white = html.escape(str(vd.get("headline_white") or ""))
    h_accent = html.escape(str(vd.get("headline_accent") or ""))

    state_json = json.dumps({
        "controls": built["controls"],
        "steps": vd.get("console_steps") or built["steps"],
        "action_p": float(vd.get("action_p", 0.56)),
        "open_p": float((vd.get("output_drawer") or {}).get("open_p", 0.62)),
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: radial-gradient(circle at 50% 8%, {accent_hex}22 0%, #090D16 55%, #04060B 100%);
    color: #F8FAFC; font-family: "Inter", "Segoe UI", "Nirmala UI", sans-serif;
  }}
  .root {{
    position: relative; width: 100%; height: 100%;
    display: flex; flex-direction: column;
    padding: {int(24*sc)}px {pad_x}px {int(26*sc)}px; gap: {int(12*sc)}px;
  }}
  .top-row {{ display: flex; align-items: center; justify-content: flex-start; }}
  .wm-pill {{
    padding: {int(7*sc)}px {int(18*sc)}px; border-radius: 999px;
    background: rgba(15,23,42,0.92); border: 1.5px solid rgba(148,163,184,0.32);
    font-size: {int(21*sc)}px; font-weight: 800; color: #FFFFFF;
  }}
  .wm-pill .at {{ color: #FB923C; }}
  .headline {{
    text-align: center; font-size: {hl_px}px; font-weight: 900; line-height: 1.12;
    color: #FFFFFF; text-shadow: 0 4px 18px rgba(0,0,0,0.65);
  }}
  .headline .acc {{ color: {accent_hex}; }}
  .browser-shell {{
    flex: 1; min-height: 0; display: flex; flex-direction: column;
    border-width: 2px; border-style: solid; border-radius: {int(16*sc)}px; overflow: hidden;
    box-shadow: 0 24px 66px rgba(0,0,0,0.75);
  }}
  .browser-bar {{
    display: flex; align-items: center; gap: 10px;
    padding: {int(9*sc)}px {int(14*sc)}px; background: #1E2430; border-bottom: 1px solid #334155;
  }}
  .win-dots {{ display: flex; gap: 6px; }}
  .wdot {{ width: {int(11*sc)}px; height: {int(11*sc)}px; border-radius: 50%; }}
  .url-pill {{
    flex: 1; display: flex; align-items: center; gap: 8px;
    padding: {int(5*sc)}px {int(12*sc)}px; border-radius: 8px;
    background: #111622; color: #CBD5E1; font-family: "Cascadia Code", monospace;
    font-size: {int(14*sc)}px; white-space: nowrap; overflow: hidden;
  }}
  {built["css"]}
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
        <div class="win-dots"><div class="wdot" style="background:#FF5F56"></div><div class="wdot" style="background:#FFBD2E"></div><div class="wdot" style="background:#27C93F"></div></div>
        <div class="url-pill"><span style="color:#34D399;">🔒</span><span>{built["url"]}</span></div>
      </div>
      {built["html"]}
    </div>
  </div>
  <div class="ripple-ring" id="ripple1"></div>
  <div class="ripple-ring" id="ripple2"></div>
  <svg class="mouse-cursor" id="mouseCursor" viewBox="0 0 28 28">
    <path d="M4 3 L22 14 L13 16 L17 24 L13.5 25.5 L9.5 17.5 L4 22 Z" fill="#FFFFFF" stroke="#0B1324" stroke-width="2.4" stroke-linejoin="round"/>
  </svg>
  <script>
    const STATE = {state_json};

    function getTargetXY(targetId) {{
      const sh = document.getElementById('browserShell').getBoundingClientRect();
      if (targetId === 'rest') return [sh.left + sh.width * 0.55, sh.top + sh.height * 0.25];
      const el = document.getElementById(targetId);
      if (el) {{
        const r = el.getBoundingClientRect();
        return [r.left + r.width * 0.52, r.top + r.height * 0.52];
      }}
      return [sh.left + sh.width * 0.65, sh.top + sh.height * 0.35];
    }}

    window.__setStudioProgress = function(wp, lp) {{
      const p = Math.max(0, Math.min(1, Number(wp) || 0));
      const t = Math.max(0, Math.min(1, Number(lp !== undefined ? lp : p) || 0));

      (STATE.controls || []).forEach(c => {{
        const el = document.getElementById(c.id);
        const txtEl = document.getElementById(c.id + '_txt');
        const cp = Number(c.p || 0.2);
        if (el) el.classList.toggle('active-ctl', Math.abs(t - cp) < 0.13);

        if (c.kind === 'input' && c.animate_type && txtEl) {{
          const full = String(c.value || '');
          const frac = Math.max(0, Math.min(1, (t - cp + 0.02) / 0.16));
          txtEl.textContent = full.slice(0, Math.round(full.length * frac));
        }} else if (c.kind === 'select' && txtEl) {{
          txtEl.textContent = t >= cp ? String(c.value || '') : String(c.before_value || '');
        }} else if (c.kind === 'toggle' && el && txtEl) {{
          const isOn = t >= cp ? Boolean(c.end_on) : Boolean(c.start_on);
          el.classList.toggle('on', isOn);
          txtEl.textContent = isOn ? c.on_label : c.off_label;
        }}
      }});

      const ab = document.getElementById('actionBtn');
      const aP = Number(STATE.action_p || 0.56);
      if (ab) ab.classList.toggle('clicked', t >= aP && t <= aP + 0.16);

      document.querySelectorAll('.res-row').forEach(el => {{
        const dp = parseFloat(el.dataset.p || '0.62');
        el.style.opacity = Math.max(0, Math.min(1, (p - dp + 0.08) / 0.12)).toFixed(3);
      }});

      ['afToast', 'gnToast'].forEach(tid => {{
        const te = document.getElementById(tid);
        if (te) {{
          const tf = Math.max(0, Math.min(1, (t - Number(STATE.open_p || 0.62) - 0.03) / 0.12));
          te.style.opacity = tf.toFixed(3);
          te.style.transform = `translateY(${{(8 * (1 - tf)).toFixed(1)}}px)`;
        }}
      }});

      const steps = (STATE.steps || []).slice().sort((a, b) => Number(a.p || 0) - Number(b.p || 0));
      if (steps.length > 0) {{
        const glideDur = 0.10;
        let fromT = 'rest', toT = steps[0].target, segP = 1.0;
        const ni = steps.findIndex(s => t < Number(s.p || 0));
        if (ni === -1) {{ fromT = toT = steps[steps.length - 1].target; }}
        else {{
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
          const age = t - Number(steps[i].p || 0);
          if (steps[i].click !== false && age >= 0 && age <= 0.34) clickStep = steps[i];
        }}
        const r1 = document.getElementById('ripple1'), r2 = document.getElementById('ripple2');
        if (clickStep) {{
          const rp = (t - Number(clickStep.p || 0)) / 0.34;
          const [rx, ry] = getTargetXY(clickStep.target);
          [r1, r2].forEach((ri, idx_r) => {{
            const sz = (idx_r === 0 ? 18 : 10) + rp * (idx_r === 0 ? 96 : 56);
            ri.style.left = rx.toFixed(1) + 'px'; ri.style.top = ry.toFixed(1) + 'px';
            ri.style.width = sz.toFixed(1) + 'px'; ri.style.height = sz.toFixed(1) + 'px';
            ri.style.opacity = ((1 - rp) * (idx_r === 0 ? 1.0 : 0.85)).toFixed(3);
          }});
        }} else {{ r1.style.opacity = '0'; r2.style.opacity = '0'; }}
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
    """Multi-platform official console walkthroughs matching Oracle, AWS Glue, Snowflake, Airflow, Antigravity & Data Engineering pipelines."""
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
                "narration": "Step 1: Oracle SQL Developer मध्ये जाऊन `HR.ORDERS_PROD` मधून incremental CDC extract query टेस्ट करूया.",
                "visual_data": {
                    "platform": "oracle",
                    "headline_white": "Step 1: Oracle",
                    "headline_accent": "Source Extract",
                    "panel_title": "HR.ORDERS_PROD Extract",
                    "settings_fields": [
                        {"kind": "select", "label": "Connection", "before_value": "Choose DB...", "value": "ORCL_PROD_CDC (TLS)", "p": 0.16},
                        {"kind": "input", "label": "Watermark", "value": "UPDATED_AT >= :last_sync", "p": 0.34, "animate_type": True},
                    ],
                    "code_lines": [
                        "SELECT order_id, cust_id, total_inr, updated_at",
                        "FROM HR.ORDERS_PROD",
                        "WHERE updated_at >= SYSTIMESTAMP - INTERVAL '15' MINUTE;",
                    ],
                    "action_btn": "▶ Run Statement",
                    "action_p": 0.56,
                    "output_drawer": {
                        "mode": "table", "metric": "12,480 rows fetched ✓", "open_p": 0.60,
                        "table": {
                            "headers": ["ORDER_ID", "CUST_ID", "TOTAL_INR", "UPDATED_AT"],
                            "rows": [
                                ["9014", "C-104", "18,500", "15:20:01"],
                                ["9015", "C-219", "42,900", "15:21:14"],
                                ["9016", "C-308", "9,400", "15:22:08"],
                                ["9017", "C-412", "61,200", "15:23:45"],
                            ],
                        },
                    },
                },
            },
            {
                "role": "problem",
                "sfx_cue": "pop_snap",
                "narration": "Step 2: AWS Glue Visual Studio मध्ये Visual DAG, G.2X Auto-Scale DPU आणि S3 Parquet PySpark script सेट करूया.",
                "visual_data": {
                    "platform": "aws",
                    "headline_white": "Step 2: AWS Glue",
                    "headline_accent": "Visual ETL & S3",
                    "panel_title": "oracle_to_s3_bronze",
                    "settings_fields": [
                        {"kind": "select", "label": "Worker type", "before_value": "G.1X (4 vCPU)", "value": "G.2X (10 DPU)", "p": 0.16},
                        {"kind": "input", "label": "S3 Target Path", "value": "s3://lakehouse-prod/orders/", "p": 0.34, "animate_type": True},
                    ],
                    "code_lines": [
                        "df = glueContext.read.format('jdbc').load()",
                        "clean = df.dropDuplicates(['order_id'])",
                        "clean.write.mode('append').parquet('s3://lakehouse-prod/orders/')",
                    ],
                    "action_btn": "Save & Run",
                    "action_p": 0.56,
                    "output_drawer": {
                        "mode": "terminal", "open_p": 0.60,
                        "lines": ["✓ SUCCEEDED (24s)", "✓ Read 12,480 rows · Deduped 14", "✓ Wrote Parquet -> s3://lakehouse-prod/orders/"],
                    },
                },
            },
            {
                "role": "solution",
                "sfx_cue": "success_chime",
                "narration": "Step 3: Snowflake Snowsight मध्ये database schema उघडा, `COMPUTE_WH` निवडा आणि `COPY INTO` ने `ORDERS_GOLD` लोड करा!",
                "visual_data": {
                    "platform": "snowflake",
                    "headline_white": "Step 3: Snowflake",
                    "headline_accent": "Schema & Load",
                    "panel_title": "ANALYTICS_DW · Load Worksheet",
                    "settings_fields": [
                        {"kind": "select", "label": "Warehouse", "before_value": "XSMALL_WH", "value": "COMPUTE_WH (M)", "p": 0.16},
                        {"kind": "toggle", "label": "Auto-Suspend", "start_on": False, "end_on": True, "on_label": "60s ON", "off_label": "OFF", "p": 0.34},
                    ],
                    "code_lines": [
                        "CREATE SCHEMA IF NOT EXISTS ANALYTICS_DW.PROD;",
                        "COPY INTO ANALYTICS_DW.PROD.ORDERS_GOLD",
                        "FROM @S3_BRONZE_STAGE/orders/",
                        "FILE_FORMAT = (TYPE = PARQUET);",
                    ],
                    "action_btn": "▶",
                    "action_p": 0.56,
                    "output_drawer": {
                        "mode": "table", "metric": "12,466 rows loaded · 410ms", "open_p": 0.60,
                        "table": {
                            "headers": ["file", "status", "rows_loaded", "errors_seen"],
                            "rows": [
                                ["orders_001.parquet", "LOADED", "4,200", "0"],
                                ["orders_002.parquet", "LOADED", "4,150", "0"],
                                ["orders_003.parquet", "LOADED", "4,116", "0"],
                            ],
                        },
                    },
                },
            },
            {
                "role": "cta",
                "sfx_cue": "sticky_pop",
                "narration": f"Step 4: Apache Airflow Grid View मध्ये DAG ON करा, Cron schedule लिहा, Trigger दाबा आणि Slack Ops Alert बघा! {cta_note}",
                "visual_data": {
                    "platform": "airflow",
                    "headline_white": "Step 4: Airflow",
                    "headline_accent": "Schedule & Alert",
                    "panel_title": "oracle_aws_snowflake_sync",
                    "settings_fields": [
                        {"kind": "toggle", "label": "DAG Toggle", "start_on": False, "end_on": True, "on_label": "ACTIVE", "off_label": "PAUSED", "p": 0.16},
                        {"kind": "input", "label": "Cron Schedule", "value": "0 */2 * * *  (Every 2h)", "p": 0.36, "animate_type": True},
                    ],
                    "action_btn": "▶ Trigger DAG",
                    "action_p": 0.56,
                    "notification_toast": "🔔 Slack #data-alerts: Oracle→Snowflake Sync 12,466 rows ✓",
                    "output_drawer": {
                        "mode": "dag_tasks", "open_p": 0.60,
                        "tasks": [
                            {"name": "oracle_cdc_extract", "state": "success"},
                            {"name": "aws_glue_spark_etl", "state": "success"},
                            {"name": "snowflake_copy_into", "state": "success"},
                            {"name": "slack_ops_alert", "state": "success"},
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
                "narration": "Antigravity मध्ये नवीन Agent Feature सेट करण्यासाठी Model निवडा, Auto-Verify Sandbox ON करा आणि रन करा.",
                "visual_data": {
                    "platform": "antigravity",
                    "headline_white": "Antigravity:",
                    "headline_accent": "New Feature UI",
                    "panel_title": "Agentic Feature Settings",
                    "settings_fields": [
                        {"kind": "select", "label": "Model Engine", "before_value": "Standard", "value": "Gemini 3 Flash · Agentic", "p": 0.16},
                        {"kind": "toggle", "label": "Auto-Verify Sandbox", "start_on": False, "end_on": True, "on_label": "ENABLED", "off_label": "OFF", "p": 0.34},
                        {"kind": "input", "label": "Prompt", "value": "Build & test ETL pipeline", "p": 0.46, "animate_type": True},
                    ],
                    "action_btn": "▶ Run Workflow",
                    "action_p": 0.60,
                    "notification_toast": "✅ Agent Mode + Live Sandbox Verified!",
                    "output_drawer": {"mode": "terminal", "open_p": 0.64, "lines": ["✓ Plan generated (4 steps)", "✓ All automated tests passed"]},
                },
            },
            {
                "role": "cta",
                "sfx_cue": "success_chime",
                "narration": f"अशा प्रकारे Antigravity च्या अधिकृत workspace मधून सर्व steps auto-verify होतात! {cta_note}",
                "visual_data": {
                    "platform": "antigravity",
                    "headline_white": "Verified",
                    "headline_accent": "Output Trace",
                    "panel_title": "Workflow Execution",
                    "code_lines": ["plan = agent.plan('Oracle -> Snowflake')", "assert agent.verify(plan) == True"],
                    "action_btn": "▶ Deploy",
                    "action_p": 0.54,
                    "output_drawer": {"mode": "terminal", "open_p": 0.58, "lines": [f"✓ Live Server 200 OK · {cta_note}"]},
                },
            },
        ]
    elif "airflow" in low:
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "key_tick",
                "narration": "Airflow Grid मध्ये वरचा Switch ON करा आणि Schedule Cron बदलून Trigger दाबा.",
                "visual_data": {
                    "platform": "airflow",
                    "headline_white": "Airflow Grid:",
                    "headline_accent": "Modify Schedule",
                    "panel_title": "etl_daily_warehouse",
                    "settings_fields": [
                        {"kind": "toggle", "label": "DAG Toggle", "start_on": False, "end_on": True, "on_label": "ACTIVE", "off_label": "PAUSED", "p": 0.16},
                        {"kind": "input", "label": "Cron Schedule", "value": "30 2 * * *  (02:30 UTC)", "p": 0.36, "animate_type": True},
                    ],
                    "action_btn": "▶ Trigger DAG",
                    "action_p": 0.56,
                    "notification_toast": "🔔 Schedule Saved: Daily 02:30 UTC · Failure Email Active ✓",
                    "output_drawer": {"mode": "dag_tasks", "open_p": 0.60},
                },
            },
            {
                "role": "cta",
                "sfx_cue": "success_chime",
                "narration": f"जर cron काढायचा असेल तर DAG मध्ये `schedule=None` करा! {cta_note}",
                "visual_data": {
                    "platform": "airflow",
                    "headline_white": "Manual Mode:",
                    "headline_accent": "schedule=None",
                    "panel_title": "etl_manual_only",
                    "settings_fields": [
                        {"kind": "toggle", "label": "DAG Toggle", "start_on": True, "end_on": False, "on_label": "ACTIVE", "off_label": "PAUSED", "p": 0.22},
                        {"kind": "input", "label": "Cron Schedule", "value": "None (Manual Trigger Only)", "p": 0.40, "animate_type": True},
                    ],
                    "action_btn": "▶ Trigger Manual",
                    "action_p": 0.58,
                    "notification_toast": "✓ Cron Removed — Runs only on manual Trigger!",
                    "output_drawer": {"mode": "dag_tasks", "open_p": 0.62},
                },
            },
        ]
    else:
        p_choice = (
            "snowflake" if "snowflake" in low or "sql" in low
            else ("gcp" if "gcp" in low or "bigquery" in low
            else ("databricks" if "databricks" in low or "spark" in low else "aws"))
        )
        short_t = " ".join(str(topic or "Cloud Data Pipeline").strip().split()[:4])
        scenes = [
            {
                "role": "hook",
                "sfx_cue": "key_tick",
                "narration": f"अधिकृत {p_choice.upper()} पोर्टलमध्ये `{short_t}` साठी कॉन्फिगरेशन आणि स्क्रिप्ट लाईव्ह कसे चालवतात ते बघा.",
                "visual_data": {
                    "platform": p_choice,
                    "headline_white": f"{p_choice.upper()} Console:",
                    "headline_accent": short_t[:20],
                    "panel_title": short_t,
                    "action_btn": "▶ Execute" if p_choice == "snowflake" else "Save & Run",
                    "action_p": 0.56,
                    "code_lines": [f"-- {short_t} official workflow", "SELECT status, COUNT(*) AS rows FROM prod_sync GROUP BY status;"],
                    "output_drawer": {"mode": "table", "open_p": 0.60, "table": {"headers": ["pipeline", "status", "rows"], "rows": [[short_t[:16], "LOADED", "10,240"]]}},
                },
            },
            {
                "role": "cta",
                "sfx_cue": "success_chime",
                "narration": f"अशा प्रकारे अधिकृत डॅशबोर्डवर सेटिंग्ज व आउटपुट तपासून प्रोडक्शनमध्ये deploy करा! {cta_note}",
                "visual_data": {
                    "platform": p_choice,
                    "headline_white": "Verified",
                    "headline_accent": "Production Sync!",
                    "panel_title": f"{short_t} Verified",
                    "action_btn": "▶ Trigger",
                    "action_p": 0.54,
                    "output_drawer": {"mode": "terminal", "open_p": 0.58, "lines": [f"✓ {short_t} Verified ✓", cta_note]},
                },
            },
        ]

    if len(scenes) == 2:
        s_mid = dict(scenes[1])
        s_mid["role"] = "proof"
        scenes.append(s_mid)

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

    prompt = f"""You are Studio V32 Official Console & Data Engineering Walkthrough Director.
Create a complete, authentic portal walkthrough reel JSON for topic: "{topic}"
Audience: {audience_level} | Hook: {hook_style} | Final CTA: {cta_note}
Target Scenes: {sc_guide}
{lang_instr}

Every scene renders inside that platform's GENUINE distinct UI:
- `"oracle"`: OCI Redwood SQL Developer Web (Navigator tree + SQL worksheet + results)
- `"aws"`: AWS Glue Studio Cloudscape (Squid-Ink navbar + Visual DAG nodes + Script + right Properties panel)
- `"snowflake"`: Snowflake Snowsight (Light clean UI + DB Object Explorer + Warehouse dropdown + Blue Play `▶` + Results)
- `"airflow"`: Apache Airflow Web UI (Light/Blue navbar + DAG Pause/Active Switch + Cron Schedule + Grid Task Squares + Slack Alert Toast)
- `"antigravity"`: Google Antigravity IDE Workspace (Model & Feature Toggles + Agent Run Output)
- `"gcp"` / `"databricks"`

Return STRICT JSON:
{{ "scenes": [ {{ "scene_id": 1, "role": "hook|problem|solution|proof|cta", "sfx_cue": "key_tick|pop_snap|sticky_pop|success_chime", "narration": "...", "visual_data": {{ "platform": "...", "headline_white": "...", "headline_accent": "...", "panel_title": "...", "settings_fields": [...], "code_lines": [...], "action_btn": "...", "notification_toast": "...", "output_drawer": {{...}} }} }} ] }}"""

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
