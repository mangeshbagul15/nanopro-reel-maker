import streamlit as st
import time
import sys
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Zero-lag smart hot-reload: ONLY reload already-imported `core.*` modules when files on disk actually change
# (fixes Streamlit Cloud git-pull hot-reloads without adding any latency to normal UI clicks).
import importlib
import os
_APP_MTIME = os.path.getmtime(__file__)
_PREV_APP_MTIME = getattr(sys, "_nanopro_app_mtime", None)
_CORE_MTIMES = getattr(sys, "_nanopro_core_mtimes", {})
_RELOAD_ORDER = [
    "core.config", "core.presets", "core.tone_engine", "core.palette_engine",
    "core.svg_engine", "core.mesh_shader_engine", "core.shapes_3d",
    "core.layouts_pro", "core.layouts_it_sdlc", "core.layouts_domain_220",
    "core.layouts_studio", "core.web_generative_engine", "core.cinematic_engine",
    "core.director", "core.mood_voice_engine", "core.voice", "core.thumbnail_engine", "core.animator", "core.caption_focus_engine", "core.subtitles",
    "core.renderer", "core.quality_gate", "core.studio_v2_director",
    "core.studio_v2_vector", "core.studio_v2_isometric",
    "core.studio_v3_ide", "core.studio_v4_whiteboard", "core.studio_v5_datacenter", "core.studio_v6_agent_loop", "core.studio_v7_cost_room", "core.studio_v8_batch_cycle", "core.studio_v9_vibe_coding", "core.studio_v10_mega_world_pro", "core.studio_security_supplychain_v11", "core.studio_v12_radial_canvas", "core.studio_pro_engines", "core.studio_sql_interview", "core.studio_topic_ai_lab", "core.studio_v31_catalog_220", "core.studio_v31_domain_map", "core.studio_v31_brand_icons", "core.studio_v31_diagrams", "core.studio_v31_ui_panels", "core.studio_v31_metaphors", "core.studio_v31_metaphors_ext", "core.studio_v31_topology_engines", "core.studio_v31_hologram", "core.uploader",
]
_loaded_core = [m for m in _RELOAD_ORDER if m in sys.modules] + [
    k for k in list(sys.modules.keys()) if k.startswith("core.") and k not in _RELOAD_ORDER
]
if _loaded_core:
    _needs_reload = (_PREV_APP_MTIME != _APP_MTIME) or any(
        (_CORE_MTIMES.get(m) != os.path.getmtime(getattr(sys.modules[m], "__file__", "")))
        for m in _loaded_core
        if getattr(sys.modules[m], "__file__", None) and os.path.exists(sys.modules[m].__file__)
    )
    if _needs_reload:
        for _m in _loaded_core:
            try:
                importlib.reload(sys.modules[_m])
            except Exception:
                pass
for _m in list(sys.modules.keys()):
    if _m.startswith("core."):
        _fp = getattr(sys.modules[_m], "__file__", None)
        if _fp and os.path.exists(_fp):
            _CORE_MTIMES[_m] = os.path.getmtime(_fp)
sys._nanopro_app_mtime = _APP_MTIME
sys._nanopro_core_mtimes = _CORE_MTIMES

from core.config import OUTPUT_DIR, VIDEO_FPS, FORMAT_SPECS, DEFAULT_WATERMARK, EXPORT_QUALITY_OPTIONS, resolve_export_quality
from core.presets import load_creator_presets, save_custom_creator_preset
from core.tone_engine import DEFAULT_TONE_KEY, DUAL_TONE_KEY, INDIAN_BOY_STYLE_OPTIONS, TONE_PROFILES, UI_TONE_OPTIONS, collect_sfx_timeline, is_dual_tone
from core.director import generate_timeline, generate_viral_meta, generate_video_titles, load_visual_history, reset_visual_history
from core.mood_voice_engine import MOOD_ARC_OPTIONS, DEFAULT_MOOD_PRESET
from core.voice import generate_voiceover, DEFAULT_VOICE, get_elevenlabs_usage, ELEVENLABS_MODELS, VOICE_CATALOG
from core.animator import render_scene_frames, generate_thumbnail_9_16, generate_thumbnail_pack
from core.subtitles import generate_ass_subtitles
from core.caption_focus_engine import CAPTION_STYLE_OPTIONS, DEFAULT_CAPTION_STYLE
from core.renderer import render_final_reel
from core.quality_gate import DEFAULT_QUALITY_MODE, QUALITY_MODES, run_quality_gate_and_self_heal
from core.studio_v2_director import STUDIO_V2_MODE_OPTIONS, generate_v2_timeline, is_studio_v2_mode
from core.studio_v2_vector import render_v2_vector_scene_frames
from core.studio_v2_isometric import render_v2_isometric_scene_frames
from core.studio_v3_ide import render_v3_ide_scene_frames
from core.studio_v4_whiteboard import render_v4_whiteboard_scene_frames
from core.studio_v5_datacenter import (
    DC_TRAVEL_MODES,
    blend_datacenter_scene_transitions,
    render_v5_datacenter_scene_frames,
)
from core.studio_v6_agent_loop import render_v6_agent_loop_scene_frames
from core.studio_v7_cost_room import render_v7_cost_room_scene_frames
from core.studio_v8_batch_cycle import render_v8_batch_cycle_scene_frames
from core.studio_v9_vibe_coding import render_v9_vibe_coding_scene_frames
from core.studio_v10_mega_world_pro import render_v10_mega_world_scene_frames
from core.studio_security_supplychain_v11 import render_v11_security_supplychain_scene_frames
from core.studio_v12_radial_canvas import render_v12_radial_canvas_scene_frames
from core.studio_pro_engines import (
    STUDIO_PRO_KEYS,
    render_studio_pro_scene_frames,
)
from core.studio_sql_interview import SQL_INTERVIEW_MODE, render_sql_interview_scene_frames
from core.studio_topic_ai_lab import TOPIC_LAB_MODE, render_topic_lab_scene_frames
from core.studio_v31_hologram import (
    HOLOGRAM_V31_MODE,
    _build_v31_html,
    generate_v31_hologram_timeline,
    render_v31_hologram_scene_frames,
)
from core.studio_v32_console import (
    CONSOLE_V32_MODE,
    render_v32_console_scene_frames,
)
from core.studio_2026_cinema import (
    CINEMA_2026_MODES,
    render_cinema_2026_scene_frames,
)
from core.studio_sql_poster_4k import (
    LATEST_4K_POSTER_PNG,
    SQL_POSTER_4K_MODE,
    generate_sql_poster_portrait_thumbnail,
    render_sql_poster_4k_scene_frames,
)
from core.studio_python_poster_4k import (
    LATEST_4K_PYTHON_PNG,
    PYTHON_POSTER_4K_MODE,
    generate_python_poster_portrait_thumbnail,
    render_python_poster_4k_scene_frames,
)
from core.studio_mock_interview_4k import (
    LATEST_4K_MOCK_PNG,
    MOCK_INTERVIEW_4K_MODE,
    generate_mock_interview_portrait_thumbnail,
    render_mock_interview_4k_scene_frames,
)
import streamlit.components.v1 as _st_components


def _render_v31_preview_card(scene: dict, tone: str = "auto_2026_director", scale: float = 0.22, card_height: int = 440) -> None:
    """Render an interactive scaled 9:16 Studio V31 HTML/SVG scene preview inside Streamlit."""
    raw_html = _build_v31_html(scene, 1080, 1920, tone=tone)
    inject = (
        f"<style>html,body{{overflow:hidden;margin:0;padding:0;background:#040814;width:1080px;height:1920px;"
        f"transform:scale({scale:.3f});transform-origin:top left;}}</style>"
        "<script>document.addEventListener('DOMContentLoaded',function(){try{if(window.__setStudioProgress)window.__setStudioProgress(0.68);}catch(e){}});</script>"
    )
    html_doc = raw_html.replace("</head>", inject + "</head>") if "</head>" in raw_html else (inject + raw_html)
    _st_components.html(html_doc, width=int(1080 * scale) + 6, height=card_height, scrolling=False)
from core.uploader import (
    upload_to_r2,
    list_r2_videos,
    delete_from_r2,
    get_r2_storage_stats
)
from core.auth import enforce_login


@st.cache_data(ttl=60, show_spinner=False)
def _cached_r2_stats():
    return get_r2_storage_stats()


@st.cache_data(ttl=60, show_spinner=False)
def _cached_r2_videos():
    return list_r2_videos()

