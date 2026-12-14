"""Pure helpers for the New NanoPro flow.

These helpers deliberately avoid API calls and shared Classic Studio behavior.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from core.asset_selector import asset_summary, select_reel_assets
from core.reference_locked import fixed_etl_scenes


def new_export_quality_options(options: Iterable[Tuple[str, str]], profiles: Mapping[str, Mapping[str, Any]]) -> List[Tuple[str, str]]:
    """Return concise New-only quality labels, keeping one option per resolution/FPS pair."""
    result: List[Tuple[str, str]] = []
    seen = set()
    for key, _ in options:
        profile = profiles.get(key, {})
        pair = (round(float(profile.get("res_scale", 1.0)), 3), int(profile.get("fps") or 0))
        if key == "auto_hardware":
            label = "Auto (RTX 1080p 60fps / Cloud 30fps) [Recommended]"
        else:
            resolution = "4K" if pair[0] >= 2 else "1080p"
            label = f"{resolution} · {pair[1]} FPS"
        if pair in seen:
            continue
        seen.add(pair)
        result.append((key, label))
    return result


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def rebuild_audio_timeline(scenes: Sequence[Mapping[str, Any]], audio_duration_sec: float) -> List[Dict[str, Any]]:
    """Build sequential scene bounds from measured per-scene durations and actual total audio."""
    out: List[Dict[str, Any]] = []
    total = max(0.0, _num(audio_duration_sec))
    cursor = 0.0
    for idx, scene in enumerate(scenes):
        copy = dict(scene)
        measured = max(0.05, _num(scene.get("audio_duration_sec"), _num(scene.get("duration"), 1.5)))
        remaining = max(0.05, total - cursor) if total > 0 else measured
        duration = remaining if idx == len(scenes) - 1 and total > 0 else min(measured, remaining) if total > 0 else measured
        start = cursor
        end = start + max(0.05, duration)
        copy.update({"start_time": round(start, 6), "end_time": round(end, 6), "duration": round(end - start, 6), "audio_duration_sec": round(end - start, 6)})
        out.append(copy)
        cursor = end
    if out and total > 0:
        out[-1]["end_time"] = round(total, 6)
        out[-1]["duration"] = round(max(0.05, total - out[-1]["start_time"]), 6)
        out[-1]["audio_duration_sec"] = out[-1]["duration"]
    return out


def normalize_word_timestamps(words: Sequence[Mapping[str, Any]], scenes: Sequence[Mapping[str, Any]], epsilon: float = 0.001) -> List[Dict[str, Any]]:
    """Clamp words to scene bounds and ensure every word starts after the prior word ends."""
    bounds = [(int(s.get("scene_id", i + 1)), _num(s.get("start_time")), _num(s.get("end_time"))) for i, s in enumerate(scenes)]
    out: List[Dict[str, Any]] = []
    previous_end = 0.0
    for raw in words:
        word = dict(raw)
        original_start = _num(word.get("start"))
        match = next(((sid, lo, hi) for sid, lo, hi in bounds if lo - epsilon <= original_start <= hi + epsilon), None)
        scene_id, start, end = match if match else ((bounds[0] if bounds else (None, 0.0, max(original_start + 0.01, _num(word.get("end"))))) if bounds else (None, 0.0, max(original_start + 0.01, _num(word.get("end")))))
        raw_end = max(original_start + epsilon, _num(word.get("end"), original_start + epsilon))
        new_start = max(start, previous_end + epsilon, original_start)
        new_start = min(new_start, max(start, end - epsilon))
        new_end = min(end, max(new_start + epsilon, raw_end))
        if new_end > end:
            new_end = end
            new_start = max(start, new_end - epsilon)
        word.update({"start": round(new_start, 6), "end": round(new_end, 6)})
        if scene_id is not None:
            word["scene_id"] = scene_id
        out.append(word)
        previous_end = new_end
    return out


def dynamic_flow_labels(scene: Mapping[str, Any]) -> List[str]:
    """Extract concise edge labels from the scene's actual visual/data payload."""
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    labels: List[str] = []
    for key in ("nodes", "steps", "bars", "items", "bullets", "points", "columns"):
        values = data.get(key)
        if isinstance(values, list):
            for value in values:
                item = value if isinstance(value, Mapping) else {"label": value}
                text = item.get("label") or item.get("title") or item.get("name") or item.get("display") or item.get("text")
                if text:
                    labels.append(str(text).strip())
    edges = data.get("edges")
    if isinstance(edges, list):
        for edge in edges:
            if isinstance(edge, Mapping):
                text = edge.get("label") or edge.get("name") or edge.get("text")
                if text:
                    labels.append(str(text).strip())
    return list(dict.fromkeys(x for x in labels if x))[:12]


