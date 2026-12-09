"""Dynamic AI-driven emotional mood & secret-whisper narration engine.

Maps an AI-tagged per-scene `mood` to Microsoft Edge-TTS prosody
(`rate` / `pitch` / `volume`) plus an FFmpeg gain / soft whisper shaping pass,
synthesizes each segment, and stitches them cleanly in order.

Design rules:
- No hardcoded narration phrases anywhere — the AI generates natural Hinglish
  lines dynamically; this module only controls *delivery*.
- `secret_whisper` NEVER appears when `allow_secret_whisper` is False.
- Every path has a safe fallback so a bad preset / bad JSON never crashes a reel.
"""

import asyncio
import json
import re
import subprocess
import uuid
from pathlib import Path
from typing import Any, Dict, List, Union

import edge_tts

try:
    from core.config import FFMPEG_EXE as _FFMPEG
except Exception:  # pragma: no cover - config import is optional here
    _FFMPEG = "ffmpeg"

DEFAULT_VOICE = "hi-IN-MadhurNeural"

# The six moods the AI may tag a scene with.
ALL_MOODS: List[str] = [
    "normal",
    "curiosity",
    "tension_stuck",
    "secret_whisper",
    "happy_relief",
    "fun_smile",
]

# Preset -> allowed moods. The first preset is the UI default.
PRESET_ALLOWED_MOODS: Dict[str, List[str]] = {
    "Full Emotional Story Arc (Curiosity + Tension + Whisper + Happy Relief)": [
        "curiosity",
        "tension_stuck",
        "secret_whisper",
        "happy_relief",
        "fun_smile",
        "normal",
    ],
    "Secret Whisper & Normal Mix (Insider Tip Mode)": [
        "normal",
        "secret_whisper",
    ],
    "Tension -> Relief & Happy Escape (Bug to Fix Story)": [
        "tension_stuck",
        "happy_relief",
        "normal",
    ],
    "Fun, Smile & Playful Tech Vibe": [
        "fun_smile",
        "curiosity",
        "normal",
    ],
    "Curiosity Hook + Calm Breakdown": [
        "curiosity",
        "normal",
    ],
    "Steady Natural Hinglish (No Mood Shifts)": [
        "normal",
    ],
}

# Ordered list of presets for the UI selectbox (first = default).
MOOD_ARC_OPTIONS: List[str] = list(PRESET_ALLOWED_MOODS.keys())
DEFAULT_MOOD_PRESET = MOOD_ARC_OPTIONS[0]

# mood -> Edge-TTS prosody (+ gentle natural shifts; avoid jarring pitch swings).
MOOD_PROSODY_MAP: Dict[str, Dict[str, Any]] = {
    "normal": {
        "rate": "+0%",
        "pitch": "+0Hz",
        "volume": "+0%",
        "gain": 1.0,
        "whisper_filter": False,
    },
    "curiosity": {
        "rate": "+2%",
        "pitch": "+4Hz",
        "volume": "+2%",
        "gain": 1.02,
        "whisper_filter": False,
    },
    "tension_stuck": {
        "rate": "-2%",
        "pitch": "-4Hz",
        "volume": "+0%",
        "gain": 1.0,
        "whisper_filter": False,
    },
    "secret_whisper": {
        "rate": "-4%",
        "pitch": "-4Hz",
        "volume": "-18%",
        "gain": 0.72,
        "whisper_filter": True,
    },
    "happy_relief": {
        "rate": "+3%",
        "pitch": "+5Hz",
        "volume": "+2%",
        "gain": 1.02,
        "whisper_filter": False,
    },
    "fun_smile": {
        "rate": "+3%",
        "pitch": "+5Hz",
        "volume": "+2%",
        "gain": 1.02,
        "whisper_filter": False,
    },
}


def get_allowed_moods(preset: str, allow_secret_whisper: bool = True) -> List[str]:
    """Allowed moods for a preset, with `secret_whisper` stripped when disabled."""
    moods = list(PRESET_ALLOWED_MOODS.get(preset, ["normal"]))
    if not allow_secret_whisper and "secret_whisper" in moods:
        moods = [m for m in moods if m != "secret_whisper"] or ["normal"]
    return moods


