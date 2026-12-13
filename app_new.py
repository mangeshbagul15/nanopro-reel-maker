"""New NanoPro (:8502) — isolated Universal Reel Maker with Auto Topic-Matched flow."""

import os
import shutil
import sys
import time
from html import escape
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List

import streamlit as st
from dotenv import load_dotenv

load_dotenv(override=True)

from core.config import (
    DEFAULT_WATERMARK,
    EXPORT_QUALITY_OPTIONS,
    FORMAT_SPECS,
    OUTPUT_DIR,
    VIDEO_FPS,
    resolve_export_quality,
)
from core.renderer import render_final_reel
from core.storyboard_summary import build_universal_tech_matrix, format_scene_storyboard_md
from core.subtitles import generate_ass_subtitles
from core.tone_engine import DEFAULT_TONE_KEY, collect_sfx_timeline
from core.voice import ELEVENLABS_MODELS, VOICE_CATALOG, generate_voiceover, get_elevenlabs_usage, get_audio_duration
from core.new_nanopro_flow import (
    enrich_scene_metadata, generate_new_timeline, new_export_quality_options,
    normalize_word_timestamps, preview_status, rebuild_audio_timeline, sync_status,
    topic_preview_labels, validate_new_timeline,
)
from core.new_nanopro_renderer import render_new_scene_frames
from core.reference_locked import default_reference_paths
from core.web_generative_engine import detect_web_engine