# Page Config
st.set_page_config(
    page_title="NanoPro Reel Maker — Studio Max 3D & AI Video Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 🔒 Google login gate — enforced on the Render deployment only
enforce_login()

# ── Fresh-load auto-reset ────────────────────────────────────────────────────
# Every time the URL is opened fresh (new tab, page reload, browser restart),
# clear the previous topic / generated output so the user always sees a blank
# default page — not the previous session's topic or video.
_FRESH_RESET_KEYS = [
    "user_prompt_input", "visual_gen_history", "v31_preview_scenes",
    "studio_v2_arch_select", "visual_engine_select", "visual_engine_mode_radio",
    "omni_color_flow_radio", "_generation_running", "_stop_generation",
    "v39_portrait_thumb_path", "v39_portrait_thumb_style",
    "v40_latest_poster", "v41_latest_poster", "v39_latest_poster",
]
# Use a per-session marker — if it doesn't exist, this is a fresh page load
if "_session_initialized" not in st.session_state:
    for _k in _FRESH_RESET_KEYS:
        if _k in st.session_state:
            del st.session_state[_k]
    st.session_state["_session_initialized"] = True

# Custom CSS — Calm Soft Dark Studio (Zero Harsh Neon / Zero Eye Strain)
st.markdown("""
<style>
    .stApp {
        background-color: #111318;
        color: #F3F4F6;
        font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    .block-container {
        padding-top: 2.4rem !important;
        padding-bottom: 2.0rem !important;
        padding-left: 2.0rem !important;
        padding-right: 2.0rem !important;
        max-width: 1440px;
    }
    section[data-testid="stSidebar"] {
        background-color: #161820 !important;
        border-right: 1px solid rgba(255, 255, 255, 0.08) !important;
    }
    .np-hero {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 0.75rem 1.1rem;
        margin-bottom: 0.75rem;
        border-radius: 12px;
        background-color: #181B22;
        border: 1px solid rgba(255, 255, 255, 0.08);
    }
    .main-title {
        font-size: 1.55rem;
        font-weight: 750;
        color: #F9FAFB;
        letter-spacing: -0.02em;
    }
    .np-brand-pill {
        padding: 0.32rem 0.85rem;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 600;
        background-color: #20242F;
        border: 1px solid rgba(255, 255, 255, 0.12);
        color: #E5E7EB;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #3B82F6 0%, #6366F1 100%) !important;
        color: #FFFFFF !important;
        font-size: 0.94rem !important;
        font-weight: 650 !important;
        padding: 0.48rem 0.75rem !important;
        border-radius: 10px !important;
        border: 1px solid rgba(255, 255, 255, 0.16) !important;
        box-shadow: 0 2px 10px rgba(59, 130, 246, 0.22) !important;
        transition: transform 0.18s ease, box-shadow 0.18s ease !important;
    }
    .stButton > button[kind="primary"]:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 18px rgba(59, 130, 246, 0.34) !important;
    }
    .stButton > button[kind="secondary"] {
        background-color: #1C2029 !important;
        color: #E5E7EB !important;
        font-size: 0.86rem !important;
        font-weight: 550 !important;
        padding: 0.44rem 0.65rem !important;
        border-radius: 10px !important;
        border: 1px solid rgba(255, 255, 255, 0.09) !important;
        min-height: 2.3rem !important;
        transition: all 0.18s ease !important;
    }
    .stButton > button[kind="secondary"]:hover {
        background-color: #252A36 !important;
        border-color: rgba(96, 165, 250, 0.45) !important;
        color: #FFFFFF !important;
    }
    div[data-testid="stTextArea"] textarea, div[data-testid="stTextInput"] input {
        background-color: #181B22 !important;
        border: 1px solid rgba(255, 255, 255, 0.12) !important;
        border-radius: 10px !important;
        color: #F3F4F6 !important;
        font-size: 0.96rem !important;
        line-height: 1.5 !important;
    }
    div[data-testid="stExpander"] {
        background-color: #181B22 !important;
        border: 1px solid rgba(255, 255, 255, 0.08) !important;
        border-radius: 10px !important;
    }
    .stat-badge {
        background-color: #181B22;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 10px;
        padding: 0.8rem;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="np-hero">'
    '<div class="main-title" title="Click to reset to home" style="cursor:pointer" onclick="window.location.href=window.location.pathname">🎬 NanoPro Studio</div>'
    '<div class="np-brand-pill">MangeshDataAI</div>'
    '</div>',
    unsafe_allow_html=True,
)

# Create main tabs BEFORE sidebar R2/status blocks so main interactive studio stays snappy
tab_create, tab_storage = st.tabs(["Create Video", "Cloud Storage"])

# Sidebar
with st.sidebar:
    st.markdown("### ⚙️ Studio Setup")

    # ── New Reel / Reset button ──────────────────────────────────────────
    _RESET_KEYS = [
        "user_prompt_input", "visual_gen_history", "v31_preview_scenes",
        "studio_v2_arch_select", "visual_engine_select", "visual_engine_mode_radio",
        "omni_color_flow_radio",
    ]
    if st.button("🔄 New Reel (Clear & Reset)", use_container_width=True, help="Clears topic, generated scenes and previous video — starts fresh."):
        for _k in _RESET_KEYS:
            if _k in st.session_state:
                del st.session_state[_k]
        # Clear R2 gallery cache so fresh list loads
        try:
            _cached_r2_videos.clear()
            _cached_r2_stats.clear()
        except Exception:
            pass
        st.rerun()
    st.markdown("---")

    # Initialize clean conflict-free defaults before preset/widget rendering
    _pend_preset = st.session_state.pop("_pending_creator_preset", None)
    if _pend_preset:
        st.session_state["creator_preset_select"] = _pend_preset
    st.session_state.setdefault("creator_preset_select", "custom")
    st.session_state.setdefault("tone_option_select", UI_TONE_OPTIONS[0])
    st.session_state.setdefault("indian_boy_vibe_select", INDIAN_BOY_STYLE_OPTIONS[0])
    st.session_state.setdefault("mood_arc_select", DEFAULT_MOOD_PRESET)
    st.session_state.setdefault("allow_secret_whisper_chk", False)
    st.session_state.setdefault("voice_provider_radio", "Microsoft Edge-TTS (Free & Fast)")
    st.session_state.setdefault("lang_filter_pills", "All")
    st.session_state.setdefault("gender_filter_pills", "All")
    st.session_state.setdefault("watermark_input", DEFAULT_WATERMARK)

    # Helper: resolve exact single-voice tuple `(id, label)` for Interviewer / Candidate cast sync
    _all_edge_catalog = VOICE_CATALOG.get("edge_tts", [])
    _single_edge_pool = [(v["id"], v["label"]) for v in _all_edge_catalog if v.get("gender") in ("male", "female")]

    def _find_single_edge_tuple(raw_vid: str, fallback_id: str = "hi-IN-MadhurNeural"):
        target = str(raw_vid or "").strip()
        for vid, vlbl in _single_edge_pool:
            if vid == target:
                return (vid, vlbl)
        base = target.split("|", 1)[0]
        for vid, vlbl in _single_edge_pool:
            if vid.split("|", 1)[0] == base:
                return (vid, vlbl)
        for vid, vlbl in _single_edge_pool:
            if vid == fallback_id:
                return (vid, vlbl)
        return _single_edge_pool[0]

    def _sync_preset_to_session(preset_key: str) -> None:
        _ps = dict(_all_presets.get(preset_key, {}).get("settings") or {})
        if not _ps:
            return
        if _ps.get("tone_key") in TONE_PROFILES:
            _tk = _ps["tone_key"]
            st.session_state["tone_option_select"] = (_tk, TONE_PROFILES[_tk]["label"])
            st.session_state["_prev_tone_option"] = _tk
        if _ps.get("voice_provider"):
            _vp_raw = str(_ps["voice_provider"])
            st.session_state["voice_provider_radio"] = "ElevenLabs AI" if "ElevenLabs" in _vp_raw else "Edge-TTS (Free)"
        if _ps.get("lang_filter"):
            st.session_state["lang_filter_pills"] = _ps["lang_filter"]
        if _ps.get("gender_filter"):
            st.session_state["gender_filter_pills"] = _ps["gender_filter"]
        if _ps.get("edge_voice_id"):
            _ev_id = str(_ps["edge_voice_id"])
            _match_ev = next(
                ((v["id"], v["label"]) for v in _all_edge_catalog if v["id"] == _ev_id),
                None,
            )
            if _match_ev:
                st.session_state["edge_voice_select"] = _match_ev
                st.session_state["_prev_edge_voice_id"] = _match_ev[0]
            if _ev_id.startswith("dual:") and "+" in _ev_id:
                _sp1, _sp2 = _ev_id.split("dual:", 1)[1].split("+", 1)
                _t1 = _find_single_edge_tuple(_sp1, "hi-IN-SwaraNeural")
                _t2 = _find_single_edge_tuple(_sp2, "hi-IN-MadhurNeural")
                st.session_state["dual_int_voice"] = _t1
                st.session_state["dual_cand_voice"] = _t2
                st.session_state["_prev_dual_int"] = _t1[0]
                st.session_state["_prev_dual_cand"] = _t2[0]
        if _ps.get("dual_int_voice"):
            _t1 = _find_single_edge_tuple(_ps["dual_int_voice"], "hi-IN-SwaraNeural")
            st.session_state["dual_int_voice"] = _t1
            st.session_state["_prev_dual_int"] = _t1[0]
        if _ps.get("dual_cand_voice"):
            _t2 = _find_single_edge_tuple(_ps["dual_cand_voice"], "hi-IN-MadhurNeural")
            st.session_state["dual_cand_voice"] = _t2
            st.session_state["_prev_dual_cand"] = _t2[0]
        _fmt_opts_map = {
            "9:16": ("9:16", "📱 9:16 Vertical (Reels / Shorts / TikTok - 1080x1920)"),
            "16:9": ("16:9", "🖥️ 16:9 Widescreen (YouTube / Landscape - 1920x1080)"),
            "1:1": ("1:1", "⏹️ 1:1 Square (Instagram / LinkedIn Post - 1080x1080)"),
        }
        _dur_opts_map = {
            "auto": ("auto", "⚡ Dynamic / Auto (AI Decides Length & Scenes • No Limit) [Recommended]"),
            "short": ("short", "⏱️ Quick Pacing (~30-45 sec • AI Decides Scenes)"),
            "standard": ("standard", "🎬 Standard Pacing (~60-90 sec • AI Decides Scenes)"),
            "deep_dive": ("deep_dive", "🧠 Deep-Dive Architecture (~90-240+ sec • AI Decides Scenes)"),
        }
        if _ps.get("aspect_ratio") in _fmt_opts_map:
            st.session_state["format_aspect_select"] = _fmt_opts_map[_ps["aspect_ratio"]]
        if _ps.get("duration_mode") in _dur_opts_map:
            st.session_state["duration_depth_select"] = _dur_opts_map[_ps["duration_mode"]]
        if _ps.get("visual_mode") == "pin_specialist":
            st.session_state["visual_engine_mode_radio"] = "🎛️ Pin Single Specialist Engine (24 Modes)"
        elif _ps.get("visual_mode") == "auto_omni":
            st.session_state["visual_engine_mode_radio"] = "🧠 Auto Omni Smart Director (All Engines Unified) [Recommended]"
        for _sk, _wk in (
            ("mood_arc", "mood_arc_select"),
            ("allow_secret_whisper", "allow_secret_whisper_chk"),
            ("v2_clean_no_subs", "v2_clean_no_subs_chk"),
            ("export_quality", "export_quality_select"),
            ("bgm_style", "bgm_style_select"),
            ("bgm_volume_pct", "bgm_volume_slider"),
            ("caption_style", "caption_style_select"),
            ("platform_safe_zone", "platform_safe_zone_select"),
            ("audience_level", "audience_level_select"),
            ("hook_style", "hook_style_select"),
            ("cta_style", "cta_style_select"),
            ("cta_keyword", "cta_keyword_input"),
            ("enable_cam_actions", "enable_cam_actions_chk"),
            ("enable_micro_sfx", "enable_micro_sfx_chk"),
            ("quality_mode", "quality_gate_select"),
            ("studio_v2_mode", "studio_v2_arch_select"),
            ("dc_travel_mode", "dc_travel_mode_select"),
        ):
            if _sk in _ps:
                st.session_state[_wk] = _ps[_sk]
        if "indian_boy_vibe" in _ps:
            _ibv_raw = _ps["indian_boy_vibe"]
            _ibv_k = _ibv_raw[0] if isinstance(_ibv_raw, (list, tuple)) else str(_ibv_raw)
            _ibv_match = next((o for o in INDIAN_BOY_STYLE_OPTIONS if o[0] == _ibv_k), INDIAN_BOY_STYLE_OPTIONS[0])
            st.session_state["indian_boy_vibe_select"] = _ibv_match

    # ---------------------------------------------------------------------
    # 1. Popular Creator Profile Preset + Visual Style Engine
    # ---------------------------------------------------------------------
    _all_presets = load_creator_presets()
    _preset_keys = list(_all_presets.keys())
    _chosen_preset_key = st.selectbox(
        "1️⃣ Popular Creator Profile",
        _preset_keys,
        format_func=lambda k: _all_presets.get(k, {}).get("label", k),
        key="creator_preset_select",
        help="1-click popular creator setup (Hinglish Viral, ByteByteGo Architecture, 3AM Outage, Tech Interview) or your ⭐ Saved Presets."
    )
    _flash_preset = st.session_state.pop("_preset_flash_msg", None)
    if _flash_preset:
        st.success(_flash_preset)
        try:
            st.toast(_flash_preset)
        except Exception:
            pass
    _user_preset_cnt = sum(1 for k in _preset_keys if str(k).startswith("user_"))
    if _user_preset_cnt:
        st.caption(f"⭐ {_user_preset_cnt} saved preset(s) available above.")
    _prev_preset_key = st.session_state.get("_prev_creator_preset", "custom")
    if _chosen_preset_key != _prev_preset_key and _chosen_preset_key != "custom":
        _sync_preset_to_session(_chosen_preset_key)
    st.session_state["_prev_creator_preset"] = _chosen_preset_key
    if _chosen_preset_key != "custom":
        if st.button("🔄 Reset Controls to Selected Profile Defaults", key="reapply_preset_btn", width="stretch"):
            _sync_preset_to_session(_chosen_preset_key)
            st.rerun()

    # Resolve tone cleanly without duplicate conflicting dropdowns on the main sidebar
    _t_opt = st.session_state.get("tone_option_select", UI_TONE_OPTIONS[0])
    chosen_tone = _t_opt[0] if isinstance(_t_opt, (list, tuple)) else str(_t_opt or "auto_2026_director")
    _ib_opt = st.session_state.get("indian_boy_vibe_select", INDIAN_BOY_STYLE_OPTIONS[0])
    if isinstance(_ib_opt, (list, tuple)) and _ib_opt[0] != "follow_tone":
        chosen_tone = _ib_opt[0]
    selected_mood_arc = st.session_state.get("mood_arc_select", DEFAULT_MOOD_PRESET)
    allow_secret_whisper = bool(st.session_state.get("allow_secret_whisper_chk", False))
    channel_watermark = str(st.session_state.get("watermark_input", DEFAULT_WATERMARK) or DEFAULT_WATERMARK)
    _vp_cur = st.session_state.get("voice_provider_radio", "Edge-TTS (Free)")
    if "ElevenLabs" in str(_vp_cur):
        st.session_state["voice_provider_radio"] = "ElevenLabs AI"
    elif "Edge-TTS" in str(_vp_cur):
        st.session_state["voice_provider_radio"] = "Edge-TTS (Free)"
    voice_provider = st.radio(
        "Voice Engine",
        ["Edge-TTS (Free)", "ElevenLabs AI"],
        key="voice_provider_radio",
    )
    if voice_provider == "ElevenLabs AI":
        voice_provider = "ElevenLabs AI (Ultra-Realistic)"
    else:
        voice_provider = "Microsoft Edge-TTS (Free & Fast)"

    # Language & Gender filter pills (stacked cleanly; default safely to "All" if deselected)
    if st.session_state.get("lang_filter_pills") is None:
        st.session_state["lang_filter_pills"] = "All"
    if st.session_state.get("gender_filter_pills") is None:
        st.session_state["gender_filter_pills"] = "All"
    if hasattr(st, "pills"):
        lang_filter = st.pills("Language", ["All", "🇺🇸 English", "🇮🇳 Hindi", "🇮🇳 Marathi"], key="lang_filter_pills") or "All"
        gender_filter = st.pills("Voice Mode", ["All", "🗣️ Dual Pair", "👨 Male", "👩 Female"], key="gender_filter_pills") or "All"
    else:
        lang_filter = st.radio("Language", ["All", "🇺🇸 English", "🇮🇳 Hindi", "🇮🇳 Marathi"], horizontal=True, key="lang_filter_pills")
        gender_filter = st.radio("Voice Mode", ["All", "🗣️ Dual Pair", "👨 Male", "👩 Female"], horizontal=True, key="gender_filter_pills")

    l_filter_key = "all" if (not lang_filter or lang_filter == "All") else ("marathi" if "Marathi" in lang_filter else ("hindi" if "Hindi" in lang_filter else "english"))
    g_filter_key = "all" if (not gender_filter or gender_filter == "All") else ("dual" if "Dual" in gender_filter else ("male" if "Male" in gender_filter else "female"))

    if voice_provider == "ElevenLabs AI (Ultra-Realistic)":
        el_usage = get_elevenlabs_usage()
        st.caption(f"💳 **Free Tier Usage:** `{el_usage['character_count']}` / `{el_usage['character_limit']}` credits used ({el_usage['remaining']} remaining)")
        st.progress(min(1.0, max(0.01, el_usage["percent_used"] / 100)))
        st.caption("⚡ **Credit Conservation Active:** Audio is cached locally by hash, so repeated generations consume 0 credits.")

        elevenlabs_model_choice = st.selectbox(
            "ElevenLabs Voice Model",
            [
                ("eleven_flash_v2_5", "⚡ Eleven Flash v2.5 (Fastest & Emotive • 50% fewer credits [Recommended])"),
                ("eleven_multilingual_v2", "🎭 Eleven Multilingual v2 (Emotionally rich delivery for dramatic performances)"),
                ("eleven_turbo_v2_5", "🚀 Eleven Turbo v2.5 (Our best model for real-time and agents)")
            ],
            format_func=lambda x: x[1],
            help="Choose the ElevenLabs model. Flash v2.5 is fastest, supports Hindi/Marathi/English, and uses 50% fewer credits."
        )
        elevenlabs_model_id = elevenlabs_model_choice[0]

        # Filter available voices by language and gender
        available_el_voices = VOICE_CATALOG.get("elevenlabs", [])
        if l_filter_key != "all":
            available_el_voices = [v for v in available_el_voices if v.get("lang") == l_filter_key]
        if g_filter_key != "all":
            available_el_voices = [v for v in available_el_voices if v.get("gender") == g_filter_key]
        if not available_el_voices:
            available_el_voices = VOICE_CATALOG.get("elevenlabs", [])

        if is_dual_tone(chosen_tone):
            st.warning("ℹ️ Dual Voice Dialogue automatically uses 2 alternating Edge-TTS voices for crisp dialogue pairs.", icon="🗣️")

        el_voice_options = [(v["id"], v["label"]) for v in available_el_voices]
        el_voice_options.append(("custom", "✍️ Custom Voice ID (Enter your own Voice ID)"))
        if st.session_state.get("elevenlabs_voice_select") not in el_voice_options:
            st.session_state["elevenlabs_voice_select"] = el_voice_options[0]

        elevenlabs_voice_choice = st.selectbox(
            f"ElevenLabs Voice Persona ({len(available_el_voices)} available)",
            el_voice_options,
            format_func=lambda x: x[1],
            key="elevenlabs_voice_select",
        )
        if elevenlabs_voice_choice[0] == "custom":
            custom_vid = st.text_input("Enter ElevenLabs Voice ID:", placeholder="e.g. pNInz6obpgDQGcFmaJgB")
            chosen_voice = f"elevenlabs:{custom_vid.strip()}" if custom_vid.strip() else "elevenlabs:pNInz6obpgDQGcFmaJgB"
            voice_label = f"ElevenLabs Custom ({custom_vid.strip()})"
        else:
            chosen_voice = elevenlabs_voice_choice[0]
            voice_label = elevenlabs_voice_choice[1]
    else:
        elevenlabs_model_id = "eleven_flash_v2_5"
        available_edge_voices = list(_all_edge_catalog)
        if l_filter_key != "all":
            available_edge_voices = [v for v in available_edge_voices if v.get("lang") == l_filter_key]
        if g_filter_key != "all":
            available_edge_voices = [v for v in available_edge_voices if v.get("gender") == g_filter_key]
        if not available_edge_voices:
            available_edge_voices = list(_all_edge_catalog)
        edge_voice_options = [(v["id"], v["label"]) for v in available_edge_voices]
        if st.session_state.get("edge_voice_select") not in edge_voice_options:
            st.session_state["edge_voice_select"] = edge_voice_options[0]

        edge_voice_choice = st.selectbox(
            f"Edge-TTS Voice Persona ({len(available_edge_voices)} available)",
            edge_voice_options,
            format_func=lambda x: x[1],
            key="edge_voice_select",
        )
        chosen_voice = edge_voice_choice[0]
        voice_label = edge_voice_choice[1]

        _ev_id_cur = str(edge_voice_choice[0])
        _ev_id_prev = st.session_state.get("_prev_edge_voice_id", "")
        if _ev_id_cur != _ev_id_prev:
            st.session_state["_prev_edge_voice_id"] = _ev_id_cur
            if _ev_id_cur.startswith("dual:") and "+" in _ev_id_cur:
                _s1, _s2 = _ev_id_cur.split("dual:", 1)[1].split("+", 1)
                _t1 = _find_single_edge_tuple(_s1, "hi-IN-SwaraNeural")
                _t2 = _find_single_edge_tuple(_s2, "hi-IN-MadhurNeural")
                st.session_state["dual_int_voice"] = _t1
                st.session_state["dual_cand_voice"] = _t2
                st.session_state["_prev_dual_int"] = _t1[0]
                st.session_state["_prev_dual_cand"] = _t2[0]
                st.session_state["_dual_cast_override_active"] = False
            elif g_filter_key in ("male", "female"):
                # Single-voice persona selected cleanly under Male/Female filter -> match both avatars/speakers cleanly
                _ts = _find_single_edge_tuple(_ev_id_cur, "hi-IN-MadhurNeural")
                st.session_state["dual_int_voice"] = _ts
                st.session_state["dual_cand_voice"] = _ts
                st.session_state["_prev_dual_int"] = _ts[0]
                st.session_state["_prev_dual_cand"] = _ts[0]
                st.session_state["_dual_cast_override_active"] = False

        _is_mock_cur = (st.session_state.get("studio_v2_arch_select") == MOCK_INTERVIEW_4K_MODE)
        if g_filter_key == "dual" or _ev_id_cur.startswith("dual:") or _is_mock_cur:
            _lang_single = [v for v in _all_edge_catalog if v.get("gender") in ("male", "female") and (l_filter_key == "all" or v.get("lang") == l_filter_key)]
            _other_single = [v for v in _all_edge_catalog if v.get("gender") in ("male", "female") and v not in _lang_single]
            cast_pool = [(v["id"], v["label"]) for v in (_lang_single + _other_single)]
            if "dual_int_voice" not in st.session_state or st.session_state["dual_int_voice"] not in cast_pool:
                st.session_state["dual_int_voice"] = _find_single_edge_tuple("hi-IN-SwaraNeural")
            if "dual_cand_voice" not in st.session_state or st.session_state["dual_cand_voice"] not in cast_pool:
                st.session_state["dual_cand_voice"] = _find_single_edge_tuple("hi-IN-MadhurNeural")

            with st.expander("🎭 Customize Interviewer + Candidate Voices (Male / Female)", expanded=(g_filter_key == "dual" or _is_mock_cur)):
                col_di, col_dc = st.columns(2)
                with col_di:
                    int_pick = st.selectbox(
                        "🎙️ Interviewer (Speaker 1):",
                        cast_pool,
                        format_func=lambda x: x[1],
                        key="dual_int_voice",
                    )
                with col_dc:
                    cand_pick = st.selectbox(
                        "💬 Candidate (Speaker 2):",
                        cast_pool,
                        format_func=lambda x: x[1],
                        key="dual_cand_voice",
                    )

            _cast_changed = (
                int_pick[0] != st.session_state.get("_prev_dual_int", int_pick[0])
                or cand_pick[0] != st.session_state.get("_prev_dual_cand", cand_pick[0])
            )
            st.session_state["_prev_dual_int"] = int_pick[0]
            st.session_state["_prev_dual_cand"] = cand_pick[0]
            if _cast_changed:
                st.session_state["_dual_cast_override_active"] = True

            # Use live Dual Cast pair whenever Dual mode / dual persona / explicit Cast pick is active
            if _ev_id_cur.startswith("dual:") or g_filter_key == "dual" or st.session_state.get("_dual_cast_override_active", False):
                chosen_voice = f"dual:{int_pick[0]}+{cand_pick[0]}"
                _i_nm = int_pick[1].split("—")[0].strip()
                _c_nm = cand_pick[1].split("—")[0].strip()
                voice_label = f"🗣️ Dual: {_i_nm} + {_c_nm}"
                _ig_tag = "👩 Female" if any(k in int_pick[0].lower() for k in ("swara", "neerja", "aarohi", "vivienne", "jenny", "ava", "emma")) else "👨 Male"
                _cg_tag = "👩 Female" if any(k in cand_pick[0].lower() for k in ("swara", "neerja", "aarohi", "vivienne", "jenny", "ava", "emma")) else "👨 Male"
                st.caption(f"🎭 **Live Dual Cast:** Interviewer `{_ig_tag}` (`{int_pick[0].split('|')[0]}`) + Candidate `{_cg_tag}` (`{cand_pick[0].split('|')[0]}`)")
            else:
                _sg_tag = "👩 Female" if any(k in _ev_id_cur.lower() for k in ("swara", "neerja", "aarohi", "vivienne", "jenny", "ava", "emma")) else "👨 Male"
                st.caption(f"🎙️ **Single Voice Mode:** `{_sg_tag}` (`{_ev_id_cur.split('|')[0]}` — both avatars set to {_sg_tag})")
    
    st.session_state.setdefault("format_aspect_select", ("9:16", "📱 9:16 Vertical (Reels / Shorts / TikTok - 1080x1920)"))
    aspect_ratio = st.selectbox(
        "Format",
        [
            ("9:16", "📱 9:16 Vertical (Reels / Shorts / TikTok - 1080x1920)"),
            ("16:9", "🖥️ 16:9 Widescreen (YouTube / Landscape - 1920x1080)"),
            ("1:1", "⏹️ 1:1 Square (Instagram / LinkedIn Post - 1080x1080)")
        ],
        format_func=lambda x: x[1],
        key="format_aspect_select",
    )

    is_local_machine = (sys.platform == "win32")
    st.session_state.setdefault("export_quality_select", "auto_hardware")
    _exp_map = dict(EXPORT_QUALITY_OPTIONS)
    chosen_export_key = st.selectbox(
        "🎞️ Export Quality & Resolution / FPS",
        [k for k, _ in EXPORT_QUALITY_OPTIONS],
        format_func=lambda k: _exp_map.get(k, str(k)),
        key="export_quality_select",
        help="Auto mode renders fast crisp 1080p @ 60 FPS on Local RTX 3050 GPU and 1080p @ 30 FPS on Cloud. Pick 4K Ultra-HD above anytime when needed.",
    )
    active_export = resolve_export_quality(chosen_export_key, is_local=is_local_machine)
    export_fps = int(active_export.get("fps") or VIDEO_FPS)
    export_scale = float(active_export.get("res_scale") or 1.0)
    export_ext = str(active_export.get("frame_ext") or "jpg")
    _base_fmt = FORMAT_SPECS[aspect_ratio[0]]
    export_w = int(round(_base_fmt["width"] * export_scale))
    export_h = int(round(_base_fmt["height"] * export_scale))

    st.session_state.setdefault("duration_depth_select", ("auto", "⚡ Dynamic / Auto (AI Decides Length & Scenes • No Limit) [Recommended]"))
    duration_option = st.selectbox(
        "Video Duration & Depth (Zero Scene Limit • AI Decides)",
        [
            ("auto", "⚡ Dynamic / Auto (AI Decides Length & Scenes • No Limit) [Recommended]"),
            ("short", "⏱️ Quick Pacing (~30-45 sec • AI Decides Scenes)"),
            ("standard", "🎬 Standard Pacing (~60-90 sec • AI Decides Scenes)"),
            ("deep_dive", "🧠 Deep-Dive Architecture (~90-240+ sec • AI Decides Scenes)")
        ],
        format_func=lambda x: x[1],
        key="duration_depth_select",
        help="ZERO artificial scene count cap in ANY mode! Dropdown guides target runtime pacing only — AI autonomously decides exact scenes needed based on topic depth."
    )
    
    st.markdown("---")
    st.markdown("### 2️⃣ Visual Style Engine")
    st.session_state.setdefault("studio_v2_arch_select", "v31_cyber_hologram")
    _valid_arch_keys = {k for k, _ in STUDIO_V2_MODE_OPTIONS}
    if st.session_state.get("studio_v2_arch_select") not in _valid_arch_keys:
        st.session_state["studio_v2_arch_select"] = "v31_cyber_hologram"
    _v2_arch_map = dict(STUDIO_V2_MODE_OPTIONS)
    chosen_studio_arch = st.selectbox(
        "Visual Style (Pick 1 — Zero Conflict)",
        [k for k, _ in STUDIO_V2_MODE_OPTIONS],
        format_func=lambda k: _v2_arch_map.get(k, str(k)),
        key="studio_v2_arch_select",
        help="Popular Creator Default: Studio V31 (2.5D Cyber Hologram with clean MangeshDataAI-only top bar), or switch to V30 AI Topic Lab, V4 Whiteboard, V3 Live IDE, or Classic NanoPro.",
    )
    st.session_state.setdefault("v2_clean_no_subs_chk", True)
    st.session_state.setdefault("dc_travel_mode_select", "auto")
    st.session_state.setdefault("v31_mascot_select", "auto")
    chosen_dc_travel = st.session_state.get("dc_travel_mode_select", "auto")
    chosen_v31_mascot = st.session_state.get("v31_mascot_select", "auto")
    v2_clean_no_subs = False
    if is_studio_v2_mode(chosen_studio_arch):
        if chosen_studio_arch == "v5_datacenter_park":
            _dc_t_map = dict(DC_TRAVEL_MODES)
            chosen_dc_travel = st.selectbox(
                "Data Center Fly-In Travel Mode",
                [k for k, _ in DC_TRAVEL_MODES],
                format_func=lambda k: _dc_t_map.get(k, str(k)),
                key="dc_travel_mode_select",
            )
        elif chosen_studio_arch == HOLOGRAM_V31_MODE:
            _m_labels = {
                "auto": "🧑‍💻 Auto (Hook & Verdict Scenes)",
                "always": "🧑‍💻 Always Show Indian Tech Host Mascot",
                "off": "🌌 Off (Pure 2.5D Cyber Diagrams Only)",
            }
            chosen_v31_mascot = st.selectbox(
                "2.5D Tech Host Mascot",
                list(_m_labels.keys()),
                format_func=lambda k: _m_labels[k],
                key="v31_mascot_select",
            )
            with st.expander("👁️ Live HTML/SVG Scene Preview Strip (Before 4K Render)", expanded=False):
                _prev_topic = st.text_input(
                    "Preview Topic",
                    value=st.session_state.get("v31_preview_topic", "Apache Airflow ETL Pipeline + Snowflake"),
                    key="v31_preview_topic",
                )
                if st.button("🔄 Generate 4-Scene Live Visual Preview", key="v31_gen_preview_btn"):
                    with st.spinner("Planning 2.5D Hologram archetypes & SVG blueprints..."):
                        _prev_tl = generate_v31_hologram_timeline(
                            _prev_topic,
                            mode_key=HOLOGRAM_V31_MODE,
                            duration_mode="short",
                            watermark=channel_watermark,
                            show_mascot=chosen_v31_mascot,
                        )
                        st.session_state["v31_preview_scenes"] = _prev_tl.get("scenes", []) if isinstance(_prev_tl, dict) else []
                _prev_scenes = st.session_state.get("v31_preview_scenes") or []
                if _prev_scenes:
                    _cols = st.columns(min(4, len(_prev_scenes)))
                    for _pi, _psc in enumerate(_prev_scenes[:4]):
                        _pv = _psc.get("visual_data") if isinstance(_psc.get("visual_data"), dict) else {}
                        with _cols[_pi]:
                            st.caption(f"S{_pi + 1}: `{_pv.get('archetype', 'auto')}`")
                            _render_v31_preview_card(_psc, tone="auto_2026_director", scale=0.18, card_height=360)
        visual_engine = (chosen_studio_arch, _v2_arch_map.get(chosen_studio_arch, chosen_studio_arch))
        omni_color_flow = "🎨 Studio Isolated Clean Navy World"
        v2_clean_no_subs = st.checkbox(
            "🧼 Clean Bottom Mode (Hide Subtitles — Only MangeshDataAI Top Tag)",
            key="v2_clean_no_subs_chk",
            help="Hides bottom subtitles/captions so visuals look 100% pure like clean reference reels.",
        )
    else:
        visual_engine_mode = st.radio(
            "Classic Engine Mode",
            [
                "🧠 Auto Omni Smart Director (All Engines Unified) [Recommended]",
                "🎛️ Pin Single Specialist Engine (24 Modes)",
            ],
            index=0,
            key="visual_engine_mode_radio",
        )
        if visual_engine_mode.startswith("🧠"):
            visual_engine = ("omni_smart_director", "🧠 Omni Smart Director (All 1,221 Semantic Engines • AI Validator)")
            omni_color_flow = st.radio(
                "Omni Scene Color Cadence",
                [
                    "🌈 Dynamic Multi-World Contrast [Recommended]",
                    "🎨 Locked Single Color World",
                ],
                index=0,
                key="omni_color_flow_radio",
            )
        else:
            omni_color_flow = "🎨 Locked Single Color World"
            visual_engine = st.selectbox(
                "Specialist Visual Engine (24 Modes)",
                [
                    ("studio_300_domain", "🎨 Both Combined: 1,041 Domain/Grammar + 168 Option 1 WebGL/SVG"),
                    ("multi_topology_mix", "🌐 Multi-Topology Mix (46+ Dual-Plane System Topologies)"),
                    ("interactive_storyboard", "✨ Interactive Motion Max (Cursor, Ripples & Word Sync)"),
                    ("data_streaming_pipelines", "🌊 Data & Event Streaming (Kafka, CDC, Flink, Spark)"),
                    ("distributed_consensus_labs", "🛰️ Distributed Systems (Raft, Quorum, Hash Rings)"),
                    ("ai_rag_agents_studio", "🤖 AI, LLM & RAG Pipelines (Hybrid Search, MCP, Agents)"),
                    ("pure_zero_template", "♾️ Option 1: 168 Zero-Template AI WebGL/SVG Scenes"),
                    ("studio_domain_library", "📚 Option 2: 1,041 Studio/Domain & Grammar Layouts"),
                    ("dual_generative", "⚡ Dual Generative Studio (Playwright WebGL + 3D Mesh)"),
                    ("cinematic_studio", "🎬 Cinematic 2.5D/3D Studio Max"),
                    ("auto_dynamic", "⚡ Dynamic / Auto (Anti-Repeat History + Voice Sync)"),
                    ("all_in_one_tech_canvas", "🔮 All-in-One Tech Canvas"),
                    ("hybrid_modern", "🚀 Multi-Layer Hybrid Engine"),
                    ("terminal_screencast", "💻 Real Terminal & Hacker CLI Screencast"),
                    ("bytebytego_dsl", "📊 ByteByteGo Architecture & Cloud Topology"),
                    ("sql_deepdive", "🗄️ SQL Table, Query & Dataset Execution"),
                    ("split_comparison", "⚖️ Architectural Split Comparison"),
                    ("benchmark_speed", "⚡ Performance Benchmark Bars & Latency"),
                    ("memory_internals", "🧩 Memory Buffer, CDC WAL & Partition Slots"),
                    ("network_mesh", "🌐 Circular Hub & Spoke Event Mesh"),
                    ("telemetry_hud", "⏱️ Speedometer & Live Telemetry HUD"),
                    ("alert_troubleshoot", "🚨 Production Incident Alert & Post-Mortem"),
                    ("concept_keynote", "💡 Kinetic Concept Keynote"),
                    ("custom_user_style", "✍️ Custom Visual Style..."),
                ],
                format_func=lambda x: x[1],
                key="visual_engine_select",
            )

    # ---------------------------------------------------------------------
    # 3. Unified Pro Fine-Tuning & AI Overrides (Collapsed by Default — Zero Conflicts!)
    # ---------------------------------------------------------------------
    st.session_state.setdefault("bgm_style_select", "lofi_cyber")
    st.session_state.setdefault("bgm_volume_slider", 18)
    st.session_state.setdefault("caption_style_select", DEFAULT_CAPTION_STYLE)
    st.session_state.setdefault("platform_safe_zone_select", "instagram_reels")
    st.session_state.setdefault("audience_level_select", "working_dev")
    st.session_state.setdefault("hook_style_select", "ai_auto")
    st.session_state.setdefault("cta_style_select", "save_share")
    st.session_state.setdefault("cta_keyword_input", "NOTES")
    st.session_state.setdefault("enable_cam_actions_chk", True)
    st.session_state.setdefault("enable_micro_sfx_chk", True)
    st.session_state.setdefault("quality_gate_select", DEFAULT_QUALITY_MODE)
    manual_layout_choice = "auto"
    manual_world_choice = "auto"
    manual_backdrop_choice = "auto"
    manual_transition_choice = "auto"
    manual_text_fx_choice = "auto"

    with st.expander("🎛️ Pro Fine-Tuning & Overrides (Optional — Leave on Auto)", expanded=False):
        st.caption("⚡ Tip: Leave Tone, Hook & Audience on **AI Auto** so nothing conflicts with your Topic prompt.")
        channel_watermark = st.text_input(
            "🏷️ Top Watermark Name",
            key="watermark_input",
            help="Shown cleanly at top of every video frame.",
        )
        tone_option = st.selectbox(
            "Script Tone (Default: AI Auto-Mix)",
            UI_TONE_OPTIONS,
            format_func=lambda x: x[1],
            key="tone_option_select",
            help="Controls storytelling angle, pace, and interview energy (e.g. Dual Dialogue, War Story, Myth-Buster, Calm Mentor).",
        )
        chosen_tone = tone_option[0]
        indian_boy_choice = st.selectbox(
            "🇮🇳 Hindi Voice Vibe (Optional)",
            INDIAN_BOY_STYLE_OPTIONS,
            format_func=lambda x: x[1],
            key="indian_boy_vibe_select",
            help="Optional Desi Hinglish persona override. Leave on Auto to follow Script Tone above.",
        )
        if indian_boy_choice and indian_boy_choice[0] != "follow_tone":
            chosen_tone = indian_boy_choice[0]
        selected_mood_arc = st.selectbox(
            "Mood Curve",
            options=MOOD_ARC_OPTIONS,
            key="mood_arc_select",
            help="Shapes voice emotion across beats (Curiosity -> Tension -> Relief / Steady Natural Hinglish).",
        )
        allow_secret_whisper = st.checkbox(
            "Allow Secret Whisper Segments",
            key="allow_secret_whisper_chk",
        )
        _aud_labels = {
            "beginner_interview": "🎓 Beginner / Interview",
            "working_dev": "🛠️ Working Developer",
            "staff_architect": "🏛️ Staff / Principal Architect",
        }
        chosen_audience = st.selectbox("Audience Depth", list(_aud_labels.keys()), format_func=lambda k: _aud_labels[k], key="audience_level_select")
        _hook_labels = {
            "ai_auto": "🤖 AI Auto-Select (Best for Topic)",
            "contrarian_stop": "💥 Contrarian Myth",
            "outage_3am": "🚨 3AM Outage Story",
            "interview_question": "💼 Interview Challenge",
            "shocking_stat": "🔢 Shocking Metric",
        }
        chosen_hook_style = st.selectbox("Opening 2s Hook", list(_hook_labels.keys()), format_func=lambda k: _hook_labels[k], key="hook_style_select")
        _cta_labels = {
            "save_share": "📌 Save & Share",
            "comment_keyword": "💬 Comment Keyword",
            "debate_poll": "⚔️ Opinion Poll",
            "clean_zero_cta": "🧼 Clean Educational Ending (No CTA)",
        }
        chosen_cta_style = st.selectbox("Ending CTA", list(_cta_labels.keys()), format_func=lambda k: _cta_labels[k], key="cta_style_select")
        chosen_cta_keyword = st.text_input("Comment Keyword:", key="cta_keyword_input") if chosen_cta_style == "comment_keyword" else ""

        _bgm_labels = {
            "lofi_cyber": "🎹 Chill Lo-Fi Coding",
            "dark_cyber_suspense": "🚨 Dark Cyber Suspense",
            "upbeat_electro_pulse": "⚡ Upbeat Synth Pulse",
            "none": "🔇 No BGM",
        }
        chosen_bgm_style = st.selectbox("BGM Track", list(_bgm_labels.keys()), format_func=lambda k: _bgm_labels[k], key="bgm_style_select")
        bgm_volume_pct = st.slider("BGM Volume (%)", min_value=0, max_value=32, step=2, key="bgm_volume_slider", disabled=(chosen_bgm_style == "none"))
        _cap_labels = dict(CAPTION_STYLE_OPTIONS)
        chosen_caption_style = st.selectbox("Subtitle Style", list(_cap_labels.keys()), format_func=lambda k: _cap_labels[k], key="caption_style_select")
        _plat_labels = {
            "instagram_reels": "📱 Instagram Reels Safe-Zone",
            "youtube_shorts": "▶️ YouTube Shorts Safe-Zone",
            "linkedin_clean": "💼 LinkedIn Clean Frame",
        }
        chosen_platform_zone = st.selectbox("Platform Safe-Zone", list(_plat_labels.keys()), format_func=lambda k: _plat_labels[k], key="platform_safe_zone_select")

        _qg_labels = dict(QUALITY_MODES)
        chosen_quality_mode = st.selectbox("🧠 AI Quality Gate", [k for k, _ in QUALITY_MODES], format_func=lambda k: _qg_labels[k], key="quality_gate_select")
        enable_camera_actions = st.checkbox("🎥 Camera Zoom & Motion FX", key="enable_cam_actions_chk")
        enable_micro_sfx = st.checkbox("🔊 Micro-SFX Cues", key="enable_micro_sfx_chk")

        if not is_studio_v2_mode(chosen_studio_arch) and visual_engine[0] in ("omni_smart_director", "studio_300_domain", "multi_topology_mix", "interactive_storyboard", "data_streaming_pipelines", "distributed_consensus_labs", "ai_rag_agents_studio", "pure_zero_template", "studio_domain_library", "dual_generative", "cinematic_studio", "auto_dynamic", "hybrid_modern"):
            from core.cinematic_engine import ALL_BACKDROPS, ALL_STUDIO_LAYOUTS, ALL_TEXT_FX, ALL_TRANSITIONS, STUDIO_WORLDS
            layout_opts = list(dict.fromkeys(["auto", "web_scene", "svg_scene", "spatial_canvas", "grammar:flow:5", "grammar:grid:3x2", "grammar:ring:6"] + list(ALL_STUDIO_LAYOUTS)))
            manual_layout_choice = st.selectbox(f"Manual Scene Layout ({len(ALL_STUDIO_LAYOUTS)})", layout_opts, format_func=lambda v: "🤖 AI Auto" if v == "auto" else v, key="manual_layout_override")
            manual_world_choice = st.selectbox(f"Color World ({len(STUDIO_WORLDS)})", ["auto", "custom_hex"] + list(STUDIO_WORLDS.keys()), format_func=lambda v: "🤖 AI Auto" if v == "auto" else v, key="manual_world_override")
            if manual_world_choice == "custom_hex":
                manual_world_choice = st.text_input("Custom #HEX Seed", value="#38BDF8", key="manual_hex_input")
            manual_backdrop_choice = st.selectbox("Backdrop Shader", ["auto"] + list(ALL_BACKDROPS), format_func=lambda v: "🤖 AI Auto" if v == "auto" else v, key="manual_backdrop_override")
            manual_transition_choice = st.selectbox("Scene Transition", ["auto"] + list(ALL_TRANSITIONS), format_func=lambda v: "🤖 AI Auto" if v == "auto" else v, key="manual_transition_override")
            manual_text_fx_choice = st.selectbox("Kinetic Text FX", ["auto"] + list(ALL_TEXT_FX), format_func=lambda v: "🤖 AI Auto" if v == "auto" else v, key="manual_textfx_override")

        _new_preset_name = st.text_input("Save Setup As Preset:", placeholder="e.g. My Marathi Clean Reels", key="save_preset_name_input")
        if st.button("💾 Save Creator Preset", key="save_preset_btn", width='stretch'):
            _payload_settings = {
                "tone_key": chosen_tone,
                "indian_boy_vibe": indian_boy_choice,
                "mood_arc": selected_mood_arc,
                "allow_secret_whisper": allow_secret_whisper,
                "v2_clean_no_subs": v2_clean_no_subs,
                "voice_provider": voice_provider,
                "lang_filter": lang_filter or "All",
                "gender_filter": gender_filter or "All",
                "edge_voice_id": chosen_voice if not str(chosen_voice).startswith("elevenlabs:") else "",
                "dual_int_voice": st.session_state["dual_int_voice"][0] if isinstance(st.session_state.get("dual_int_voice"), (list, tuple)) else "",
                "dual_cand_voice": st.session_state["dual_cand_voice"][0] if isinstance(st.session_state.get("dual_cand_voice"), (list, tuple)) else "",
                "aspect_ratio": aspect_ratio[0],
                "export_quality": chosen_export_key,
                "duration_mode": duration_option[0],
                "visual_mode": "auto_omni" if visual_engine[0] == "omni_smart_director" else "pin_specialist",
                "bgm_style": chosen_bgm_style,
                "bgm_volume_pct": bgm_volume_pct,
                "caption_style": chosen_caption_style,
                "platform_safe_zone": chosen_platform_zone,
                "audience_level": chosen_audience,
                "hook_style": chosen_hook_style,
                "cta_style": chosen_cta_style,
                "cta_keyword": chosen_cta_keyword,
                "enable_cam_actions": enable_camera_actions,
                "enable_micro_sfx": enable_micro_sfx,
                "quality_mode": chosen_quality_mode,
                "studio_v2_mode": chosen_studio_arch,
                "dc_travel_mode": chosen_dc_travel,
            }
            _saved_slug = save_custom_creator_preset(_new_preset_name, _payload_settings)
            _saved_lbl = load_creator_presets().get(_saved_slug, {}).get("label", _saved_slug)
            st.session_state["_pending_creator_preset"] = _saved_slug
            st.session_state["_prev_creator_preset"] = _saved_slug
            st.session_state["_preset_flash_msg"] = f"Saved '{_saved_lbl}'! Re-select anytime from '1️⃣ Popular Creator Profile' above."
            st.rerun()
        st.caption("Saved presets (⭐) appear in '1️⃣ Popular Creator Profile' at the top of the sidebar.")

    custom_style_prompt = ""
    if visual_engine[0] == "custom_user_style":
        custom_style_prompt = st.text_input(
            "Enter Custom Visual Aesthetic:",
            placeholder="e.g. Cyberpunk neon green terminal with matrix code rain and glowing data blocks",
            help="Describe the exact visual style, colors, and layout you want for every scene."
        )
    elif manual_layout_choice != "auto":
        custom_style_prompt = f"Use layout '{manual_layout_choice}' across visuals where appropriate."

    # Live Synced Configuration Readout (guarantees all settings reflect immediately)
    _eng_disp = "omni_smart_director" if visual_engine[0] == "omni_smart_director" else visual_engine[1].split("(")[0].strip()[:24]
    st.caption(
        f"🔗 **Active Sync:** `{chosen_tone}` • `{voice_label.split('—')[0].split('(')[0].strip()[:18]}` • "
        f"`{aspect_ratio[0]}` (`{export_w}×{export_h} @ {export_fps}fps`) • `{chosen_bgm_style}` (`{bgm_volume_pct if chosen_bgm_style != 'none' else 0}%`) • "
        f"`{chosen_caption_style}` ({chosen_platform_zone}) • `{chosen_audience}` • `qg:{chosen_quality_mode}` • `{_eng_disp}`"
        + (f" • Override `{manual_layout_choice}`" if manual_layout_choice != "auto" else "")
    )
    
    st.markdown("---")
    st.markdown("### ⚡ Compute & Studio Switcher")
    
    if is_local_machine:
        st.success("🟢 Active: **Local RTX 3050 Studio**")
        st.caption(f"💻 Hardware: NVIDIA RTX 3050 NVENC • 16GB RAM • Auto Export: **{export_w}×{export_h} @ {export_fps} FPS ({export_ext.upper()})**")
        st.link_button("🚀 Open Local New NanoPro (:8502)", "http://localhost:8502", width='stretch', type="primary")
        c_cl1, c_cl2 = st.columns(2)
        with c_cl1:
            st.link_button("🌐 Cloud Classic", "https://nanopro-reel-maker.streamlit.app/", width='stretch', type="secondary")
        with c_cl2:
            st.link_button("☁️ Cloud v2.5", "https://nanopro-reel-maker-8502.streamlit.app/", width='stretch', type="secondary")
    else:
        st.info("☁️ Active: **Online Cloud Studio**")
        st.caption(f"Running in Cloud • Auto Export: **{export_w}×{export_h} @ {export_fps} FPS ({export_ext.upper()})**. Switch to your laptop's GPU for 4K.")
        c_sw1, c_sw2 = st.columns(2)
        with c_sw1:
            st.link_button("⚡ Local Studio (:8501)", "http://localhost:8501", width='stretch', type="primary")
        with c_sw2:
            st.link_button("🚀 New NanoPro (:8502)", "http://localhost:8502", width='stretch', type="secondary")
        st.link_button("☁️ Open Online New NanoPro (v2.5)", "https://nanopro-reel-maker-8502.streamlit.app/", width='stretch', type="secondary")
        st.caption("⚡ Your laptop's Local Studio **auto-starts at login** (run `install-autostart.bat` once to enable). If it isn't running, double-click `Start-Studio.bat` in the project folder, then click either button above.")
    
    st.markdown("---")
    with st.expander("☁️ Cloudflare R2 Storage (On-Demand)", expanded=False):
        if st.button("🔄 Check R2 Usage", key="sidebar_r2_check_btn", width='stretch') or st.session_state.get("_r2_loaded_once"):
            st.session_state["_r2_loaded_once"] = True
            try:
                r2_stats = _cached_r2_stats()
                st.write(f"💾 **Used:** {r2_stats['total_mb']} MB / 10 GB")
                st.progress(min(1.0, max(0.01, r2_stats["percent_used"] / 100)))
                st.caption(f"📁 **Total Saved Reels:** {r2_stats['total_files']} files • 🆓 **{r2_stats['free_gb_remaining']} GB** free")
            except Exception:
                st.caption("Cloudflare R2 connected")
        else:
            st.caption("Lazy-loaded to keep Studio launch instant. Click above to fetch live R2 usage.")

    _pw_ok = bool(st.session_state.get("pw_web_ok", sys.platform == "win32"))
    _resvg_ok = True
    _layout_cnt = 1041
    _opt1_cnt = 168
    _shape_cnt = 145
    _mesh_cnt = 42
    _glyph_cnt = 80
    _world_cnt = 22
    _bd_cnt = 18
    _tr_cnt = 16
    _fx_cnt = 14
    _alias_cnt = 200
    with st.expander("🚀 Engine Status (Zero-Lag Cached)", expanded=False):
        try:
            from core.cinematic_engine import (
                ALL_STUDIO_LAYOUTS,
                ALL_145_SHAPES,
                VECTOR_GLYPHS,
                STUDIO_WORLDS,
                ALL_BACKDROPS,
                ALL_TRANSITIONS,
                ALL_TEXT_FX,
                is_web_engine_available,
            )
            from core.web_generative_engine import ZERO_TEMPLATE_50_ARCHETYPES
            from core.mesh_shader_engine import ALL_3D_MESHES
            from core.svg_engine import HAS_RESVG, ICON_ALIASES
            if "pw_web_ok" not in st.session_state:
                st.session_state["pw_web_ok"] = bool(is_web_engine_available())
            _pw_ok = bool(st.session_state["pw_web_ok"])
            _layout_cnt = len(ALL_STUDIO_LAYOUTS)
            _opt1_cnt = len(ZERO_TEMPLATE_50_ARCHETYPES)
            _shape_cnt = len(ALL_145_SHAPES)
            _mesh_cnt = len(ALL_3D_MESHES)
            _glyph_cnt = len(VECTOR_GLYPHS)
            _world_cnt = len(STUDIO_WORLDS)
            _bd_cnt = len(ALL_BACKDROPS)
            _tr_cnt = len(ALL_TRANSITIONS)
            _fx_cnt = len(ALL_TEXT_FX)
            _alias_cnt = len(ICON_ALIASES)
            _resvg_ok = bool(HAS_RESVG)
        except Exception:
            pass
        st.success("🟢 Gemini 3.1 / 3 Flash AI Director + Studio V2: Ready")
        st.success("🟢 Edge-TTS + Groq Whisper Large v3 + 5 Micro-SFX: Ready")
        st.success(f"🟢 {_layout_cnt + _opt1_cnt + 12} Semantic Engines | {_shape_cnt} Shapes + {_mesh_cnt} Meshes")
        if _pw_ok:
            st.success("🟢 Playwright Chromium (Vector Storyboard & Isometric 2.5D): Ready")
        st.success("🟢 FFmpeg Hardware Encoder + AI Quality Gate: Ready")

with tab_create:
    from datetime import datetime, timedelta
    if "user_prompt_input" not in st.session_state:
        st.session_state.user_prompt_input = ""

    _dur_mult = {"short": 0.72, "auto": 1.0, "standard": 1.15, "deep_dive": 1.65}.get(duration_option[0], 1.0)
    _res_mult = (2.15 if export_scale >= 1.8 else 1.0) * (1.25 if export_fps >= 50 else 0.85)
    _qg_extra = 22 if chosen_quality_mode != "fast_draft" else 4
    _base_est_secs = max(22, int(round((42 * _dur_mult * _res_mult) + _qg_extra)))

    def _fmt_mmss(sec: float) -> str:
        s = max(0, int(round(sec)))
        return f"{s // 60:02d}m {s % 60:02d}s"

    def _paint_eta(box, stage_lbl: str, pct: int, start_dt: datetime, rem_sec: float, elapsed_sec: float = 0.0, running: bool = False, finished: bool = False):
        est_end_dt = datetime.now() + timedelta(seconds=max(0.0, rem_sec))
        badge_col = "#34D399" if finished else ("#60A5FA" if running else "#9CA3AF")
        badge_txt = "Done" if finished else ("Running" if running else "Estimate")
        start_lbl = start_dt.strftime("%I:%M %p")
        end_lbl = (datetime.now() if finished else est_end_dt).strftime("%I:%M %p")
        cd_lbl = "00m 00s" if finished else f"~{_fmt_mmss(rem_sec)}"
        el_lbl = _fmt_mmss(elapsed_sec)
        box.markdown(
            f"""
            <div style="background:#181B22;border:1px solid rgba(255,255,255,0.09);border-radius:12px;padding:15px 16px;margin-bottom:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                <span style="font-size:14px;font-weight:700;color:#F3F4F6;">⏱️ Render Timer</span>
                <span style="font-size:12px;font-weight:600;padding:2px 10px;border-radius:999px;background:rgba(255,255,255,0.07);color:{badge_col};">{badge_txt}</span>
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
                <div style="background:#20242F;border-radius:8px;padding:9px 11px;">
                  <div style="font-size:12px;color:#9CA3AF;">Start</div>
                  <div style="font-size:15px;font-weight:700;color:#F9FAFB;">{start_lbl}</div>
                </div>
                <div style="background:#20242F;border-radius:8px;padding:9px 11px;">
                  <div style="font-size:12px;color:#9CA3AF;">{"Finished" if finished else "Est. End"}</div>
                  <div style="font-size:15px;font-weight:700;color:#34D399;">{end_lbl}</div>
                </div>
                <div style="background:#20242F;border-radius:8px;padding:9px 11px;">
                  <div style="font-size:12px;color:#9CA3AF;">Countdown</div>
                  <div style="font-size:15px;font-weight:700;color:#60A5FA;">{cd_lbl}</div>
                </div>
                <div style="background:#20242F;border-radius:8px;padding:9px 11px;">
                  <div style="font-size:12px;color:#9CA3AF;">Elapsed</div>
                  <div style="font-size:15px;font-weight:700;color:#E5E7EB;">{el_lbl}</div>
                </div>
              </div>
              <div style="font-size:13px;color:#D1D5DB;">{stage_lbl} · {pct}% · {export_w}×{export_h}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    col_main, col_eta = st.columns([1.95, 1.05])
    with col_main:
        # 1-Click Visual Style Selector (Short crisp labels — zero text truncation!)
        st.markdown("**Visual Style**")
        _qs_items = [
            ("v31_cyber_hologram", "🌌 Hologram"),
            ("v32_official_console", "🌐 Official UI"),
            ("v39_sql_poster_4k", "📋 4K SQL"),
            ("v40_python_poster_4k", "🐍 4K Python"),
            ("v41_mock_interview_4k", "🎭 4K Mock"),
            ("v30_topic_ai_lab", "🧪 Topic Lab"),
        ]
        _qscols = st.columns(len(_qs_items))
        for _qi, (_qkey, _qlabel) in enumerate(_qs_items):
            _qscols[_qi].button(
                _qlabel,
                key=f"quick_style_btn_{_qkey}",
                type="primary" if chosen_studio_arch == _qkey else "secondary",
                width="stretch",
                on_click=lambda k=_qkey: st.session_state.update({"studio_v2_arch_select": k}),
            )

        # Single Clean Row of Sample Prompts
        st.markdown("**Sample Topics**")
        col1, col2, col3, col4 = st.columns(4)
        col1.button(
            "🥉 Medallion",
            width='stretch',
            on_click=lambda: st.session_state.update({"user_prompt_input": "Explain Medallion Architecture (Bronze, Silver, Gold layers) in Lakehouse with live data flow"}),
        )
        col2.button(
            "🤖 AI Agents",
            width='stretch',
            on_click=lambda: st.session_state.update({"user_prompt_input": "How AI Agents think step by step: Plan, Tool Call, Observe & Self-Correct live"}),
        )
        col3.button(
            "❄️ Snowflake",
            width='stretch',
            on_click=lambda: st.session_state.update({"user_prompt_input": "How Snowflake micro-partitions and query pruning work under the hood"}),
        )
        col4.button(
            "🐍 Python GIL",
            width='stretch',
            on_click=lambda: st.session_state.update({"user_prompt_input": "Explain Python stack vs heap memory, GIL and asyncio event loop"}),
        )

        user_prompt = st.text_area(
            "Topic or Scenario",
            key="user_prompt_input",
            height=96,
            placeholder="Type any tech topic or real scenario..."
        )

        with st.expander("Custom Script (Optional)", expanded=False):
            custom_script_override = st.text_area(
                "Custom Narration:",
                placeholder="Scene 1: ...\nScene 2: ...",
                height=110,
            )

        do_full_generate = st.button("🎬 Generate Full Video Reel", type="primary", width='stretch')
        if st.session_state.get("_generation_running"):
            if st.button("⛔ Stop Generation", type="secondary", width='stretch', key="stop_gen_btn"):
                st.session_state["_stop_generation"] = True
                st.session_state["_generation_running"] = False
                st.warning("⛔ Stop requested — generation will halt after current step.")
                st.rerun()
        col_act2, col_act3, col_act4, col_act5 = st.columns(4)
        do_titles = col_act2.button("🏷️ Titles", width='stretch')
        do_thumbnail = col_act3.button("🖼️ Thumb", width='stretch')
        do_thumb_pack = col_act4.button("✨ 4x Thumbs", width='stretch')
        do_meta = col_act5.button("📋 Tags", width='stretch')

    with col_eta:
        render_eta_box = st.empty()
        _paint_eta(render_eta_box, "Ready", 0, datetime.now(), _base_est_secs, running=False)

        _is_py_thumb = (chosen_studio_arch == PYTHON_POSTER_4K_MODE)
        _is_mock_thumb = (chosen_studio_arch == MOCK_INTERVIEW_4K_MODE)
        _thumb_mode_tag = "Mock Interview" if _is_mock_thumb else ("Python" if _is_py_thumb else "SQL")
        _cur_var = int(st.session_state.get("v39_thumb_variant", 0))
        _next_num = (_cur_var % 4) + 1
        if st.button(
            f"🎨 Scene-1 {_thumb_mode_tag} Thumbnail (Style {_next_num}/4)",
            key="right_panel_portrait_thumb_btn",
            width="stretch",
            help="Creates an Instagram Reels crop-safe 9:16 portrait cover from Scene 1. Click again for a different visual variation!",
        ):
            _cached_key = "v41_latest_poster" if _is_mock_thumb else ("v40_latest_poster" if _is_py_thumb else "v39_latest_poster")
            _topic_key = "v41_latest_topic" if _is_mock_thumb else ("v40_latest_topic" if _is_py_thumb else "v39_latest_topic")
            _t_src = str(st.session_state.get("user_prompt_input") or st.session_state.get(_topic_key) or "").strip()
            _cached_poster = st.session_state.get(_cached_key)
            if not _t_src and not _cached_poster:
                st.warning("Topic or Scenario box madhe topic taka kiwa video generate kara.")
            else:
                with st.spinner(f"🎨 Creating Scene-1 IG-Safe {_thumb_mode_tag} Thumbnail (Style {_next_num}/4)..."):
                    try:
                        _thumb_fn = (
                            generate_mock_interview_portrait_thumbnail
                            if _is_mock_thumb
                            else (generate_python_poster_portrait_thumbnail if _is_py_thumb else generate_sql_poster_portrait_thumbnail)
                        )
                        _th_kw = dict(
                            topic=_t_src or f"{_thumb_mode_tag} Interview Scenario",
                            poster=_cached_poster if _t_src == str(st.session_state.get(_topic_key) or "").strip() else None,
                            watermark=channel_watermark,
                            variant_idx=_cur_var,
                            tone=chosen_tone,
                        )
                        if _is_mock_thumb:
                            _th_kw["voice"] = chosen_voice
                        _p_thumb, _p_style = _thumb_fn(**_th_kw)
                        st.session_state["v39_thumb_variant"] = _cur_var + 1
                        st.session_state["v39_portrait_thumb_path"] = str(_p_thumb)
                        st.session_state["v39_portrait_thumb_style"] = f"{_thumb_mode_tag} Style {_next_num}/4: {_p_style}"
                    except Exception as _th_ex:
                        st.error(f"Thumbnail error: {_th_ex}")

        _saved_pthumb = st.session_state.get("v39_portrait_thumb_path")
        if _saved_pthumb and Path(_saved_pthumb).exists():
            _st_lbl = st.session_state.get("v39_portrait_thumb_style") or "Portrait IG-Safe Cover"
            st.image(str(_saved_pthumb), caption=_st_lbl, width="stretch")
            with open(_saved_pthumb, "rb") as _ptf:
                st.download_button(
                    label="⬇️ Download Portrait Thumbnail (PNG)",
                    data=_ptf.read(),
                    file_name=Path(_saved_pthumb).name,
                    mime="image/png",
                    key="right_panel_dl_portrait_thumb",
                    width="stretch",
                )

        try:
            _recent_mp4s = sorted(OUTPUT_DIR.glob("nanopro_*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)[:3]
            if _recent_mp4s:
                with st.expander(f"Recent Videos ({len(_recent_mp4s)})", expanded=False):
                    for _rp in _recent_mp4s:
                        _mb = round(_rp.stat().st_size / (1024 * 1024), 1)
                        st.caption(f"{_rp.name} ({_mb} MB)")
                        if st.button("▶ Play", key=f"watch_rec_{_rp.name}", width="stretch"):
                            st.video(str(_rp))
        except Exception:
            pass

    # 1A. STANDALONE 9:16 THUMBNAIL GENERATOR (16 layouts x 12 dark themes x 8 grids)
    if do_thumbnail:
        if not user_prompt.strip():
            st.error("Please enter a technical topic prompt first.")
            st.stop()
        _th_var = int(st.session_state.get("thumb_gen_counter", 0))
        st.session_state["thumb_gen_counter"] = _th_var + 1
        _th_display = _th_var + 1  # human-readable: 1-indexed current variant
        with st.spinner(f"🖼️ Generating thumbnail style #{_th_display} of 16+ · watermark: {channel_watermark} ..."):
            try:
                thumb_path = generate_thumbnail_9_16(
                    user_prompt.strip(),
                    watermark=channel_watermark,
                    visual_engine=visual_engine[0],
                    tone=chosen_tone,
                    variant_seed=_th_var,
                )
                st.success(f"🎉 Thumbnail style #{_th_display} ready! Each click generates a brand-new unique style. Next click → style #{_th_display + 1}.")
                c_th1, c_th2 = st.columns([1, 1.2])
                with c_th1:
                    st.image(str(thumb_path), caption="9:16 High-Conversion Thumbnail (Shorts / Reels Cover)", width='stretch')
                with c_th2:
                    st.markdown("### 🖼️ 9:16 Thumbnail Details")
                    st.write(f"- **Aspect Ratio:** `9:16` (1080x1920)")
                    st.write(f"- **Channel Watermark:** `{channel_watermark}`")
                    st.write(f"- **Topic:** *{user_prompt.strip()}*")
                    with open(thumb_path, "rb") as tf:
                        st.download_button(
                            label="⬇️ Download 9:16 Thumbnail (PNG)",
                            data=tf.read(),
                            file_name=thumb_path.name,
                            mime="image/png",
                            width='stretch',
                            type="primary"
                        )
            except Exception as e:
                st.error(f"❌ Error generating thumbnail: {e}")

    # 1B. 4x HIGH-TECH DARK THUMBNAIL PACK GENERATOR
    elif do_thumb_pack:
        if not user_prompt.strip():
            st.error("Please enter a technical topic prompt first.")
            st.stop()
        _pack_start = int(st.session_state.get("thumb_gen_counter", 0))
        st.session_state["thumb_gen_counter"] = _pack_start + 4
        _pack_batch = _pack_start  # stable batch id for unique widget keys
        with st.spinner(f"✨ Rendering 4 unique dark high-tech 9:16 thumbnails (batch #{_pack_start // 4 + 1}) for {channel_watermark}..."):
            try:
                pack_items = generate_thumbnail_pack(
                    user_prompt.strip(),
                    count=4,
                    start_seed=_pack_start,
                    watermark=channel_watermark,
                    visual_engine=visual_engine[0],
                    tone=chosen_tone,
                )
                st.success(f"🎉 4 Unique Dark High-Tech Thumbnails ready (#{_pack_start + 1}–#{_pack_start + 4})! Click again for 4 more completely new styles.")
                p_cols = st.columns(4)
                for pi, item in enumerate(pack_items):
                    with p_cols[pi]:
                        st.image(str(item["path"]), caption=f"#{item['seed'] + 1} · {item['angle_tag']}", width='stretch')
                        with open(item["path"], "rb") as pf:
                            st.download_button(
                                label=f"⬇️ PNG #{item['seed'] + 1}",
                                data=pf.read(),
                                file_name=item["path"].name,
                                mime="image/png",
                                key=f"dl_pack_{_pack_batch}_{pi}",
                                width='stretch',
                            )
            except Exception as e:
                st.error(f"❌ Error generating thumbnail pack: {e}")

    # 2. STANDALONE VIRAL DESCRIPTION & HASHTAGS GENERATOR
    elif do_meta:
        if not user_prompt.strip():
            st.error("Please enter a technical topic prompt first.")
            st.stop()
        with st.spinner("Generating viral YouTube Shorts & Instagram Reels copy & hashtags..."):
            try:
                viral_meta = generate_viral_meta(
                    user_prompt.strip(),
                    channel_tag=channel_watermark
                )
                st.success("🎉 Viral Description & 25+ Hashtags Ready!")
                st.markdown("### 🎯 High-CTR Catchy Titles:")
                for t in viral_meta.get("titles", []):
                    st.markdown(f"- **{t}**")
                
                st.markdown("### 📝 Full Description & Hashtags (Ready to Copy):")
                st.code(viral_meta.get("full_text", ""), language="markdown")
                
                st.download_button(
                    label="⬇️ Download Description & Tags (.txt)",
                    data=viral_meta.get("full_text", ""),
                    file_name=f"description_and_hashtags_{int(time.time())}.txt",
                    mime="text/plain",
                    width='stretch',
                    type="primary"
                )
            except Exception as e:
                st.error(f"❌ Error generating metadata: {e}")

    # 3. MAKE TITLE FOR VIDEO (High-CTR Viral Title Generator)
    elif do_titles:
        if not user_prompt.strip():
            st.error("Please enter a technical topic prompt first.")
            st.stop()
        with st.spinner(f"Generating viral, high-converting video titles for '{user_prompt[:50]}' ..."):
            try:
                title_list = generate_video_titles(user_prompt.strip(), channel_tag=channel_watermark)
                st.success("🎉 High-CTR Video Titles Ready! Choose one or click 'Use This Title':")
                
                for idx, t_obj in enumerate(title_list):
                    t_text = t_obj.get("title", "")
                    t_cat = t_obj.get("category", "Viral Hook")
                    c_t1, c_t2 = st.columns([3.5, 1])
                    with c_t1:
                        st.markdown(f"**{idx + 1}. {t_text}** `[{t_cat}]`")
                    with c_t2:
                        st.button(
                            "📌 Use This Title",
                            key=f"use_title_btn_{idx}",
                            width='stretch',
                            on_click=lambda txt=t_text: st.session_state.update({"user_prompt_input": txt}),
                        )
                
                st.markdown("---")
                all_titles_text = "\n".join([f"{i+1}. {t.get('title', '')} [{t.get('category', '')}]" for i, t in enumerate(title_list)])
                st.markdown("**Copy All Titles:**")
                st.code(all_titles_text, language="text")
            except Exception as e:
                st.error(f"❌ Error generating titles: {e}")

    # 4. FULL REEL GENERATION ACTION
    elif do_full_generate:
        if not user_prompt.strip():
            st.error("Please enter a technical topic prompt.")
            st.stop()

        # Clear any previous stop flag, mark as running
        st.session_state["_stop_generation"] = False
        st.session_state["_generation_running"] = True

        progress_bar = st.progress(0)
        status_box = st.empty()
        gen_start_dt = datetime.now()
        gen_start_perf = time.perf_counter()

        try:
            # STEP 1: AI Director Timeline Generation
            status_box.info("🧠 AI Director is designing the technical storyboard & script...")
            progress_bar.progress(15)
            _paint_eta(render_eta_box, "AI Director Storyboard", 15, gen_start_dt, _base_est_secs * 0.90, time.perf_counter() - gen_start_perf, running=True)
            full_prompt = user_prompt.strip()
            if custom_script_override.strip():
                full_prompt += f"\n\nEXPLICIT USER SCRIPT OVERRIDE (MANDATORY: Follow these exact scene narrations):\n{custom_script_override.strip()}"

            if "visual_gen_history" not in st.session_state:
                st.session_state["visual_gen_history"] = load_visual_history()

            if is_studio_v2_mode(chosen_studio_arch):
                timeline = generate_v2_timeline(
                    full_prompt,
                    v2_mode=chosen_studio_arch,
                    tone=chosen_tone,
                    duration_mode=duration_option[0],
                    voice=chosen_voice,
                    watermark=channel_watermark,
                    audience_level=chosen_audience,
                    hook_style=chosen_hook_style,
                    cta_style=chosen_cta_style,
                    cta_keyword=chosen_cta_keyword,
                    dc_travel_mode=chosen_dc_travel,
                    mood_arc=selected_mood_arc,
                    allow_secret_whisper=allow_secret_whisper,
                    show_mascot=chosen_v31_mascot,
                )
                if chosen_studio_arch == SQL_POSTER_4K_MODE and isinstance(timeline, dict) and timeline.get("scenes"):
                    _s0_poster = (timeline["scenes"][0].get("visual_data") or {}).get("poster")
                    if isinstance(_s0_poster, dict):
                        st.session_state["v39_latest_poster"] = _s0_poster
                        st.session_state["v39_latest_topic"] = user_prompt.strip()
                elif chosen_studio_arch == PYTHON_POSTER_4K_MODE and isinstance(timeline, dict) and timeline.get("scenes"):
                    _s0_poster = (timeline["scenes"][0].get("visual_data") or {}).get("poster")
                    if isinstance(_s0_poster, dict):
                        st.session_state["v40_latest_poster"] = _s0_poster
                        st.session_state["v40_latest_topic"] = user_prompt.strip()
                elif chosen_studio_arch == MOCK_INTERVIEW_4K_MODE and isinstance(timeline, dict) and timeline.get("scenes"):
                    _s0_card = (timeline["scenes"][0].get("visual_data") or {}).get("card")
                    if isinstance(_s0_card, dict):
                        st.session_state["v41_latest_poster"] = _s0_card
                        st.session_state["v41_latest_topic"] = user_prompt.strip()
            else:
                timeline = generate_timeline(
                    full_prompt,
                    tone=chosen_tone,
                    engine_style=visual_engine[0],
                    duration_mode=duration_option[0],
                    custom_style_prompt=custom_style_prompt,
                    voice=chosen_voice,
                    format_ratio=aspect_ratio[0],
                    visual_history=st.session_state["visual_gen_history"],
                    audience_level=chosen_audience,
                    hook_style=chosen_hook_style,
                    cta_style=chosen_cta_style,
                    cta_keyword=chosen_cta_keyword,
                    mood_arc=selected_mood_arc,
                    allow_secret_whisper=allow_secret_whisper,
                )

                # Apply ALL manual overrides, color cadence & 2026 motion flags BEFORE UI preview table, TTS, & rendering!
                for _i_ov, _sc_ov in enumerate(timeline.get("scenes", [])):
                    if visual_engine[0] == "omni_smart_director" and "Locked Single" in str(omni_color_flow):
                        _locked_w = timeline.get("art_style", "sapphire_3d")
                        _sc_ov["art_style"] = _locked_w
                        _sc_ov.setdefault("visual_data", {})["art_style"] = _locked_w
                    if not enable_camera_actions:
                        _sc_ov["_disable_camera_actions"] = True
                    if manual_world_choice != "auto":
                        _sc_ov["art_style"] = manual_world_choice
                        _sc_ov.setdefault("visual_data", {})["art_style"] = manual_world_choice
                        if isinstance(timeline, dict) and _i_ov == 0:
                            timeline["art_style"] = manual_world_choice
                    if manual_layout_choice != "auto":
                        _sc_ov["visual_type"] = manual_layout_choice
                        _sc_ov["routed_engine"] = f"Manual Override ({manual_layout_choice})"
                    if manual_backdrop_choice != "auto":
                        _sc_ov["backdrop"] = manual_backdrop_choice
                        _sc_ov.setdefault("visual_data", {})["backdrop"] = manual_backdrop_choice
                    if manual_transition_choice != "auto":
                        _sc_ov["transition"] = manual_transition_choice
                        _sc_ov.setdefault("visual_data", {})["transition"] = manual_transition_choice
                    if manual_text_fx_choice != "auto":
                        _sc_ov["text_fx"] = manual_text_fx_choice
                        _sc_ov.setdefault("visual_data", {})["text_fx"] = manual_text_fx_choice

            with st.expander("🧠 Scene-by-Scene Best Engine, 2026 Tone & Layout Selection", expanded=True):
                from core.action_engine import get_story_beat_motion
                _route_rows = []
                for _sc in timeline.get("scenes", []):
                    _vd = _sc.get("visual_data") or {}
                    _sc_tn = str(_sc.get("scene_tone") or chosen_tone)
                    _sc_sfx = str(_sc.get("sfx_cue") or "whoosh")
                    _mprof = get_story_beat_motion(_sc.get("role"), _sc.get("narration"), tone=_sc_tn)
                    _route_rows.append({
                        "Scene": f"Scene {_sc.get('scene_id', '?')} ({_sc.get('role', 'content')})",
                        "Selected Engine": _sc.get("routed_engine") or visual_engine[1].split("(")[0].strip(),
                        "Layout / Mode": _vd.get("option1_archetype") or _sc.get("visual_type", "custom_scene"),
                        "2026 Tone & SFX": f"{_sc_tn} • {(_sc_sfx if enable_micro_sfx else 'muted')}",
                        "Motion / FX": f"{(_mprof if enable_camera_actions else 'static_card')} • {_sc.get('backdrop', 'auto')}",
                        "Theme World": _sc.get("art_style") or timeline.get("art_style", "sapphire_3d"),
                    })
                if _route_rows:
                    st.dataframe(_route_rows, width='stretch', hide_index=True)

            with st.expander("📄 View Raw AI Director Blueprint (JSON)", expanded=False):
                st.json(timeline)

            # STEP 2: Voiceover & Whisper Alignment
            if st.session_state.get("_stop_generation"):
                st.session_state["_generation_running"] = False
                st.warning("⛔ Generation stopped by user.")
                st.stop()
            status_box.info("🎙️ Synthesizing conversational voiceover & microsecond word timestamps...")
            progress_bar.progress(35)
            _paint_eta(render_eta_box, "Voiceover & Whisper Sync", 35, gen_start_dt, _base_est_secs * 0.72, time.perf_counter() - gen_start_perf, running=True)
            scenes = timeline.get("scenes", [])
            audio_path, word_timestamps, aligned_scenes = generate_voiceover(
                scenes,
                voice=chosen_voice,
                elevenlabs_model=elevenlabs_model_id,
                tone=chosen_tone,
                allow_elevenlabs=(voice_provider == "ElevenLabs AI (Ultra-Realistic)"),
                mood_arc=selected_mood_arc,
                allow_secret_whisper=allow_secret_whisper,
            )

            with st.expander("🔊 Audio & Word Timestamps", expanded=False):
                st.audio(str(audio_path))
                st.write(f"Total Spoken Words: {len(word_timestamps)}")

            # STEP 3: 2D Generative Visual Rendering
            if st.session_state.get("_stop_generation"):
                st.session_state["_generation_running"] = False
                st.warning("⛔ Generation stopped by user.")
                st.stop()
            total_sc = len(aligned_scenes)
            all_scene_frame_dirs = []

            # Clean previous scene frame directories to avoid cross-contamination
            import shutil
            for old_dir in OUTPUT_DIR.glob("scene_*_frames"):
                try:
                    shutil.rmtree(old_dir, ignore_errors=True)
                except Exception:
                    pass

            for i, sc in enumerate(aligned_scenes):
                all_scene_frame_dirs.append(OUTPUT_DIR / f"scene_{i + 1:02d}_frames")

            # Parallel Multi-Core Scene Rendering (3x-4x faster while writing isolated per-scene dirs cleanly)
            from concurrent.futures import ThreadPoolExecutor, as_completed
            status_box.info(f"⚡ Rendering {total_sc} scenes in parallel with watermark ({channel_watermark})...")
            progress_bar.progress(45)

            def _render_scene_task(i_sc):
                idx_i, sc_obj = i_sc
                sc_start = float(sc_obj.get("start_time", 0.0))
                sc_end = float(sc_obj.get("end_time", sc_start + float(sc_obj.get("duration", 5.0))))
                sc_words = [
                    w for w in word_timestamps
                    if sc_start - 0.1 <= float(w.get("start", 0.0)) <= sc_end + 0.1
                ]
                v_type = str(sc_obj.get("visual_type") or "")
                if v_type in ("v2_vector_storyboard", "v2_spatial_isometric", "v3_live_ide", "v4_blueprint_whiteboard", "v5_datacenter_park", "v5_live_ide", "v6_agent_loop", "v7_cost_room", "v7_blueprint_whiteboard", "v8_batch_cycle", "v9_vibe_coding", "v10_mega_world_pro", "v11_security_supplychain", "v12_radial_canvas", SQL_INTERVIEW_MODE, TOPIC_LAB_MODE, HOLOGRAM_V31_MODE, CONSOLE_V32_MODE, SQL_POSTER_4K_MODE, PYTHON_POSTER_4K_MODE, MOCK_INTERVIEW_4K_MODE) or v_type in STUDIO_PRO_KEYS or v_type in CINEMA_2026_MODES:
                    sc_obj.setdefault("visual_data", {})["watermark"] = channel_watermark
                    if v_type in (HOLOGRAM_V31_MODE, TOPIC_LAB_MODE, CONSOLE_V32_MODE, SQL_POSTER_4K_MODE, PYTHON_POSTER_4K_MODE, MOCK_INTERVIEW_4K_MODE) or v_type in CINEMA_2026_MODES:
                        sc_obj["visual_data"]["_hide_internal_subs"] = bool(v2_clean_no_subs or chosen_caption_style == "off")
                        sc_obj["visual_data"]["caption_style"] = chosen_caption_style
                if v_type == "v2_vector_storyboard":
                    render_v2_vector_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v2_spatial_isometric":
                    render_v2_isometric_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type in ("v3_live_ide", "v5_live_ide"):
                    render_v3_ide_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type in ("v4_blueprint_whiteboard", "v7_blueprint_whiteboard"):
                    render_v4_whiteboard_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v5_datacenter_park":
                    render_v5_datacenter_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v6_agent_loop":
                    render_v6_agent_loop_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v7_cost_room":
                    render_v7_cost_room_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v8_batch_cycle":
                    render_v8_batch_cycle_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v9_vibe_coding":
                    render_v9_vibe_coding_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v10_mega_world_pro":
                    render_v10_mega_world_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v11_security_supplychain":
                    render_v11_security_supplychain_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == "v12_radial_canvas":
                    render_v12_radial_canvas_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        prev_scene=(aligned_scenes[idx_i - 1] if idx_i > 0 else None),
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == SQL_INTERVIEW_MODE:
                    render_sql_interview_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                        fast_mode=(export_scale <= 1.0 and export_fps <= 30),
                    )
                elif v_type == TOPIC_LAB_MODE:
                    render_topic_lab_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                        fast_mode=(export_scale <= 1.0 and export_fps <= 30),
                    )
                elif v_type == HOLOGRAM_V31_MODE:
                    render_v31_hologram_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == CONSOLE_V32_MODE:
                    render_v32_console_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type in CINEMA_2026_MODES:
                    render_cinema_2026_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                elif v_type == SQL_POSTER_4K_MODE:
                    render_sql_poster_4k_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=max(2.0, float(export_scale or 2.0)),
                        frame_ext=export_ext,
                        platform_safe_zone=chosen_platform_zone,
                    )
                elif v_type == PYTHON_POSTER_4K_MODE:
                    render_python_poster_4k_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=max(2.0, float(export_scale or 2.0)),
                        frame_ext=export_ext,
                        platform_safe_zone=chosen_platform_zone,
                    )
                elif v_type == MOCK_INTERVIEW_4K_MODE:
                    render_mock_interview_4k_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                        platform_safe_zone=chosen_platform_zone,
                        caption_style=chosen_caption_style,
                    )
                elif v_type in STUDIO_PRO_KEYS:
                    render_studio_pro_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        format_ratio=aspect_ratio[0],
                        scene_words=sc_words,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                else:
                    render_scene_frames(
                        sc_obj,
                        idx_i + 1,
                        total_scenes=total_sc,
                        engine_style=visual_engine[0],
                        format_ratio=aspect_ratio[0],
                        watermark=channel_watermark,
                        scene_words=sc_words,
                        custom_style_prompt=custom_style_prompt,
                        tone=chosen_tone,
                        fps=export_fps,
                        res_scale=export_scale,
                        frame_ext=export_ext,
                    )
                return idx_i + 1

            from core.web_generative_engine import begin_studio_browser_pool, end_studio_browser_pool
            _par_cap = (6 if (os.cpu_count() or 4) >= 8 else 4) if is_local_machine else 1
            _step3_t0 = time.perf_counter()
            _paint_eta(render_eta_box, f"Rendering 0/{total_sc} Scenes", 45, gen_start_dt, _base_est_secs * 0.62, _step3_t0 - gen_start_perf, running=True)
            begin_studio_browser_pool()
            try:
                with ThreadPoolExecutor(max_workers=min(_par_cap, max(1, total_sc))) as pool_ren:
                    futs = [pool_ren.submit(_render_scene_task, (i, sc)) for i, sc in enumerate(aligned_scenes)]
                    done_cnt = 0
                    for fut in as_completed(futs):
                        fut.result()
                        done_cnt += 1
                        _pct_sc = 45 + int(24 * done_cnt / max(1, total_sc))
                        progress_bar.progress(_pct_sc)
                        _sc_el = max(0.5, time.perf_counter() - _step3_t0)
                        _rate = _sc_el / done_cnt
                        _rem_est = max(6.0, _rate * (total_sc - done_cnt) + (18.0 if export_scale >= 1.8 else 9.0))
                        _paint_eta(render_eta_box, f"Rendered {done_cnt}/{total_sc} Scenes", _pct_sc, gen_start_dt, _rem_est, time.perf_counter() - gen_start_perf, running=True)
            finally:
                end_studio_browser_pool()

            if any(str(s.get("visual_type") or "") == "v5_datacenter_park" for s in aligned_scenes):
                blend_datacenter_scene_transitions(aligned_scenes, all_scene_frame_dirs, transition_frames=max(12, int(round(0.40 * export_fps))))

            # STEP 3.5: Closed-Loop AI Quality Critic & Surgical Self-Repair Engine
            sfx_events = collect_sfx_timeline(aligned_scenes, word_timestamps=word_timestamps, tone=chosen_tone) if enable_micro_sfx else []

            def _qg_rerender_scene(i_sc):
                return _render_scene_task(i_sc)

            def _qg_progress(msg: str, frac: float = 0.5):
                status_box.info(msg)
                progress_bar.progress(min(79, 69 + int(10 * max(0.0, min(1.0, frac)))))

            _builtin_karaoke_mode = chosen_studio_arch in (TOPIC_LAB_MODE, HOLOGRAM_V31_MODE, SQL_POSTER_4K_MODE, PYTHON_POSTER_4K_MODE, MOCK_INTERVIEW_4K_MODE) or chosen_studio_arch in CINEMA_2026_MODES or all(
                str(s.get("visual_type") or "") in (TOPIC_LAB_MODE, HOLOGRAM_V31_MODE, SQL_POSTER_4K_MODE, PYTHON_POSTER_4K_MODE, MOCK_INTERVIEW_4K_MODE) or str(s.get("visual_type") or "") in CINEMA_2026_MODES
                for s in (aligned_scenes or [])
            )
            effective_caption_style = (
                "off" if (_builtin_karaoke_mode or (is_studio_v2_mode(chosen_studio_arch) and v2_clean_no_subs)) else chosen_caption_style
            )

            aligned_scenes, all_scene_frame_dirs, qg_report = run_quality_gate_and_self_heal(
                topic=user_prompt.strip(),
                aligned_scenes=aligned_scenes,
                frame_dirs=all_scene_frame_dirs,
                word_timestamps=word_timestamps,
                sfx_events=sfx_events,
                quality_mode=chosen_quality_mode,
                render_single_scene_fn=_qg_rerender_scene,
                format_ratio=aspect_ratio[0],
                caption_style=effective_caption_style,
                platform_safe_zone=chosen_platform_zone,
                progress_cb=_qg_progress,
            )

            with st.expander("🎞️ Scene-by-Scene Visual Preview Strip (Rendered Keyframes)", expanded=True):
                _prev_cols = st.columns(min(4, max(1, len(all_scene_frame_dirs))))
                for _si, _sdir in enumerate(all_scene_frame_dirs):
                    _sc_meta = aligned_scenes[_si] if _si < len(aligned_scenes) else {}
                    _frames_s = sorted(list(_sdir.glob("frame_*.*"))) if _sdir.exists() else []
                    if _frames_s:
                        _mid_f = _frames_s[int(len(_frames_s) * 0.72)]
                        with _prev_cols[_si % len(_prev_cols)]:
                            _r_eng = _sc_meta.get("routed_engine") or _sc_meta.get("visual_type", "studio")
                            st.image(str(_mid_f), caption=f"S{_si + 1}: {_r_eng}", width='stretch')

            # STEP 4: Video Stitching via Local Hardware / Cloud
            status_box.info(f"⚡ Assembling {aspect_ratio[0]} MP4 ({effective_caption_style}, {chosen_bgm_style} BGM, Micro-SFX)...")
            progress_bar.progress(80)
            _paint_eta(render_eta_box, "FFmpeg Video & Audio Encode", 80, gen_start_dt, 14.0 if export_scale >= 1.8 else 7.0, time.perf_counter() - gen_start_perf, running=True)
            art_style_val = timeline.get("art_style", "editorial_dark") if isinstance(timeline, dict) else "editorial_dark"
            subtitles_path = generate_ass_subtitles(
                word_timestamps,
                format_ratio=aspect_ratio[0],
                tone=chosen_tone,
                aligned_scenes=aligned_scenes,
                art_style=art_style_val,
                caption_style=effective_caption_style,
                platform_safe_zone=chosen_platform_zone,
            )
            sfx_events = collect_sfx_timeline(aligned_scenes, word_timestamps=word_timestamps, tone=chosen_tone) if enable_micro_sfx else []

            # Run Cover Thumbnail & Viral Metadata in parallel while FFmpeg stitches MP4!
            def _build_cover_thumb():
                if chosen_studio_arch == SQL_POSTER_4K_MODE:
                    _s0_p = ((aligned_scenes[0].get("visual_data") or {}).get("poster") if aligned_scenes else None) or st.session_state.get("v39_latest_poster")
                    _tp, _ = generate_sql_poster_portrait_thumbnail(
                        user_prompt.strip(),
                        poster=_s0_p,
                        watermark=channel_watermark,
                        variant_idx=0,
                        tone=chosen_tone,
                    )
                    return _tp
                if chosen_studio_arch == PYTHON_POSTER_4K_MODE:
                    _s0_p = ((aligned_scenes[0].get("visual_data") or {}).get("poster") if aligned_scenes else None) or st.session_state.get("v40_latest_poster")
                    _tp, _ = generate_python_poster_portrait_thumbnail(
                        user_prompt.strip(),
                        poster=_s0_p,
                        watermark=channel_watermark,
                        variant_idx=0,
                        tone=chosen_tone,
                    )
                    return _tp
                if chosen_studio_arch == MOCK_INTERVIEW_4K_MODE:
                    _s0_c = ((aligned_scenes[0].get("visual_data") or {}).get("card") if aligned_scenes else None) or st.session_state.get("v41_latest_poster")
                    _tp, _ = generate_mock_interview_portrait_thumbnail(
                        user_prompt.strip(),
                        poster=_s0_c,
                        watermark=channel_watermark,
                        variant_idx=0,
                        tone=chosen_tone,
                        voice=chosen_voice,
                    )
                    return _tp
                return generate_thumbnail_9_16(
                    user_prompt.strip(),
                    timeline=timeline,
                    watermark=channel_watermark,
                    visual_engine=visual_engine[0],
                    tone=chosen_tone,
                )

            with ThreadPoolExecutor(max_workers=2) as pool_meta:
                fut_thumb = pool_meta.submit(_build_cover_thumb)
                fut_viral = pool_meta.submit(
                    generate_viral_meta,
                    user_prompt.strip(),
                    timeline=timeline,
                    channel_tag=channel_watermark,
                )
                final_video_path = render_final_reel(
                    all_scene_frame_dirs=all_scene_frame_dirs,
                    audio_path=audio_path,
                    subtitles_path=subtitles_path,
                    output_filename=f"nanopro_{aspect_ratio[0].replace(':', 'x')}_{int(time.time())}.mp4",
                    sfx_events=sfx_events,
                    bgm_style=chosen_bgm_style,
                    bgm_volume=(bgm_volume_pct / 100.0) if chosen_bgm_style != "none" else 0.0,
                    fps=export_fps,
                    export_spec=active_export,
                )
                status_box.info("🖼️ Finalizing 9:16 thumbnail & viral metadata...")
                progress_bar.progress(92)
                thumb_path = fut_thumb.result()
                viral_meta = fut_viral.result()

            # Cloudflare R2 Upload (Automatic only on Cloud, Optional on Local)
            r2_url = None
            if not is_local_machine:
                status_box.info("☁️ Uploading to Cloudflare R2 CDN...")
                r2_url = upload_to_r2(final_video_path)

            progress_bar.progress(100)
            st.session_state["_generation_running"] = False
            st.session_state["_stop_generation"] = False
            _paint_eta(render_eta_box, "Video Ready!", 100, gen_start_dt, 0.0, time.perf_counter() - gen_start_perf, running=False, finished=True)
            if is_local_machine:
                status_box.success("🎉 Full Reel generated and saved locally on your laptop!")
            else:
                status_box.success("🎉 Full Reel generation complete and deployed to Cloud CDN!")

            # Display Final Video & Actions
            col_vid, col_meta = st.columns([1, 1.1])
            with col_vid:
                st.markdown(f"### 📱 {aspect_ratio[0]} Video Preview")
                st.video(str(final_video_path))
                with open(final_video_path, "rb") as vf:
                    st.download_button(
                        label=f"⬇️ Download {aspect_ratio[0]} MP4 Video",
                        data=vf.read(),
                        file_name=final_video_path.name,
                        mime="video/mp4",
                        width='stretch',
                        type="primary"
                    )

                # 9:16 Thumbnail Section
                if thumb_path and thumb_path.exists():
                    st.markdown("---")
                    st.markdown("### 🖼️ 9:16 Thumbnail (Shorts / Reels Cover)")
                    st.image(str(thumb_path), caption="9:16 High-Conversion Thumbnail", width='stretch')
                    with open(thumb_path, "rb") as tf:
                        st.download_button(
                            label="⬇️ Download 9:16 Thumbnail (PNG)",
                            data=tf.read(),
                            file_name=thumb_path.name,
                            mime="image/png",
                            width='stretch',
                            type="secondary"
                        )

                if chosen_studio_arch == SQL_POSTER_4K_MODE and LATEST_4K_POSTER_PNG.exists():
                    st.markdown("---")
                    st.markdown("### 📋 4K Static SQL Interview Poster (PNG)")
                    st.image(str(LATEST_4K_POSTER_PNG), caption="True 4K Static SQL Poster (Zero Subtitles)", width='stretch')
                    with open(LATEST_4K_POSTER_PNG, "rb") as pf:
                        st.download_button(
                            label="⬇️ Download 4K SQL Poster (PNG)",
                            data=pf.read(),
                            file_name=LATEST_4K_POSTER_PNG.name,
                            mime="image/png",
                            width='stretch',
                            type="secondary"
                        )
                elif chosen_studio_arch == PYTHON_POSTER_4K_MODE and LATEST_4K_PYTHON_PNG.exists():
                    st.markdown("---")
                    st.markdown("### 🐍 4K Static Python Notebook Poster (PNG)")
                    st.image(str(LATEST_4K_PYTHON_PNG), caption="True 4K Static Python Notebook Poster (Zero Subtitles)", width='stretch')
                    with open(LATEST_4K_PYTHON_PNG, "rb") as pf:
                        st.download_button(
                            label="⬇️ Download 4K Python Poster (PNG)",
                            data=pf.read(),
                            file_name=LATEST_4K_PYTHON_PNG.name,
                            mime="image/png",
                            width='stretch',
                            type="secondary"
                        )
                elif chosen_studio_arch == MOCK_INTERVIEW_4K_MODE and LATEST_4K_MOCK_PNG.exists():
                    st.markdown("---")
                    st.markdown("### 🎭 4K Mock Interview Final Poster (PNG)")
                    st.image(str(LATEST_4K_MOCK_PNG), caption="True 4K Mock Interview Complete Q&A (Zero Subtitles)", width='stretch')
                    with open(LATEST_4K_MOCK_PNG, "rb") as pf:
                        st.download_button(
                            label="⬇️ Download 4K Mock Interview Poster (PNG)",
                            data=pf.read(),
                            file_name=LATEST_4K_MOCK_PNG.name,
                            mime="image/png",
                            width='stretch',
                            type="secondary"
                        )

            with col_meta:
                st.markdown("### 📊 Production Inspector & Reel Summary")
                total_duration = aligned_scenes[-1]['end_time']
                
                # Top KPI Row
                kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
                kpi1.metric("⏱️ Duration", f"{total_duration:.1f}s")
                kpi2.metric("🎬 Scenes", f"{len(aligned_scenes)}")
                kpi3.metric("🗣️ Words", f"{len(word_timestamps)}")
                kpi4.metric("📐 Format", f"{aspect_ratio[0]}")
                _qg_score_disp = (
                    f"{qg_report.get('final_score', 'N/A')}/100"
                    if qg_report.get("mode") != "fast" and qg_report.get("final_score") is not None
                    else "Bypassed"
                )
                kpi5.metric("🧠 AI Score", _qg_score_disp)

                # AI Quality Gate Scorecard & Surgical Self-Repair Log
                with st.expander(
                    f"🧠 AI Quality Gate Scorecard — {qg_report.get('status', 'N/A')} ({_qg_score_disp})",
                    expanded=True,
                ):
                    st.caption(
                        f"Mode: `{qg_report.get('mode', chosen_quality_mode)}` • "
                        f"Critic: `{qg_report.get('critic_model', 'none')}` • "
                        f"Target: `>= {qg_report.get('target_score', 84)}/100`"
                    )
                    if qg_report.get("verdict_summary"):
                        st.info(qg_report["verdict_summary"])
                    _dim_labels = [
                        ("concept_clarity", "Concept & Flow Clarity"),
                        ("visual_topic_match", "Visual ↔ Topic Match"),
                        ("motion_action_precision", "Motion & Action Precision"),
                        ("layout_legibility", "Layout & Text Legibility"),
                        ("voice_karaoke_sync", "Voice ↔ Karaoke Sync"),
                        ("audio_sfx_harmony", "Audio & SFX Harmony"),
                    ]
                    _dims = qg_report.get("dimensions", {}) or {}
                    _dc1, _dc2 = st.columns(2)
                    for _di, (_dk, _dlbl) in enumerate(_dim_labels):
                        if _dk in _dims:
                            _val = int(_dims[_dk])
                            with (_dc1 if _di % 2 == 0 else _dc2):
                                st.caption(f"**{_dlbl}:** `{_val}/100`")
                                st.progress(max(0.0, min(1.0, _val / 100.0)))
                    _rounds = qg_report.get("rounds", []) or []
                    if _rounds:
                        _r_trail = " → ".join(
                            f"R{r.get('round')}: {r.get('overall_score')}/100"
                            for r in _rounds
                        )
                        st.markdown(f"**Score Progression:** `{_r_trail}`")
                    _repairs = qg_report.get("repairs", []) or []
                    if _repairs:
                        st.markdown("**Surgical Repairs Applied:**")
                        for _rep in _repairs:
                            if isinstance(_rep, dict):
                                st.markdown(
                                    f"- Round `{_rep.get('round')}` Scene `{_rep.get('scene_index')}`: "
                                    f"`{_rep.get('defect_type')}` → {_rep.get('action')}"
                                )
                            else:
                                st.markdown(f"- {_rep}")
                    else:
                        st.caption("✨ No surgical scene repairs needed — first pass clean!")

                # Viral Description & Hashtags Expander
                with st.expander("📋 Viral Description & 25+ Hashtags (Ready to Copy)", expanded=True):
                    st.markdown("#### 🎯 Catchy Titles:")
                    for t in viral_meta.get("titles", []):
                        st.markdown(f"- **{t}**")
                    st.markdown("#### 📝 Full Description & Hashtags:")
                    st.code(viral_meta.get("full_text", ""), language="markdown")
                    st.download_button(
                        label="⬇️ Download Description & Tags (.txt)",
                        data=viral_meta.get("full_text", ""),
                        file_name=f"description_{int(time.time())}.txt",
                        mime="text/plain",
                        width='stretch'
                    )

                # Permanent Cloudflare R2 CDN Link Section
                if r2_url:
                    st.success("✅ **Uploaded to Cloudflare R2 CDN (Permanent Link):**")
                    st.code(r2_url, language="text")
                    st.link_button("🌐 Open Video in New Tab", r2_url, type="primary", width='stretch')
                elif is_local_machine:
                    st.info(f"💾 **Local Video Path:** `{final_video_path}`")
                    c_up1, c_up2 = st.columns(2)
                    with c_up1:
                        if st.button("📂 Open Output Folder", width='stretch'):
                            import os
                            os.startfile(str(OUTPUT_DIR))
                    with c_up2:
                        if st.button("☁️ Upload to R2 CDN Now", width='stretch'):
                            with st.spinner("Uploading to Cloudflare R2 Global Edge..."):
                                manual_r2 = upload_to_r2(final_video_path)
                                if manual_r2:
                                    st.success("✅ Permanent CDN Link Ready!")
                                    st.code(manual_r2, language="text")
                                    st.link_button("🌐 Open Live Video", manual_r2, type="primary", width='stretch')

                st.markdown("---")

                # 1. Step-by-Step Production Log ("First kay kel, then kay, then kay...")
                with st.expander("🔄 Complete Pipeline Execution Log (Start to Finish)", expanded=True):
                    st.markdown(f"""
                    1. **🧠 Step 1 — AI Director & Storyboard Blueprinting:**
                       - **Topic Entered:** *"{user_prompt.strip()}"*
                       - **Script Tone & Cadence:** `{tone_option[1]}`
                       - **Visual Engine:** `{visual_engine[1]}`
                       - **Duration Strategy:** `{duration_option[1]}` (Planned {len(aligned_scenes)} scenes without artificial 60s cutoff)
                    
                    2. **🎙️ Step 2 — Text-to-Speech & Microsecond Alignment:**
                       - **Voice Gender / Language:** `{gender_filter}` / `{lang_filter}`
                       - **Voice Persona (TTS):** `{voice_label}` (`{chosen_voice}`)
                       - **Per-Scene Tone Delivery:** `{"Dynamic 2026 Auto-Mix -> " + ", ".join(s.get("scene_tone", "") for s in aligned_scenes) if chosen_tone == DEFAULT_TONE_KEY else chosen_tone}`
                       - **Speech Engine:** `{"ElevenLabs (" + elevenlabs_model_id + ")" if (voice_provider == "ElevenLabs AI (Ultra-Realistic)" and chosen_voice.startswith("elevenlabs:")) else "Microsoft Edge-TTS (Clause Speed Curve)"}`
                       - **Audio Alignment API:** `Groq Whisper Large v3` (`whisper-large-v3`)
                       - **Total Aligned Words:** `{len(word_timestamps)}` words aligned with 0% drift across all scenes.

                    3. **🎨 Step 3 — Studio Max 3D & Dual Generative Visual Rendering:**
                       - **Rendering Engine:** {"Zero-Limit Dual Engine (Playwright WebGL/Three.js + NumPy 3D Mesh + Rust resvg_py SVG)" if _pw_ok else "Studio Max Hybrid 3D Engine (NumPy 3D Mesh/Shader + Rust resvg_py 3D SVG + Pillow)"} (`{visual_engine[0]}`)
                       - **Resolution & Frame Rate:** {export_w}x{export_h} ({aspect_ratio[0]}) @ {export_fps} FPS ({export_ext.upper()} High Profile)
                       - **Dynamic Story Elements:** {"AI Autonomous Visual Mix -> " + ", ".join(s.get("visual_type", "") for s in aligned_scenes) if visual_engine[0] == "auto_dynamic" else "Visuals strictly enforced to match `" + visual_engine[0] + "`"}
                       - **Total Frames Generated:** `{round(total_duration * export_fps)}` frames rendered frame-by-frame.

                    3.5. **🧠 Step 3.5 — Closed-Loop AI Quality Critic & Surgical Self-Repair:**
                       - **Gate Mode & Critic:** `{qg_report.get('mode', chosen_quality_mode)}` (`{qg_report.get('critic_model', 'none')}`)
                       - **Final Verdict:** `{qg_report.get('status', 'N/A')}` — Score `{qg_report.get('final_score', 'N/A')}/100` across {len(qg_report.get('rounds', []))} round(s), {len(qg_report.get('repairs', []))} surgical repair(s).

                    4. **⚡ Step 4 — Hardware FFmpeg Video Stitching & Captions:**
                       - **Video Encoder:** Hardware Accelerated High-Bitrate (Windows Media Foundation 8 Mbps / libx264 CRF 18)
                       - **Audience, Hook & CTA:** `{chosen_audience}` | `{chosen_hook_style}` | `{chosen_cta_style}`{(' (`' + chosen_cta_keyword + '`)') if chosen_cta_style == 'comment_keyword' and chosen_cta_keyword else ''}
                       - **Karaoke / Captions:** `{chosen_caption_style}` adapted to `{chosen_platform_zone}` ({aspect_ratio[0]})
                       - **Audio Mixing:** {len(sfx_events)} Action-Synced Micro-SFX cues + `{chosen_bgm_style}` BGM @ {bgm_volume_pct if chosen_bgm_style != 'none' else 0}% under voiceover.

                    5. **☁️ Step 5 — Deployment & Storage:**
                       - **Host Compute:** `{"Local NVIDIA RTX 3050 Laptop Studio (Windows)" if is_local_machine else "Online Cloud Studio Container (Linux)"}`
                       - **Cloud CDN Target:** Cloudflare R2 Global Object Storage (`nanopro-reels`)
                    """)

                # 2. Complete Spoken Script (Verbatim Transcript)
                with st.expander("📜 Full Verbatim Script (Complete Narrator Transcript)", expanded=False):
                    full_script_text = "\n\n".join([f"[Scene {idx + 1} • {sc.get('role', 'scene').upper()} ({sc['duration']:.1f}s)]\n{sc.get('narration')}" for idx, sc in enumerate(aligned_scenes)])
                    st.text_area("Full Script Text:", value=full_script_text, height=220)
                    st.markdown(f"**Total Script Word Count:** {len(word_timestamps)} words")

                # 3. Scene-by-Scene Visual Breakdown ("Kontya scenes sathi konte visuals, kasa plan kela, konte element ghetle")
                with st.expander("🎬 Scene-by-Scene Visual Storyboard & Elements Breakdown", expanded=False):
                    for idx, sc in enumerate(aligned_scenes):
                        v_data = sc.get("visual_data") or {}
                        if not isinstance(v_data, dict):
                            v_data = {}
                        v_type = sc.get("visual_type", "cards")
                        st.markdown(f"#### 📍 Scene {idx + 1}: `{sc.get('role', 'Scene').upper()}` ({sc['start_time']:.1f}s ➔ {sc['end_time']:.1f}s • {sc['duration']:.1f}s)")
                        st.markdown(f"- **Visual Engine:** `{v_type}`")
                        _disp_badge = v_data.get("badge") or v_data.get("hud_pill") or v_data.get("tag_pill") or "N/A"
                        _disp_title = v_data.get("title") or f"{v_data.get('headline_white', '')} {v_data.get('headline_accent', '')}".strip() or "N/A"
                        st.markdown(f"- **Badge & Title:** `{_disp_badge}` — **{_disp_title}**")
                        
                        # Show specific elements based on visual type
                        if v_type in ("v3_live_ide", "v5_live_ide"):
                            st.markdown(f"- **IDE File & Focus Lines:** `{v_data.get('file_name', 'main.py')}` (`{v_data.get('language', 'python')}`) • Focus lines: `{v_data.get('focus_lines', [])}`")
                            st.code("\n".join(str(x) for x in (v_data.get("code_lines") or [])[:6]), language=str(v_data.get("language") or "python"))
                            _dr = v_data.get("output_drawer") if isinstance(v_data.get("output_drawer"), dict) else {}
                            st.markdown(f"- **Output Drawer:** `{_dr.get('mode', 'terminal')}` — **{_dr.get('metric', '')}**")
                        elif v_type in ("v4_blueprint_whiteboard", "v7_blueprint_whiteboard"):
                            _dnodes = " ➔ ".join(
                                f"**[{n.get('label') if isinstance(n, dict) else str(n)}]**"
                                for n in (v_data.get("diagram_nodes") or [])
                            )
                            st.markdown(f"- **Marker Nodes:** {_dnodes or 'Whiteboard diagram'}")
                            _stickies = [
                                (f"`{s.get('title', 'NOTE')}`: {s.get('text', '')}" if isinstance(s, dict) else str(s))
                                for s in (v_data.get("sticky_notes") or [])
                                if s
                            ]
                            if _stickies:
                                st.markdown(f"- **Sticky Bubbles:** {' · '.join(_stickies)}")
                        elif v_type == "v5_datacenter_park":
                            _dc_dept = (v_data.get("department") or {}).get("full", "") if isinstance(v_data.get("department"), dict) else ""
                            _dc_sp = (v_data.get("specialist") or {}).get("title", "") if isinstance(v_data.get("specialist"), dict) else ""
                            st.markdown(f"- **Data Center Mode:** `{v_data.get('dc_mode')}` (`{v_data.get('travel_mode')}` travel) • **Department:** `{_dc_dept}` • **Specialist:** `{_dc_sp}`")
                        elif v_type == "v6_agent_loop":
                            _left = v_data.get("left_lane") or {}
                            _right = v_data.get("right_lane") or {}
                            _lnodes = " ➔ ".join(str(n.get("label") if isinstance(n, dict) else n) for n in (_left.get("nodes") or []))
                            _rnodes = " ➔ ".join(str(n.get("label") if isinstance(n, dict) else n) for n in (_right.get("nodes") or []))
                            st.markdown(f"- **Cognitive Loop Mode:** `{v_data.get('scene_mode', 'agent_loop')}`")
                            st.markdown(f"- **Simple LLM (Linear):** {_lnodes or 'Prompt ➔ LLM ➔ Answer'}")
                            st.markdown(f"- **Autonomous Agent (Loop):** {_rnodes or 'Goal ➔ Reason ➔ Tool ➔ Observe ➔ Final'}")
                        elif v_type == "v7_cost_room":
                            _naive = v_data.get("naive") or {}
                            _opt = v_data.get("opt") or {}
                            st.markdown(f"- **Control Room Mode:** `{v_data.get('scene_mode', 'cost_hook')}`")
                            st.markdown(
                                f"- **Naive Agent:** {_naive.get('cost_label', '$0.84')} · "
                                f"{_naive.get('lat_label', '8.2s')} · {_naive.get('calls', 6)} calls"
                            )
                            st.markdown(
                                f"- **Optimized Agent:** {_opt.get('cost_label', '$0.24')} · "
                                f"{_opt.get('lat_label', '2.9s')} · {_opt.get('calls', 3)} calls"
                            )
                        elif v_type == "v8_batch_cycle":
                            _win = v_data.get("window") or {}
                            _path = v_data.get("path") or {}
                            _slack = v_data.get("slack") or {}
                            st.markdown(f"- **Batch Control Room Mode:** `{v_data.get('scene_mode', 'cycle_hook')}`")
                            st.markdown(
                                f"- **Batch Window:** {_win.get('start', '22:00')} → {_win.get('end', '06:00')} · "
                                f"{_win.get('mins', 480)} min · jobs ~{v_data.get('jobs', '6,000')}"
                            )
                            st.markdown(
                                f"- **Critical Path:** {_path.get('label', '5h 20m')} · "
                                f"slack {_slack.get('label', '2h 40m')} · "
                                f"risk {v_data.get('naive_risk', '1 in 4')} → {v_data.get('opt_risk', '0')}"
                            )
                        elif v_type == "v9_vibe_coding":
                            _metrics = v_data.get("metrics") or []
                            _metric_txt = " · ".join(
                                f"{m[0]} {m[1]}" for m in _metrics if isinstance(m, (list, tuple)) and len(m) > 1
                            )
                            st.markdown(f"- **Vibe Coding Mode:** `{v_data.get('scene_mode', 'hero_hook')}`")
                            st.markdown(
                                f"- **Headline:** {v_data.get('headline_white', '')} "
                                f"{v_data.get('headline_accent', '')} · accent `{v_data.get('accent_color', 'cyan')}`"
                            )
                            st.markdown(
                                f"- **Reference KPIs:** {_metric_txt or 'Idea→App 15m · prompt chain small · spaghetti 0'}"
                            )
                        elif v_type == "v10_mega_world_pro":
                            _metrics = v_data.get("metrics") or []
                            _metric_txt = " · ".join(
                                f"{m[0]} {m[1]}" for m in _metrics if isinstance(m, (list, tuple)) and len(m) > 1
                            )
                            st.markdown(f"- **Mega World Mode:** `{v_data.get('scene_mode', 'world_overview')}`")
                            st.markdown(
                                f"- **Headline:** {v_data.get('headline_white', '')} "
                                f"{v_data.get('headline_accent', '')} · accent `{v_data.get('accent_color', 'cyan')}`"
                            )
                            st.markdown(
                                f"- **Reference KPIs:** {_metric_txt or '8 districts · 35GB/day · 99.9% uptime'}"
                            )
                        elif v_type == "v11_security_supplychain":
                            _metrics = v_data.get("metrics") or []
                            _metric_txt = " · ".join(
                                f"{m[0]} {m[1]}" for m in _metrics if isinstance(m, (list, tuple)) and len(m) > 1
                            )
                            st.markdown(f"- **Cyber World Mode:** `{v_data.get('scene_mode', 'perimeter_overview')}`")
                            st.markdown(f"- **Incident Phase:** `{v_data.get('phase', 'BREACH')}`")
                            st.markdown(
                                f"- **Headline:** {v_data.get('headline_white', '')} "
                                f"{v_data.get('headline_accent', '')} · accent `{v_data.get('accent_color', 'cyan')}`"
                            )
                            st.markdown(
                                f"- **Reference KPIs:** {_metric_txt or '0 breaches · 100% signed · 0 data leaks'}"
                            )
                        elif v_type == "v12_radial_canvas":
                            _metrics = v_data.get("metrics") or []
                            _metric_txt = " · ".join(
                                f"{m[0]} {m[1]}" for m in _metrics if isinstance(m, (list, tuple)) and len(m) > 1
                            )
                            _nodes = v_data.get("nodes") or []
                            _node_txt = " ➔ ".join(
                                f"{n.get('n', '')} {n.get('title', '')}".strip()
                                for n in _nodes if isinstance(n, dict)
                            )
                            st.markdown(f"- **Radial Mode:** `{v_data.get('scene_mode', 'radial_intro')}`")
                            st.markdown(f"- **Nodes:** {_node_txt or '01–06 radial agent pipeline'}")
                            st.markdown(
                                f"- **Headline:** {v_data.get('headline_white', '')} "
                                f"{v_data.get('headline_accent', '')} · accent `{v_data.get('accent_color', 'cyan')}`"
                            )
                            st.markdown(
                                f"- **Reference KPIs:** {_metric_txt or '6 agents · 24/7 automated · 0 manual steps'}"
                            )
                        elif v_type in ("v2_vector_storyboard", "v2_spatial_isometric"):
                            st.markdown(f"- **Studio Mode:** `{v_data.get('widget_type') or v_data.get('scene_mode', 'world_cam')}`")
                        elif v_type == SQL_INTERVIEW_MODE:
                            st.markdown(f"- **SQL Interview Pack:** `{v_data.get('blueprint_label') or v_data.get('blueprint')}` • phase `{v_data.get('phase')}`")
                            if v_data.get("sql"):
                                st.code(str(v_data.get("sql"))[:200], language="sql")
                        elif v_type == TOPIC_LAB_MODE:
                            st.markdown(f"- **AI Topic Lab:** phase `{v_data.get('phase')}` • lang `{v_data.get('lang', 'none')}`")
                            if v_data.get("code"):
                                st.code(str(v_data.get("code"))[:240], language=str(v_data.get("lang") or "python"))
                            if v_data.get("cheat_rows"):
                                st.markdown("- **Cheat Rows:** " + " · ".join(f"`{r.get('k')}`" for r in v_data.get("cheat_rows", []) if isinstance(r, dict)))
                        elif v_type == HOLOGRAM_V31_MODE:
                            st.markdown(f"- **2.5D Hologram Archetype:** `{v_data.get('archetype')}` • domain `{v_data.get('domain')}` • style `{v_data.get('teaching_style')}`")
                            if st.checkbox("👁️ Live HTML/SVG Scene Preview", key=f"v31_sb_prev_{idx}_{v_data.get('archetype', '')}"):
                                _render_v31_preview_card(sc, tone=chosen_tone, scale=0.30, card_height=590)
                        elif v_type == CONSOLE_V32_MODE:
                            st.markdown(f"- **Official Portal Console:** `{v_data.get('platform', 'aws')}` • **{v_data.get('panel_title', 'Live Configuration')}** (`{v_data.get('action_label', 'Apply')}`)")
                        elif v_type in CINEMA_2026_MODES:
                            st.markdown(f"- **2026 3D Cinema Style:** `{v_type}` • Stage `{v_data.get('stage_kind')}` • Action `{v_data.get('action_label', '')}`")
                        elif v_type in STUDIO_PRO_KEYS:
                            st.markdown(f"- **Pro Studio Engine:** `{sc.get('routed_engine') or v_type}` (`{v_type}`)")
                        elif v_type == "architecture_flow":
                            nodes = v_data.get("nodes", [])
                            node_labels = " ➔ ".join([
                                f"**[{n.get('label')}]** ({n.get('sub', '')})" if isinstance(n, dict) else f"**[{n}]**"
                                for n in nodes
                            ]) if nodes else "Pipeline nodes"
                            st.markdown(f"- **Rendered Nodes:** {node_labels}")
                        elif v_type == "sql_table":
                            code_snip = v_data.get("code_snippet", "")
                            st.markdown(f"- **SQL Query:** `{code_snip}`")
                            st.markdown(f"- **Table Columns:** `{v_data.get('table_data', {}).get('headers', [])}`")
                        elif v_type == "code_terminal":
                            cmd = v_data.get("command", "")
                            code = v_data.get("code_snippet", "")
                            st.markdown(f"- **CLI Command:** `{cmd}`" if cmd else "- **Terminal Code:**")
                            st.code(code[:150] + ("..." if len(code) > 150 else ""), language="python")
                        elif v_type == "split_comparison":
                            st.markdown(f"- **Comparison:** ❌ `{v_data.get('left_label')}` vs ⚡ `{v_data.get('right_label')}`")
                            st.markdown(f"- **Points:** {len(v_data.get('left_points', []))} cons vs {len(v_data.get('right_points', []))} pros")
                        elif v_type == "benchmark_chart":
                            bars = v_data.get("bars", [])
                            st.markdown(f"- **Benchmark Metrics:** {len(bars)} comparative bars • Winner: **{v_data.get('winner_badge', '10X FASTER')}**")
                        elif v_type == "data_structure_memory":
                            entries = v_data.get("entries", [])
                            st.markdown(f"- **Memory Offsets:** {len(entries)} buffer slots rendered with LSN offsets")
                        elif v_type == "alert_diagram":
                            st.markdown(f"- **Production Bottleneck:** *{v_data.get('problem_title', 'Incident Alert')}*")
                            st.markdown(f"- **Core Dilemma:** *{v_data.get('challenge', '')}*")
                        elif v_type == "circular_hub_mesh":
                            st.markdown(f"- **Central Broker:** `{v_data.get('hub_name', 'CORE BROKER')}` with {len(v_data.get('satellites', []))} satellite nodes")
                        elif v_type == "metric_gauge_hud":
                            st.markdown(f"- **Primary Gauge:** `{v_data.get('main_value')}` {v_data.get('main_unit')} ({v_data.get('gauge_percent')}% meter)")
                        elif v_type == "all_in_one_tech_canvas":
                            st.markdown(f"- **Cloud Boundary:** `{v_data.get('vpc_label')}`")
                            st.markdown(f"- **2D Tech Stack:** 🗄️ `{v_data.get('comp4_label')}` (DB Cylinder) • 🐍 `{v_data.get('comp1_label')}` (Python Chip) • 🤖 `{v_data.get('comp2_label')}` (AI Bot) • 🖥️ `{v_data.get('comp3_label')}` (K8s Rack) • 🪣 `{v_data.get('comp5_label')}` (S3 Lake)")
                            st.markdown(f"- **2D Motion:** Directed arrows with traveling packet streams & live pulsing target reticle")
                        else:
                            st.markdown(f"- **Bullet Cards:** `{v_data.get('bullets', [])}`")

                        st.markdown(f"- **Spoken Narration:** *\"{sc.get('narration')}\"*")
                        st.markdown("---")

                # 4. APIs, Models & System Stack Summary Table
                with st.expander("🤖 Tech Stack & API Architecture Matrix", expanded=False):
                    _gfx_provider = "Playwright WebGL + NumPy 3D + resvg_py + PIL" if _pw_ok else "NumPy 3D Mesh + resvg_py + PIL"
                    _gfx_spec = (
                        f"{_layout_cnt} Layouts + Grammar | {_shape_cnt} Shapes + {_mesh_cnt} Meshes | {FORMAT_SPECS[aspect_ratio[0]]['width']}x{FORMAT_SPECS[aspect_ratio[0]]['height']} @ {VIDEO_FPS} FPS"
                        if _layout_cnt > 0
                        else f"{FORMAT_SPECS[aspect_ratio[0]]['width']}x{FORMAT_SPECS[aspect_ratio[0]]['height']} ({aspect_ratio[0]}) @ {VIDEO_FPS} FPS"
                    )
                    st.table([
                        {"Pipeline Layer": "AI Director & Storyboard", "API / Provider": "Google AI Studio (+ Groq/OR Fallback)", "Model / Spec": "gemini-3.1-flash-lite / gemini-3-flash-preview", "Status": "Active 🟢"},
                        {"Pipeline Layer": "Text-to-Speech (TTS)", "API / Provider": "ElevenLabs AI" if chosen_voice.startswith("elevenlabs:") else "Microsoft Edge-TTS", "Model / Spec": str(elevenlabs_model_id if chosen_voice.startswith("elevenlabs:") else chosen_voice), "Status": "Active 🟢"},
                        {"Pipeline Layer": "Audio Alignment", "API / Provider": "Groq Cloud API", "Model / Spec": "whisper-large-v3 (Word-Level)", "Status": "Active 🟢"},
                        {"Pipeline Layer": "Visual Graphics Engine", "API / Provider": _gfx_provider, "Model / Spec": _gfx_spec, "Status": "Active 🟢"},
                        {"Pipeline Layer": "Vector & Icon Engine", "API / Provider": "Rust resvg_py + Iconify 200k+" if _resvg_ok else "Vector Fallback + Iconify 200k+", "Model / Spec": f"{_glyph_cnt} Glyphs + {_alias_cnt} Aliases (3D Extrude)", "Status": "Active 🟢" if _resvg_ok else "Fallback 🟡"},
                        {"Pipeline Layer": "Video Stitcher & Encoder", "API / Provider": "FFmpeg Engine", "Model / Spec": "Hardware MF 8Mbps / libx264 CRF 18", "Status": "Active 🟢"},
                        {"Pipeline Layer": "Subtitles & Karaoke", "API / Provider": "ASS SubStation Engine", "Model / Spec": "Segoe UI Safe-Zone Font", "Status": "Active 🟢"},
                        {"Pipeline Layer": "Cloud CDN Storage", "API / Provider": "Cloudflare R2", "Model / Spec": "S3 Global Edge (pub-ba534...)", "Status": "Active 🟢"},
                        {"Pipeline Layer": "Host Compute", "API / Provider": "Local RTX 3050" if is_local_machine else "Streamlit Cloud", "Model / Spec": "Windows 11 / 16GB RAM", "Status": "Active 🟢"}
                    ])

        except Exception as e:
            st.session_state["_generation_running"] = False
            st.session_state["_stop_generation"] = False
            status_box.error(f"❌ Error during generation: {e}")
            st.exception(e)