def resolve_mood(mood: str, preset: str = "", allow_secret_whisper: bool = True) -> str:
    """Coerce any raw mood value into a safe, allowed mood (never `secret_whisper` when disabled)."""
    raw = str(mood or "").strip().lower()
    if raw == "secret_whisper" and not allow_secret_whisper:
        return "normal"
    if raw in MOOD_PROSODY_MAP:
        if preset:
            allowed = get_allowed_moods(preset, allow_secret_whisper)
            if raw not in allowed:
                return allowed[0] if allowed else "normal"
        return raw
    if preset:
        allowed = get_allowed_moods(preset, allow_secret_whisper)
        return allowed[0] if allowed else "normal"
    return "normal"


def mood_prompt_directive(preset: str, allow_secret_whisper: bool = True) -> str:
    """LLM instruction that asks the model to auto-tag each scene with a `mood`.

    Contains NO hardcoded narration phrases — the model writes natural,
    topic-specific Hinglish lines; this only steers emotional delivery.
    """
    allowed = get_allowed_moods(preset, allow_secret_whisper)
    if "secret_whisper" in allowed:
        whisper_line = (
            "`secret_whisper` is ALLOWED for ONE short mid-video insider aside (never the hook or the final CTA)."
        )
    else:
        whisper_line = "`secret_whisper` is DISABLED for this run — NEVER output it."
    return (
        "DYNAMIC EMOTIONAL MOOD AUTO-TAGGING (NO HARDCODED PHRASES): "
        f"For EVERY scene add a `\"mood\"` field chosen strictly from this allowed list for preset \"{preset}\": {allowed}. "
        f"{whisper_line} "
        "Write natural, topic-specific Hinglish lines whose emotional beat genuinely matches the assigned mood — "
        "NEVER copy fixed template sentences. Follow a natural emotional story arc "
        "(curiosity hook -> tension -> optional insider whisper -> happy/relief payoff) driven purely by the topic content."
    )


# Role -> preferred default mood (used only when the AI did not tag a valid mood).
_ROLE_MOOD_MAP: Dict[str, str] = {
    "hook": "curiosity",
    "misconception": "tension_stuck",
    "scenario": "curiosity",
    "problem": "tension_stuck",
    "solution": "normal",
    "analogy": "normal",
    "proof": "normal",
    "edge_case": "tension_stuck",
    "tradeoff": "normal",
    "cta": "happy_relief",
}

# Fallback chains so a preferred mood gracefully degrades to an allowed one.
_MOOD_FALLBACK_CHAIN: Dict[str, List[str]] = {
    "curiosity": ["curiosity", "fun_smile", "normal", "happy_relief", "tension_stuck"],
    "tension_stuck": ["tension_stuck", "normal", "curiosity"],
    "secret_whisper": ["secret_whisper", "normal", "curiosity"],
    "happy_relief": ["happy_relief", "fun_smile", "normal", "curiosity"],
    "fun_smile": ["fun_smile", "happy_relief", "normal", "curiosity"],
    "normal": ["normal", "curiosity", "fun_smile"],
}


def _pick_allowed(preferred: str, allowed: List[str]) -> str:
    """First mood from the preferred chain that is allowed (safe fallback to any allowed mood)."""
    for cand in _MOOD_FALLBACK_CHAIN.get(preferred, [preferred, "normal"]):
        if cand in allowed:
            return cand
    return allowed[0] if allowed else "normal"


def _whisper_slot(total: int, allowed: List[str]) -> int:
    """Deterministic mid-video index for the single `secret_whisper` scene (-1 = none)."""
    if "secret_whisper" not in allowed or total < 3:
        return -1
    return max(1, min(total - 2, int(round(total * 0.6))))