def topic_preview_labels(topic: str) -> List[str]:
    """Return short, deterministic labels for the pre-generation 9:16 preview.

    This is intentionally a lightweight presentation helper: it never calls an API,
    invents a fixed visual preset, or constrains the eventual generated scene count.
    """
    text = " ".join(str(topic or "").split())
    if not text:
        return ["Input", "Process", "Output", "Signal"]
    words = [word.strip(".,:;!?()[]{}\"'") for word in text.split()]
    words = [word for word in words if word]
    anchor = " ".join(words[:2]).title() or "Topic"
    keywords = {
        "kafka": ["Producer", "Queue", "Consumer", "Monitor"],
        "python": ["Input", "Logic", "Data", "Result"],
        "sql": ["Query", "Join", "Rows", "Result"],
        "api": ["Request", "Route", "Service", "Response"],
        "architecture": ["Client", "Service", "Data", "Scale"],
        "security": ["Threat", "Policy", "Control", "Audit"],
    }
    lowered = text.lower()
    for key, labels in keywords.items():
        if key in lowered:
            return labels
    return [anchor, "Context", "Flow", "Takeaway"]


def preview_status(topic: str) -> str:
    """Describe the static preview state without implying generation has started."""
    return "Topic matched" if str(topic or "").strip() else "Ready for topic"


def variation_seed(scene: Mapping[str, Any], scene_index: int, base_seed: str = "") -> int:
    """Derive a different stable seed for each scene from its actual content."""
    payload = {"base": base_seed, "index": scene_index, "id": scene.get("scene_id"), "type": scene.get("visual_type"), "data": scene.get("visual_data")}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    return int(digest[:8], 16)


def risk_alerts(scene: Mapping[str, Any]) -> List[str]:
    """Return only actionable risks; normal metadata never becomes an alert."""
    alerts: List[str] = []
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    if scene.get("risk_alert"):
        alerts.append(str(scene["risk_alert"]))
    if data.get("risk_alert"):
        alerts.append(str(data["risk_alert"]))
    if len(dynamic_flow_labels(scene)) > 10:
        alerts.append("Many flow labels may require compact wrapping")
    return list(dict.fromkeys(alerts))


def enrich_scene_metadata(scene: Mapping[str, Any], scene_index: int, base_seed: str = "") -> Dict[str, Any]:
    """Attach neutral continuous-canvas, camera, flow, seed, and risk metadata."""
    copy = dict(scene)
    data = copy.get("visual_data") if isinstance(copy.get("visual_data"), Mapping) else {}
    focus = data.get("focus_coordinates") or copy.get("focus_coordinates") or {"x": 0.5, "y": 0.5}
    copy["canvas_metadata"] = {"format_ratio": "9:16", "layout": data.get("layout") or copy.get("layout") or "auto", "focus_coordinates": focus}
    copy["focus_coordinates"] = focus
    copy["zoom_direction"] = copy.get("zoom_direction") or ("in" if scene_index % 2 else "out")
    copy["zoom_start"] = _num(copy.get("zoom_start"), 1.0)
    copy["zoom_end"] = _num(copy.get("zoom_end"), 1.08 if copy["zoom_direction"] == "in" else 0.94)
    copy["variation_seed"] = variation_seed(copy, scene_index, base_seed)
    copy["edge_labels"] = dynamic_flow_labels(copy)
    copy["risk_alerts"] = risk_alerts(copy)
    return copy


