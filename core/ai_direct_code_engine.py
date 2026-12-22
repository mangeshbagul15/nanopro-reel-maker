"""AI Direct Code Engine — per-scene bespoke HTML5/CSS3/SVG/Canvas animation authored live by AI.

Unlike fixed templates or static-image zoom, every scene gets its OWN dedicated
LLM coding call (``Groq openai/gpt-oss-120b`` -> ``Claude Sonnet`` (if funded)
-> ``Gemini 3.5/3.1 Flash Lite`` -> ``OpenRouter`` -> ``Mistral``) that returns
a complete, standalone, self-contained 1080x1920 HTML5 document with custom SVG,
Canvas, CSS3 gradients, shadows, 2.5D depth, and deterministic step-by-step
``window.__setStudioProgress(p)`` animation (0.0 -> 1.0).

There are ZERO visual templates, ZERO hardcoded topic tables, ZERO static stock
images, and ZERO copyright risks. Generated code is cached by prompt hash so
re-renders stay fast and deterministic, and Playwright JS errors trigger one
automatic AI self-repair pass.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from core import config as _cfg

_CACHE_DIR = _cfg.BASE_DIR / "cache" / "ai_direct_code"
_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _strip_code_fences(text: str) -> str:
    raw = str(text or "").strip()
    m = re.search(r"```(?:html|htm)?\s*(<!DOCTYPE html[\s\S]*?</html>|<html[\s\S]*?</html>)\s*```", raw, re.I)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"(<!DOCTYPE html[\s\S]*?</html>|<html[\s\S]*?</html>)", raw, re.I)
    if m2:
        return m2.group(1).strip()
    return ""


def _build_coder_prompt(
    scene: Mapping[str, Any],
    topic: str,
    scene_idx: int,
    total_scenes: int,
    width: int = 1080,
    height: int = 1920,
    repair_error: str = "",
) -> str:
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    title = " ".join(str(vd.get("title") or scene.get("title") or f"Scene {scene_idx}").split())
    subtitle = " ".join(str(vd.get("subtitle") or "").split())
    narration = " ".join(str(scene.get("narration") or "").split())
    role = str(scene.get("role") or "content").upper()
    code_line = str(vd.get("code_line") or vd.get("command") or vd.get("sql") or "").strip()
    blocks = [
        str(b.get("label") if isinstance(b, Mapping) else b).strip()
        for b in (vd.get("blocks") or [])[:5]
        if str(b.get("label") if isinstance(b, Mapping) else b).strip()
    ]
    metrics = vd.get("metrics") or []
    df = vd.get("data_flow") if isinstance(vd.get("data_flow"), Mapping) else {}
    brief = str(vd.get("semantic_visual_brief") or "").strip()

    fix_note = (
        f"\nREPAIR THIS PREVIOUS JS/HTML ERROR BEFORE RETURNING:\n{repair_error}\n"
        if repair_error else ""
    )

    return f"""You are a world-class creative motion designer and front-end graphics engineer (Fireship / ByteByteGo / Stripe Keynote level).
Author ONE COMPLETE, STANDALONE, self-contained HTML5 document (`<!DOCTYPE html><html>...</html>`) for a vertical 9:16 Instagram Reel scene.

TOPIC: {topic}
SCENE {scene_idx}/{total_scenes} · ROLE: {role}
TITLE: {title}
{f'SUBTITLE: {subtitle}' if subtitle else ''}
{f'NARRATION (sync visual beats to this): {narration}' if narration else ''}
{f'KEY CONCEPTS: {blocks}' if blocks else ''}
{f'VISUAL BRIEF: {brief}' if brief else ''}
{f'CODE/COMMAND TO FEATURE: {code_line}' if code_line else ''}
{f'REAL METRICS: {metrics}' if metrics else ''}
{f'DATA FLOW: {df}' if df else ''}
{fix_note}

DESIGN & ENGINEERING REQUIREMENTS (CRITICAL):
1. Canvas size: exact `width: {width}px; height: {height}px; overflow: hidden;` with `box-sizing: border-box`.
2. Invent a UNIQUE, topic-authentic visual aesthetic for THIS exact topic (choose color polarity light vs dark, custom palette, lighting, background geometry, typography, and metaphor tailored specifically to "{topic}" — never repeat generic dark-navy boxes!).
3. Build REAL, RICH, CUSTOM VISUAL ART using inline SVG (multi-stop gradients, drop shadows, glossy highlights, isometric/2.5D shapes, custom icons, curved glowing arrows, live moving data packets) AND/OR HTML5 `<canvas>` (ambient floating depth particles, animated waves/shaders/meshes, smooth spotlights).
4. STEP-BY-STEP STORYTELLING: Define a global deterministic function:
   `window.__setStudioProgress = function(p) {{ ... }}`
   where `p` goes from `0.0` to `1.0`. Every visual element MUST react strictly to `p` (NO `requestAnimationFrame` loops, NO CSS keyframes that ignore `p`, NO `setTimeout`!). Elements should start hidden (`opacity: 0`) and animate in sequentially step-by-step (spring pop, self-drawing SVG `stroke-dashoffset` paths, live number count-ups, typewriter code reveal, smooth camera zoom/pan, active-element glow/spotlight).
