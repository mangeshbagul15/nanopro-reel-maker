import asyncio
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import requests
import edge_tts
from groq import Groq
from core.config import GROQ_API_KEY, ELEVENLABS_API_KEY, OUTPUT_DIR, FFMPEG_EXE
from core.mood_voice_engine import get_allowed_moods, synthesize_mood_segment
from core.tone_engine import (
    DEFAULT_CONCRETE_TONE,
    DEFAULT_TONE_KEY,
    DUAL_TONE_KEY,
    TONE_PROFILES,
    get_clause_prosody,
    get_tone_profile,
    is_dual_tone,
    resolve_effective_tone,
    split_text_to_dual_dialogue,
)

DEFAULT_VOICE = "en-US-ChristopherNeural"
DEFAULT_ELEVENLABS_MODEL = "eleven_flash_v2_5"

# ElevenLabs Supported Models
ELEVENLABS_MODELS = {
    "eleven_flash_v2_5": {
        "id": "eleven_flash_v2_5",
        "name": "⚡ Eleven Flash v2.5",
        "desc": "Our fastest and most emotive, human-like model (50% fewer credits - Saves Free Tier)",
        "cost_multiplier": 0.5
    },
    "eleven_multilingual_v2": {
        "id": "eleven_multilingual_v2",
        "name": "🎭 Eleven Multilingual v2",
        "desc": "Emotionally rich delivery for dramatic performances",
        "cost_multiplier": 1.0
    },
    "eleven_turbo_v2_5": {
        "id": "eleven_turbo_v2_5",
        "name": "🚀 Eleven Turbo v2.5",
        "desc": "Our best model for real-time and agents",
        "cost_multiplier": 0.5
    }
}

# Voice Cache Directory to prevent wasting the 10,000 monthly credits
VOICE_CACHE_DIR = OUTPUT_DIR / "voice_cache"
VOICE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
_EDGE_TTS_SEM = threading.Semaphore(2)


async def _edge_tts_save_with_retry(
    text: str,
    voice_id: str,
    out_path: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    min_bytes: int = 800,
) -> bool:
    """
    Resilient Edge-TTS synthesis under a process-wide semaphore (max 2 concurrent
    Microsoft websocket calls):
    - Attempts 1-2 use requested `(rate, pitch)` cadence.
    - Attempt 3 drops `pitch`/`rate` back to `+0% / +0Hz` (prevents `No audio was
      received` SSML rejections on Madhur/Prabhat/Andrew/Neerja voices).
    - Attempt 4 falls back to verified Indian neural backup voice if primary stalls.
    Always cleans up 0-byte/truncated output before retrying or returning False.
    """
    def _sync_save(t_str: str, v_str: str, r_str: str, p_str: str, dest: Path) -> bool:
        with _EDGE_TTS_SEM:
            time.sleep(random.uniform(0.05, 0.16))
            async def _go():
                comm = edge_tts.Communicate(t_str, v_str, rate=r_str, pitch=p_str)
                await comm.save(str(dest))
            asyncio.run(_go())
        if dest.exists() and dest.stat().st_size >= min_bytes:
            return True
        try:
            if dest.exists():
                dest.unlink()
        except Exception:
            pass
        return False

    clean_t = str(text or "").strip()
    if not clean_t:
        return False
    low_v = str(voice_id or "").lower()
    backup_v = "hi-IN-SwaraNeural" if any(k in low_v for k in ("swara", "neerja", "aarohi", "jenny", "ava", "emma", "vivienne")) else "hi-IN-MadhurNeural"

    plans = [
        (voice_id, rate, pitch),
        (voice_id, rate, "+0Hz"),
        (voice_id, "+0%", "+0Hz"),
        (backup_v, "+0%", "+0Hz"),
    ]
    for idx, (v_try, r_try, p_try) in enumerate(plans):
        try:
            ok = await asyncio.to_thread(_sync_save, clean_t, v_try, r_try, p_try, out_path)
            if ok:
                return True
        except Exception as e:
            print(f"[Voice] Edge-TTS attempt {idx + 1} ({v_try} {r_try}/{p_try}) warning: {e}")
            try:
                if out_path.exists():
                    out_path.unlink()
            except Exception:
                pass
        await asyncio.sleep(0.35 + 0.35 * idx)
    return False

# Comprehensive Voice Catalog (All ElevenLabs entries use verified Free-Tier Premade Multilingual IDs)
VOICE_CATALOG = {
    "elevenlabs": [
        # --- Marathi (Multilingual Free-Tier Verified) ---
        {"id": "elevenlabs:pNInz6obpgDQGcFmaJgB|mr", "name": "Adam (Marathi)", "gender": "male", "lang": "marathi", "accent": "Marathi / IN", "tag": "Marathi Tech Authority", "label": "🇮🇳 Adam — Marathi Tech Authority (Male)"},
        {"id": "elevenlabs:JBFqnCBsd6RMkjVDRZzb|mr", "name": "George (Marathi)", "gender": "male", "lang": "marathi", "accent": "Marathi / IN", "tag": "Warm Marathi Storyteller", "label": "🇮🇳 George — Marathi Storyteller (Male)"},
        {"id": "elevenlabs:TX3LPaxmHKxFdv7VOQHJ|mr", "name": "Liam (Marathi)", "gender": "male", "lang": "marathi", "accent": "Marathi / IN", "tag": "Marathi High-Energy Creator", "label": "🇮🇳 Liam — Marathi High-Energy Creator (Male)"},
        {"id": "elevenlabs:EXAVITQu4vr4xnSDxMaL|mr", "name": "Sarah (Marathi)", "gender": "female", "lang": "marathi", "accent": "Marathi / IN", "tag": "Marathi Confident Narrator", "label": "🇮🇳 Sarah — Marathi Confident Narrator (Female)"},
        {"id": "elevenlabs:Xb7hH8MSUJpSbSDYk0k2|mr", "name": "Alice (Marathi)", "gender": "female", "lang": "marathi", "accent": "Marathi / IN", "tag": "Marathi Clear Educator", "label": "🇮🇳 Alice — Marathi Clear Educator (Female)"},
        # --- Hindi / Hinglish (Multilingual Free-Tier Verified) ---
        {"id": "elevenlabs:pNInz6obpgDQGcFmaJgB|hi", "name": "Adam (Hindi)", "gender": "male", "lang": "hindi", "accent": "Hindi / IN", "tag": "Hindi / Hinglish Tech Authority", "label": "🇮🇳 Adam — Hindi / Hinglish Tech Authority (Male)"},
        {"id": "elevenlabs:IKne3meq5aSn9XLyUdCD|hi", "name": "Charlie (Hindi)", "gender": "male", "lang": "hindi", "accent": "Hindi / IN", "tag": "Hindi Energetic Creator", "label": "🇮🇳 Charlie — Hindi Energetic Creator (Male)"},
        {"id": "elevenlabs:nPczCjzI2devNBz1zQrb|hi", "name": "Brian (Hindi)", "gender": "male", "lang": "hindi", "accent": "Hindi / IN", "tag": "Hindi Deep & Reassuring", "label": "🇮🇳 Brian — Hindi Deep & Reassuring (Male)"},
        {"id": "elevenlabs:EXAVITQu4vr4xnSDxMaL|hi", "name": "Sarah (Hindi)", "gender": "female", "lang": "hindi", "accent": "Hindi / IN", "tag": "Hindi Confident Narrator", "label": "🇮🇳 Sarah — Hindi Confident Tech (Female)"},
        {"id": "elevenlabs:XrExE9yKIg1WjnnlVkGX|hi", "name": "Matilda (Hindi)", "gender": "female", "lang": "hindi", "accent": "Hindi / IN", "tag": "Hindi Knowledgeable Educator", "label": "🇮🇳 Matilda — Hindi Tech Educator (Female)"},
        {"id": "elevenlabs:cgSgspJ2msm6clMCkdW9|hi", "name": "Jessica (Hindi)", "gender": "female", "lang": "hindi", "accent": "Hindi / IN", "tag": "Hindi Bright & Expressive", "label": "🇮🇳 Jessica — Hindi Bright & Expressive (Female)"},
        # --- English Male (Premade) ---
        {"id": "elevenlabs:pNInz6obpgDQGcFmaJgB", "name": "Adam", "gender": "male", "lang": "english", "accent": "American", "tag": "Dominant, Firm Tech Authority", "label": "🇺🇸 Adam (Dominant Tech Authority - Male) [Recommended]"},
        {"id": "elevenlabs:JBFqnCBsd6RMkjVDRZzb", "name": "George", "gender": "male", "lang": "english", "accent": "British", "tag": "Warm, Captivating Storyteller", "label": "🇬🇧 George (Warm Storyteller - UK Male)"},
        {"id": "elevenlabs:IKne3meq5aSn9XLyUdCD", "name": "Charlie", "gender": "male", "lang": "english", "accent": "Australian", "tag": "Deep, Confident & Energetic", "label": "🇦🇺 Charlie (Deep & Energetic - AU Male)"},
        {"id": "elevenlabs:TX3LPaxmHKxFdv7VOQHJ", "name": "Liam", "gender": "male", "lang": "english", "accent": "American", "tag": "High-Energy Social Media Creator", "label": "🇺🇸 Liam (High-Energy Creator - US Male)"},
        {"id": "elevenlabs:nPczCjzI2devNBz1zQrb", "name": "Brian", "gender": "male", "lang": "english", "accent": "American", "tag": "Deep, Resonant & Reassuring", "label": "🇺🇸 Brian (Deep & Comforting - US Male)"},
        {"id": "elevenlabs:N2lVS1w4EtoT3dr4eOWO", "name": "Callum", "gender": "male", "lang": "english", "accent": "American", "tag": "Husky, Dramatic Narrative", "label": "🇺🇸 Callum (Husky Dramatic - US Male)"},
        {"id": "elevenlabs:CwhRBWXzGAHq8TQ4Fs17", "name": "Roger", "gender": "male", "lang": "english", "accent": "American", "tag": "Laid-Back, Casual, Resonant", "label": "🇺🇸 Roger (Laid-Back & Casual - US Male)"},
        {"id": "elevenlabs:onwK4e9ZLuTAKqWW03F9", "name": "Daniel", "gender": "male", "lang": "english", "accent": "British", "tag": "Steady Broadcaster", "label": "🇬🇧 Daniel (Steady Broadcaster - UK Male)"},
        {"id": "elevenlabs:cjVigY5qzO86Huf0OWal", "name": "Eric", "gender": "male", "lang": "english", "accent": "American", "tag": "Smooth, Trustworthy Engineer", "label": "🇺🇸 Eric (Smooth & Trustworthy - US Male)"},
        {"id": "elevenlabs:pqHfZKP75CvOlQylNhV4", "name": "Bill", "gender": "male", "lang": "english", "accent": "American", "tag": "Wise, Mature & Balanced", "label": "🇺🇸 Bill (Wise & Mature - US Male)"},
        {"id": "elevenlabs:iP95p4xoKVk53GoZ742B", "name": "Chris", "gender": "male", "lang": "english", "accent": "American", "tag": "Charming, Down-to-Earth", "label": "🇺🇸 Chris (Casual Engineer - US Male)"},
        {"id": "elevenlabs:bIHbv24MWmeRgasZH58o", "name": "Will", "gender": "male", "lang": "english", "accent": "American", "tag": "Relaxed Optimist", "label": "🇺🇸 Will (Relaxed Optimist - US Male)"},
        {"id": "elevenlabs:SOYHLrjzK2X1ezoPC6cr", "name": "Harry", "gender": "male", "lang": "english", "accent": "American", "tag": "Fierce, High-Intensity Dramatic", "label": "🇺🇸 Harry (High-Intensity Dramatic - US Male)"},
        # --- English Female (Premade) ---
        {"id": "elevenlabs:EXAVITQu4vr4xnSDxMaL", "name": "Sarah", "gender": "female", "lang": "english", "accent": "American", "tag": "Mature, Reassuring, Confident", "label": "🇺🇸 Sarah (Mature & Confident - US Female) [Recommended]"},
        {"id": "elevenlabs:FGY2WhTYpPnrIDTdsKH5", "name": "Laura", "gender": "female", "lang": "english", "accent": "American", "tag": "Enthusiast, Quirky Tech Attitude", "label": "🇺🇸 Laura (Quirky Attitude - US Female)"},
        {"id": "elevenlabs:cgSgspJ2msm6clMCkdW9", "name": "Jessica", "gender": "female", "lang": "english", "accent": "American", "tag": "Playful, Bright & Warm", "label": "🇺🇸 Jessica (Playful & Bright - US Female)"},
        {"id": "elevenlabs:Xb7hH8MSUJpSbSDYk0k2", "name": "Alice", "gender": "female", "lang": "english", "accent": "British", "tag": "Clear, Engaging Educator", "label": "🇬🇧 Alice (Clear Educator - UK Female)"},
        {"id": "elevenlabs:pFZP5JQG7iQjIQuC4Bku", "name": "Lily", "gender": "female", "lang": "english", "accent": "British", "tag": "Velvety, Emotionally Rich Actress", "label": "🇬🇧 Lily (Velvety Dramatic - UK Female)"},
        {"id": "elevenlabs:XrExE9yKIg1WjnnlVkGX", "name": "Matilda", "gender": "female", "lang": "english", "accent": "American", "tag": "Knowledgeable & Professional", "label": "🇺🇸 Matilda (Knowledgeable - US Female)"},
        {"id": "elevenlabs:hpp4J3VqNfWAUOO0d1Us", "name": "Bella", "gender": "female", "lang": "english", "accent": "American", "tag": "Bright, Professional & Warm", "label": "🇺🇸 Bella (Bright & Warm - US Female)"},
        # --- Neutral ---
        {"id": "elevenlabs:SAz9YHcvj6GT2YYXdXww", "name": "River", "gender": "neutral", "lang": "english", "accent": "American", "tag": "Relaxed, Neutral & Informative", "label": "🇺🇸 River (Relaxed & Neutral - US)"}
    ],
    "edge_tts": [
        # Dual Hinglish / Hindi / Multilingual Dialogue Pairs (Female+Male, Male+Female, Male+Male, Female+Female)
        {"id": "dual:hi-IN-SwaraNeural+hi-IN-MadhurNeural", "name": "Swara & Madhur (Female Q + Male A)", "gender": "dual", "lang": "hindi", "accent": "Indian", "tag": "Dual Hinglish Female+Male", "label": "🗣️🇮🇳 Dual Hinglish (👩 F + 👨 M): Swara + Madhur [Recommended Dual]"},
        {"id": "dual:hi-IN-MadhurNeural+hi-IN-SwaraNeural", "name": "Madhur & Swara (Male Q + Female A)", "gender": "dual", "lang": "hindi", "accent": "Indian", "tag": "Dual Hinglish Male+Female", "label": "🗣️🇮🇳 Dual Hinglish (👨 M + 👩 F): Madhur (Interviewer) + Swara (Candidate)"},
        {"id": "dual:hi-IN-MadhurNeural+en-IN-PrabhatNeural|hinglish", "name": "Madhur & Prabhat (Male + Male)", "gender": "dual", "lang": "hindi", "accent": "Indian", "tag": "Dual Hinglish Male+Male", "label": "🗣️🇮🇳 Dual Hinglish (👨 M + 👨 M): Madhur (Interviewer) + Prabhat (Candidate)"},
        {"id": "dual:hi-IN-MadhurNeural+en-US-AndrewMultilingualNeural|hi", "name": "Madhur & Andrew (Male + Male)", "gender": "dual", "lang": "hindi", "accent": "Multilingual", "tag": "Dual Hinglish Male+Male", "label": "🗣️🇮🇳 Dual Hinglish (👨 M + 👨 M): Madhur (Interviewer) + Andrew (Candidate)"},
        {"id": "dual:en-IN-PrabhatNeural|hinglish+en-IN-NeerjaExpressiveNeural|hinglish", "name": "Prabhat & Neerja (Male Q + Female A)", "gender": "dual", "lang": "hindi", "accent": "Indian", "tag": "Dual Indian Hinglish Male+Female", "label": "🗣️🇮🇳 Dual Indian Hinglish (👨 M + 👩 F): Prabhat + Neerja"},
        {"id": "dual:en-IN-NeerjaExpressiveNeural|hinglish+en-IN-PrabhatNeural|hinglish", "name": "Neerja & Prabhat (Female Q + Male A)", "gender": "dual", "lang": "hindi", "accent": "Indian", "tag": "Dual Indian Hinglish Female+Male", "label": "🗣️🇮🇳 Dual Indian Hinglish (👩 F + 👨 M): Neerja + Prabhat"},
        {"id": "dual:en-US-AndrewMultilingualNeural|hi+en-US-EmmaMultilingualNeural|hi", "name": "Andrew & Emma (Male Q + Female A)", "gender": "dual", "lang": "hindi", "accent": "Multilingual", "tag": "Dual Hindi/EN Male+Female", "label": "🗣️🎙️ Dual Hindi/EN (👨 M + 👩 F): Andrew + Emma"},
        {"id": "dual:en-US-AndrewMultilingualNeural|hi+en-US-BrianMultilingualNeural|hi", "name": "Andrew & Brian (Male + Male)", "gender": "dual", "lang": "hindi", "accent": "Multilingual", "tag": "Dual Hindi/EN Male+Male", "label": "🗣️🎙️ Dual Hindi/EN (👨 M + 👨 M): Andrew + Brian"},
        {"id": "dual:en-US-EmmaMultilingualNeural|hi+en-US-AndrewMultilingualNeural|hi", "name": "Emma & Andrew (Dual Multilingual)", "gender": "dual", "lang": "hindi", "accent": "Multilingual", "tag": "Dual Expressive Hindi/EN", "label": "🗣️🎙️ Dual Hindi/EN (👩 F + 👨 M): Emma + Andrew"},
        {"id": "dual:en-US-AvaMultilingualNeural|hi+en-US-BrianMultilingualNeural|hi", "name": "Ava & Brian (Dual Multilingual)", "gender": "dual", "lang": "hindi", "accent": "Multilingual", "tag": "Dual Caring Hindi/EN", "label": "🗣️🎙️ Dual Hindi/EN (👩 F + 👨 M): Ava + Brian"},
        {"id": "dual:hi-IN-SwaraNeural+en-IN-NeerjaExpressiveNeural|hinglish", "name": "Swara & Neerja (Female + Female)", "gender": "dual", "lang": "hindi", "accent": "Indian", "tag": "Dual Hinglish Female+Female", "label": "🗣️🇮🇳 Dual Hinglish (👩 F + 👩 F): Swara + Neerja"},
        {"id": "dual:mr-IN-AarohiNeural+mr-IN-ManoharNeural", "name": "Aarohi & Manohar (Dual Marathi)", "gender": "dual", "lang": "marathi", "accent": "Indian", "tag": "Dual Marathi Q&A Dialogue", "label": "🗣️🇮🇳 Dual Marathi (👩 F + 👨 M): Aarohi + Manohar"},
        {"id": "dual:mr-IN-ManoharNeural+mr-IN-AarohiNeural", "name": "Manohar & Aarohi (Male Q + Female A)", "gender": "dual", "lang": "marathi", "accent": "Indian", "tag": "Dual Marathi Male+Female", "label": "🗣️🇮🇳 Dual Marathi (👨 M + 👩 F): Manohar + Aarohi"},
        {"id": "dual:en-US-ChristopherNeural+en-US-JennyNeural", "name": "Christopher & Jenny (Male Q + Female A)", "gender": "dual", "lang": "english", "accent": "American", "tag": "Dual Tech English Male+Female", "label": "🗣️🇺🇸 Dual English (👨 M + 👩 F): Christopher + Jenny"},
        {"id": "dual:en-US-ChristopherNeural+en-US-GuyNeural", "name": "Christopher & Guy (Male + Male)", "gender": "dual", "lang": "english", "accent": "American", "tag": "Dual Tech English Male+Male", "label": "🗣️🇺🇸 Dual English (👨 M + 👨 M): Christopher + Guy"},
        {"id": "dual:en-US-JennyNeural+en-US-ChristopherNeural", "name": "Jenny & Christopher (Dual English)", "gender": "dual", "lang": "english", "accent": "American", "tag": "Dual Tech English Q&A", "label": "🗣️🇺🇸 Dual English (👩 F + 👨 M): Jenny + Christopher"},
        # Hindi & Hinglish Male (Verified Live Synthesis)
        {"id": "hi-IN-MadhurNeural", "name": "Madhur", "gender": "male", "lang": "hindi", "accent": "Indian", "tag": "Native Hindi / Hinglish Tech", "label": "🇮🇳 Madhur — Native Hindi / Hinglish Tech (Male)"},
        {"id": "en-US-AndrewMultilingualNeural|hi", "name": "Andrew Multilingual (Hindi/EN)", "gender": "male", "lang": "hindi", "accent": "Multilingual", "tag": "Warm Confident Hindi/Hinglish", "label": "🎙️ Andrew — Warm Mentor Multilingual Hindi/EN (Male)"},
        {"id": "en-US-BrianMultilingualNeural|hi", "name": "Brian Multilingual (Hindi/EN)", "gender": "male", "lang": "hindi", "accent": "Multilingual", "tag": "Friendly Storyteller Hindi/EN", "label": "🎙️ Brian — Friendly Storyteller Multilingual Hindi/EN (Male)"},
        {"id": "en-IN-PrabhatNeural|hinglish", "name": "Prabhat (Indian Hinglish)", "gender": "male", "lang": "hindi", "accent": "Indian", "tag": "Indian Accent Hinglish", "label": "🇮🇳 Prabhat — Indian Accent Hinglish (Male)"},
        {"id": "fr-FR-RemyMultilingualNeural|hi", "name": "Remy Multilingual (Hindi/EN)", "gender": "male", "lang": "hindi", "accent": "Multilingual", "tag": "Expressive Multilingual Hindi/EN", "label": "🎙️ Remy — Expressive Multilingual Hindi/EN (Male)"},
        # Hindi & Hinglish Female (Verified Live Synthesis)
        {"id": "hi-IN-SwaraNeural", "name": "Swara", "gender": "female", "lang": "hindi", "accent": "Indian", "tag": "Native Hindi / Hinglish", "label": "🇮🇳 Swara — Native Hindi / Hinglish Conversational (Female)"},
        {"id": "en-US-AvaMultilingualNeural|hi", "name": "Ava Multilingual (Hindi/EN)", "gender": "female", "lang": "hindi", "accent": "Multilingual", "tag": "Caring Expressive Hindi/EN", "label": "🎙️ Ava — Caring Expressive Multilingual Hindi/EN (Female)"},
        {"id": "en-US-EmmaMultilingualNeural|hi", "name": "Emma Multilingual (Hindi/EN)", "gender": "female", "lang": "hindi", "accent": "Multilingual", "tag": "Cheerful Conversational Hindi/EN", "label": "🎙️ Emma — Cheerful Clear Multilingual Hindi/EN (Female)"},
        {"id": "en-IN-NeerjaExpressiveNeural|hinglish", "name": "Neerja Expressive (Indian Hinglish)", "gender": "female", "lang": "hindi", "accent": "Indian", "tag": "Expressive Indian Hinglish", "label": "🇮🇳 Neerja Expressive — Expressive Indian Hinglish (Female)"},
        {"id": "en-IN-NeerjaNeural|hinglish", "name": "Neerja (Indian Hinglish)", "gender": "female", "lang": "hindi", "accent": "Indian", "tag": "Crisp Educator Hinglish", "label": "🇮🇳 Neerja — Crisp Educator Indian Hinglish (Female)"},
        {"id": "fr-FR-VivienneMultilingualNeural|hi", "name": "Vivienne Multilingual (Hindi/EN)", "gender": "female", "lang": "hindi", "accent": "Multilingual", "tag": "Bright Multilingual Hindi/EN", "label": "🎙️ Vivienne — Bright Multilingual Hindi/EN (Female)"},
        # Marathi Male & Female
        {"id": "mr-IN-ManoharNeural", "name": "Manohar", "gender": "male", "lang": "marathi", "accent": "Indian", "tag": "Marathi Tech Authority", "label": "🇮🇳 Manohar (Marathi Tech - Male)"},
        {"id": "mr-IN-AarohiNeural", "name": "Aarohi", "gender": "female", "lang": "marathi", "accent": "Indian", "tag": "Marathi Conversational", "label": "🇮🇳 Aarohi (Marathi - Female)"},
        # English Male & Female
        {"id": "en-IN-PrabhatNeural", "name": "Prabhat", "gender": "male", "lang": "english", "accent": "Indian", "tag": "Crisp Indian Tech English", "label": "🇮🇳 Prabhat (Indian Tech English - Male)"},
        {"id": "en-US-ChristopherNeural", "name": "Christopher", "gender": "male", "lang": "english", "accent": "American", "tag": "Calm Tech Authority", "label": "🇺🇸 Christopher (Calm Tech - US Male)"},
        {"id": "en-US-GuyNeural", "name": "Guy", "gender": "male", "lang": "english", "accent": "American", "tag": "Conversational American", "label": "🇺🇸 Guy (Conversational - US Male)"},
        {"id": "en-GB-RyanNeural", "name": "Ryan", "gender": "male", "lang": "english", "accent": "British", "tag": "Crisp British Tech", "label": "🇬🇧 Ryan (Crisp British - UK Male)"},
        {"id": "en-US-JennyNeural", "name": "Jenny", "gender": "female", "lang": "english", "accent": "American", "tag": "Engaging Female Tech", "label": "🇺🇸 Jenny (Engaging Female - US Female)"}
    ]
}

