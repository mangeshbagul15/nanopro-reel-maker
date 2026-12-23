"""NanoPro AI Creator Suite — 4 high-impact creator upgrades:

1. **AI Hook Scorer** (``score_and_select_best_hook``):
   Generates & scores 3 viral opening hooks (1-10 retention score, angle,
   reason, and crisp 3-5 word ``cover_headline``) and picks the winner.
2. **AI Pronunciation Fixer (Pre-TTS)** (``build_ai_pronunciation_map``):
   Finds tricky tech acronyms/CamelCase/CLI tokens in the script and produces
   a topic-specific Devanagari phonetic dictionary applied before Edge-TTS.
3. **AI Pacing & B-Roll Cut Director** (``plan_pacing_broll_cuts`` +
   ``apply_broll_cuts_to_frame_dir``):
   Splits any long scene (>= 6.0s) into 2 crisp camera cuts (Wide establishing
   -> smooth zoom-in punch on code/active node/key zone), directly applied to
   rendered frames (works for both Playwright 2.5D & Blender 5.3 EEVEE!).
4. **AI Visual Critic (Gemini Vision QA)** (``critique_scene_frame_with_vision``):
   Inspects a rendered frame image for overlap, blankness, clipping, tiny text,
   or low contrast (0-100 score + concrete ``fix_instruction`` for self-repair).
5. **AI Auto Cover Thumbnail Generator** (``generate_cover_thumbnail``):
   Composites a high-CTR 1080x1920 vertical cover thumbnail JPEG directly from
   the best rendered hero frame + dark vignette + big hook headline + badge.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

# ---------------------------------------------------------------------------
# Shared JSON parser helper
# ---------------------------------------------------------------------------

def _parse_json_dict(raw: str) -> Optional[Dict[str, Any]]:
    txt = str(raw or "").strip()
    if not txt:
        return None
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.IGNORECASE | re.DOTALL).strip()
    s, e = txt.find("{"), txt.rfind("}")
    if s == -1 or e <= s:
        return None
    try:
        obj = json.loads(txt[s : e + 1])
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for fp in candidates:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# 1. AI Hook Scorer
# ---------------------------------------------------------------------------

def _default_cover_headline(topic: str, hook_text: str = "") -> str:
    src = str(topic or hook_text or "Tech Deep Dive").strip()
    src = re.sub(r"[—–\-:|]+", " ", src)
    words = [w for w in src.split() if len(w) >= 2 and w.lower() not in {"the", "and", "for", "with", "how", "what", "why", "into", "from"}]
    return " ".join(words[:4]).upper() or "TECH DEEP DIVE"


def score_and_select_best_hook(
    topic: str,
    current_hook: str = "",
    *,
    language: str = "Hinglish",
    llm_complete_fn: Optional[Callable[..., str]] = None,
) -> Dict[str, Any]:
    """Generate 3 viral opening hooks, score each 1-10 for 3s retention, and return the winner."""
    fallback_headline = _default_cover_headline(topic, current_hook)
    fallback_res = {
        "source": "heuristic",
        "winner": {
            "text": str(current_hook or f"Wait — {topic} ka sabse bada mistake mat karna!").strip(),
            "angle": "Current Hook",
            "retention_score": 7.5,
            "reason": "Direct opener retained (no live LLM provider).",
            "cover_headline": fallback_headline,
        },
        "options": [
            {
                "text": str(current_hook or f"Wait — {topic} ka sabse bada mistake mat karna!").strip(),
                "angle": "Current Hook",
                "retention_score": 7.5,
                "reason": "Direct opener retained.",
                "cover_headline": fallback_headline,
            }
        ],
    }
    if llm_complete_fn is None:
        return fallback_res

    prompt = (
        "You are a viral Instagram Reels & YouTube Shorts retention strategist (1M+ views tech educator).\n"
        f"TOPIC: {topic}\n"
        f"LANGUAGE: {language} (natural conversational Hinglish, punchy, NO textbook Hindi!)\n"
        + (f"CURRENT HOOK DRAFT: {current_hook}\n" if current_hook else "")
        + "Create 3 distinct, high-retention 3-second opening hooks (each 8-16 words max):\n"
        "  1) Disaster / Pain Point hook\n"
        "  2) Curiosity Gap / Secret hook\n"
        "  3) Myth-Buster / Contrarian hook\n"
        "Score each honestly 1-10 on 3s stop-scroll power and include a 3-4 word UPPERCASE English cover_headline.\n"
        "Return STRICT JSON ONLY:\n"
        '{"hooks":[{"text":"...","angle":"Disaster|Curiosity|Myth-Buster","retention_score":8.8,'
        '"reason":"...","cover_headline":"PROD DATA WIPED?"}]}\n'
    )
    try:
        raw = llm_complete_fn(prompt, temperature=0.55)
        obj = _parse_json_dict(raw)
        items = obj.get("hooks") if isinstance(obj, dict) else None
        if not isinstance(items, list) or not items:
            return fallback_res
        cleaned: List[Dict[str, Any]] = []
        for it in items[:4]:
            if not isinstance(it, Mapping):
                continue
            txt = " ".join(str(it.get("text") or "").split())
            if len(txt) < 12:
                continue
            try:
                sc = max(1.0, min(10.0, float(it.get("retention_score") or 7.5)))
            except (TypeError, ValueError):
                sc = 7.5
            ch = " ".join(str(it.get("cover_headline") or fallback_headline).upper().split())[:28]
            cleaned.append({
                "text": txt[:180],
                "angle": str(it.get("angle") or "Hook")[:24],
                "retention_score": round(sc, 1),
                "reason": " ".join(str(it.get("reason") or "").split())[:120],
                "cover_headline": ch or fallback_headline,
            })
        if not cleaned:
            return fallback_res
        cleaned.sort(key=lambda x: x["retention_score"], reverse=True)
        return {"source": "ai", "winner": cleaned[0], "options": cleaned}
    except Exception:
        return fallback_res


# ---------------------------------------------------------------------------
# 2. AI Pronunciation Fixer (Pre-TTS Devanagari Phonetics)
# ---------------------------------------------------------------------------

def extract_tricky_tech_terms(scenes: Sequence[Mapping[str, Any]], topic: str = "") -> List[str]:
    """Identify acronyms, CamelCase, hyphenated, and tech tokens Edge-TTS often mispronounces."""
    blob_parts = [str(topic or "")]
    for sc in scenes or []:
        if isinstance(sc, Mapping):
            blob_parts.append(str(sc.get("narration") or ""))
            blob_parts.append(str(sc.get("title") or ""))
    blob = " ".join(blob_parts)
    found: List[str] = []
    seen = set()
    # Match acronyms (RBAC, OOM, SCD, ACID, AML), CamelCase (CrashLoopBackOff, PgBouncer), hyphenated (AES-256, zero-copy)
    patterns = (
        r"\b[A-Z][A-Za-z]*[A-Z][A-Za-z0-9]*\b",
        r"\b[A-Z]{2,}[0-9\-]*[A-Z0-9]*\b",
        r"\b[a-z]+(?:ctl|sql|db|fs|io|ml|ai|py|js|sh|k8s)\b",
        r"\b(?:Parquet|Avro|Idempotency|Idempotent|Lineage|Snowflake|Airflow|Kafka|Kubernetes|Prometheus|Grafana|DuckDB|Polars|Pydantic|FastAPI|Terraform|Docker|Redis|Postgres|PostgreSQL|BigQuery|Databricks|Spark|Flink|ClickHouse|Trino|Iceberg|DeltaLake|Debezium|VectorDB|LangChain|LangGraph|ChromaDB|Pinecone|Embeddings|Rerank|BackOff|Shard|Sharding|Salting|Vacuum|Zorder|Undrop|Rebalance|Fail-safe)\b",
    )
    skip = {"AND", "THE", "FOR", "NOT", "BUT", "YOU", "YOUR", "ARE", "THIS", "THAT", "WITH", "FROM", "INTO", "WHEN", "WHAT", "HOW", "WHY", "YES", "ALL", "NEW", "TOP", "ONE", "TWO", "CAN", "WILL", "HAS", "HAVE", "WAS", "GET", "SET", "RUN", "USE"}
    for pat in patterns:
        for m in re.finditer(pat, blob, flags=re.IGNORECASE if "Parquet" in pat else 0):
            tok = m.group(0).strip(".,:;()[]{}'\"")
            if len(tok) < 2 or tok.upper() in skip:
                continue
            low = tok.lower()
            if low not in seen:
                seen.add(low)
                found.append(tok)
    return found[:24]


def build_ai_pronunciation_map(
    scenes: Sequence[Mapping[str, Any]],
    topic: str = "",
    *,
    llm_complete_fn: Optional[Callable[..., str]] = None,
) -> Dict[str, str]:
    """Ask AI to map tricky tech tokens to natural Devanagari phonetics for Edge-TTS Hindi/Marathi."""
    terms = extract_tricky_tech_terms(scenes, topic)
    if not terms or llm_complete_fn is None:
        return {}
    prompt = (
        "You are an expert Hindi/Marathi neural TTS phonetic engineer tuning Microsoft Edge-TTS (Madhur / Prabhat).\n"
        f"TOPIC: {topic}\n"
        f"TERMS TO PRONOUNCE NATURALLY IN DEVANAGARI: {json.dumps(terms, ensure_ascii=False)}\n"
        "Convert each term into natural spoken Devanagari phonetics (space acronyms letter-by-letter only when pronounced "
        "letter-by-letter, e.g. 'RBAC' -> 'आर बैक', 'SQL' -> 'एस क्यू एल', 'kubectl' -> 'क्यूब सी टी एल', "
        "'CrashLoopBackOff' -> 'क्रैश लूप बैक ऑफ़', 'Parquet' -> 'पारके', 'Idempotency' -> 'आइडेंपोटेंसी', "
        "'UNDROP' -> 'अनड्रॉप', 'OOMKilled' -> 'ओ ओ एम किल्ड').\n"
        'Return STRICT JSON ONLY: {"pronunciations": {"<exact_term>": "<devanagari>"}}'
    )
    try:
        raw = llm_complete_fn(prompt, temperature=0.1)
        obj = _parse_json_dict(raw)
        pm = obj.get("pronunciations") if isinstance(obj, dict) else None
        if not isinstance(pm, dict):
            return {}
        clean: Dict[str, str] = {}
        for k, v in pm.items():
            kk = str(k or "").strip()
            vv = str(v or "").strip()
            if kk and vv and re.search(r"[\u0900-\u097F]", vv):
                clean[kk] = vv
        return clean
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# 3. AI Pacing & B-Roll Cut Director
# ---------------------------------------------------------------------------

def plan_pacing_broll_cuts(
    scenes: List[Dict[str, Any]],
    topic: str = "",
    *,
    min_cut_sec: float = 6.0,
    llm_complete_fn: Optional[Callable[..., str]] = None,
) -> Dict[str, Any]:
    """Attach 2 crisp camera cuts (Wide -> Zoom-In Punch) to every scene >= ``min_cut_sec``."""
    long_scenes: List[Tuple[int, Dict[str, Any], float]] = []
    for idx, sc in enumerate(scenes):
        dur = float(sc.get("duration") or 0.0)
        if dur <= 0.0 and sc.get("end_time") is not None and sc.get("start_time") is not None:
            dur = max(0.0, float(sc["end_time"]) - float(sc["start_time"]))
        if dur >= min_cut_sec:
            long_scenes.append((idx, sc, dur))

    if not long_scenes:
        return {"cuts_added": 0, "scenes": []}

    ai_plans: Dict[int, Dict[str, Any]] = {}
    if llm_complete_fn is not None:
        brief = []
        for idx, sc, dur in long_scenes:
            vd = sc.get("visual_data") or {}
            brief.append({
                "scene_idx": idx,
                "duration_sec": round(dur, 2),
                "title": str(vd.get("title") or sc.get("title") or ""),
                "code_line": str(vd.get("code_line") or ""),
                "blocks": [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (vd.get("blocks") or [])[:4]],
                "narration": str(sc.get("narration") or "")[:160],
            })
        prompt = (
            "You are a fast-paced short-form video editor (Fireship / ByteByteGo style).\n"
            f"TOPIC: {topic}\n"
            "Every scene below is >= 6 seconds long. Split each into 2 crisp camera cuts so viewers never get bored:\n"
            "  - Cut 1 (0% -> split_p): wide establishing frame (zoom 1.0, focus 'center')\n"
            "  - Cut 2 (split_p -> 100%): tight punch-in zoom (1.14..1.22) focusing on 'top'|'center'|'bottom'|'code'|'left'|'right'\n"
            f"SCENES: {json.dumps(brief, ensure_ascii=False)}\n"
            'Return STRICT JSON ONLY: {"cuts":[{"scene_idx":0,"split_p":0.48,"zoom":1.18,"focus":"code","label":"Zoom on SQL clause"}]}'
        )
        try:
            raw = llm_complete_fn(prompt, temperature=0.2)
            obj = _parse_json_dict(raw)
            for item in (obj.get("cuts") if isinstance(obj, dict) else None) or []:
                if isinstance(item, Mapping):
                    try:
                        si = int(item.get("scene_idx"))
                        ai_plans[si] = {
                            "split_p": max(0.35, min(0.65, float(item.get("split_p") or 0.5))),
                            "zoom": max(1.10, min(1.24, float(item.get("zoom") or 1.16))),
                            "focus": str(item.get("focus") or "center").strip().lower(),
                            "label": str(item.get("label") or "Punch-in focus")[:60],
                        }
                    except (TypeError, ValueError):
                        continue
        except Exception:
            pass

    updated_indices: List[int] = []
    for idx, sc, dur in long_scenes:
        vd = sc.setdefault("visual_data", {})
        plan = ai_plans.get(idx)
        if not plan:
            has_code = bool(str(vd.get("code_line") or "").strip())
            plan = {
                "split_p": 0.48,
                "zoom": 1.18 if has_code else 1.14,
                "focus": "code" if has_code else "center",
                "label": "Punch-in on active code line" if has_code else "B-roll punch-in on focal diagram",
            }
        cuts = [
            {"cut": 1, "start_p": 0.0, "end_p": round(plan["split_p"], 2), "zoom": 1.0, "focus": "center", "label": "Wide establishing view"},
            {"cut": 2, "start_p": round(plan["split_p"], 2), "end_p": 1.0, "zoom": round(plan["zoom"], 2), "focus": plan["focus"], "label": plan["label"]},
        ]
        sc["pacing_cuts"] = cuts
        vd["pacing_cuts"] = cuts
        updated_indices.append(idx + 1)

    return {"cuts_added": len(updated_indices), "scenes": updated_indices}


def apply_broll_cuts_to_frame_dir(frame_dir: Path, cuts: Sequence[Mapping[str, Any]]) -> int:
    """Apply smooth Cut-2 punch-in zoom directly to rendered frames inside ``frame_dir``."""
    if not frame_dir or not frame_dir.is_dir() or not cuts or len(cuts) < 2:
        return 0
    cut2 = cuts[1]
    start_p = float(cut2.get("start_p") or 0.5)
    target_zoom = max(1.0, min(1.26, float(cut2.get("zoom") or 1.15)))
    focus = str(cut2.get("focus") or "center").strip().lower()
    if target_zoom <= 1.02:
        return 0

    frames = sorted(
        p for p in frame_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    if len(frames) < 4:
        return 0

    fx, fy = {
        "top": (0.50, 0.34),
        "code": (0.50, 0.44),
        "center": (0.50, 0.48),
        "bottom": (0.50, 0.62),
        "left": (0.36, 0.48),
        "right": (0.64, 0.48),
    }.get(focus, (0.50, 0.48))

    modified = 0
    n = len(frames)
    start_i = int(n * start_p)
    ramp_len = max(2, int(n * 0.08))
    for i in range(start_i, n):
        t = min(1.0, (i - start_i + 1) / float(ramp_len))
        eased = t * t * (3.0 - 2.0 * t)
        z = 1.0 + (target_zoom - 1.0) * eased
        if z <= 1.005:
            continue
        fp = frames[i]
        try:
            with Image.open(fp) as im:
                rgb = im.convert("RGB")
                w, h = rgb.size
                cw, ch = max(16, int(round(w / z))), max(16, int(round(h / z)))
                left = max(0, min(w - cw, int(round(w * fx - cw * 0.5))))
                top = max(0, min(h - ch, int(round(h * fy - ch * 0.5))))
                zoomed = rgb.crop((left, top, left + cw, top + ch)).resize((w, h), Image.LANCZOS)
                if fp.suffix.lower() == ".png":
                    zoomed.save(fp, format="PNG")
                else:
                    zoomed.save(fp, format="JPEG", quality=92)
                modified += 1
        except Exception:
            continue
    return modified


# ---------------------------------------------------------------------------
# 4. AI Visual Critic (Gemini Vision QA)
# ---------------------------------------------------------------------------

def _local_blank_check(image_path: Path) -> Tuple[bool, str]:
    try:
        with Image.open(image_path) as im:
            small = im.convert("RGB").resize((64, 64))
            stat = ImageStat.Stat(small)
            max_std = max(stat.stddev)
            mean_l = sum(stat.mean) / 3.0
            if max_std < 6.0:
                return True, f"Frame appears nearly blank/solid (stddev={max_std:.1f}, mean={mean_l:.1f})"
            if mean_l < 8.0 and max_std < 12.0:
                return True, f"Frame is almost pitch black (mean={mean_l:.1f})"
            return False, "ok"
    except Exception as exc:
        return True, f"Unreadable image: {exc}"


def critique_scene_frame_with_vision(
    image_path: Path | str,
    scene: Mapping[str, Any],
    topic: str = "",
    *,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Inspect a rendered frame with Gemini Vision QA for overlap/blank/crop/tiny-text defects."""
    fp = Path(image_path)
    if not fp.is_file():
        return {"source": "local", "score": 0, "ok": False, "defects": ["Missing rendered frame file"], "fix_instruction": "Ensure visual renders at least one non-empty frame."}

    is_blank, blank_reason = _local_blank_check(fp)
    if is_blank:
        return {
            "source": "local_blank_guard",
            "score": 15,
            "ok": False,
            "defects": [blank_reason],
            "fix_instruction": "Render bold, visible, high-contrast foreground cards/diagram/chart centered inside top:20%..76%.",
        }

    if api_key is None:
        try:
            import core.config as _cfg
            api_key = str(getattr(_cfg, "GEMINI_API_KEY", "") or "").strip()
        except Exception:
            api_key = ""

    if not api_key:
        return {"source": "local_ok", "score": 82, "ok": True, "defects": [], "fix_instruction": ""}

    try:
        from google import genai
        from google.genai import types

        raw_bytes = fp.read_bytes()
        mime = "image/png" if fp.suffix.lower() == ".png" else "image/jpeg"
        vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
        stitle = str(vd.get("title") or scene.get("title") or "")
        prompt = (
            "You are a ruthless QA Director inspecting ONE rendered 9:16 vertical tech Reel frame.\n"
            f"TOPIC: {topic}\nSCENE TITLE: {stitle}\n"
            "Score 0-100 on mobile readability & polish. Check strictly for:\n"
            "  - Text overlapping the top headline or another element\n"
            "  - Blank / nearly empty middle area or broken giant SVG/shapes\n"
            "  - Text cut off / clipped at left/right/bottom edges\n"
            "  - Tiny unreadable fonts or low contrast\n"
            "NOTE: The bottom ~20% dark area is INTENTIONALLY reserved for karaoke captions — do NOT penalize clean space there!\n"
            "Return STRICT JSON ONLY:\n"
            '{"score":85,"ok":true,"defects":[],"fix_instruction":""}\n'
            "Set ok=false whenever score < 70 or any overlap/blank/giant-broken-shape exists, with a crisp 1-sentence fix_instruction."
        )
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 25000})
        for model in ("gemini-3-flash-preview", "gemini-3.1-flash-lite", "gemini-flash-lite-latest"):
            try:
                res = client.models.generate_content(
                    model=model,
                    contents=[types.Part.from_bytes(data=raw_bytes, mime_type=mime), prompt],
                    config={"response_mime_type": "application/json", "max_output_tokens": 512},
                )
                obj = _parse_json_dict(getattr(res, "text", "") or "")
                if obj is not None and "score" in obj:
                    sc = max(0, min(100, int(round(float(obj.get("score") or 0)))))
                    defects = [str(d).strip()[:120] for d in (obj.get("defects") or []) if str(d).strip()][:5]
                    ok = bool(obj.get("ok", sc >= 70)) and sc >= 70
                    fix = " ".join(str(obj.get("fix_instruction") or "").split())[:220]
                    return {"source": f"vision:{model}", "score": sc, "ok": ok, "defects": defects, "fix_instruction": fix}
            except Exception:
                continue
    except Exception:
        pass

    return {"source": "local_ok", "score": 82, "ok": True, "defects": [], "fix_instruction": ""}