def sync_status(words: Sequence[Mapping[str, Any]], scenes: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Produce the compact UI sync summary."""
    non_overlapping = all(_num(b.get("start")) >= _num(a.get("end")) for a, b in zip(words, words[1:]))
    return {"audio_measured": bool(scenes and all(_num(s.get("audio_duration_sec")) > 0 for s in scenes)), "timestamps_non_overlapping": non_overlapping, "risk_alerts": sum((list(s.get("risk_alerts") or []) for s in scenes), [])}


# New NanoPro strict isolation -------------------------------------------------
# This pipeline intentionally does not import core.director, semantic_router,
# studio_v* engines, specialist catalogs, or Classic Studio fallbacks.
NEW_ENGINE_STYLE = "auto_topic_matched"
LEGACY_MARKERS = (
    "classic nanopro", "1,221", "1221", "specialist mode", "specialist_modes",
    "studio v", "studio_v", "lofi_cyber", "hologram", "v41_", "v40_",
    "option 1", "option1", "all_in_one_tech_canvas",
)


def _topic_terms(topic: str) -> List[str]:
    raw = " ".join(str(topic or "").split())
    terms = []
    for token in raw.replace("/", " ").replace("-", " ").split():
        cleaned = "".join(ch for ch in token if ch.isalnum() or ch in "+.#_")
        if len(cleaned) >= 3 and cleaned.lower() not in {"the", "and", "for", "with", "from", "how", "what", "into"}:
            if cleaned.lower() not in {x.lower() for x in terms}:
                terms.append(cleaned)
    return terms or ["your topic"]


def _semantic_topic_blocks(topic: str) -> List[tuple[str, str, str]]:
    """Return meaningful visual blocks for common ETL/database requirement topics."""
    lowered = str(topic or "").lower()
    if "requirement" in lowered and any(k in lowered for k in ("etl", "database", "schema", "data")):
        return [
            ("Requirement Change", "Business Request", "New Scope"),
            ("Impact Analysis", "Schema", "Downstream Jobs"),
            ("Field Mapping", "Source Field", "Target Field"),
            ("Test Cases", "QA Checks", "Expected Result"),
            ("Release Decision", "Current Release", "Next Iteration"),
            ("Approval", "Sign-off", "Documentation"),
        ]
    return []


def _topic_risk(topic: str, terms: Sequence[str]) -> str:
    lowered = str(topic or "").lower()
    risk_words = ("failure", "fail", "risk", "pitfall", "bottleneck", "latency", "timeout", "duplicate", "loss", "security", "incident", "outage")
    found = next((word for word in risk_words if word in lowered), "")
    return f"Check {found} before production rollout" if found else ""


def _inject_assets(scenes: List[Dict[str, Any]], topic: str, domain: str, notes: str = "") -> Dict[str, Any]:
    """Attach manifest-selected assets to every scene.

    Deterministic per topic, so the same topic always renders the same reel while
    a different topic renders a different one. Assets come from
    ``core.asset_selector`` (read from ``assets/manifest.json``).
    """
    roles = ["trap" if scene.get("risk_alerts") else str(scene.get("role") or "content") for scene in scenes]
    selection = select_reel_assets(topic, domain, len(scenes), roles=roles, notes=notes)
    palette = selection["palette"]
    palette_list = [palette[k] for k in ("base", "surface", "primary", "secondary", "accent")]
    for idx, scene in enumerate(scenes):
        data = scene.setdefault("visual_data", {})
        data["domain"] = domain
        data["palette"] = palette_list
        data["palette_meta"] = palette
        data["background"] = (selection["background"] or {}).get("path")
        data["font"] = selection["font"]["path"]
        data["font_bold"] = selection["font"]["bold_path"]
        data["icons"] = [i["path"] for i in selection["icons"][idx * 4: idx * 4 + 4] if i]
        data["icon"] = data["icons"][0] if data["icons"] else None
        motion = selection["motion"][idx] if idx < len(selection["motion"]) else None
        data["motion"] = (motion or {}).get("path")
        caption = selection["captions_ui"][idx] if idx < len(selection["captions_ui"]) else None
        data["caption_ui"] = (caption or {}).get("path")
        cue = selection["sfx"][idx] if idx < len(selection["sfx"]) else "whoosh"
        data["sfx_cue"] = cue
        scene["sfx_cue"] = cue
    return selection


def _apply_voice_language(scenes: List[Dict[str, Any]], topic: str, voice: str) -> List[Dict[str, Any]]:
    """Create natural language narration instead of merely changing the TTS voice.

    Edge-TTS does not translate English text when a Hindi voice is selected.  The
    New NanoPro planner therefore emits a compact Hindi/Hinglish technical script
    for Hindi voices while retaining product names, SQL keywords and data terms.
    """
    if not str(voice or "").lower().startswith(("hi-", "hindi")):
        return scenes
    topic_short = " ".join(str(topic).split())[:110]
    for idx, scene in enumerate(scenes):
        data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
        blocks = [str((b.get("label") if isinstance(b, dict) else b) or "") for b in (data.get("blocks") or [])]
        blocks = [x for x in blocks if x]
        lead = blocks[0] if blocks else str(data.get("title") or "data flow")
        secondary = blocks[1] if len(blocks) > 1 else "next step"
        stage_map = {"hook": "शुरुआत", "content": "मुख्य भाग", "summary": "निष्कर्ष"}
        stage = stage_map.get(str(scene.get("role") or "content"), "प्रक्रिया")
        opening = f"आज का topic है {topic_short}. " if idx == 0 else ""
        scene["narration"] = (
            f"{opening}{stage} में {lead} से डेटा फ्लो शुरू होता है। "
            f"फिर {secondary} के साथ रिकॉर्ड्स प्रोसेस होते हैं, वैलिडेशन होती है, और रिज़ल्ट सुरक्षित रूप से अगले स्टेप पर जाता है।"
        )
        scene["narration_hinglish"] = scene["narration"]
    return scenes


# --- LLM content planner (AI Director) ---------------------------------------
# The deterministic stage list above only fixes the *visuals*. This planner asks
# the AI Director (Gemini -> Groq, same keys the legacy director uses) to write
# the real, topic-specific title / on-screen blocks / spoken narration for every
# scene so the reel actually teaches the user's question. When no API key is
# configured (or the call fails) it returns ``None`` and the caller falls back to
# the deterministic template, so the pipeline never breaks.
def _content_language(voice: str) -> str:
    """Map the selected voice to the narration language for the content planner."""
    v = str(voice or "").lower()
    if v.startswith("hi-") or v.endswith("|hi") or "hindi" in v:
        return "hi"
    if v.startswith("mr-") or v.endswith("|mr") or "marathi" in v:
        return "mr"
    return "en"


def _parse_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Extract the first JSON object from an LLM response (tolerates code fences)."""
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        obj = json.loads(text[start:end + 1])
    except (ValueError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def _llm_complete(prompt: str) -> str:
    """Single-shot completion via Gemini, then Groq. Returns '' when unavailable."""
    try:
        from core.config import GEMINI_API_KEY, GROQ_API_KEY
    except Exception:
        return ""

    if GEMINI_API_KEY:
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
            text = (getattr(res, "text", "") or "").strip()
            if text:
                return text
        except Exception:
            pass
    if GROQ_API_KEY:
        try:
            from groq import Groq

            client = Groq(api_key=GROQ_API_KEY)
            res = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
            )
            return (res.choices[0].message.content or "").strip()
        except Exception:
            pass
    return ""


def _llm_plan_scenes(
    topic: str, scene_count: int, duration_mode: str, voice: str, notes: str = ""
) -> Optional[List[Dict[str, Any]]]:
    """Ask the AI Director to author the real content for ``scene_count`` scenes.

    Returns a list of ``{title, subtitle, blocks, narration, narration_hinglish}``
    or ``None`` when no LLM is reachable (caller then keeps the template).
    """
    if scene_count <= 0:
        return None
    lang = _content_language(voice)
    if lang == "hi":
        narration_rule = (
            "Write `narration` in natural conversational Hindi using Devanagari for the Hindi "
            "grammar words mixed seamlessly with crisp English technical terms. Also set "
            "`narration_hinglish` to the exact Roman (Latin) version of the same narration for captions."
        )
    elif lang == "mr":
        narration_rule = (
            "Write `narration` in natural conversational Marathi using Devanagari for the Marathi "
            "grammar words mixed with crisp English technical terms. Also set `narration_hinglish` "
            "to the exact Roman (Latin) version of the same narration for captions."
        )
    else:
        narration_rule = (
            "Write `narration` in natural, punchy English and set `narration_hinglish` to the exact same text."
        )

    pacing = {
        "short": "Keep every narration very tight (1 to 2 short sentences).",
        "standard": "Keep every narration concise (2 to 3 sentences).",
        "deep_dive": "Use richer, deeper explanations (3 to 4 sentences per scene).",
    }.get(str(duration_mode), "")

    prompt = (
        "You are NanoPro, a script writer for 9:16 vertical tech reels (Reels / Shorts).\n"
        f"TOPIC: {topic}\n"
        + (
            "DIRECTOR NOTES (the creator's own instructions, in Hindi/Marathi/English — obey "
            "them strictly: if they ask for a different animation, style, colour, effect, tone or "
            "wording, honour it in the on-screen text and the narration):\n" + str(notes).strip() + "\n"
            if str(notes).strip() else ""
        )
        + f"Write EXACTLY {scene_count} scenes that genuinely teach this topic, in order "
        "(a hook, then the real explanation, then a takeaway).\n"
        + (pacing + "\n" if pacing else "")
        + "Return STRICT JSON only, no markdown:\n"
        '{"scenes":[{"title":"..","subtitle":"..","blocks":["..","..",".."],'
        '"narration":"..","narration_hinglish":".."}]}\n'
        "Rules:\n"
        "- title: <=42 chars, English, SPECIFIC to this topic (never generic words like 'Content').\n"
        "- subtitle: <=48 chars, English, one-line gist of the scene.\n"
        "- blocks: 3 to 4 SHORT English labels (<=28 chars) naming the concrete concepts on screen "
        "(e.g. 'INNER JOIN', 'matching keys only', 'unmatched right -> NULL').\n"
        "- narration: 2 to 3 spoken sentences that actually explain THIS part of the topic, "
        "not boilerplate. " + narration_rule + "\n"
        "- Keep all on-screen text (title/subtitle/blocks) in crisp English.\n"
        "JSON only."
    )

    obj = _parse_json_object(_llm_complete(prompt))
    if not obj:
        return None
    raw = obj.get("scenes")
    if not isinstance(raw, list) or not raw:
        return None

    planned: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, Mapping):
            continue
        blocks_raw = item.get("blocks")
        blocks = [str(b).strip() for b in blocks_raw if str(b).strip()][:4] if isinstance(blocks_raw, list) else []
        planned.append(
            {
                "title": str(item.get("title") or "").strip(),
                "subtitle": str(item.get("subtitle") or "").strip(),
                "blocks": blocks,
                "narration": str(item.get("narration") or "").strip(),
                "narration_hinglish": str(item.get("narration_hinglish") or "").strip(),
            }
        )
    planned = [p for p in planned if p["title"] or p["narration"]]
    return planned or None


