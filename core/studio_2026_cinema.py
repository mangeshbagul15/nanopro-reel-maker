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
            for m in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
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
    llm_res = None
    if _is_batch_recovery_topic(topic):
        # Use our deterministic 6-stage SOD/BOD/EOD SLA Breach -> Dependency -> Decision Matrix -> Checkpoint -> Rollback -> 05:54 Saved storyboard
        raw_scenes = _fallback_batch_recovery_scenes(topic, style_key, watermark, tone, cta_style, cta_keyword)
        dur_scale = 0.85 if duration_mode == "short" else (1.22 if duration_mode == "deep_dive" else 1.0)
        for s in raw_scenes:
            s["duration"] = round(float(s.get("duration", 5.2)) * dur_scale, 2)
    else:
        llm_res = _generate_cinema_llm(
            topic, style_key, tone, duration_mode, audience_level, hook_style, cta_style, cta_keyword
        )
        if llm_res:
            raw_scenes = llm_res["scenes"]
        else:
            raw_scenes = []
    if not raw_scenes:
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
    from core.cinema_2026_renderers import build_cinema_2026_html
    return build_cinema_2026_html(scene, w, h, tone=tone)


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
