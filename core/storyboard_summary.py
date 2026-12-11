"""Reusable storyboard, pipeline execution log, and tech-stack inspection helpers for NanoPro Studios."""

from typing import Any, Dict, List


def format_scene_storyboard_md(idx: int, sc: Dict[str, Any]) -> str:
    """Returns a concise markdown summary of a scene's visual engine, elements, and narration."""
    v_data = sc.get("visual_data") if isinstance(sc.get("visual_data"), dict) else {}
    v_type = str(sc.get("visual_type") or "custom_scene")
    st_t = float(sc.get("start_time", 0.0))
    en_t = float(sc.get("end_time", st_t + float(sc.get("duration", 0.0))))
    dur_t = float(sc.get("duration", max(0.0, en_t - st_t)))
    badge = v_data.get("badge") or v_data.get("hud_pill") or v_data.get("tag_pill") or "N/A"
    title = (
        v_data.get("title")
        or f"{v_data.get('headline_white', '')} {v_data.get('headline_accent', '')}".strip()
        or "N/A"
    )
    lines = [
        f"#### 📍 Scene {idx + 1}: `{str(sc.get('role') or 'Scene').upper()}` ({st_t:.1f}s ➔ {en_t:.1f}s • {dur_t:.1f}s)",
        f"- **Visual Engine:** `{v_type}`",
        f"- **Badge & Title:** `{badge}` — **{title}**",
    ]
    if v_data.get("steps"):
        step_txt = " ➔ ".join(str(s.get("label") if isinstance(s, dict) else s) for s in v_data.get("steps", [])[:6])
        lines.append(f"- **Flow / Steps:** {step_txt}")
    if v_data.get("nodes"):
        node_txt = " ➔ ".join(str(n.get("label") if isinstance(n, dict) else n) for n in v_data.get("nodes", [])[:6])
        lines.append(f"- **Nodes / Packets:** {node_txt}")
    if v_data.get("code_lines") or v_data.get("code") or v_data.get("query"):
        code_src = "\n".join(str(x) for x in v_data.get("code_lines", [])[:6]) or str(v_data.get("code") or v_data.get("query") or "")
        if code_src.strip():
            lines.append(f"- **Code / Query Block:** `{code_src.strip()[:140]}`")
    if v_data.get("headers") and v_data.get("rows"):
        lines.append(f"- **Table Columns:** `{v_data.get('headers')}` ({len(v_data.get('rows', []))} rows)")
    if v_data.get("left_title") or v_data.get("right_title"):
        lines.append(f"- **Comparison:** `{v_data.get('left_title', 'Option A')}` vs `{v_data.get('right_title', 'Option B')}`")
    if v_data.get("problem_title") or v_data.get("alert_text"):
        lines.append(f"- **Alert / Condition:** *{v_data.get('problem_title') or v_data.get('alert_text')}*")
    if v_data.get("bullets"):
        lines.append(f"- **Highlights:** `{v_data.get('bullets')[:4]}`")
    lines.append(f"- **Spoken Narration:** *\"{sc.get('narration', '')}\"*")
    return "\n".join(lines)


def build_universal_tech_matrix(
    *,
    voice_provider: str,
    chosen_voice: str,
    elevenlabs_model_id: str,
    export_w: int,
    export_h: int,
    aspect_ratio: str,
    export_fps: int,
    is_local_machine: bool,
    pw_ok: bool,
) -> List[Dict[str, str]]:
    """Builds the Tech Stack & API Architecture Matrix rows for New NanoPro (:8502)."""
    tts_api = "ElevenLabs AI" if (voice_provider.startswith("ElevenLabs") and chosen_voice.startswith("elevenlabs:")) else "Microsoft Edge-TTS"
    tts_spec = elevenlabs_model_id if tts_api == "ElevenLabs AI" else chosen_voice
    gfx_api = "Cinematic StudioStage (Camera Zoom + Action FX + PIL/SVG + Playwright)" if pw_ok else "Cinematic StudioStage (PIL + resvg_py SVG)"
    return [
        {"Pipeline Layer": "AI Director & Smart Routing", "API / Provider": "Google AI Studio (+ Groq/OR Fallback)", "Model / Spec": "omni_smart_director (gemini-3 / 2.5)", "Status": "Active 🟢"},
        {"Pipeline Layer": "Text-to-Speech (TTS)", "API / Provider": tts_api, "Model / Spec": str(tts_spec), "Status": "Active 🟢"},
        {"Pipeline Layer": "Audio Alignment", "API / Provider": "Groq Cloud API", "Model / Spec": "whisper-large-v3 (Word-Level)", "Status": "Active 🟢"},
        {"Pipeline Layer": "Continuous Canvas & Zoom", "API / Provider": gfx_api, "Model / Spec": f"{export_w}x{export_h} ({aspect_ratio}) @ {export_fps} FPS", "Status": "Active 🟢"},
        {"Pipeline Layer": "Subtitles & Sync", "API / Provider": "ASS SubStation Engine", "Model / Spec": "clean_minimal (Exact Voice Sync)", "Status": "Active 🟢"},
        {"Pipeline Layer": "Audio Bed (Subtle Auto)", "API / Provider": "FFmpeg Sidechain Ducking", "Model / Spec": "lofi_cyber (9% Subtle) + Micro-SFX", "Status": "Active 🟢"},
        {"Pipeline Layer": "Video Stitcher & Encoder", "API / Provider": "FFmpeg Hardware Pipeline", "Model / Spec": "High Profile NVENC / libx264", "Status": "Active 🟢"},
        {"Pipeline Layer": "Host Compute", "API / Provider": "Local RTX Studio" if is_local_machine else "Cloud Container", "Model / Spec": "Dedicated Port :8502", "Status": "Active 🟢"},
    ]