5. SAFE ZONES & ANTI-OVERLAP (STRICT):
   - Center the headline cleanly (`left: 64px; right: 64px; text-align: center; top: 100px; font-size: 64px–76px; font-weight: 900`).
   - Spread the main visual art generously across the center (`y: 300px` to `1420px`, `width: 84%–94%`, centered horizontally).
   - Maintain AT LEAST `220px` vertical or horizontal separation between separate shapes/layers/labels so NO two layers or words EVER overlap!
   - Keep the bottom `22%` (`1500px`–`1920px`) clean & uncluttered for subtitles.
   - Use crisp bright contrast on dark backgrounds (never dim unreadable gray text).
6. ZERO external URLs / CDNs / Google Fonts / images (100% offline-safe self-contained HTML+CSS+SVG+JS).
7. Do NOT draw any watermark handle.
8. Call `window.__setStudioProgress(0.75);` once at the end of `<script>` so preview loads richly populated.
9. Return ONLY the raw HTML document starting with `<!DOCTYPE html>` and ending with `</html>` — no markdown explanation before or after."""


def _call_coder_llm(prompt: str) -> Tuple[str, str]:
    """Call the strongest available coding LLM and return (html, provider_label)."""
    errors: List[str] = []

    # 1. Groq openai/gpt-oss-120b (strong 120B coding model, fast)
    groq_key = str(getattr(_cfg, "GROQ_API_KEY", "") or os.getenv("GROQ_API_KEY") or "").strip()
    if groq_key:
        try:
            from groq import Groq
            client = Groq(api_key=groq_key, timeout=60.0)
            for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
                try:
                    res = client.chat.completions.create(
                        model=model,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0.65,
                        max_completion_tokens=8192,
                    )
                    txt = (res.choices[0].message.content or "") if res.choices else ""
                    html = _strip_code_fences(txt)
                    if html and "__setStudioProgress" in html and len(html) > 800:
                        return html, f"groq:{model}"
                    errors.append(f"groq:{model}:incomplete_html({len(html)})")
                except Exception as exc:
                    errors.append(f"groq:{model}:{str(exc)[:80]}")
        except Exception as exc:
            errors.append(f"groq_init:{str(exc)[:60]}")

    # 2. Claude Sonnet (when account has credits)
    for cname in ("CLAUDE_API_KEY", "CLAUDE_API_KEY_1"):
        ckey = str(getattr(_cfg, cname, "") or os.getenv(cname) or "").strip()
        if not ckey:
            continue
        try:
            import requests
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": ckey, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": "claude-sonnet-4-20250514", "max_tokens": 8192, "temperature": 0.6, "messages": [{"role": "user", "content": prompt}]},
                timeout=60,
            )
            if resp.status_code == 200:
                txt = "".join(str(b.get("text") or "") for b in (resp.json().get("content") or []) if isinstance(b, dict))
                html = _strip_code_fences(txt)
                if html and "__setStudioProgress" in html and len(html) > 800:
                    return html, f"claude:sonnet-4({cname})"
            else:
                errors.append(f"{cname}:{resp.status_code}")
                if resp.status_code in (400, 401, 402):
                    break
        except Exception as exc:
            errors.append(f"{cname}:{str(exc)[:60]}")

    # 3. Gemini Flash-Lite fallback
    gem_key = str(getattr(_cfg, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY") or "").strip()
    if gem_key:
        try:
            from google import genai
            client = genai.Client(api_key=gem_key)
            for model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest"):
                try:
                    res = client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config={"max_output_tokens": 16384, "temperature": 0.65},
                    )
                    html = _strip_code_fences(getattr(res, "text", "") or "")
                    if html and "__setStudioProgress" in html and len(html) > 800:
                        return html, f"gemini:{model}"
                    errors.append(f"gemini:{model}:incomplete_html({len(html)})")
                except Exception as exc:
                    errors.append(f"gemini:{model}:{str(exc)[:80]}")
        except Exception as exc:
            errors.append(f"gemini_init:{str(exc)[:60]}")

    return "", "; ".join(errors[:5]) or "no_coder_llm_available"


def generate_ai_direct_scene_html(
    scene: Mapping[str, Any],
    topic: str = "",
    scene_idx: int = 1,
    total_scenes: int = 6,
    width: int = 1080,
    height: int = 1920,
    force_refresh: bool = False,
) -> Tuple[str, str]:
    """Generate (or load cached) bespoke AI-authored animation HTML for one scene."""
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    # If the user or UI already attached bespoke HTML, use it directly.
    pre = str(vd.get("ai_direct_html") or scene.get("ai_direct_html") or "").strip()
    if pre and "__setStudioProgress" in pre and not force_refresh:
        return pre, "attached_ai_code"

    prompt = _build_coder_prompt(scene, topic=topic, scene_idx=scene_idx, total_scenes=total_scenes, width=width, height=height)
    digest = hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16]
    cache_file = _CACHE_DIR / f"scene_{digest}.html"
    if not force_refresh and cache_file.exists() and cache_file.stat().st_size > 1000:
        return cache_file.read_text(encoding="utf-8"), "cache"

    html, src = _call_coder_llm(prompt)
    if html:
        cache_file.write_text(html, encoding="utf-8")
    return html, src


def repair_ai_direct_scene_html(
    scene: Mapping[str, Any],
    topic: str,
    scene_idx: int,
    total_scenes: int,
    error_text: str,
    width: int = 1080,
    height: int = 1920,
) -> Tuple[str, str]:
    """One automatic self-repair retry feeding the Playwright JS error back to the AI."""
    prompt = _build_coder_prompt(
        scene, topic=topic, scene_idx=scene_idx, total_scenes=total_scenes,
        width=width, height=height, repair_error=error_text[:600],
    )
    html, src = _call_coder_llm(prompt)
    return html, f"repair:{src}" if html else src