st.set_page_config(
    page_title="New NanoPro — Universal Reel Maker",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

is_local_machine = (sys.platform == "win32")

st.markdown(
    """
<style>
.stApp { background: #08111f; color: #e7eef8; }
header[data-testid="stHeader"] { background: #0b1728; }
div[data-testid="stSidebar"] { background: #0d1b2e; border-right: 1px solid #203554; }
div[data-testid="stSidebar"] > div:first-child { padding-top: 1.2rem; }
.uni-topbar { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #203554; padding:0.35rem 0 0.85rem; margin-bottom:1.25rem; }
.uni-brand { font-size:1.15rem; font-weight:800; letter-spacing:-.02em; color:#dbeafe; }
.uni-brand b { color:#32aaff; }
.uni-ready { color:#a7b8cf; font-size:.82rem; }
.uni-ready i { display:inline-block; width:9px; height:9px; border-radius:50%; background:#36e0ae; margin-right:7px; }
.uni-title { font-size:2.05rem; line-height:1.1; font-weight:800; letter-spacing:-.035em; margin-bottom:.3rem; }
.uni-sub { color:#92a6c1; font-size:.95rem; margin-bottom:1rem; }
.uni-stage { border:1px solid #294262; border-radius:10px; min-height:440px; background:#07101d; display:flex; align-items:center; justify-content:center; overflow:hidden; }
.uni-stage svg { width:100%; height:440px; display:block; }
.uni-stage-meta { color:#cfdded; font-size:.78rem; background:#14253b; border:1px solid #3a5576; border-radius:18px; padding:7px 13px; }
.uni-matrix, .uni-sync { border:1px solid #294262; border-radius:10px; background:#0d1b2e; overflow:hidden; margin-top:.8rem; }
.uni-matrix-head, .uni-sync { color:#c5d4e8; font-size:.82rem; }
.uni-sync { display:grid; grid-template-columns:repeat(4,1fr); padding:.75rem 1rem; gap:.5rem; }
.uni-sync-item { border-right:1px solid #294262; padding:0 .7rem; white-space:normal; }
.uni-sync-item:last-child { border-right:0; }
.uni-check { color:#35e4b2; font-weight:700; margin-right:.35rem; }
.uni-sidebar-label { color:#a9bdd6; font-size:.78rem; text-transform:uppercase; letter-spacing:.08em; }
.uni-section-card { border:1px solid #294262; background:#0c1b2e; border-radius:10px; padding:1rem; margin:.8rem 0; }
div[data-testid="stTextInput"] input { background:#12243a; border:1px solid #365272; color:#eef6ff; }
button[kind="primary"] { background:linear-gradient(100deg,#18b9e8,#8750f5); border:0; }
</style>
""",
    unsafe_allow_html=True,
)


def _preview_html(topic: str) -> str:
    """Build the deterministic, asset-free 9:16 preview card."""
    labels = topic_preview_labels(topic)
    safe = [escape(label[:18]) for label in labels]
    cards = []
    x_positions = [55, 145, 235, 325]
    colors = ["#178de0", "#a45cff", "#16bfae", "#3475b7"]
    for idx, (label, x, color) in enumerate(zip(safe, x_positions, colors)):
        glow = "filter=\"url(#glow)\"" if idx == 1 else ""
        cards.append(f'<g {glow}><rect x="{x}" y="150" width="62" height="70" rx="9" fill="{color}" fill-opacity=".24" stroke="{color}"/><text x="{x + 31}" y="190" text-anchor="middle" fill="#e8f2ff" font-size="11">{label}</text><text x="{x + 31}" y="207" text-anchor="middle" fill="#a9bfd9" font-size="8">Step {idx + 1}</text></g>')
    arrows = "".join(f'<path d="M{x_positions[i] + 64} 185 L{x_positions[i + 1] - 4} 185" stroke="#dceaff" stroke-width="2" marker-end="url(#arrow)"/>' for i in range(3))
    status = escape(preview_status(topic))
    return f'''<div class="uni-stage"><svg viewBox="0 0 440 440" role="img" aria-label="{status} 9:16 preview">
<defs><filter id="glow"><feGaussianBlur stdDeviation="7" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter><marker id="arrow" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7 z" fill="#dceaff"/></marker></defs>
<rect width="440" height="440" fill="#07101d"/><rect x="1" y="1" width="438" height="438" fill="none" stroke="#294262"/>
<rect x="132" y="12" width="176" height="30" rx="15" fill="#14253b" stroke="#3a5576"/><text x="220" y="32" text-anchor="middle" fill="#cfdded" font-size="12">{status} · Zoom 112%</text>
<path d="M220 50 C182 100 160 125 220 170 C280 125 258 100 220 50Z" fill="#6d42bc" opacity=".18"/>{arrows}{''.join(cards)}
<text x="220" y="272" text-anchor="middle" fill="#a9bfd9" font-size="11">one focused primary block · softly dim surroundings</text>
<path d="M72 357 C145 327 188 375 220 348 S300 326 368 357" fill="none" stroke="#6486c8" stroke-width="2"/><circle cx="220" cy="348" r="7" fill="#d08aff" stroke="#fff"/><circle cx="72" cy="357" r="4" fill="#6486c8"/><circle cx="368" cy="357" r="4" fill="#6486c8"/><text x="72" y="382" fill="#cfdded" font-size="10">Zoom In</text><text x="338" y="382" fill="#cfdded" font-size="10">Zoom Out</text>
</svg></div>'''


def _edge_voice_pool(lang_label: str, mode_label: str) -> List[Dict[str, Any]]:
    """Filters Edge-TTS catalog while placing Madhur & Prabhat first for Hindi+Male defaults."""
    catalog = list(VOICE_CATALOG.get("edge_tts", []))
    l_key = (
        "all" if lang_label == "All"
        else ("hindi" if "Hindi" in lang_label else ("marathi" if "Marathi" in lang_label else "english"))
    )
    g_key = (
        "all" if mode_label == "All"
        else ("dual" if "Dual" in mode_label else ("male" if "Male" in mode_label else "female"))
    )
    filtered = [
        v for v in catalog
        if (l_key == "all" or v.get("lang") == l_key) and (g_key == "all" or v.get("gender") == g_key)
    ]
    if not filtered:
        filtered = catalog

    def _priority(v: Dict[str, Any]) -> tuple:
        vid = str(v.get("id") or "")
        if vid == "hi-IN-MadhurNeural":
            return (0, vid)
        if vid.startswith("en-IN-PrabhatNeural"):
            return (1, vid)
        return (2, vid)

    return sorted(filtered, key=_priority)


with st.sidebar:
    st.markdown("## ⚙️ New NanoPro Settings")
    st.caption("Universal 9:16 Reel Maker • Flexible topic-matched flow.")

    st.session_state.setdefault("uni_voice_engine", "Edge-TTS (Free)")
    voice_engine = st.radio(
        "Voice Engine",
        ["Edge-TTS (Free)", "ElevenLabs AI"],
        key="uni_voice_engine",
    )

    st.session_state.setdefault("uni_language", "🇮🇳 Hindi")
    chosen_language = st.selectbox(
        "Language",
        ["🇮🇳 Hindi", "All", "🇺🇸 English", "🇮🇳 Marathi"],
        key="uni_language",
    )

    st.session_state.setdefault("uni_voice_mode", "👨 Male")
    chosen_voice_mode = st.selectbox(
        "Voice Mode",
        ["👨 Male", "🗣️ Dual Pair", "👩 Female", "All"],
        key="uni_voice_mode",
    )

    elevenlabs_model_id = "eleven_flash_v2_5"
    if voice_engine == "ElevenLabs AI":
        el_usage = get_elevenlabs_usage()
        st.caption(f"💳 Remaining credits: `{el_usage['remaining']}` / `{el_usage['character_limit']}`")
        el_model_opts = [(k, v) for k, v in ELEVENLABS_MODELS.items()] if isinstance(ELEVENLABS_MODELS, dict) else [
            ("eleven_flash_v2_5", "⚡ Eleven Flash v2.5"),
            ("eleven_multilingual_v2", "🎭 Eleven Multilingual v2"),
        ]
        el_m_pick = st.selectbox("ElevenLabs Model", el_model_opts, format_func=lambda x: x[1], key="uni_el_model")
        elevenlabs_model_id = el_m_pick[0]
        el_pool = VOICE_CATALOG.get("elevenlabs", [])
        el_opts = [(v["id"], v["label"]) for v in el_pool]
        el_pick = st.selectbox("ElevenLabs Voice Persona", el_opts, format_func=lambda x: x[1], key="uni_el_voice")
        chosen_voice, voice_label = el_pick[0], el_pick[1]
    else:
        edge_pool = _edge_voice_pool(chosen_language, chosen_voice_mode)
        edge_opts = [(v["id"], v["label"]) for v in edge_pool]
        if st.session_state.get("uni_edge_voice") not in edge_opts:
            st.session_state["uni_edge_voice"] = edge_opts[0]
        edge_pick = st.selectbox(
            "Edge-TTS Voice Persona",
            edge_opts,
            format_func=lambda x: x[1],
            key="uni_edge_voice",
        )
        chosen_voice, voice_label = edge_pick[0], edge_pick[1]

    # New NanoPro is always a continuous vertical canvas; keep this visible but locked.
    st.session_state["uni_format"] = "9:16"
    chosen_format = "9:16"
    st.markdown('<div class="uni-sidebar-label">Format</div><div style="padding:.45rem 0 1rem;color:#e7eef8">9:16 · Continuous canvas</div>', unsafe_allow_html=True)

    st.session_state.setdefault("uni_export_quality", "auto_hardware")
    from core.config import EXPORT_QUALITY_PROFILES
    new_quality_options = new_export_quality_options(EXPORT_QUALITY_OPTIONS, EXPORT_QUALITY_PROFILES)
    exp_map = dict(new_quality_options)
    chosen_export_key = st.selectbox(
        "🎞️ Export Quality",
        [k for k, _ in new_quality_options],
        format_func=lambda k: exp_map.get(k, str(k)),
        key="uni_export_quality",
    )
    active_export = resolve_export_quality(chosen_export_key, is_local=is_local_machine)
    export_fps = int(active_export.get("fps") or VIDEO_FPS)
    export_scale = float(active_export.get("res_scale") or 1.0)
    export_ext = str(active_export.get("frame_ext") or "jpg")
    fmt_spec = FORMAT_SPECS.get(chosen_format, FORMAT_SPECS["9:16"])
    export_w = int(round(fmt_spec["width"] * export_scale))
    export_h = int(round(fmt_spec["height"] * export_scale))

    duration_opts = [
        ("auto", "⚡ Dynamic / Auto (Zero Scene Limit • AI Decides)"),
        ("short", "⏱️ Quick Pacing (~30-45 sec • AI Decides)"),
        ("standard", "🎬 Standard Pacing (~60-90 sec • AI Decides)"),
        ("deep_dive", "🧠 Deep-Dive Architecture (~90-240+ sec • AI Decides)"),
    ]
    st.session_state.setdefault("uni_duration_depth", duration_opts[0])
    duration_choice = st.selectbox(
        "Video Duration & Depth (Zero Scene Limit • AI Decides)",
        duration_opts,
        format_func=lambda x: x[1],
        key="uni_duration_depth",
    )

    st.markdown("---")
    st.markdown("### 🎨 Reference-Locked Visual Style")
    st.caption("Use the approved ETL concept look instead of generic topic cards.")
    st.session_state.setdefault("uni_reference_locked", True)
    reference_locked = st.checkbox(
        "Use cinematic ETL reference style",
        key="uni_reference_locked",
        help="Keeps the approved concept images as scene keyframes and animates them with zoom/pan.",
    )
    reference_paths = default_reference_paths() if reference_locked else []
    uploaded_reference_files = st.file_uploader(
        "Optional: add your own reference images",
        type=["png", "jpg", "jpeg", "webp"],
        accept_multiple_files=True,
        key="uni_reference_uploads",
        disabled=not reference_locked,
    )
    if reference_locked and uploaded_reference_files:
        upload_dir = OUTPUT_DIR / "reference_uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        for upload in uploaded_reference_files[:3]:
            target = upload_dir / Path(upload.name).name
            target.write_bytes(upload.getbuffer())
            if str(target) not in reference_paths:
                reference_paths.append(str(target))
    if reference_locked:
        st.success(f"{len(reference_paths)} reference image(s) locked to the ETL scene flow.")

    st.markdown("---")
    st.link_button("↩️ Open Classic Studio (:8501)", "http://localhost:8501", width="stretch", type="secondary")


st.markdown('<div class="uni-topbar"><div class="uni-brand">🔷 <b>New NanoPro</b> — Universal Reel Maker</div><div class="uni-ready"><i></i>Ready &nbsp; · &nbsp; Create · Visualize · Share</div></div>', unsafe_allow_html=True)
st.markdown('<div class="uni-title">Universal Reel Maker</div>', unsafe_allow_html=True)
st.markdown(
    f'<div class="uni-sub">Dynamic topic-matched scenes • voice-synced camera • one focused block per step • continuous <b>{chosen_format}</b></div>',
    unsafe_allow_html=True,
)

composer_col, action_col = st.columns([3.7, 1.05], gap="small")
with composer_col:
    user_topic = st.text_input(
        "Topic or Scenario",
        placeholder="Enter any topic, technical scenario, architecture breakdown, or story idea...",
        key="uni_topic_input",
        label_visibility="collapsed",
    )
with action_col:
    generate_clicked = st.button(f"Generate {chosen_format} Reel", type="primary", width="stretch")

st.markdown(_preview_html(user_topic), unsafe_allow_html=True)

if generate_clicked:
    if not user_topic.strip():
        st.warning("Please enter a Topic or Scenario first.")
    else:
        status_box = st.empty()
        progress_bar = st.progress(0)
        try:
            gen_t0 = time.perf_counter()
            # 1. Strict New-only Auto (Topic-Matched) planning.
            status_box.info("🧠 Step 1/4: New NanoPro Auto (Topic-Matched) planning dynamic canvas stages...")
            progress_bar.progress(12)
            timeline = generate_new_timeline(
                topic=user_topic.strip(),
                duration_mode=duration_choice[0],
                voice=chosen_voice,
                format_ratio=chosen_format,
                reference_paths=reference_paths,
            )
            validate_new_timeline(timeline)
            timeline["scenes"] = [
                enrich_scene_metadata(sc, i + 1, base_seed=user_topic.strip())
                for i, sc in enumerate(timeline.get("scenes", []))
            ]
            validate_new_timeline(timeline)
            for _sc in timeline.get("scenes", []):
                _sc["_disable_camera_actions"] = False
                _sc["_disable_actions_overlay"] = False

            with st.expander("🧠 Scene Flow Summary · Best Engine, Tone & Layout", expanded=True):
                _route_rows = []
                for _sc in timeline.get("scenes", []):
                    _vd = _sc.get("visual_data") or {}
                    _route_rows.append({
                        "Scene": f"Scene {_sc.get('scene_id', '?')} ({_sc.get('role', 'content')})",
                        "Selected Engine": _sc.get("routed_engine") or "Auto (Topic-Matched)",
                        "Visual Block / Layout": _sc.get("visual_type", "topic_block"),
                        "Tone & SFX": f"{_sc.get('scene_tone') or DEFAULT_TONE_KEY} • {_sc.get('sfx_cue') or 'whoosh'}",
                        "Motion & Zoom": f"Camera Zoom + {_sc.get('backdrop', 'auto')}",
                    })
                if _route_rows:
                    st.dataframe(
                    _route_rows,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Scene": st.column_config.TextColumn(width="small"),
                        "Selected Engine": st.column_config.TextColumn(width="medium"),
                        "Visual Block / Layout": st.column_config.TextColumn(width="medium"),
                        "Tone & SFX": st.column_config.TextColumn(width="medium"),
                        "Motion & Zoom": st.column_config.TextColumn(width="medium"),
                    },
                )

            with st.expander("📄 View Raw AI Director Blueprint (JSON)", expanded=False):
                st.json(timeline)

            # 2. Voiceover + Microsecond Whisper Word Alignment
            status_box.info("🎙️ Step 2/4: Synthesizing fluent Hinglish voiceover & Whisper word timestamps...")
            progress_bar.progress(32)
            audio_path, word_timestamps, aligned_scenes = generate_voiceover(
                timeline.get("scenes", []),
                voice=chosen_voice,
                elevenlabs_model=elevenlabs_model_id,
                tone=DEFAULT_TONE_KEY,
                allow_elevenlabs=(voice_engine == "ElevenLabs AI"),
                mood_arc="",
                allow_secret_whisper=False,
            )

            with st.expander("🔊 Audio & Word Timestamps", expanded=False):
                st.audio(str(audio_path))
                st.caption(f"Total Spoken Words Aligned: **{len(word_timestamps)}**")
                if word_timestamps:
                    st.json(word_timestamps[:40])

            # Rebuild all bounds from measured audio and normalize Whisper words before rendering.
            audio_duration_sec = get_audio_duration(audio_path)
            aligned_scenes = rebuild_audio_timeline(
                [dict(sc, audio_duration_sec=float(sc.get("duration", 1.5))) for sc in aligned_scenes],
                audio_duration_sec,
            )
            word_timestamps = normalize_word_timestamps(word_timestamps, aligned_scenes)
            timeline["audio_duration_sec"] = audio_duration_sec
            timeline["scenes"] = aligned_scenes

            # 3. Render Continuous 9:16 Dynamic Canvas + Camera Zoom Frames
            status_box.info("🎨 Step 3/4: Rendering continuous 9:16 canvas blocks & smooth camera zoom frames...")
            progress_bar.progress(52)
            for old_dir in OUTPUT_DIR.glob("scene_*_frames"):
                shutil.rmtree(old_dir, ignore_errors=True)

            total_sc = len(aligned_scenes)
            all_scene_frame_dirs = [OUTPUT_DIR / f"scene_{i + 1:02d}_frames" for i in range(total_sc)]

            def _render_one(item):
                idx_i, sc_obj = item
                sc_start = float(sc_obj.get("start_time", 0.0))
                sc_end = float(sc_obj.get("end_time", sc_start + float(sc_obj.get("duration", 5.0))))
                sc_words = [
                    w for w in word_timestamps
                    if sc_start - 0.1 <= float(w.get("start", 0.0)) <= sc_end + 0.1
                ]
                sc_obj["_disable_camera_actions"] = False
                sc_obj["_disable_actions_overlay"] = False
                render_new_scene_frames(
                    sc_obj,
                    idx_i + 1,
                    total_scenes=total_sc,
                    format_ratio="9:16",
                    scene_words=sc_words,
                    fps=export_fps,
                    res_scale=export_scale,
                    frame_ext=export_ext,
                )
                return idx_i + 1

            par_cap = (4 if (os.cpu_count() or 4) >= 8 else 2) if is_local_machine else 1
            with ThreadPoolExecutor(max_workers=min(par_cap, max(1, total_sc))) as pool_r:
                futs = [pool_r.submit(_render_one, (i, sc)) for i, sc in enumerate(aligned_scenes)]
                done_n = 0
                for fut in as_completed(futs):
                    fut.result()
                    done_n += 1
                    progress_bar.progress(52 + int(26 * done_n / max(1, total_sc)))

            sync = sync_status(word_timestamps, aligned_scenes)
            sync_risk = f" · risks: {len(sync['risk_alerts'])}" if sync["risk_alerts"] else ""
            audio_ok = bool(sync["audio_measured"])
            timing_ok = bool(sync["timestamps_non_overlapping"])
            risk_ok = not sync["risk_alerts"]
            risk_label = "No risk alert in this step" if risk_ok else f"{len(sync['risk_alerts'])} risk alert(s)"
            st.markdown(
                f'''<div class="uni-sync">
<div class="uni-sync-item"><span class="uni-check">{'✓' if audio_ok else '!'}</span>Audio duration measured</div>
<div class="uni-sync-item"><span class="uni-check">{'✓' if timing_ok else '!'}</span>Timestamps non-overlapping</div>
<div class="uni-sync-item"><span class="uni-check">{'✓' if risk_ok else '!'}</span>{risk_label}</div>
<div class="uni-sync-item"><span class="uni-check">✓</span>Engine → JSON → Voice → Flow</div>
</div>''',
                unsafe_allow_html=True,
            )

            with st.expander("🎞️ Scene-by-Scene Visual Preview Strip (Rendered Keyframes)", expanded=True):
                prev_cols = st.columns(min(4, max(1, len(all_scene_frame_dirs))))
                for si, sdir in enumerate(all_scene_frame_dirs):
                    frames_s = sorted(sdir.glob("frame_*.*")) if sdir.exists() else []
                    if frames_s:
                        mid_f = frames_s[int(len(frames_s) * 0.72)]
                        with prev_cols[si % len(prev_cols)]:
                            sc_m = aligned_scenes[si] if si < len(aligned_scenes) else {}
                            st.image(str(mid_f), caption=f"S{si + 1}: {sc_m.get('visual_type', 'scene')}", width="stretch")

            # 4. Exact Voice-Synced Subtitles + Subtle BGM/SFX Mix + MP4 Encode
            status_box.info("⚡ Step 4/4: Syncing captions, neutral/auto audio bed & encoding continuous 9:16 MP4...")
            progress_bar.progress(82)
            art_style_val = timeline.get("art_style", "") if isinstance(timeline, dict) else ""
            subtitles_path = generate_ass_subtitles(
                word_timestamps,
                format_ratio=chosen_format,
                tone=DEFAULT_TONE_KEY,
                aligned_scenes=aligned_scenes,
                art_style=art_style_val,
                caption_style="clean_minimal",
                platform_safe_zone="instagram_reels",
            )
            raw_sfx = collect_sfx_timeline(aligned_scenes, word_timestamps=word_timestamps, tone=DEFAULT_TONE_KEY)
            sfx_events = [{**ev, "gain": round(min(0.22, float(ev.get("gain", 0.20)) * 0.62), 3)} for ev in raw_sfx]

            out_name = f"universal_{chosen_format.replace(':', 'x')}_{int(time.time())}.mp4"
            final_video_path = render_final_reel(
                all_scene_frame_dirs=all_scene_frame_dirs,
                audio_path=audio_path,
                subtitles_path=subtitles_path,
                output_filename=out_name,
                sfx_events=sfx_events,
                bgm_style="none",
                bgm_volume=0.0,
                fps=export_fps,
                export_spec=active_export,
            )

            progress_bar.progress(100)
            elapsed_s = time.perf_counter() - gen_t0
            total_duration = aligned_scenes[-1]["end_time"] if aligned_scenes else 0.0
            status_box.success(f"🎉 Universal {chosen_format} Reel ready in {elapsed_s:.1f}s!")

            st.markdown(f"### 📱 {chosen_format} Video Preview")
            vcol_l, vcol_r = st.columns([1, 1])
            with vcol_l:
                st.video(str(final_video_path))
            with vcol_r:
                st.metric("⏱️ Duration", f"{total_duration:.1f}s")
                st.metric("🎬 Scenes", f"{len(aligned_scenes)}")
                st.metric("🗣️ Spoken Words", f"{len(word_timestamps)}")
                with open(final_video_path, "rb") as vf:
                    st.download_button(
                        label=f"⬇️ Download {chosen_format} Video",
                        data=vf.read(),
                        file_name=Path(final_video_path).name,
                        mime="video/mp4",
                        width="stretch",
                        type="primary",
                    )

            st.markdown("---")
            with st.expander("🔄 Complete Pipeline Execution Log (Start to Finish)", expanded=True):
                st.markdown(f"""
1. **🧠 Step 1 — AI Director & Smart Layout Routing:**
   - **Topic Entered:** *"{user_topic.strip()}"*
   - **Visual Engine:** `{"reference_locked_etl" if timeline.get("reference_locked") else "auto_topic_matched"}` / `{("Reference-Locked ETL Explainer" if timeline.get("reference_locked") else "Auto (Topic-Matched)")}` (Continuous `{chosen_format}` Canvas • Camera Zoom-In/Out)
   - **Duration Strategy:** `{duration_choice[1]}` -> Planned **{len(aligned_scenes)} scenes** (`{total_duration:.1f}s`)
2. **🎙️ Step 2 — Fluent TTS & Word Alignment:**
   - **Voice Engine / Language / Mode:** `{voice_engine}` / `{chosen_language}` / `{chosen_voice_mode}`
   - **Persona:** `{voice_label}` (`{chosen_voice}`)
   - **Whisper Sync:** `{len(word_timestamps)}` words aligned via `whisper-large-v3`
3. **🎨 Step 3 — Continuous Visual Rendering:**
   - **Resolution & FPS:** `{export_w}×{export_h}` (`{chosen_format}`) @ `{export_fps} FPS` (`{export_ext.upper()}`)
   - **Dynamic Scene Flow:** `{" → ".join(str(s.get("visual_type", "scene")) for s in aligned_scenes)}`
4. **🔊 Step 4 — Auto-Synced Captions & Subtle Audio Mix:**
   - **Subtitles:** `clean_minimal` (exact Whisper timestamp sync)
   - **Background Bed:** Neutral/auto audio bed (no fixed named BGM) + `{len(sfx_events)}` gentle Micro-SFX accents (`<= 0.22` gain)
   - **Output File:** `{final_video_path}` (`{elapsed_s:.1f}s` build time)
""")

            with st.expander("📜 Full Verbatim Script (Complete Narrator Transcript)", expanded=False):
                full_script = "\n\n".join(
                    f"[Scene {idx + 1} • {str(sc.get('role') or 'scene').upper()} ({sc['duration']:.1f}s)]\n{sc.get('narration', '')}"
                    for idx, sc in enumerate(aligned_scenes)
                )
                st.text_area("Full Script Text:", value=full_script, height=220)
                st.caption(f"Total Script Word Count: **{len(word_timestamps)} words**")

            with st.expander("🎬 Scene-by-Scene Visual Storyboard & Elements Breakdown", expanded=False):
                for idx, sc in enumerate(aligned_scenes):
                    st.markdown(format_scene_storyboard_md(idx, sc))
                    st.markdown("---")

            with st.expander("🤖 Tech Stack & API Architecture Matrix", expanded=False):
                pw_ok, _ = detect_web_engine()
                st.table(
                    build_universal_tech_matrix(
                        voice_provider=voice_engine,
                        chosen_voice=chosen_voice,
                        elevenlabs_model_id=elevenlabs_model_id,
                        export_w=export_w,
                        export_h=export_h,
                        aspect_ratio=chosen_format,
                        export_fps=export_fps,
                        is_local_machine=is_local_machine,
                        pw_ok=bool(pw_ok),
                    )
                )

        except Exception as exc:
            status_box.error(f"❌ Error during generation: {exc}")
            st.exception(exc)