def _apply_plan_to_scenes(scenes: List[Dict[str, Any]], plan: Sequence[Mapping[str, Any]]) -> None:
    """Overwrite each scene's on-screen text, narration and duration from the AI plan."""
    for idx, scene in enumerate(scenes):
        entry = plan[idx % len(plan)]
        data = scene.setdefault("visual_data", {})
        title = str(entry.get("title") or "").strip()
        if title:
            data["title"] = title[:42]
        subtitle = str(entry.get("subtitle") or "").strip()
        if subtitle:
            data["subtitle"] = subtitle[:48]
        blocks = [str(b).strip()[:40] for b in (entry.get("blocks") or []) if str(b).strip()][:4]
        if blocks:
            data["blocks"] = [{"label": b, "text": b} for b in blocks]
            data["nodes"] = [{"label": b} for b in blocks]
        narration = str(entry.get("narration") or "").strip()
        if narration:
            scene["narration"] = narration
            scene["narration_hinglish"] = str(entry.get("narration_hinglish") or "").strip() or narration
        # Re-measure the estimate from the resolved narration so scenes get varied timing.
        words = len([w for w in str(scene.get("narration") or "").split() if any(ch.isalnum() for ch in w)])
        scene["duration"] = round(max(2.0, words / 2.4), 2)