def assign_mood_arc(
    timeline: Union[Dict[str, Any], List[Dict[str, Any]]],
    preset: str,
    allow_secret_whisper: bool = True,
) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
    """Ensure every scene carries a valid `mood`.

    - Preserves the AI's mood when it is valid & allowed.
    - Otherwise assigns a deterministic role/position based emotional arc.
    - Never emits `secret_whisper` when `allow_secret_whisper` is False.

    Accepts either a timeline dict (with `scenes`) or a bare scene list and
    returns the same object type it was given.
    """
    is_dict = isinstance(timeline, dict)
    scenes = timeline.get("scenes", []) if is_dict else timeline
    if not isinstance(scenes, list):
        return timeline

    allowed = get_allowed_moods(preset, allow_secret_whisper)
    total = len(scenes)
    whisper_idx = _whisper_slot(total, allowed)

    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        existing = str(sc.get("mood") or "").strip().lower()
        if existing in allowed:
            sc["mood"] = existing
            continue

        role = str(sc.get("role") or "").lower()
        if i == 0:
            mood = _pick_allowed("curiosity", allowed)
        elif i == total - 1:
            mood = _pick_allowed("happy_relief", allowed)
        elif i == whisper_idx:
            mood = "secret_whisper"
        elif role in ("problem", "edge_case", "misconception") and "tension_stuck" in allowed:
            mood = "tension_stuck"
        elif role == "hook" and "curiosity" in allowed:
            mood = "curiosity"
        elif role == "cta":
            mood = _pick_allowed("happy_relief", allowed)
        elif "fun_smile" in allowed and i % 3 == 1:
            mood = "fun_smile"
        else:
            mood = _pick_allowed(_ROLE_MOOD_MAP.get(role, "normal"), allowed)

        sc["mood"] = mood

    return timeline


def parse_script_json(raw_output: str, preset: str, allow_secret_whisper: bool = True) -> Dict[str, Any]:
    """Parse an AI script JSON (fenced ```json``` safe) into normalized segments.

    Each segment is normalized to `{id, role, mood, narration, visual_cue}`.
    Raises `ValueError` on malformed JSON so callers can fall back safely.
    """
    allowed = get_allowed_moods(preset, allow_secret_whisper)
    default_mood = allowed[0] if allowed else "normal"

    cleaned = str(raw_output or "").strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        cleaned = fenced.group(1).strip()

    try:
        data = json.loads(cleaned)
    except Exception as exc:  # noqa: BLE001 - normalize to a single clear error
        raise ValueError(f"Invalid script JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Script JSON root must be an object.")

    raw_segments = data.get("segments", [])
    if not isinstance(raw_segments, list):
        raw_segments = []

    normalized_segments: List[Dict[str, Any]] = []
    for idx, seg in enumerate(raw_segments, start=1):
        if not isinstance(seg, dict):
            continue
        narration = str(seg.get("narration", "")).strip()
        if not narration:
            continue
        mood = resolve_mood(str(seg.get("mood", default_mood)), preset, allow_secret_whisper)
        normalized_segments.append(
            {
                "id": int(seg.get("id", idx)),
                "role": str(seg.get("role", "body")).strip(),
                "mood": mood,
                "narration": narration,
                "visual_cue": str(seg.get("visual_cue", "")).strip(),
            }
        )

    return {
        "title": str(data.get("title", "Tech Reel")).strip(),
        "voice_persona": str(data.get("voice_persona", DEFAULT_VOICE)).strip() or DEFAULT_VOICE,
        "delivery_preset": preset,
        "segments": normalized_segments,
    }


def _apply_ffmpeg_gain_and_whisper(src_path: Path, dst_path: Path, gain: float, whisper_filter: bool) -> None:
    """Apply an optional soft whisper lowpass + gain volume shaping pass (no-op copies otherwise)."""
    filters: List[str] = []
    if whisper_filter:
        # Soft lowpass + gentle intimacy shaping for an "insider whisper" feel.
        filters.append("lowpass=f=3200")
    if abs(gain - 1.0) > 1e-3:
        filters.append(f"volume={gain}")

    if not filters:
        dst_path.write_bytes(src_path.read_bytes())
        return

    cmd = [str(_FFMPEG), "-y", "-i", str(src_path.resolve()), "-af", ",".join(filters), str(dst_path.resolve())]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


async def _synth_one_edge_tts(text: str, voice: str, cfg: Dict[str, Any], out_path: Path) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=str(cfg["rate"]),
        pitch=str(cfg["pitch"]),
        volume=str(cfg["volume"]),
    )
    await communicate.save(str(out_path))


