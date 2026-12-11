"""New NanoPro (:8502) — Clean Universal AI Reel Maker powered by omni_smart_director."""

import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List

import streamlit as st
from dotenv import load_dotenv

load_dotenv(override=True)

from core.animator import render_scene_frames
from core.config import (
    DEFAULT_WATERMARK,
    EXPORT_QUALITY_OPTIONS,
    FORMAT_SPECS,
    OUTPUT_DIR,
    VIDEO_FPS,
    resolve_export_quality,
)
from core.director import generate_timeline
from core.renderer import render_final_reel
from core.storyboard_summary import build_universal_tech_matrix, format_scene_storyboard_md
from core.subtitles import generate_ass_subtitles
from core.tone_engine import DEFAULT_TONE_KEY, collect_sfx_timeline
from core.voice import ELEVENLABS_MODELS, VOICE_CATALOG, generate_voiceover, get_elevenlabs_usage, get_audio_duration
from core.new_nanopro_flow import (
    enrich_scene_metadata, new_export_quality_options, normalize_word_timestamps,
    rebuild_audio_timeline, sync_status,
)
from core.web_generative_engine import begin_studio_browser_pool, end_studio_browser_pool, detect_web_engine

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
.stApp { background-color: #0B0E14; color: #F1F5F9; }
.uni-hdr {
    font-size: 2.15rem; font-weight: 800; letter-spacing: -0.02em;
    background: linear-gradient(90deg, #38BDF8, #34D399, #A78BFA);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin-bottom: 0.15rem;
}
.uni-sub { color: #94A3B8; font-size: 0.98rem; margin-bottom: 1.2rem; }
div[data-testid="stSidebar"] { background-color: #111622; }
</style>
""",
    unsafe_allow_html=True,
)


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
    st.markdown("## 🎬 New NanoPro Settings")
    st.caption("Universal 9:16 Reel Maker • Defaults unlocked for flexible experimentation.")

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
    st.caption("Format: continuous 9:16 canvas")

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
    st.link_button("↩️ Open Classic Studio (:8501)", "http://localhost:8501", width="stretch", type="secondary")


st.markdown('<div class="uni-hdr">🎬 New NanoPro — Universal Reel Maker</div>', unsafe_allow_html=True)
st.markdown(
    f'<div class="uni-sub">AI Director Smart Routing • Continuous <b>{chosen_format}</b> Canvas • Camera Zoom-In/Out • Voice-Synced Captions & Subtle Auto BGM</div>',
    unsafe_allow_html=True,
)

user_topic = st.text_area(
    "Topic or Scenario",
    height=120,
    placeholder="Enter any topic, technical scenario, SQL/Python problem, architecture breakdown, or story idea...",
    key="uni_topic_input",
)

generate_clicked = st.button(f"🚀 Generate {chosen_format} Universal Reel", type="primary", width="stretch")

if generate_clicked:
    if not user_topic.strip():
        st.warning("Please enter a Topic or Scenario first.")
    else:
        status_box = st.empty()
        progress_bar = st.progress(0)
        try:
            gen_t0 = time.perf_counter()
            if "visual_history" not in st.session_state:
                st.session_state["visual_history"] = {}

            # 1. AI Director Smart Routing with dynamic scene selection
            status_box.info("🧠 Step 1/4: AI Director planning universal topic scenes & dynamic layout routing...")
            progress_bar.progress(12)
            timeline = generate_timeline(
                topic=user_topic.strip(),
                tone=DEFAULT_TONE_KEY,
                engine_style="omni_smart_director",
                duration_mode=duration_choice[0],
                voice=chosen_voice,
                format_ratio=chosen_format,
                visual_history=st.session_state["visual_history"],
                audience_level="working_dev",
                hook_style="ai_auto",
                cta_style="save_share",
            )
            timeline["scenes"] = [
                enrich_scene_metadata(sc, i + 1, base_seed=user_topic.strip())
                for i, sc in enumerate(timeline.get("scenes", []))
            ]
            for _sc in timeline.get("scenes", []):
                _sc["_disable_camera_actions"] = False
                _sc["_disable_actions_overlay"] = False

            with st.expander("🧠 Scene-by-Scene Best Engine, 2026 Tone & Layout Selection", expanded=True):
                _route_rows = []
                for _sc in timeline.get("scenes", []):
                    _vd = _sc.get("visual_data") or {}
                    _route_rows.append({
                        "Scene": f"Scene {_sc.get('scene_id', '?')} ({_sc.get('role', 'content')})",
                        "Selected Engine": _sc.get("routed_engine") or "AI Smart Director",
                        "Visual Block / Layout": _sc.get("visual_type", "custom_scene"),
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
                render_scene_frames(
                    sc_obj,
                    idx_i + 1,
                    total_scenes=total_sc,
                    engine_style="omni_smart_director",
                    format_ratio="9:16",
                    watermark=DEFAULT_WATERMARK,
                    scene_words=sc_words,
                    tone=DEFAULT_TONE_KEY,
                    fps=export_fps,
                    res_scale=export_scale,
                    frame_ext=export_ext,
                )
                return idx_i + 1

            par_cap = (4 if (os.cpu_count() or 4) >= 8 else 2) if is_local_machine else 1
            begin_studio_browser_pool()
            try:
                with ThreadPoolExecutor(max_workers=min(par_cap, max(1, total_sc))) as pool_r:
                    futs = [pool_r.submit(_render_one, (i, sc)) for i, sc in enumerate(aligned_scenes)]
                    done_n = 0
                    for fut in as_completed(futs):
                        fut.result()
                        done_n += 1
                        progress_bar.progress(52 + int(26 * done_n / max(1, total_sc)))
            finally:
                end_studio_browser_pool()

            sync = sync_status(word_timestamps, aligned_scenes)
            sync_risk = f" · risks: {len(sync['risk_alerts'])}" if sync["risk_alerts"] else ""
            st.caption(
                f"Sync: audio measured {'✅' if sync['audio_measured'] else '⚠️'} · "
                f"timestamps non-overlapping {'✅' if sync['timestamps_non_overlapping'] else '⚠️'}{sync_risk}"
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
   - **Visual Engine:** `omni_smart_director` (Continuous `{chosen_format}` Canvas • Camera Zoom-In/Out • Zero Fixed Preset Lock)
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