# --- Topic domain planner ----------------------------------------------------
# The New flow must produce a genuinely different reel for every topic. A topic
# is classified into a domain which selects a palette, a kicker and a rotating
# set of visual archetypes; scene text is built from the topic's own terms.
_TOPIC_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "your", "how", "what", "a", "an",
    "of", "to", "in", "on", "using", "vs", "via", "guide", "tutorial", "basics",
    "beginner", "beginners", "explained", "introduction", "intro", "overview",
    "complete", "full", "step", "step-by-step", "concept", "concepts", "101",
}

_DOMAIN_PROFILES: Dict[str, Dict[str, Any]] = {
    "streaming": {
        "label": "Real-time Streaming", "kicker": "STREAMING · REAL-TIME FLOW",
        "palette": ["#04121E", "#0A2235", "#22D3EE", "#38BDF8", "#34D399"],
        "archetypes": ["pipeline", "timeline", "radar", "hub", "layers", "compare"],
        "stages": ["Producer", "Topic", "Partition", "Consumer", "Offset", "Lag", "Rebalance", "Sink"],
    },
    "databases": {
        "label": "Databases & SQL", "kicker": "DATABASE · QUERY ENGINE",
        "palette": ["#1A1206", "#2A1E0C", "#F59E0B", "#22D3EE", "#34D399"],
        "archetypes": ["compare", "layers", "pipeline", "radar", "timeline", "hub"],
        "stages": ["Query", "Index", "Scan", "Join", "Plan", "Cache", "Optimize", "Result"],
    },
    "data_engineering": {
        "label": "Data Engineering", "kicker": "DATA ENGINEERING · PIPELINE",
        "palette": ["#06140E", "#0C2419", "#34D399", "#22D3EE", "#A3E635"],
        "archetypes": ["pipeline", "layers", "timeline", "hub", "compare", "radar"],
        "stages": ["Extract", "Stage", "Transform", "Validate", "Load", "Warehouse", "Orchestrate", "Report"],
    },
    "ai_ml": {
        "label": "AI & Machine Learning", "kicker": "AI / ML · MODEL FLOW",
        "palette": ["#160A2A", "#241043", "#A855F7", "#EC4899", "#22D3EE"],
        "archetypes": ["hub", "radar", "layers", "pipeline", "compare", "timeline"],
        "stages": ["Dataset", "Embed", "Model", "Train", "Infer", "Evaluate", "Deploy", "Monitor"],
    },
    "security": {
        "label": "Security", "kicker": "SECURITY · TRUST FLOW",
        "palette": ["#0A0F14", "#13202B", "#34D399", "#F87171", "#38BDF8"],
        "archetypes": ["radar", "layers", "hub", "compare", "pipeline", "timeline"],
        "stages": ["Identity", "Policy", "Encrypt", "Verify", "Audit", "Threat", "Contain", "Report"],
    },
    "cloud_devops": {
        "label": "Cloud & DevOps", "kicker": "CLOUD · DEVOPS FLOW",
        "palette": ["#070B1E", "#121B38", "#6366F1", "#38BDF8", "#A855F7"],
        "archetypes": ["layers", "pipeline", "hub", "timeline", "compare", "radar"],
        "stages": ["Build", "Container", "Registry", "Deploy", "Scale", "Service", "Monitor", "Rollback"],
    },
    "web_api": {
        "label": "Web & API", "kicker": "WEB / API · REQUEST FLOW",
        "palette": ["#04121E", "#0A2740", "#38BDF8", "#2DD4BF", "#818CF8"],
        "archetypes": ["timeline", "pipeline", "hub", "compare", "layers", "radar"],
        "stages": ["Request", "Route", "Auth", "Service", "Cache", "Query", "Respond", "Log"],
    },
    "python": {
        "label": "Python", "kicker": "PYTHON · CODE FLOW",
        "palette": ["#0B1120", "#15203A", "#38BDF8", "#FBBF24", "#34D399"],
        "archetypes": ["compare", "pipeline", "timeline", "layers", "hub", "radar"],
        "stages": ["Parse", "Transform", "Compute", "Test", "Profile", "Optimize", "Package", "Run"],
    },
    "general": {
        "label": "Topic Flow", "kicker": "TOPIC · LIVE FLOW",
        "palette": ["#0A0E17", "#111827", "#38BDF8", "#A855F7", "#22D3EE"],
        "archetypes": ["pipeline", "hub", "timeline", "layers", "radar", "compare"],
        "stages": ["Input", "Process", "Transform", "Verify", "Store", "Serve", "Monitor", "Deliver"],
    },
}

