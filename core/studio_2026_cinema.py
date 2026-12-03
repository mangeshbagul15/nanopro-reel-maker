"""
Studio V33-V38 — Six 2026 Trending 3D/Isometric Tech Reel Engines
================================================================
1. v33_spline_3d_world   : Pixar / Spline 3D Isometric World (3D Towers, Highway Cubes, Mascot, Sparks)
2. v34_spatial_glass     : Apple VisionOS / Linear Spatial Glassmorphism 3D (Z-Depth Frosted Cards)
3. v35_hologram_warroom  : Sci-Fi Hologram War Room (Projector Emitter, 3D Wireframe Pipe, Rewind Beam)
4. v36_vector_motion_pop : Kurzgesagt 3D Cel-Shaded Vector Pop (Beveled Pipes, Fluid Flow, Switch Mascot)
5. v37_miniature_diorama : 3D Miniature Diorama Factory (Vault, Conveyor Belt, Crane & Toll Barrier)
6. v38_xray_circuit      : Apple Chip Hardware X-Ray Cutaway (Translucent 3D Cube, Golden PCB Traces)

Driven deterministically at 30/60 FPS via `window.__setStudioProgress(wp, lp)` in Playwright Chromium.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.config import (
    DEFAULT_WATERMARK,
    FORMAT_SPECS,
    GEMINI_API_KEY,
    GROQ_API_KEY,
    OUTPUT_DIR,
    VIDEO_FPS,
)
from core.tone_engine import get_tone_profile

CINEMA_2026_MODES: Tuple[str, ...] = (
    "v33_spline_3d_world",
    "v34_spatial_glass",
    "v35_hologram_warroom",
    "v36_vector_motion_pop",
    "v37_miniature_diorama",
    "v38_xray_circuit",
)

CINEMA_2026_MODE_OPTIONS: List[Tuple[str, str]] = [
    ("v33_spline_3d_world", "🧊 Studio V33 — 2026 Pixar / Spline 3D Isometric World (Any Topic · 3D Pipes & Cubes)"),
    ("v34_spatial_glass", "🪟 Studio V34 — 2026 Apple VisionOS Spatial Glassmorphism 3D (Titanium · Z-Depth Glass)"),
    ("v35_hologram_warroom", "🛸 Studio V35 — 2026 Sci-Fi Hologram War Room (3D Wireframe Projection · Rewind Lasers)"),
    ("v36_vector_motion_pop", "🎨 Studio V36 — 2026 Kurzgesagt 3D Vector Motion Pop (Cel-Shaded Pipes · Switch Mascot)"),
    ("v37_miniature_diorama", "🏗️ Studio V37 — 2026 3D Miniature Diorama Factory (Conveyor Belt · Crane & Toll Gate)"),
    ("v38_xray_circuit", "💎 Studio V38 — 2026 Apple Hardware X-Ray Cutaway (Translucent 3D Cube · Golden PCB Traces)"),
]

_STYLE_LABELS: Dict[str, str] = {
    "v33_spline_3d_world": "Spline 3D World",
    "v34_spatial_glass": "VisionOS Spatial Glass",
    "v35_hologram_warroom": "Hologram War Room",
    "v36_vector_motion_pop": "Vector 3D Motion Pop",
    "v37_miniature_diorama": "Miniature Diorama",
    "v38_xray_circuit": "Hardware X-Ray Cutaway",
}

_ACCENT_HEX: Dict[str, str] = {
    "crimson": "#F43F5E",
    "rose": "#F43F5E",
    "amber": "#F59E0B",
    "gold": "#FBBF24",
    "cyan": "#38BDF8",
    "emerald": "#10B981",
    "purple": "#A855F7",
    "mint": "#34D399",
}


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


def _extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    raw = str(text or "").strip()
    if "```" in raw:
        m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
        if m:
            raw = m.group(1).strip()
    s, e = raw.find("{"), raw.rfind("}")
    if s != -1 and e > s:
        try:
            obj = json.loads(raw[s : e + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            return None
    return None


def _is_batch_recovery_topic(topic: str) -> bool:
    low = f" {str(topic or '').lower()} "
    hits = sum(
        1
        for k in ("sod", "bod", "eod", "sla", "batch", "restart", "recovery", "rollback", "dependency", "checkpoint", "control-m", "autosys")
        if k in low
    )
    return hits >= 2


def _fallback_batch_recovery_scenes(
    topic: str,
    style_key: str,
    watermark: str,
    tone: str,
    cta_style: str,
    cta_keyword: str,
) -> List[Dict[str, Any]]:
    prof = get_tone_profile(tone)
    lang_hi = "hindi" in prof.get("key", "") or "hinglish" in prof.get("key", "") or any(
        w in topic.lower() for w in ("kya", "kaise", "hai", "aur", "mein", "kar", "ho")
    )
    cta_nar = (
        f"Production batch runbook chahiye toh comment karo '{cta_keyword.strip().upper()}'!"
        if cta_style == "comment_keyword" and cta_keyword.strip()
        else (
            "Save aur share karo har Data Engineer aur SRE ke saath!"
            if lang_hi
            else "Save and share this production batch recovery runbook!"
        )
    )
    return [
        {
            "scene_id": 1,
            "role": "hook",
            "duration": 5.2,
            "sfx_cue": "alert_ping",
            "narration": (
                "Subah 6 baje market khulne se pehle agar EOD batch SLA breach karne lage, toh P1 alert par kya karte hain?"
                if lang_hi
                else "At 04:42 AM before market open, when EOD batch threatens a 06:00 SLA breach, here is the exact response."
            ),
            "visual_data": {
                "style_key": style_key,
                "stage_kind": "breach_clock",
                "accent_color": "crimson",
                "badge": "P1 SLA BREACH • 04:42 AM",
                "kicker": "SOD · BOD · EOD COMMAND",
                "headline_white": "06:00 AM",
                "headline_accent": "SLA Breach!",
                "left_label": "SOD 07:00",
                "mid_label": "EOD 22:00",
                "right_label": "BOD 08:30",
                "fault_label": "+42m LATE",
                "clock_pct": 84,
                "code_lines": [
                    "[ALERT] EOD_FIN_LEDGER ETA: 06:42 AM",
                    "[BLOCK] BOD_DATE_ROLL waiting on EOD_GL",
                ],
                "kpis": ["WINDOW: 480m", "ETA: 06:42 AM", "BREACH: +42m"],
                "action_label": "OPEN TRIAGE",
                "watermark": watermark,
            },
        },
        {
            "scene_id": 2,
            "role": "problem",
            "duration": 5.5,
            "sfx_cue": "error_buzz",
            "narration": (
                "Pehle DAG mein dekhte hain kaunsi upstream file ya dependency fail hui — missing feed par downstream BOD gate auto-hold hota hai!"
                if lang_hi
                else "First inspect the dependency DAG: a missing upstream settlement file blocks downstream GL posting and holds BOD roll."
            ),
            "visual_data": {
                "style_key": style_key,
                "stage_kind": "pipeline_trap",
                "accent_color": "amber",
                "badge": "DEPENDENCY DAG TRAP",
                "kicker": "FILE SENSOR & UPSTREAM GATE",
                "headline_white": "Missing File",
                "headline_accent": "DAG Blocked!",
                "left_label": "ORACLE",
                "mid_label": "AWS GLUE",
                "right_label": "SNOWFLAKE",
                "fault_label": "FILE MISSING!",
                "downstream_labels": ["EOD_GL_POST", "BOD_DATE_ROLL"],
                "code_lines": [
                    "FileNotFound: s3://feeds/settle_T0.parquet",
                    "Status: Retry 3/3 Failed · BOD Gate HELD",
                ],
                "kpis": ["UPSTREAM: 2/3", "BLOCKED: 6 JOBS", "BOD: HELD T-1"],
                "action_label": "INSPECT SENSOR",
                "watermark": watermark,
            },
        },
        {
            "scene_id": 3,
            "role": "architecture",
            "duration": 5.5,
            "sfx_cue": "switch_pop",
            "narration": (
                "Ab triage rule simple hai: late file ke liye Restart, aadhe ruke job ke liye Checkpoint Recovery, aur corrupt data ke liye Atomic Rollback!"
                if lang_hi
                else "Now apply the SRE rule: Restart for late transient files, Checkpoint Recovery mid-batch, and Atomic Rollback for bad writes."
            ),
            "visual_data": {
                "style_key": style_key,
                "stage_kind": "decision_matrix",
                "accent_color": "cyan",
                "badge": "SRE DECISION MATRIX",
                "kicker": "RESTART · RECOVERY · ROLLBACK",
                "headline_white": "Pick Exact",
                "headline_accent": "Recovery!",
                "left_label": "1. RESTART",
                "mid_label": "2. CHECKPOINT",
                "right_label": "3. ROLLBACK",
                "fault_label": "CHECKPOINT ⚡",
                "code_lines": [
                    "Late File -> Rerun Failed Task In-Place",
                    "60% Crash -> Resume Watermark + MERGE",
                ],
                "kpis": ["RESTART: ~3m", "DUPES: 0 ROWS", "ROLLBACK: ATOMIC"],
                "action_label": "SELECT MODE #2",
                "watermark": watermark,
            },
        },
        {
            "scene_id": 4,
            "role": "solution",
            "duration": 6.0,
            "sfx_cue": "click_snap",
            "narration": (
                "Checkpoint recovery mein Control-M ya Airflow last committed offset read karta hai aur idempotent MERGE zero duplicate rows ensure karta hai!"
                if lang_hi
                else "Checkpoint recovery resumes from the last committed offset watermark using idempotent SQL MERGE so zero duplicates enter the ledger."
            ),
            "visual_data": {
                "style_key": style_key,
                "stage_kind": "checkpoint_lab",
                "accent_color": "emerald",
                "badge": "CHECKPOINT RECOVERY • 60->100%",
                "kicker": "CONTROL-M + IDEMPOTENT MERGE",
                "headline_white": "Checkpoint",
                "headline_accent": "Zero Dupes!",
                "left_label": "PART 1..3 ✓",
                "mid_label": "CKPT #03",
                "right_label": "PART 4..5 ✓",
                "fault_label": "60% -> 100%",
                "progress_from": 60,
                "progress_to": 100,
                "code_lines": [
                    "MERGE INTO eod_ledger t USING stg_ckpt s",
                    "ON t.txn_id = s.txn_id WHEN NOT MATCHED",
                    "AND s.offset > :last_ckpt THEN INSERT *;",
                ],
                "kpis": ["OFFSET: #03", "MERGED: +4.0M", "DUPES: 0"],
                "action_label": "▶ RESUBMIT CKPT",
                "watermark": watermark,
            },
        },
        {
            "scene_id": 5,
            "role": "proof",
            "duration": 5.8,
            "sfx_cue": "whoosh_deep",
            "narration": (
                "Agar corrupt ya partial data write ho gaya, toh batch_run_id delete karke pre-EOD snapshot v418 par atomic rollback karte hain!"
                if lang_hi
                else "If corrupt rows landed, purge the bad batch_run_id or rewind to pre-EOD snapshot v418 while keeping BOD business date locked."
            ),
            "visual_data": {
                "style_key": style_key,
                "stage_kind": "snapshot_rollback",
                "accent_color": "purple",
                "badge": "SNAPSHOT ROLLBACK • v418",
                "kicker": "ATOMIC REVERT & BOD HOLD",
                "headline_white": "Rollback",
                "headline_accent": "v418 Clean!",
                "left_label": "v419 BAD -$4.2M",
                "mid_label": "REWIND ⏪",
                "right_label": "v418 CLEAN ✓",
                "fault_label": "BOD HELD 🔒",
                "code_lines": [
                    "DELETE FROM eod_gl WHERE run_id='EOD_991';",
                    "RESTORE TABLE pos_snap TO VERSION 418;",
                ],
                "kpis": ["BAD RUN: PURGED", "SNAPSHOT: v418", "BOD GATE: SAFE"],
                "action_label": "⏪ RESTORE v418",
                "watermark": watermark,
            },
        },
        {
            "scene_id": 6,
            "role": "cta",
            "duration": 5.0,
            "sfx_cue": "success_chime",
            "narration": (
                f"4x parallel shards se batch 05:54 AM pe complete hokar SLA bach jata hai aur BOD T+1 safely roll hota hai! {cta_nar}"
                if lang_hi
                else f"4x parallel catch-up shards finish at 05:54 AM, saving the 06:00 SLA with zero recon breaks! {cta_nar}"
            ),
            "visual_data": {
                "style_key": style_key,
                "stage_kind": "parallel_victory",
                "accent_color": "emerald",
                "badge": "05:54 AM • SLA SAVED ✓",
                "kicker": "4x PARALLEL CATCH-UP & RECON",
                "headline_white": "05:54 AM",
                "headline_accent": "SLA Saved!",
                "left_label": "SERIAL: 06:42 ✕",
                "mid_label": "4x SHARDS ⚡",
                "right_label": "SAVED: 05:54 ✓",
                "fault_label": "+6m BUFFER",
                "code_lines": [
                    "Control Totals: 99.999% MATCH (0 Breaks)",
                    "BOD_DATE_ROLL -> T+1 Market Open READY ✓",
                ],
                "kpis": ["FINISH: 05:54", "BUFFER: +6 MIN", "BREAKS: 0 ✓"],
                "action_label": "BOD GREEN ✓",
                "watermark": watermark,
            },
        },
    ]


def _generate_cinema_llm(
    topic: str,
    style_key: str,
    tone: str,
    duration_mode: str,
    audience_level: str,
    hook_style: str,
    cta_style: str,
    cta_keyword: str,
) -> Optional[Dict[str, Any]]:
    prof = get_tone_profile(tone)
    lang_hint = "Hinglish (natural conversational Hindi-English tech tone)" if "hindi" in prof.get("key", "") or any(
        k in topic.lower() for k in ("kaise", "kya", "aur", "mein", "kar", "ho")
    ) else "crisp punchy modern English"
    sc_cnt = "4-5 scenes (~30-42s)" if duration_mode == "short" else ("7-8 scenes (~55-80s)" if duration_mode == "deep_dive" else "5-6 scenes (~40-58s)")
    cta_txt = f"Comment '{cta_keyword.strip().upper()}'" if cta_style == "comment_keyword" and cta_keyword.strip() else "Crisp Save & Share takeaway"

    prompt = f"""You are the Director for "{_STYLE_LABELS.get(style_key, style_key)}" — a viral 2026 3D/Isometric tech reel engine.