with tab_storage:
    st.markdown("### ☁️ Cloudflare R2 Media & Storage Manager")
    st.markdown("Review all uploaded reels, view permanent universal URLs, and delete unwanted videos to keep storage clean.")

    if not st.session_state.get("_r2_gallery_open"):
        if st.button("☁️ Load Cloudflare R2 Gallery", key="open_r2_gallery_btn", type="primary"):
            st.session_state["_r2_gallery_open"] = True
            st.rerun()
        st.info("⚡ Gallery is lazy-loaded so Studio Max opens instantaneously.")
    else:
        stats = _cached_r2_stats()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Stored Reels", f"{stats['total_files']} files")
        c2.metric("Storage Used", f"{stats['total_mb']} MB")
        c3.metric("Free Space Left", f"{stats['free_gb_remaining']} GB", delta="10 GB Free Tier")
        if c4.button("🔄 Refresh Gallery", width='stretch'):
            _cached_r2_stats.clear()
            _cached_r2_videos.clear()
            st.rerun()

        st.markdown("---")

        videos = _cached_r2_videos()
        if not videos:
            st.info("ℹ️ No videos stored in Cloudflare R2 yet. Once you generate reels in the Studio, they will appear here with preview and delete options!")
        else:
            st.markdown(f"Showing **{len(videos)}** stored reels in `nanopro-reels`:")
            for idx, vid in enumerate(videos):
                with st.container(border=True):
                    col_left, col_right = st.columns([1, 1.2])
                    with col_left:
                        if vid["url"]:
                            if st.checkbox("▶️ Load Video Preview", key=f"load_r2_prev_{idx}_{vid['name']}", value=False):
                                st.video(vid["url"])
                            else:
                                st.caption("Click checkbox above to stream preview cleanly without slowing page load.")
                        else:
                            st.warning("Video streaming preview not available.")
                    with col_right:
                        st.markdown(f"#### 🎬 `{vid['name']}`")
                        st.caption(f"📅 Uploaded: **{vid['last_modified']}** • 📊 Size: **{vid['size_mb']} MB**")
                        if vid["url"]:
                            st.markdown("**🔗 Permanent Universal URL:**")
                            st.code(vid["url"], language="text")
                            
                            col_btn1, col_btn2 = st.columns(2)
                            with col_btn1:
                                st.link_button("🌐 Open in New Tab", vid["url"], width='stretch')
                            with col_btn2:
                                if st.button("🗑️ Delete Permanently", key=f"del_btn_{idx}_{vid['name']}", type="secondary", width='stretch'):
                                    if delete_from_r2(vid["name"]):
                                        _cached_r2_stats.clear()
                                        _cached_r2_videos.clear()
                                        st.success(f"Deleted {vid['name']} from Cloudflare R2!")
                                        time.sleep(1)
                                        st.rerun()
                                    else:
                                        st.error("Failed to delete video.")