_DOMAIN_KEYWORDS: List[tuple[str, tuple[str, ...]]] = [
    ("streaming", ("kafka", "stream", "streaming", "real-time", "realtime", "event", "pubsub", "pub/sub", "flink", "kinesis", "rabbitmq", "nats", "websocket", "sse", "ingest", "message queue")),
    ("databases", ("sql", "postgres", "postgresql", "mysql", "sqlite", "oracle", "database", "index", "indexing", "query", "join", "mongodb", "redis", "cassandra", "snowflake", "bigquery", "redshift", "nosql", "elasticsearch", "clickhouse", "duckdb")),
    ("data_engineering", ("etl", "elt", "data engineering", "warehouse", "airflow", "dbt", "lakehouse", "data pipeline", "spark", "databricks", "pipeline", "data lake", "medallion", "orchestration")),
    ("ai_ml", ("ai", "ml", "llm", "model", "neural", "transformer", "embedding", "rag", "genai", "machine learning", "deep learning", "pytorch", "tensorflow", "agent", "inference", "vector", "fine-tune")),
    ("security", ("security", "auth", "authentication", "oauth", "encryption", "tls", "vulnerability", "threat", "zero trust", "firewall", "iam", "rbac", "crypto", "secure")),
    ("cloud_devops", ("kubernetes", "k8s", "docker", "container", "aws", "gcp", "azure", "cloud", "devops", "ci/cd", "cicd", "deploy", "deployment", "helm", "terraform", "ansible", "jenkins", "argocd", "serverless")),
    ("web_api", ("api", "rest", "graphql", "http", "web", "react", "node", "fastapi", "microservice", "backend", "frontend", "endpoint", "grpc")),
    ("python", ("python", "pandas", "numpy", "script", "function", "async", "pytest", "typing", "dataclass")),
]


def _topic_domain(text: str) -> str:
    """Classify a topic into a rendering domain using weighed keyword hits."""
    lowered = str(text or "").lower()
    best, best_score = "general", 0
    for domain, keywords in _DOMAIN_KEYWORDS:
        score = sum(1 for kw in keywords if kw in lowered)
        if score > best_score:
            best, best_score = domain, score
    return best