# Canonical 2026 Dynamic Voice Parameters & Edge-TTS Prosody (from core/tone_engine.py)
TONE_VOICE_SETTINGS: Dict[str, Dict[str, Any]] = {
    k: dict(v["elevenlabs"]) for k, v in TONE_PROFILES.items()
}

EDGE_TTS_PROSODY: Dict[str, Dict[str, str]] = {
    k: dict(v["edge_base"]) for k, v in TONE_PROFILES.items()
}

# Free Edge-TTS Creator Delivery Presets (fast, punchy conversational cadence + Studio Mic EQ)
CREATOR_DELIVERY_PRESETS: Dict[str, Dict[str, Any]] = {
    "punchy_creator": {
        "label": "🔥 Viral Reel / Punchy Creator [Recommended]",
        "rate_pct": 17,
        "pitch_hz": 3,
        "breath_sec": 0.05,
        "vocal_eq": True,
        "desc": "Fast, punchy Hinglish creator cadence (50ms crisp pauses + studio vocal EQ).",
    },
    "casual_story": {
        "label": "🗣️ Casual Hinglish Storytelling",
        "rate_pct": 12,
        "pitch_hz": 2,
        "breath_sec": 0.08,
        "vocal_eq": True,
        "desc": "Friendly conversational flow for tutorials & architecture walkthroughs.",
    },
    "rapid_hype": {
        "label": "⚡ Rapid Shorts Hype",
        "rate_pct": 22,
        "pitch_hz": 5,
        "breath_sec": 0.04,
        "vocal_eq": True,
        "desc": "Ultra-fast creator hook energy (+22% pace, +5Hz uplift).",
    },
    "calm_explainer": {
        "label": "🎯 Deep Technical Explainer",
        "rate_pct": 6,
        "pitch_hz": 0,
        "breath_sec": 0.12,
        "vocal_eq": True,
        "desc": "Steady explanatory cadence with warm broadcast voice clarity.",
    },
}

_STUDIO_VOCAL_EQ_CHAIN = (
    "highpass=f=85,"
    "equalizer=f=220:t=q:w=1.2:g=2.2,"
    "equalizer=f=3200:t=q:w=1.5:g=3.2,"
    "acompressor=threshold=-16dB:ratio=3.0:attack=10:release=80,"
    "alimiter=limit=0.92"
)

def get_elevenlabs_usage() -> Dict[str, Any]:
    """Fetches real-time character credit consumption and limits from ElevenLabs."""
    if not ELEVENLABS_API_KEY:
        return {
            "tier": "none",
            "character_count": 0,
            "character_limit": 10000,
            "remaining": 10000,
            "percent_used": 0.0
        }
    try:
        r = requests.get(
            "https://api.elevenlabs.io/v1/user",
            headers={"xi-api-key": ELEVENLABS_API_KEY},
            timeout=5
        )
        if r.status_code == 200:
            sub = r.json().get("subscription", {})
            used = sub.get("character_count", 0)
            limit = sub.get("character_limit", 10000)
            remaining = max(0, limit - used)
            pct = round((used / max(1, limit)) * 100, 1)
            return {
                "tier": sub.get("tier", "free"),
                "character_count": used,
                "character_limit": limit,
                "remaining": remaining,
                "percent_used": pct
            }
    except Exception as e:
        print(f"[Voice] ElevenLabs subscription fetch warning: {e}")
        
    return {
        "tier": "free",
        "character_count": 0,
        "character_limit": 10000,
        "remaining": 10000,
        "percent_used": 0.0
    }

def get_audio_duration(file_path: Path) -> float:
    """Extracts exact duration of an audio file using FFmpeg."""
    try:
        cmd = [str(FFMPEG_EXE), "-i", str(file_path.resolve())]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr)
        if match:
            h, m, s = match.groups()
            return int(h) * 3600 + int(m) * 60 + float(s)
    except Exception as e:
        print(f"[Voice] Error getting audio duration for {file_path}: {e}")
    return 0.0

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_ONES = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_ORDINAL_SPECIAL = {
    1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth",
    9: "ninth", 10: "tenth", 11: "eleventh", 12: "twelfth", 13: "thirteenth", 14: "fourteenth", 15: "fifteenth",
    16: "sixteenth", 17: "seventeenth", 18: "eighteenth", 19: "nineteenth", 20: "twentieth",
    30: "thirtieth", 40: "fortieth", 50: "fiftieth", 60: "sixtieth", 70: "seventieth", 80: "eightieth", 90: "ninetieth",
}

_MONTH_NAMES = {
    1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June",
    7: "July", 8: "August", 9: "September", 10: "October", 11: "November", 12: "December",
}
_MONTH_ABBR = {
    "jan": "January", "feb": "February", "mar": "March", "apr": "April",
    "jun": "June", "jul": "July", "aug": "August", "sep": "September", "sept": "September",
    "oct": "October", "nov": "November", "dec": "December",
}

_DEVANAGARI_WORD_MAP = [
    # Months (Hindi / Marathi)
    (r"(?<![\w\u0900-\u097F])(?:जनवरी|जानेवारी)(?![\w\u0900-\u097F])", "January"),
    (r"(?<![\w\u0900-\u097F])(?:फरवरी|फेब्रुवारी)(?![\w\u0900-\u097F])", "February"),
    (r"(?<![\w\u0900-\u097F])मार्च(?![\w\u0900-\u097F])", "March"),
    (r"(?<![\w\u0900-\u097F])(?:अप्रैल|एप्रिल)(?![\w\u0900-\u097F])", "April"),
    (r"(?<![\w\u0900-\u097F])(?:मई|मे)(?![\w\u0900-\u097F])", "May"),
    (r"(?<![\w\u0900-\u097F])जून(?![\w\u0900-\u097F])", "June"),
    (r"(?<![\w\u0900-\u097F])(?:जुलाई|जुलै)(?![\w\u0900-\u097F])", "July"),
    (r"(?<![\w\u0900-\u097F])(?:अगस्त|ऑगस्ट)(?![\w\u0900-\u097F])", "August"),
    (r"(?<![\w\u0900-\u097F])(?:सितंबर|सप्टेंबर)(?![\w\u0900-\u097F])", "September"),
    (r"(?<![\w\u0900-\u097F])(?:अक्टूबर|ऑक्टोबर)(?![\w\u0900-\u097F])", "October"),
    (r"(?<![\w\u0900-\u097F])(?:नवंबर|नोव्हेंबर)(?![\w\u0900-\u097F])", "November"),
    (r"(?<![\w\u0900-\u097F])(?:दिसंबर|डिसेंबर)(?![\w\u0900-\u097F])", "December"),
    # Units / metrics / common tech transliterations
    (r"(?<![\w\u0900-\u097F])(?:प्रतिशत|टक्के)(?![\w\u0900-\u097F])", "percent"),
    (r"(?<![\w\u0900-\u097F])(?:सेकंड|सेकंद)(?![\w\u0900-\u097F])", "seconds"),
    (r"(?<![\w\u0900-\u097F])(?:मिनट|मिनिटे|मिनिट)(?![\w\u0900-\u097F])", "minutes"),
    (r"(?<![\w\u0900-\u097F])(?:घंटे|घंटा|तास)(?![\w\u0900-\u097F])", "hours"),
    (r"(?<![\w\u0900-\u097F])(?:शून्य|झिरो|ज़ीरो|जीरो)(?![\w\u0900-\u097F])", "zero"),
    (r"(?<![\w\u0900-\u097F])(?:डेटाबेस|डाटाबेस)(?![\w\u0900-\u097F])", "database"),
    (r"(?<![\w\u0900-\u097F])(?:सर्व्हर|सर्वर)(?![\w\u0900-\u097F])", "server"),
    (r"(?<![\w\u0900-\u097F])(?:इंटरव्यू|इंटरव्ह्यू)(?![\w\u0900-\u097F])", "interview"),
    (r"(?<![\w\u0900-\u097F])डाउनटाइम(?![\w\u0900-\u097F])", "downtime"),
    (r"(?<![\w\u0900-\u097F])(?:लेटेंसी|लॅटन्सी)(?![\w\u0900-\u097F])", "latency"),
    (r"(?<![\w\u0900-\u097F])(?:करोड़|कोटी)(?![\w\u0900-\u097F])", "crore"),
    (r"(?<![\w\u0900-\u097F])लाख(?![\w\u0900-\u097F])", "lakh"),
    (r"(?<![\w\u0900-\u097F])(?:हज़ार|हजार)(?![\w\u0900-\u097F])", "thousand"),
    (r"(?<![\w\u0900-\u097F])(?:शंभर|सौ)(?![\w\u0900-\u097F])", "hundred"),
    (r"(?<![\w\u0900-\u097F])(?:नब्बे|नव्वद)(?![\w\u0900-\u097F])", "ninety"),
    (r"(?<![\w\u0900-\u097F])(?:पचास|पन्नास)(?![\w\u0900-\u097F])", "fifty"),
    (r"(?<![\w\u0900-\u097F])(?:बीस|वीस)(?![\w\u0900-\u097F])", "twenty"),
    (r"(?<![\w\u0900-\u097F])(?:दस|दहा)(?![\w\u0900-\u097F])", "ten"),
    (r"(?<![\w\u0900-\u097F])(?:नौ|नऊ)(?![\w\u0900-\u097F])", "nine"),
    (r"(?<![\w\u0900-\u097F])आठ(?![\w\u0900-\u097F])", "eight"),
    (r"(?<![\w\u0900-\u097F])सात(?![\w\u0900-\u097F])", "seven"),
    (r"(?<![\w\u0900-\u097F])(?:छह|सहा)(?![\w\u0900-\u097F])", "six"),
    (r"(?<![\w\u0900-\u097F])(?:पांच|पाँच|पाच)(?![\w\u0900-\u097F])", "five"),
    (r"(?<![\w\u0900-\u097F])चार(?![\w\u0900-\u097F])", "four"),
    (r"(?<![\w\u0900-\u097F])तीन(?![\w\u0900-\u097F])", "three"),
    (r"(?<![\w\u0900-\u097F])(?:दो|दोन)(?![\w\u0900-\u097F])", "two"),
    (r"(?<![\w\u0900-\u097F])एक\s+(?=(?:second|seconds|minute|minutes|hour|hours|percent|million|billion|thousand|hundred|day|days|week|weeks|month|months|year|years|server|query|request|thread|lock|node|database|cache|api|step|user|record|ms|kb|mb|gb|tb|x)\b)", "one "),
]