Topic/Scenario: "{topic}"
Target Length: {sc_cnt} | Tone: {prof.get('label')} | Audience: {audience_level} | Hook: {hook_style} | CTA: {cta_txt}
Narration language style: {lang_hint}.

Return ONLY valid JSON:
{{
  "title": "Short video title",
  "scenes": [
    {{
      "scene_id": 1,
      "role": "hook|problem|architecture|solution|proof|cta",
      "duration": 5.2,
      "narration": "Crisp 1-2 sentence spoken narration strictly about this exact topic.",
      "visual_data": {{
        "stage_kind": "breach_clock|pipeline_trap|decision_matrix|checkpoint_lab|snapshot_rollback|parallel_victory",
        "accent_color": "crimson|amber|cyan|emerald|purple",
        "badge": "SHORT UPPERCASE BADGE",
        "kicker": "2-4 WORD SUBHEADER",
        "headline_white": "1-2 Bold Words",
        "headline_accent": "1-2 Accent Words!",
        "left_label": "SHORT NODE 1",
        "mid_label": "SHORT NODE 2",
        "right_label": "SHORT NODE 3",
        "fault_label": "SHORT STATUS/ALERT",
        "downstream_labels": ["DOWNSTREAM_1", "DOWNSTREAM_2"],
        "progress_from": 40,
        "progress_to": 100,
        "code_lines": ["Exact topic SQL/Python/CLI line 1", "Line 2"],
        "kpis": ["METRIC 1", "METRIC 2", "METRIC 3"],
        "action_label": "ACTION BTN"
      }}
    }}
  ]
}}"""

    raw_txt = ""
    if GEMINI_API_KEY:
        try:
            from google import genai
            cl = genai.Client(api_key=GEMINI_API_KEY)
            for m in ("gemini-2.5-flash", "gemini-2.0-flash"):
                try:
                    resp = cl.models.generate_content(model=m, contents=prompt)
                    if resp and getattr(resp, "text", None):
                        raw_txt = resp.text
                        break
                except Exception:
                    continue
        except Exception:
            pass
    if not raw_txt and GROQ_API_KEY:
        try:
            from groq import Groq
            gcl = Groq(api_key=GROQ_API_KEY)
            r = gcl.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.45,
                max_tokens=2200,
            )
            raw_txt = r.choices[0].message.content or ""
        except Exception:
            pass

    parsed = _extract_json_obj(raw_txt)
    if parsed and isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 3:
        return parsed
    return None


def generate_cinema_2026_timeline(
    topic: str,
    mode_key: str = "v33_spline_3d_world",
    tone: str = "auto_2026_director",
    duration_mode: str = "auto",
    voice: str = "",
    watermark: str = DEFAULT_WATERMARK,
    audience_level: str = "mid_senior",
    hook_style: str = "ai_auto",
    cta_style: str = "save_share",
    cta_keyword: str = "",
) -> Dict[str, Any]:
    """Builds a topic-accurate 2026 3D/Isometric storyboard for any of V33-V38."""
    style_key = mode_key if mode_key in CINEMA_2026_MODES else "v33_spline_3d_world"
    llm_res = _generate_cinema_llm(
        topic, style_key, tone, duration_mode, audience_level, hook_style, cta_style, cta_keyword
    )

    if llm_res:
        raw_scenes = llm_res["scenes"]
    elif _is_batch_recovery_topic(topic):
        raw_scenes = _fallback_batch_recovery_scenes(topic, style_key, watermark, tone, cta_style, cta_keyword)
    else:
        # Clean universal dynamic fallback for any non-batch topic
        words = [w for w in re.split(r"[^a-zA-Z0-9_]+", topic) if len(w) >= 3][:4] or ["System", "Pipeline", "Engine"]
        t_short = " ".join(words[:2]).title()
        raw_scenes = [
            {
                "scene_id": 1, "role": "hook", "duration": 4.8, "sfx_cue": "alert_ping",
                "narration": f"Production mein {topic} handle karte waqt sabse bada bottleneck kahan aata hai?",
                "visual_data": {
                    "stage_kind": "breach_clock", "accent_color": "crimson", "badge": "PRODUCTION ALERT",
                    "kicker": _STYLE_LABELS[style_key].upper(), "headline_white": t_short, "headline_accent": "Bottleneck!",
                    "left_label": "INGEST", "mid_label": words[0].upper(), "right_label": "SLA GATE", "fault_label": "LATENCY SPIKE",
                    "code_lines": [f"[WARN] {t_short} queue saturation > 92%"], "kpis": ["P99: 4.8s", "ERRORS: 12%", "SLA: AT RISK"],
                    "action_label": "DIAGNOSE", "watermark": watermark,
                },
            },
            {
                "scene_id": 2, "role": "problem", "duration": 5.2, "sfx_cue": "error_buzz",
                "narration": f"Jab upstream dependency delay hoti hai, toh poori {t_short} pipeline block ho jati hai.",
                "visual_data": {
                    "stage_kind": "pipeline_trap", "accent_color": "amber", "badge": "DEPENDENCY TRACE",
                    "kicker": "UPSTREAM FAILURE X-RAY", "headline_white": "Pipeline", "headline_accent": "Blocked!",
                    "left_label": "SOURCE", "mid_label": words[0].upper(), "right_label": "WAREHOUSE", "fault_label": "BLOCKED NODE!",
                    "downstream_labels": ["TRANSFORM", "PUBLISH"], "code_lines": [f"Blocked upstream wait on {words[0]}"],
                    "kpis": ["BLOCKED: YES", "RETRIES: 3/3", "STATE: HOLD"], "action_label": "TRACE ROOT", "watermark": watermark,
                },
            },
            {
                "scene_id": 3, "role": "solution", "duration": 5.5, "sfx_cue": "click_snap",
                "narration": f"Smart recovery aur checkpointing se {t_short} bina data loss ke resumable ban jata hai.",
                "visual_data": {
                    "stage_kind": "checkpoint_lab", "accent_color": "emerald", "badge": "SMART RECOVERY",
                    "kicker": "CHECKPOINT & IDEMPOTENCY", "headline_white": "Zero-Loss", "headline_accent": "Recovery!",
                    "left_label": "STAGE 1 ✓", "mid_label": "CHECKPOINT", "right_label": "STAGE 3 ✓", "fault_label": "60% -> 100%",
                    "progress_from": 55, "progress_to": 100,
                    "code_lines": [f"MERGE INTO prod_{words[0].lower()} USING ckpt_delta", "ON key = src.key WHEN NOT MATCHED THEN INSERT;"],
                    "kpis": ["CHECKPOINT: OK", "DUPES: 0", "STATE: SYNCED"], "action_label": "▶ RESUME", "watermark": watermark,
                },
            },
            {
                "scene_id": 4, "role": "cta", "duration": 4.6, "sfx_cue": "success_chime",
                "narration": f"Parallel execution aur clean rollback guards ke saath {t_short} SLA hamesha green rehta hai!",
                "visual_data": {
                    "stage_kind": "parallel_victory", "accent_color": "cyan", "badge": "PRODUCTION GREEN ✓",
                    "kicker": "OPTIMIZED SLA PERFORMANCE", "headline_white": "Clean", "headline_accent": "SLA Green!",
                    "left_label": "SERIAL: SLOW", "mid_label": "PARALLEL 4x", "right_label": "SLA SAVED ✓", "fault_label": "99.99% OK",
                    "code_lines": [f"Verified {t_short} end-to-end SLA & audit passed ✓"],
                    "kpis": ["THROUGHPUT: 4x", "SLA: SAVED ✓", "DUPES: 0"], "action_label": "VERIFIED ✓", "watermark": watermark,
                },
            },
        ]

    tot = len(raw_scenes)
    out_scenes: List[Dict[str, Any]] = []
    for idx, sc in enumerate(raw_scenes):
        vd = dict(sc.get("visual_data") or {})
        vd["style_key"] = style_key
        vd["watermark"] = watermark
        vd["_scene_idx"] = idx
        vd["_total_scenes"] = tot
        vd.setdefault("stage_kind", "pipeline_trap")
        vd.setdefault("accent_color", "cyan")
        vd.setdefault("kpis", ["2026 3D", "60 FPS", "ZERO LOSS"])
        vd.setdefault("code_lines", ["SELECT status FROM production_pipeline;"])
        out_scenes.append({
            "scene_id": int(sc.get("scene_id") or (idx + 1)),
            "role": str(sc.get("role") or ("hook" if idx == 0 else ("cta" if idx == tot - 1 else "solution"))),
            "duration": max(2.2, float(sc.get("duration") or 5.0)),
            "narration": str(sc.get("narration") or topic),
            "sfx_cue": str(sc.get("sfx_cue") or ("alert_ping" if idx == 0 else "whoosh_deep")),
            "routed_engine": _STYLE_LABELS.get(style_key, style_key),
            "visual_type": style_key,
            "visual_data": vd,
        })

    return {
        "title": str((llm_res or {}).get("title") or topic),
        "visual_style": style_key,
        "scenes": out_scenes,
    }


def _build_cinema_2026_html(
    scene: Dict[str, Any],
    w: int,
    h: int,
    tone: str = "auto_2026_director",
) -> str:
    vd = dict(scene.get("visual_data") or {})
    style_key = str(vd.get("style_key") or scene.get("visual_type") or "v33_spline_3d_world")
    if style_key not in CINEMA_2026_MODES:
        style_key = "v33_spline_3d_world"

    acc_key = str(vd.get("accent_color") or "cyan").lower()
    acc = _ACCENT_HEX.get(acc_key, "#38BDF8")
    wm = _esc(vd.get("watermark") or DEFAULT_WATERMARK)
    badge = _esc(vd.get("badge") or _STYLE_LABELS.get(style_key, "2026 STUDIO").upper())
    kicker = _esc(vd.get("kicker") or "2026 3D ARCHITECT")
    hw = _esc(vd.get("headline_white") or "System")
    ha = _esc(vd.get("headline_accent") or "Engine!")
    idx = int(vd.get("_scene_idx", 0))
    tot = max(1, int(vd.get("_total_scenes", 6)))
    hide_subs = bool(vd.get("_hide_internal_subs", False))
    kpis = [str(k) for k in (vd.get("kpis") or ["60 FPS", "3D ISOMETRIC", "SLA GREEN"])][:3]
    code_lines = [str(ln) for ln in (vd.get("code_lines") or ["MERGE INTO eod_ledger USING stg_ckpt"])][:3]

    is_wide = w > h
    sc_ratio = min(w, h) / 1080.0
    sub_safe = int((180 if hide_subs else 260) * sc_ratio) if not is_wide else int(70 * sc_ratio)
    segs = "".join(
        f'<div class="seg {"done" if i < idx else ("act" if i == idx else "")}"></div>'
        for i in range(tot)
    )
    kpi_html = "".join(f'<div class="kpi"><b>{_esc(k)}</b></div>' for k in kpis)
    code_html = "".join(f'<div class="cl">{_esc(ln[:52])}</div>' for ln in code_lines)

    state_json = json.dumps({
        "style": style_key,
        "kind": str(vd.get("stage_kind") or "pipeline_trap"),
        "acc": acc,
        "left": str(vd.get("left_label") or "ORACLE"),
        "mid": str(vd.get("mid_label") or "AWS GLUE"),
        "right": str(vd.get("right_label") or "SNOWFLAKE"),
        "fault": str(vd.get("fault_label") or "ALERT"),
        "down": list(vd.get("downstream_labels") or ["GL_POST", "BOD_ROLL"])[:2],
        "p_from": float(vd.get("progress_from", 55)),
        "p_to": float(vd.get("progress_to", 100)),
        "action": str(vd.get("action_label") or "EXECUTE"),
        "nar": str(scene.get("narration") or ""),
    }, ensure_ascii=False)

    # Distinct background themes per 2026 Style (Visual Identity never blends together!)
    bg_css_map = {
        "v33_spline_3d_world": "radial-gradient(circle at 22% 16%,rgba(56,189,248,.22),transparent 46%),radial-gradient(circle at 80% 78%,rgba(168,85,247,.18),transparent 48%),#050A18",
        "v34_spatial_glass": "radial-gradient(circle at 50% 10%,rgba(148,163,184,.16),transparent 52%),linear-gradient(165deg,#0B0E14,#06080C)",
        "v35_hologram_warroom": "radial-gradient(circle at 50% 82%,rgba(56,189,248,.28),transparent 52%),radial-gradient(circle at 50% 34%,rgba(244,63,94,.20),transparent 45%),#030712",
        "v36_vector_motion_pop": "radial-gradient(circle at 20% 25%,rgba(16,185,129,.22),transparent 45%),linear-gradient(170deg,#0E1133,#07091E)",
        "v37_miniature_diorama": "radial-gradient(circle at 50% 42%,rgba(245,158,11,.18),transparent 55%),linear-gradient(170deg,#16110C,#090A10)",
        "v38_xray_circuit": "radial-gradient(circle at 50% 50%,rgba(251,191,36,.15),transparent 52%),#050D1D",
    }
    bg_css = bg_css_map.get(style_key, bg_css_map["v33_spline_3d_world"])

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:{bg_css};color:#F8FAFC;font-family:'Segoe UI',Inter,sans-serif;position:relative}}
.grid-bg{{position:absolute;inset:0;background-image:linear-gradient(rgba(56,189,248,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(56,189,248,.05) 1px,transparent 1px);background-size:48px 48px;pointer-events:none}}
.shell{{position:relative;z-index:2;width:100%;height:100%;padding:{int(36*sc_ratio)}px {int(42*sc_ratio)}px {sub_safe}px;display:flex;flex-direction:column;gap:{int(16*sc_ratio)}px}}
.segbar{{display:grid;grid-template-columns:repeat({tot},1fr);gap:8px;flex-shrink:0}}
.seg{{height:6px;border-radius:99px;background:rgba(148,163,184,.2)}}
.seg.done{{background:#10B981}}
.seg.act{{background:linear-gradient(90deg,{acc},#F8FAFC);box-shadow:0 0 12px {acc}}}
.toprow{{display:flex;justify-content:space-between;align-items:center;flex-shrink:0}}
.pill{{padding:8px 18px;border-radius:999px;background:rgba(9,18,36,.92);border:1.8px solid {acc};color:{acc};font:800 {int(17*sc_ratio)}px Consolas,monospace;letter-spacing:.7px}}
.wmpill{{padding:8px 20px;border-radius:999px;background:rgba(10,20,42,.95);border:1.8px solid #38BDF8;font:900 {int(18*sc_ratio)}px 'Segoe UI',sans-serif;color:#FFF}}
.kicker{{font:800 {int(17*sc_ratio)}px Consolas,monospace;letter-spacing:2px;color:{acc};text-transform:uppercase}}
.headline{{font:900 {int((52 if not is_wide else 38)*sc_ratio)}px/1.08 'Segoe UI',sans-serif;color:#FFF;letter-spacing:-.6px}}
.headline em{{font-style:normal;color:{acc}}}
.stage-card{{flex:1;min-height:0;border-radius:26px;background:rgba(7,14,30,.72);border:2px solid rgba(255,255,255,.16);box-shadow:0 24px 60px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.12);position:relative;overflow:hidden;display:flex;flex-direction:column}}
#cv3d{{width:100%;flex:1;display:block;transform-origin:center center;will-change:transform}}
.code-overlay{{position:absolute;left:20px;right:20px;bottom:16px;border-radius:16px;background:rgba(4,9,20,.92);border:1.8px solid {acc};padding:12px 18px;font:700 {int(19*sc_ratio)}px/1.45 Consolas,monospace;color:#E2E8F0;box-shadow:0 12px 30px rgba(0,0,0,.6)}}
.code-overlay .cl{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.kpi-row{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;flex-shrink:0}}
.kpi{{background:rgba(10,20,42,.9);border:1.6px solid rgba(56,189,248,.35);border-radius:14px;padding:12px 10px;text-align:center}}
.kpi b{{font:900 {int(19*sc_ratio)}px Consolas,monospace;color:#F8FAFC}}
.kara{{text-align:center;font:800 {int(24*sc_ratio)}px/1.3 'Segoe UI',sans-serif;color:#CBD5E1;min-height:36px;flex-shrink:0}}
</style></head>
<body>
<div class="grid-bg"></div>
<div class="shell">
  <div class="segbar">{segs}</div>
  <div class="toprow"><span class="pill">{badge}</span><span class="wmpill">{wm}</span></div>
  <div><div class="kicker">{kicker}</div><div class="headline">{hw} <em>{ha}</em></div></div>
  <div class="stage-card">
    <canvas id="cv3d" width="{w - 84}" height="{int(h * 0.56)}"></canvas>
    <div class="code-overlay" id="codeOv">{code_html}</div>
  </div>
  <div class="kpi-row">{kpi_html}</div>
  {"" if hide_subs else '<div class="kara" id="kara"></div>'}
</div>
<script>
(function(){{
const S = {state_json};
const cv = document.getElementById('cv3d');
const ctx = cv.getContext('2d');
let W = cv.width, H = cv.height;
const codeOv = document.getElementById('codeOv');
const kar = document.getElementById('kara');

function rr(x,y,w,h,r,fill,stroke,lw){{
  ctx.beginPath();
  ctx.roundRect(x,y,w,h,r);
  if(fill){{ctx.fillStyle=fill;ctx.fill();}}
  if(stroke){{ctx.strokeStyle=stroke;ctx.lineWidth=lw||2;ctx.stroke();}}
}}

function drawIsoBox(cx,cy,bw,bh,bd,topC,leftC,rightC,edgeC){{
  // True 2.5D Isometric Box with shaded faces + top specular highlight
  const hw=bw*0.5, hh=bh*0.28;
  // Left face
  ctx.beginPath();
  ctx.moveTo(cx-hw,cy);ctx.lineTo(cx,cy+hh);ctx.lineTo(cx,cy+hh+bd);ctx.lineTo(cx-hw,cy+bd);ctx.closePath();
  ctx.fillStyle=leftC;ctx.fill();ctx.strokeStyle=edgeC;ctx.lineWidth=1.8;ctx.stroke();
  // Right face
  ctx.beginPath();
  ctx.moveTo(cx+hw,cy);ctx.lineTo(cx,cy+hh);ctx.lineTo(cx,cy+hh+bd);ctx.lineTo(cx+hw,cy+bd);ctx.closePath();
  ctx.fillStyle=rightC;ctx.fill();ctx.stroke();
  // Top face
  ctx.beginPath();
  ctx.moveTo(cx,cy-hh);ctx.lineTo(cx+hw,cy);ctx.lineTo(cx,cy+hh);ctx.lineTo(cx-hw,cy);ctx.closePath();
  ctx.fillStyle=topC;ctx.fill();ctx.stroke();
}}

function drawCylinder3D(cx,cy,rx,ry,h,col,lbl,sub){{
  const grad=ctx.createLinearGradient(cx-rx,cy,cx+rx,cy);
  grad.addColorStop(0,'#061428');grad.addColorStop(0.5,col+'44');grad.addColorStop(1,'#040C1C');
  ctx.fillStyle=grad;ctx.strokeStyle=col;ctx.lineWidth=2.6;
  ctx.beginPath();
  ctx.ellipse(cx,cy+h,rx,ry,0,0,Math.PI);
  ctx.lineTo(cx-rx,cy);ctx.ellipse(cx,cy,rx,ry,0,Math.PI,0);ctx.closePath();ctx.fill();ctx.stroke();
  ctx.beginPath();ctx.ellipse(cx,cy,rx,ry,0,0,Math.PI*2);
  ctx.fillStyle='#0C2244';ctx.fill();ctx.stroke();
  ctx.fillStyle='#FFF';ctx.font='900 18px Segoe UI';ctx.textAlign='center';ctx.fillText(String(lbl||'').slice(0,14),cx,cy+h*0.48,rx*1.85);
  ctx.fillStyle=col;ctx.font='800 14px Consolas';ctx.fillText(String(sub||'').slice(0,14),cx,cy+h*0.72,rx*1.85);
}}

function drawCubePacket(x,y,sz,col){{
  drawIsoBox(x,y,sz,sz,sz*0.55,col,'#0E4B68','#082D42','#FFF');
}}

window.__setStudioProgress = function(wp, lp){{
  const cw = cv.clientWidth || W, ch = cv.clientHeight || H;
  if(cv.width !== cw || cv.height !== ch){{ cv.width = cw; cv.height = ch; }}
  const W = cv.width, H = cv.height;
  const P = Math.max(0, Math.min(1, Number(lp)||0));
  const Wp = Math.max(0, Math.min(1, Number(wp)||0));
  ctx.clearRect(0,0,W,H);

  // Dynamic Camera Push-In / Parallax Transform on 3D Canvas
  const camSc = 1.0 + 0.04 * P;
  const camTy = -6 * Math.sin(P * Math.PI);
  cv.style.transform = `translate3d(0,${{camTy.toFixed(1)}}px,0) scale(${{camSc.toFixed(4)}})`;

  // Style-Specific Atmosphere
  if(S.style === 'v38_xray_circuit'){{
    // Golden & Cyan PCB Circuit Traces radiating across board
    for(let i=0;i<10;i++){{
      const y0 = 60 + i*74;
      const col = i%2===0 ? 'rgba(251,191,36,0.34)' : 'rgba(56,189,248,0.32)';
      ctx.strokeStyle=col;ctx.lineWidth=2.5;
      ctx.beginPath();ctx.moveTo(0,y0);ctx.lineTo(W*0.32,y0);ctx.lineTo(W*0.42,y0+(i%2===0?38:-38));ctx.lineTo(W,y0+(i%2===0?38:-38));ctx.stroke();
      const px = ((P*1.4 + i*0.17)%1)*W;
      ctx.fillStyle = i%2===0 ? '#FBBF24' : '#38BDF8';
      ctx.beginPath();ctx.arc(px, y0+(px>W*0.42?(i%2===0?38:-38):0), 5, 0, Math.PI*2);ctx.fill();
    }}
  }} else if(S.style === 'v35_hologram_warroom'){{
    // Upward Volumetric Projector Light Cone from floor emitter
    const g = ctx.createRadialGradient(W/2, H*0.86, 15, W/2, H*0.42, W*0.52);
    g.addColorStop(0,'rgba(56,189,248,0.42)');g.addColorStop(0.55,'rgba(168,85,247,0.16)');g.addColorStop(1,'transparent');
    ctx.fillStyle=g;ctx.beginPath();ctx.moveTo(W*0.28,H*0.88);ctx.lineTo(W*0.72,H*0.88);ctx.lineTo(W*0.95,H*0.08);ctx.lineTo(W*0.05,H*0.08);ctx.closePath();ctx.fill();
    ctx.strokeStyle='#38BDF8';ctx.lineWidth=4;
    ctx.beginPath();ctx.ellipse(W/2,H*0.88,160,34,0,0,Math.PI*2);ctx.stroke();
  }} else if(S.style === 'v37_miniature_diorama'){{
    // Tilted 3D Isometric Factory Desk Platform
    drawIsoBox(W/2, H*0.52, W*0.82, H*0.76, 36, '#141923', '#0D1017', '#10141D', '#334155');
  }}

  // Render Scene Archetype Inside Selected 2026 Style
  if(S.style === 'v34_spatial_glass'){{
    // Apple VisionOS Frosted Z-Depth Glass Cards
    const drawGlassSlab = (x,y,w,h,col,title,sub) => {{
      const grd = ctx.createLinearGradient(x,y,x+w,y+h);
      grd.addColorStop(0,'rgba(255,255,255,0.14)');grd.addColorStop(1,'rgba(30,41,59,0.55)');
      rr(x,y,w,h,24,grd,'rgba(255,255,255,0.28)',2);
      ctx.fillStyle=col;ctx.font='800 18px Consolas';ctx.textAlign='left';ctx.fillText(title,x+28,y+44);
      ctx.fillStyle='#F8FAFC';ctx.font='900 26px Segoe UI';ctx.fillText(sub,x+28,y+86);
    }};
    const dy = 8*Math.sin(P*Math.PI);
    drawGlassSlab(W*0.08, H*0.07+dy, W*0.84, 128, S.acc, 'GLASS TELEMETRY · Z1', `${{S.left}}  ->  ${{S.mid}}`);
    // Circular VisionOS Gauge on Top-Right
    ctx.strokeStyle='rgba(255,255,255,0.15)';ctx.lineWidth=10;ctx.beginPath();ctx.arc(W*0.80, H*0.135+dy, 36, 0, Math.PI*2);ctx.stroke();
    ctx.strokeStyle=S.acc;ctx.lineCap='round';ctx.beginPath();ctx.arc(W*0.80, H*0.135+dy, 36, -Math.PI/2, -Math.PI/2 + Math.PI*2*P);ctx.stroke();

    drawGlassSlab(W*0.06, H*0.30-dy*0.6, W*0.88, 170, '#F59E0B', 'SPATIAL PIPELINE · Z2', `${{S.right}} · ${{S.fault}}`);
    const pct = Math.round(S.p_from + (S.p_to - S.p_from)*Math.min(1,P*1.2));
    drawGlassSlab(W*0.08, H*0.60+dy*0.5, W*0.84, 132, '#10B981', `PROGRESS · ${{pct}}%`, S.action);
    rr(W*0.11, H*0.695+dy*0.5, (W*0.76)*(pct/100), 12, 6, '#34D399');
  }} else if(S.style === 'v36_vector_motion_pop'){{
    // Kurzgesagt Cel-Shaded Thick Tubes + Switch Mascot
    ctx.lineCap='round';
    ctx.strokeStyle='#F43F5E';ctx.lineWidth=30;
    ctx.beginPath();ctx.moveTo(W*0.06, H*0.24);ctx.lineTo(W*0.42, H*0.24);ctx.stroke();
    ctx.beginPath();ctx.moveTo(W*0.54, H*0.24);ctx.lineTo(W*0.94, H*0.14);ctx.stroke();
    // Mint Recovery Bypass Loop
    ctx.strokeStyle='#10B981';ctx.lineWidth=32;
    ctx.beginPath();ctx.moveTo(W*0.12, H*0.58);ctx.quadraticCurveTo(W*0.30,H*0.76,W*0.55,H*0.58);ctx.lineTo(W*0.94,H*0.50);ctx.stroke();
    // Animated Fluid Glow Pill inside Mint Pipe
    const fp = (P*1.4)%1;
    const fx = W*(0.12 + 0.80*fp), fy = H*(0.58 - 0.08*fp + (fp<0.55 ? Math.sin(fp*Math.PI/0.55)*0.11 : 0));
    ctx.fillStyle='#A7F3D0';ctx.beginPath();ctx.arc(fx,fy,11,0,Math.PI*2);ctx.fill();
    // Mascot Switch Box + Stylized Engineer with Headphones & Glowing Switches
    rr(W*0.33, H*0.34, W*0.32, 130, 22, '#1E293B', '#38BDF8', 4);
    rr(W*0.38, H*0.38, 52, 34, 8, '#10B981', '#A7F3D0', 2);
    rr(W*0.48, H*0.38, 52, 34, 8, '#F43F5E', '#FDA4AF', 2);
    ctx.strokeStyle='#34D399';ctx.lineWidth=6;ctx.beginPath();ctx.arc(W*0.70, H*0.27, 42, Math.PI, 0);ctx.stroke();
    ctx.fillStyle='#34D399';ctx.beginPath();ctx.arc(W*0.655, H*0.27, 11, 0, Math.PI*2);ctx.arc(W*0.745, H*0.27, 11, 0, Math.PI*2);ctx.fill();
    ctx.fillStyle='#FFE0BD';ctx.beginPath();ctx.arc(W*0.70, H*0.27, 34, 0, Math.PI*2);ctx.fill();
    ctx.fillStyle='#1E293B';ctx.beginPath();ctx.arc(W*0.688, H*0.266, 3.5, 0, Math.PI*2);ctx.arc(W*0.712, H*0.266, 3.5, 0, Math.PI*2);ctx.fill();
    ctx.fillStyle='#F59E0B';rr(W*0.65, H*0.31, 96, 74, 24, '#F59E0B');
    ctx.fillStyle='#FFF';ctx.font='900 20px Consolas';ctx.textAlign='center';
    ctx.fillText(S.fault, W*0.26, H*0.16);
    ctx.fillStyle='#6EE7B7';ctx.fillText(`${{S.mid}} -> ${{S.right}}`, W*0.52, H*0.74);
  }} else if(S.kind === 'breach_clock'){{
    const cx=W/2, cy=H*0.43, r=Math.min(W,H)*0.27;
    // 2.5D Tilted Ring Platform
    ctx.strokeStyle='rgba(56,189,248,0.32)';ctx.lineWidth=3;
    ctx.beginPath();ctx.ellipse(cx,cy+70,r*1.55,r*0.7,0,0,Math.PI*2);ctx.stroke();
    ctx.strokeStyle='#1E293B';ctx.lineWidth=26;
    ctx.beginPath();ctx.arc(cx,cy,r,0,Math.PI*2);ctx.stroke();
    const ang = -Math.PI/2 + Math.PI*2*(0.35 + 0.48*P);
    const cg = ctx.createLinearGradient(cx-r,cy,cx+r,cy);
    cg.addColorStop(0,'#F43F5E');cg.addColorStop(1,'#F59E0B');
    ctx.strokeStyle=cg;ctx.lineWidth=26;ctx.lineCap='round';
    ctx.beginPath();ctx.arc(cx,cy,r,-Math.PI/2,ang);ctx.stroke();
    ctx.fillStyle='#FDA4AF';ctx.font='800 20px Consolas';ctx.textAlign='center';ctx.fillText('06:00 CUTOFF',cx,cy-36);
    const mins = Math.round(42 * P);
    ctx.fillStyle='#FFF';ctx.font='900 58px Consolas';ctx.fillText(`06:${{String(mins).padStart(2,'0')}}`,cx,cy+22);
    ctx.fillStyle='#FBBF24';ctx.font='900 22px Consolas';ctx.fillText(S.fault,cx,cy+62);
    // Floating P1 Cards
    drawIsoBox(W*0.18, H*0.22, 175, 110, 18, '#0A2420', '#061916', '#081D1A', '#10B981');
    ctx.fillStyle='#6EE7B7';ctx.font='900 18px Consolas';ctx.fillText(S.left,W*0.18,H*0.23);
    drawIsoBox(W*0.82, H*0.22, 175, 110, 18, '#2E0E18', '#1C080F', '#240B13', '#F43F5E');
    ctx.fillStyle='#FDA4AF';ctx.font='900 18px Consolas';ctx.fillText(S.right,W*0.82,H*0.23);
  }} else if(S.kind === 'snapshot_rollback'){{
    const cx=W*0.44, cy=H*0.36;
    // Lower Clean v418 Layer
    drawIsoBox(cx, cy+135, 310, 210, 44, '#083329', '#05221B', '#072A22', '#10B981');
    ctx.fillStyle='#6EE7B7';ctx.font='900 20px Consolas';ctx.textAlign='center';ctx.fillText(S.right, cx, cy+145);
    // Upper Corrupt v419 Layer lifting/rewinding via Neon Purple Laser
    const lift = 36 * Math.sin(P*Math.PI);
    drawIsoBox(cx, cy-lift, 310, 210, 44, '#3F0E1E', '#2A0913', '#330B18', '#F43F5E');
    ctx.fillStyle='#FDA4AF';ctx.font='900 20px Consolas';ctx.fillText(S.left, cx, cy-lift+8);
    // Vertical Purple Rewind Laser Beam
    const beamX = cx;
    ctx.strokeStyle='#A855F7';ctx.lineWidth=8;
    ctx.beginPath();ctx.moveTo(beamX, cy-lift+48);ctx.lineTo(beamX, cy+120);ctx.stroke();
    ctx.fillStyle='#E9D5FF';ctx.beginPath();ctx.arc(beamX, cy-lift+48 + (120-(cy-lift+48)+cy)*(P%1), 9, 0, Math.PI*2);ctx.fill();
    // Side BOD Gate Guard Pod
    drawIsoBox(W*0.80, H*0.58, 220, 140, 28, '#261B07', '#191104', '#201606', '#FBBF24');
    ctx.fillStyle='#FDE68A';ctx.font='900 19px Consolas';ctx.fillText(S.fault, W*0.80, H*0.59);
  }} else {{
    // 3D Isometric Pipeline Highway (Spline 3D / Spatial Glass / Vector Pop / Miniature Crane)
    const yPipe = H*0.32, x1=W*0.18, x2=W*0.50, x3=W*0.82;
    // Conveyor / Highway Rail
    ctx.strokeStyle='#1E3A5F';ctx.lineWidth=22;ctx.lineCap='round';
    ctx.beginPath();ctx.moveTo(x1,yPipe+55);ctx.lineTo(x3,yPipe+55);ctx.stroke();
    const isFix = (S.kind === 'checkpoint_lab' || S.kind === 'parallel_victory');
    const pipeCol = isFix ? '#10B981' : '#38BDF8';
    ctx.strokeStyle=pipeCol;ctx.lineWidth=6;ctx.setLineDash([14,8]);
    ctx.beginPath();ctx.moveTo(x1,yPipe+55);ctx.lineTo(isFix?x3:x2+110,yPipe+55);ctx.stroke();
    ctx.setLineDash([]);

    // Moving 3D Data Cubes along highway
    for(let c=0;c<4;c++){{
      const t = (P*1.2 + c*0.24) % 1;
      const limitX = isFix ? x3 : (x2 + 85);
      const px = x1 + (limitX - x1) * t;
      drawCubePacket(px, yPipe+42, 26, isFix ? '#34D399' : '#22D3EE');
    }}

    // 3D Nodes: Cylinder -> Hub -> Target/Fault Shield
    drawCylinder3D(x1, yPipe-15, 72, 22, 84, '#10B981', S.left, 'GREEN ✓');
    drawIsoBox(x2, yPipe+15, 195, 130, 32, '#0D264B', '#071730', '#0A1F40', '#38BDF8');
    ctx.fillStyle='#FFF';ctx.font='900 18px Segoe UI';ctx.textAlign='center';ctx.fillText(S.mid, x2, yPipe+22, 175);

    const endCol = isFix ? '#10B981' : '#EF4444';
    drawIsoBox(x3, yPipe+15, 205, 140, 34, isFix?'#083126':'#3B0C19', isFix?'#052019':'#250710', isFix?'#072920':'#2E0914', endCol);
    ctx.fillStyle='#FFF';ctx.font='900 18px Segoe UI';ctx.fillText(S.right, x3, yPipe+14, 185);
    ctx.fillStyle=isFix?'#6EE7B7':'#FCA5A5';ctx.font='900 16px Consolas';ctx.fillText(S.fault, x3, yPipe+42, 185);

    // Fault Red Laser Barrier or Miniature Tollgate + Crane Express Track
    if(!isFix){{
      if(S.style === 'v37_miniature_diorama'){{
        // Red & White Physical Boom Barrier Gate dropping onto conveyor
        ctx.strokeStyle='#EF4444';ctx.lineWidth=12;
        ctx.beginPath();ctx.moveTo(x2+110, yPipe-10);ctx.lineTo(x2+110, yPipe+115);ctx.stroke();
        ctx.strokeStyle='#FFF';ctx.setLineDash([12,12]);ctx.beginPath();ctx.moveTo(x2+110, yPipe-10);ctx.lineTo(x2+110, yPipe+115);ctx.stroke();ctx.setLineDash([]);
      }} else {{
        ctx.strokeStyle='#EF4444';ctx.lineWidth=5;
        ctx.beginPath();ctx.moveTo(x2+110, yPipe-45);ctx.lineTo(x2+110, yPipe+115);ctx.stroke();
      }}
      for(let s=0;s<6;s++){{
        const ang = (s*1.1 + P*8);
        ctx.fillStyle='#FCA5A5';
        ctx.beginPath();ctx.arc(x2+110+Math.cos(ang)*24*P, yPipe+45+Math.sin(ang)*24*P, 4, 0, Math.PI*2);ctx.fill();
      }}
      // Downstream Locked Pods
      S.down.forEach((dl, di)=>{{
        const dx = W*(0.30 + di*0.40), dy = H*0.64;
        drawIsoBox(dx, dy, 260, 120, 24, '#291D08', '#191104', '#211706', '#F59E0B');
        ctx.fillStyle='#FDE68A';ctx.font='900 19px Consolas';ctx.fillText('LOCKED: '+dl, dx, dy+8);
      }});
    }} else {{
      if(S.style === 'v37_miniature_diorama'){{
        // Miniature Yellow Crane Lifting Checkpoint Cube onto Green Express Track
        const craneX = W*(0.42 + 0.24*Math.sin(P*Math.PI*0.6));
        ctx.strokeStyle='#FBBF24';ctx.lineWidth=10;
        ctx.beginPath();ctx.moveTo(W*0.72, H*0.56);ctx.lineTo(craneX, H*0.44);ctx.lineTo(craneX, H*0.50);ctx.stroke();
        drawCubePacket(craneX, H*0.51, 30, '#22D3EE');
      }}
      // Progress Meter + Parallel Speed Lanes
      const pct = Math.round(S.p_from + (S.p_to - S.p_from)*Math.min(1, P*1.25));
      rr(W*0.08, H*0.58, W*0.84, 62, 16, 'rgba(6,22,20,0.92)', '#10B981', 2.5);
      rr(W*0.09, H*0.58+12, (W*0.82)*(pct/100), 38, 12, '#10B981');
      ctx.fillStyle='#FFF';ctx.font='900 22px Consolas';ctx.textAlign='center';
      ctx.fillText(`${{S.action}} · ${{pct}}% COMPLETE ✓`, W/2, H*0.58+38);
    }}
  }}

  // Animated SRE Pointer Cursor gliding to action area
  const cx = W*(0.35 + 0.42*Math.min(1, P*1.4));
  const cy = H*(0.62 - 0.16*Math.min(1, P*1.4));
  if(P > 0.45 && P < 0.72){{
    const rp = (P - 0.45)/0.27;
    ctx.strokeStyle=S.acc;ctx.lineWidth=3;ctx.globalAlpha=1-rp;
    ctx.beginPath();ctx.arc(cx,cy,14+36*rp,0,Math.PI*2);ctx.stroke();
    ctx.globalAlpha=1;
  }}
  ctx.fillStyle='#FFF';ctx.strokeStyle='#0F172A';ctx.lineWidth=2.5;
  ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx,cy+28);ctx.lineTo(cx+8,cy+21);ctx.lineTo(cx+16,cy+32);ctx.lineTo(cx+21,cy+28);ctx.lineTo(cx+13,cy+18);ctx.lineTo(cx+23,cy+18);ctx.closePath();ctx.fill();ctx.stroke();

  if(codeOv){{
    codeOv.style.opacity = Math.min(1, 0.3 + P*2.2).toFixed(2);
    codeOv.style.transform = `translateY(${{((1-Math.min(1,P*2))*10).toFixed(1)}}px)`;
  }}
  if(kar && S.nar){{
    const words = S.nar.split(/\\s+/);
    const hi = Math.min(words.length-1, Math.floor(Wp * words.length));
    const start = Math.floor(hi / 8) * 8;
    kar.innerHTML = words.slice(start, start+8).map((w, k) =>
      (start+k === hi ? `<span style="color:${{S.acc}};text-decoration:underline">${{w}}</span>` : w)
    ).join(' ');
  }}
}};
window.__setStudioProgress(0.25, 0.25);
}})();
</script></body></html>"""