def generate_new_timeline(topic: str, duration_mode: str = "auto", voice: str = "hi-IN-MadhurNeural", format_ratio: str = "9:16", reference_paths: Sequence[str] | None = None, notes: str = "") -> Dict[str, Any]:
    """Create a New-only, topic-derived blueprint with no legacy router fallback.

    The number of stages is derived from topic complexity. Every visual is a
    neutral topic block on one continuous canvas; no named style/preset catalog
    is consulted. If this function cannot form a valid blueprint it raises,
    allowing the UI to show an in-pipeline error instead of changing engines.
    """
    text = " ".join(str(topic or "").split())
    if not text:
        raise ValueError("New NanoPro requires a non-empty topic")
    if reference_paths:
        scenes = fixed_etl_scenes(text, reference_paths)
        semantic_steps = _semantic_topic_blocks(text)
        for idx, scene in enumerate(scenes):
            data = scene.setdefault("visual_data", {})
            data["topic"] = text
            if semantic_steps:
                labels = list(semantic_steps[idx % len(semantic_steps)])
                data["title"] = labels[0]
                data["blocks"] = [{"label": value, "text": value} for value in labels]
                data["nodes"] = [{"label": value} for value in labels]
        _apply_voice_language(scenes, text, voice)
        timeline = {
            "engine": "reference_locked_etl",
            "meta_director": {
                "engine_style": "reference_locked_etl",
                "pipeline": "Reference-Locked ETL Explainer",
                "topic": text,
                "voice": voice,
                "format_ratio": format_ratio,
                "duration_mode": duration_mode,
                "reference_paths": list(reference_paths),
            },
            "topic": text,
            "format_ratio": format_ratio,
            "art_style": "cinematic_enterprise_3d_reference_locked",
            "reference_locked": True,
            "director_notes": notes,
            "scenes": scenes,
        }
        validate_new_timeline(timeline)
        return timeline

    semantic_steps = _semantic_topic_blocks(text)
    terms = _topic_terms(text)
    domain = _topic_domain(text)
    domain_profile = _DOMAIN_PROFILES.get(domain, _DOMAIN_PROFILES["general"])
    domain_label = str(domain_profile.get("label") or "Topic Flow")
    domain_kicker = str(domain_profile.get("kicker") or "TOPIC · LIVE FLOW")
    domain_palette = list(domain_profile.get("palette") or _DOMAIN_PROFILES["general"]["palette"])
    domain_archetypes = list(domain_profile.get("archetypes") or ["pipeline", "hub", "timeline"])
    domain_stages = list(domain_profile.get("stages") or _DOMAIN_PROFILES["general"]["stages"])
    complexity = len(terms) + (2 if any(k in text.lower() for k in ("architecture", "pipeline", "distributed", "data engineering")) else 0)
    base_count = max(3, min(8, 2 + (complexity + 1) // 2))
    # The sidebar Duration control must actually change the reel: short/standard/
    # deep_dive shift the number of scenes around the complexity-derived baseline.
    stage_count = max(3, min(8, base_count + {"short": -1, "standard": 0, "deep_dive": 2}.get(str(duration_mode), 0)))
    # Ask the AI Director for the real content first; when it answers, the number
    # of scenes it returns becomes authoritative so the depth follows the topic.
    plan = _llm_plan_scenes(text, stage_count, duration_mode, voice, notes)
    if plan:
        stage_count = max(3, min(12, len(plan)))
    risk = _topic_risk(text, terms)
    scenes: List[Dict[str, Any]] = []
    for idx in range(stage_count):
        semantic = semantic_steps[idx % len(semantic_steps)] if semantic_steps else None
        stage = domain_stages[idx % len(domain_stages)]
        lead = semantic[0] if semantic else terms[idx % len(terms)]
        secondary = semantic[1] if semantic else (terms[(idx + 1) % len(terms)] if len(terms) > 1 else stage)
        raw_labels = list(semantic) if semantic else [stage, lead, secondary]
        labels = list(dict.fromkeys(str(value).strip() for value in raw_labels if str(value).strip()))[:4] or [stage]
        title = labels[0][:42]
        narration = (
            f"{stage}: {lead} moves through the {domain_label.lower()} flow. "
            f"We connect {secondary} with the next step, then verify the result before continuing."
        )
        # Realistic per-scene estimate so the pre-render storyboard timeline is in
        # the same ballpark as the measured TTS audio (approx. 2.4 words/sec).
        narration_words = len([w for w in narration.split() if any(ch.isalnum() for ch in w)])
        estimate_sec = round(max(2.0, narration_words / 2.4), 2)
        scene_risk = risk if (risk and idx == min(2, stage_count - 1)) else ""
        focus = {"x": round(0.30 + (idx % 3) * 0.20, 3), "y": round(0.22 + (idx % 4) * 0.18, 3)}
        scenes.append({
            "scene_id": idx + 1,
            "role": "hook" if idx == 0 else ("summary" if idx == stage_count - 1 else "content"),
            "visual_type": "topic_block",
            "routed_engine": "Auto (Topic-Matched)",
            "scene_tone": "auto_2026_director",
            "narration": narration,
            "narration_hinglish": narration,
            "duration": estimate_sec,
            "audio_duration_sec": 0.0,
            "focus_coordinates": focus,
            "zoom_direction": "in" if idx % 2 == 0 else "out",
            "zoom_start": 1.0 if idx % 2 == 0 else 1.08,
            "zoom_end": 1.08 if idx % 2 == 0 else 1.0,
            "visual_data": {
                "layout": "continuous_topic_canvas",
                "domain": domain,
                "domain_label": domain_label,
                "kicker": domain_kicker,
                "palette": domain_palette,
                "archetype": domain_archetypes[idx % len(domain_archetypes)],
                "topic": text,
                "title": title,
                "subtitle": f"{stage} · {domain_label}",
                "nodes": [{"label": value} for value in labels],
                "blocks": [{"label": value, "text": value} for value in labels],
                "focus_coordinates": focus,
                "risk_alert": scene_risk,
            },
            "risk_alerts": [scene_risk] if scene_risk else [],
        })
    timeline = {
        "engine": NEW_ENGINE_STYLE,
        "meta_director": {
            "engine_style": NEW_ENGINE_STYLE,
            "pipeline": "New NanoPro Dynamic Topic-Matched",
            "topic": text,
            "domain": domain,
            "voice": voice,
            "format_ratio": format_ratio,
            "duration_mode": duration_mode,
        },
        "topic": text,
        "domain": domain,
        "format_ratio": format_ratio,
        "art_style": f"topic_{domain}",
        "director_notes": notes,
        "scenes": scenes,
    }
    if plan:
        _apply_plan_to_scenes(scenes, plan)
    else:
        _apply_voice_language(scenes, text, voice)
    selection = _inject_assets(scenes, text, domain, notes)
    timeline["assets"] = {
        "palette": selection["palette_entry"],
        "background": selection["background"],
        "font": selection["font"],
        "summary": asset_summary(selection),
    }
    # Sequential pre-render timeline so the blueprint storyboard shows real
    # start/end times instead of 0.00 (refined against measured TTS audio later).
    cursor = 0.0
    for scene in scenes:
        dur = max(0.5, _num(scene.get("duration"), 3.0))
        scene["start_time"] = round(cursor, 3)
        cursor += dur
        scene["end_time"] = round(cursor, 3)
        scene["duration"] = round(dur, 3)
    timeline["total_duration_sec"] = round(cursor, 2)
    validate_new_timeline(timeline)
    return timeline


def validate_new_timeline(timeline: Mapping[str, Any]) -> None:
    """Reject legacy engine/preset identifiers anywhere in a New blueprint."""
    # ``director_notes`` is the creator's free text; it must never be scanned for
    # engine/preset markers (they might innocently write words like "option 1").
    scan = {k: v for k, v in timeline.items() if k != "director_notes"} if isinstance(timeline, Mapping) else timeline
    encoded = json.dumps(scan, ensure_ascii=False, default=str).lower()
    for marker in LEGACY_MARKERS:
        if marker.lower() in encoded:
            raise ValueError(f"New NanoPro rejected legacy marker: {marker}")
    meta = timeline.get("meta_director") if isinstance(timeline, Mapping) else None
    reference_locked = bool(timeline.get("reference_locked")) if isinstance(timeline, Mapping) else False
    allowed_engine = {NEW_ENGINE_STYLE, "reference_locked_etl"}
    if not isinstance(meta, Mapping) or meta.get("engine_style") not in allowed_engine:
        raise ValueError("New NanoPro blueprint is missing a supported engine marker")
    scenes = timeline.get("scenes") if isinstance(timeline, Mapping) else None
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("New NanoPro blueprint has no scenes")
    reference_locked = bool(timeline.get("reference_locked"))
    for scene in scenes:
        if reference_locked:
            if scene.get("routed_engine") != "Reference-Locked ETL Explainer":
                raise ValueError("Reference mode contains a non-reference routed engine")
            if scene.get("visual_type") != "reference_scene":
                raise ValueError("Reference mode contains a generic visual block")
            data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
            if not data.get("reference_asset"):
                raise ValueError("Reference mode scene is missing its reference asset")
        else:
            if scene.get("routed_engine") != "Auto (Topic-Matched)":
                raise ValueError("New NanoPro scene contains a non-isolated routed engine")
            if scene.get("visual_type") != "topic_block":
                raise ValueError("New NanoPro scene contains a non-isolated visual type")