def synthesize_mood_segment(
    text: str,
    out_path: Union[str, Path],
    voice: str = DEFAULT_VOICE,
    mood: str = "normal",
    preset: str = "",
    allow_secret_whisper: bool = True,
) -> bool:
    """Synthesize ONE segment's audio with mood-specific prosody + whisper/gain shaping.

    Returns True on success, False on any failure so callers can fall back to the
    standard voice path. Never raises for network/synthesis errors.
    """
    clean_text = str(text or "").strip()
    if not clean_text:
        return False
    try:
        from core.voice import _clean_tts_text, _trim_tts_edge_silence
        clean_text = _clean_tts_text(clean_text, preserve_pauses=False, voice=voice)
    except Exception:
        _trim_tts_edge_silence = None
    if not clean_text:
        return False

    eff_mood = resolve_mood(mood, preset, allow_secret_whisper)
    cfg = MOOD_PROSODY_MAP.get(eff_mood, MOOD_PROSODY_MAP["normal"])

    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw_path = dest.with_name(f"{dest.stem}.raw_{uuid.uuid4().hex[:6]}{dest.suffix or '.mp3'}")

    try:
        asyncio.run(_synth_one_edge_tts(clean_text, voice, cfg, raw_path))
        if not raw_path.exists() or raw_path.stat().st_size < 600:
            return False
        if _trim_tts_edge_silence is not None:
            _trim_tts_edge_silence(raw_path, keep_start_sec=0.04, keep_tail_sec=0.12)
        _apply_ffmpeg_gain_and_whisper(
            raw_path,
            dest,
            gain=float(cfg.get("gain", 1.0)),
            whisper_filter=bool(cfg.get("whisper_filter", False)),
        )
        return dest.exists() and dest.stat().st_size > 0
    except Exception as exc:  # noqa: BLE001 - degrade gracefully to the caller's standard path
        print(f"[MoodVoice] segment synth fallback ({eff_mood}): {exc}")
        return False
    finally:
        try:
            if raw_path.exists():
                raw_path.unlink()
        except Exception:
            pass


def synthesize_segments_and_stitch(
    segments: List[Dict[str, Any]],
    out_dir: Union[str, Path],
    final_audio_path: Union[str, Path],
    voice: str = DEFAULT_VOICE,
    preset: str = "",
    allow_secret_whisper: bool = True,
) -> List[Dict[str, Any]]:
    """Synthesize every segment with its mood prosody and stitch them in order.

    Returns a per-segment report: `[{id, mood, audio_path}, ...]`.
    """
    work_dir = Path(out_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    final_path = Path(final_audio_path)
    final_path.parent.mkdir(parents=True, exist_ok=True)

    processed_files: List[Path] = []
    results: List[Dict[str, Any]] = []

    for i, seg in enumerate(segments, start=1):
        mood = resolve_mood(str(seg.get("mood", "normal")), preset, allow_secret_whisper)
        cfg = MOOD_PROSODY_MAP.get(mood, MOOD_PROSODY_MAP["normal"])

        raw_mp3 = work_dir / f"seg_{i:02d}_{mood}_raw.mp3"
        shaped_mp3 = work_dir / f"seg_{i:02d}_{mood}.mp3"

        seg_txt = str(seg.get("narration", "")).strip()
        try:
            from core.voice import _clean_tts_text
            seg_txt = _clean_tts_text(seg_txt, preserve_pauses=False, voice=voice)
        except Exception:
            pass
        asyncio.run(_synth_one_edge_tts(seg_txt, voice, cfg, raw_mp3))
        _apply_ffmpeg_gain_and_whisper(
            raw_mp3,
            shaped_mp3,
            gain=float(cfg.get("gain", 1.0)),
            whisper_filter=bool(cfg.get("whisper_filter", False)),
        )
        try:
            raw_mp3.unlink()
        except Exception:
            pass

        processed_files.append(shaped_mp3)
        results.append({"id": seg.get("id", i), "mood": mood, "audio_path": str(shaped_mp3)})

    if not processed_files:
        raise ValueError("No segments to synthesize.")

    concat_list = work_dir / "concat_list.txt"
    concat_lines = [f"file '{p.resolve().as_posix()}'" for p in processed_files]
    concat_list.write_text("\n".join(concat_lines), encoding="utf-8")

    subprocess.run(
        [
            str(_FFMPEG),
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list.resolve()),
            "-c:a", "libmp3lame",
            "-q:a", "2",
            str(final_path.resolve()),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return results