def _int_to_english(n: int) -> str:
    """Converts a non-negative integer into natural spoken English words."""
    if n < 0:
        return "minus " + _int_to_english(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    if n < 1000:
        rem = n % 100
        return _ONES[n // 100] + " hundred" + ("" if rem == 0 else " " + _int_to_english(rem))
    for scale, name in ((10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (1000, "thousand")):
        if n >= scale:
            rem = n % scale
            return _int_to_english(n // scale) + f" {name}" + ("" if rem == 0 else " " + _int_to_english(rem))
    return str(n)


def _year_to_english(year: int) -> str:
    """Converts a 4-digit calendar year (1900-2099) into natural spoken English."""
    if 2000 <= year <= 2009:
        return "two thousand" if year == 2000 else f"two thousand {_ONES[year - 2000]}"
    if 2010 <= year <= 2099:
        return f"twenty {_int_to_english(year - 2000)}"
    if 1900 <= year <= 1999:
        hi, lo = year // 100, year % 100
        if lo == 0:
            return f"{_int_to_english(hi)} hundred"
        return f"{_int_to_english(hi)} {('oh ' + _ONES[lo]) if lo < 10 else _int_to_english(lo)}"
    return _int_to_english(year)


def _ordinal_to_english(n: int) -> str:
    """Converts day/rank integer (e.g. 1 -> first, 25 -> twenty fifth) to English ordinal words."""
    if n in _ORDINAL_SPECIAL:
        return _ORDINAL_SPECIAL[n]
    if 20 < n < 100:
        tens, ones = (n // 10) * 10, n % 10
        if ones in _ORDINAL_SPECIAL:
            return f"{_TENS[tens // 10]} {_ORDINAL_SPECIAL[ones]}"
    base = _int_to_english(n)
    return base + "th"


def _num_str_to_english(num_str: str) -> str:
    """Converts an integer or decimal numeric string (commas allowed) into spoken English."""
    clean = num_str.replace(",", "").strip()
    if not clean:
        return num_str
    if "." in clean:
        parts = clean.split(".", 1)
        int_part = _int_to_english(int(parts[0])) if parts[0].isdigit() else parts[0]
        frac_part = " ".join(_ONES[int(d)] for d in parts[1] if d.isdigit())
        return f"{int_part} point {frac_part}".strip() if frac_part else int_part
    val = int(clean)
    if 1900 <= val <= 2099 and "," not in num_str and len(clean) == 4:
        return _year_to_english(val)
    return _int_to_english(val)


def _normalize_text_for_english_tts(text: str) -> str:
    """
    Ensures ALL voices (Hindi, Marathi, Hinglish, English, ElevenLabs, Edge-TTS) pronounce
    numbers, dates, times, percentages, units, and technical words in proper human English.
    """
    s = text.translate(_DEVANAGARI_DIGITS)

    # Normalize Devanagari months, units, number words, and common transliterated tech words
    for pat, repl in _DEVANAGARI_WORD_MAP:
        s = re.sub(pat, repl, s)

    # Expand abbreviated English months ONLY when paired with a numeric day/year (avoids Hinglish 'mar'/'jan')
    s = re.sub(
        r"\b(\d{1,2}(?:st|nd|rd|th)?\s+)(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\b",
        lambda m: f"{m.group(1)}{_MONTH_ABBR.get(m.group(2).lower(), m.group(2))}",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?(?=\s+\d{1,4}\b)",
        lambda m: _MONTH_ABBR.get(m.group(1).lower(), m.group(1)),
        s,
        flags=re.IGNORECASE,
    )

    # Brand handle & Kubernetes / encryption / protocols
    s = re.sub(r"@?Mangesh\s*Data\s*AI\b", "Mangesh Data A I", s, flags=re.IGNORECASE)
    s = re.sub(r"\bK8s\b", "Kubernetes", s, flags=re.IGNORECASE)
    s = re.sub(r"\bCI\s*/\s*CD\b", "C I C D", s, flags=re.IGNORECASE)
    s = re.sub(r"\bHTTP\s*/\s*(\d+(?:\.\d+)?)\b", r"HTTP \1", s, flags=re.IGNORECASE)
    s = re.sub(r"\bTLS\s+(\d+\.\d+)\b", lambda m: "TLS " + " point ".join(_int_to_english(int(p)) for p in m.group(1).split(".")), s, flags=re.IGNORECASE)
    s = re.sub(r"\bOAuth\s+(\d+\.\d+)\b", lambda m: "OAuth " + " point ".join(_int_to_english(int(p)) for p in m.group(1).split(".")), s, flags=re.IGNORECASE)
    s = re.sub(r"\bIPv([46])\b", r"I P V \1", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(AES|SHA)[-\s]?256\b", r"\1 two fifty six", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(AES|SHA)[-\s]?128\b", r"\1 one twenty eight", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(AES|SHA)[-\s]?512\b", r"\1 five twelve", s, flags=re.IGNORECASE)
    s = re.sub(r"\bUTF[-\s]?8\b", "U T F eight", s, flags=re.IGNORECASE)
    s = re.sub(r"\bSELECT\s+\*", "SELECT star", s, flags=re.IGNORECASE)

    # ISO dates YYYY-MM-DD -> spoken English date
    def _iso_date_repl(m: re.Match) -> str:
        y, mo, dy = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= dy <= 31:
            return f"{_ordinal_to_english(dy)} {_MONTH_NAMES[mo]} {_year_to_english(y)}"
        return m.group(0)

    s = re.sub(r"\b((?:19|20)\d{2})-(\d{1,2})-(\d{1,2})\b", _iso_date_repl, s)

    # Numeric dates DD/MM/YYYY or DD-MM-YYYY
    def _dmy_date_repl(m: re.Match) -> str:
        dy, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= dy <= 31:
            return f"{_ordinal_to_english(dy)} {_MONTH_NAMES[mo]} {_year_to_english(y)}"
        return m.group(0)

    s = re.sub(r"\b(\d{1,2})[/-](\d{1,2})[/-]((?:19|20)\d{2})\b", _dmy_date_repl, s)

    # Ordinal numbers (1st, 2nd, 3rd, 25th)
    s = re.sub(
        r"\b(\d{1,3})(?:st|nd|rd|th)\b",
        lambda m: _ordinal_to_english(int(m.group(1))),
        s,
        flags=re.IGNORECASE,
    )

    # Timestamps HH:MM(:SS)
    def _time_repl(m: re.Match) -> str:
        h, mn = int(m.group(1)), int(m.group(2))
        if h == 0 and mn == 0:
            return "zero zero"
        h_w = _int_to_english(h)
        m_w = "o'clock" if mn == 0 else (("oh " + _ONES[mn]) if mn < 10 else _int_to_english(mn))
        return f"{h_w} {m_w}"

    s = re.sub(r"\b(\d{1,2}):(\d{2})\b", _time_repl, s)

    # Version tokens like v2.5 or v3.11 -> "version two point five"
    s = re.sub(
        r"\bv(\d+(?:\.\d+)+)\b",
        lambda m: "version " + " point ".join(_int_to_english(int(p)) if p.isdigit() else p for p in m.group(1).split(".")),
        s,
        flags=re.IGNORECASE,
    )

    # Tech units & scales attached to numbers (preserve hex literals like 0x00A1 separately)
    unit_map = {
        "ms": "milliseconds",
        "us": "microseconds",
        "µs": "microseconds",
        "ns": "nanoseconds",
        "sec": "seconds",
        "secs": "seconds",
        "s": "seconds",
        "min": "minutes",
        "mins": "minutes",
        "hr": "hours",
        "hrs": "hours",
        "gbps": "G B P S",
        "mbps": "M B P S",
        "kbps": "K B P S",
        "fps": "F P S",
        "rps": "requests per second",
        "qps": "queries per second",
        "gb": "G B",
        "mb": "M B",
        "kb": "K B",
        "tb": "T B",
        "x": "X",
        "k": "K",
        "m": "million",
        "b": "billion",
    }

    def _unit_repl(m: re.Match) -> str:
        num, unit = m.group(1), m.group(2).lower()
        return f"{_num_str_to_english(num)} {unit_map.get(unit, unit)}"

    s = re.sub(
        r"(?<![0-9a-fA-Fx])\b(\d+(?:,\d{3})*(?:\.\d+)?)\s*(ms|us|µs|ns|secs?|min|mins|hrs?|gbps|mbps|kbps|fps|rps|qps|gb|mb|kb|tb)\b",
        _unit_repl,
        s,
        flags=re.IGNORECASE,
    )
    # Single-letter scale suffixes only when directly attached (e.g. 10x, 10k, 5M, 2B — avoids "0 B" -> billion)
    s = re.sub(
        r"(?<![0-9a-fA-Fx])\b(\d+(?:,\d{3})*(?:\.\d+)?)(x|k|m|b)\b",
        _unit_repl,
        s,
        flags=re.IGNORECASE,
    )

    # Currency & Percentages
    s = re.sub(
        r"\$(\d+(?:,\d{3})*(?:\.\d+)?)",
        lambda m: f"{_num_str_to_english(m.group(1))} dollars",
        s,
    )
    s = re.sub(
        r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*%",
        lambda m: f"{_num_str_to_english(m.group(1))} percent",
        s,
    )

    # Standalone numbers (excluding hex like 0x00A1 or attached IDs like S3, EC2, AES-256, SHA256)
    s = re.sub(
        r"(?<![A-Za-z0-9_x.\-])(\d+(?:,\d{3})*(?:\.\d+)?)(?![A-Za-z0-9_])",
        lambda m: _num_str_to_english(m.group(1)),
        s,
    )
    return s


_HINGLISH_TO_DEVANAGARI_TECH: List[Tuple[str, str]] = [
    # Brand & comprehensive tech phonetics across Cloud, SQL, Python, Kafka, K8s, Security, AI/RAG
    (r"@?Mangesh\s*Data\s*AI\b", "मंगेश डेटा, ए. आई."),
    (r"\bMangesh\b", "मंगेश"),
    (r"\bAI\b", "ए. आई."),
    (r"\bOOMKilled\b", "ओ ओ एम किल्ड"),
    (r"\bOOM\b", "ओ ओ एम"),
    (r"\bSIGKILL\b", "सिग किल"),
    (r"\bSIGTERM\b", "सिग टर्म"),
    # Encryption, Hash, Web Protocols & Auth
    (r"\bAES[-\s]?(?:two\s+fifty\s+six|256)\b", "ए ई एस टू फ़िफ़्टी सिक्स"),
    (r"\bAES[-\s]?(?:one\s+twenty\s+eight|128)\b", "ए ई एस वन ट्वेंटी एट"),
    (r"\bSHA[-\s]?(?:two\s+fifty\s+six|256)\b", "शा टू फ़िफ़्टी सिक्स"),
    (r"\bSHA[-\s]?(?:five\s+twelve|512)\b", "शा फ़ाइव ट्वेल्व"),
    (r"\bU\s*T\s*F\s*eight\b|\bUTF[-\s]?8\b", "यू टी एफ़ एट"),
    (r"\bAES\b", "ए ई एस"),
    (r"\bTLS\b", "टी एल एस"),
    (r"\bSSL\b", "एस एस एल"),
    (r"\bC\s*I\s*C\s*D\b|\bCI\s*/\s*CD\b", "सी आई सी डी"),
    (r"\bHTTP\b", "एच टी टी पी"),
    (r"\bHTTPS\b", "एच टी टी पी एस"),
    (r"\bgRPC\b", "जी आर पी सी"),
    (r"\bOAuth\b", "ओ ऑथ"),
    (r"\bJWT\b", "जे डब्ल्यू टी"),
    (r"\bSSO\b", "एस एस ओ"),
    (r"\bCORS\b", "कॉर्स"),
    (r"\bCSRF\b", "सी एस आर एफ़"),
    (r"\bXSS\b", "एक्स एस एस"),
    (r"\bUUID\b", "यू यू आई डी"),
    (r"\bAML\b", "ए एम एल"),
    (r"\bHSM\b", "एच एस एम"),
    (r"\bRBI\b", "आर बी आई"),
    (r"\bPII\b", "पी आई आई"),
    (r"\bSIEM\b", "एस आई ई एम"),
    (r"\bBFSI\b", "बी एफ़ एस आई"),
    # Cloud, DevOps & Containers
    (r"\bEC2\b", "ई सी टू"),
    (r"\bEKS\b", "ई के एस"),
    (r"\bECS\b", "ई सी एस"),
    (r"\bAKS\b", "ए के एस"),
    (r"\bGKE\b", "जी के ई"),
    (r"\bEMR\b", "ई एम आर"),
    (r"\bKMS\b", "के एम एस"),
    (r"\bIAM\b", "आई ए एम"),
    (r"\bRBAC\b", "आर बैक"),
    (r"\bVPC\b", "वी पी सी"),
    (r"\bRDS\b", "आर डी एस"),
    (r"\bRPO\b", "आर पी ओ"),
    (r"\bRTO\b", "आर टी ओ"),
    (r"\bCDN\b", "सी डी एन"),
    (r"\bDNS\b", "डी एन एस"),
    (r"\bI\s*P\s*V\s*4\b|\bIPv4\b", "आई पी वी फ़ोर"),
    (r"\bI\s*P\s*V\s*6\b|\bIPv6\b", "आई पी वी सिक्स"),
    (r"\bYAML\b", "यामल"),
    (r"\bHelm\b", "हेल्म"),
    # Data Engineering, SQL & Streaming
    (r"\bOLTP\b", "ओ एल टी पी"),
    (r"\bOLAP\b", "ओ एल ए पी"),
    (r"\bACID\b", "ऐसिड"),
    (r"\bMVCC\b", "एम वी सी सी"),
    (r"\bWAL\b", "डब्ल्यू ए एल"),
    (r"\bDLQ\b", "डी एल क्यू"),
    (r"\bCDC\b", "सी डी सी"),
    (r"\bSCD\b", "एस सी डी"),
    (r"\bAQE\b", "ए क्यू ई"),
    (r"\bUDF\b", "यू डी एफ़"),
    (r"\bParquet\b", "पारके"),
    (r"\blineage\b", "लिनिएज"),
    (r"\blocali[sz]ation\b", "लोकलाइज़ेशन"),
    # Python, AI / RAG & Cache
    (r"\bGIL\b", "गिल"),
    (r"\basyncio\b", "ए सिंक आई ओ"),
    (r"\bASGI\b", "ए एस जी आई"),
    (r"\bWSGI\b", "डब्ल्यू एस जी आई"),
    (r"\bvenv\b", "वी ई एन वी"),
    (r"\bpytest\b", "पाई टेस्ट"),
    (r"\bMCP\b", "एम सी पी"),
    (r"\bRAG\b", "रैग"),
    (r"\bLLM\b", "एल एल एम"),
    (r"\bLLMs\b", "एल एल एम्स"),
    (r"\bGPT[-\s]?4\b", "जी पी टी फ़ोर"),
    (r"\bFAISS\b", "फ़ाइस"),
    (r"\bTTL\b", "टी टी एल"),
    (r"\bLRU\b", "एल आर यू"),
    (r"\bCRUD\b", "क्रड"),
    (r"\bJSONB\b", "जेसन बी"),
    (r"\bJSON\b", "जेसन"),
    (r"\bREST\b", "रेस्ट"),
    (r"\bFIFO\b", "फ़ीफ़ो"),
    # Common Security/Tech English nouns spoken inside Hindi/Marathi Hinglish
    (r"\bencryption\b", "एनक्रिप्शन"),
    (r"\bencrypted\b", "एनक्रिप्टेड"),
    (r"\bencrypt\b", "एनक्रिप्ट"),
    (r"\bmasking\b", "मास्किंग"),
    (r"\bsensitive\b", "सेंसिटिव"),
    (r"\bcompliance\b", "कम्प्लायंस"),
    (r"\baudit\b", "ऑडिट"),
    (r"\banomalies\b", "एनॉमलीज़"),
    (r"\banomaly\b", "एनॉमली"),
    # Soften stiff Doordarshan/textbook Hindi nouns if an LLM ever emits them in Hinglish mode
    (r"संवेदनशील", "सेंसिटिव"),
    (r"स्थायी", "फ़िक्स्ड"),
    (r"स्रोत", "सोर्स"),
    (r"चेतावनी", "अलर्ट"),
    (r"सारांश", "सीधी बात"),
    # Context-sensitive `is` and `main` and `me` MUST run FIRST before tech nouns become Devanagari
    (r"\bis\s+(?=(?:tarah|wajah|case|query|table|column|baat|step|waqt|baar|problem|scenario|reason|example|question|interview|code|python|sql|liye)\b)", "इस "),
    (r"\bisliye\b", "इसलिए"),
    (r"\bis\b", "इज़"),
    (r"\bmain\s+(?=(?:table|query|column|method|thread|reason|advantage|point|function|file|topic|problem)\b)", "मेन "),
    (r"\bmain\b", "मैं"),
    (r"\bme\b", "में"),
    (r"\bmein\b", "में"),
    # High-frequency Hinglish verbs, pronouns & connectors that Hindi TTS otherwise misreads as English/garbled
    (r"\buse\b", "यूज़"),
    (r"\busing\b", "यूज़िंग"),
    (r"\bused\b", "यूज़्ड"),
    (r"\buser\b", "यूज़र"),
    (r"\busers\b", "यूज़र्स"),
    (r"\bclause\b", "क्लॉज़"),
    (r"\bvs\b\.?", "वर्सेस"),
    (r"\bSQL\b", "एस क्यू एल"),
    (r"\bCTE\b", "सी टी ई"),
    (r"\bAWS\b", "ए डब्ल्यू एस"),
    (r"\bSLA\b", "एस एल ए"),
    (r"\bSOD\b", "एस ओ डी"),
    (r"\bBOD\b", "बी ओ डी"),
    (r"\bEOD\b", "ई ओ डी"),
    (r"\bRAM\b", "रैम"),
    (r"\bOOM\b", "ओ ओ एम"),
    (r"\bAPI\b", "ए पी आई"),
    (r"\bAPIs\b", "ए पी आईज़"),
    (r"\bDAG\b", "डैग"),
    (r"\bDAGs\b", "डैग्स"),
    (r"\bETL\b", "ई टी एल"),
    (r"\bMCQ\b", "एम सी क्यू"),
    (r"\bDWH\b", "डी डब्ल्यू एच"),
    (r"\bS3\b", "एस थ्री"),
    (r"\bO\s*\(\s*1\s*\)", "ओ ऑफ़ वन"),
    (r"\bO\s*\(\s*n\s*\)", "ओ ऑफ़ एन"),
    (r"\bO\s*\(\s*n\s*\^\s*2\s*\)", "ओ ऑफ़ एन स्क्वेयर"),
    (r"\byield\b", "यील्ड"),
    (r"\bquery\b", "क्वेरी"),
    (r"\bqueries\b", "क्वेरीज़"),
    (r"\bcache\b", "कैश"),
    (r"\bqueue\b", "क्यू"),
    (r"\bjoin\b", "जॉइन"),
    (r"\bjoins\b", "जॉइन्स"),
    (r"\bnull\b", "नल"),
    (r"\brow\b", "रो"),
    (r"\brows\b", "रोज़"),
    (r"\bdata\b", "डेटा"),
    (r"\btable\b", "टेबल"),
    (r"\btables\b", "टेबल्स"),
    (r"\bcolumn\b", "कॉलम"),
    (r"\bcolumns\b", "कॉलम्स"),
    (r"\bindex\b", "इंडेक्स"),
    (r"\btuple\b", "टपल"),
    (r"\bdict\b", "डिक्ट"),
    (r"\bfile\b", "फ़ाइल"),
    (r"\bfiles\b", "फ़ाइल्स"),
    (r"\bfast\b", "फ़ास्ट"),
    (r"\bflow\b", "फ़्लो"),
    (r"\bcode\b", "कोड"),
    (r"\bset\b", "सेट"),
    (r"\blist\b", "लिस्ट"),
    # Core Hindi conversational grammar words -> Devanagari so Madhur/Swara speak natively and smoothly
    (r"\bhum\b", "हम"),
    (r"\bhumein\b", "हमें"),
    (r"\bhamara\b", "हमारा"),
    (r"\btum\b", "तुम"),
    (r"\baap\b", "आप"),
    (r"\byeh\b", "यह"),
    (r"\bwoh\b", "वो"),
    (r"\bwohi\b", "वही"),
    (r"\bwahi\b", "वही"),
    (r"\byahan\b", "यहाँ"),
    (r"\bwahan\b", "वहाँ"),
    (r"\baur\b", "और"),
    (r"\bya\b", "या"),
    (r"\bki\b", "की"),
    (r"\bke\b", "के"),
    (r"\bko\b", "को"),
    (r"\bka\b", "का"),
    (r"\bse\b", "से"),
    (r"\bne\b", "ने"),
    (r"\bpar\b", "पर"),
    (r"\bpe\b", "पे"),
    (r"\bhi\b", "ही"),
    (r"\btoh\b", "तो"),
    (r"\bbhi\b", "भी"),
    (r"\bhai\b", "है"),
    (r"\bhain\b", "हैं"),
    (r"\btha\b", "था"),
    (r"\bthi\b", "थी"),
    (r"\bthe\b", "थे"),
    (r"\bho\b", "हो"),
    (r"\bhota\b", "होता"),
    (r"\bhoti\b", "होती"),
    (r"\bhote\b", "होते"),
    (r"\bhoga\b", "होगा"),
    (r"\bhogi\b", "होगी"),
    (r"\bhone\b", "होने"),
    (r"\bkarunga\b", "करूँगा"),
    (r"\bkarega\b", "करेगा"),
    (r"\bkaregi\b", "करेगी"),
    (r"\bkarenge\b", "करेंगे"),
    (r"\bkar\b", "कर"),
    (r"\bkaro\b", "करो"),
    (r"\bkarna\b", "करना"),
    (r"\bkarne\b", "करने"),
    (r"\bkarte\b", "करते"),
    (r"\bkarke\b", "करके"),
    (r"\bkarta\b", "करता"),
    (r"\bkarti\b", "करती"),
    (r"\bnahi\b", "नहीं"),
    (r"\bnah\b", "न"),
    (r"\bmat\b", "मत"),
    (r"\bbilkul\b", "बिल्कुल"),
    (r"\bsirf\b", "सिर्फ़"),
    (r"\bzyada\b", "ज़्यादा"),
    (r"\bkam\b", "कम"),
    (r"\bsab\b", "सब"),
    (r"\bsabse\b", "सबसे"),
    (r"\bpoora\b", "पूरा"),
    (r"\bpoori\b", "पूरी"),
    (r"\bpoore\b", "पूरे"),
    (r"\bhar\b", "हर"),
    (r"\bek\b", "एक"),
    (r"\bdo\b", "दो"),
    (r"\bteen\b", "तीन"),
    (r"\bchar\b", "चार"),
    (r"\bjab\b", "जब"),
    (r"\btab\b", "तब"),
    (r"\bkyun\b", "क्यों"),
    (r"\bkyunki\b", "क्योंकि"),
    (r"\bkaun\b", "कौन"),
    (r"\bkaunsa\b", "कौनसा"),
    (r"\bkaunse\b", "कौनसे"),
    (r"\bkaise\b", "कैसे"),
    (r"\bkya\b", "क्या"),
    (r"\bkahan\b", "कहाँ"),
    (r"\bjahan\b", "जहाँ"),
    (r"\bjaise\b", "जैसे"),
    (r"\btaaki\b", "ताकि"),
    (r"\blekin\b", "लेकिन"),
    (r"\bagar\b", "अगर"),
    (r"\bmagar\b", "मगर"),
    (r"\bbina\b", "बिना"),
    (r"\bsaath\b", "साथ"),
    (r"\bbaad\b", "बाद"),
    (r"\bpehle\b", "पहले"),
    (r"\baage\b", "आगे"),
    (r"\bupar\b", "ऊपर"),
    (r"\bniche\b", "नीचे"),
    (r"\bandar\b", "अंदर"),
    (r"\bbahar\b", "बाहर"),
    (r"\bwaqt\b", "वक्त"),
    (r"\bdin\b", "दिन"),
    (r"\bbaar\b", "बार"),
    (r"\bsahi\b", "सही"),
    (r"\bgalat\b", "ग़लत"),
    (r"\bbatao\b", "बताओ"),
    (r"\bdekho\b", "देखो"),
    (r"\bsamjho\b", "समझो"),
    (r"\blikho\b", "लिखो"),
    (r"\bmilta\b", "मिलता"),
    (r"\bmilti\b", "मिलती"),
    (r"\bchalta\b", "चलता"),
    (r"\bchalti\b", "चलती"),
    (r"\bpadta\b", "पड़ता"),
    (r"\brehta\b", "रहता"),
    (r"\brahta\b", "रहता"),
    (r"\brehti\b", "रहती"),
    (r"\brehte\b", "रहते"),
    (r"\bbanta\b", "बनता"),
    (r"\bbanti\b", "बनती"),
    (r"\bbanata\b", "बनाता"),
    (r"\bbanate\b", "बनाते"),
    (r"\bjata\b", "जाता"),
    (r"\bjati\b", "जाती"),
    (r"\bjaate\b", "जाते"),
    (r"\baata\b", "आता"),
    (r"\baati\b", "आती"),
    (r"\baate\b", "आते"),
    (r"\bdeta\b", "देता"),
    (r"\bdeti\b", "देती"),
    (r"\bdete\b", "देते"),
    (r"\brakhta\b", "रखता"),
    (r"\brakhti\b", "रखती"),
    (r"\brakho\b", "रखो"),
    (r"\brakhna\b", "रखना"),
    (r"\bchahiye\b", "चाहिए"),
    (r"\bsakta\b", "सकता"),
    (r"\bsakti\b", "सकती"),
    (r"\bsakte\b", "सकते"),
    (r"\bapne\b", "अपने"),
    (r"\bapna\b", "अपना"),
    (r"\bapni\b", "अपनी"),
    (r"\bunka\b", "उनका"),
    (r"\bunke\b", "उनके"),
    (r"\bunhe\b", "उन्हें"),
    (r"\biska\b", "इसका"),
    (r"\biske\b", "इसके"),
    (r"\biski\b", "इसकी"),
    (r"\buska\b", "उसका"),
    (r"\buske\b", "उसके"),
    (r"\buski\b", "उसकी"),
    (r"\bjiska\b", "जिसका"),
    (r"\bjiske\b", "जिसके"),
    (r"\bjinhone\b", "जिन्होंने"),
    (r"\bphir\b", "फिर"),
    (r"\bfir\b", "फिर"),
    (r"\bfirse\b", "फिर से"),
    (r"\bturant\b", "तुरंत"),
    (r"\bhamesha\b", "हमेशा"),
    (r"\bkabhi\b", "कभी"),
    (r"\bkuch\b", "कुछ"),
    (r"\bkisi\b", "किसी"),
    (r"\bkoi\b", "कोई"),
    (r"\bdubara\b", "दुबारा"),
    (r"\bkaam\b", "काम"),
    (r"\bbachata\b", "बचाता"),
    (r"\bbachta\b", "बचता"),
    (r"\bzaroori\b", "ज़रूरी"),
    (r"\bzaroor\b", "ज़रूर"),
    (r"\bsamne\b", "सामने"),
    (r"\bsaamne\b", "सामने"),
    (r"\bkharab\b", "ख़राब"),
    (r"\bmushkil\b", "मुश्किल"),
    (r"\baasan\b", "आसान"),
    (r"\bmatlab\b", "मतलब"),
    (r"\bwapas\b", "वापस"),
    (r"\bnaya\b", "नया"),
    (r"\bnayi\b", "नयी"),
    (r"\bpurana\b", "पुराना"),
    (r"\bpurani\b", "पुरानी"),
    (r"\bpurane\b", "पुराने"),
    (r"\balag\b", "अलग"),
    (r"\bpakdo\b", "पकड़ो"),
    (r"\bpakad\b", "पकड़"),
    (r"\bnikalte\b", "निकालते"),
    (r"\bnikaalte\b", "निकालते"),
    (r"\bnikalo\b", "निकालो"),
    (r"\blagao\b", "लगाओ"),
    (r"\blagakar\b", "लगाकर"),
    (r"\blagta\b", "लगता"),
    (r"\bhatao\b", "हटाओ"),
    (r"\bhata\b", "हटा"),
    (r"\bbanao\b", "बनाओ"),
    (r"\bbanane\b", "बनाने"),
    (r"\bsikho\b", "सीखो"),
    (r"\broz\b", "रोज़"),
    (r"\baaj\b", "आज"),
    # Natural everyday Hinglish connectors/verbs so Swara & Madhur never misread as broken English
    (r"\bhumne\b", "हमने"),
    (r"\bkiya\b", "किया"),
    (r"\bbataiye\b", "बताइए"),
    (r"\bliye\b", "लिए"),
    (r"\bkiye\b", "किए"),
    (r"\bdiya\b", "दिया"),
    (r"\bdiye\b", "दिए"),
    (r"\bliya\b", "लिया"),
    (r"\bwaale\b", "वाले"),
    (r"\bwale\b", "वाले"),
    (r"\bwaala\b", "वाला"),
    (r"\bwaali\b", "वाली"),
    (r"\bbata\b", "बता"),
    (r"\bbataye\b", "बताएं"),
    (r"\bbatayein\b", "बताएं"),
    (r"\bsamjhao\b", "समझाओ"),
    (r"\bsamjha\b", "समझा"),
    (r"\bsamjhein\b", "समझें"),
    (r"\bchahiye\b", "चाहिए"),
    (r"\bmilega\b", "मिलेगा"),
    (r"\bmilegi\b", "मिलेगी"),
    (r"\bmilenge\b", "मिलेंगे"),
    (r"\bsakta\b", "सकता"),
    (r"\bsakti\b", "सकती"),
    (r"\bsakte\b", "सकते"),
    (r"\brakho\b", "रखो"),
    (r"\brakhte\b", "रखते"),
    (r"\brakhna\b", "रखना"),
    (r"\blagao\b", "लगाओ"),
    (r"\blagakar\b", "लगाकर"),
    (r"\blagate\b", "लगाते"),
    (r"\blagta\b", "लगता"),
    (r"\blagti\b", "लगती"),
    (r"\bdekhein\b", "देखें"),
    (r"\bdekhna\b", "देखना"),
    (r"\bpooch?ha\b", "पूछा"),
    (r"\bpucha\b", "पूछा"),
    (r"\bhume\b", "हमें"),
    (r"\bapna\b", "अपना"),
    (r"\bapne\b", "अपने"),
    (r"\bapni\b", "अपनी"),
    (r"\byaani\b", "यानी"),
    (r"\byani\b", "यानी"),
    (r"\bseedha\b", "सीधा"),
    (r"\bsidha\b", "सीधा"),
    (r"\bturant\b", "तुरंत"),
    (r"\balag\b", "अलग"),
    (r"\bbehtar\b", "बेहतर"),
    (r"\bzaroori\b", "ज़रूरी"),
    (r"\bzaroorat\b", "ज़रूरत"),
    (r"\baasan\b", "आसान"),
    (r"\basan\b", "आसान"),
    (r"\bmushkil\b", "मुश्किल"),
    (r"\biska\b", "इसका"),
    (r"\biske\b", "इसके"),
    (r"\biski\b", "इसकी"),
    (r"\bjisse\b", "जिससे"),
    (r"\bjisme\b", "जिसमें"),
    (r"\bisme\b", "इसमें"),
    (r"\buska\b", "उसका"),
    (r"\buske\b", "उसके"),
    (r"\buski\b", "उसकी"),
    (r"\bisse\b", "इससे"),
    (r"\busse\b", "उससे"),
    (r"\bunko\b", "उनको"),
    (r"\bunka\b", "उनका"),
    (r"\bunke\b", "उनके"),
    (r"\bmatlab\b", "मतलब"),
    (r"\bkuch\b", "कुछ"),
    (r"\bkoi\b", "कोई"),
    (r"\byahan\b", "यहाँ"),
    (r"\bwahan\b", "वहाँ"),
    (r"\babhi\b", "अभी"),
    (r"\bphir\b", "फिर"),
    (r"\bfir\b", "फिर"),
    (r"\bbaaki\b", "बाकी"),
    (r"\bbaki\b", "बाकी"),
    (r"\bsirf\b", "सिर्फ़"),
    (r"\bacha\b", "अच्छा"),
    (r"\bachha\b", "अच्छा"),
    (r"\bsocho\b", "सोचो"),
    (r"\bruko\b", "रुको"),
    (r"\bwaise\b", "वैसे"),
    (r"\bchalo\b", "चलो"),
    (r"\bpakda\b", "पकड़ा"),
    (r"\bsawaal\b", "सवाल"),
    (r"\bsawal\b", "सवाल"),
    (r"\bjawab\b", "जवाब"),
    (r"\bjawaab\b", "जवाब"),
    (r"\bmaan\s+lo\b", "मान लो"),
    (r"\bpipeline\b", "पाइपलाइन"),
    (r"\bpipelines\b", "पाइपलाइन्स"),
    (r"\bdeploy\b", "डिप्लॉय"),
    (r"\bdeployment\b", "डिप्लॉयमेंट"),
    (r"\bproduction\b", "प्रोडक्शन"),
    (r"\bprod\b", "प्रॉड"),
    (r"\bstaging\b", "स्टेजिंग"),
    (r"\baudit\b", "ऑडिट"),
    (r"\bcompliance\b", "कम्प्लायंस"),
    (r"\bhotfix\b", "हॉटफिक्स"),
    (r"\bscenario\b", "सिनेरियो"),
    (r"\bscenarios\b", "सिनेरियोज़"),
    (r"\binterview\b", "इंटरव्यू"),
    (r"\bengineering\b", "इंजीनियरिंग"),
    (r"\bpriority\b", "प्रायोरिटी"),
    (r"\baccuracy\b", "एक्यूरेसी"),
    (r"\bfollow\b", "फॉलो"),
    (r"\btips\b", "टिप्स"),
    (r"\bma'am\b", "मैम"),
    (r"\bmaam\b", "मैम"),
    # Additional everyday conversational Hinglish words so Hindi neural TTS never stumbles mid-phrase
    (r"\bsamajh\b", "समझ"),
    (r"\bsamjhenge\b", "समझेंगे"),
    (r"\bsamajhte\b", "समझते"),
    (r"\bpooch\b", "पूछ"),
    (r"\bpooche\b", "पूछे"),
    (r"\bpoochega\b", "पूछेगा"),
    (r"\bpoochti\b", "पूछती"),
    (r"\bdikhao\b", "दिखाओ"),
    (r"\bdikhaoge\b", "दिखाओगे"),
    (r"\bdikhta\b", "दिखता"),
    (r"\bdikhti\b", "दिखती"),
    (r"\bdikhate\b", "दिखाते"),
    (r"\bsambhal\b", "संभाल"),
    (r"\bsambhaloge\b", "संभालोगे"),
    (r"\bsambhalte\b", "संभालते"),
    (r"\brokna\b", "रोकना"),
    (r"\bruk\b", "रुक"),
    (r"\bruke\b", "रुके"),
    (r"\brukega\b", "रुकेगा"),
    (r"\bkhatam\b", "ख़त्म"),
    (r"\bshuru\b", "शुरू"),
    (r"\bchala\b", "चला"),
    (r"\bchalao\b", "चलाओ"),
    (r"\bchalega\b", "चलेगा"),
    (r"\bchalte\b", "चलते"),
    (r"\bbachne\b", "बचने"),
    (r"\bbacha\b", "बचा"),
    (r"\bbachega\b", "बचेगा"),
    (r"\bbachenge\b", "बचेंगे"),
    (r"\bbadiya\b", "बढ़िया"),
    (r"\bbadhiya\b", "बढ़िया"),
    (r"\btheek\b", "ठीक"),
    (r"\bthik\b", "ठीक"),
    (r"\bhaan\b", "हाँ"),
    (r"\bnahin\b", "नहीं"),
    (r"\braat\b", "रात"),
    (r"\bsubah\b", "सुबह"),
    (r"\bbaje\b", "बजे"),
    (r"\bghante\b", "घंटे"),
    (r"\bekdum\b", "एकदम"),
    (r"\bhazaar\b", "हज़ार"),
    (r"\bhazar\b", "हज़ार"),
    (r"\blakh\b", "लाख"),
    (r"\bcrore\b", "करोड़"),
    (r"\bdus\b", "दस"),
    (r"\bcheez\b", "चीज़"),
    (r"\bcheezein\b", "चीज़ें"),
    (r"\bwajah\b", "वजह"),
    (r"\btarah\b", "तरह"),
    (r"\bbaat\b", "बात"),
    (r"\bbaatein\b", "बातें"),
    (r"\btabhi\b", "तभी"),
    (r"\bwarna\b", "वरना"),
    (r"\bchahe\b", "चाहे"),
    (r"\bshayad\b", "शायद"),
    (r"\baksar\b", "अक्सर"),
    (r"\bthoda\b", "थोड़ा"),
    (r"\bthodi\b", "थोड़ी"),
    (r"\bthode\b", "थोड़े"),
    (r"\bsaara\b", "सारा"),
    (r"\bsaari\b", "सारी"),
    (r"\bsaare\b", "सारे"),
    (r"\bmaine\b", "मैंने"),
    (r"\btumne\b", "तुमने"),
    (r"\baapne\b", "आपने"),
    (r"\busne\b", "उसने"),
    (r"\bisne\b", "इसने"),
    (r"\bjisne\b", "जिसने"),
    (r"\bkisne\b", "किसने"),
    (r"\bhona\b", "होना"),
    (r"\bhoke\b", "होके"),
    (r"\bhonge\b", "होंगे"),
    (r"\brehna\b", "रहना"),
    (r"\bbanana\b", "बनाना"),
    (r"\bdekhna\b", "देखना"),
    (r"\bdekha\b", "देखा"),
    (r"\bdekhenge\b", "देखेंगे"),
    (r"\bdena\b", "देना"),
    (r"\bdega\b", "देगा"),
    (r"\bdegi\b", "देगी"),
    (r"\bdenge\b", "देंगे"),
    (r"\blena\b", "लेना"),
    (r"\bgaya\b", "गया"),
    (r"\bgayi\b", "गई"),
    (r"\bgaye\b", "गए"),
    (r"\baaya\b", "आया"),
    (r"\baayi\b", "आयी"),
    (r"\baaye\b", "आए"),
    (r"\blaga\b", "लगा"),
    (r"\blagi\b", "लगी"),
    (r"\blage\b", "लगे"),
    (r"\blagana\b", "लगाना"),
    (r"\btaki\b", "ताकि"),
    (r"\bkyu\b", "क्यूँ"),
    (r"\bbeech\b", "बीच"),
    (r"\bpaas\b", "पास"),
    (r"\bpiche\b", "पीछे"),
    (r"\bpeeche\b", "पीछे"),
    (r"\bseedhe\b", "सीधे"),
    (r"\bsidhe\b", "सीधे"),
    (r"\bbada\b", "बड़ा"),
    (r"\bbadi\b", "बड़ी"),
    (r"\bbade\b", "बड़े"),
    (r"\bpadega\b", "पड़ेगा"),
    (r"\bpadegi\b", "पड़ेगी"),
    (r"\bpadenge\b", "पड़ेंगे"),
    (r"\bkhoye\b", "खोए"),
    (r"\bkhoya\b", "खोया"),
    (r"\byaar\b", "यार"),
    (r"\bchhota\b", "छोटा"),
    (r"\bchhote\b", "छोटे"),
    (r"\bab\b", "अब"),
    (r"\baisa\b", "ऐसा"),
    (r"\baise\b", "ऐसे"),
    (r"\baisi\b", "ऐसी"),
    (r"\bisko\b", "इसको"),
    (r"\bwahi\b", "वही"),
    (r"\bjayega\b", "जाएगा"),
    (r"\bjayegi\b", "जाएगी"),
    (r"\bjayenge\b", "जाएंगे"),
    (r"\bdimag\b", "दिमाग़"),
    (r"\bkharab\b", "ख़राब"),
    (r"\bseedha\b", "सीधा"),
    (r"\bfat\b", "फट"),
    (r"\byaani\b", "यानी"),
    (r"\bvarnah\b|\bwarna\b", "वरना"),
    (r"\bbas\b", "बस"),
    (r"\brakhna\b", "रखना"),
    (r"\bchalta\b", "चलता"),
    (r"\bsamjhe\b", "समझे"),
    (r"\bpoint\b", "पॉइंट"),
    (r"\bone\b", "वन"),
    (r"\btwo\b", "टू"),
    (r"\bthree\b", "थ्री"),
    (r"\bzero\b", "ज़ीरो"),
    (r"\bfive\b", "फ़ाइव"),
    (r"\btwelve\b", "ट्वेल्व"),
]


_DYNAMIC_PRONUNCIATIONS: Dict[str, str] = {}


def set_dynamic_pronunciations(mapping: Optional[Dict[str, str]]) -> None:
    """Register topic-specific AI Devanagari phonetics applied before the static table."""
    global _DYNAMIC_PRONUNCIATIONS
    clean: Dict[str, str] = {}
    if isinstance(mapping, dict):
        for k, v in mapping.items():
            kk = str(k or "").strip()
            vv = str(v or "").strip()
            if kk and vv and re.search(r"[\u0900-\u097F]", vv):
                clean[kk] = vv
    _DYNAMIC_PRONUNCIATIONS = clean


def get_dynamic_pronunciations() -> Dict[str, str]:
    return dict(_DYNAMIC_PRONUNCIATIONS)


def _normalize_hinglish_for_hindi_tts(text: str) -> str:
    """
    Converts Roman-Hinglish grammar words and ambiguous tech tokens (like `use` -> `यूज़`)
    into natural Devanagari phonetics ONLY for Hindi/Marathi neural TTS (`hi-IN-*`, `mr-IN-*`)
    so Madhur/Swara speak fluently without robotic mispronunciation (`usse`) or stuttering.
    """
    s = str(text or "")
    if not s:
        return s
    if _DYNAMIC_PRONUNCIATIONS:
        # Longest tokens first so compound identifiers match before substrings
        for term, dev in sorted(_DYNAMIC_PRONUNCIATIONS.items(), key=lambda kv: len(kv[0]), reverse=True):
            s = re.sub(rf"(?<!\w){re.escape(term)}(?!\w)", dev, s, flags=re.IGNORECASE)
    for pat, repl in _HINGLISH_TO_DEVANAGARI_TECH:
        s = re.sub(pat, repl, s, flags=re.IGNORECASE)
    return s


def _clean_tts_text(text: str, preserve_pauses: bool = False, voice: str = "") -> str:
    """Cleans script text for smooth natural speech synthesis (flowing pauses & Hindi-TTS Hinglish phonetics)."""
    if preserve_pauses:
        cleaned = re.sub(r'\[pause\]', ' ... ', text, flags=re.IGNORECASE)
    else:
        cleaned = re.sub(r'\[pause\]', ', ', text, flags=re.IGNORECASE)
        cleaned = re.sub(r'\.{2,}', ', ', cleaned)
    # Turn jarring dashes/colons/semicolons inside spoken prose into smooth soft commas
    cleaned = re.sub(r'\s*[—–]+\s*', ', ', cleaned)
    cleaned = re.sub(r'\s+-\s+', ', ', cleaned)
    cleaned = re.sub(r'\s*[:;]\s+', ', ', cleaned)
    # Clean code/SQL arrows, CLI flags, & equals so Edge-TTS reads naturally without awkward symbols
    cleaned = re.sub(r'\s*=>\s*', ', ', cleaned)
    cleaned = re.sub(r'\s*->\s*', ' to ', cleaned)
    cleaned = re.sub(r'\s*!=\s*', ' not equals ', cleaned)
    cleaned = re.sub(r'\s*=\s*', ' equals ', cleaned)
    cleaned = re.sub(r'--([A-Za-z][A-Za-z0-9-]+)', lambda m: f"flag {m.group(1).replace('-', ' ')}", cleaned)
    cleaned = re.sub(r'(?<=[A-Z0-9])/(?=[A-Z0-9])', ' ', cleaned)
    cleaned = re.sub(r'\bSELECT\s+\*', 'SELECT star', cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.replace("()", " ").replace("`", "").replace("*", "").replace("#", "")
    # Split @handles and brand CamelCase (`@MangeshDataAI` -> `Mangesh Data AI`) before TTS normalization
    def _expand_handle(m: re.Match) -> str:
        tok = m.group(1)
        tok = re.sub(r"([a-z])([A-Z])", r"\1 \2", tok)
        tok = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", tok)
        return tok.replace("_", " ")
    cleaned = re.sub(r"@([A-Za-z0-9_]+)", _expand_handle, cleaned)
    cleaned = re.sub(r"\bMangesh\s*Data\s*AI\b", "Mangesh Data AI", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'(?<=\w)_(?=\w)', ' ', cleaned)
    cleaned = _normalize_text_for_english_tts(cleaned)
    v_low = str(voice or "").lower()
    if any(p in v_low for p in ("hi-in-", "mr-in-")):
        cleaned = _normalize_hinglish_for_hindi_tts(cleaned)
        # Strip artificial commas before fluent Hindi conjunctions so Edge-TTS doesn't stall 400ms mid-thought
        cleaned = re.sub(r",\s+(?=(?:और|तो|ताकि|इसलिए|क्योंकि|लेकिन|मगर|पर|वरना|या|aur|toh|taaki|isliye|kyunki|lekin|magar|par)\b)", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r',\s*,+', ',', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned


def _split_pause_beats(text: str, max_beats: int = 3) -> List[str]:
    """Splits narration along explicit pause cues ('...' / '[pause]'), Indian conversational cues, or sentences."""
    normalized = re.sub(r'\[pause\]', ' ... ', text, flags=re.IGNORECASE)
    cue_split_re = r'\b(Relax|Wait|Look|Listen|Stop|Twist|Catch|Boom|Done|Think|Why|How|Samjha|Samjhe|Ruko|Suno|Dekho|Socho|Bas|Actually|Result|रुको|सोचो|सुनो|देखो|समझे)\s*([.?!।]?)\s+'
    normalized = re.sub(cue_split_re, r'\1\2 ... ', normalized, flags=re.IGNORECASE)
    raw_parts = [p.strip() for p in re.split(r'\s*\.{3,}\s*', normalized) if p and any(ch.isalnum() for ch in p)]
    if len(raw_parts) <= 1 and len(normalized) >= 56:
        sent_parts = [p.strip() for p in re.split(r'(?<=[.!?।])\s+|\s+[—-]{1,2}\s+', normalized) if p and any(ch.isalnum() for ch in p)]
        if len(sent_parts) >= 2:
            raw_parts = sent_parts
    if len(raw_parts) <= 1:
        return [re.sub(r'\s+', ' ', normalized).strip()]
    if len(raw_parts) > max_beats:
        merged = raw_parts[:max_beats - 1]
        merged.append(" ".join(raw_parts[max_beats - 1:]))
        return merged
    return raw_parts

def _get_cache_path(text: str, voice: str, model_id: str, tone: str = DEFAULT_CONCRETE_TONE) -> Path:
    """Generates a unique deterministic cache file path based on text, voice, model, and tone."""
    key = f"{voice}|{model_id}|{tone}|{text}".encode("utf-8")
    hash_str = hashlib.sha256(key).hexdigest()[:24]
    return VOICE_CACHE_DIR / f"tts_{hash_str}.mp3"

def _synthesize_elevenlabs_sync(
    text: str,
    output_path: Path,
    voice_id: str,
    model_id: str,
    tone: str = DEFAULT_CONCRETE_TONE,
    lang_code: str = ""
) -> bool:
    """
    Synthesizes speech using ElevenLabs REST API with credit-conservation caching,
    tone-calibrated voice settings, and optional Hindi language hint ('hi').
    Returns True on success, False on failure.
    """
    if not ELEVENLABS_API_KEY:
        print("[Voice] ElevenLabs API key missing, skipping ElevenLabs.")
        return False

    t_prof = get_tone_profile(tone)
    cleaned_text = _clean_tts_text(text, preserve_pauses=True)
    if not cleaned_text:
        return False

    # 1. Check Cache First (Saves 100% of credits on re-runs)
    cache_path = _get_cache_path(cleaned_text, f"{voice_id}:{lang_code}", model_id, t_prof["key"])
    if cache_path.exists() and cache_path.stat().st_size > 1000:
        try:
            shutil.copyfile(cache_path, output_path)
            print(f"[Voice] ⚡ Reused cached ElevenLabs audio (Saved {len(cleaned_text)} credits)")
            return True
        except Exception:
            pass

    # 2. Tone-tailored voice settings
    voice_settings = dict(t_prof["elevenlabs"])

    # 3. Call ElevenLabs API
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json"
    }
    payload = {
        "text": cleaned_text,
        "model_id": model_id,
        "voice_settings": voice_settings
    }
    if lang_code == "hi" and model_id in ["eleven_flash_v2_5", "eleven_turbo_v2_5"]:
        payload["language_code"] = "hi"

    try:
        res = requests.post(url, json=payload, headers=headers, timeout=25)
        if res.status_code == 200 and len(res.content) > 1000:
            output_path.write_bytes(res.content)
            tempo = str(t_prof.get("atempo") or "1.00")
            if float(tempo) > 1.01:
                fast_tmp = output_path.with_suffix(".fast.mp3")
                try:
                    t_res = subprocess.run(
                        [str(FFMPEG_EXE), "-y", "-i", str(output_path.resolve()), "-filter:a", f"atempo={tempo}", "-c:a", "libmp3lame", "-b:a", "192k", str(fast_tmp.resolve())],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20,
                    )
                    if t_res.returncode == 0 and fast_tmp.exists() and fast_tmp.stat().st_size > 1000:
                        shutil.move(str(fast_tmp), str(output_path))
                except Exception:
                    if fast_tmp.exists():
                        fast_tmp.unlink()
            # Save final processed audio to cache
            try:
                shutil.copyfile(output_path, cache_path)
            except Exception:
                pass
            print(f"[Voice] ✅ ElevenLabs synthesized scene ({model_id}, tone: {t_prof['key']}, {len(cleaned_text)} chars)")
            return True
        else:
            print(f"[Voice] ElevenLabs returned {res.status_code}: {res.text[:120]}")
            return False
    except Exception as e:
        print(f"[Voice] ElevenLabs request failed ({e})")
        return False

def _trim_tts_edge_silence(audio_path: Path, keep_start_sec: float = 0.05, keep_tail_sec: float = 0.14) -> None:
    """Trims Edge-TTS edge dead air & caps any jarring internal >200ms TTS stalls so speech flows naturally."""
    if not audio_path.exists() or audio_path.stat().st_size < 400:
        return
    tmp_trim = audio_path.with_suffix(".trim.mp3")
    try:
        filt = (
            f"aformat=sample_rates=44100:channel_layouts=stereo,"
            f"silenceremove=start_periods=1:start_silence={keep_start_sec:.2f}:start_threshold=-58dB:"
            f"stop_periods=-1:stop_duration=0.20:stop_threshold=-40dB,"
            f"areverse,"
            f"silenceremove=start_periods=1:start_silence={keep_tail_sec:.2f}:start_threshold=-58dB,"
            f"areverse,"
            f"afade=t=in:st=0:d=0.008"
        )
        res = subprocess.run(
            [str(FFMPEG_EXE), "-y", "-i", str(audio_path.resolve()), "-filter:a", filt, "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_trim.resolve())],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20,
        )
        if res.returncode == 0 and tmp_trim.exists() and tmp_trim.stat().st_size > 400:
            shutil.move(str(tmp_trim), str(audio_path))
    except Exception:
        pass
    finally:
        if tmp_trim.exists():
            try:
                tmp_trim.unlink()
            except Exception:
                pass


async def _synthesize_edge_tts_scene(text: str, output_path: Path, voice: str, tone: str = DEFAULT_CONCRETE_TONE) -> bool:
    """
    Synthesizes speech using Microsoft Edge-TTS:
    - Honors natural pause cues (`...` / `[pause]` / Indian cadence beats) when `use_pause_cadence`
      or explicit pauses are present, stitching beats with clean `pause_sec` gaps and an optional
      `tail_hold_sec` comprehension breath so visuals never flash past too fast.
    """
    t_prof = get_tone_profile(tone)
    rate = str(t_prof["edge_base"]["rate"])
    pitch = str(t_prof["edge_base"]["pitch"])
    use_pauses = "[pause]" in str(text).lower()
    gap_sec = max(0.12, min(0.22, float(t_prof.get("pause_sec") or 0.16)))
    tail_hold = max(0.0, min(0.35, float(t_prof.get("tail_hold_sec") or 0.0)))

    beats = _split_pause_beats(str(text or ""), max_beats=2) if use_pauses else [str(text or "")]
    clean_beats = [_clean_tts_text(b, preserve_pauses=False, voice=voice) for b in beats]
    clean_beats = [b for b in clean_beats if b]
    if not clean_beats:
        return False

    if len(clean_beats) == 1:
        plain_text = clean_beats[0]
        if await _edge_tts_save_with_retry(plain_text, voice, output_path, rate=rate, pitch=pitch, min_bytes=1000):
            _trim_tts_edge_silence(output_path, keep_start_sec=0.03, keep_tail_sec=max(0.14, 0.14 + tail_hold))
            return True
        return False

    # Multi-beat natural Hindi/Creator cadence synthesis with crisp breath pauses + visual tail hold
    seg_files: List[Path] = []
    all_tmp_paths: List[Path] = []
    try:
        async def _synth_beat(b_idx: int, b_txt: str):
            sp = OUTPUT_DIR / f"edge_beat_{b_idx}_{uuid.uuid4().hex[:6]}.mp3"
            all_tmp_paths.append(sp)
            b_rate, b_pitch = get_clause_prosody(tone, b_idx, len(clean_beats), b_txt)
            ok_b = await _edge_tts_save_with_retry(b_txt, voice, sp, rate=b_rate, pitch=b_pitch, min_bytes=600)
            if ok_b:
                _trim_tts_edge_silence(sp, keep_start_sec=0.03, keep_tail_sec=0.08)
                return True, sp
            return False, sp

        results = await asyncio.gather(*(_synth_beat(bi, bt) for bi, bt in enumerate(clean_beats)))
        beats_ok = True
        for ok_b, sp in results:
            if not ok_b:
                beats_ok = False
                break
            seg_files.append(sp)

        if beats_ok and len(seg_files) == len(clean_beats):
            cmd = [str(FFMPEG_EXE), "-y"]
            for sp in seg_files:
                cmd.extend(["-i", str(sp.resolve())])
            max_sil = max(gap_sec, tail_hold, 0.25)
            cmd.extend(["-f", "lavfi", "-t", f"{max_sil:.2f}", "-i", "anullsrc=r=44100:cl=stereo"])
            sil_idx = len(seg_files)
            parts, seq = [], []
            for idx in range(len(seg_files)):
                parts.append(f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo[b{idx}]")
                seq.append(f"[b{idx}]")
                if idx < len(seg_files) - 1:
                    parts.append(f"[{sil_idx}:a]atrim=0:{gap_sec:.2f}[g{idx}]")
                    seq.append(f"[g{idx}]")
            if tail_hold >= 0.12:
                parts.append(f"[{sil_idx}:a]atrim=0:{tail_hold:.2f}[tail]")
                seq.append("[tail]")
            filt = ";".join(parts) + ";" + "".join(seq) + f"concat=n={len(seq)}:v=0:a=1[outa]"
            cmd.extend(["-filter_complex", filt, "-map", "[outa]", "-c:a", "libmp3lame", "-b:a", "192k", str(output_path.resolve())])
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
            if res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 1000:
                return True
    except Exception as e:
        print(f"[Voice] Multi-beat Edge-TTS stitch notice: {e}")
    finally:
        for sp in all_tmp_paths:
            try:
                if sp.exists():
                    sp.unlink()
            except Exception:
                pass

    # Guaranteed single-pass fallback if multi-beat failed or stitched improperly
    fallback_txt = " ".join(clean_beats)
    if await _edge_tts_save_with_retry(fallback_txt, voice, output_path, rate="+0%", pitch="+0Hz", min_bytes=1000):
        _trim_tts_edge_silence(output_path, keep_start_sec=0.03, keep_tail_sec=0.14)
        return True
    return False

def parse_dual_voice_pair(voice: str) -> Tuple[str, str]:
    """Extracts `(female_voice_id, male_voice_id)` from `dual:<fem>+<male>` strings cleanly."""
    default_pair = ("hi-IN-SwaraNeural", "hi-IN-MadhurNeural")
    raw = str(voice or "").strip()
    if not raw.startswith("dual:"):
        return default_pair
    payload = raw.split("dual:", 1)[1].strip()
    if "+" not in payload:
        return default_pair
    fem_v, male_v = payload.split("+", 1)
    fem_v = fem_v.strip() or default_pair[0]
    male_v = male_v.strip() or default_pair[1]
    return fem_v, male_v


def _normalize_edge_speaker_id(raw_voice: str, fallback: str) -> str:
    clean = str(raw_voice or "").replace("edge:", "").replace("dual:", "").split("|", 1)[0].strip()
    if not clean or clean.startswith("elevenlabs:"):
        return fallback
    return clean


async def _synthesize_dual_dialogue_scene(
    dialogue: List[Dict[str, Any]],
    output_path: Path,
    fem_voice: str = "hi-IN-SwaraNeural",
    male_voice: str = "hi-IN-MadhurNeural",
    mood: str = "normal",
) -> Tuple[bool, List[Dict[str, Any]]]:
    """
    Synthesizes alternating Female (Curious Questioner) + Male (Empathetic Mentor Solver)
    dialogue turns cleanly via Edge-TTS, stitches them with natural 0.26s conversational gaps,
    and returns `(success, dialogue_spans)` with exact `[start, end, speaker, text]` turn offsets.
    """
    clean_fem = _normalize_edge_speaker_id(fem_voice, "hi-IN-SwaraNeural")
    clean_male = _normalize_edge_speaker_id(male_voice, "hi-IN-MadhurNeural")

    turns: List[Tuple[str, str]] = []
    for item in dialogue:
        if not isinstance(item, dict):
            continue
        spk_raw = str(item.get("speaker") or "male").strip().lower()
        # Slot A (fem_voice) = Speaker 1 / Interviewer; Slot B (male_voice) = Speaker 2 / Candidate
        spk = "female" if spk_raw in ("female", "f", "she", "questioner", "curious", "girl", "student", "interviewer", "speaker_a", "a", "1") else "male"
        raw_t = re.sub(
            r"^\s*(?:female|male|she|he|questioner|solver|mentor|dost|host|interviewer|candidate)\s*:\s*",
            "",
            str(item.get("text") or "").strip(),
            flags=re.IGNORECASE,
        )
        raw_t = re.sub(r"\b(?:sir|ma+['’]a*m|ma+am|madam)\b(?:\s*,\s*)?", "", raw_t, flags=re.IGNORECASE)
        raw_t = re.sub(r"\s+([,.!?])", r"\1", raw_t)
        raw_t = re.sub(r"^\s*[,;:\s]+|\s{2,}", " ", raw_t).strip()
        v_id_guess = clean_fem if spk == "female" else clean_male
        # Keep each speaker's complete turn in ONE continuous Edge-TTS synthesis call so neural prosody
        # and human intonation flow uninterrupted (no mid-sentence digital cuts or teleprompter resets!).
        clean_c = _clean_tts_text(raw_t, preserve_pauses=False, voice=v_id_guess)
        if clean_c:
            if turns and turns[-1][0] == spk:
                turns[-1] = (spk, f"{turns[-1][1]}, {clean_c}")
            else:
                turns.append((spk, clean_c))

    if not turns:
        return False, []

    turn_files: List[Path] = []
    all_turn_tmp: List[Path] = []
    turn_metas: List[Tuple[str, str, float, str]] = []
    gap_between_speakers = 0.34
    gap_same_speaker_breath = 0.16

    try:
        async def _run_turn(t_idx: int, spk: str, txt: str):
            tp = OUTPUT_DIR / f"dual_turn_{t_idx}_{uuid.uuid4().hex[:6]}.mp3"
            all_turn_tmp.append(tp)
            v_id = clean_fem if spk == "female" else clean_male
            is_q = "?" in txt
            m_key = str(mood or "normal").lower().strip()
            # Natural energetic human conversation rate (never slow teleprompter drawl; +0..1Hz subtle Q lift)
            rate_adj = 2 if m_key in ("curiosity", "happy_relief", "fun_smile", "energetic") else (-2 if m_key in ("tension_stuck", "secret_whisper") else 0)
            is_fem_voice = any(k in v_id.lower() for k in ("swara", "neerja", "aarohi", "vivienne", "jenny", "ava", "emma"))
            base_r = (6 if is_q else 5) if is_fem_voice else (5 if is_q else 4)
            eff_r = max(-4, min(11, base_r + rate_adj))
            t_rate = f"{eff_r:+d}%"
            t_pitch = "+1Hz" if (is_fem_voice and is_q) else "+0Hz"
            ok_turn = await _edge_tts_save_with_retry(txt, v_id, tp, rate=t_rate, pitch=t_pitch, min_bytes=700)
            if ok_turn:
                _trim_tts_edge_silence(tp, keep_start_sec=0.06, keep_tail_sec=0.14)
            return ok_turn, tp, spk, txt

        results = await asyncio.gather(*(_run_turn(t_idx, spk, txt) for t_idx, (spk, txt) in enumerate(turns)))
        for ok_turn, tp, spk, txt in results:
            if not ok_turn:
                return False, []
            turn_files.append(tp)
            dur = max(0.35, float(get_audio_duration(tp) or 0.8))
            turn_metas.append((spk, txt, dur, spk))

        if len(turn_files) == 1:
            import shutil
            shutil.copy2(turn_files[0], output_path)
            spk0, txt0, dur0, _ = turn_metas[0]
            return True, [{"speaker": spk0, "text": txt0, "start": 0.0, "end": round(dur0, 3)}]

        cmd = [str(FFMPEG_EXE), "-y"]
        for tp in turn_files:
            cmd.extend(["-i", str(tp.resolve())])
        cmd.extend(["-f", "lavfi", "-t", f"{max(gap_between_speakers, gap_same_speaker_breath):.2f}", "-i", "anullsrc=r=44100:cl=stereo"])
        sil_idx = len(turn_files)
        parts, seq = [], []
        gap_durs: List[float] = []
        for idx in range(len(turn_files)):
            parts.append(f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo[t{idx}]")
            seq.append(f"[t{idx}]")
            if idx < len(turn_files) - 1:
                g_d = gap_same_speaker_breath if turn_metas[idx][0] == turn_metas[idx + 1][0] else gap_between_speakers
                gap_durs.append(g_d)
                parts.append(f"[{sil_idx}:a]atrim=0:{g_d:.2f}[g{idx}]")
                seq.append(f"[g{idx}]")
        filt = ";".join(parts) + ";" + "".join(seq) + f"concat=n={len(seq)}:v=0:a=1[outa]"
        cmd.extend(["-filter_complex", filt, "-map", "[outa]", "-c:a", "libmp3lame", "-b:a", "192k", str(output_path.resolve())])
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
        if res.returncode != 0 or not output_path.exists() or output_path.stat().st_size < 1000:
            return False, []

        spans: List[Dict[str, Any]] = []
        cursor_t = 0.0
        for idx, (spk, txt, dur, _) in enumerate(turn_metas):
            s_t = cursor_t
            e_t = cursor_t + dur
            spans.append({"speaker": spk, "text": txt, "start": round(s_t, 3), "end": round(e_t, 3)})
            cursor_t = e_t + (gap_durs[idx] if idx < len(gap_durs) else 0.0)
        return True, spans
    except Exception as e:
        print(f"[Voice Dual] Dialogue stitch warning: {e}")
        return False, []
    finally:
        for tp in all_turn_tmp:
            try:
                if tp.exists():
                    tp.unlink()
            except Exception:
                pass


def _synthesize_single_scene(
    text: str,
    output_path: Path,
    voice: str,
    elevenlabs_model: str = DEFAULT_ELEVENLABS_MODEL,
    tone: str = DEFAULT_CONCRETE_TONE,
    allow_elevenlabs: bool = True,
    dialogue: Optional[List[Dict[str, Any]]] = None,
    scene_idx: int = 0,
    mood: str = "normal",
) -> List[Dict[str, Any]]:
    """
    Synthesizes speech for a single scene (single voice OR dual-speaker Female/Male dialogue):
    - Only calls ElevenLabs API if allow_elevenlabs=True AND voice starts with 'elevenlabs:'.
    - Whenever `voice` starts with `dual:` or `is_dual_tone(tone)` or `dialogue` has turns,
      synthesizes alternating Female + Male Edge-TTS clips (splitting plain text cleanly
      into alternating turns whenever explicit `dialogue` turns are absent).
    Returns `dialogue_spans` (empty list for single-speaker scenes).
    """
    raw_v = str(voice or "").strip()
    has_dialogue = isinstance(dialogue, list) and len(dialogue) >= 1
    explicit_single = bool(raw_v and not raw_v.startswith("dual:"))
    wants_dual = raw_v.startswith("dual:") or (
        not explicit_single and ((has_dialogue and (is_dual_tone(tone) or len(dialogue) >= 2)) or is_dual_tone(tone))
    )

    if wants_dual:
        eff_dialogue: List[Dict[str, Any]] = []
        if has_dialogue:
            eff_dialogue = [
                d for d in dialogue
                if isinstance(d, dict) and str(d.get("text") or "").strip()
            ]
        if not eff_dialogue and str(text or "").strip():
            eff_dialogue = split_text_to_dual_dialogue(text, scene_idx=scene_idx)
        elif len(eff_dialogue) == 1 and len(str(text or "").strip()) > len(str(eff_dialogue[0].get("text") or "")) + 15:
            eff_dialogue = split_text_to_dual_dialogue(text, scene_idx=scene_idx)

        if eff_dialogue:
            fem_v, male_v = parse_dual_voice_pair(voice)
            ok_dual, spans = asyncio.run(
                _synthesize_dual_dialogue_scene(eff_dialogue, output_path, fem_voice=fem_v, male_voice=male_v, mood=mood)
            )
            if ok_dual and spans:
                return spans
            print("[Voice Dual] Falling back to alternating single Edge-TTS voice for scene...")

    is_elevenlabs = allow_elevenlabs and voice.startswith("elevenlabs:")
    
    if is_elevenlabs:
        raw_vid = voice.split("elevenlabs:", 1)[1].strip()
        lang_code = ""
        if "|" in raw_vid:
            voice_id, lang_code = raw_vid.split("|", 1)
            voice_id, lang_code = voice_id.strip(), lang_code.strip().lower()
        else:
            voice_id = raw_vid
        success = _synthesize_elevenlabs_sync(text, output_path, voice_id, elevenlabs_model, tone=tone, lang_code=lang_code)
        if success:
            return []
        print("[Voice] Falling back to high-fidelity Edge-TTS for this scene...")
        fallback_voice = "mr-IN-ManoharNeural" if lang_code == "mr" else ("hi-IN-MadhurNeural" if lang_code == "hi" else "en-US-ChristopherNeural")
        asyncio.run(_synthesize_edge_tts_scene(text, output_path, fallback_voice, tone=tone))
        return []

    # Standard Edge-TTS path (never consumes ElevenLabs credits)
    if voice.startswith("dual:"):
        fem_v, male_v = parse_dual_voice_pair(voice)
        picked_v = fem_v if (scene_idx % 2 == 0) else male_v
        clean_voice = _normalize_edge_speaker_id(picked_v, "hi-IN-MadhurNeural")
    else:
        clean_voice = _normalize_edge_speaker_id(voice, "hi-IN-MadhurNeural")
    ok_edge = asyncio.run(_synthesize_edge_tts_scene(text, output_path, clean_voice, tone=tone))
    if not ok_edge or not output_path.exists() or output_path.stat().st_size < 1000:
        plain_fallback = _clean_tts_text(text, preserve_pauses=False, voice="hi-IN-MadhurNeural")
        if plain_fallback:
            asyncio.run(_edge_tts_save_with_retry(plain_fallback, "hi-IN-MadhurNeural", output_path, rate="+0%", pitch="+0Hz", min_bytes=800))
    if not output_path.exists() or output_path.stat().st_size < 1000:
        lang_hint = "mr" if clean_voice.startswith("mr-") else ("en" if clean_voice.startswith("en-") and "|hi" not in voice else "hi")
        g_txt = _clean_tts_text(text, preserve_pauses=False, voice=clean_voice) or text
        _google_tts_fallback(g_txt, output_path, lang=lang_hint)
    return []


def _google_tts_fallback(text: str, out_path: Path, lang: str = "hi") -> bool:
    """HTTP HTTPS fallback TTS when Edge-TTS WebSocket is blocked (e.g. cloud datacenter IPs)."""
    clean_t = " ".join(str(text or "").split()).strip()
    if not clean_t:
        return False
    tl = "mr" if str(lang).lower().startswith("mr") else ("en" if str(lang).lower().startswith("en") else "hi")
    chunks: List[str] = []
    cur = ""
    for word in clean_t.split():
        if len(cur) + 1 + len(word) <= 170:
            cur = f"{cur} {word}".strip()
        else:
            if cur:
                chunks.append(cur)
            cur = word
    if cur:
        chunks.append(cur)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    buf = bytearray()
    for ch in chunks[:12]:
        try:
            r = requests.get(
                "https://translate.google.com/translate_tts",
                params={"ie": "UTF-8", "client": "tw-ob", "tl": tl, "q": ch},
                headers=headers,
                timeout=10,
            )
            if r.status_code == 200 and r.content and len(r.content) > 400:
                buf.extend(r.content)
        except Exception:
            continue
    if len(buf) >= 800:
        try:
            out_path.write_bytes(bytes(buf))
            print(f"[Voice] Google HTTP TTS fallback succeeded for {out_path.name} ({len(buf)} bytes)")
            return True
        except Exception:
            pass
    return False

def _ensure_valid_audio(path: Path) -> bool:
    """Generates a 2-second silent audio if all TTS synthesis failed; returns True if real audio."""
    if path.exists() and path.stat().st_size >= 400:
        return True
    print(f"[Voice] WARNING: All TTS providers failed; generating silent fallback audio for {path.name}...")
    cmd = [
        str(FFMPEG_EXE), "-y",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-t", "2.0",
        "-c:a", "libmp3lame", "-b:a", "128k",
        str(path.resolve())
    ]
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return False

def _align_scenes_to_continuous_words(
    scenes: List[Dict[str, Any]],
    scene_texts: List[str],
    word_timestamps: List[Dict[str, Any]],
    total_audio_duration: float,
) -> List[Dict[str, Any]]:
    """Map continuous voiceover word timestamps back to each visual scene cut cleanly."""
    n = len(scenes)
    total_dur = max(0.25 * max(1, n), float(total_audio_duration or 0.0))
    word_counts = [
        max(1, len([w for w in str(txt or "").split() if any(ch.isalnum() or "\u0900" <= ch <= "\u097f" for ch in w)]))
        for txt in scene_texts
    ]
    total_words = max(1, sum(word_counts))

    boundaries = [0.0]
    if word_timestamps and len(word_timestamps) >= n + 1:
        cum = 0
        prev_idx = -1
        total_wt = len(word_timestamps)
        for i in range(n - 1):
            cum += word_counts[i]
            est_idx = int(round((cum / total_words) * total_wt)) - 1
            min_idx = prev_idx + 1
            max_idx = total_wt - (n - i)
            cut_idx = max(min_idx, min(max_idx, est_idx))
            prev_idx = cut_idx
            w_end = float(word_timestamps[cut_idx].get("end", 0.0) or 0.0)
            nxt_start = float(word_timestamps[cut_idx + 1].get("start", w_end) or w_end)
            t_cut = (w_end + nxt_start) / 2.0 if nxt_start >= w_end else w_end
            min_t = boundaries[-1] + 0.75
            max_t = total_dur - 0.75 * (n - 1 - i)
            if min_t > max_t:
                t_cut = (boundaries[-1] + total_dur) / 2.0
            else:
                t_cut = max(min_t, min(max_t, t_cut))
            boundaries.append(round(t_cut, 3))
    else:
        acc = 0.0
        for i in range(n - 1):
            acc += total_dur * (word_counts[i] / total_words)
            boundaries.append(round(acc, 3))
    boundaries.append(round(total_dur, 3))

    aligned: List[Dict[str, Any]] = []
    for i, sc in enumerate(scenes):
        s_copy = dict(sc)
        st_t = boundaries[i]
        en_t = max(st_t + 0.25, boundaries[i + 1])
        s_copy["start_time"] = round(st_t, 3)
        s_copy["end_time"] = round(en_t, 3)
        s_copy["duration"] = round(en_t - st_t, 3)
        s_copy["audio_duration_sec"] = s_copy["duration"]
        aligned.append(s_copy)
    return aligned


def _synthesize_continuous_voiceover(
    scenes: List[Dict[str, Any]],
    scene_texts: List[str],
    voice: str,
    final_audio_path: Path,
    rate: str = "+17%",
    pitch: str = "+3Hz",
    run_tag: str = "",
    breath_sec: float = 0.05,
    vocal_eq: bool = True,
) -> Optional[Tuple[Path, List[Dict[str, Any]], List[Dict[str, Any]]]]:
    """Synthesize conversational per-scene Edge-TTS segments with tight breath trims and studio vocal EQ so voice stays punchy AND aligned 100% with every scene."""
    from concurrent.futures import ThreadPoolExecutor

    clean_voice = str(voice or DEFAULT_VOICE).replace("edge:", "").split("|", 1)[0].strip() or DEFAULT_VOICE
    n = len(scenes)
    fallback_lang = "hi" if "hi-in-" in clean_voice.lower() else ("mr" if "mr-in-" in clean_voice.lower() else "en")
    chunk_paths: List[Path] = [OUTPUT_DIR / f"voice_flow_{run_tag}_{idx:02d}.mp3" for idx in range(n)]
    tail_pause = max(0.03, min(0.18, float(breath_sec)))

    def _synth_scene_flow(idx: int) -> Tuple[int, bool]:
        txt = re.sub(r"\s+", " ", re.sub(r"\[pause\]", ", ", str(scene_texts[idx] or ""), flags=re.IGNORECASE)).strip()
        if idx < n - 1 and txt.endswith((".", "।")):
            txt = txt[:-1] + ","
        cp = chunk_paths[idx]
        cleaned = _clean_tts_text(txt, preserve_pauses=False, voice=clean_voice)
        if not cleaned:
            return idx, False
        ok = False
        try:
            ok = bool(asyncio.run(_edge_tts_save_with_retry(
                cleaned, clean_voice, cp, rate=rate, pitch=pitch, min_bytes=900,
            )))
        except Exception:
            ok = False
        if not ok:
            ok = bool(_google_tts_fallback(txt, cp, fallback_lang))
        if not ok or not cp.exists() or cp.stat().st_size < 700:
            return idx, False
        # Trim dead Edge-TTS silence tightly while keeping natural creator breath pacing
        _trim_tts_edge_silence(cp, keep_start_sec=0.02, keep_tail_sec=tail_pause if idx < n - 1 else max(0.10, tail_pause))
        return idx, True

    try:
        results = []
        if n > 1:
            with ThreadPoolExecutor(max_workers=min(4, n)) as ex:
                results = list(ex.map(_synth_scene_flow, range(n)))
        else:
            results = [_synth_scene_flow(0)]
        if not results or not all(ok for _, ok in results):
            return None

        # Measure each scene's EXACT rendered audio duration before concatenating
        raw_durs = [max(0.25, float(get_audio_duration(cp) or 0.0)) for cp in chunk_paths]

        concat_cmd = [str(FFMPEG_EXE), "-y"]
        norm_parts, seq_labels = [], []
        for idx, cp in enumerate(chunk_paths):
            concat_cmd.extend(["-i", str(cp.resolve())])
            norm_parts.append(f"[{idx}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[s{idx}]")
            seq_labels.append(f"[s{idx}]")
        post_chain = _STUDIO_VOCAL_EQ_CHAIN if vocal_eq else "highpass=f=70,alimiter=limit=0.92"
        filter_expr = (
            ";".join(norm_parts) + ";" + "".join(seq_labels)
            + f"concat=n={len(chunk_paths)}:v=0:a=1[raw];[raw]{post_chain}[a]"
        )
        concat_cmd.extend(["-filter_complex", filter_expr, "-map", "[a]", "-c:a", "libmp3lame", "-b:a", "192k", str(final_audio_path.resolve())])
        res = subprocess.run(concat_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res.returncode != 0 and vocal_eq:
            fallback_expr = (
                ";".join(norm_parts) + ";" + "".join(seq_labels)
                + f"concat=n={len(chunk_paths)}:v=0:a=1[raw];[raw]highpass=f=70,alimiter=limit=0.92[a]"
            )
            concat_cmd[-6] = fallback_expr
            res = subprocess.run(concat_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res.returncode != 0 or not final_audio_path.exists() or final_audio_path.stat().st_size < 1000:
            return None

        total_audio_duration = float(get_audio_duration(final_audio_path) or 0.0)
        if total_audio_duration <= 0.2:
            total_audio_duration = sum(raw_durs)

        # Scale slightly ONLY for MP3 encoder framing discrepancy (never shifting scene cuts away from voice)
        dur_sum = max(0.25, sum(raw_durs))
        scale_f = total_audio_duration / dur_sum if 0.85 <= (total_audio_duration / dur_sum) <= 1.15 else 1.0
        scenes_with_timestamps: List[Dict[str, Any]] = []
        cursor = 0.0
        for i, sc in enumerate(scenes):
            dur = round(max(0.25, raw_durs[i] * scale_f), 3)
            en_t = round(total_audio_duration, 3) if i == n - 1 else round(cursor + dur, 3)
            dur_actual = round(max(0.25, en_t - cursor), 3)
            s_copy = dict(sc)
            s_copy["start_time"] = round(cursor, 3)
            s_copy["end_time"] = round(cursor + dur_actual, 3)
            s_copy["duration"] = dur_actual
            s_copy["audio_duration_sec"] = dur_actual
            scenes_with_timestamps.append(s_copy)
            cursor += dur_actual

        hint_texts = [(sc.get("narration_hinglish") or sc.get("narration") or "").strip() for sc in scenes_with_timestamps]
        combined_prompt = re.sub(r"\[pause\]", " ", " ".join(hint_texts), flags=re.IGNORECASE)[:750]
        try:
            word_timestamps = _extract_word_timestamps(final_audio_path, prompt_hint=combined_prompt)
        except Exception as e:
            print(f"[Voice] Continuous Whisper notice ({e}), using scene-exact timestamps...")
            word_timestamps = []

        expected_cnt = sum(len(re.sub(r"\[pause\]", " ", (sc.get("narration_hinglish") or sc.get("narration") or ""), flags=re.IGNORECASE).split()) for sc in scenes_with_timestamps)
        if len(word_timestamps) < max(3, int(expected_cnt * 0.55)):
            word_timestamps = _generate_fallback_word_timestamps(scenes_with_timestamps)
        else:
            healed_words: List[Dict[str, Any]] = []
            for sc in scenes_with_timestamps:
                st_t = float(sc.get("start_time", 0.0))
                en_t = float(sc.get("end_time", 0.0))
                sc_script = re.sub(r"\[pause\]", " ", (sc.get("narration_hinglish") or sc.get("narration") or ""), flags=re.IGNORECASE).strip()
                sc_exp = len([w for w in sc_script.split() if any(ch.isalnum() for ch in w)])
                sc_ws = [w for w in word_timestamps if st_t - 0.12 <= float(w.get("start", 0.0)) < en_t - 0.02]
                if sc_exp >= 4 and len(sc_ws) < int(sc_exp * 0.58):
                    healed_words.extend(_generate_fallback_word_timestamps([sc]))
                else:
                    healed_words.extend(sc_ws)
            if len(healed_words) >= len(word_timestamps):
                word_timestamps = healed_words

        from core.subtitles import normalize_hinglish_subtitle_words
        word_timestamps = normalize_hinglish_subtitle_words(word_timestamps, aligned_scenes=scenes_with_timestamps)
        return final_audio_path, word_timestamps, scenes_with_timestamps
    finally:
        for cp in chunk_paths:
            try:
                if cp.exists():
                    cp.unlink()
            except Exception:
                pass


def preview_edge_voice_sample(
    text: str,
    voice: str,
    rate: str = "+17%",
    pitch: str = "+3Hz",
    vocal_eq: bool = True,
) -> Optional[Path]:
    """Generate a quick cached 1-clip Edge-TTS sample so creators can audition voice delivery live."""
    clean_voice = str(voice or DEFAULT_VOICE).replace("dual:", "").split("+", 1)[0].replace("edge:", "").split("|", 1)[0].strip() or DEFAULT_VOICE
    sample_txt = _clean_tts_text(str(text or "").strip(), preserve_pauses=False, voice=clean_voice)
    if not sample_txt:
        return None
    digest = hashlib.sha1(f"{clean_voice}|{rate}|{pitch}|{int(vocal_eq)}|{sample_txt}".encode("utf-8")).hexdigest()[:12]
    out_mp3 = VOICE_CACHE_DIR / f"sample_{digest}.mp3"
    if out_mp3.exists() and out_mp3.stat().st_size >= 900:
        return out_mp3
    raw_mp3 = VOICE_CACHE_DIR / f"raw_{digest}.mp3"
    try:
        ok = bool(asyncio.run(_edge_tts_save_with_retry(sample_txt, clean_voice, raw_mp3, rate=rate, pitch=pitch, min_bytes=700)))
    except Exception:
        ok = False
    if not ok or not raw_mp3.exists():
        return None
    _trim_tts_edge_silence(raw_mp3, keep_start_sec=0.02, keep_tail_sec=0.08)
    if vocal_eq:
        res = subprocess.run(
            [str(FFMPEG_EXE), "-y", "-i", str(raw_mp3.resolve()), "-af", _STUDIO_VOCAL_EQ_CHAIN, "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3.resolve())],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15,
        )
        if res.returncode == 0 and out_mp3.exists() and out_mp3.stat().st_size >= 700:
            try:
                raw_mp3.unlink()
            except Exception:
                pass
            return out_mp3
    try:
        shutil.move(str(raw_mp3), str(out_mp3))
    except Exception:
        return raw_mp3 if raw_mp3.exists() else None
    return out_mp3 if out_mp3.exists() else None


def generate_voiceover(
    scenes: List[Dict[str, Any]],
    voice: str = DEFAULT_VOICE,
    elevenlabs_model: str = DEFAULT_ELEVENLABS_MODEL,
    tone: str = DEFAULT_TONE_KEY,
    allow_elevenlabs: bool = True,
    mood_arc: str = "",
    allow_secret_whisper: bool = True,
    continuous_flow: bool = False,
    conversational_rate: str = "",
    voice_pitch: str = "",
    voice_breath_sec: float = 0.05,
    vocal_eq: bool = True,
) -> Tuple[Path, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Synthesizes each scene's voiceover individually to guarantee 100% exact timing
    match between spoken narration and on-screen visuals.
    Supports both ElevenLabs AI Voices and Microsoft Edge-TTS with caching.
    
    Returns:
        (audio_file_path, word_timestamps, scenes_with_exact_timestamps)
    """
    scene_audio_paths = []
    scene_texts = []
    
    run_tag = uuid.uuid4().hex[:8]
    _v_low = str(voice or "").lower()
    _is_latin_only_voice = (
        ("en-in-" in _v_low or "en-us-" in _v_low or "en-gb-" in _v_low)
        and "multilingual" not in _v_low
    )
    for i, sc in enumerate(scenes):
        sc_text = sc.get("narration", "").strip()
        if _is_latin_only_voice and re.search(r"[\u0900-\u097F]", sc_text):
            hing = str(sc.get("narration_hinglish") or "").strip()
            if hing and not re.search(r"[\u0900-\u097F]", hing):
                sc_text = hing
        if not sc_text:
            sc_text = sc.get("visual_data", {}).get("title", f"Scene {i + 1}")
        scene_texts.append(sc_text)
        sc_path = OUTPUT_DIR / f"scene_{i + 1:02d}_voice_{run_tag}.mp3"
        scene_audio_paths.append(sc_path)

    # 1. Synthesize all scene voiceovers concurrently for 3x-4x speedup (sequential only when ElevenLabs quota requires)
    _mood_allowed = set(get_allowed_moods(mood_arc, allow_secret_whisper)) if mood_arc else set()
    _is_plain_edge = (
        not str(voice).startswith("elevenlabs:")
        and not str(voice).startswith("dual:")
        and not is_dual_tone(tone)
    )
    if continuous_flow and _is_plain_edge and len(scenes) >= 2:
        flow_audio = OUTPUT_DIR / f"reel_voiceover_{run_tag}.mp3"
        flow_res = _synthesize_continuous_voiceover(
            scenes,
            scene_texts,
            voice=voice,
            final_audio_path=flow_audio,
            rate=str(conversational_rate or "+17%"),
            pitch=str(voice_pitch or "+3Hz"),
            run_tag=run_tag,
            breath_sec=float(voice_breath_sec),
            vocal_eq=bool(vocal_eq),
        )
        if flow_res is not None:
            return flow_res

    def _synth_one(idx_item):
        i, sc, text, p = idx_item
        sc_tone = resolve_effective_tone(tone, scene_tone=sc.get("scene_tone"), role=sc.get("role"), idx=i)
        scene_mood = str(sc.get("mood") or "normal").strip().lower()
        # Dynamic mood prosody path (Edge-TTS only, non-normal moods) with safe fallback to the standard path
        if _is_plain_edge and mood_arc and scene_mood != "normal" and scene_mood in _mood_allowed:
            clean_voice = str(voice).replace("edge:", "").split("|", 1)[0].strip()
            if synthesize_mood_segment(
                text, p, voice=clean_voice, mood=scene_mood,
                preset=mood_arc, allow_secret_whisper=allow_secret_whisper,
            ):
                _ensure_valid_audio(p)
                return i, []
        spans = _synthesize_single_scene(
            text, p, voice=voice, elevenlabs_model=elevenlabs_model,
            tone=sc_tone, allow_elevenlabs=allow_elevenlabs, dialogue=sc.get("dialogue"),
            scene_idx=i, mood=scene_mood,
        )
        _ensure_valid_audio(p)
        # Add brief 180ms opening breath on Scene 0 so Beat-0 hook SFX never clips syllable 1, plus tail pause
        try:
            _pad_lead = 0.15 if i == 0 else 0.0
            _pad_tail = 0.0
            _vd_sc = sc.get("visual_data") or {}
            _is_mcq_q = (
                str(sc.get("visual_type") or "") == "v41_mock_interview_4k"
                and int(_vd_sc.get("_beat_idx", -1)) == 0
                and str((_vd_sc.get("card") or {}).get("answer_mode") or "").lower() == "mcq"
            )
            if _is_mcq_q:
                _pad_tail = 1.8
            elif i < len(scenes) - 1:
                if str(sc.get("visual_type") or "") == "v41_mock_interview_4k":
                    _pad_tail = 0.36 if i % 2 == 0 else 0.26
                elif str(voice).startswith("dual:") or is_dual_tone(sc_tone):
                    _pad_tail = 0.26
                elif _is_plain_edge or bool(sc_tone):
                    _pad_tail = 0.18
            if (_pad_lead >= 0.10 or _pad_tail >= 0.15) and p.exists() and p.stat().st_size > 400:
                _pad_tmp = p.with_suffix(".pad.mp3")
                _p_filt = []
                if _pad_lead >= 0.10:
                    _lead_ms = int(round(_pad_lead * 1000))
                    _p_filt.append(f"adelay={_lead_ms}|{_lead_ms}")
                if _pad_tail >= 0.15:
                    _p_filt.append(f"apad=pad_dur={_pad_tail:.2f}")
                _pr = subprocess.run(
                    [str(FFMPEG_EXE), "-y", "-i", str(p.resolve()), "-af", ",".join(_p_filt), "-c:a", "libmp3lame", "-b:a", "192k", str(_pad_tmp.resolve())],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20,
                )
                if _pr.returncode == 0 and _pad_tmp.exists() and _pad_tmp.stat().st_size > 400:
                    shutil.move(str(_pad_tmp), str(p))
                elif _pad_tmp.exists():
                    _pad_tmp.unlink()
        except Exception:
            pass
        return i, (spans or [])

    use_el_serial = allow_elevenlabs and voice.startswith("elevenlabs:")
    items = list(enumerate(zip(scenes, scene_texts, scene_audio_paths)))
    packed = [(i, sc, txt, p) for i, (sc, txt, p) in items]
    scene_dialogue_spans: List[List[Dict[str, Any]]] = [[] for _ in scenes]
    if not use_el_serial and len(packed) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(4, len(packed))) as ex:
            for i, spans in ex.map(_synth_one, packed):
                scene_dialogue_spans[i] = spans
    else:
        for pk in packed:
            i, spans = _synth_one(pk)
            scene_dialogue_spans[i] = spans

    # 2. Measure exact duration of each scene's audio (never inflate short audio so subsequent scenes stay 100% synced)
    scene_durations = []
    for p in scene_audio_paths:
        d_val = get_audio_duration(p)
        scene_durations.append(d_val if d_val > 0.05 else 1.5)

    # 3. Concatenate scene audios cleanly (uniform 44.1kHz stereo format, zero single-pass loudnorm pumping)
    final_audio_path = OUTPUT_DIR / f"reel_voiceover_{run_tag}.mp3"
    concat_cmd = [str(FFMPEG_EXE), "-y"]
    norm_parts = []
    seq_labels = []
    for i, p in enumerate(scene_audio_paths):
        concat_cmd.extend(["-i", str(p.resolve())])
        norm_parts.append(f"[{i}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[s{i}]")
        seq_labels.append(f"[s{i}]")
    filter_expr = (
        ";".join(norm_parts)
        + ";"
        + "".join(seq_labels)
        + f"concat=n={len(scene_audio_paths)}:v=0:a=1[raw];[raw]highpass=f=70,alimiter=limit=0.92[a]"
    )
    concat_cmd.extend(["-filter_complex", filter_expr, "-map", "[a]", "-c:a", "libmp3lame", "-b:a", "192k", str(final_audio_path.resolve())])

    res_concat = subprocess.run(concat_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res_concat.returncode != 0 or not final_audio_path.exists() or final_audio_path.stat().st_size < 1000:
        fallback_cmd = [str(FFMPEG_EXE), "-y"]
        for p in scene_audio_paths:
            fallback_cmd.extend(["-i", str(p.resolve())])
        fb_expr = "".join(f"[{i}:a]" for i in range(len(scene_audio_paths))) + f"concat=n={len(scene_audio_paths)}:v=0:a=1[a]"
        fallback_cmd.extend(["-filter_complex", fb_expr, "-map", "[a]", "-c:a", "libmp3lame", "-b:a", "192k", str(final_audio_path.resolve())])
        subprocess.run(fallback_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    total_audio_duration = get_audio_duration(final_audio_path)
    if total_audio_duration <= 0:
        total_audio_duration = sum(scene_durations)

    # 4. Compute exact scene timestamps
    scenes_with_timestamps = []
    cur_time = 0.0
    for i, sc in enumerate(scenes):
        dur = scene_durations[i]
        s_start = cur_time
        s_end = cur_time + dur
        
        # Ensure the last scene aligns exactly with total audio
        if i == len(scenes) - 1:
            s_end = max(s_end, total_audio_duration)
            dur = s_end - s_start
            
        s_copy = dict(sc)
        s_copy["start_time"] = round(s_start, 3)
        s_copy["end_time"] = round(s_end, 3)
        s_copy["duration"] = round(dur, 3)
        if i < len(scene_dialogue_spans) and scene_dialogue_spans[i]:
            s_copy["dialogue_spans"] = scene_dialogue_spans[i]
        scenes_with_timestamps.append(s_copy)
        cur_time = s_end

    # 5. Extract Word Timestamps via Groq Whisper for karaoke subtitles
    # Pass Roman Hinglish/English script excerpt as prompt hint so captions stay crisp Roman Hinglish & tech spellings
    hint_texts = [
        (sc.get("narration_hinglish") or sc.get("narration") or "").strip()
        for sc in scenes_with_timestamps
    ]
    combined_prompt = re.sub(r'\[pause\]', ' ', " ".join(hint_texts), flags=re.IGNORECASE)[:750]
    word_timestamps = []
    try:
        word_timestamps = _extract_word_timestamps(final_audio_path, prompt_hint=combined_prompt)
    except Exception as e:
        print(f"[Voice] Groq Whisper extraction notice ({e}), generating robust fallback timestamps...")
        word_timestamps = []

    expected_word_cnt = sum(len(re.sub(r'\[pause\]', ' ', (sc.get("narration_hinglish") or sc.get("narration") or ""), flags=re.IGNORECASE).split()) for sc in scenes_with_timestamps)
    if len(word_timestamps) < max(3, int(expected_word_cnt * 0.58)):
        print(f"[Voice] Whisper alignment incomplete ({len(word_timestamps)}/{expected_word_cnt}), using scene-exact word alignment...")
        word_timestamps = _generate_fallback_word_timestamps(scenes_with_timestamps)
    else:
        # Per-scene completeness guard: if Whisper dropped >42% words in any specific scene, heal that scene cleanly
        healed_words: List[Dict[str, Any]] = []
        for sc in scenes_with_timestamps:
            st_t = float(sc.get("start_time", 0.0))
            en_t = float(sc.get("end_time", 0.0))
            sc_script = re.sub(r'\[pause\]', ' ', (sc.get("narration_hinglish") or sc.get("narration") or ""), flags=re.IGNORECASE).strip()
            sc_exp = len([w for w in sc_script.split() if any(ch.isalnum() for ch in w)])
            sc_ws = [w for w in word_timestamps if st_t - 0.12 <= float(w.get("start", 0.0)) < en_t - 0.02]
            if sc_exp >= 4 and len(sc_ws) < int(sc_exp * 0.58):
                healed_words.extend(_generate_fallback_word_timestamps([sc]))
            else:
                healed_words.extend(sc_ws)
        if len(healed_words) >= len(word_timestamps):
            word_timestamps = healed_words

    from core.subtitles import normalize_hinglish_subtitle_words
    word_timestamps = normalize_hinglish_subtitle_words(word_timestamps, aligned_scenes=scenes_with_timestamps)

    # Cleanup individual scene MP3 files
    for p in scene_audio_paths:
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass

    return final_audio_path, word_timestamps, scenes_with_timestamps

def _extract_word_timestamps(audio_path: Path, prompt_hint: str = "") -> List[Dict[str, Any]]:
    """Calls Groq Whisper Large v3 to get microsecond word-level timestamps with script vocabulary hint."""
    # Resolve at call time so a key pasted into the Streamlit session is
    # available even though this module was imported before the widget ran.
    from core import config as runtime_config
    groq_key = str(getattr(runtime_config, "GROQ_API_KEY", "") or GROQ_API_KEY or "").strip()
    if not groq_key:
        raise ValueError("GROQ_API_KEY is required for word timestamp alignment.")
    
    client = Groq(api_key=groq_key)
    with open(audio_path, "rb") as file:
        req_kwargs = {
            "file": (audio_path.name, file.read()),
            "model": "whisper-large-v3",
            "response_format": "verbose_json",
            "timestamp_granularities": ["word"],
        }
        if prompt_hint.strip():
            req_kwargs["prompt"] = prompt_hint.strip()
        transcription = client.audio.transcriptions.create(**req_kwargs)
    
    words = []
    if hasattr(transcription, "words") and transcription.words:
        for w in transcription.words:
            if isinstance(w, dict):
                words.append({
                    "word": str(w.get("word", "")).strip(),
                    "start": round(float(w.get("start", 0)), 3),
                    "end": round(float(w.get("end", 0)), 3)
                })
            else:
                words.append({
                    "word": str(getattr(w, "word", "")).strip(),
                    "start": round(float(getattr(w, "start", 0)), 3),
                    "end": round(float(getattr(w, "end", 0)), 3)
                })
    return [w for w in words if w["word"]]

def _generate_fallback_word_timestamps(scenes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Fallback word timing generator that guarantees words match their exact scene
    boundaries if Groq API is temporarily unreachable.
    """
    from core.subtitles import devanagari_word_to_hinglish, _extract_scene_roman_vocab
    all_words = []
    for sc in scenes:
        raw_script = sc.get("narration_hinglish") or sc.get("narration") or ""
        narration = re.sub(r'\[pause\]', ' ', raw_script, flags=re.IGNORECASE).strip()
        vocab = _extract_scene_roman_vocab(sc)
        words = [devanagari_word_to_hinglish(w, scene_vocab=vocab) for w in narration.split()]
        words = [w for w in words if w]
        if not words:
            continue
        sc_start = sc.get("start_time", 0.0)
        sc_dur = sc.get("duration", 5.0)
        time_per_word = sc_dur / max(1, len(words))
        
        for idx, w in enumerate(words):
            w_start = sc_start + (idx * time_per_word)
            w_end = w_start + (time_per_word * 0.95)
            all_words.append({
                "word": w.strip(),
                "start": round(w_start, 3),
                "end": round(w_end, 3)
            })
    return all_words