def render_cinema_2026_scene_frames(
    scene: Dict[str, Any],
    scene_idx: int,
    format_ratio: str = "9:16",
    scene_words: Optional[List[Dict[str, Any]]] = None,
    tone: str = "auto_2026_director",
    fps: int = VIDEO_FPS,
    res_scale: float = 1.0,
    frame_ext: str = "jpg",
) -> Path:
    """Renders deterministic 30/60 FPS frames for Studio V33-V38 2026 Cinema Engines."""
    spec = FORMAT_SPECS.get(format_ratio, FORMAT_SPECS["9:16"])
    w, h = spec["width"], spec["height"]
    duration = max(1.4, float(scene.get("duration", 5.0)))
    total_frames = max(18, int(round(duration * max(15, int(fps or VIDEO_FPS)))))
    out_dir = OUTPUT_DIR / f"scene_{scene_idx:02d}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.*"):
        try:
            old.unlink()
        except Exception:
            pass

    html_doc = _build_cinema_2026_html(scene, w, h, tone=tone)
    from core.web_generative_engine import capture_studio_playwright_frames
    if capture_studio_playwright_frames(
        html_doc, out_dir, w, h, duration, scene, scene_words,
        tone=tone, fps=fps, res_scale=res_scale, frame_ext=frame_ext, arg_order="wp_lp",
    ):
        return out_dir

    # Graceful headless Pillow fallback using TrueType fonts if browser unavailable
    from PIL import Image, ImageDraw, ImageFont
    vd = dict(scene.get("visual_data") or {})
    img = Image.new("RGB", (w, h), (7, 13, 28))
    dr = ImageDraw.Draw(img)
    try:
        fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
    except Exception:
        try:
            fnt = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 48)
        except Exception:
            fnt = ImageFont.load_default()
    dr.rectangle([48, 220, w - 48, h - 220], outline=(56, 189, 248), width=4)
    dr.text((64, 110), f"{vd.get('headline_white', '')} {vd.get('headline_accent', '')}", font=fnt, fill=(56, 189, 248))
    ext = "png" if str(frame_ext or "jpg").lower() == "png" else "jpg"
    for f in range(total_frames):
        img.save(out_dir / f"frame_{f:04d}.{ext}")
    return out_dir