# ---------------------------------------------------------------------------
# 5. AI Auto Cover Thumbnail Generator (1080x1920 High-CTR)
# ---------------------------------------------------------------------------

def _hex_rgb(hx: str, fallback: Tuple[int, int, int] = (56, 189, 248)) -> Tuple[int, int, int]:
    s = str(hx or "").strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return fallback


def generate_cover_thumbnail(
    hero_frame_path: Path | str,
    out_path: Path | str,
    topic: str,
    *,
    hook_headline: str = "",
    badge_text: str = "TECH EXPLAINER",
    accent_hex: str = "#38bdf8",
    watermark: str = "@MangeshDataAI",
    size: Tuple[int, int] = (1080, 1920),
) -> Path:
    """Create a punchy, high-CTR 9:16 cover thumbnail JPEG from the best rendered hero frame."""
    src = Path(hero_frame_path)
    dst = Path(out_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    W, H = int(size[0]), int(size[1])
    acc = _hex_rgb(accent_hex, (56, 189, 248))

    if src.is_file():
        bg = Image.open(src).convert("RGB").resize((W, H), Image.LANCZOS)
        bg = ImageEnhance.Contrast(bg).enhance(1.12)
        bg = ImageEnhance.Color(bg).enhance(1.10)
    else:
        bg = Image.new("RGB", (W, H), (7, 11, 22))

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(overlay)

    # Clean opaque top obsidian scrim (0..26%) fading smoothly out (26..41%) so
    # cover headline NEVER collides with the hero frame's own upper heading!
    solid_top = int(H * 0.25)
    fade_end = int(H * 0.40)
    dr.rectangle((0, 0, W, solid_top), fill=(5, 8, 17, 250))
    for y in range(solid_top, fade_end):
        t = 1.0 - (y - solid_top) / max(1, fade_end - solid_top)
        dr.line((0, y, W, y), fill=(5, 8, 17, int(250 * (t ** 1.3))))
    bot_start = int(H * 0.72)
    for y in range(bot_start, H):
        t = (y - bot_start) / max(1, H - bot_start)
        dr.line((0, y, W, y), fill=(5, 8, 17, int(225 * (t ** 1.15))))

    # Subtle glowing accent border frame
    dr.rectangle((24, 24, W - 25, H - 25), outline=(acc[0], acc[1], acc[2], 145), width=5)

    # Top pill badge (generous capsule padding, centered via anchor='mm')
    badge = str(badge_text or "TECH EXPLAINER").upper()[:26]
    f_badge = _load_font(int(W * 0.032), bold=True)
    bb = dr.textbbox((0, 0), badge, font=f_badge)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    pad_bx, pad_by = 44, 24
    pill_w, pill_h = bw + 2 * pad_bx, bh + 2 * pad_by
    bx0, by0 = (W - pill_w) // 2, int(H * 0.055)
    dr.rounded_rectangle((bx0, by0, bx0 + pill_w, by0 + pill_h), radius=pill_h // 2, fill=(acc[0], acc[1], acc[2], 44), outline=(acc[0], acc[1], acc[2], 220), width=3)
    dr.text((W // 2, by0 + pill_h // 2), badge, font=f_badge, fill=(248, 250, 252, 255), anchor="mm")

    # Big wrapped hook headline (max 2-3 punchy lines)
    headline = (str(hook_headline or "").strip() or _default_cover_headline(topic)).upper()
    f_head = _load_font(int(W * 0.098), bold=True)
    max_w = int(W * 0.86)
    lines: List[str] = []
    cur = ""
    for w_tok in headline.split():
        cand = (cur + " " + w_tok).strip()
        if dr.textbbox((0, 0), cand, font=f_head)[2] <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w_tok
    if cur:
        lines.append(cur)
    lines = lines[:3]

    y_cur = by0 + pill_h + int(H * 0.036)
    shadow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sdr = ImageDraw.Draw(shadow_layer)
    line_gap = int(W * 0.118)
    for li, ln in enumerate(lines):
        lb = dr.textbbox((0, 0), ln, font=f_head)
        lw = lb[2] - lb[0]
        lx = (W - lw) // 2
        sdr.text((lx, y_cur + 6), ln, font=f_head, fill=(0, 0, 0, 220))
        color = (acc[0], acc[1], acc[2], 255) if (len(lines) >= 2 and li == len(lines) - 1) else (248, 250, 252, 255)
        dr.text((lx, y_cur), ln, font=f_head, fill=color)
        y_cur += line_gap
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=8))

    # Crisp accent underline below headline
    uw = int(W * 0.28)
    dr.rounded_rectangle(((W - uw) // 2, y_cur + 10, (W + uw) // 2, y_cur + 20), radius=6, fill=(acc[0], acc[1], acc[2], 245))

    # Bottom watermark pill (generous capsule padding, centered via anchor='mm')
    if watermark:
        f_wm = _load_font(int(W * 0.034), bold=True)
        wb = dr.textbbox((0, 0), watermark, font=f_wm)
        ww, wh = wb[2] - wb[0], wb[3] - wb[1]
        wm_w, wm_h = ww + 84, wh + 46
        wx0, wy0 = (W - wm_w) // 2, int(H * 0.895)
        dr.rounded_rectangle((wx0, wy0, wx0 + wm_w, wy0 + wm_h), radius=wm_h // 2, fill=(11, 18, 34, 230), outline=(148, 163, 184, 175), width=3)
        dr.text((W // 2, wy0 + wm_h // 2), watermark, font=f_wm, fill=(241, 245, 249, 255), anchor="mm")

    comp = Image.alpha_composite(bg.convert("RGBA"), shadow_layer)
    comp = Image.alpha_composite(comp, overlay).convert("RGB")
    comp.save(dst, format="JPEG", quality=93)
    return dst


# ---------------------------------------------------------------------------
# 6. Pure-Motion AI Visual Power Pack (Zero Static Images!)
#    - Dynamic Color & Typography Mood Arc
#    - Motion Choreography Curves (spring / bezier / crisp_step / settle_glide)
#    - AI Code Diff Animator (Before red -> After emerald live morph)
#    - AI Word-Triggered Visual Highlights (exact millisecond Whisper pulse)
#    - Interactive SVG Draw-On Path Hint
# ---------------------------------------------------------------------------

_MOOD_ARCS: Dict[str, Dict[str, Any]] = {
    "tension": {
        "name": "TENSION",
        "accent": "#f43f5e",
        "secondary": "#38bdf8",
        "highlight": "#fbbf24",
        "font_weight": 900,
        "letter_spacing": "-0.025em",
        "energy": "high",
    },
    "friction": {
        "name": "FRICTION",
        "accent": "#f97316",
        "secondary": "#a855f7",
        "highlight": "#38bdf8",
        "font_weight": 850,
        "letter_spacing": "-0.018em",
        "energy": "medium-high",
    },
    "solution": {
        "name": "SOLUTION",
        "accent": "#10b981",
        "secondary": "#38bdf8",
        "highlight": "#34d399",
        "font_weight": 800,
        "letter_spacing": "-0.01em",
        "energy": "calm-confident",
    },
    "authority": {
        "name": "AUTHORITY",
        "accent": "#fbbf24",
        "secondary": "#38bdf8",
        "highlight": "#10b981",
        "font_weight": 900,
        "letter_spacing": "-0.012em",
        "energy": "closing-punch",
    },
}

_CHOREOGRAPHY_CURVES: Dict[str, Dict[str, Any]] = {
    "spring_snap": {
        "name": "spring_snap",
        "bezier": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "stagger": 0.09,
        "overshoot": 0.14,
        "label": "Spring Snap (Hook / Alert Punch)",
    },
    "fluid_bezier": {
        "name": "fluid_bezier",
        "bezier": "cubic-bezier(0.22, 1.0, 0.36, 1)",
        "stagger": 0.14,
        "overshoot": 0.0,
        "label": "Fluid Bezier (Flow / Architecture Glide)",
    },
    "crisp_step": {
        "name": "crisp_step",
        "bezier": "cubic-bezier(0.16, 1.0, 0.3, 1)",
        "stagger": 0.11,
        "overshoot": 0.0,
        "label": "Crisp Step (Code / Diff Precision)",
    },
    "settle_glide": {
        "name": "settle_glide",
        "bezier": "cubic-bezier(0.25, 0.8, 0.25, 1)",
        "stagger": 0.12,
        "overshoot": 0.04,
        "label": "Settle Glide (Summary / Authority Hold)",
    },
}


def apply_emotional_mood_palette(scenes: List[Dict[str, Any]], topic: str = "") -> List[str]:
    """Shift color & typography mood dynamically across the story arc:
    Hook (crimson tension) -> Problem (amber friction) -> Solution (emerald calm) -> Summary (gold authority).
    """
    import colorsys
    import hashlib

    seed_shift = ((int(hashlib.sha1(str(topic or "").encode("utf-8")).hexdigest()[:4], 16) % 21) - 10)  # -10..+10 deg

    def _shift_hex(hx: str, deg: int) -> str:
        r, g, b = _hex_rgb(hx)
        h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        rn, gn, bn = colorsys.hls_to_rgb(((h * 360.0 + deg) % 360.0) / 360.0, l, s)
        return f"#{int(round(rn*255)):02x}{int(round(gn*255)):02x}{int(round(bn*255)):02x}"

    moods_out: List[str] = []
    n = len(scenes)
    for idx, sc in enumerate(scenes):
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        role = str(sc.get("role") or "content").strip().lower()
        probe = f"{vd.get('title') or sc.get('title') or ''} {sc.get('narration') or ''}".lower()
        if idx == 0 or role == "hook" or re.search(r"\b(delete|wipe|crash|oom|disaster|panic|nightmare|alert|bug|fail|error|kill|outage)\b", probe):
            key = "tension"
        elif idx == n - 1 or role in ("summary", "cta"):
            key = "authority"
        elif re.search(r"\b(fix|solve|solution|undrop|clone|restore|recover|safe|rbac|encrypt|optimize|salt|balance|healthy|prevent|best practice|clean|protect)\b", probe):
            key = "solution"
        elif re.search(r"\b(lag|skew|slow|bottleneck|issue|problem|cost|risk|missing|duplicate|conflict|hit|spike)\b", probe):
            key = "friction"
        else:
            key = "solution" if idx >= n // 2 else "friction"

        base = dict(_MOOD_ARCS[key])
        base["accent"] = _shift_hex(base["accent"], seed_shift)
        base["secondary"] = _shift_hex(base["secondary"], seed_shift)
        vd["mood_profile"] = base
        hcd["mood_profile"] = base
        vd["accent"] = base["accent"]
        vd.setdefault("palette_meta", {}).update({
            "primary": base["accent"],
            "secondary": base["secondary"],
            "accent": base["highlight"],
        })
        moods_out.append(base["name"])
    return moods_out


def assign_motion_choreography(scenes: List[Dict[str, Any]]) -> List[str]:
    """Assign each scene a distinct physics easing & stagger choreography curve."""
    out: List[str] = []
    for sc in scenes:
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        role = str(sc.get("role") or "content").strip().lower()
        mood = str((vd.get("mood_profile") or {}).get("name") or "").upper()
        has_code = bool(str(vd.get("code_line") or "").strip())
        if role == "hook" or mood == "TENSION":
            ck = "spring_snap"
        elif role in ("summary", "cta") or mood == "AUTHORITY":
            ck = "settle_glide"
        elif has_code:
            ck = "crisp_step"
        else:
            ck = "fluid_bezier"
        curve = dict(_CHOREOGRAPHY_CURVES[ck])
        vd["motion_curve"] = curve
        hcd["motion_curve"] = curve
        sc["motion_curve"] = curve
        out.append(ck)
    return out


def detect_and_build_code_diff(
    scenes: List[Dict[str, Any]],
    topic: str = "",
    *,
    llm_complete_fn: Optional[Callable[..., str]] = None,
) -> int:
    """Attach animated Before (Red) -> After (Emerald) code diffs to bug/fix code scenes."""
    count = 0
    for sc in scenes:
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        code_ln = " ".join(str(vd.get("code_line") or "").split())
        probe = f"{vd.get('title') or sc.get('title') or ''} {sc.get('narration') or ''} {code_ln}".lower()
        if not code_ln and not re.search(r"\b(delete|select \*|drop table|fix|before|after|where|auto_commit|index|limit)\b", probe):
            continue
        if isinstance(vd.get("code_diff"), Mapping) and vd["code_diff"].get("before") and vd["code_diff"].get("after"):
            count += 1
            continue
        diff: Optional[Dict[str, str]] = None
        if llm_complete_fn is not None and code_ln:
            prompt = (
                "Create a crisp 1-line Before (buggy/risky) vs After (fixed/safe) code diff for a 9:16 tech Reel.\n"
                f"TOPIC: {topic}\nSCENE: {vd.get('title') or sc.get('title') or ''}\nCODE: {code_ln}\n"
                'Return STRICT JSON ONLY: {"before":"...","after":"...","reason":"<=8 words"}'
            )
            try:
                obj = _parse_json_dict(llm_complete_fn(prompt, temperature=0.2))
                if obj and str(obj.get("before") or "").strip() and str(obj.get("after") or "").strip():
                    b, a = str(obj["before"]).strip()[:90], str(obj["after"]).strip()[:90]
                    if b.lower() != a.lower():
                        diff = {"before": b, "after": a, "reason": str(obj.get("reason") or "Safer production pattern")[:60]}
            except Exception:
                pass
        if diff is None and code_ln:
            low_c = code_ln.lower()
            if "delete from" in low_c and "where" not in low_c:
                diff = {"before": code_ln, "after": code_ln.rstrip(";") + " WHERE id = 1042;", "reason": "Always scope DELETE with WHERE"}
            elif "select *" in low_c:
                diff = {"before": code_ln, "after": re.sub(r"select\s+\*", "SELECT id, status, updated_at", code_ln, flags=re.I), "reason": "Select only required columns"}
            elif "auto_commit=true" in low_c.replace(" ", ""):
                diff = {"before": code_ln, "after": re.sub(r"auto_commit\s*=\s*true", "enable_auto_commit=False", code_ln, flags=re.I), "reason": "Commit offsets after processing"}
            elif "undrop" in low_c:
                diff = {"before": "DROP TABLE prod_orders; -- 0 rows", "after": code_ln, "reason": "Instant metadata pointer restore"}
        if diff:
            vd["code_diff"] = diff
            hcd["code_diff"] = diff
            count += 1
    return count


def build_word_trigger_map(
    scenes: List[Dict[str, Any]],
    word_timestamps: Optional[Sequence[Mapping[str, Any]]] = None,
) -> int:
    """Build exact-millisecond spoken keyword -> normalized p triggers per scene."""
    total_triggers = 0
    _stop = {
        "the", "and", "for", "with", "that", "this", "from", "into", "your", "have",
        "will", "what", "when", "where_stop", "about", "kaise", "karta", "karte", "hota",
        "hoti", "hote", "nahi", "hain", "mein", "aur", "par", "toh", "bhi", "ek", "ye", "wo",
        "karo", "kara", "ahe", "ahet", "madhe", "tyala", "sathi", "pahije", "aani", "kya", "hai",
        "ki", "ko", "se", "ka", "ke", "ne", "me", "in", "on", "to", "of", "is", "it", "be",
    }
    for sc in scenes:
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        sc_start = float(sc.get("start_time") or 0.0)
        sc_dur = max(0.5, float(sc.get("duration") or 3.0))
        sc_end = float(sc.get("end_time") or (sc_start + sc_dur))

        # Collect candidate power terms from title/blocks/code/narration
        raw_terms: List[str] = []
        for blk in (vd.get("blocks") or [])[:5]:
            lbl = str((blk.get("label") if isinstance(blk, Mapping) else blk) or "")
            raw_terms.extend(re.findall(r"[A-Za-z0-9_\-]{3,}", lbl))
        raw_terms.extend(re.findall(r"[A-Za-z0-9_\-]{4,}", str(vd.get("code_line") or "")))
        raw_terms.extend(re.findall(r"\b(?:WHERE|UNDROP|DELETE|SELECT|RBAC|MFA|Lag|Skew|Clone|Index|Kafka|Spark|Snowflake|Airflow|Docker|K8s|Pod|OOM|PII|AES|TLS|SIEM|AML|SCD|Parquet|RAG|Vector|Token|Timeout|Retry|Backup|Audit|Cache|Limit|Probe)\b", str(sc.get("narration") or ""), flags=re.I))

        want_low: Dict[str, str] = {}
        for rt in raw_terms:
            k = rt.lower().strip("_-")
            if len(k) >= 3 and k not in _stop and k not in want_low:
                want_low[k] = rt

        triggers: List[Dict[str, Any]] = []
        if word_timestamps:
            matched = set()
            for wt in word_timestamps:
                ws = float(wt.get("start") or 0.0)
                if ws < sc_start - 0.1 or ws > sc_end + 0.1:
                    continue
                wtxt = re.sub(r"[^A-Za-z0-9_\-]", "", str(wt.get("word") or "")).strip()
                wl = wtxt.lower()
                if wl in want_low and wl not in matched:
                    p_val = max(0.0, min(1.0, (ws - sc_start) / sc_dur))
                    triggers.append({"word": want_low[wl], "p": round(p_val, 3), "source": "whisper"})
                    matched.add(wl)
        if not triggers:
            # Estimate evenly across narration word order when Whisper timestamps aren't built yet
            nwords = [re.sub(r"[^A-Za-z0-9_\-]", "", x) for x in str(sc.get("narration") or "").split()]
            nwords = [x for x in nwords if x]
            matched = set()
            for wi, nw in enumerate(nwords):
                wl = nw.lower()
                if wl in want_low and wl not in matched:
                    p_val = max(0.05, min(0.92, wi / max(1, len(nwords))))
                    triggers.append({"word": want_low[wl], "p": round(p_val, 3), "source": "script_est"})
                    matched.add(wl)
                if len(triggers) >= 6:
                    break
        triggers.sort(key=lambda x: x["p"])
        vd["word_triggers"] = triggers[:6]
        hcd["word_triggers"] = triggers[:6]
        total_triggers += len(triggers[:6])
    return total_triggers


# ---------------------------------------------------------------------------
# 7. Unique Topology, Motion, Transition, Effect & Vector Objects Planner
#    Ensures EVERY scene in a reel AND EVERY new video gets genuinely different
#    visual structure, motion style, transition, effect, brand icons & SVG objects
#    with strict anti-duplicate & alignment rules.
# ---------------------------------------------------------------------------

VISUAL_TOPOLOGIES: Tuple[str, ...] = (
    "hub_and_spoke",
    "split_vs_compare",
    "vertical_timeline",
    "layered_stack",
    "code_editor_diff",
    "data_pipeline_flow",
    "metric_dashboard",
    "orbital_ring",
    "brand_stack_grid",
    "terminal_stream",
    "concept_quad_bento",
    "checklist_ladder",
)

MOTION_STYLES: Tuple[str, ...] = (
    "progressive_reveal",
    "spring_pop_stagger",
    "path_draw_flow",
    "counter_ramp",
    "parallax_float",
    "typewriter_scan",
    "morph_diff",
)

ENTRY_TRANSITIONS: Tuple[str, ...] = (
    "wipe_up_blur",
    "iris_expand",
    "slide_split",
    "zoom_settle",
    "curtain_left",
    "tilt_rise",
)

VISUAL_EFFECTS: Tuple[str, ...] = (
    "neon_rim_pulse",
    "ambient_orb_drift",
    "scanline_sweep",
    "spotlight_beam",
    "spark_packet_travel",
    "glass_shimmer",
    "halo_ripple",
)

_TOPOLOGY_BLUEPRINTS: Dict[str, str] = {
    "hub_and_spoke": "Central hero icon/node in the middle radiating 3-4 SVG draw-on spokes to surrounding aligned outer chips.",
    "split_vs_compare": "Side-by-side 2-column grid: LEFT (Risk/Old, crimson border, X badge) vs RIGHT (Fix/New, emerald border, check badge) with centered VS pill.",
    "vertical_timeline": "Left vertical glowing spine line (SVG draw-on) with 3-4 right-aligned milestone cards lighting up top-to-bottom.",
    "layered_stack": "3-4 full-width horizontal architectural slabs stacked vertically (e.g. Bronze -> Silver -> Gold / API -> Queue -> DB) with animated arrow ticks between layers.",
    "code_editor_diff": "Clean macOS dark code editor showing real topic SQL/Python/YAML with line numbers, active-line glow sweep & Before(red)->After(green) morph.",
    "data_pipeline_flow": "Multi-stage node diagram connected by curved inline <svg> paths with window.__npDrawPath draw-on + moving neon data packet dot.",
    "metric_dashboard": "1 big hero KPI metric card on top + 2-4 rising real-data comparison bars/gauges below (strictly numeric).",
    "orbital_ring": "Concentric circular inline <svg> orbit ring with central concept core and 3-4 positioned orbiting badge nodes (zero overlap).",
    "brand_stack_grid": "Balanced 2x3 grid of official SIMPLE_ICONS/SKILL_ICONS brand vector logos inside frosted dark cards + closing checklist bar.",
    "terminal_stream": "macOS dark zsh terminal streaming real command + timestamped progressive output lines with blinking cursor & status pills.",
    "concept_quad_bento": "Asymmetric bento CSS grid: 1 wide hero card on top, 2 side-by-side detail cards middle, 1 crisp takeaway bar bottom.",
    "checklist_ladder": "Numbered step-by-step ladder (01..04) using ByteByteGo progressive focus (DONE emerald, ACTIVE glowing accent, NEXT dimmed).",
}

_SVG_OBJECT_LIBRARY: Tuple[Tuple[Tuple[str, ...], List[str]], ...] = (
    (("database", "db", "sql", "snowflake", "postgres", "mysql", "table", "warehouse", "undrop", "delete"), ["DB cylinder stack", "row lock icon", "query funnel"]),
    (("kafka", "stream", "queue", "event", "consumer", "partition", "lag"), ["message broker pipe", "partition lanes", "moving event packet"]),
    (("security", "rbac", "pii", "aes", "encrypt", "auth", "audit", "compliance", "safe"), ["hexagonal shield", "padlock monolith", "verified checkmark badge"]),
    (("kubernetes", "k8s", "docker", "pod", "cluster", "container", "deploy"), ["container cube cluster", "health heartbeat wave", "node server rack"]),
    (("rag", "ai", "llm", "vector", "embed", "chunk", "prompt"), ["document chunk blocks", "vector embedding matrix", "neural node mesh"]),
    (("api", "http", "rest", "webhook", "network", "vpn", "sftp"), ["API endpoint braces", "network globe node", "bidirectional data pulse"]),
    (("git", "github", "ci", "cd", "branch", "pr"), ["git branch tree", "merge node ring", "pipeline check pill"]),
)


def _pick_svg_objects(probe: str) -> List[str]:
    low = probe.lower()
    objs: List[str] = []
    for kws, items in _SVG_OBJECT_LIBRARY:
        if any(k in low for k in kws):
            for it in items:
                if it not in objs:
                    objs.append(it)
    return objs[:4] or ["server rack module", "data flow node", "glowing status badge"]


def assign_visual_topology_and_fx(
    scenes: List[Dict[str, Any]],
    topic: str = "",
    *,
    variation_seed: int = 0,
) -> List[Dict[str, Any]]:
    """Assign EVERY scene a distinct topology, motion style, entry transition,
    visual effect & inline SVG objects — guaranteeing zero adjacent repeats AND
    fresh combinations across every new video/topic!
    """
    import hashlib

    seed_int = int(hashlib.sha1(f"{topic}|v{variation_seed}".encode("utf-8")).hexdigest()[:8], 16)
    used_topologies: List[str] = []
    used_transitions: List[str] = []
    used_effects: List[str] = []
    used_motions: List[str] = []
    out: List[Dict[str, Any]] = []

    def _pick_unique(pool: Sequence[str], used: List[str], offset: int) -> str:
        n_p = len(pool)
        # Prefer unused across the reel first, then at least never match previous scene
        for step in range(n_p):
            cand = pool[(offset + step) % n_p]
            if cand not in used:
                used.append(cand)
                return cand
        for step in range(n_p):
            cand = pool[(offset + step) % n_p]
            if not used or cand != used[-1]:
                used.append(cand)
                return cand
        used.append(pool[0])
        return pool[0]

    n = len(scenes)
    for idx, sc in enumerate(scenes):
        vd = sc.setdefault("visual_data", {})
        hcd = sc.setdefault("html_card_data", {})
        role = str(sc.get("role") or "content").strip().lower()
        title = str(vd.get("title") or sc.get("title") or "").strip()
        narr = str(sc.get("narration") or "").strip()
        code_ln = str(vd.get("code_line") or "").strip()
        has_diff = bool(isinstance(vd.get("code_diff"), Mapping) and vd["code_diff"].get("before"))
        has_metrics = isinstance(vd.get("metrics"), list) and sum(1 for m in vd["metrics"] if isinstance(m, Mapping) and float(m.get("value") or 0) > 0) >= 2
        probe = f"{topic} {title} {narr} {code_ln}".lower()
        ek = str((hcd.get("active_engines") or vd.get("active_engines") or [""])[0]).lower()

        # Choose topology candidates strongly aligned to the scene's meaning + engine
        cands: List[str] = []
        if has_diff or ek == "hljs" or (code_ln and "vs" not in probe):
            cands.extend(["code_editor_diff", "terminal_stream", "split_vs_compare"])
        if ek == "typed":
            cands.extend(["terminal_stream", "code_editor_diff", "checklist_ladder"])
        if has_metrics or ek in {"echarts", "d3", "chartjs", "plotly", "tremor", "oplot"}:
            cands.extend(["metric_dashboard", "concept_quad_bento", "split_vs_compare"])
        if re.search(r"\b(vs|versus|compare|difference|before|after|better|instead)\b", probe):
            cands.extend(["split_vs_compare", "concept_quad_bento", "layered_stack"])
        if re.search(r"\b(pipeline|flow|stream|etl|cdc|partition|route|lineage|step|dag|process)\b", probe):
            cands.extend(["data_pipeline_flow", "vertical_timeline", "hub_and_spoke"])
        if re.search(r"\b(architecture|layer|layers|bronze|silver|gold|tier|stack|cluster|mesh|warehouse|schema)\b", probe):
            cands.extend(["layered_stack", "hub_and_spoke", "orbital_ring"])
        if idx == 0 or role == "hook":
            cands.extend(["orbital_ring", "split_vs_compare", "terminal_stream", "hub_and_spoke"])
        if idx == n - 1 or role in ("summary", "cta") or ek in {"simpleicons", "skillicons", "lucide"}:
            cands.extend(["brand_stack_grid", "checklist_ladder", "concept_quad_bento"])
        # Append rotated global pool so every scene still gets a unique topology
        rot = (seed_int + idx * 3) % len(VISUAL_TOPOLOGIES)
        for j in range(len(VISUAL_TOPOLOGIES)):
            tk = VISUAL_TOPOLOGIES[(rot + j) % len(VISUAL_TOPOLOGIES)]
            if tk not in cands:
                cands.append(tk)

        topo = _pick_unique(cands, used_topologies, 0)
        motion = "morph_diff" if has_diff and "morph_diff" not in used_motions else _pick_unique(MOTION_STYLES, used_motions, seed_int + idx)
        transition = _pick_unique(ENTRY_TRANSITIONS, used_transitions, seed_int + idx * 2)
        effect = _pick_unique(VISUAL_EFFECTS, used_effects, seed_int + idx * 5)
        svg_objs = _pick_svg_objects(probe)

        plan = {
            "topology": topo,
            "topology_spec": _TOPOLOGY_BLUEPRINTS[topo],
            "motion_style": motion,
            "entry_transition": transition,
            "visual_effect": effect,
            "svg_objects": svg_objs,
        }
        vd["visual_plan"] = plan
        hcd["visual_plan"] = plan
        vd["entry_transition"] = transition
        hcd["entry_transition"] = transition
        vd["visual_effect"] = effect
        hcd["visual_effect"] = effect
        out.append(plan)
    return out


