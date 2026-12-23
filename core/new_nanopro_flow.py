"""Pure helpers for the New NanoPro flow.

These helpers deliberately avoid API calls and shared Classic Studio behavior.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from core.visual_model_catalog import provider_neutral_director_prompt, route_visual_model

from core.asset_selector import (
    MOTION_PRIMITIVES,
    _detect_style_3d_family,
    asset_summary,
    motion_family,
    motion_primitive,
    select_reel_assets,
)
from core.clay_sprite_gen import ensure_topic_clay_sprite
from core.caption_focus_engine import DEFAULT_CAPTION_STYLE
from core.intent_parser import expand_structure, intent_focus, parse_intent, tone_palette
from core.public_hero_cards import choose_public_icon
from core.reference_locked import fixed_etl_scenes
from core.repository_assets import (
    build_scene_asset_query,
    choose_repository_asset,
    normalize_github_repos,
    repository_asset_key,
)


AI_DIRECTOR_LAST_STATUS = "not_run"
# Raw response text + per-scene field/engine presence map from the most recent
# AI Director call. Surfaced only inside the studio debug panel so a blank tab
# is traceable to a missing provider field instead of a render bug.
AI_DIRECTOR_LAST_RAW = ""
AI_DIRECTOR_DIAGNOSTICS: Dict[str, Any] = {}

# Extended engine family keys shared with the render layer (see
# core.web_generative_engine._EXTRA_ENGINE_SPECS). Kept as a plain tuple so this
# flow module never has to import the Playwright engine at blueprint time.
_EXTRA_ENGINE_KEYS: Tuple[str, ...] = (
    "babylon", "anime", "typed", "particles", "d3", "echarts", "chartjs",
    "mermaid", "cytoscape", "rough", "two", "matter",
    "glsl", "webgpu", "framermotion", "popmotion", "lucide", "simpleicons",
    "skillicons", "paper", "theatre", "sigma", "rapier", "graphviz",
    "r3f", "flow", "tremor", "magicui",
    "p5", "fabric", "konva", "zdog", "pts",
    "plotly", "vis", "oplot",
    "hljs", "svgjs", "autoanimate",
    "litegraph", "regl",
)


def get_ai_director_status() -> str:
    """Return a safe provider status string for the UI and production contract."""
    return str(AI_DIRECTOR_LAST_STATUS or "not_run")


def get_ai_director_raw() -> str:
    """Return the last raw AI Director response text (for the debug panel)."""
    return str(AI_DIRECTOR_LAST_RAW or "")


def get_ai_director_diagnostics() -> Dict[str, Any]:
    """Return the last per-scene field/engine presence summary (debug panel)."""
    return dict(AI_DIRECTOR_DIAGNOSTICS)


def _set_ai_director_status(value: str) -> None:
    global AI_DIRECTOR_LAST_STATUS
    AI_DIRECTOR_LAST_STATUS = str(value or "unknown")[:240]


def _plan_token_budget(provider: str, model: str = "") -> int:
    """Output-token budget for one AI plan response, per provider/model.

    8192 is only the *default* output ceiling of the Gemini/Claude APIs, not a
    hard limit: Gemini 2.5/3 Flash and Claude Sonnet accept far larger
    completions, so a single plan can request more and fit richer per-scene
    html/css/svg/js. Groq's free plan is throttled at ~8k tokens/minute, so its
    request stays at 8192; OpenRouter free models and Mistral stay conservative
    too. Override for all providers with NANOPRO_PLAN_MAX_TOKENS.
    """
    override = str(os.environ.get("NANOPRO_PLAN_MAX_TOKENS") or "").strip()
    if override.isdigit():
        return max(1024, int(override))
    if provider == "gemini":
        return 32768
    if provider == "claude":
        if "haiku" in model:
            return 8192
        if any(tag in model for tag in ("sonnet-4", "sonnet-5", "opus", "sonnet")):
            return 32768
        return 16384
    return 8192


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
            if pair[0] >= 2:
                resolution = "4K"
                label = f"{resolution} · {pair[1]} FPS"
            elif pair[0] >= 0.9:
                resolution = "1080p"
                label = f"{resolution} · {pair[1]} FPS"
            elif pair[0] >= 0.55:
                resolution = "720p"
                label = f"{resolution} · {pair[1]} FPS (fast cloud render)"
            else:
                resolution = "480p"
                label = f"{resolution} · {pair[1]} FPS (fast cloud render)"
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
    """Clamp chronological words to the nearest scene and keep their audio order."""
    bounds = [(int(s.get("scene_id", i + 1)), _num(s.get("start_time")), _num(s.get("end_time"))) for i, s in enumerate(scenes)]
    out: List[Dict[str, Any]] = []
    previous_end = 0.0
    ordered_words = sorted((dict(raw) for raw in words), key=lambda item: (_num(item.get("start")), _num(item.get("end"))))
    for word in ordered_words:
        original_start = _num(word.get("start"))
        match = next(((sid, lo, hi) for sid, lo, hi in bounds if lo - epsilon <= original_start <= hi + epsilon), None)
        if match is None and bounds:
            def distance_to_scene(bound: Tuple[int, float, float]) -> float:
                _, lo, hi = bound
                return lo - original_start if original_start < lo else (original_start - hi if original_start > hi else 0.0)
            match = min(bounds, key=distance_to_scene)
        scene_id, start, end = match if match else (None, 0.0, max(original_start + 0.01, _num(word.get("end"))))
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

    Labels are derived purely from the topic's own terms (no topic table), so the
    preview works for any subject instead of only a handful of hardcoded ones.
    """
    text = " ".join(str(topic or "").split())
    if not text:
        return ["Input", "Process", "Output", "Signal"]
    labels = [term[:14] for term in _topic_terms(text)[:3]]
    for filler in ("Context", "Flow", "Result", "Signal"):
        if len(labels) >= 4:
            break
        labels.append(filler)
    return labels[:4]


def preview_status(topic: str) -> str:
    """Describe the static preview state without implying generation has started."""
    return "Topic matched" if str(topic or "").strip() else "Ready for topic"


def preview_plan(topic: str, notes: str = "") -> Dict[str, Any]:
    """Deterministic plan for the pre-generation 9:16 preview.

    Reuses the *same* topic/notes parsing and domain classification as the real
    blueprint, so the static preview shows the structure the reel will actually
    use — labels, domain, intent, first-scene archetype, palette and motion
    primitive — instead of a fixed sample layout. No topic name is hardcoded.
    """
    text = " ".join(str(topic or "").split())
    if not text:
        general = _DOMAIN_PROFILES["general"]
        return {
            "labels": ["Input", "Process", "Output", "Signal"],
            "domain": "general",
            "domain_label": str(general["label"]),
            "kicker": str(general["kicker"]),
            "intent_label": "Topic flow",
            "archetype": "pipeline",
            "scene_count": 4,
            "palette": list(general["palette"]),
            "motion": MOTION_PRIMITIVES[0],
            "varied": False,
            "style_variant": STYLE_VARIANTS[0],
            "caption": str(general["label"]),
        }
    intent = parse_intent(text, notes)
    domain = _topic_domain(text)
    profile = _DOMAIN_PROFILES.get(domain, _DOMAIN_PROFILES["general"])
    diversity = bool(intent["tone"].get("variety"))
    rotation = _archetype_rotation(notes, diversity)
    archetypes = list(dict.fromkeys(list(intent["archetype_bias"]) + list(profile.get("archetypes") or ["pipeline", "hub", "timeline"])))
    intent_label = str(intent.get("primary_label") or "").strip() or "Topic flow"
    caption = f"{profile['label']} · {intent_label}" + (" · varied style" if diversity else "")
    return {
        "labels": topic_preview_labels(text),
        "domain": domain,
        "domain_label": str(profile.get("label") or "Topic Flow"),
        "kicker": str(profile.get("kicker") or "TOPIC · LIVE FLOW"),
        "intent_label": intent_label,
        "archetype": archetypes[rotation % len(archetypes)],
        "scene_count": _plan_scene_count(text, notes, "auto", _topic_terms(text)),
        "palette": tone_palette(list(profile.get("palette") or _DOMAIN_PROFILES["general"]["palette"]), intent["tone"]),
        "motion": motion_primitive(None, rotation),
        "varied": diversity,
        "style_variant": STYLE_VARIANTS[(rotation + _style_rotation(text, notes, diversity)) % len(STYLE_VARIANTS)],
        "caption": caption,
    }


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
        if len(cleaned) >= 3 and cleaned.lower() not in _TOPIC_STOPWORDS:
            if cleaned.lower() not in {x.lower() for x in terms}:
                terms.append(cleaned)
    return terms or ["Core Concept"]


def _topic_risk(topic: str, terms: Sequence[str]) -> str:
    lowered = str(topic or "").lower()
    risk_words = ("failure", "fail", "risk", "pitfall", "bottleneck", "latency", "timeout", "duplicate", "loss", "security", "incident", "outage")
    found = next((word for word in risk_words if word in lowered), "")
    return f"Check {found} before production rollout" if found else ""


def _inject_assets(
    scenes: List[Dict[str, Any]],
    topic: str,
    domain: str,
    notes: str = "",
    tone: Mapping[str, Any] | None = None,
    variation_run: int = 0,
) -> Dict[str, Any]:
    """Attach manifest-selected assets to every scene.

    When ``variation_run`` > 0, each generation of the same topic rotates
    through distinct dark backgrounds, color palettes, 3D motions, icons, and
    presentation frame treatments so repeated runs produce genuinely fresh visuals.
    """
    roles = ["trap" if scene.get("risk_alerts") else str(scene.get("role") or "content") for scene in scenes]
    archetypes = [str((scene.get("visual_data") or {}).get("archetype") or "") for scene in scenes]
    variety = bool((tone or {}).get("variety")) or int(variation_run or 0) > 0
    scene_contexts = [
        {
            "title": str((scene.get("visual_data") or {}).get("title") or scene.get("title") or ""),
            "stage": str((scene.get("visual_data") or {}).get("subtitle") or ""),
            "narration": str(scene.get("narration") or ""),
            "archetype": archetypes[idx] if idx < len(archetypes) else "",
        }
        for idx, scene in enumerate(scenes)
    ]
    selection = select_reel_assets(
        topic,
        domain,
        len(scenes),
        roles=roles,
        notes=notes,
        archetypes=archetypes,
        variety=variety,
        scene_contexts=scene_contexts,
        variation_seed=int(variation_run or 0),
    )
    palette = selection["palette"]
    palette_list = [palette[k] for k in ("base", "surface", "primary", "secondary", "accent")]
    if tone:
        palette_list = tone_palette(palette_list, dict(tone))
    backgrounds = selection.get("backgrounds") or []
    scene_visuals = selection.get("scene_visuals") or []
    transitions = selection.get("transitions") or []
    code_snippets = selection.get("code_snippets") or []
    charts_graphs = selection.get("charts_graphs") or []
    interactive_motions = selection.get("interactive_motions") or []
    brand_logos = selection.get("brand_logos") or []
    brand_badges = selection.get("brand_badges") or []
    extended_visuals = selection.get("extended_visuals") or []
    it_hero_card = selection.get("it_hero_card") or None
    clay_sprites = selection.get("clay_3d") or []
    style_offset = _style_rotation(topic, notes, variety) + int(variation_run or 0)
    used_primitives: set = set()
    for idx, scene in enumerate(scenes):
        data = scene.setdefault("visual_data", {})
        data["domain"] = domain
        data["palette"] = palette_list
        data["palette_meta"] = palette
        # Per-scene presentation variant (frame/card/backdrop treatment). Cycles
        # so consecutive scenes never share one look; a "different style" note
        # shifts the cycle so the whole reel's presentation changes too.
        data["style_variant"] = STYLE_VARIANTS[(idx + style_offset) % len(STYLE_VARIANTS)]
        background = backgrounds[idx] if idx < len(backgrounds) else selection["background"]
        data["background"] = (background or {}).get("path")
        scene_visual = scene_visuals[idx] if idx < len(scene_visuals) else None
        data["scene_visual"] = (scene_visual or {}).get("path")
        data["scene_visual_category"] = (scene_visual or {}).get("category")
        data["it_hero_card"] = (it_hero_card or {}).get("path") if idx == 0 else None
        transition = transitions[idx] if idx > 0 and idx < len(transitions) else None
        data["transition"] = (transition or {}).get("path")
        code_snippet = code_snippets[idx] if idx < len(code_snippets) else None
        data["code_snippet"] = (code_snippet or {}).get("path")
        chart_graph = charts_graphs[idx] if idx < len(charts_graphs) else None
        data["chart_graph"] = (chart_graph or {}).get("path")
        im = interactive_motions[idx] if idx < len(interactive_motions) else None
        data["interactive_motion"] = (im or {}).get("path")
        data["interactive_motion_category"] = (im or {}).get("category")
        bl = brand_logos[idx] if idx < len(brand_logos) else None
        bb = brand_badges[idx] if idx < len(brand_badges) else None
        data["brand_icon"] = (bb or {}).get("path") or (bl or {}).get("path")
        if (bb or {}).get("label"):
            data["brand_label"] = str(bb["label"])
        ev = extended_visuals[idx] if idx < len(extended_visuals) else None
        data["extended_visual"] = (ev or {}).get("path")
        data["extended_visual_category"] = (ev or {}).get("category")
        clay_sprite = clay_sprites[idx] if idx < len(clay_sprites) else None
        data["clay_3d"] = (clay_sprite or {}).get("path")
        data["style_3d_family"] = str(selection.get("style_3d_family") or "claymorphism")
        data["font"] = selection["font"]["path"]
        data["font_bold"] = selection["font"]["bold_path"]
        scene_icons = (selection.get("icons_by_scene") or [])[idx] if idx < len(selection.get("icons_by_scene") or []) else []
        data["icons"] = [i["path"] for i in scene_icons if i]
        data["icon"] = data["icons"][0] if data["icons"] else None
        motion = selection["motion"][idx] if idx < len(selection["motion"]) else None
        data["motion"] = (motion or {}).get("path")
        # Per-scene motion profile: derived from the scene's own manifest motion
        # asset (its pattern tag -> an animated primitive), so scenes animate
        # differently instead of sharing one default effect. A primitive already
        # used in the reel is rotated away while unused primitives remain.
        primitive = motion_primitive(motion, idx)
        if primitive in used_primitives and len(used_primitives) < len(MOTION_PRIMITIVES):
            start = MOTION_PRIMITIVES.index(primitive)
            for offset in range(1, len(MOTION_PRIMITIVES)):
                candidate = MOTION_PRIMITIVES[(start + offset) % len(MOTION_PRIMITIVES)]
                if candidate not in used_primitives:
                    primitive = candidate
                    break
        used_primitives.add(primitive)
        data["motion_family"] = motion_family(motion)
        data["motion_profile"] = primitive
        caption = selection["captions_ui"][idx] if idx < len(selection["captions_ui"]) else None
        data["caption_ui"] = (caption or {}).get("path")
        cue = selection["sfx"][idx] if idx < len(selection["sfx"]) else "whoosh"
        data["sfx_cue"] = cue
        scene["sfx_cue"] = cue
    return selection


# --- Dynamic role/beat-aware narration ---------------------------------------
# A reel is narrated by *narrative beat* — a scene's structural position in the
# story (opening hook -> core mechanisms -> execution/reliability -> failure &
# trade-offs -> optimisation -> practical application -> takeaway). Every beat
# owns a DISTINCT sentence pattern, and every slot is filled from the topic's and
# director-notes' own terms plus the scene's on-screen labels.
#
# There is deliberately NO topic table and NO per-topic branch here: the exact
# same code narrates SQL, Python, AWS, Snowflake, Docker, Kubernetes, APIs, AI
# Agents, RAG, MCP, Power BI, or anything typed next, because it only ever reads
# the words the user supplied.
_MIDDLE_BEATS: tuple = (
    "mechanism", "component", "execution", "reliability",
    "failure", "tradeoff", "optimization", "application",
)
_EN_BEATS: Dict[str, str] = {
    "hook": "Here's the useful bit about {anchor}: {lead} is where it starts.",
    "question": "Quick question: what does {lead} actually do here?",
    "answer": "Simply put, {secondary} helps {lead} reach the right result.",
    "mechanism": "{lead} takes the input; then {secondary} moves it forward.",
    "component": "Here, {lead} links {secondary} to the next step.",
    "execution": "{lead} runs first, while {secondary} keeps things in sync.",
    "reliability": "When load rises, {lead} and {secondary} still need to line up.",
    "failure": "If {lead} slips, {secondary} is usually where things stall.",
    "tradeoff": "Make {lead} faster, and {secondary} may take the hit.",
    "optimization": "Tune {lead} first; then check whether {secondary} improved.",
    "application": "Try {lead} on a small case before adding {secondary}.",
    "summary": "For {anchor}, the key is keeping {lead} and {secondary} in sync.",
}
_HI_BEATS: Dict[str, str] = {
    "hook": "{anchor} में असली खेल तो {lead} से शुरू होता है।",
    "question": "सोचो, असल में यहाँ {lead} क्या काम करता है?",
    "answer": "सिंपल भाषा में, {secondary} ही {lead} को सही output तक ले जाता है।",
    "mechanism": "पहले {lead} input लेता है, फिर {secondary} उसे आगे बढ़ाता है।",
    "component": "यहाँ {lead} सीधे {secondary} को अगले step से जोड़ता है।",
    "execution": "जैसे ही {lead} चलता है, {secondary} तुरंत state update करता है।",
    "reliability": "लोड बढ़ने पर भी {lead} और {secondary} का तालमेल रहना चाहिए।",
    "failure": "वरना अगर {lead} अटका, तो {secondary} भी वहीं रुक जाएगा।",
    "tradeoff": "अक्सर {lead} तेज़ करने पर {secondary} पर थोड़ा असर पड़ता है।",
    "optimization": "तो पहले {lead} को tune करो, फिर देखो {secondary} कितना सुधारता है।",
    "application": "पहले छोटे case पर {lead} test करो, तब {secondary} लगाओ।",
    "summary": "बस यही फंडा है, {anchor} के लिए {lead} और {secondary} साथ रखो।",
}
_MR_BEATS: Dict[str, str] = {
    "hook": "{anchor} मध्ये खरी सुरुवात {lead} पासून होते.",
    "question": "एक मिनिट विचार करा, इथे {lead} नेमकं काय करतं?",
    "answer": "सोप्या भाषेत, {secondary} मुळे {lead} अचूक result देतं.",
    "mechanism": "आधी {lead} input घेतं, आणि मग {secondary} ते पुढे नेतं.",
    "component": "इथे {lead} थेट {secondary} ला पुढच्या step शी जोडतं.",
    "execution": "{lead} सुरू झालं की {secondary} लगेच state update करतं.",
    "reliability": "लोड वाढला तरी {lead} आणि {secondary} चं sync टिकायला हवं.",
    "failure": "नाहीतर {lead} अडलं की {secondary} सुद्धा पुढे सरकत नाही.",
    "tradeoff": "कधी {lead} fast केलं तर {secondary} वर थोडा load येतो.",
    "optimization": "म्हणून आधी {lead} नीट tune करा, मग {secondary} तपासा.",
    "application": "आधी छोट्या case वर {lead} वापरा, नंतरच {secondary} जोडा.",
    "summary": "{anchor} साठी एकच नियम, {lead} आणि {secondary} नेहमी sync मध्ये ठेवा.",
}
_BEATS_BY_LANG: Dict[str, Dict[str, str]] = {"en": _EN_BEATS, "hi": _HI_BEATS, "mr": _MR_BEATS}


def _scene_beats(roles: Sequence[str], structure: Sequence[str] | None = None) -> List[str]:
    """Map scene roles/positions onto the narrative beat progression.

    When ``structure`` (an intent beat skeleton from ``core.intent_parser``) is
    supplied it is expanded to the scene count and used as the beat order, so a
    "compare"/"step by step"/"mcq"/"pitfall" instruction reshapes the script. A
    risk scene still forces the ``failure`` beat. Without a skeleton the beats
    fall back to the neutral position-based progression. This depends only on
    scene position/count and the supplied skeleton, never on the topic.
    """
    count = len(roles)
    if structure:
        beats = expand_structure(structure, count)
        for idx, role in enumerate(roles):
            if str(role or "").lower() == "trap":
                beats[idx] = "failure"
        return beats
    beats: List[Optional[str]] = []
    middle_positions: List[int] = []
    for idx, role in enumerate(roles):
        label = str(role or "content")
        if idx == 0 or label == "hook":
            beats.append("hook")
        elif idx == count - 1 or label == "summary":
            beats.append("summary")
        elif label == "trap":
            beats.append("failure")
        else:
            beats.append(None)
            middle_positions.append(idx)
    total = len(middle_positions)
    for order, idx in enumerate(middle_positions):
        slot = 0 if total <= 1 else round(order * (len(_MIDDLE_BEATS) - 1) / (total - 1))
        beats[idx] = _MIDDLE_BEATS[slot]
    return [b or "mechanism" for b in beats]


def _narrate_beat(beat: str, lang: str, anchor: str, domain_label: str, lead: str, secondary: str) -> str:
    patterns = _BEATS_BY_LANG.get(lang, _EN_BEATS)
    template = patterns.get(beat) or patterns["mechanism"]
    return template.format(anchor=anchor, domain=str(domain_label or "topic").lower(), lead=lead, secondary=secondary)


def _estimate_seconds(narration: str) -> float:
    """Rough spoken-length estimate (~2.6 words/sec) for fast 9:16 micro-beats."""
    words = len([w for w in str(narration or "").split() if any(ch.isalnum() for ch in w)])
    return round(max(1.6, words / 2.6), 2)


# --- Dynamic pacing ----------------------------------------------------------
# Scene count and per-scene duration match short-form Reels/Shorts pacing:
# dynamic visual cuts (1.6-2.8s average per cut) scaled by topic depth and
# chosen mode rather than locking every video at 12 scenes / 45-55s.
_WORDS_PER_SEC = 2.45         # natural energetic conversational Reels speaking rate
_MIN_SCENE_SEC = 1.6          # crisp short-form scene floor
_MAX_SCENE_SEC = 10.0         # keep individual Reels scenes snappy
_MODE_MIN_SCENE_SEC: Dict[str, float] = {
    "short": 1.5,
    "auto": 1.8,
    "smooth": 2.6,
    "standard": 2.1,
    "deep_dive": 2.5,
}
_PACE_CEILING: Dict[str, float] = {
    "short": 28.0, "smooth": 44.0, "standard": 58.0, "deep_dive": 105.0, "auto": 42.0,
}
_SCENE_BOUNDS: Dict[str, Tuple[int, int]] = {
    # HTML 2.5D needs a full AI code bundle per scene, and one plan response
    # shares one plan-response token budget. Fewer scenes therefore leave enough
    # room for genuinely rich html/css/svg/js per scene instead of thin echoes.
    "ai": (6, 14),
    "short": (6, 9), "smooth": (6, 9), "standard": (7, 11), "deep_dive": (9, 13), "auto": (6, 10),
}
_PACE_WINDOWS: Dict[str, Tuple[float, float, float]] = {
    "short": (18.0, 28.0, 23.0),
    "smooth": (26.0, 44.0, 34.0),
    "standard": (35.0, 58.0, 46.0),
    "deep_dive": (60.0, 105.0, 80.0),
    "auto": (22.0, 42.0, 30.0),
}
# AI mode lets the provider choose the count, but every scene still renders one
# full AI html/css/svg/js bundle out of a single shared plan-response token
# budget, so the choice stays bounded to keep each card genuinely rich.
_AI_SCENE_MIN, _AI_SCENE_MAX = _SCENE_BOUNDS["ai"]

# Single source of truth for the Duration dropdown: labels are derived from the
# pacing tables above so the UI can never advertise a scene/runtime range that
# the engine no longer uses.
_DURATION_MODE_LABELS: Dict[str, str] = {
    "ai": "🤖 AI Decides",
    "auto": "⚡ Dynamic Auto",
    "smooth": "🧈 Smooth Explainer",
    "short": "⏱️ Viral Shorts",
    "standard": "🎬 Standard",
    "deep_dive": "🧠 Deep-Dive",
}
_DURATION_MODE_HINTS: Dict[str, str] = {
    "ai": "Reads your topic, notes and every left-panel setting, then picks the scene count and runtime itself.",
    "auto": "Balanced dynamic pacing with a crisp visual cut every couple of seconds.",
    "smooth": "Calm comprehension pace for explainers that need a beat to land.",
    "short": "Super-crisp rapid format for a single trick, hook or MCQ.",
    "standard": "Steady step-by-step walkthrough with continuous visual change.",
    "deep_dive": "Full multi-step architecture split into brisk visual cuts.",
}


def duration_mode_options() -> List[Tuple[str, str]]:
    """Return (key, label) Duration options with ranges read from the engine tables."""
    options: List[Tuple[str, str]] = [
        ("ai", f"{_DURATION_MODE_LABELS['ai']} (scenes & length from left panel) [Recommended]")
    ]
    for key in ("auto", "smooth", "short", "standard", "deep_dive"):
        lo, hi = _SCENE_BOUNDS[key]
        low_s, high_s, _ = _PACE_WINDOWS[key]
        options.append((key, f"{_DURATION_MODE_LABELS[key]} ({lo}–{hi} Scenes · {low_s:.0f}–{high_s:.0f}s)"))
    return options


def duration_mode_hint(key: str) -> str:
    """Return the one-line caption shown under the Duration dropdown."""
    key = str(key or "ai").lower()
    if key == "ai":
        return f"{_DURATION_MODE_HINTS['ai']} (~{_AI_SCENE_MIN}–{_AI_SCENE_MAX} scenes)"
    lo, hi = _SCENE_BOUNDS.get(key, _SCENE_BOUNDS["auto"])
    low_s, high_s, _ = _PACE_WINDOWS.get(key, _PACE_WINDOWS["auto"])
    return f"{lo}–{hi} scenes · {low_s:.0f}–{high_s:.0f}s: {_DURATION_MODE_HINTS.get(key, '')}"


# Sentinel shown at the top of the AI-managed left-panel controls. When a control
# keeps this value the Director derives it from the topic + notes instead.
AI_STUDIO_SENTINEL = "🤖 AI Decides"

_VALID_CAPTION_STYLES = (
    "tech_keyword_anchor", "beat_word_pulse", "vox_keyword_pair", "karaoke_pop",
    "clean_minimal", "static_bottom", "off",
)
_VALID_BGM_STYLES = ("lofi_cyber", "dark_cyber_suspense", "upbeat_electro_pulse", "none")


def auto_studio_picks(topic: str, notes: str = "") -> Dict[str, str]:
    """Derive voice gender, caption style, hero theme and BGM from the topic + notes.

    Deterministic and offline (no extra API call): reuses the parsed intent tone
    plus topic wording so every control left on ``🤖 AI Decides`` still yields a
    single coherent voice + visuals + audio bed for the reel.
    """
    try:
        intent = parse_intent(topic, notes)
    except Exception:  # pragma: no cover - intent parsing must never break the UI
        intent = {}
    tone = intent.get("tone") if isinstance(intent, dict) else {}
    tone_labels = " ".join(str(v) for v in ((tone or {}).get("labels") or [])).lower()
    blob = f"{topic} {notes} {tone_labels}".lower()
    dark = any(w in blob for w in ("neon", "cyber", "dark", "hack", "security", "breach", "attack", "threat", "glitch", "future"))
    clean = any(w in blob for w in ("clean", "minimal", "simple", "light", "calm", "soft", "beginner", "basics", "intro", "guide"))
    technical = any(w in blob for w in ("architecture", "system", "sql", "database", "pipeline", "etl", "infra", "kubernetes", "docker", "api", "backend", "server", "engineering", "performance", "optimization", "latency", "scaling"))
    story = any(w in blob for w in ("story", "journey", "mistake", "interview", "experience", "learn", "lesson"))
    if clean and not dark:
        return {"voice_mode": "👩 Female", "caption_style": "clean_minimal", "hero_theme": "light", "bgm_style": "none"}
    if dark:
        return {"voice_mode": "👨 Male", "caption_style": "tech_keyword_anchor", "hero_theme": "neon_cyberpunk", "bgm_style": "dark_cyber_suspense"}
    if story:
        return {"voice_mode": "👩 Female", "caption_style": "karaoke_pop", "hero_theme": "auto", "bgm_style": "lofi_cyber"}
    if technical:
        return {"voice_mode": "👨 Male", "caption_style": "tech_keyword_anchor", "hero_theme": "auto", "bgm_style": "upbeat_electro_pulse"}
    return {"voice_mode": "👨 Male", "caption_style": DEFAULT_CAPTION_STYLE, "hero_theme": "auto", "bgm_style": "lofi_cyber"}


# Relative on-screen time per narrative beat: the opening hook and the closing
# takeaway stay snappy while the mechanism/execution beats get room to breathe.
_BEAT_PACE: Dict[str, float] = {
    "hook": 0.90, "question": 1.05, "answer": 1.05, "mechanism": 1.10,
    "component": 1.00, "execution": 1.10,
    "reliability": 1.00, "failure": 1.05, "tradeoff": 1.00,
    "optimization": 1.05, "application": 1.00, "summary": 0.92,
}
# Domain-agnostic *complexity* descriptors (never topic names): they only signal
# that the user asked for a broader explanation.
_DEPTH_MARKERS = (
    "architecture", "pipeline", "distributed", "end-to-end", "internals",
    "performance", "optimization", "optimisation", "scaling", "migration",
    "concurrency", "throughput", "latency", "tradeoff", "trade-off",
    "comparison", "production", "advanced", "deep",
)


def _topic_depth(text: str, notes: str = "") -> int:
    """Estimate how much explanation a topic needs from the user's own words.

    Combines the number of distinct terms, how many ideas the topic packs
    (separators/connectors), generic complexity descriptors, and how detailed
    the director notes are. Every signal is domain-agnostic.
    """
    body = " ".join(str(text or "").split())
    lowered = body.lower()
    padded = f" {lowered} "
    terms = _topic_terms(body)
    separators = sum(lowered.count(sym) for sym in (",", ";", "/", "|", "&", "+"))
    connectors = sum(1 for word in (" and ", " vs ", " versus ", " with ", " into ", " plus ") if word in padded)
    markers = sum(1 for marker in _DEPTH_MARKERS if marker in lowered)
    note_words = len([w for w in str(notes or "").split() if any(ch.isalnum() for ch in w)])
    note_bonus = 2 if note_words >= 12 else (1 if note_words >= 5 else 0)
    return len(terms) + separators + connectors + markers + note_bonus


def _plan_scene_count(text: str, notes: str, duration_mode: str, terms: Sequence[str] | None = None) -> int:
    """Choose a dynamic scene count from topic depth, director notes and pacing mode.

    Fewer, denser scenes keep short-form pacing while leaving each scene enough
    of the shared plan-response token budget to carry a full AI html/css/svg/js card.
    Simple focused topics stay compact while multi-concept architecture topics
    expand toward the mode's ceiling set in ``_SCENE_BOUNDS``.
    """
    lo, hi = _SCENE_BOUNDS.get(str(duration_mode or "auto").lower(), _SCENE_BOUNDS["auto"])
    depth = _topic_depth(text, notes)
    span = max(1, hi - lo)
    step = max(0, min(span, (depth - 3) * span // 11))
    return int(lo + step)


def _allocate_scene_durations(
    scenes: List[Dict[str, Any]], duration_mode: str,
    structure: Sequence[str] | None = None, speech_rate_pct: int = 0,
) -> float:
    """Assign each scene a duration from its spoken length and narrative beat.

    A scene's share follows its narration word count (falling back to its
    on-screen labels) shaped by a small per-beat pacing factor, so scenes are
    never identical slices. An optional intent beat skeleton keeps pacing aligned
    with the reshaped script. Per-scene and whole-reel values are clamped to safe
    9:16 short-form bounds. Returns the total seconds.
    """
    if not scenes:
        return 0.0
    mode = str(duration_mode or "auto").lower()
    mode_min = _MODE_MIN_SCENE_SEC.get(mode, _MIN_SCENE_SEC)
    wps = 2.22 if mode == "smooth" else (_WORDS_PER_SEC if mode != "short" else 2.65)
    if mode == "ai":
        # Faster selected TTS speech reduces the predicted narration runtime.
        wps *= max(0.75, min(1.35, 1.0 + _num(speech_rate_pct) / 100.0))
    beats = _scene_beats([str(scene.get("role") or "content") for scene in scenes], structure)
    durations: List[float] = []
    for idx, scene in enumerate(scenes):
        narration = str(scene.get("narration") or scene.get("narration_hinglish") or "")
        words = len([w for w in narration.split() if any(ch.isalnum() for ch in w)])
        if words <= 0:
            data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
            words = len(data.get("blocks") or []) or 3
        seconds = max(mode_min, words / wps) * _BEAT_PACE.get(beats[idx], 1.0)
        durations.append(max(mode_min, min(_MAX_SCENE_SEC, seconds)))
    # AI mode derives total runtime from the provider's actual narration; do not
    # silently apply the Dynamic Auto preset's 42-second ceiling.
    ceiling = _PACE_CEILING.get(mode, 0.0 if mode == "ai" else _PACE_CEILING["auto"])
    if mode == "auto":
        # Keep simple 9-11 scene reels ~22-30s and rich 12-16 scene reels ~32-42s (~1.8-2.7s/cut).
        ceiling = min(42.0, max(22.0, round(len(scenes) * 2.65, 2)))
    elif mode == "smooth":
        ceiling = min(44.0, max(26.0, round(len(scenes) * 3.65, 2)))
    total = sum(durations)
    if total > ceiling > 0:
        factor = ceiling / total
        durations = [max(mode_min, min(_MAX_SCENE_SEC, value * factor)) for value in durations]
    if mode in _PACE_WINDOWS:
        low, high, preferred = _PACE_WINDOWS[mode]
        if mode == "auto":
            high = ceiling
            low = min(high, max(22.0, round(len(scenes) * 2.1, 2)))
            preferred = min(high, max(low, round(len(scenes) * 2.45, 2)))
        elif mode == "smooth":
            high = ceiling
            low = min(high, max(26.0, round(len(scenes) * 3.0, 2)))
            preferred = min(high, max(low, round(len(scenes) * 3.55, 2)))
        total = sum(durations)
        target = min(high, max(low, preferred))
        if total < low:
            factor = target / max(0.01, total)
            durations = [min(_MAX_SCENE_SEC, max(mode_min, value * factor)) for value in durations]
            remaining = target - sum(durations)
            for idx in range(len(durations)):
                if remaining <= 0.01:
                    break
                room = _MAX_SCENE_SEC - durations[idx]
                add = min(room, remaining)
                durations[idx] += add
                remaining -= add
    for scene, value in zip(scenes, durations):
        scene["duration"] = round(value, 3)
    if ceiling > 0:
        excess = round(sum(float(sc["duration"]) for sc in scenes) - ceiling, 3)
        if excess > 0:
            last_dur = float(scenes[-1]["duration"])
            scenes[-1]["duration"] = round(max(mode_min, last_dur - excess), 3)
    return round(sum(float(sc["duration"]) for sc in scenes), 3)


def _apply_dynamic_narration(
    scenes: List[Dict[str, Any]], topic: str, domain_label: str, voice: str, notes: str = "", overwrite_english: bool = True, structure: Sequence[str] | None = None, lang_override: str = ""
) -> List[Dict[str, Any]]:
    """Write role/beat-aware narration in the selected language for every scene.

    Terms are pulled from the topic and the director notes, then the scene's own
    on-screen labels take priority, so each scene's line is grounded in what it
    actually shows. ``structure`` is an optional intent beat skeleton that
    reshapes the beat order. English voices keep any curated narration unless
    ``overwrite_english`` is set (used by the default dynamic flow).
    """
    lang = lang_override or _content_language(voice)
    text = " ".join(str(topic or "").split())
    anchor = " ".join(_topic_terms(text)[:3]) or text[:42] or "this topic"
    term_pool = _topic_terms(text) + (_topic_terms(notes) if str(notes or "").strip() else [])
    if not term_pool:
        term_pool = ["this concept", "the next step"]
    beats = _scene_beats([str(scene.get("role") or "content") for scene in scenes], structure)
    for idx, scene in enumerate(scenes):
        current = str(scene.get("narration") or "").strip()
        if lang == "en" and not overwrite_english and current:
            scene["narration_hinglish"] = str(scene.get("narration_hinglish") or current)
            scene["duration"] = _estimate_seconds(current)
            continue
        data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
        blocks = [str((b.get("label") if isinstance(b, dict) else b) or "").strip() for b in (data.get("blocks") or [])]
        blocks = [b for b in blocks if b]
        lead = blocks[0] if blocks else term_pool[idx % len(term_pool)]
        secondary = blocks[1] if len(blocks) > 1 else term_pool[(idx + 1) % len(term_pool)]
        narration = _narrate_beat(beats[idx], lang, anchor, domain_label, lead, secondary)
        scene["narration"] = narration
        scene["narration_hinglish"] = narration
        scene["duration"] = _estimate_seconds(narration)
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
    cleaned = re.sub(r"```(?:json)?", "", str(text), flags=re.IGNORECASE).replace("```", "")
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        payload = cleaned[start:end + 1]
        # Be tolerant of the common trailing-comma defect from non-JSON-mode
        # providers while still validating the final object with json.loads.
        payload = re.sub(r",\s*([}\]])", r"\1", payload)
        obj = json.loads(payload)
    except (ValueError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def _valid_scene_plan_response(text: str, expected_count: int | None = None) -> bool:
    """Accept only a complete scene-plan JSON object, never prose or partial output."""
    obj = _parse_json_object(text)
    scenes = obj.get("scenes") if isinstance(obj, dict) else None
    if not isinstance(scenes, list) or not scenes:
        return False
    if expected_count is not None and len(scenes) != expected_count:
        return False
    return all(
        isinstance(scene, Mapping)
        and str(scene.get("title") or "").strip()
        and str(scene.get("narration") or "").strip()
        for scene in scenes
    )


def _summarize_plan_diagnostics(raw_scenes: Any, raw_text: str) -> Dict[str, Any]:
    """Build the per-scene presence map shown by the studio debug panel.

    Reports exactly which visual_code keys the provider returned (core fields +
    the extended engine family) so a blank engine tab is traceable to a missing
    AI field instead of a render bug. Mirrors the triple-source lookup used when
    the plan is applied to the scenes.
    """
    scenes = raw_scenes if isinstance(raw_scenes, list) else []
    core_fields = ("html", "css", "svg", "js", "canvas", "three", "gsap", "rive", "lottie")
    rows: List[Dict[str, Any]] = []
    for idx, scene in enumerate(scenes):
        if not isinstance(scene, Mapping):
            continue
        vc = scene.get("visual_code") if isinstance(scene.get("visual_code"), Mapping) else {}
        vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}

        def _value(key: str) -> Any:
            return vc.get(key) or vd.get(key) or scene.get(key)

        core: Dict[str, bool] = {}
        for field in core_fields:
            val = _value(field)
            if field == "lottie":
                core[field] = bool(isinstance(val, Mapping) and val.get("layers"))
            else:
                core[field] = bool(str(val or "").strip())
        engines = [key for key in _EXTRA_ENGINE_KEYS if str(_value(key) or "").strip()]
        rows.append({
            "scene": idx + 1,
            "title": str(scene.get("title") or "").strip()[:48],
            "core": core,
            "engines": engines,
            "html_len": len(str(vc.get("html") or vd.get("html") or scene.get("html") or "")),
            "css_len": len(str(vc.get("css") or vd.get("css") or scene.get("css") or "")),
        })
    return {
        "raw_chars": len(str(raw_text or "")),
        "scene_count": len(rows),
        "total_engines": sum(len(row["engines"]) for row in rows),
        "scenes": rows,
    }


def _llm_complete_raw_json(prompt: str, temperature: float = 0.25) -> str:
    """Return any valid JSON object from Gemini -> Groq -> Claude -> OpenRouter -> Mistral.

    Used by secondary authoring passes (such as per-scene HTML 2.5D engine code)
    whose schema is ``{"engines": {...}}`` rather than a full ``{"scenes": [...]}`` plan.
    """
    try:
        import core.config as _cfg
    except Exception:
        return ""

    gemini_key = str(getattr(_cfg, "GEMINI_API_KEY", "") or "").strip()
    groq_key = str(getattr(_cfg, "GROQ_API_KEY", "") or "").strip()
    claude_keys = [
        k for k in dict.fromkeys([
            str(getattr(_cfg, "CLAUDE_API_KEY", "") or "").strip(),
            str(getattr(_cfg, "CLAUDE_API_KEY_1", "") or "").strip(),
        ]) if k
    ]
    openrouter_key = str(getattr(_cfg, "OPENROUTER_API_KEY", "") or "").strip()
    mistral_key = str(getattr(_cfg, "MISTRAL_API_KEY", "") or "").strip()

    if gemini_key:
        try:
            from google import genai
            try:
                client = genai.Client(api_key=gemini_key, http_options={"api_version": "v1beta", "timeout": 30000})
            except Exception:
                client = genai.Client(api_key=gemini_key)
            for model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest", "gemini-3-flash-preview"):
                try:
                    res = client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config={"response_mime_type": "application/json", "max_output_tokens": 16384},
                    )
                    out = (getattr(res, "text", "") or "").strip()
                    if out and isinstance(_parse_json_object(out), dict):
                        return out
                except Exception:
                    continue
        except Exception:
            pass
    if groq_key:
        try:
            from groq import Groq
            client = Groq(api_key=groq_key)
            for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
                try:
                    res = client.chat.completions.create(
                        model=model,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=float(temperature),
                        max_completion_tokens=8192,
                        timeout=30,
                        response_format={"type": "json_object"},
                    )
                    out = (res.choices[0].message.content or "").strip() if res.choices else ""
                    if out and isinstance(_parse_json_object(out), dict):
                        return out
                except Exception:
                    continue
        except Exception:
            pass
    if claude_keys:
        try:
            import requests
            for ckey in claude_keys:
                for cmodel in ("claude-3-5-haiku-latest", "claude-3-7-sonnet-latest"):
                    try:
                        resp = requests.post(
                            "https://api.anthropic.com/v1/messages",
                            headers={"x-api-key": ckey, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                            json={"model": cmodel, "max_tokens": 8192, "temperature": float(temperature), "messages": [{"role": "user", "content": prompt + "\n\nReturn ONLY raw JSON."}]},
                            timeout=30,
                        )
                        if resp.status_code == 200:
                            blocks = resp.json().get("content") or []
                            out = "".join(str(b.get("text") or "") for b in blocks if isinstance(b, dict)).strip()
                            if out and isinstance(_parse_json_object(out), dict):
                                return out
                        elif resp.status_code in (400, 401, 403):
                            break
                    except Exception:
                        continue
        except Exception:
            pass
    if openrouter_key:
        try:
            import requests
            for om in ("google/gemma-4-31b-it:free", "meta-llama/llama-3.3-70b-instruct:free"):
                try:
                    resp = requests.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json"},
                        json={"model": om, "messages": [{"role": "user", "content": prompt}], "temperature": float(temperature), "max_tokens": 8192},
                        timeout=30,
                    )
                    if resp.status_code == 200:
                        msg = (resp.json().get("choices") or [{}])[0].get("message") or {}
                        out = str(msg.get("content") or "").strip()
                        if out and isinstance(_parse_json_object(out), dict):
                            return out
                except Exception:
                    continue
        except Exception:
            pass
    if mistral_key:
        try:
            import requests
            for mm in ("mistral-small-latest", "open-mistral-nemo"):
                try:
                    resp = requests.post(
                        "https://api.mistral.ai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {mistral_key}", "Content-Type": "application/json"},
                        json={"model": mm, "messages": [{"role": "user", "content": prompt}], "temperature": float(temperature), "max_tokens": 8192, "response_format": {"type": "json_object"}},
                        timeout=30,
                    )
                    if resp.status_code == 200:
                        msg = (resp.json().get("choices") or [{}])[0].get("message") or {}
                        out = str(msg.get("content") or "").strip()
                        if out and isinstance(_parse_json_object(out), dict):
                            return out
                except Exception:
                    continue
        except Exception:
            pass
    return ""


def _llm_complete(prompt: str, temperature: float = 0.2) -> str:
    """Return a validated scene-plan JSON response, trying Gemini -> Groq -> Claude -> OpenRouter -> Mistral."""
    _set_ai_director_status("starting")
    try:
        import core.config as _cfg
    except Exception:
        _set_ai_director_status("provider_config_unavailable")
        return ""

    gemini_key = str(getattr(_cfg, "GEMINI_API_KEY", "") or "").strip()
    groq_key = str(getattr(_cfg, "GROQ_API_KEY", "") or "").strip()
    claude_keys = [
        k for k in dict.fromkeys([
            str(getattr(_cfg, "CLAUDE_API_KEY", "") or "").strip(),
            str(getattr(_cfg, "CLAUDE_API_KEY_1", "") or "").strip(),
        ]) if k
    ]
    openrouter_key = str(getattr(_cfg, "OPENROUTER_API_KEY", "") or "").strip()
    mistral_key = str(getattr(_cfg, "MISTRAL_API_KEY", "") or "").strip()

    match = re.search(r"Write EXACTLY\s+(\d+)\s+scenes", str(prompt), flags=re.IGNORECASE)
    expected_count = int(match.group(1)) if match else None
    last_err = ""
    if gemini_key:
        try:
            from google import genai

            try:
                client = genai.Client(api_key=gemini_key, http_options={"api_version": "v1beta", "timeout": 30000})
            except Exception:
                client = genai.Client(api_key=gemini_key)
            for model in (
                "gemini-3-flash-preview",
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
                "gemini-flash-lite-latest",
            ):
                try:
                    res = client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config={"response_mime_type": "application/json", "max_output_tokens": _plan_token_budget("gemini", model)},
                    )
                    text = (getattr(res, "text", "") or "").strip()
                    if text and _valid_scene_plan_response(text, expected_count):
                        _set_ai_director_status(f"gemini:{model}")
                        return text
                    last_err = f"gemini_invalid_json_or_scene_count:{model}"
                    _set_ai_director_status(last_err)
                except Exception as exc:
                    last_err = f"gemini_failed:{model}:{str(exc)[:120]}"
                    _set_ai_director_status(last_err)
        except Exception as exc:
            last_err = f"gemini_client_failed:{str(exc)[:160]}"
            _set_ai_director_status(last_err)
    if groq_key:
        try:
            from groq import Groq

            client = Groq(api_key=groq_key)
            for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
                try:
                    req_kw: Dict[str, Any] = {
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": float(temperature),
                        "max_completion_tokens": _plan_token_budget("groq", model),
                        "timeout": 30,
                        "response_format": {"type": "json_object"},
                    }
                    res = client.chat.completions.create(**req_kw)
                    text = (res.choices[0].message.content or "").strip() if res.choices else ""
                    if text and _valid_scene_plan_response(text, expected_count):
                        _set_ai_director_status(f"groq:{model}")
                        return text
                    last_err = f"groq_invalid_json_or_scene_count:{model}"
                    _set_ai_director_status(last_err)
                except Exception as exc:
                    last_err = f"groq_failed:{model}:{str(exc)[:120]}"
                    _set_ai_director_status(last_err)
        except Exception as exc:
            last_err = f"groq_client_failed:{str(exc)[:160]}"
            _set_ai_director_status(last_err)
    if claude_keys:
        try:
            import requests

            for k_idx, ckey in enumerate(claude_keys, 1):
                for cmodel in ("claude-sonnet-4-20250514", "claude-3-7-sonnet-latest", "claude-3-5-haiku-latest"):
                    try:
                        resp = requests.post(
                            "https://api.anthropic.com/v1/messages",
                            headers={
                                "x-api-key": ckey,
                                "anthropic-version": "2023-06-01",
                                "content-type": "application/json",
                            },
                            json={
                                "model": cmodel,
                                "max_tokens": _plan_token_budget("claude", cmodel),
                                "temperature": float(temperature),
                                "messages": [{"role": "user", "content": prompt + "\n\nReturn ONLY raw JSON."}],
                            },
                            timeout=30,
                        )
                        if resp.status_code == 200:
                            blocks = resp.json().get("content") or []
                            text = "".join(str(b.get("text") or "") for b in blocks if isinstance(b, dict)).strip()
                            if text and _valid_scene_plan_response(text, expected_count):
                                _set_ai_director_status(f"claude:{cmodel}#{k_idx}")
                                return text
                            last_err = f"claude_invalid_json_or_scene_count:{cmodel}"
                        else:
                            last_err = f"claude_http_{resp.status_code}:{cmodel}#{k_idx}"
                            _set_ai_director_status(last_err)
                            if resp.status_code in (400, 401, 403):
                                break  # try next key rather than burning models on unauthenticated/unfunded key
                    except Exception as exc:
                        last_err = f"claude_failed:{cmodel}:{str(exc)[:120]}"
                        _set_ai_director_status(last_err)
        except Exception as exc:
            last_err = f"claude_client_failed:{str(exc)[:160]}"
            _set_ai_director_status(last_err)
    if openrouter_key:
        try:
            import requests

            for om in ("google/gemma-4-31b-it:free", "meta-llama/llama-3.3-70b-instruct:free", "mistralai/mistral-small-3.1-24b-instruct:free"):
                try:
                    resp = requests.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json"},
                        json={
                            "model": om,
                            "messages": [{"role": "user", "content": prompt}],
                            "temperature": float(temperature),
                            "max_tokens": _plan_token_budget("openrouter", om),
                        },
                        timeout=30,
                    )
                    if resp.status_code == 200:
                        msg = (resp.json().get("choices") or [{}])[0].get("message") or {}
                        text = str(msg.get("content") or msg.get("reasoning") or "").strip()
                        if text and _valid_scene_plan_response(text, expected_count):
                            _set_ai_director_status(f"openrouter:{om}")
                            return text
                        last_err = f"openrouter_invalid_json:{om}"
                    else:
                        last_err = f"openrouter_http_{resp.status_code}:{om}"
                        _set_ai_director_status(last_err)
                except Exception as exc:
                    last_err = f"openrouter_failed:{om}:{str(exc)[:120]}"
                    _set_ai_director_status(last_err)
        except Exception as exc:
            last_err = f"openrouter_client_failed:{str(exc)[:160]}"
            _set_ai_director_status(last_err)
    if mistral_key:
        try:
            import requests

            for mm in ("mistral-small-latest", "open-mistral-nemo"):
                try:
                    resp = requests.post(
                        "https://api.mistral.ai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {mistral_key}", "Content-Type": "application/json"},
                        json={
                            "model": mm,
                            "messages": [{"role": "user", "content": prompt}],
                            "temperature": float(temperature),
                            "max_tokens": _plan_token_budget("mistral", mm),
                            "response_format": {"type": "json_object"},
                        },
                        timeout=30,
                    )
                    if resp.status_code == 200:
                        msg = (resp.json().get("choices") or [{}])[0].get("message") or {}
                        text = str(msg.get("content") or "").strip()
                        if text and _valid_scene_plan_response(text, expected_count):
                            _set_ai_director_status(f"mistral:{mm}")
                            return text
                        last_err = f"mistral_invalid_json:{mm}"
                    else:
                        last_err = f"mistral_http_{resp.status_code}:{mm}"
                        _set_ai_director_status(last_err)
                except Exception as exc:
                    last_err = f"mistral_failed:{mm}:{str(exc)[:120]}"
                    _set_ai_director_status(last_err)
        except Exception as exc:
            last_err = f"mistral_client_failed:{str(exc)[:160]}"
            _set_ai_director_status(last_err)
    if not (gemini_key or groq_key or claude_keys or openrouter_key or mistral_key):
        _set_ai_director_status("no_api_key")
    elif not get_ai_director_status().startswith(("gemini:", "groq:", "claude:", "openrouter:", "mistral:")):
        _set_ai_director_status(last_err or "all_providers_failed")
    return ""


_CREATIVE_VARIATION_ANGLES: Tuple[str, ...] = (
    "Lead with real-world failure/cost shock, then interactive data/file flow, laptop demo & bento summary.",
    "Lead with before-vs-after transformation, spotlight highlighter rules, 3D stat extrusion & architecture layers.",
    "Lead with architectural comparison & trade-offs, live page-scroll walkthrough, parallel tunnel & side-by-side cards.",
    "Lead with production incident / edge-case trap, interactive metric benchmarks, GitHub/browser highlight & code check.",
)


def _llm_plan_scenes(
    topic: str,
    scene_count: int,
    duration_mode: str,
    voice: str,
    notes: str = "",
    intent: Mapping[str, Any] | None = None,
    viral_context: Mapping[str, Any] | None = None,
    variation_run: int = 0,
    avoid_modes: Sequence[str] = (),
) -> Optional[List[Dict[str, Any]]]:
    """Ask the AI Director to author the real content for ``scene_count`` scenes.

    ``intent`` (from ``core.intent_parser.parse_intent``) contributes a one-line
    structural directive and visual tone cues so the AI-ordered scenes follow the
    creator's structural request. Returns a list of
    ``{title, subtitle, blocks, narration, narration_hinglish}`` or ``None`` when
    no LLM is reachable (caller then keeps the template).
    """
    if scene_count <= 0:
        return None
    lang_override = str(((intent or {}).get("tone") or {}).get("language_override") or "").strip()
    lang = lang_override or _content_language(voice)
    if lang == "hi":
        narration_rule = (
            "Write `narration` in natural, everyday spoken Hinglish (daily Hindi grammar words in Devanagari "
            "mixed seamlessly with crisp English tech/everyday words like `sensitive fields`, `static`, `dynamic`, "
            "`source`, `alert`, `real-time`, `audit`, `summary` — NEVER translate tech words into textbook/Doordarshan Hindi "
            "such as `संवेदनशील`, `स्थायी`, `स्रोत`, `चेतावनी`, `सारांश`, `नतीजे`, `कदम`). Also set "
            "`narration_hinglish` to the exact Roman (Latin) version of the same narration for captions."
        )
    elif lang == "mr":
        narration_rule = (
            "Write `narration` in natural, everyday spoken Marathi-English mix (Marathi grammar words in Devanagari "
            "mixed cleanly with English tech terms like `sensitive`, `source`, `alert`, `real-time` — avoid stiff textbook words). "
            "Also set `narration_hinglish` to the exact Roman (Latin) version of the same narration for captions."
        )
    else:
        narration_rule = (
            "Write `narration` in natural, punchy English and set `narration_hinglish` to the exact same text."
        )

    pacing = {
        "ai": "You decide the scene count and pacing from topic complexity. Use as many scenes as the explanation genuinely needs, with concise narration and no preset target duration.",
        "short": "Keep every narration to ONE ultra-short punchy sentence (about 5–9 words) for rapid 1.5–2.3s visual cuts.",
        "smooth": "Use ONE clear, conversational sentence per scene (about 6–10 words) calmly paced for ~3.0–4.2s comprehension.",
        "standard": "Keep every narration crisp (1 short punchy sentence, about 6–10 words) so visuals cut briskly every 2.2–3.0s.",
        "deep_dive": "Use clear, focused explanations (1 to 2 crisp sentences per scene) sized for ~2.8–3.8s visual transitions.",
        "auto": "Use ONE crisp conversational line per scene (about 5–9 words) for dynamic 1.8–2.7s visual cuts.",
    }.get(str(duration_mode), "")
    length_rule = (
        "- narration: ONE crisp, conversational spoken micro-beat (about 5–9 words). "
        if str(duration_mode).lower() in {"short", "auto", "smooth", "standard"}
        else "- narration: 1 to 2 concise spoken sentences, still conversational and uncluttered. "
    )

    # Fold the parsed structural intent + tone cues into the director briefing so
    # the AI-written scenes follow the creator's requested shape (comparison,
    # step-by-step, quiz, pitfalls, ...) instead of a generic hook/body/takeaway.
    intent_lines = ""
    if intent:
        lead = str(intent.get("lead") or "").strip()
        cues = ", ".join((intent.get("tone") or {}).get("labels") or [])
        if lead:
            intent_lines += f"STRUCTURE INTENT: {lead}\n"
        if cues:
            intent_lines += f"VISUAL TONE: {cues} — reflect this in the wording and imagery.\n"
    if viral_context:
        v_mode = str(viral_context.get("mode") or "").strip()
        v_plat = str(viral_context.get("platform") or "").strip()
        v_cmt = str(viral_context.get("comment") or "").strip()
        if v_mode:
            intent_lines += f"HOOK FORMAT: Open Scene 1 using the '{v_mode}' storytelling angle.\n"
        if v_cmt:
            intent_lines += f"VIEWER COMMENT REPLY: Directly address and answer this viewer question right in Scene 1: '{v_cmt[:160]}'.\n"
        if v_plat:
            intent_lines += f"TARGET PLATFORM: Optimize pacing and closing takeaway for {v_plat}.\n"
        # HTML 2.5D mode: keep the director response focused on scene content.
        # The local card builder turns that AI-authored content into complete
        # per-scene HTML/CSS/SVG; asking for 16 full documents here routinely
        # exceeded provider output limits and caused deterministic fallback.
        if str(viral_context.get("html25d_mode") or "").strip():
            intent_lines += (
                "===CRITICAL HTML25D OVERRIDE===\n"
                "This mode is locked to html25d for every scene. Return a compact, "
                "topic-specific executable visual_code bundle for each scene: HTML "
                "fragment, CSS, SVG markup, and JavaScript animation hook. Keep each "
                "bundle self-contained and short; do not return a huge full document. "
                "NanoPro validates and executes the AI-authored bundle, then captures "
                "it into the final video.\n===END OVERRIDE===\n"
            )
    if int(variation_run or 0) >= 1:
        v_idx = int(variation_run) - 1
        angle_hint = _CREATIVE_VARIATION_ANGLES[v_idx % len(_CREATIVE_VARIATION_ANGLES)]
        intent_lines += f"CREATIVE VARIATION #{variation_run}: Use a FRESH narrative framing, examples, and visual card variety! {angle_hint}\n"
        if avoid_modes:
            prev_seq = ", ".join(str(m or "auto") for m in list(avoid_modes)[:8])
            intent_lines += f"AVOID REPEATING PREVIOUS RUN SEQUENCE ({prev_seq}) — assign diverse visual_mode cards across scenes.\n"

    plugin_catalog = ""
    try:
        from hero_card_plugins.plugin_registry import director_capability_prompt
        from core.visual_planner import director_visual_grammar_prompt

        plugin_catalog = director_capability_prompt() + "\n" + director_visual_grammar_prompt()
    except Exception:
        # Plugin discovery is optional; the native NanoPro Director must remain usable.
        plugin_catalog = ""

    prompt = (
        "You are NanoPro, a script writer for 9:16 vertical tech reels (Reels / Shorts).\n"
        f"TOPIC: {topic}\n"
        + (
            "DIRECTOR NOTES (the creator's own instructions, in Hindi/Marathi/English — obey "
            "them strictly: if they ask for a different animation, style, colour, effect, tone or "
            "wording, honour it in the on-screen text and the narration):\n" + str(notes).strip() + "\n"
            if str(notes).strip() else ""
        )
        + (
            f"Choose the number of scenes yourself based on how much this topic genuinely needs; return between {_AI_SCENE_MIN} and {_AI_SCENE_MAX} scenes, in order (a hook, then the real explanation, then a takeaway).\n"
            if str(duration_mode).lower() == "ai"
            else f"Write EXACTLY {scene_count} scenes that genuinely teach this topic, in order (a hook, then the real explanation, then a takeaway).\n"
        )
        + (pacing + "\n" if pacing else "")
        + intent_lines
        + (plugin_catalog + "\n" if plugin_catalog else "")
        + "Return STRICT JSON only, no markdown:\n"
        '{"scenes":[{"title":"..","subtitle":"..","scene_intent":"hook|concept|mechanism|architecture|process|comparison|transformation|metric|failure|optimization|application|summary","visual_grammar":"architecture|comparison|table|terminal|metric|flow|spatial|timeline|native","semantic_visual_brief":"Explain the exact concept, entities, action and relationship this scene should visually show; do not mention art style.","visual_mode":"auto|mobile_app_mockup|chat_thread|pr_diff_card|mcq_quiz_card|prompt_agent_card|kpi_glass_card|notification_stack|iam_security_matrix|api_request_card|roadmap_timeline|flashcard_flip|scoreboard_leaderboard|file_transfer|bento_grid|laptop_demo|before_after_slider|marker_draw|tunnel_helix|browser_highlight|extrude_stat|page_scroll|code_snippet|star_hub|normalized_chain|side_by_side_vs|metric_bars|sql_table|venn|tree|funnel|mistake_diff|pie_donut_chart|network_graph|isometric_3d_card|glowing_timeline_chart|terminal_typing|git_branch_flow|data_pipeline_3d|heatmap_grid|database_schema_3d|security_lock_matrix|3d_microservices_mesh|3d_kubernetes_cluster|3d_api_request_journey|3d_deployment_rolling|3d_failure_cascade|3d_ai_agent_workflow","code_line":"optional <=110 chars (ONLY on real syntax/query scenes)","blocks":["..","..",".."],'
        '"metrics":[{"label":"Full Scan","value":420,"unit":"ms","tone":"warn"}],'
        '"table_rows":[{"cols":["T-801","104","12900","MATCH"],"match":true}],'
        '"narration":"..","narration_hinglish":"..",'
        '"beats":[{"focus_id":"..","callout_text":"..","trigger_text":"exact phrase","action":"highlight|reveal|verify|compare|warn"}],'
        '"data_flow":{"nodes":[{"id":"n1","label":"Source","role":"source","state":"active","column":0,"lane":0}],"edges":[{"from":"n1","to":"n2","kind":"data"}]},'
        '"hero_card_plugin":null}]}\n'
        "Rules:\n"
        "- title: <=42 chars, English, SPECIFIC to this topic (never generic words like 'Content').\n"
        "- subtitle: <=48 chars, English, one-line gist of the scene.\n"
        "- TOPIC SCOPE LOCK: teach only the TOPIC and subtopics explicitly named in it or required to explain them. Do NOT add adjacent technologies, SQL features, optimization advice, or unrelated examples just to fill scenes. Every scene title, visual, and narration must directly support the named topic; if the topic is narrow, go deeper rather than broader.\n"
        "- semantic_visual_brief: REQUIRED, 1 concise sentence naming the exact objects, action, and relationship to draw for this narration beat. Use concrete scene terms (for example: GPS pings enter a Kafka topic, Spark groups them into a 30-second event-time window, and a surge alert updates). Do not use generic business art.\n"
        "- scene_intent and visual_grammar: classify the exact teaching beat and choose the most explanatory grammar; these are semantic labels, not art styles. Never use one grammar for the whole reel.\n"
        "- blocks: 3 to 4 SHORT English labels (<=28 chars) naming distinct, concrete concepts on screen; avoid reusing generic labels across scenes.\n"
        "- NEVER put art/style directions (3D, Toy Robot, Claymorphism, Vinyl Toy, Glassmorphism, Cyberpunk, Neon) inside title, subtitle, blocks, or code_line.\n"
        "- metrics: REQUIRED on monitoring, latency, cost, SLA, benchmark, or performance-tuning scenes (2 to 4 concise numeric items representing realistic directional comparisons with unit, e.g. ms / % / GB / TB); omit on pure concept/flow scenes.\n"
        "- hero_card_plugin: OPTIONAL object {renderer_id, slots}; choose a discovered adapter only when it best explains this exact scene, vary selection scene-by-scene, and populate slots matching that adapter's input_schema. The local semantic planner will safely repair omitted choices, so never invent renderer IDs.\n"
        "- 3D dynamic models are generic visual templates; fill scene-specific nodes, edges, labels, status, metrics and narration from ANY topic. Use 3d_microservices_mesh for connected components/services; 3d_kubernetes_cluster for cluster/node/pod hierarchy; 3d_api_request_journey for request hops; 3d_deployment_rolling for progressive version rollout; 3d_failure_cascade for cause-to-impact chains; 3d_ai_agent_workflow for agent/tool/input/output steps; prompt_to_product_hero for prompt→live output; integration_ecosystem_hero for connected platforms; live_product_dashboard_hero for live metrics; trust_compliance_proof_hero for RBAC/PII/compliance proof; soft_3d_product_stage_hero for floating product panels; query_plan_waterfall for SQL execution bars; cdc_log_stream for source-to-sink changes; data_lineage_graph for table/column impact; retry_backoff_timeline for failures and backoff; rag_vector_space for retrieval stages; agent_tool_trace for MCP/tool execution; partition_skew_visualizer for before/after skew; schema_evolution_diff for schema changes; layered_3d_stack for staged systems; audit_shield_card for controls and proof; orbiting_metric_ring for KPI progression; split_diff_terminal for before/after code or payloads; video_scrubber_zoom for temporal frames; command_palette_overlay for interactive commands. Never hard-code example domain labels. "
        "- visual_mode: Vary visual cards across scenes (NEVER use the same visual_mode twice in adjacent scenes). Use modern full-canvas cards freely: 'mobile_app_mockup' (phone UI/live order feed), 'chat_thread' (Q&A/Slack/interview dialogue), 'pr_diff_card' (Git PR +/- diff), 'mcq_quiz_card' (A/B/C/D quiz check), 'prompt_agent_card' (Prompt -> Tool -> Output), 'kpi_glass_card' (2x2 frosted KPI sparkline tiles), 'notification_stack' (stacked 3D alert toasts), 'iam_security_matrix' (RBAC allow/deny & PII lock), 'api_request_card' (POST /v1 -> 200 OK JSON), 'roadmap_timeline' (vertical CI/CD milestone rail), 'flashcard_flip' (Myth vs Truth card), 'scoreboard_leaderboard' (ranked #1/#2/#3 leaderboard), 'pie_donut_chart' (percentages, market share, distribution, ratios), 'network_graph' (services, APIs, dependencies, integrations, mesh), 'isometric_3d_card' (layered systems, stacks, platforms, depth), 'glowing_timeline_chart' (milestones, releases, phases, progress over time), 'terminal_typing' (CLI commands and live logs), 'git_branch_flow' (branches, commits, merges, CI/CD), 'data_pipeline_3d' (source-to-warehouse stages), 'heatmap_grid' (errors, density, usage intensity), 'database_schema_3d' (tables, keys, relationships), 'security_lock_matrix' (RBAC, access policy, PII controls), '3d_microservices_mesh' (any connected entities), '3d_kubernetes_cluster' (any grouped hierarchy), '3d_api_request_journey' (any request/transaction path), '3d_deployment_rolling' (any staged rollout), '3d_failure_cascade' (any cause-impact chain), '3d_ai_agent_workflow' (any actor/tool/process workflow), 'prompt_to_product_hero' (prompt → live output), 'integration_ecosystem_hero' (connected platforms), 'live_product_dashboard_hero' (live metrics), 'trust_compliance_proof_hero' (RBAC/PII/compliance), 'soft_3d_product_stage_hero' (floating product panels), 'query_plan_waterfall', 'cdc_log_stream', 'data_lineage_graph', 'retry_backoff_timeline', 'rag_vector_space', 'agent_tool_trace', 'partition_skew_visualizer', 'schema_evolution_diff', 'layered_3d_stack', 'audit_shield_card', 'orbiting_metric_ring', 'split_diff_terminal', 'video_scrubber_zoom', 'command_palette_overlay', plus 'file_transfer', 'laptop_demo', 'before_after_slider', 'bento_grid', 'marker_draw', 'tunnel_helix', 'extrude_stat', 'page_scroll', 'browser_highlight', 'code_snippet', 'star_hub', 'normalized_chain', 'side_by_side_vs', 'metric_bars', 'sql_table', 'venn', 'tree', 'funnel', 'mistake_diff'."
        + length_rule + narration_rule + "\n"
        "- Speak like a creator explaining an idea continuously to a friend, NOT a presenter reading a teleprompter or bullet slides. Connect adjacent scenes smoothly using conversational bridges (`देखो`, `मतलब`, `अब होता क्या है`, `वरना`, `सीधा नियम ये है`), end EVERY sentence with a natural spoken verb (`है / होता है / करते हैं`), and use commas (,) mainly for hook punchline pauses.\n"
        "- Do not read the title, blocks, or code aloud verbatim. Use those labels as context, then explain their connection naturally.\n"
        "- beats: 2 to 4 substeps; each trigger_text must quote a short phrase that occurs in the spoken narration.\n"
        "- data_flow: REQUIRED whenever the scene explains a pipeline, ingest, trigger, lineage, sync, replication, schema evolution, security boundary, topology, or transformation. Include 3-6 scene-specific nodes and labeled directed edges showing exact relationships.\n"
        "- Keep all on-screen text (title/subtitle/blocks/code_line) in crisp English. Summary blocks must be technical takeaways (never Like/Follow/Share).\n"
        "JSON only."
    )

    # The same authoritative model list, routing policy and JSON contract are
    # prepended once here and passed unchanged to Gemini/Groq/Claude/etc.
    prompt = provider_neutral_director_prompt(prompt)
    # Full per-scene HTML documents are a poor fit for a single plan response.
    # Use a small JSON contract in HTML25D mode, then build each
    # complete card locally from the returned topic-specific title/blocks/voice.
    if str((viral_context or {}).get("html25d_mode") or "").strip():
        prompt = provider_neutral_director_prompt(
            "You are NanoPro, a senior motion designer AND front-end engineer. "
            "For every scene you author a COMPLETE animated 9:16 HTML5 visual "
            "(the real code that will be rendered to video), then write the voiceover.\n"
            f"TOPIC: {topic}\n"
            + (f"DIRECTOR NOTES: {str(notes).strip()}\n" if str(notes).strip() else "")
            + (f"STRUCTURE INTENT: {str(intent.get('lead') or '').strip()}\n" if intent and intent.get("lead") else "")
            + (f"HOOK FORMAT: {str((viral_context or {}).get('mode') or '').strip()}\n" if (viral_context or {}).get("mode") else "")
            + (f"TARGET PLATFORM: {str((viral_context or {}).get('platform') or '').strip()}\n" if (viral_context or {}).get("platform") else "")
            + f"Write EXACTLY {scene_count} scenes in order: hook, useful explanation, takeaway.\n"
            + (pacing + "\n" if pacing else "")
            + narration_rule + "\n"
            + "Decide the visual scenario yourself from TOPIC + the scene narration, then return STRICT JSON in this schema:\n"
            '{"scenes":[{"title":"specific short English title","subtitle":"short gist",'
            '"blocks":["specific label","specific label","specific label"],'
            '"visual_code":{'
            '"html":"<section class=\\"np-scene np-stage\\"><header class=\\"np-head\\"><h2>..</h2><p>..</p></header>'
            '<div class=\\"visual-stage\\"><div class=\\"flow-node is-active\\" data-node=\\"n1\\">..</div>'
            '<div class=\\"flow-node\\" data-node=\\"n2\\">..</div><svg class=\\"stage-wire\\">..</svg></div>'
            '<div class=\\"code-panel\\"><pre>..</pre></div></section>",'
            '"css":"/* complete stylesheet, 400+ chars */ .np-scene{..} .np-stage{..} .np-head{..} '
            '.visual-stage{..} .flow-node{..} .flow-node.is-active{..} .code-panel{..} @keyframes npReveal{..}",'
            '"svg":"<svg viewBox=\\"0 0 1080 600\\"><g>..paths/circles/arrows for THIS scene..</g></svg>",'
            '"js":"window.__setStudioProgress=function(p){/* p=0..1; reveal + highlight flow-node/code-panel */};",'
            '"lottie":{"v":"5.7.4","fr":30,"ip":0,"op":90,"w":1080,"h":1920,"layers":[/* optional small Lottie */]},'
            '"canvas":"window.__npCanvas=function(p,ctx,w,h){/* OPTIONAL: draw the whole frame for progress p (0..1) on a 2D context sized w x h */};",'
            '"three":"window.__npThreeSetup=function(host,w,h){/* OPTIONAL: build a THREE.js scene into host */};window.__npThree=function(p){/* render frame at progress p */};",'
            '"gsap":"window.__npMotionSetup=function(host,w,h){/* OPTIONAL: build a paused GSAP timeline / PIXI app into host */};window.__npMotion=function(p){/* seek to progress p */};",'
            '"rive":"window.__npRiveSetup=function(host,w,h,url){/* OPTIONAL Rive: load the .riv at url into host */};window.__npRive=function(p){/* scrub to progress p */};",'
            '"rive_url":"https://host/asset.riv (only when rive is used)",'
            '"babylon":"window.__npBabylonSetup=function(host,w,h){/* OPTIONAL: build a BABYLON scene into host */};window.__npBabylon=function(p){/* render frame at p */};",'
            '"anime":"window.__npAnimeSetup=function(host,w,h){/* OPTIONAL anime.js timeline */};window.__npAnime=function(p){/* seek to p */};",'
            '"typed":"window.__npTypedSetup=function(host,w,h){/* OPTIONAL Typed.js typewriter */};window.__npTyped=function(p){/* reveal up to p */};",'
            '"particles":"window.__npParticlesSetup=function(host,w,h){/* OPTIONAL particles.js canvas */};window.__npParticles=function(p){/* drive to p */};",'
            '"d3":"window.__npD3Setup=function(host,w,h){/* OPTIONAL D3 SVG chart */};window.__npD3=function(p){/* draw at p */};",'
            '"echarts":"window.__npEchartsSetup=function(host,w,h){/* OPTIONAL ECharts chart */};window.__npEcharts=function(p){/* update at p */};",'
            '"chartjs":"window.__npChartjsSetup=function(host,w,h){/* OPTIONAL Chart.js chart */};window.__npChartjs=function(p){/* update at p */};",'
            '"mermaid":"window.__npMermaidSetup=function(host,w,h){/* OPTIONAL Mermaid flowchart */};window.__npMermaid=function(p){/* highlight at p */};",'
            '"cytoscape":"window.__npCytoscapeSetup=function(host,w,h){/* OPTIONAL Cytoscape graph */};window.__npCytoscape=function(p){/* highlight at p */};",'
            '"rough":"window.__npRoughSetup=function(host,w,h){/* OPTIONAL Rough.js hand-drawn shapes */};window.__npRough=function(p){/* draw at p */};",'
            '"two":"window.__npTwoSetup=function(host,w,h){/* OPTIONAL Two.js vectors */};window.__npTwo=function(p){/* draw at p */};",'
            '"matter":"window.__npMatterSetup=function(host,w,h){/* OPTIONAL Matter.js physics */};window.__npMatter=function(p){/* step to p */};",'
            '"glsl":"window.__npGlslSetup=function(host,w,h){/* OPTIONAL raw GLSL: window.__sh=NPShader.create(host,w,h,FRAG_SRC) */};window.__npGlsl=function(p){/* window.__sh.set(\'u_progress\',p); window.__sh.draw(); */};",'
            '"webgpu":"window.__npWebgpuSetup=function(host,w,h){/* OPTIONAL WGSL: window.__gpu=NPWebGPU.create(host,w,h,WGSL_SRC with vs/fs entry points) */};window.__npWebgpu=function(p){/* window.__gpu.progress=p; window.__gpu.render(); */};",'
            '"framermotion":"window.__npFramermotionSetup=function(host,w,h){/* OPTIONAL motion.dev (global Motion) */};window.__npFramermotion=function(p){/* Motion.animate / set styles for p */};",'
            '"popmotion":"window.__npPopmotionSetup=function(host,w,h){/* OPTIONAL popmotion.js (global popmotion) */};window.__npPopmotion=function(p){/* set values for p */};",'
            '"lucide":"window.__npLucideSetup=function(host,w,h){/* OPTIONAL Lucide icons: lucide.createIcons() on <i data-lucide=name> */};window.__npLucide=function(p){/* reveal at p */};",'
            '"simpleicons":"window.__npSimpleiconsSetup=function(host,w,h){/* OPTIONAL brand logos from window.SIMPLE_ICONS[slug]={t,d,h} */};window.__npSimpleicons=function(p){/* reveal at p */};",'
            '"skillicons":"window.__npSkilliconsSetup=function(host,w,h){/* OPTIONAL tech icons from window.SKILL_ICONS[key] (full svg string) */};window.__npSkillicons=function(p){/* reveal at p */};",'
            '"paper":"window.__npPaperSetup=function(host,w,h){/* OPTIONAL Paper.js vector scene on a canvas */};window.__npPaper=function(p){/* draw at p */};",'
            '"theatre":"window.__npTheatreSetup=function(host,w,h){/* OPTIONAL Theatre.js (global Theatre.getProject) */};window.__npTheatre=function(p){/* scrub sequence to p */};",'
            '"sigma":"window.__npSigmaSetup=function(host,w,h){/* OPTIONAL Sigma.js WebGL graph (global sigma) */};window.__npSigma=function(p){/* highlight at p */};",'
            '"rapier":"window.__npRapierSetup=function(host,w,h){/* OPTIONAL Rapier2D physics (await RAPIER.init() then build world) */};window.__npRapier=function(p){/* step deterministically to p */};",'
            '"graphviz":"window.__npGraphvizSetup=function(host,w,h){/* OPTIONAL Graphviz DOT (global Viz) rendered to svg */};window.__npGraphviz=function(p){/* highlight at p */};",'
            '"r3f":"window.__npR3fSetup=function(host,w,h){/* OPTIONAL React Three Fiber: var s=NPR3F.h(\'mesh\',{},NPR3F.h(\'boxGeometry\'),NPR3F.h(\'meshStandardMaterial\')); window.__r3f=NPR3F.mount(host,w,h,NPR3F.h(NPR3F.THREE.Scene?NPR3F.THREE.Scene:\'group\',{},s)); */};window.__npR3f=function(p){/* window.__r3f.advance(p); */};",'
            '"flow":"window.__npFlowSetup=function(host,w,h){/* OPTIONAL React Flow: window.__flow=NPFlow.mount(host,w,h,NPFlow.h(NPFlow.ReactFlow,{nodes:nodes,edges:edges,fitView:true})) */};window.__npFlow=function(p){/* recompute nodes/edges for p and re-render */};",'
            '"tremor":"window.__npTremorSetup=function(host,w,h){/* OPTIONAL Tremor dashboard: NPTremor.mount(host,w,h,NPTremor.h(NPTremor.Card,{},NPTremor.h(NPTremor.Metric,{value:\'42ms\'}),NPTremor.h(NPTremor.AreaChart,{data:data}))) */};window.__npTremor=function(p){/* re-render with progress-driven props */};",'
            '"magicui":"window.__npMagicuiSetup=function(host,w,h){/* OPTIONAL MagicUI motion: NPMagicUI.mount(host,w,h,NPMagicUI.h(NPMagicUI.Meteors,{progress:0})) */};window.__npMagicui=function(p){/* re-render with progress:p on each component */};",'
            '"p5":"window.__npP5Setup=function(host,w,h){/* OPTIONAL p5.js (global p5): new p5(function(s){/* s.createCanvas(w,h) inside host */}) */};window.__npP5=function(p){/* redraw the sketch at progress p */};",'
            '"fabric":"window.__npFabricSetup=function(host,w,h){/* OPTIONAL Fabric.js (global fabric): new fabric.StaticCanvas(canvasEl) */};window.__npFabric=function(p){/* set object props for p, requestRenderAll() */};",'
            '"konva":"window.__npKonvaSetup=function(host,w,h){/* OPTIONAL Konva (global Konva): new Konva.Stage({container:host,width:w,height:h}) */};window.__npKonva=function(p){/* mutate node attrs for p, stage.draw() */};",'
            '"zdog":"window.__npZdogSetup=function(host,w,h){/* OPTIONAL Zdog (global Zdog): new Zdog.Illustration({element:canvas}) */};window.__npZdog=function(p){/* rotate/update shapes for p, illustration.updateRenderGraph() */};",'
            '"pts":"window.__npPtsSetup=function(host,w,h){/* OPTIONAL Pts.js (global Pts): use Pts.CanvasSpace / Pts.quickStart */};window.__npPts=function(p){/* redraw the space for p */};",'
            '"plotly":"window.__npPlotlySetup=function(host,w,h){/* OPTIONAL Plotly (global Plotly): Plotly.newPlot(host,data,layout) */};window.__npPlotly=function(p){/* Plotly.react with progress-driven data */};",'
            '"vis":"window.__npVisSetup=function(host,w,h){/* OPTIONAL vis-network (global vis): new vis.Network(host,{nodes,edges},opts) */};window.__npVis=function(p){/* highlight nodes/edges for p */};",'
            '"oplot":"window.__npOplotSetup=function(host,w,h){/* OPTIONAL Observable Plot (global Plot + d3): host.appendChild(Plot.plot({...})) */};window.__npOplot=function(p){/* re-plot with progress-driven marks */};",'
            '"hljs":"window.__npHljsSetup=function(host,w,h){/* OPTIONAL highlight.js (global hljs): inject <pre><code class=\\"hljs language-js\\">..</code></pre> then hljs.highlightElement(el) */};window.__npHljs=function(p){/* reveal the code panel up to p */};",'
            '"svgjs":"window.__npSvgjsSetup=function(host,w,h){/* OPTIONAL SVG.js (global SVG): var draw=SVG().addTo(host).size(w,h) */};window.__npSvgjs=function(p){/* animate/redraw vectors for p */};",'
            '"autoanimate":"window.__npAutoanimateSetup=function(host,w,h){/* OPTIONAL AutoAnimate (global autoAnimate): autoAnimate(listEl) then mutate children */};window.__npAutoanimate=function(p){/* add/reorder/remove children so transitions play at p */};",'
            '"litegraph":"window.__npLitegraphSetup=function(host,w,h){/* OPTIONAL LiteGraph (global LiteGraph): new LiteGraph.LGraph + LGraphCanvas(canvasEl,graph) */};window.__npLitegraph=function(p){/* set node title/color for p, graphcanvas.draw(true) */};",'
            '"regl":"window.__npReglSetup=function(host,w,h){/* OPTIONAL regl (global createREGL): window.__regl=createREGL({container:host}) */};window.__npRegl=function(p){/* window.__regl.clear + draw with progress uniform p */};",'
            '"narration":"spoken line","narration_hinglish":"caption line"}]}\n'
            + "HARD RULES for visual_code:\n"
            "- Every scene MUST return all four non-empty fields: html, css, svg, js.\n"
            "- The scene count is small on purpose: spend the whole budget per scene. html must be 420+ characters of rich semantic markup containing a visual-stage (or np-stage) container plus several flow-node / data-flow elements and a code-panel; use the scene's real labels and numbers, never lorem.\n"
            "- css must be 400+ characters that fully style that markup (dark cinematic 9:16 canvas, accent glow, depth/shadow) and define at least one @keyframes animation.\n"
            "- svg must be a real inline vector diagram (120+ characters) whose geometry and labels match this scene.\n"
            "- js must define window.__setStudioProgress(p) where p is scene progress 0..1 and progressively reveals/highlights nodes, wires and the code panel — this drives the 2.5D/3D motion.\n"
            "- lottie is OPTIONAL: include a small valid Lottie JSON (layers[]) only when a vector motion accent genuinely helps; otherwise omit the key.\n"
            "- canvas / three / gsap / rive / babylon / anime / typed / particles / d3 / echarts / chartjs / mermaid / cytoscape / rough / two / matter / glsl / webgpu / framermotion / popmotion / lucide / simpleicons / skillicons / paper / theatre / sigma / rapier / graphviz / r3f / flow / tremor / magicui / p5 / fabric / konva / zdog / pts / plotly / vis / oplot / hljs / svgjs / autoanimate / litegraph / regl are advanced-engine layers, and THEY ARE MANDATORY: every scene MUST include at least ONE engine (target 1-2, maximum 3) that best fits it — never return a scene with every engine key empty. Pick the engine(s) that most clearly raise the visual bar for THIS specific scene (e.g. babylon for real 3D, glsl/webgpu/regl for custom shaders, d3/echarts/chartjs/plotly/oplot for data charts, mermaid for a flowchart, cytoscape/sigma/vis for a network graph, graphviz for DOT diagrams, matter/rapier for physics, rough/two/paper/svgjs for hand-drawn / vector scenes, theatre/framermotion/popmotion for choreographed motion, anime/typed/particles/autoanimate for motion accents, p5/fabric/konva/zdog/pts for interactive 2D & creative-coding scenes, litegraph for a node-editor canvas, hljs for a syntax-highlighted code panel, lucide/simpleicons/skillicons for crisp icon grids of tech logos and tools, tremor for a polished KPI/dashboard card row, magicui for shimmer/meteor/marquee motion accents). Each included engine must be fully self-contained deterministic JS that paints purely as a function of the p argument (p is scene progress 0..1): NO requestAnimationFrame loops, NO Date.now/performance.now, NO setTimeout/setInterval, NO autoplay — the renderer pushes p on every captured frame.\n"
            "- Engine contracts (the vendor bundles are already loaded as globals — never add a <script src>): canvas defines window.__npCanvas(p,ctx,w,h); three defines window.__npThreeSetup(host,w,h) then window.__npThree(p); gsap defines window.__npMotionSetup(host,w,h) then window.__npMotion(p); rive defines window.__npRiveSetup(host,w,h,url) then window.__npRive(p) and also returns a real rive_url. Every extended engine follows one pattern: define window.__np<Name>Setup(host,w,h) to build the scene into `host`, then window.__np<Name>(p) to paint progress p. The <Name> and their loaded globals are: Babylon (BABYLON), Anime (anime), Typed (Typed), Particles (particlesJS), D3 (d3), Echarts (echarts), Chartjs (Chart), Mermaid (mermaid), Cytoscape (cytoscape), Rough (rough), Two (Two), Matter (Matter), Glsl (raw GLSL — use the provided helper NPShader.create(host,w,h,fragSrc) returning {set(name,val),draw()}; pass progress via window.__sh.set('u_progress',p)), Webgpu (raw WGSL — use the provided helper NPWebGPU.create(host,w,h,wgslSrc) returning {progress,render()} with WGSL entry points vs/fs and uniform binding @group(0) @binding(0) whose first f32 is progress), Framermotion (Motion — motion.dev vanilla animate/set API), Popmotion (popmotion), Lucide (lucide — call lucide.createIcons() after injecting <i data-lucide=\"name\"> or inline the icon node), Simpleicons (window.SIMPLE_ICONS[slug] = {t,d,h} brand-logo path data for <svg viewBox=\"0 0 24 24\"><path d=SIMPLE_ICONS[slug].d/></svg>), Skillicons (window.SKILL_ICONS[key] = a complete inline <svg> string), Paper (paper — Paper.js), Theatre (Theatre — Theatre.getProject), Sigma (sigma — Sigma.js v1), Rapier (RAPIER — call await RAPIER.init() inside setup before building the world), Graphviz (Viz — const v=new Viz(); then v.renderSVGElement(dotString)), R3f (NPR3F — React Three Fiber; build the scene with NPR3F.h (React.createElement) using NPR3F.THREE classes or R3F intrinsics like 'mesh'/'boxGeometry', then window.__r3f=NPR3F.mount(host,w,h,sceneEl) and drive capture with window.__r3f.advance(p) in window.__npR3f(p)), Flow (NPFlow — React Flow; build a node/edge graph with NPFlow.h(NPFlow.ReactFlow,{nodes,edges,fitView:true}) and window.__flow=NPFlow.mount(host,w,h,el); in window.__npFlow(p) recompute node/edge data for p and call window.__flow.rerender(nextEl)), Tremor (NPTremor — Tremor-style dashboard primitives; build with NPTremor.h (React.createElement) using NPTremor.Card/Title/Text/Metric/Badge/ProgressBar/BarList/AreaChart/DonutChart/Tracker, then window.__tremor=NPTremor.mount(host,w,h,el); in window.__npTremor(p) re-render with progress-driven props), Magicui (NPMagicUI — MagicUI motion primitives; build with NPMagicUI.h using NPMagicUI.Meteors/ShimmerButton/AnimatedGradientText/AnimatedShinyText/NumberTicker/Marquee/BorderBeam, then window.__magicui=NPMagicUI.mount(host,w,h,el); in window.__npMagicui(p) re-render passing progress:p to each component), P5 (p5 — instance mode: new p5(function(s){...}, hostEl) then redraw the sketch for p), Fabric (fabric — new fabric.StaticCanvas(canvasEl,{width:w,height:h}) then set object props for p and canvas.requestRenderAll()), Konva (Konva — new Konva.Stage({container:host,width:w,height:h}) then mutate node attrs for p and stage.draw()), Zdog (Zdog — new Zdog.Illustration({element:canvas}) then update shapes for p and illustration.updateRenderGraph()), Pts (Pts — build a CanvasSpace+CanvasForm or Pts.quickStart and redraw the space for p), Plotly (Plotly — Plotly.newPlot(host,data,layout) in setup then Plotly.react for p), Vis (vis — new vis.Network(host,{nodes,edges},options) then update node/edge colors for p), Oplot (Plot + d3 — host.appendChild(Plot.plot({...})) in setup then re-plot for p), Hljs (hljs — inject <pre><code> markup then hljs.highlightElement(el); a GitHub-dark theme is already loaded), Svgjs (SVG — SVG().addTo(host).size(w,h) then animate/redraw vectors for p), Autoanimate (autoAnimate — call autoAnimate(containerEl) once, then add/reorder/remove children as p advances), Litegraph (LiteGraph — new LiteGraph.LGraph() plus new LGraphCanvas(canvasEl,graph), then set node attrs for p and graphcanvas.draw(true)), Regl (createREGL — createREGL({container:host}) in setup then window.__regl.clear + draw with a u_progress uniform = p each frame).\n"
            "- Write fewer, denser scenes: make each returned bundle self-contained and different from the others.\n"
            "- Keep every field specific to the topic so the auto-renderer can mount it full-bleed on a 2.5D/3D stage.\n"
            + "Do not include markdown fences, extra fields, or commentary. Return JSON only. The only external URL you may include is an optional rive_url when the rive engine is used."
        )
    llm_temp = 0.2 if int(variation_run or 0) <= 0 else min(0.75, 0.45 + 0.08 * ((int(variation_run) - 1) % 4))
    raw_llm = _llm_complete(prompt, temperature=llm_temp) if len(inspect.signature(_llm_complete).parameters) >= 2 else _llm_complete(prompt)
    global AI_DIRECTOR_LAST_RAW, AI_DIRECTOR_DIAGNOSTICS
    AI_DIRECTOR_LAST_RAW = str(raw_llm or "")
    obj = _parse_json_object(raw_llm)
    if not obj:
        if get_ai_director_status().startswith(("gemini:", "groq:", "claude:", "openrouter:", "mistral:")):
            _set_ai_director_status("provider_returned_invalid_json")
        AI_DIRECTOR_DIAGNOSTICS = {"raw_chars": len(AI_DIRECTOR_LAST_RAW), "scene_count": 0, "total_engines": 0, "scenes": [], "error": "provider_returned_invalid_json"}
        return None
    raw = obj.get("scenes")
    if not isinstance(raw, list) or not raw:
        _set_ai_director_status("provider_json_missing_scenes")
        AI_DIRECTOR_DIAGNOSTICS = {"raw_chars": len(AI_DIRECTOR_LAST_RAW), "scene_count": 0, "total_engines": 0, "scenes": [], "error": "provider_json_missing_scenes", "keys": sorted(obj.keys())[:12]}
        return None
    AI_DIRECTOR_DIAGNOSTICS = _summarize_plan_diagnostics(raw, AI_DIRECTOR_LAST_RAW)

    planned: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, Mapping):
            continue
        blocks_raw = item.get("blocks")
        blocks = [str(b).strip() for b in blocks_raw if str(b).strip()][:4] if isinstance(blocks_raw, list) else []
        beats_raw = item.get("beats")
        beats = []
        if isinstance(beats_raw, list):
            for bi, beat in enumerate(beats_raw[:5]):
                if not isinstance(beat, Mapping):
                    continue
                target = beat.get("camera_target") if isinstance(beat.get("camera_target"), Mapping) else {}
                camera = beat.get("camera") if isinstance(beat.get("camera"), Mapping) else {}
                beats.append({
                    "focus_id": str(beat.get("focus_id") or (blocks[bi % len(blocks)] if blocks else f"step-{bi + 1}"))[:36],
                    "action": str(beat.get("action") or "highlight")[:24],
                    "visual_hint": str(beat.get("visual_hint") or "Spotlight the active element; fade prior callouts.")[:100],
                    "callout_text": str(beat.get("callout_text") or "")[:42],
                    "trigger_text": str(beat.get("trigger_text") or beat.get("focus_id") or "")[:48],
                    "camera_target": {"x": max(0.08, min(0.92, _num(target.get("x"), .5))), "y": max(.20, min(.76, _num(target.get("y"), .48)))},
                    "camera": {"zoom": max(1.0, min(1.18, _num(camera.get("zoom"), 1.04))), "pan_x": max(-.30, min(.30, _num(camera.get("pan_x"), 0.0))), "pan_y": max(-.20, min(.20, _num(camera.get("pan_y"), 0.0))), "easing": str(camera.get("easing") or "ease_in_out")[:20]},
                    "active_elements": [str(x)[:36] for x in (beat.get("active_elements") or [beat.get("focus_id")]) if str(x).strip()][:6],
                    "dim_others": bool(beat.get("dim_others", True)),
                    "visual_pattern": str(beat.get("visual_pattern") or "progressive_reveal")[:32],
                    "enter_delay": max(0.0, min(1.5, _num(beat.get("enter_delay"), bi * .18))),
                    "exit_fade": max(0.0, min(1.0, _num(beat.get("exit_fade"), .18))),
                    "hold_sec": max(0.0, min(1.2, _num(beat.get("hold_sec"), .35))),
                })
        flow_raw = item.get("data_flow") if isinstance(item.get("data_flow"), Mapping) else {}
        flow_nodes = []
        flow_ids = set()
        if isinstance(flow_raw.get("nodes"), list):
            for ni, node in enumerate(flow_raw["nodes"][:6]):
                if not isinstance(node, Mapping):
                    continue
                node_id = str(node.get("id") or f"n{ni}")[:32]
                if node_id in flow_ids:
                    continue
                flow_ids.add(node_id)
                flow_nodes.append({
                    "id": node_id,
                    "label": str(node.get("label") or node.get("id") or "Stage")[:26],
                    "role": str(node.get("role") or "transform")[:20],
                    "state": str(node.get("state") or "active")[:20],
                    "payload": str(node.get("payload") or node.get("detail") or "")[:36],
                    "column": max(0, min(4, int(_num(node.get("column"), ni)))),
                    "lane": max(-2, min(2, int(_num(node.get("lane"), 0)))),
                })
        valid_ids = {node["id"] for node in flow_nodes}
        flow_edges = []
        if isinstance(flow_raw.get("edges"), list):
            for edge in flow_raw["edges"][:10]:
                if not isinstance(edge, Mapping):
                    continue
                source, target = str(edge.get("from") or ""), str(edge.get("to") or "")
                if source in valid_ids and target in valid_ids and source != target:
                    kind = str(edge.get("kind") or "data").lower()
                    if kind not in {"data", "retry", "fallback", "dead_letter", "fan_out", "fan_in", "layer"}:
                        kind = "data"
                    flow_edges.append({"from": source, "to": target, "kind": kind, "label": str(edge.get("label") or "")[:20]})
        raw_metrics = item.get("metrics")
        metrics = []
        if isinstance(raw_metrics, list):
            for metric in raw_metrics[:4]:
                if not isinstance(metric, Mapping):
                    continue
                val = _num(metric.get("value"), -1.0)
                m_label = str(metric.get("label") or "").strip()[:22]
                if m_label and val > 0:
                    metrics.append({
                        "label": m_label,
                        "value": val,
                        "unit": str(metric.get("unit") or "").strip()[:10],
                        "tone": str(metric.get("tone") or "").strip().lower()[:12],
                    })
        raw_rows = item.get("table_rows")
        table_rows = []
        if isinstance(raw_rows, list):
            for row in raw_rows[:4]:
                if isinstance(row, Mapping) and isinstance(row.get("cols"), list):
                    cols = [str(c).strip()[:16] for c in row["cols"][:4] if str(c).strip()]
                    if cols:
                        table_rows.append({"cols": cols, "match": bool(row.get("match"))})
        v_mode = str(item.get("visual_mode") or "").strip().lower()[:32]
        valid_modes = set(_CREATIVE_CARD_POOL) | {
            "auto", "star_hub", "sql_table", "venn", "tree", "funnel", "gauge",
            "mistake_diff", "pipeline", "timeline", "layers", "hub", "compare",
            "hero_alert_card", "terminal_log_view", "checklist_takeaway", "cta_summary_card",
            # HTML 2.5D Playwright render mode
            "html25d", "web_scene",
        }
        if v_mode not in valid_modes:
            v_mode = ""
        scene_title = str(item.get("title") or "").strip()
        scene_subtitle = str(item.get("subtitle") or "").strip()
        semantic_brief = str(item.get("semantic_visual_brief") or "").strip()[:320]
        if not semantic_brief:
            concrete_labels = blocks[:4]
            if flow_nodes:
                concrete_labels.extend(node["label"] for node in flow_nodes[:4])
            fallback_parts = [scene_title, scene_subtitle, *concrete_labels]
            if not any(fallback_parts):
                fallback_parts.append(str(item.get("narration") or "").strip())
            semantic_brief = "Show the scene's exact concept and relationships: " + "; ".join(part for part in fallback_parts if part)[:250]
        # Extract html/css/svg from AI response (html25d mode)
        _item_vd = item.get("visual_data") if isinstance(item.get("visual_data"), dict) else {}
        _visual_code = item.get("visual_code") if isinstance(item.get("visual_code"), Mapping) else {}
        _ai_html = str(_item_vd.get("html") or _visual_code.get("html") or item.get("html") or "").strip()
        _ai_css  = str(_item_vd.get("css")  or _visual_code.get("css")  or item.get("css")  or "").strip()
        _ai_svg  = str(_item_vd.get("svg")  or _visual_code.get("svg")  or item.get("svg")  or "").strip()
        _ai_js   = str(_item_vd.get("js")   or _visual_code.get("js")   or item.get("js")   or "").strip()
        _ai_canvas = str(_item_vd.get("canvas") or _visual_code.get("canvas") or item.get("canvas") or "").strip()
        _ai_three  = str(_item_vd.get("three")  or _visual_code.get("three")  or item.get("three")  or "").strip()
        _ai_gsap   = str(_item_vd.get("gsap")   or _visual_code.get("gsap")   or item.get("gsap")   or "").strip()
        _ai_rive   = str(_item_vd.get("rive")   or _visual_code.get("rive")   or item.get("rive")   or "").strip()
        _ai_rive_url = str(_item_vd.get("rive_url") or _visual_code.get("rive_url") or item.get("rive_url") or "").strip()
        # Extended engine family — same triple-source lookup as html/css/svg.
        _ai_extra: Dict[str, str] = {}
        for _key in _EXTRA_ENGINE_KEYS:
            _ai_extra[_key] = str(
                _item_vd.get(_key) or _visual_code.get(_key) or item.get(_key) or ""
            ).strip()
        _ai_lottie_raw = _visual_code.get("lottie") or _item_vd.get("lottie") or item.get("lottie")
        _ai_lottie = _ai_lottie_raw if isinstance(_ai_lottie_raw, Mapping) and _ai_lottie_raw.get("layers") else None
        # If AI returned html, force visual_mode to html25d
        if _ai_html:
            v_mode = "html25d"
        code_lines_raw = item.get("code_lines")
        code_lines = [" ".join(str(line or "").split())[:72] for line in code_lines_raw if str(line or "").strip()][:8] if isinstance(code_lines_raw, list) else []
        planned_item = {
                "title": scene_title,
                "subtitle": scene_subtitle,
                "scene_intent": str(item.get("scene_intent") or "").strip().lower()[:32],
                "visual_grammar": str(item.get("visual_grammar") or "").strip().lower()[:40],
                "semantic_visual_brief": semantic_brief,
                "visual_mode": v_mode,
                "code_line": str(item.get("code_line") or "").strip()[:120],
                "code_lines": code_lines,
                "blocks": blocks,
                "metrics": metrics,
                "table_rows": table_rows,
                "narration": str(item.get("narration") or "").strip(),
                "narration_hinglish": str(item.get("narration_hinglish") or "").strip(),
                "beats": beats,
                "data_flow": {"nodes": flow_nodes, "edges": flow_edges} if flow_nodes and flow_edges else {},
        }
        # Store html/css/svg directly in planned item for _apply_plan_to_scenes
        if _ai_html:
            planned_item["html"] = _ai_html
        if _ai_css:
            planned_item["css"] = _ai_css
        if _ai_svg:
            planned_item["svg"] = _ai_svg
        if _ai_js:
            planned_item["js"] = _ai_js
        if _ai_canvas:
            planned_item["canvas"] = _ai_canvas
        if _ai_three:
            planned_item["three"] = _ai_three
        if _ai_gsap:
            planned_item["gsap"] = _ai_gsap
        if _ai_rive:
            planned_item["rive"] = _ai_rive
            if _ai_rive_url:
                planned_item["rive_url"] = _ai_rive_url
        for _key, _val in _ai_extra.items():
            if _val:
                planned_item[_key] = _val
        if _ai_lottie:
            planned_item["lottie"] = _ai_lottie
        planned.append(planned_item)
    planned = [p for p in planned if p["title"] or p["narration"]]
    mode_low = str(duration_mode).lower()
    if mode_low == "ai":
        # The provider chooses scene count in AI mode. Keep a broad safety
        # envelope instead of comparing its choice with the local estimate.
        if not _AI_SCENE_MIN <= len(planned) <= _AI_SCENE_MAX:
            _set_ai_director_status("scene_plan_rejected_scene_count")
            return None
    elif len(planned) != int(scene_count):
        _set_ai_director_status("scene_plan_rejected_scene_count")
        return None
    word_cap = 16 if (mode_low == "short" or _content_language(voice) == "en") else 22
    if mode_low in {"short", "auto", "smooth"} and planned:
        counts = [len(str(item.get("narration") or "").split()) for item in planned]
        avg_w = sum(counts) / max(1, len(counts))
        too_verbose = (len(planned) == 1 and counts[0] > word_cap) or (max(counts) > word_cap + 6) or (avg_w > word_cap + 1)
        if too_verbose:
            _set_ai_director_status("scene_plan_rejected_verbose_narration")
            return None
    return planned or None


def _compact_scene_beats(beats: List[Dict[str, Any]], duration: float) -> List[Dict[str, Any]]:
    """Make short scenes dense without letting micro-motion outlive the scene."""
    if not beats:
        return beats
    slot = max(.12, duration / len(beats))
    for idx, beat in enumerate(beats):
        # Fast reels use labels as visual anchors, not mini paragraphs.
        words = str(beat.get("callout_text") or beat.get("focus_id") or "").split()
        beat["callout_text"] = " ".join(words[:4])[:32]
        beat["trigger_text"] = " ".join(str(beat.get("trigger_text") or beat.get("focus_id") or "").split()[:6])[:42]
        beat["enter_delay"] = round(min(_num(beat.get("enter_delay"), idx * .12), slot * .18), 3)
        beat["exit_fade"] = round(min(_num(beat.get("exit_fade"), .14), slot * .16), 3)
        beat["hold_sec"] = round(min(_num(beat.get("hold_sec"), .28), slot * .42), 3)
        # A short scene should visibly change state, not merely move the camera.
        if len(beats) >= 2 and idx == len(beats) - 1 and beat.get("action") in {None, "highlight", "reveal"}:
            beat["action"] = "verify"
            beat["visual_pattern"] = "state_flip"
    return beats


def structured_scene_beats(scene: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Return a bounded, readable beat plan, with a deterministic fallback."""
    raw = scene.get("beats")
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), Mapping) else {}
    blocks = [str((b.get("label") if isinstance(b, Mapping) else b) or "").strip() for b in (data.get("blocks") or [])]
    blocks = [label for label in blocks if label][:5] or [str(data.get("title") or "Focus")]
    flow = data.get("data_flow") if isinstance(data.get("data_flow"), Mapping) else {}
    flow_nodes = [n for n in (flow.get("nodes") or []) if isinstance(n, Mapping)]
    node_ids = [str(n.get("id") or "").strip() for n in flow_nodes if str(n.get("id") or "").strip()]
    node_labels = {str(n.get("label") or "").strip().lower(): str(n.get("id") or "").strip() for n in flow_nodes}

    def canonical_focus(value: Any, fallback_index: int) -> str:
        """Return a resolvable data-flow node id instead of a display label."""
        raw_focus = str(value or "").strip()
        if raw_focus in node_ids:
            return raw_focus
        mapped = node_labels.get(raw_focus.lower())
        if mapped:
            return mapped
        if node_ids:
            return node_ids[fallback_index % len(node_ids)]
        return raw_focus[:36] or blocks[fallback_index % len(blocks)][:36]

    def camera_defaults(idx: int, count: int) -> Dict[str, Any]:
        span = max(1, count - 1)
        return {
            "zoom": round(min(1.22, 1.04 + 0.055 * (idx % 3)), 3),
            "pan_x": round(max(-0.22, min(0.22, (idx / span - 0.5) * 0.34)), 3),
            "pan_y": round(0.10 if idx % 2 else -0.06, 3),
            "easing": "ease_in_out",
        }
    measured_duration = _num(scene.get("audio_duration_sec"), 0.0)
    duration = measured_duration if measured_duration > 0 else _num(scene.get("duration"), 7.0)
    field_count = max(2, min(4, max(len(flow_nodes), len(blocks))))
    target_count = max(field_count, 2 if duration < 7.0 else (3 if duration < 11.0 else (4 if duration < 14.0 else 5)))
    target_count = min(5, max(2, target_count))
    if isinstance(raw, list) and raw:
        cleaned = []
        for idx, item in enumerate(raw[:5]):
            if not isinstance(item, Mapping):
                continue
            target = item.get("camera_target") if isinstance(item.get("camera_target"), Mapping) else {}
            camera = item.get("camera") if isinstance(item.get("camera"), Mapping) else {}
            focus = canonical_focus(item.get("focus_id") or blocks[idx % len(blocks)], idx)
            cam_default = camera_defaults(idx, max(2, target_count))
            cleaned.append({
                "focus_id": focus,
                "action": str(item.get("action") or "highlight")[:24],
                "visual_hint": str(item.get("visual_hint") or "Spotlight the active element; fade prior callouts.")[:100],
                "callout_text": str(item.get("callout_text") or focus)[:42],
                "trigger_text": str(item.get("trigger_text") or focus)[:48],
                "camera_target": {"x": max(.08, min(.92, _num(target.get("x"), .28 + .44 * (idx / max(1, len(raw)-1))))), "y": max(.20, min(.76, _num(target.get("y"), .39 + .16 * (idx % 2))))},
                "camera": {"zoom": max(1.0, min(1.22, _num(camera.get("zoom"), cam_default["zoom"]))), "pan_x": max(-.30, min(.30, _num(camera.get("pan_x"), cam_default["pan_x"]))), "pan_y": max(-.20, min(.20, _num(camera.get("pan_y"), cam_default["pan_y"]))), "easing": str(camera.get("easing") or cam_default["easing"])[:20]},
                "active_elements": [str(x)[:36] for x in (item.get("active_elements") or [focus]) if str(x).strip()][:6],
                "dim_others": bool(item.get("dim_others", True)),
                "visual_pattern": str(item.get("visual_pattern") or "progressive_reveal")[:32],
                "enter_delay": max(0.0, min(1.5, _num(item.get("enter_delay"), idx * .18))),
                "exit_fade": max(0.0, min(1.0, _num(item.get("exit_fade"), .18))),
                "hold_sec": max(0.0, min(1.2, _num(item.get("hold_sec"), .55 if item.get("action") in {"verify", "warn", "compare"} else .28))),
            })
        if cleaned:
            target_count = min(5, max(2, target_count))
            if len(cleaned) > target_count:
                cleaned = cleaned[:target_count]
            while len(cleaned) < target_count:
                idx = len(cleaned)
                label = blocks[idx % len(blocks)]
                cleaned.append({
                    "focus_id": canonical_focus(label, idx), "action": "highlight", "visual_hint": "Spotlight the active element; fade prior annotations.",
                    "callout_text": label[:42], "trigger_text": label[:48],
                    "camera_target": {"x": round(.24 + .52 * idx / max(1, target_count-1), 3), "y": round(.40 + .14 * (idx % 2), 3)},
                    "camera": camera_defaults(idx, target_count),
                    "active_elements": [label[:36]], "dim_others": True, "visual_pattern": "progressive_reveal",
                    "enter_delay": round(idx * .18, 3), "exit_fade": .18,
                    "hold_sec": .28,
                })
            return _compact_scene_beats(cleaned, duration)
    narration = str(scene.get("narration") or "")
    result = []
    for idx in range(target_count):
        label = blocks[idx % len(blocks)]
        result.append({
            "focus_id": canonical_focus(label, idx),
            "action": ("reveal" if idx == 0 else ("verify" if idx == target_count - 1 else "highlight")),
            "visual_hint": "Illuminate the current node and fade the previous annotation.",
            "callout_text": label[:42],
            "trigger_text": label[:48],
            "camera_target": {"x": round(.24 + .52 * idx / max(1, target_count - 1), 3), "y": round(.40 + .14 * (idx % 2), 3)},
            "camera": camera_defaults(idx, target_count),
            "active_elements": [label[:36]], "dim_others": True, "visual_pattern": "progressive_reveal",
            "enter_delay": round(idx * .18, 3), "exit_fade": .18,
            "hold_sec": .6 if idx == target_count - 1 else .28,
        })
    return _compact_scene_beats(result, duration)


def align_scene_beats(scene: Mapping[str, Any], word_timestamps: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Align beat starts to real word timestamps, falling back to phrase slots."""
    beats = structured_scene_beats(scene)
    start = _num(scene.get("start_time"), 0.0)
    duration = max(.05, _num(scene.get("audio_duration_sec"), _num(scene.get("duration"), 2.0)))
    words = [w for w in word_timestamps if start - .1 <= _num(w.get("start"), start) <= start + duration + .1]
    def tokens(value: Any) -> List[str]:
        return [part for part in re.findall(r"[a-z0-9]+|[\u0900-\u097f]+", str(value or "").lower()) if part]
    starts: List[float] = []
    cursor = 0
    for idx, beat in enumerate(beats):
        key_tokens = tokens(beat.get("trigger_text") or beat.get("callout_text") or beat.get("focus_id"))
        found = None
        # Match a phrase across consecutive recognized words. Substring matching
        # used to let common one-letter words trigger an unrelated visual beat.
        for wi in range(cursor, len(words)):
            spoken_tokens = tokens(words[wi].get("word") or words[wi].get("text"))
            if not spoken_tokens:
                continue
            candidate = spoken_tokens[0]
            phrase = next((
                key_tokens[ki:ki + len(spoken_tokens)]
                for ki in range(max(0, len(key_tokens) - len(spoken_tokens) + 1))
                if key_tokens[ki:ki + len(spoken_tokens)] == spoken_tokens
            ), None)
            exact_single = len(spoken_tokens) == 1 and len(candidate) >= 4 and candidate in key_tokens
            if phrase is not None or exact_single:
                found = max(0.0, min(duration, _num(words[wi].get("start"), start) - start))
                cursor = wi + 1
                break
        starts.append(found if found is not None else duration * idx / max(1, len(beats)))
    starts[0] = 0.0
    min_step = min(.16, duration / max(2.0, len(starts) * 2.2))
    for idx in range(1, len(starts)):
        tail_reserve = (len(starts) - idx) * min(.28, duration / max(2.0, len(starts) * 1.8))
        max_start = max(starts[idx - 1] + min_step, duration - tail_reserve)
        starts[idx] = max(starts[idx - 1] + min_step, min(max_start, starts[idx]))
    for idx, beat in enumerate(beats):
        beat["start_sec"] = round(min(duration, starts[idx]), 4)
        beat["end_sec"] = round(min(duration, starts[idx + 1] if idx + 1 < len(starts) else duration), 4)
        beat["start_ratio"] = round(beat["start_sec"] / duration, 5)
        beat["end_ratio"] = round(beat["end_sec"] / duration, 5)
        beat["hold_sec"] = min(_num(beat.get("hold_sec"), .3), max(0.0, beat["end_sec"] - beat["start_sec"]))
    return beats


_STYLE_LEAK_RE = re.compile(
    r"\b(?:3d\s+vinyl\s+toy(?:\s+robot)?|3d\s+toy\s+robot|claymorphism|glassmorphism|cyberpunk\s+3d)\b",
    re.IGNORECASE,
)



def _html25d_layout(scene_intent: str, visual_grammar: str, index: int = 0) -> str:
    """Choose a distinct 2.5D composition so no two scenes share one template."""
    grammar = str(visual_grammar or "").strip().lower()
    intent = str(scene_intent or "").strip().lower()
    if grammar in ("comparison", "table") or any(k in intent for k in ("comparison", "transformation")):
        return "compare"
    if grammar == "timeline" or "timeline" in intent:
        return "timeline"
    if grammar == "metric" or any(k in intent for k in ("metric", "optimization")):
        return "metrics"
    if grammar in ("architecture", "flow", "spatial", "native") or "architecture" in intent:
        return "pipeline"
    return ("pipeline", "timeline", "compare", "metrics")[index % 4]


def _build_html25d_card(title, role, bullets, accent, narr_short, code_lines=None, layout="pipeline"):
    """Build a topic-driven HTML 2.5D scene on a pure-black stage.

    The AI-supplied title, bullet labels and accent colour drive one of several
    distinct compositions (pipeline / timeline / compare / metrics) so each
    scene reads as topic content rather than a shared template. There is no card
    panel and no fixed chrome (badge / eyebrow / code panel / metrics row / on-card
    narration box). ``role``, ``narr_short`` and ``code_lines`` stay in the scene
    contract for callers but are no longer painted on the stage.
    """
    from html import escape as _html_escape

    layout = str(layout or "pipeline").strip().lower()
    if layout not in ("pipeline", "timeline", "compare", "metrics"):
        layout = "pipeline"

    labels = []
    for value in list(bullets or [])[:3]:
        label = " ".join(str(value or "").split()).strip()
        if label and label.lower() not in {x.lower() for x in labels}:
            labels.append(label[:34])
    labels += ["Input", "Process", "Outcome"]
    labels = labels[:3]
    title_text = " ".join(str(title or "Topic").split()).strip()[:56] or "Topic"
    safe_title = _html_escape(title_text)

    node_html = "".join(
        "<div class='flow-node' data-stage='%d'><span class='node-index'>%02d</span>"
        "<span class='node-label'>%s</span></div>" % (i + 1, i + 1, _html_escape(label))
        for i, label in enumerate(labels)
    )
    svg_labels = "".join(
        "<text x='%d' y='252' text-anchor='middle' class='svg-node-label'>%s</text>"
        % (220 + i * 320, _html_escape(label[:22]))
        for i, label in enumerate(labels)
    )

    if layout == "timeline":
        stage_inner = (
            "<div class='tl-rail'></div><div class='tl-steps'>"
            + "".join(
                "<div class='tl-step' data-stage='%d'><span class='tl-dot'>%d</span>"
                "<span class='tl-label'>%s</span></div>" % (i + 1, i + 1, _html_escape(label))
                for i, label in enumerate(labels)
            )
            + "</div>"
        )
        layout_css = (
            f".stage-timeline .tl-steps{{position:relative;display:flex;flex-direction:column;gap:22px;padding-left:18px}}"
            f".stage-timeline .tl-rail{{position:absolute;left:46px;top:26px;bottom:26px;width:4px;background:linear-gradient(180deg,{accent},rgba(0,0,0,0))}}"
            f".stage-timeline .tl-step{{position:relative;display:flex;align-items:center;gap:24px;padding:24px 28px;border:1.5px solid {accent}88;border-radius:22px;background:linear-gradient(160deg,{accent}26,rgba(0,0,0,.42));opacity:.34;transform:translateX(22px)}}"
            f".stage-timeline .tl-step.active{{opacity:1;transform:translateX(0)}}"
            f".stage-timeline .tl-dot{{width:58px;height:58px;flex:0 0 58px;border-radius:50%;display:grid;place-items:center;background:{accent}26;border:1.5px solid {accent};color:#ffffff;font-size:25px;font-weight:900}}"
            f".stage-timeline .tl-label{{font-weight:800;font-size:33px;line-height:1.15;color:#ffffff}}"
        )
    elif layout == "compare":
        stage_inner = (
            "<div class='cmp-grid'>"
            "<div class='cmp-col' data-stage='1'><span class='cmp-tag'>A</span><span class='cmp-label'>"
            + _html_escape(labels[0]) + "</span></div>"
            "<div class='cmp-vs'>VS</div>"
            "<div class='cmp-col' data-stage='2'><span class='cmp-tag'>B</span><span class='cmp-label'>"
            + _html_escape(labels[1]) + "</span></div>"
            "</div>"
        )
        layout_css = (
            f".stage-compare .cmp-grid{{display:grid;grid-template-columns:1fr auto 1fr;gap:24px;align-items:center}}"
            f".stage-compare .cmp-col{{min-height:330px;padding:32px;border:1.5px solid {accent}88;border-radius:26px;background:linear-gradient(160deg,{accent}26,rgba(0,0,0,.42));display:flex;flex-direction:column;gap:14px;justify-content:center;opacity:.34;transform:translateY(22px)}}"
            f".stage-compare .cmp-col.active{{opacity:1;transform:translateY(0)}}"
            f".stage-compare .cmp-tag{{color:{accent};font-size:26px;font-weight:900;letter-spacing:3px}}"
            f".stage-compare .cmp-label{{font-weight:800;font-size:38px;line-height:1.15;overflow-wrap:anywhere;color:#ffffff}}"
            f".stage-compare .cmp-vs{{width:98px;height:98px;border-radius:50%;display:grid;place-items:center;border:1.5px solid {accent};color:#ffffff;font-weight:900;font-size:28px;background:{accent}22}}"
        )
    elif layout == "metrics":
        stage_inner = (
            "<div class='mt-grid'>"
            + "".join(
                "<div class='mt-tile' data-stage='%d'><span class='mt-label'>%s</span>"
                "<span class='mt-bar'><i></i></span></div>" % (i + 1, _html_escape(label))
                for i, label in enumerate(labels)
            )
            + "</div>"
        )
        layout_css = (
            f".stage-metrics .mt-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:24px}}"
            f".stage-metrics .mt-tile{{padding:32px 28px;border:1.5px solid {accent}88;border-radius:22px;background:linear-gradient(160deg,{accent}26,rgba(0,0,0,.42));display:flex;flex-direction:column;gap:24px;opacity:.34;transform:translateY(20px)}}"
            f".stage-metrics .mt-tile.active{{opacity:1;transform:translateY(0)}}"
            f".stage-metrics .mt-label{{font-weight:800;font-size:32px;line-height:1.15;overflow-wrap:anywhere;color:#ffffff}}"
            f".stage-metrics .mt-bar{{height:14px;border-radius:999px;background:rgba(255,255,255,.14);overflow:hidden}}"
            f".stage-metrics .mt-bar i{{display:block;height:100%;width:calc(30% + (var(--stage-p,0) * 70%));background:linear-gradient(90deg,{accent},#ffffff)}}"
        )
    else:
        stage_inner = (
            "<div class='flow-line'></div><div class='packet'></div>"
            "<div class='flow-nodes'>" + node_html + "</div>"
        )
        layout_css = ""

    # Pure-black stage: no card panel, no fixed template chrome. Only the
    # AI-supplied topic, labels and accent colour drive the colourful content.
    css = f"""
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000000;color:#f8fafc;font-family:'Noto Sans Devanagari',Inter,system-ui,sans-serif}}
.glow{{position:absolute;border-radius:50%;filter:blur(80px);pointer-events:none}}
.glow-a{{top:-8%;left:-18%;width:74%;height:42%;background:radial-gradient(circle,{accent}55,transparent 70%)}}
.glow-b{{bottom:2%;right:-20%;width:78%;height:48%;background:radial-gradient(circle,{accent}3a,transparent 72%)}}
.scene{{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;gap:54px;padding:150px 88px 340px;box-sizing:border-box}}
.title{{position:relative;z-index:2;font-size:clamp(42px,6.6vw,80px);font-weight:900;line-height:1.06;max-width:100%;overflow-wrap:anywhere;background:linear-gradient(135deg,{accent},#ffffff);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}
.visual-stage{{position:relative;z-index:2;display:flex;flex-direction:column;justify-content:center}}
.flow-line{{position:absolute;left:6%;right:6%;top:50%;height:3px;background:linear-gradient(90deg,{accent}00,{accent},{accent}00);box-shadow:0 0 22px {accent}99}}
.packet{{position:absolute;top:calc(50% - 10px);left:6%;width:20px;height:20px;border-radius:50%;background:#ffffff;box-shadow:0 0 0 8px {accent}33,0 0 28px #ffffff}}
.flow-nodes{{position:relative;display:grid;grid-template-columns:repeat(3,1fr);gap:26px}}
.flow-node{{min-height:210px;padding:30px 24px;border:1.5px solid {accent}88;border-radius:28px;background:linear-gradient(160deg,{accent}26,rgba(0,0,0,.42));display:flex;flex-direction:column;justify-content:space-between;align-items:flex-start;opacity:.32;transform:translateY(24px) scale(.96);box-shadow:0 0 44px {accent}1f,inset 0 1px 0 rgba(255,255,255,.08)}}
.flow-node.active{{opacity:1;transform:translateY(0) scale(1)}}
.node-index{{color:{accent};font-size:30px;font-weight:900;letter-spacing:3px}}
.node-label{{font-weight:800;font-size:34px;line-height:1.14;overflow-wrap:anywhere;color:#ffffff}}
{layout_css}
"""

    html_doc = f"""<!DOCTYPE html>
<html style='width:1080px;height:1920px;overflow:hidden;margin:0'>
<head><meta charset='utf-8'/><style>{css}</style></head><body>
<div class='glow glow-a'></div><div class='glow glow-b'></div>
<div class='scene'>
<div class='title'>{safe_title}</div>
<div class='visual-stage stage-{layout}'>{stage_inner}</div>
</div>
<script>
window.__setStudioProgress=function(p){{
  p=Math.max(0,Math.min(1,Number(p)||0));
  document.documentElement.style.setProperty('--flow-p',String(p));
  var energy=Math.max(.2,Math.min(1,Number(arguments[2])||.55));
  var packet=document.querySelector('.packet');
  if(packet){{
    packet.style.left=(6 + (76*p)).toFixed(3)+'%';
    packet.style.opacity=String(.35 + (p*.65));
    packet.style.transform='scale('+(.72 + (energy*.55)).toFixed(3)+')';
  }}
  var stages=[].slice.call(document.querySelectorAll('[data-stage]'));
  stages.forEach(function(el,i){{
    var threshold=(i+1)/(stages.length+1);
    el.classList.toggle('active',p >= threshold);
    el.style.setProperty('--node-p',String(Math.max(0,Math.min(1,(p-threshold+.18)/.18))));
    el.style.setProperty('--stage-p',String(Math.max(0,Math.min(1,(p-threshold+.18)/.18))));
  }});
}};
</script></body></html>"""

    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='1080' height='420' viewBox='0 0 1080 420'>"
        "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='0'>"
        f"<stop offset='0%' stop-color='{accent}'/><stop offset='100%' stop-color='#e0f2fe'/></linearGradient></defs>"
        "<rect width='1080' height='420' rx='24' fill='#050505'/><rect y='0' width='1080' height='6' fill='url(#g)'/>"
        "<path d='M140 210 H940' stroke='url(#g)' stroke-width='4' opacity='.8'/><circle cx='220' cy='210' r='62' fill='#0c0c0c' stroke='{0}' stroke-width='3'/><circle cx='540' cy='210' r='62' fill='#0c0c0c' stroke='{0}' stroke-width='3'/><circle cx='860' cy='210' r='62' fill='#0c0c0c' stroke='{0}' stroke-width='3'/>"
        "{1}</svg>"
    ).format(accent, svg_labels)
    return html_doc, css, svg


def _hex_to_rgb01(value: str) -> List[float]:
    raw = str(value or "").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6:
        raw = "38bdf8"
    try:
        r, g, b = (int(raw[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        r, g, b = 56, 189, 248
    return [round(r / 255, 4), round(g / 255, 4), round(b / 255, 4), 1]


def _build_html25d_lottie(title, role, accent, bullets=None):
    """Build a compact, valid Lottie JSON mirroring the HTML 2.5D flow motion.

    A packet sweeps across three node cards, matching the on-card
    ``__setStudioProgress`` animation so the Lottie tab is a real artifact
    rather than a placeholder skeleton.
    """
    labels: List[str] = []
    for value in list(bullets or [])[:3]:
        label = " ".join(str(value or "").split()).strip()
        if label:
            labels.append(label[:20])
    labels += ["Input", "Process", "Outcome"]
    labels = labels[:3]
    col = _hex_to_rgb01(accent)
    node_x = [220, 540, 860]
    layers: List[Dict[str, Any]] = []
    for i, x in enumerate(node_x):
        layers.append({
            "ddd": 0, "ind": i + 1, "ty": 4, "nm": f"node-{i + 1}", "sr": 1,
            "ks": {
                "o": {"a": 1, "k": [
                    {"t": i * 15, "s": [0], "e": [100]},
                    {"t": i * 15 + 15, "s": [100]},
                ]},
                "r": {"a": 0, "k": 0},
                "p": {"a": 0, "k": [x, 210, 0]},
                "a": {"a": 0, "k": [0, 0, 0]},
                "s": {"a": 0, "k": [100, 100, 100]},
            },
            "ao": 0,
            "shapes": [{
                "ty": "gr", "it": [
                    {"ty": "rc", "d": 1, "s": {"a": 0, "k": [150, 120]}, "p": {"a": 0, "k": [0, 0]}, "r": {"a": 0, "k": 18}},
                    {"ty": "fl", "c": {"a": 0, "k": col}, "o": {"a": 0, "k": 18}},
                    {"ty": "st", "c": {"a": 0, "k": col}, "o": {"a": 0, "k": 100}, "w": {"a": 0, "k": 3}},
                    {"ty": "tr", "p": {"a": 0, "k": [0, 0]}, "a": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [100, 100]}, "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100}},
                ],
            }],
            "ip": 0, "op": 90, "st": 0, "bm": 0,
        })
    layers.append({
        "ddd": 0, "ind": 4, "ty": 4, "nm": "packet", "sr": 1,
        "ks": {
            "o": {"a": 1, "k": [
                {"t": 0, "s": [20], "e": [100]},
                {"t": 12, "s": [100]},
                {"t": 78, "s": [100], "e": [20]},
                {"t": 90, "s": [20]},
            ]},
            "r": {"a": 0, "k": 0},
            "p": {"a": 1, "k": [
                {"t": 0, "s": [150, 210, 0], "e": [930, 210, 0], "i": {"x": [0.42], "y": [1]}, "o": {"x": [0.58], "y": [0]}},
                {"t": 90, "s": [930, 210, 0]},
            ]},
            "a": {"a": 0, "k": [0, 0, 0]},
            "s": {"a": 0, "k": [100, 100, 100]},
        },
        "ao": 0,
        "shapes": [{
            "ty": "gr", "it": [
                {"ty": "rc", "d": 1, "s": {"a": 0, "k": [34, 34]}, "p": {"a": 0, "k": [0, 0]}, "r": {"a": 0, "k": 17}},
                {"ty": "fl", "c": {"a": 0, "k": [0.97, 0.98, 0.99, 1]}, "o": {"a": 0, "k": 100}},
                {"ty": "tr", "p": {"a": 0, "k": [0, 0]}, "a": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [100, 100]}, "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100}},
            ],
        }],
        "ip": 0, "op": 90, "st": 0, "bm": 0,
    })
    return {
        "v": "5.9.0", "fr": 30, "ip": 0, "op": 90, "w": 1080, "h": 1920,
        "nm": f"NanoPro HTML 2.5D · {str(title or 'Scene')[:40]}",
        "ddd": 0, "assets": [], "layers": layers,
        "_nanopro": {
            "mode": "html25d", "role": str(role or "CONTENT"), "labels": labels,
            "note": "Packet sweeps the three node cards, matching the on-card __setStudioProgress motion.",
        },
    }


def _sync_html_card_data(scene: Dict[str, Any], vd: Dict[str, Any], lottie_data: Any = None) -> Dict[str, Any]:
    """Build or refresh scene['html_card_data'] WITHOUT ever dropping engine code or provenance flags."""
    prev = scene.get("html_card_data") if isinstance(scene.get("html_card_data"), dict) else {}
    hcd: Dict[str, Any] = dict(prev)
    title = str(vd.get("title") or scene.get("title") or prev.get("title") or "").strip()
    badge = str(scene.get("role") or prev.get("badge") or "content").upper()
    hcd["html"] = str(vd.get("html") or prev.get("html") or "")
    hcd["css"] = str(vd.get("css") or prev.get("css") or "")
    hcd["svg"] = str(vd.get("svg") or prev.get("svg") or "")
    hcd["lottie"] = lottie_data if isinstance(lottie_data, Mapping) else (vd.get("lottie") if isinstance(vd.get("lottie"), Mapping) else (prev.get("lottie") or {}))
    hcd["title"] = title
    hcd["badge"] = badge
    for _ek in ("canvas", "three", "gsap", "rive", "rive_url", "blender_py") + _EXTRA_ENGINE_KEYS:
        val = str(vd.get(_ek) if vd.get(_ek) not in (None, "") else prev.get(_ek) or "").strip()
        vd[_ek] = val
        hcd[_ek] = val
        if _ek != "rive_url":
            auth = bool(vd.get(f"ai_authored_{_ek}") or prev.get(f"ai_authored_{_ek}") or val)
            vd[f"ai_authored_{_ek}"] = auth
            hcd[f"ai_authored_{_ek}"] = auth
            src = str(vd.get(f"engine_source_{_ek}") or prev.get(f"engine_source_{_ek}") or ("ai" if val else "")).strip()
            if val and not src:
                src = "ai"
            vd[f"engine_source_{_ek}"] = src
            hcd[f"engine_source_{_ek}"] = src
    hcd["ai_authored_svg"] = bool(vd.get("ai_authored_svg") or prev.get("ai_authored_svg"))
    hcd["ai_authored_lottie"] = bool(vd.get("ai_authored_lottie") or prev.get("ai_authored_lottie"))
    active_eng = vd.get("active_engines") if vd.get("active_engines") is not None else prev.get("active_engines")
    if isinstance(active_eng, (list, tuple)):
        cleaned_active = [str(x).strip().lower() for x in active_eng if str(x).strip()]
        vd["active_engines"] = cleaned_active
        hcd["active_engines"] = cleaned_active
    scene["html_card_data"] = hcd
    return hcd


def _apply_plan_to_scenes(
    scenes: List[Dict[str, Any]],
    plan: Sequence[Mapping[str, Any]],
    viral_context: Mapping[str, Any] | None = None,
) -> None:
    """Overwrite each scene's on-screen text, narration and duration from the AI plan."""
    # Normalize once in this scope so every scene reads the explicit flow context.
    context = dict(viral_context) if isinstance(viral_context, Mapping) else {}
    prev_vmode = ""
    used_plugin_renderers: set[str] = set()
    for idx, scene in enumerate(scenes):
        entry = plan[idx % len(plan)]
        data = scene.setdefault("visual_data", {})
        title = str(entry.get("title") or "").strip()
        if title:
            data["title"] = title[:42]
        subtitle = str(entry.get("subtitle") or "").strip()
        if subtitle:
            data["subtitle"] = subtitle[:48]
        scene_intent = str(entry.get("scene_intent") or "").strip().lower()[:32]
        visual_grammar = str(entry.get("visual_grammar") or "").strip().lower()[:40]
        semantic_visual_brief = str(entry.get("semantic_visual_brief") or "").strip()[:320]
        if scene_intent:
            data["scene_intent"] = scene_intent
        if visual_grammar:
            data["visual_grammar"] = visual_grammar
        if semantic_visual_brief:
            data["semantic_visual_brief"] = semantic_visual_brief
        plugin_choice = entry.get("hero_card_plugin")
        if isinstance(plugin_choice, Mapping):
            try:
                from hero_card_plugins.plugin_renderer import registry as _plugin_registry, resolve_renderer_id

                renderer_id = resolve_renderer_id(str(plugin_choice.get("renderer_id") or ""))
                slots = plugin_choice.get("slots")
                plugin_config = _plugin_registry().get("plugins", {}).get(renderer_id or "", {})
                required_slots = set(plugin_config.get("required_slots") or [])
                clean_slots = dict(slots) if isinstance(slots, Mapping) else {}
                clean_slots.setdefault("title", title or data.get("title") or "")
                if renderer_id and isinstance(slots, Mapping) and required_slots.issubset(clean_slots):
                    data["plugin_renderer_id"] = renderer_id
                    data["plugin_slots"] = clean_slots
                    used_plugin_renderers.add(renderer_id)
            except Exception:
                # An invalid/unavailable optional plugin silently leaves the native card path intact.
                pass
        # The Director may omit the optional plugin even when the scene has a
        # strong semantic visual explanation. Repair that omission locally from
        # the live discovered adapter catalog; explicit valid choices above win.
        if not data.get("plugin_renderer_id"):
            try:
                from core.visual_planner import plan_scene_visual
                from hero_card_plugins.plugin_renderer import registry as _plugin_registry

                planning_scene = dict(scene)
                planning_scene["title"] = title or planning_scene.get("title")
                planning_scene["scene_intent"] = scene_intent or planning_scene.get("scene_intent") or ""
                planning_scene["visual_grammar"] = visual_grammar or planning_scene.get("visual_grammar") or ""
                planning_data = dict(data)
                planning_data["semantic_visual_brief"] = semantic_visual_brief or planning_data.get("semantic_visual_brief") or ""
                if isinstance(entry.get("blocks"), list):
                    planning_data["blocks"] = entry.get("blocks")
                if isinstance(entry.get("data_flow"), Mapping):
                    planning_data["data_flow"] = entry.get("data_flow")
                if isinstance(entry.get("table_rows"), list):
                    planning_data["table_rows"] = entry.get("table_rows")
                planning_scene["visual_data"] = planning_data
                visual_plan = plan_scene_visual(planning_scene, used_plugin_renderers)
                data["scene_intent"] = visual_plan["intent"]
                data["visual_grammar"] = visual_plan["visual_grammar"]
                renderer_id = str(visual_plan.get("renderer_id") or "")
                slots = visual_plan.get("slots") or {}
                config = _plugin_registry().get("plugins", {}).get(renderer_id, {})
                required = set(config.get("required_slots") or [])
                if renderer_id and isinstance(slots, Mapping) and required.issubset(slots):
                    data["plugin_renderer_id"] = renderer_id
                    data["plugin_slots"] = dict(slots)
                    used_plugin_renderers.add(renderer_id)
                    data["visual_selection_reason"] = "semantic_scene_planner"
            except Exception:
                # Semantic planning must never block the existing native path.
                pass
        code_line = str(entry.get("code_line") or "").strip()
        if code_line:
            data["code_line"] = code_line[:120]
        if isinstance(entry.get("metrics"), list) and entry["metrics"]:
            data["metrics"] = [dict(m) for m in entry["metrics"] if isinstance(m, Mapping)][:4]
        if entry.get("visual_mode"):
            vm = str(entry["visual_mode"]).strip().lower()[:20]
            if vm == "venn":
                probe = f"{title} {subtitle} {' '.join(str(b) for b in (entry.get('blocks') or []))}".lower()
                if not any(k in probe for k in ("inner join", "left join", "right join", "full join", "cross join", "venn", "intersect", "set overlap")):
                    vm = "side_by_side_vs" if any(k in probe for k in (" vs ", "versus", "compare", "tradeoff", "reporting", "storage")) else ""
            # Prevent back-to-back repetitive special modes (e.g. 4x mistake_diff)
            if vm and vm != prev_vmode:
                data["visual_mode"] = vm
                prev_vmode = vm
            else:
                data.pop("visual_mode", None)
                prev_vmode = ""
        else:
            prev_vmode = ""
        if isinstance(entry.get("table_rows"), list) and entry["table_rows"]:
            data["table_rows"] = [dict(r) for r in entry["table_rows"] if isinstance(r, Mapping)][:4]
        blocks = [
            _STYLE_LEAK_RE.sub("", str(b)).strip(" -:|")[:40]
            for b in (entry.get("blocks") or [])
            if _STYLE_LEAK_RE.sub("", str(b)).strip(" -:|")
        ][:4]
        if blocks:
            data["blocks"] = [{"label": b, "text": b} for b in blocks]
            data["nodes"] = [{"label": b} for b in blocks]
        if isinstance(entry.get("data_flow"), Mapping) and entry["data_flow"].get("nodes"):
            data["data_flow"] = dict(entry["data_flow"])
        elif len(blocks) >= 2 and str(data.get("visual_grammar") or visual_grammar or "").lower() in {
            "pipeline", "lineage_flow", "replication_topology", "architecture_flow", "security_matrix", "timeline_flow", "sql_table"
        }:
            # Build a clean structural flow graph strictly from this scene's own block labels (never hardcoded topics).
            _flow_nodes = [
                {"id": f"n{bi + 1}", "label": b, "role": ("source" if bi == 0 else ("sink" if bi == len(blocks) - 1 else "process")), "state": "active", "column": bi, "lane": 0}
                for bi, b in enumerate(blocks)
            ]
            _edge_kind = "security" if "security" in str(data.get("visual_grammar") or "").lower() else ("lineage" if "lineage" in str(data.get("visual_grammar") or "").lower() else "data")
            _flow_edges = [
                {"from": f"n{bi + 1}", "to": f"n{bi + 2}", "kind": _edge_kind}
                for bi in range(len(blocks) - 1)
            ]
            data["data_flow"] = {"nodes": _flow_nodes, "edges": _flow_edges}
        if isinstance(entry.get("beats"), list) and entry["beats"]:
            scene["beats"] = [dict(b) for b in entry["beats"] if isinstance(b, Mapping)][:5]
        narration = str(entry.get("narration") or "").strip()
        if narration:
            scene["narration"] = narration
            scene["narration_hinglish"] = str(entry.get("narration_hinglish") or "").strip() or narration
        # Re-measure the estimate from the resolved narration so scenes get varied timing.
        words = len([w for w in str(scene.get("narration") or "").split() if any(ch.isalnum() for ch in w)])
        scene["duration"] = round(max(2.0, words / 2.4), 2)
        # HTML 2.5D: generate per-scene HTML from the normalized flow context.
        _h25d_active = str(context.get("html25d_mode") or "")
        _entry_vd    = entry.get("visual_data") if isinstance(entry.get("visual_data"), dict) else {}
        _ai_html     = str(_entry_vd.get("html") or entry.get("html") or "").strip()
        _entry_vm    = str(data.get("visual_mode") or entry.get("visual_mode") or "").strip()
        if _h25d_active or _ai_html or _entry_vm == "html25d":
            _sc_title  = str(data.get("title") or scene.get("title") or "").strip()
            _sc_narr   = str(scene.get("narration") or "").strip()
            _sc_role   = str(scene.get("role") or "content").upper()
            _sc_blocks = [
                str((b.get("label") if isinstance(b, dict) else b) or "").strip()
                for b in (data.get("blocks") or [])
                if str((b.get("label") if isinstance(b, dict) else b) or "").strip()
            ][:3]
            _sc_domain = str(data.get("domain") or "").lower()
            _accent = (
                "#38bdf8" if any(k in _sc_domain for k in ("data", "sql", "warehouse", "etl"))
                else "#a855f7" if any(k in _sc_domain for k in ("ai", "ml", "llm", "rag", "vector"))
                else "#34d399" if any(k in _sc_domain for k in ("security", "auth", "govern"))
                else "#f472b6" if any(k in _sc_domain for k in ("front", "ui", "mobile"))
                else "#60a5fa"
            )
            _bullets    = _sc_blocks or [w for w in _sc_narr.split() if len(w) > 4][:3]
            _narr_short = (_sc_narr[:60] + "...") if len(_sc_narr) > 60 else _sc_narr
            _sc_code_lines = entry.get("code_lines") if isinstance(entry.get("code_lines"), list) else []
            _gen_layout = _html25d_layout(scene_intent, visual_grammar, idx)
            _gen_html, _gen_css, _gen_svg = _build_html25d_card(
                _sc_title, _sc_role, _bullets, _accent, _narr_short, _sc_code_lines, layout=_gen_layout
            )
            _ai_css_scene = str(entry.get("css") or "").strip()
            _ai_svg_scene = str(entry.get("svg") or "").strip()
            _ai_js_scene = str(entry.get("js") or "").strip()
            _ai_html_scene = str(entry.get("html") or "").strip()
            # No gate: the AI-authored bundle is authoritative. Whenever the
            # provider returned scene markup we render it verbatim, with no
            # length / keyframe / svg thresholds and no duplicate-bundle
            # substitution. The local 2.5D shell is only a last resort for a
            # genuinely empty response (provider timeout / no bundle at all).
            if _ai_html_scene and "<" in _ai_html_scene:
                _exec_html = _ai_html_scene
                if _ai_js_scene and "__setStudioProgress" not in _ai_html_scene:
                    _exec_html += f"<script>{_ai_js_scene}</script>"
                data["html"] = _exec_html
                # Keep CSS as its own artifact so the wrapper injects it and the
                # editor's CSS tab shows the AI stylesheet.
                data["css"] = _ai_css_scene or _gen_css
                data["svg"] = _ai_svg_scene or _gen_svg
                data["ai_authored_code"] = True
            else:
                # Empty provider bundle only: use the safe local shell; AI
                # semantic fields still drive every label and code fallback.
                data["html"] = _gen_html
                data["css"] = _gen_css
                data["svg"] = _gen_svg
                data["ai_authored_code"] = False
            _ai_lottie = entry.get("lottie") if isinstance(entry.get("lottie"), Mapping) else None
            data["lottie"] = _ai_lottie or _build_html25d_lottie(_sc_title, _sc_role, _accent, _bullets)
            # Optional advanced-engine layers (Canvas frame module / Three.js /
            # GSAP+Pixi / Rive). Only AI-authored code is kept; an empty value
            # keeps the layer unmounted so nothing is fabricated locally.
            _ai_canvas_scene = str(entry.get("canvas") or "").strip()
            _ai_three_scene  = str(entry.get("three") or "").strip()
            _ai_gsap_scene   = str(entry.get("gsap") or "").strip()
            _ai_rive_scene   = str(entry.get("rive") or "").strip()
            _ai_rive_url_scene = str(entry.get("rive_url") or "").strip()
            data["canvas"] = _ai_canvas_scene
            data["three"] = _ai_three_scene
            data["gsap"] = _ai_gsap_scene
            data["rive"] = _ai_rive_scene
            data["rive_url"] = _ai_rive_url_scene if _ai_rive_scene else ""
            # Extended engine family — store each AI-authored code (or "").
            for _key in _EXTRA_ENGINE_KEYS:
                data[_key] = str(entry.get(_key) or "").strip()
            # Provenance flags let the renderer mount only the AI-authored
            # artifacts as live layers; the locally generated SVG/Lottie
            # fallbacks stay editor-only because mounting them would duplicate
            # the card's own diagram behind the scene.
            data["ai_authored_svg"] = bool(_ai_svg_scene)
            data["ai_authored_lottie"] = bool(_ai_lottie)
            data["ai_authored_canvas"] = bool(_ai_canvas_scene)
            data["ai_authored_three"] = bool(_ai_three_scene)
            data["ai_authored_gsap"] = bool(_ai_gsap_scene)
            data["ai_authored_rive"] = bool(_ai_rive_scene)
            for _key in _EXTRA_ENGINE_KEYS:
                data[f"ai_authored_{_key}"] = bool(data[_key])
            data["visual_mode"] = "html25d"
            _sync_html_card_data(scene, data, lottie_data=data.get("lottie") or {})
_CREATIVE_CARD_POOL: Tuple[str, ...] = (
    "mobile_app_mockup",
    "kpi_glass_card",
    "pr_diff_card",
    "prompt_agent_card",
    "notification_stack",
    "api_request_card",
    "roadmap_timeline",
    "iam_security_matrix",
    "chat_thread",
    "mcq_quiz_card",
    "flashcard_flip",
    "scoreboard_leaderboard",
    "pie_donut_chart",
    "network_graph",
    "isometric_3d_card",
    "glowing_timeline_chart",
    "terminal_typing",
    "git_branch_flow",
    "data_pipeline_3d",
    "heatmap_grid",
    "database_schema_3d",
    "security_lock_matrix",
    "3d_pipeline_flow",
    "3d_database_explorer",
    "isometric_3d_architecture",
    "holographic_terminal",
    "3d_security_command_center",
    "orbiting_3d_system",
    "3d_git_universe",
    "split_screen_3d_compare",
    "3d_microservices_mesh",
    "3d_kubernetes_cluster",
    "3d_api_request_journey",
    "3d_deployment_rolling",
    "3d_failure_cascade",
    "3d_ai_agent_workflow",
    "prompt_to_product_hero",
    "integration_ecosystem_hero",
    "live_product_dashboard_hero",
    "trust_compliance_proof_hero",
    "soft_3d_product_stage_hero",
    "query_plan_waterfall",
    "cdc_log_stream",
    "data_lineage_graph",
    "retry_backoff_timeline",
    "rag_vector_space",
    "agent_tool_trace",
    "partition_skew_visualizer",
    "schema_evolution_diff",
    "layered_3d_stack",
    "audit_shield_card",
    "orbiting_metric_ring",
    "split_diff_terminal",
    "video_scrubber_zoom",
    "command_palette_overlay",
    "state_machine_transition",
    "queue_worker_flow",
    "fanout_fanin_dag",
    "agent_plan_execution",
    "rag_grounding_chain",
    "data_contract_validation",
    "dependency_impact_blast_radius",
    "deployment_progressive_delivery",
    "realtime_backpressure_river",
    "incident_timeline_reconstruction",
    "privacy_redaction_pipeline",
    "model_evaluation_rubric",
    "file_transfer",
    "bento_grid",
    "laptop_demo",
    "before_after_slider",
    "marker_draw",
    "tunnel_helix",
    "extrude_stat",
    "page_scroll",
    "browser_highlight",
    "normalized_chain",
    "side_by_side_vs",
)

_LOCKED_SEMANTIC_MODES = {"star_hub", "normalized_chain", "venn", "sql_table", "tree", "metric_bars"}


def _resolve_meaning_visuals(
    scenes: List[Dict[str, Any]],
    variation_run: int = 0,
    avoid_modes: Sequence[str] = (),
) -> None:
    """Align each scene's rendered visual_mode and layout with what the voice actually says.

    When ``variation_run`` > 0, flexible scenes rotate across our 11+ animated
    modern cards (skipping adjacent repeats and previous-run slots in ``avoid_modes``)
    while preserving strict semantic locks (star_hub, venn, sql_table, tree, metric_bars).
    """
    used_layouts = {str((sc.get("visual_data") or {}).get("layout") or "") for sc in scenes}
    total = len(scenes)
    prev_vm = ""
    used_vms: set[str] = set()
    var_run = max(0, int(variation_run or 0))
    avoid_list = [str(x or "").strip().lower() for x in (avoid_modes or ())]
    for idx, sc in enumerate(scenes):
        vd = sc.setdefault("visual_data", {})
        role = str(sc.get("role") or "content").lower()
        title = str(vd.get("title") or "")
        sub = str(vd.get("subtitle") or "")
        narr = str(sc.get("narration") or "") + " " + str(sc.get("narration_hinglish") or "")
        blocks = [str((b.get("label") if isinstance(b, Mapping) else b) or "") for b in (vd.get("blocks") or [])]
        probe = f"{title} {sub} {narr} {' '.join(blocks)}".lower()
        cur_vm = str(vd.get("visual_mode") or "").strip().lower()
        cur_layout = str(vd.get("layout") or "").strip().lower()
        prev_slot_vm = avoid_list[idx] if idx < len(avoid_list) else ""

        # Never force a bash terminal log view onto non-log conceptual scenes.
        has_log_intent = any(k in probe for k in ("log", "trace", "error", "debug", "bash", "cli", "terminal", "crash", "oom", "alert", "monitor"))
        if cur_layout == "terminal_log_view" and not has_log_intent:
            replacement = next(
                (cand for cand in ("compare", "step_timeline_card", "layers", "pipeline", "timeline", "dag_flow_pipeline", "hub", "split_vs_hook") if cand not in used_layouts),
                cur_layout,
            )
            if replacement != cur_layout:
                used_layouts.discard(cur_layout)
                used_layouts.add(replacement)
                vd["layout"] = replacement
                vd["archetype"] = replacement

        # Drop generic placeholder SQL when the sentence isn't teaching code syntax.
        code_line = str(vd.get("code_line") or "").strip()
        if code_line.lower().startswith("select key, count(*)") and not any(k in probe for k in ("syntax", "count(*)", "group by", "where ", "select ")):
            vd.pop("code_line", None)

        if role == "hook" or idx == 0 or idx == total - 1 or role in {"summary", "cta"}:
            prev_vm = cur_vm
            continue

        # Attach purposeful animated popup badge ONLY when the scene discusses a real risk, drift, security lock, or audit check.
        # Strict word-boundary checks prevent false matches (e.g. "memory leak" must NEVER trigger "PII SHIELD ENFORCED").
        if not vd.get("alert_popup"):
            if re.search(r"\b(schema drift|schema mismatch|drift detected)\b", probe):
                vd["alert_popup"] = {"title": "SCHEMA DRIFT ALERT", "detail": "Auto-check before write", "level": "warn"}
            elif re.search(r"\b(oom|out of memory|memory ?error|memory spill|memory leaks?|heap crash|memory spike)\b", probe):
                vd["alert_popup"] = {"title": "MEMORY SPILL WARNING", "detail": "Partition guard active", "level": "crit"}
            elif re.search(r"\b(pii|data masking|aes-256|encrypt(?:ion|ed)?|unmasked|data leak|security breach)\b", probe):
                vd["alert_popup"] = {"title": "PII SHIELD ENFORCED", "detail": "AES-256 masking active", "level": "sec"}
            elif re.search(r"\b(audit trail|compliance|rbi|gdpr|checksum|reconciliation)\b", probe):
                vd["alert_popup"] = {"title": "AUDIT TRAIL LOCKED", "detail": "100% lineage verified", "level": "ok"}

        # Keep valid explicit semantic modes from LLM, otherwise infer from the sentence.
        has_explicit_metrics = isinstance(vd.get("metrics"), list) and len(vd.get("metrics") or []) >= 2
        if has_explicit_metrics:
            if not cur_vm or cur_vm == "auto":
                vd["visual_mode"] = "metric_bars"
            prev_vm = str(vd.get("visual_mode") or "")
            continue

        inferred = cur_vm if cur_vm not in {"", "auto"} else ""
        is_set_join = any(k in probe for k in ("inner join", "left join", "right join", "full join", "cross join", "venn", "intersect", "set overlap"))
        is_star_structure = (
            ("star" in probe and any(k in probe for k in ("central", "fact", "dimension", "direct", "spoke", "hub", "connect", "judte")))
            or ("central" in probe and "fact" in probe)
        )
        is_norm_structure = (
            ("snowflake" in probe and any(k in probe for k in ("normaliz", "sub", "depth", "hierarchy", "hierarch", "multi", "chain", "level")))
            or any(k in probe for k in ("normalized schema", "sub-dimension", "multi-hop", "lineage chain"))
        )
        is_perf_compare = any(k in probe for k in ("fast", "slow", "performance", "latency", "speed", "joins badh", "joins grow", "overhead", "hit", "storage cost"))
        is_tradeoff_vs = (
            ("vs" in probe or "versus" in probe or ("star" in probe and "snowflake" in probe) or ("reporting" in probe and "storage" in probe))
            and not is_set_join
            and not any(k in probe for k in ("avoid", "mistake", "wrong pattern"))
        )
        is_sql_filter_scene = (
            any(k in probe for k in ("where ", "having ", "table scan", "full scan", "index scan", "rows", "row ", "filter", "select ", "column", "record"))
            and "star schema" not in probe
            and "snowflake schema" not in probe
        )
        is_tree_scene = any(k in probe for k in ("b-tree", "btree", "binary tree", "root node", "leaf node", "json tree", "decision tree", "xml tree"))
        is_mistake_scene = any(k in probe for k in ("avoid", "mistake", "wrong", "myth", "trap", "don't", "never", "anti-pattern", "bad practice", "slowdown", "bug", "error", "oom"))
        is_file_transfer = (
            bool(re.search(r"\b(transfer|file transfer|ingest|ingestion|etl|copy|sync|upload|parquet|cdc|replication|extract|load|s3|bucket|stream)\b", probe))
            and not is_star_structure
            and not is_norm_structure
            and not is_set_join
        )
        is_laptop_demo = (
            bool(re.search(r"\b(dashboard|website|browser|laptop|demo|web app|bi report|run pipeline|click|console|workspace|interactive ui)\b", probe))
            and not is_star_structure
            and not is_norm_structure
            and not is_set_join
        )
        is_page_scroll = (
            bool(re.search(r"\b(scroll|viewport|document|section|walkthrough|config|spec|checklist|audit log|scan through)\b", probe))
            and not is_star_structure
            and not is_norm_structure
            and not is_set_join
        )
        is_before_after = (
            bool(re.search(r"\b(before|after|slider|legacy vs|upgrade|refactor|instead of)\b", probe))
            and not is_star_structure
            and not is_norm_structure
            and not is_set_join
        )
        is_browser_hl = (
            bool(re.search(r"\b(github|repo|readme|docs|stars|webpage|promo)\b", probe))
            and not is_star_structure
            and not is_set_join
        )
        is_marker = bool(re.search(r"\b(secret|golden rule|obvious|remember|myth|truth)\b", probe))
        is_bento = bool(re.search(r"\b(bento|modules|toolkit|features|components|tile grid)\b", probe)) and not is_star_structure
        is_tunnel = bool(re.search(r"\b(throughput|concurrency|distributed layers|scale|helix|parallel stream)\b", probe)) and not is_star_structure
        is_extrude = bool(re.search(r"\b(\d+(?:x|ms|k|\+)|speedup|faster)\b", probe)) and not is_star_structure and not is_perf_compare
        is_mobile_mockup = bool(re.search(r"\b(mobile|phone|ios|android|smartphone|checkout app|push notification)\b", probe)) and not is_star_structure
        is_chat_thread = bool(re.search(r"\b(chat|dialogue|conversation|interview|slack|reply|ask)\b", probe)) and not is_star_structure
        is_pr_diff = bool(re.search(r"\b(pull request|pr merge|git diff|commit|branch|code review)\b", probe)) and not is_star_structure
        is_mcq_quiz = bool(re.search(r"\b(quiz|mcq|poll|question|guess|which option)\b", probe)) and not is_star_structure
        is_prompt_agent = bool(re.search(r"\b(prompt|claude|agent|tool call|copilot|llm)\b", probe)) and not is_star_structure
        is_kpi_glass = bool(re.search(r"\b(kpi|glass|scorecard|uptime|sla|roi|telemetry)\b", probe)) and not is_star_structure
        is_notif_stack = bool(re.search(r"\b(alert stack|notification|toast|incident|paging|pagerduty)\b", probe)) and not is_star_structure
        is_iam_matrix = bool(re.search(r"\b(iam|rbac|zero trust|permission|masking|aes-256|pii|compliance)\b", probe)) and not is_star_structure
        is_api_req = bool(re.search(r"\b(api|rest|webhook|endpoint|json|payload|http|status 200)\b", probe)) and not is_star_structure
        is_roadmap_tl = bool(re.search(r"\b(ci/cd|cicd|roadmap|milestone|deploy|stage|airflow dag)\b", probe)) and not is_star_structure
        is_flashcard = bool(re.search(r"\b(flashcard|misconception|myth vs|rule of thumb)\b", probe)) and not is_star_structure
        is_scoreboard = bool(re.search(r"\b(leaderboard|rank|top 3|benchmark tier|winner)\b", probe)) and not is_star_structure
        is_pie_donut = bool(re.search(r"\b(percentage|percent|market share|distribution|ratio|proportion|split|survey results|category comparison|share)\b", probe)) and not is_star_structure
        is_network_graph = bool(re.search(r"\b(service mesh|microservice|microservices|api architecture|dependencies|integrations|topology|network graph|nodes|edges|data flow between|connects? to)\b", probe)) and not is_star_structure
        is_isometric_3d = bool(re.search(r"\b(isometric|layered system|stacked layers|platform stack|3d card|depth|infrastructure stack|architecture layers)\b", probe)) and not is_star_structure
        is_glowing_timeline = bool(re.search(r"\b(timeline|milestone|release|roadmap|phase|progress over time|deployment stages|sprint|schedule)\b", probe)) and not is_star_structure
        is_terminal_typing = bool(re.search(r"\b(terminal|cli|command line|shell|bash|console|logs?|traceback|stdout|stderr)\b", probe)) and not is_star_structure
        is_git_branch_flow = bool(re.search(r"\b(git|branch|commit|merge|pull request|ci/cd|cicd|pipeline run|release branch)\b", probe)) and not is_star_structure
        is_data_pipeline_3d = bool(re.search(r"\b(data pipeline|etl|elt|source to warehouse|ingest|transform|warehouse|lakehouse|streaming pipeline)\b", probe)) and not is_star_structure
        is_heatmap_grid = bool(re.search(r"\b(heatmap|density|error rate|usage intensity|traffic|hotspot|correlation matrix)\b", probe)) and not is_star_structure
        is_database_schema_3d = bool(re.search(r"\b(database schema|table relationship|foreign key|primary key|entity relationship|erd|schema design)\b", probe)) and not is_star_structure
        is_security_lock_matrix = bool(re.search(r"\b(rbac|access policy|security matrix|permission matrix|pii controls|allow deny|authorization|role access)\b", probe)) and not is_star_structure
        is_3d_pipeline_flow = bool(re.search(r"\b(3d pipeline|pipeline flow|data flow|etl flow|ingest to warehouse|streaming flow)\b", probe)) and not is_star_structure
        is_3d_database_explorer = bool(re.search(r"\b(3d database|database explorer|tables? and relationships|schema explorer|data model)\b", probe)) and not is_star_structure
        is_isometric_3d_architecture = bool(re.search(r"\b(isometric architecture|3d architecture|cloud architecture|service architecture|microservice architecture)\b", probe)) and not is_star_structure
        is_holographic_terminal = bool(re.search(r"\b(holographic terminal|live terminal|terminal dashboard|command console)\b", probe)) and not is_star_structure
        is_3d_security_command_center = bool(re.search(r"\b(security command center|cyber command center|threat center|soc dashboard)\b", probe)) and not is_star_structure
        is_orbiting_3d_system = bool(re.search(r"\b(orbiting system|orbiting nodes|ecosystem|connected ecosystem|central hub)\b", probe)) and not is_star_structure
        is_3d_git_universe = bool(re.search(r"\b(git universe|3d git|commit universe|branch universe)\b", probe)) and not is_star_structure
        is_split_screen_3d_compare = bool(re.search(r"\b(split screen 3d|3d comparison|before after 3d|old vs new architecture)\b", probe)) and not is_star_structure
        is_3d_kubernetes_cluster = bool(re.search(r"\b(kubernetes|\bk8s\b|cluster|pods?|containers? orchestration)\b", probe)) and not is_star_structure
        is_3d_api_request_journey = bool(re.search(r"\b(api request|request journey|request path|http request|trace a request|api call flow)\b", probe)) and not is_star_structure
        is_3d_deployment_rolling = bool(re.search(r"\b(rolling deployment|rollout|blue.?green deployment|canary release|zero.?downtime deploy)\b", probe)) and not is_star_structure
        is_3d_failure_cascade = bool(re.search(r"\b(failure cascade|cascading failure|blast radius|service outage|incident propagation|dependency failure)\b", probe)) and not is_star_structure
        is_3d_ai_agent_workflow = bool(re.search(r"\b(agent workflow|ai agent|tool.?using agent|agentic workflow|agent tool call)\b", probe)) and not is_star_structure
        is_prompt_to_product_hero = bool(re.search(r"\b(prompt engineering|prompt to product|code generation|prompt.{0,20}(?:live )?output)\b", probe)) and not is_star_structure
        is_integration_ecosystem_hero = bool(re.search(r"\b(integration ecosystem|connected platforms?|aws.{0,30}(?:snowflake|airflow|mcp|api)|(?:aws|snowflake|airflow|mcp) integrations?)\b", probe)) and not is_star_structure
        is_live_product_dashboard_hero = bool(re.search(r"\b(live product dashboard|snowflake credits?|analytics dashboard|observability dashboard|dashboard metrics?)\b", probe)) and not is_star_structure
        is_trust_compliance_proof_hero = bool(re.search(r"\b(trust and compliance|security proof|rbac.{0,25}pii|pii masking|bfsi|compliance proof)\b", probe)) and not is_star_structure
        is_soft_3d_product_stage_hero = bool(re.search(r"\b(soft 3d|2\.5d|floating panels?|product stage|3d product hero)\b", probe)) and not is_star_structure
        is_query_plan_waterfall = bool(re.search(r"\b(sql explain|query plan|execution waterfall|partition pruning|hash join|spill.?to.?disk)\b", probe)) and not is_star_structure
        is_cdc_log_stream = bool(re.search(r"\b(cdc log|change data capture|wal|redo log|oracle.{0,25}(?:kafka|dms|sink)|insert.?update.?delete events?)\b", probe)) and not is_star_structure
        is_data_lineage_graph = bool(re.search(r"\b(data lineage|table.?to.?column lineage|impact analysis|column lineage|lineage graph)\b", probe)) and not is_star_structure
        is_retry_backoff_timeline = bool(re.search(r"\b(retry backoff|exponential backoff|dead.?letter queue|circuit.?breaker|airflow.{0,20}failure)\b", probe)) and not is_star_structure
        is_rag_vector_space = bool(re.search(r"\b(rag vector|chunking.{0,30}embedding|top.?k retrieval|rerank|context window)\b", probe)) and not is_star_structure
        is_agent_tool_trace = bool(re.search(r"\b(agent tool trace|multi.?agent|mcp execution|planner.{0,25}sql tool|guardrail check)\b", probe)) and not is_star_structure
        is_partition_skew_visualizer = bool(re.search(r"\b(partition skew|data skew|salting|rows.{0,20}partition|worker skew)\b", probe)) and not is_star_structure
        is_schema_evolution_diff = bool(re.search(r"\b(schema evolution|breaking schema|column drop|nullable mismatch|iceberg.{0,20}delta)\b", probe)) and not is_star_structure
        is_layered_3d_stack = bool(re.search(r"\b(layered 3d stack|ingestion.{0,25}staging|fact.{0,20}dimension|chunks?.{0,20}reranker|dns.{0,20}tls)\b", probe)) and not is_star_structure
        is_audit_shield_card = bool(re.search(r"\b(audit shield|sod|bod|eod recon|pii masking|rbi.{0,25}audit|tool guardrails?|grain.{0,20}freshness)\b", probe)) and not is_star_structure
        is_orbiting_metric_ring = bool(re.search(r"\b(orbiting metric|cost savings|sla completion|eval score progression|roi|time saved|storage.{0,20}compute ratio)\b", probe)) and not is_star_structure
        is_split_diff_terminal = bool(re.search(r"\b(split diff|select \*.{0,20}pruned columns|list.{0,20}generator|payload.{0,20}schema diff|merge.{0,20}rebase)\b", probe)) and not is_star_structure
        is_video_scrubber_zoom = bool(re.search(r"\b(video scrubber|lag\(\).{0,20}lead\(\)|dag task retry|cohort.{0,20}funnel|429 retry|commit history)\b", probe)) and not is_star_structure
        is_command_palette_overlay = bool(re.search(r"\b(command palette|ctrl.?k|profiler|benchmark run|model.{0,20}prompt switch|mcp.{0,20}skill trigger|shortcuts?)\b", probe)) and not is_star_structure
        is_3d_microservices_mesh = bool(re.search(r"\b(microservices? mesh|service mesh|microservice architecture|distributed services)\b", probe)) and not is_star_structure

        # Central scene-intent router runs after high-confidence domain locks are known.
        # Preserve legacy/manual modes and strict star/snowflake/join semantics.
        if cur_vm in {"", "auto"} and not (is_star_structure or is_norm_structure or is_set_join):
            inferred = route_visual_model(
                {
                    "title": title, "subtitle": sub, "narration": narr,
                    "blocks": vd.get("blocks") or [],
                    "scene_intent": vd.get("scene_intent") or sc.get("scene_intent") or "",
                },
                current_mode=cur_vm,
            ) or ""

        # Validate explicit LLM visual_mode choices against spoken words so AI Director
        # never forces unrelated sql_table / tree / mistake_diff / venn onto concepts.
        if inferred == "venn" and not is_set_join:
            inferred = ""
        if inferred == "sql_table" and not is_sql_filter_scene and not (isinstance(vd.get("table_rows"), list) and len(vd.get("table_rows") or []) >= 2):
            inferred = ""
        if inferred == "tree":
            if is_norm_structure:
                inferred = "normalized_chain"
            elif not is_tree_scene:
                inferred = ""
        if inferred == "mistake_diff" and not is_mistake_scene:
            inferred = "side_by_side_vs" if is_tradeoff_vs else ""

        if cur_layout == "radar" and not any(k in probe for k in ("radar", "heatmap", "distribution", "matrix axis", "multi-axis")):
            replacement = next(
                (cand for cand in ("compare", "step_timeline_card", "layers", "pipeline", "timeline", "dag_flow_pipeline", "hub") if cand not in used_layouts),
                cur_layout,
            )
            if replacement != cur_layout:
                used_layouts.discard(cur_layout)
                used_layouts.add(replacement)
                vd["layout"] = replacement
                vd["archetype"] = replacement

        is_strict_lock = False
        if not inferred:
            if is_star_structure and not is_perf_compare:
                inferred = "star_hub"
                is_strict_lock = True
            elif is_norm_structure and not is_perf_compare:
                inferred = "normalized_chain"
                is_strict_lock = True
            elif is_set_join:
                inferred = "venn"
                is_strict_lock = True
            elif is_3d_kubernetes_cluster and prev_vm != "3d_kubernetes_cluster":
                inferred = "3d_kubernetes_cluster"
            elif is_3d_api_request_journey and prev_vm != "3d_api_request_journey":
                inferred = "3d_api_request_journey"
            elif is_3d_deployment_rolling and prev_vm != "3d_deployment_rolling":
                inferred = "3d_deployment_rolling"
            elif is_3d_failure_cascade and prev_vm != "3d_failure_cascade":
                inferred = "3d_failure_cascade"
            elif is_3d_ai_agent_workflow and prev_vm != "3d_ai_agent_workflow":
                inferred = "3d_ai_agent_workflow"
            elif is_prompt_to_product_hero and prev_vm != "prompt_to_product_hero":
                inferred = "prompt_to_product_hero"
            elif is_integration_ecosystem_hero and prev_vm != "integration_ecosystem_hero":
                inferred = "integration_ecosystem_hero"
            elif is_live_product_dashboard_hero and prev_vm != "live_product_dashboard_hero":
                inferred = "live_product_dashboard_hero"
            elif is_trust_compliance_proof_hero and prev_vm != "trust_compliance_proof_hero":
                inferred = "trust_compliance_proof_hero"
            elif is_soft_3d_product_stage_hero and prev_vm != "soft_3d_product_stage_hero":
                inferred = "soft_3d_product_stage_hero"
            elif is_query_plan_waterfall and prev_vm != "query_plan_waterfall": inferred = "query_plan_waterfall"
            elif is_cdc_log_stream and prev_vm != "cdc_log_stream": inferred = "cdc_log_stream"
            elif is_data_lineage_graph and prev_vm != "data_lineage_graph": inferred = "data_lineage_graph"
            elif is_retry_backoff_timeline and prev_vm != "retry_backoff_timeline": inferred = "retry_backoff_timeline"
            elif is_rag_vector_space and prev_vm != "rag_vector_space": inferred = "rag_vector_space"
            elif is_agent_tool_trace and prev_vm != "agent_tool_trace": inferred = "agent_tool_trace"
            elif is_partition_skew_visualizer and prev_vm != "partition_skew_visualizer": inferred = "partition_skew_visualizer"
            elif is_schema_evolution_diff and prev_vm != "schema_evolution_diff": inferred = "schema_evolution_diff"
            elif is_layered_3d_stack and prev_vm != "layered_3d_stack": inferred = "layered_3d_stack"
            elif is_audit_shield_card and prev_vm != "audit_shield_card": inferred = "audit_shield_card"
            elif is_orbiting_metric_ring and prev_vm != "orbiting_metric_ring": inferred = "orbiting_metric_ring"
            elif is_split_diff_terminal and prev_vm != "split_diff_terminal": inferred = "split_diff_terminal"
            elif is_video_scrubber_zoom and prev_vm != "video_scrubber_zoom": inferred = "video_scrubber_zoom"
            elif is_command_palette_overlay and prev_vm != "command_palette_overlay": inferred = "command_palette_overlay"
            elif is_3d_microservices_mesh and prev_vm != "3d_microservices_mesh":
                inferred = "3d_microservices_mesh"
            elif is_before_after and prev_vm != "before_after_slider":
                inferred = "before_after_slider"
            elif is_browser_hl and prev_vm != "browser_highlight":
                inferred = "browser_highlight"
            elif is_laptop_demo and prev_vm != "laptop_demo":
                inferred = "laptop_demo"
            elif is_page_scroll and prev_vm != "page_scroll":
                inferred = "page_scroll"
            elif is_marker and prev_vm != "marker_draw":
                inferred = "marker_draw"
            elif is_bento and prev_vm != "bento_grid":
                inferred = "bento_grid"
            elif is_tunnel and prev_vm != "tunnel_helix":
                inferred = "tunnel_helix"
            elif is_extrude and prev_vm != "extrude_stat":
                inferred = "extrude_stat"
            elif is_file_transfer and prev_vm != "file_transfer":
                inferred = "file_transfer"
            elif is_perf_compare and prev_vm != "metric_bars":
                inferred = "metric_bars"
                is_strict_lock = True
                lbl_a = (blocks[0] if blocks else "Star Schema")[:18]
                lbl_b = (blocks[1] if len(blocks) > 1 else "Normalized")[:18]
                vd["metrics"] = [
                    {"label": lbl_a, "value": 88 if "fast" in probe or "star" in probe else 42, "unit": "pts", "tone": "good" if "fast" in probe or "star" in probe else "warn"},
                    {"label": lbl_b, "value": 36 if "slow" in probe or "hit" in probe or "joins" in probe else 82, "unit": "pts", "tone": "warn" if "slow" in probe or "hit" in probe or "joins" in probe else "good"},
                ]
            elif is_tradeoff_vs and prev_vm != "side_by_side_vs":
                inferred = "side_by_side_vs"
            elif is_mobile_mockup and prev_vm != "mobile_app_mockup":
                inferred = "mobile_app_mockup"
            elif is_pr_diff and prev_vm != "pr_diff_card":
                inferred = "pr_diff_card"
            elif is_prompt_agent and prev_vm != "prompt_agent_card":
                inferred = "prompt_agent_card"
            elif is_iam_matrix and prev_vm != "iam_security_matrix":
                inferred = "iam_security_matrix"
            elif is_api_req and prev_vm != "api_request_card":
                inferred = "api_request_card"
            elif is_kpi_glass and prev_vm != "kpi_glass_card":
                inferred = "kpi_glass_card"
            elif is_mcq_quiz and prev_vm != "mcq_quiz_card":
                inferred = "mcq_quiz_card"
            elif is_chat_thread and prev_vm != "chat_thread":
                inferred = "chat_thread"
            elif is_notif_stack and prev_vm != "notification_stack":
                inferred = "notification_stack"
            elif is_roadmap_tl and prev_vm != "roadmap_timeline":
                inferred = "roadmap_timeline"
            elif is_flashcard and prev_vm != "flashcard_flip":
                inferred = "flashcard_flip"
            elif is_scoreboard and prev_vm != "scoreboard_leaderboard":
                inferred = "scoreboard_leaderboard"
            elif is_pie_donut and prev_vm != "pie_donut_chart":
                inferred = "pie_donut_chart"
            elif is_network_graph and prev_vm != "network_graph":
                inferred = "network_graph"
            elif is_isometric_3d and prev_vm != "isometric_3d_card":
                inferred = "isometric_3d_card"
            elif is_glowing_timeline and prev_vm != "glowing_timeline_chart":
                inferred = "glowing_timeline_chart"
            elif is_terminal_typing and prev_vm != "terminal_typing":
                inferred = "terminal_typing"
            elif is_git_branch_flow and prev_vm != "git_branch_flow":
                inferred = "git_branch_flow"
            elif is_data_pipeline_3d and prev_vm != "data_pipeline_3d":
                inferred = "data_pipeline_3d"
            elif is_heatmap_grid and prev_vm != "heatmap_grid":
                inferred = "heatmap_grid"
            elif is_database_schema_3d and prev_vm != "database_schema_3d":
                inferred = "database_schema_3d"
            elif is_security_lock_matrix and prev_vm != "security_lock_matrix":
                inferred = "security_lock_matrix"
            elif is_3d_pipeline_flow and prev_vm != "3d_pipeline_flow":
                inferred = "3d_pipeline_flow"
            elif is_3d_database_explorer and prev_vm != "3d_database_explorer":
                inferred = "3d_database_explorer"
            elif is_isometric_3d_architecture and prev_vm != "isometric_3d_architecture":
                inferred = "isometric_3d_architecture"
            elif is_holographic_terminal and prev_vm != "holographic_terminal":
                inferred = "holographic_terminal"
            elif is_3d_security_command_center and prev_vm != "3d_security_command_center":
                inferred = "3d_security_command_center"
            elif is_orbiting_3d_system and prev_vm != "orbiting_3d_system":
                inferred = "orbiting_3d_system"
            elif is_3d_git_universe and prev_vm != "3d_git_universe":
                inferred = "3d_git_universe"
            elif is_split_screen_3d_compare and prev_vm != "split_screen_3d_compare":
                inferred = "split_screen_3d_compare"

        if var_run >= 1 and not is_strict_lock and inferred not in _LOCKED_SEMANTIC_MODES:
            # Build ordered candidate pool tailored by topic signals + rotated by variation_run
            matched_cands: List[str] = []
            for flag, mode_name in (
                (is_mobile_mockup, "mobile_app_mockup"),
                (is_chat_thread, "chat_thread"),
                (is_pr_diff, "pr_diff_card"),
                (is_mcq_quiz, "mcq_quiz_card"),
                (is_prompt_agent, "prompt_agent_card"),
                (is_kpi_glass, "kpi_glass_card"),
                (is_notif_stack, "notification_stack"),
                (is_iam_matrix, "iam_security_matrix"),
                (is_api_req, "api_request_card"),
                (is_roadmap_tl, "roadmap_timeline"),
                (is_flashcard, "flashcard_flip"),
                (is_scoreboard, "scoreboard_leaderboard"),
                (is_before_after, "before_after_slider"),
                (is_browser_hl, "browser_highlight"),
                (is_laptop_demo, "laptop_demo"),
                (is_page_scroll, "page_scroll"),
                (is_marker, "marker_draw"),
                (is_bento, "bento_grid"),
                (is_tunnel, "tunnel_helix"),
                (is_extrude, "extrude_stat"),
                (is_file_transfer, "file_transfer"),
                (is_tradeoff_vs, "side_by_side_vs"),
                (bool(code_line), "code_snippet"),
                (is_pie_donut, "pie_donut_chart"),
                (is_3d_kubernetes_cluster, "3d_kubernetes_cluster"),
                (is_3d_api_request_journey, "3d_api_request_journey"),
                (is_3d_deployment_rolling, "3d_deployment_rolling"),
                (is_3d_failure_cascade, "3d_failure_cascade"),
                (is_3d_ai_agent_workflow, "3d_ai_agent_workflow"),
                (is_prompt_to_product_hero, "prompt_to_product_hero"),
                (is_integration_ecosystem_hero, "integration_ecosystem_hero"),
                (is_live_product_dashboard_hero, "live_product_dashboard_hero"),
                (is_trust_compliance_proof_hero, "trust_compliance_proof_hero"),
                (is_soft_3d_product_stage_hero, "soft_3d_product_stage_hero"),
                (is_query_plan_waterfall, "query_plan_waterfall"), (is_cdc_log_stream, "cdc_log_stream"),
                (is_data_lineage_graph, "data_lineage_graph"), (is_retry_backoff_timeline, "retry_backoff_timeline"),
                (is_rag_vector_space, "rag_vector_space"), (is_agent_tool_trace, "agent_tool_trace"),
                (is_partition_skew_visualizer, "partition_skew_visualizer"), (is_schema_evolution_diff, "schema_evolution_diff"),
                (is_layered_3d_stack, "layered_3d_stack"), (is_audit_shield_card, "audit_shield_card"),
                (is_orbiting_metric_ring, "orbiting_metric_ring"), (is_split_diff_terminal, "split_diff_terminal"),
                (is_video_scrubber_zoom, "video_scrubber_zoom"), (is_command_palette_overlay, "command_palette_overlay"),
                (is_3d_microservices_mesh, "3d_microservices_mesh"),
                (is_network_graph, "network_graph"),
                (is_isometric_3d, "isometric_3d_card"),
                (is_glowing_timeline, "glowing_timeline_chart"),
                (is_terminal_typing, "terminal_typing"),
                (is_git_branch_flow, "git_branch_flow"),
                (is_data_pipeline_3d, "data_pipeline_3d"),
                (is_heatmap_grid, "heatmap_grid"),
                (is_database_schema_3d, "database_schema_3d"),
                (is_security_lock_matrix, "security_lock_matrix"),
                (is_3d_pipeline_flow, "3d_pipeline_flow"),
                (is_3d_database_explorer, "3d_database_explorer"),
                (is_isometric_3d_architecture, "isometric_3d_architecture"),
                (is_holographic_terminal, "holographic_terminal"),
                (is_3d_security_command_center, "3d_security_command_center"),
                (is_orbiting_3d_system, "orbiting_3d_system"),
                (is_3d_git_universe, "3d_git_universe"),
                (is_split_screen_3d_compare, "split_screen_3d_compare"),
            ):
                if flag and mode_name not in matched_cands:
                    matched_cands.append(mode_name)
            if inferred and inferred not in matched_cands:
                matched_cands.insert(0, inferred)

            rot = (var_run * 3 + idx * 2) % len(_CREATIVE_CARD_POOL)
            rotated_creative = list(_CREATIVE_CARD_POOL[rot:] + _CREATIVE_CARD_POOL[:rot])
            if bool(code_line) and "code_snippet" not in rotated_creative:
                rotated_creative.insert(1, "code_snippet")
            combined_pool = matched_cands + [m for m in rotated_creative if m not in matched_cands]

            # On Run 1, prefer first semantic match if valid & unused; on Run 2+, rotate away from previous run's slot!
            should_rotate_away = (not inferred) or (prev_slot_vm and inferred == prev_slot_vm) or (inferred == prev_vm) or (var_run >= 2 and len(matched_cands) > 1)
            if should_rotate_away:
                picked = (
                    next((m for m in combined_pool if m != prev_vm and m != prev_slot_vm and m not in used_vms), None)
                    or next((m for m in combined_pool if m != prev_vm and m != prev_slot_vm), None)
                    or next((m for m in combined_pool if m != prev_vm), None)
                    or combined_pool[0]
                )
                inferred = picked

        if inferred:
            vd["visual_mode"] = inferred
            used_vms.add(inferred)
        prev_vm = inferred


# --- Topic domain planner ----------------------------------------------------
# The New flow must produce a genuinely different reel for every topic. A topic
# is classified into a domain which selects a palette, a kicker and a rotating
# set of visual archetypes; scene text is built from the topic's own terms.
_TOPIC_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "your", "how", "what", "why",
    "when", "which", "does", "work", "works", "mean", "means", "are", "you",
    "that", "this", "their", "them", "they", "have", "has", "was", "were",
    "difference", "between", "compare", "comparison", "versus", "vs", "via",
    "of", "to", "in", "on", "using", "guide", "tutorial", "basics", "about",
    "beginner", "beginners", "explained", "explain", "introduction", "intro",
    "overview", "complete", "full", "step", "step-by-step", "concept",
    "concepts", "101", "should", "use", "used", "best", "real", "interview",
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
    ("streaming", ("kafka", "stream", "streaming", "real-time", "realtime", "event", "pubsub", "pub/sub", "flink", "kinesis", "rabbitmq", "nats", "websocket", "sse", "ingest", "message queue", "dlq", "dead letter", "dead-letter", "offset", "consumer", "producer", "partition", "broker")),
    ("databases", ("sql", "postgres", "postgresql", "mysql", "sqlite", "oracle", "database", "index", "indexing", "query", "join", "mongodb", "redis", "cassandra", "snowflake", "bigquery", "redshift", "nosql", "elasticsearch", "clickhouse", "duckdb", "where", "having", "group by", "order by", "select", "window", "cte", "subquery", "aggregate", "acid", "mvcc", "wal", "btree", "b-tree", "transaction", "primary key", "foreign key", "rank", "dense_rank", "row_number")),
    ("data_engineering", ("etl", "elt", "data engineering", "warehouse", "airflow", "dbt", "lakehouse", "data pipeline", "spark", "databricks", "pipeline", "data lake", "medallion", "orchestration", "cdc", "debezium", "iceberg", "delta", "parquet", "scd", "backfill", "idempoten", "batch", "sla")),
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


def _archetype_rotation(notes: str, variety: bool) -> int:
    """Per-reel archetype rotation offset.

    Zero (the domain's natural order) unless the director notes asked for a
    varied/different style, in which case a notes-derived offset reshuffles which
    layout each scene uses — so two reels of the same topic look different while
    each reel stays internally deterministic. Only generic instruction words feed
    this; no topic is ever named.
    """
    if not variety:
        return 0
    return int(hashlib.sha256(str(notes or "").encode("utf-8")).hexdigest()[:6], 16)


SCENE_LAYOUT_ARCHETYPES = (
    "hero_alert_card", "split_vs_hook", "dag_flow_pipeline", "terminal_log_view",
    "step_timeline_card", "checklist_takeaway", "cta_summary_card", "pipeline",
    "timeline", "radar", "hub", "layers", "compare",
)


def route_scene_layout(
    index: int,
    total: int,
    role: str = "content",
    stage: str = "",
    narration: str = "",
    prefer_compare: bool = False,
    used_layouts: set[str] | None = None,
    prev_layout: str = "",
    variation_offset: int = 0,
) -> str:
    """Choose a visual layout strictly matching the scene's narrative job.

    Role-locked layouts (hook cards, summary/CTA cards, terminal logs) are
    never randomly assigned to unrelated middle scenes even on 14+ scene reels.
    """
    text = f"{stage} {narration}".lower()
    role_l = str(role or "").lower()
    used = used_layouts if used_layouts is not None else set()
    is_compare = prefer_compare or any(w in text for w in (" vs ", "versus", "compare", "comparison", "difference", "tradeoff"))
    is_cli_or_log = any(w in text for w in ("terminal", "bash", "cli", "command", "stack trace", "stderr", "debug log", "crash log", "exception"))
    is_metric = any(w in text for w in ("latency", "throughput", "error rate", "cloudwatch", "metric", "kpi", "sla", "benchmark", "monitoring", "alarm", "cost", "lifecycle", "glacier", "partition", "tuning", "performance"))
    is_flow = any(w in text for w in ("flow", "pipeline", "input", "output", "trigger", "lambda", "event", "ingest", "lineage", "replication", "sync", "failover", "stream"))
    is_security = any(w in text for w in ("governance", "security", "iam", "kms", "encryption", "policy", "compliance", "audit", "rbac"))
    is_schema = any(w in text for w in ("schema", "evolution", "column", "iceberg", "parquet", "acid", "snapshot", "time travel", "clean", "duplicat", "transform"))

    if index <= 0 or role_l == "hook":
        # Strictly pick hook-appropriate layouts (only split_vs_hook on real comparisons).
        return "split_vs_hook" if is_compare else "hero_alert_card"

    if index >= max(0, total - 1) or role_l in {"summary", "cta", "takeaway"}:
        # Summary/outro MUST always get a takeaway/CTA card — never layers/hub/error.
        return "cta_summary_card" if any(w in text for w in ("follow", "save", "subscribe", "start building", "cta")) else "checklist_takeaway"

    # Middle content scenes: exclude hook-only & summary-only archetypes from fallback!
    content_pool = ("pipeline", "dag_flow_pipeline", "layers", "timeline", "step_timeline_card", "radar", "hub", "compare")
    if is_cli_or_log:
        preferred = ("terminal_log_view", "radar", "step_timeline_card", "timeline")
        content_pool = ("terminal_log_view",) + content_pool
    elif is_security:
        preferred = ("layers", "hub", "step_timeline_card", "compare")
    elif is_metric:
        preferred = ("radar", "compare", "layers", "step_timeline_card")
    elif is_flow:
        preferred = ("dag_flow_pipeline", "pipeline", "hub", "timeline")
    elif is_schema:
        preferred = ("layers", "step_timeline_card", "timeline", "compare")
    elif is_compare:
        preferred = ("compare", "layers", "hub", "step_timeline_card")
    else:
        preferred = ("step_timeline_card", "timeline", "layers", "hub", "pipeline", "radar")

    v_off = abs(int(variation_offset or 0))
    if v_off and len(preferred) > 1:
        # Keep the top semantic match if it's strongly typed; otherwise lightly rotate
        if not (is_cli_or_log or is_security or is_metric or is_flow or is_schema):
            rot = v_off % len(preferred)
            preferred = preferred[rot:] + preferred[:rot]

    ordered = tuple(dict.fromkeys(list(preferred) + list(content_pool)))
    available = [layout for layout in ordered if layout not in used and layout != prev_layout]
    if available:
        return available[0]
    non_adjacent = [layout for layout in ordered if layout != prev_layout]
    return non_adjacent[index % len(non_adjacent)] if non_adjacent else ordered[0]


# Generic presentation variants applied per scene. Each only changes the frame,
# card and backdrop treatment (never a topic), so consecutive scenes never share
# one look and a "use a different style" note reshuffles the presentation as well
# as the archetype order. This is a layout vocabulary, not a per-topic branch.
STYLE_VARIANTS: tuple = ("rounded", "brackets", "underline", "panel")


def _style_rotation(topic: str, notes: str, variety: bool) -> int:
    """Stable topic-keyed presentation offset, further changed by variety notes."""
    key = f"style|{str(topic).strip().lower()}"
    if variety:
        key += f"|{str(notes).strip().lower()}"
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16)


_MEMORY_VARIATION_HISTORY: Dict[str, Dict[str, Any]] = {}


def _variation_history_path() -> Path:
    try:
        from core.config import OUTPUT_DIR
        return Path(OUTPUT_DIR) / "topic_variation_history.json"
    except Exception:
        return Path("output") / "topic_variation_history.json"


def _load_variation_state(topic_key: str) -> Dict[str, Any]:
    path = _variation_history_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get(topic_key), dict):
                return dict(data[topic_key])
    except Exception:
        pass
    return dict(_MEMORY_VARIATION_HISTORY.get(topic_key) or {})


def _save_variation_state(topic_key: str, run_num: int, modes: Sequence[str]) -> None:
    entry = {"run": int(run_num), "last_modes": [str(m or "") for m in modes]}
    _MEMORY_VARIATION_HISTORY[topic_key] = entry
    path = _variation_history_path()
    try:
        data: Dict[str, Any] = {}
        if path.exists():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        data[topic_key] = entry
        if len(data) > 200:
            for old_k in list(data.keys())[:-200]:
                data.pop(old_k, None)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def generate_new_timeline(
    topic: str,
    duration_mode: str = "auto",
    voice: str = "hi-IN-MadhurNeural",
    format_ratio: str = "9:16",
    reference_paths: Sequence[str] | None = None,
    notes: str = "",
    viral_context: Mapping[str, Any] | None = None,
    variation_run: Optional[int] = 0,
    speech_rate_pct: int = 0,
) -> Dict[str, Any]:
    """Create a New-only, topic-derived blueprint with no legacy router fallback.

    The number of stages is derived from topic complexity. Every scene uses the
    same topic-matched renderer with a unique supported layout and per-scene
    assets selected from ``assets/manifest.json``. If this function cannot form
    a valid blueprint it raises instead of changing engines.
    """
    text = " ".join(str(topic or "").split())
    if not text:
        raise ValueError("New NanoPro requires a non-empty topic")
    # Parse the creator's structural intent + visual tone once, then let it shape
    # the scene order, camera focus, archetype preference and palette below.
    intent = parse_intent(text, notes)
    intent_structure = intent["structure"]
    if reference_paths:
        scenes = fixed_etl_scenes(text, reference_paths)
        reference_label = str(_DOMAIN_PROFILES.get(_topic_domain(text), {}).get("label") or "topic flow")
        for scene in scenes:
            scene.setdefault("visual_data", {})["topic"] = text
        # Reference mode keeps its curated English narration; the beat generator
        # only localises it when a Hindi/Marathi voice is selected.
        _apply_dynamic_narration(scenes, text, reference_label, voice, notes, overwrite_english=False, structure=intent_structure)
        for scene in scenes:
            scene["beats"] = structured_scene_beats(scene)
        timeline = {
            "engine": "reference_locked_etl",
            "meta_director": {
                "engine_style": "reference_locked_etl",
                "pipeline": "Reference-Locked ETL Explainer",
                "topic": text,
                "voice": voice,
                "speech_rate_pct": int(speech_rate_pct or 0),
                "format_ratio": format_ratio,
                "duration_mode": duration_mode,
                "reference_paths": list(reference_paths),
                "intent": intent["primary"],
                "intent_tone": list(intent["tone"]["labels"]),
            },
            "topic": text,
            "format_ratio": format_ratio,
            "art_style": "cinematic_enterprise_3d_reference_locked",
            "reference_locked": True,
            "render_seed": int(hashlib.sha256((text + "|" + str(duration_mode)).encode("utf-8")).hexdigest()[:8], 16),
            "director_notes": notes,
            "scenes": scenes,
        }
        validate_new_timeline(timeline)
        return timeline

    terms = _topic_terms(text)
    domain = _topic_domain(text)
    domain_profile = _DOMAIN_PROFILES.get(domain, _DOMAIN_PROFILES["general"])
    domain_label = str(domain_profile.get("label") or "Topic Flow")
    domain_kicker = str(domain_profile.get("kicker") or "TOPIC · LIVE FLOW")
    domain_palette = list(domain_profile.get("palette") or _DOMAIN_PROFILES["general"]["palette"])
    # A visual-tone cue in the notes ("dark"/"neon", "clean"/"minimal", a colour
    # name) recolours the palette's background/surface/accent while keeping the
    # topic's own primary/secondary so identity still shows.
    domain_palette = tone_palette(domain_palette, intent["tone"])
    domain_stages = list(domain_profile.get("stages") or _DOMAIN_PROFILES["general"]["stages"])
    # Scene count scales with topic depth + director-notes detail and is bounded
    # by the pacing mode, so the reel stays inside 9:16 short-form limits.
    mode_lo, mode_hi = _SCENE_BOUNDS.get(str(duration_mode or "auto").lower(), _SCENE_BOUNDS["auto"])
    stage_count = _plan_scene_count(text, notes, duration_mode, terms)
    topic_key = hashlib.sha1(f"{text.lower()}|{str(duration_mode or 'auto').lower()}".encode("utf-8")).hexdigest()[:16]
    prev_state = _load_variation_state(topic_key)
    prev_modes: List[str] = list(prev_state.get("last_modes") or [])
    if variation_run is None and isinstance(viral_context, Mapping) and viral_context.get("variation_run") is not None:
        variation_run = int(viral_context["variation_run"])
    if variation_run is None:
        eff_variation_run = int(prev_state.get("run") or 0) + 1
    else:
        eff_variation_run = max(0, int(variation_run))

    # Ask the AI Director for the real content first; when it answers, honour its
    # pacing structure while strictly respecting the chosen duration mode bounds.
    plan = _llm_plan_scenes(
        text, stage_count, duration_mode, voice, notes, intent,
        viral_context=viral_context,
        variation_run=eff_variation_run,
        avoid_modes=prev_modes,
    )
    if plan:
        if str(duration_mode or "auto").lower() == "ai":
            # In AI mode the provider owns the scene-count decision; retain its
            # ordered plan instead of sampling it into a creator preset window.
            stage_count = max(_AI_SCENE_MIN, min(_AI_SCENE_MAX, len(plan)))
            plan = plan[:stage_count]
        elif len(plan) > mode_hi:
            mid_need = max(0, mode_hi - 2)
            mid_pool = plan[1:-1]
            if mid_need > 0 and len(mid_pool) > mid_need:
                step = (len(mid_pool) - 1) / max(1, mid_need - 1) if mid_need > 1 else 0.0
                sampled = [mid_pool[int(round(i * step))] for i in range(mid_need)]
            else:
                sampled = mid_pool[:mid_need]
            plan = [plan[0]] + sampled + ([plan[-1]] if mode_hi >= 2 else [])
        stage_count = max(min(6, mode_lo), min(mode_hi, len(plan)))
    risk = _topic_risk(text, terms)
    # Per-scene narrative role depends only on position/count. Narration is written
    # afterwards by the beat-aware generator (or the AI Director's own script).
    roles = ["hook" if idx == 0 else ("summary" if idx == stage_count - 1 else "content") for idx in range(stage_count)]
    scenes: List[Dict[str, Any]] = []
    used_layouts: set[str] = set()
    stage_offset = eff_variation_run % max(1, len(domain_stages)) if eff_variation_run > 0 else 0
    for idx in range(stage_count):
        stage = domain_stages[(idx + stage_offset) % len(domain_stages)]
        lead = terms[idx % len(terms)]
        secondary = terms[(idx + 1) % len(terms)] if len(terms) > 1 else stage
        labels = list(dict.fromkeys(str(value).strip() for value in (stage, lead, secondary) if str(value).strip()))[:4] or [stage]
        title = labels[0][:42]
        scene_risk = risk if (risk and idx == min(2, stage_count - 1)) else ""
        # The intent's camera-focus pattern (split view for comparisons, a
        # top-to-bottom descent for steps, centre for quiz/pitfall) drives the
        # pan when present; otherwise fall back to a neutral rotation.
        focus = intent_focus(intent["focus"], idx, stage_count) or {"x": round(0.30 + ((idx + eff_variation_run) % 3) * 0.20, 3), "y": round(0.22 + (idx % 4) * 0.18, 3)}
        # Select the next supported layout that has not appeared earlier in this
        # reel; each scene JSON keeps its own composition identifier.
        archetype = route_scene_layout(
            idx,
            stage_count,
            role=roles[idx],
            stage=stage,
            narration=(plan[idx].get("narration") if plan and idx < len(plan) and isinstance(plan[idx], Mapping) else ""),
            prefer_compare=any("compar" in str(value).lower() for value in (intent_structure or [])),
            used_layouts=used_layouts,
            prev_layout=str((scenes[-1].get("visual_data") or {}).get("archetype") or "") if scenes else "",
            variation_offset=eff_variation_run,
        )
        used_layouts.add(archetype)
        scenes.append({
            "scene_id": idx + 1,
            "role": roles[idx],
            "visual_type": "topic_block",
            "routed_engine": "Auto (Topic-Matched)",
            "scene_tone": "auto_2026_director",
            "narration": "",
            "narration_hinglish": "",
            "duration": 2.0,
            "audio_duration_sec": 0.0,
            "focus_coordinates": focus,
            "zoom_direction": "in" if idx % 2 == 0 else "out",
            "zoom_start": 1.0 if idx % 2 == 0 else 1.08,
            "zoom_end": 1.08 if idx % 2 == 0 else 1.0,
            "visual_data": {
                "layout": archetype,
                "domain": domain,
                "domain_label": domain_label,
                "kicker": domain_kicker,
                "palette": domain_palette,
                "archetype": archetype,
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
            "ai_content_status": get_ai_director_status(),
            "topic": text,
            "domain": domain,
            "voice": voice,
            "speech_rate_pct": int(speech_rate_pct or 0),
            "format_ratio": format_ratio,
            "duration_mode": duration_mode,
            "intent": intent["primary"],
            "intent_tone": list(intent["tone"]["labels"]),
            "variation_run": eff_variation_run,
            "repository_source": (normalize_github_repos((viral_context or {}).get("repository_sources") or (viral_context or {}).get("repository_source")) or [""])[0],
            "repository_sources": normalize_github_repos((viral_context or {}).get("repository_sources") or (viral_context or {}).get("repository_source")),
        },
        "topic": text,
        "domain": domain,
        "format_ratio": format_ratio,
        "art_style": f"topic_{domain}",
        "director_notes": notes,
        "scenes": scenes,
    }
    if plan:
        _apply_plan_to_scenes(scenes, plan, viral_context=viral_context)
    else:
        _apply_dynamic_narration(
            scenes, text, domain_label, voice, notes, structure=intent_structure,
            lang_override=str((intent.get("tone") or {}).get("language_override") or ""),
        )
    # HTML 2.5D: apply HTML cards to ALL scenes when html25d_mode is active
    # This runs after both plan and fallback paths so it always works
    _html25d_mode_active = str((viral_context or {}).get("html25d_mode") or "").strip()
    if _html25d_mode_active:
        for _h25d_i, _h25d_sc in enumerate(scenes):
            _h25d_vd = _h25d_sc.setdefault("visual_data", {})
            # Only generate if not already done by _apply_plan_to_scenes
            if not str(_h25d_vd.get("html") or "").strip():
                _h25d_title  = str(_h25d_vd.get("title") or _h25d_sc.get("title") or "").strip()
                _h25d_narr   = str(_h25d_sc.get("narration") or "").strip()
                _h25d_role   = str(_h25d_sc.get("role") or "content").upper()
                _h25d_blocks = [
                    str((b.get("label") if isinstance(b, dict) else b) or "").strip()
                    for b in (_h25d_vd.get("blocks") or [])
                    if str((b.get("label") if isinstance(b, dict) else b) or "").strip()
                ][:3]
                _h25d_domain = str(_h25d_vd.get("domain") or "").lower()
                _h25d_accent = (
                    "#38bdf8" if any(k in _h25d_domain for k in ("data", "sql", "warehouse", "etl"))
                    else "#a855f7" if any(k in _h25d_domain for k in ("ai", "ml", "llm", "rag", "vector"))
                    else "#34d399" if any(k in _h25d_domain for k in ("security", "auth", "govern"))
                    else "#60a5fa"
                )
                _h25d_bullets   = _h25d_blocks or [w for w in _h25d_narr.split() if len(w) > 4][:3]
                _h25d_narr_sh   = (_h25d_narr[:60] + "...") if len(_h25d_narr) > 60 else _h25d_narr
                _h25d_html, _h25d_css, _h25d_svg = _build_html25d_card(
                    _h25d_title, _h25d_role, _h25d_bullets, _h25d_accent, _h25d_narr_sh,
                    layout=_html25d_layout(
                        str(_h25d_vd.get("scene_intent") or ""),
                        str(_h25d_vd.get("visual_grammar") or ""),
                        _h25d_i,
                    ),
                )
                _h25d_vd["html"]  = _h25d_html
                _h25d_vd["css"]   = _h25d_css
                _h25d_vd["svg"]   = _h25d_svg
                _h25d_vd["visual_mode"] = "html25d"
                _h25d_lottie = _h25d_vd.get("lottie") if isinstance(_h25d_vd.get("lottie"), Mapping) else None
                _h25d_lottie = _h25d_lottie or _build_html25d_lottie(
                    _h25d_title, _h25d_role, _h25d_accent, _h25d_bullets
                )
                _h25d_vd["lottie"] = _h25d_lottie
                _sync_html_card_data(_h25d_sc, _h25d_vd, lottie_data=_h25d_lottie)
    _resolve_meaning_visuals(scenes, variation_run=eff_variation_run, avoid_modes=prev_modes)
    # The semantic resolver may infer Legacy modes from narration keywords.
    # The dedicated HTML25D action is authoritative: retain the mode on every
    # scene after all semantic post-processing, with complete code payloads.
    if _html25d_mode_active:
        for _h25d_i, _h25d_sc in enumerate(scenes):
            _h25d_vd = _h25d_sc.setdefault("visual_data", {})
            _h25d_vd["visual_mode"] = "html25d"
            _h25d_vd["renderer_mode"] = "html25d"
            _h25d_html = str(_h25d_vd.get("html") or "").strip()
            _h25d_css = str(_h25d_vd.get("css") or "").strip()
            _h25d_svg = str(_h25d_vd.get("svg") or "").strip()
            if not (_h25d_html and _h25d_css and _h25d_svg):
                _h25d_title = str(_h25d_vd.get("title") or _h25d_sc.get("title") or "").strip()
                _h25d_narr = str(_h25d_sc.get("narration") or "").strip()
                _h25d_role = str(_h25d_sc.get("role") or "content").upper()
                _h25d_blocks = [
                    str((b.get("label") if isinstance(b, Mapping) else b) or "").strip()
                    for b in (_h25d_vd.get("blocks") or [])
                    if str((b.get("label") if isinstance(b, Mapping) else b) or "").strip()
                ][:3]
                _h25d_accent = str(_h25d_vd.get("accent") or "#60a5fa")
                _h25d_gen_html, _h25d_gen_css, _h25d_gen_svg = _build_html25d_card(
                    _h25d_title, _h25d_role, _h25d_blocks or _h25d_narr.split()[:3],
                    _h25d_accent, _h25d_narr[:60],
                    layout=_html25d_layout(
                        str(_h25d_vd.get("scene_intent") or ""),
                        str(_h25d_vd.get("visual_grammar") or ""),
                        _h25d_i,
                    ),
                )
                _h25d_vd["html"] = _h25d_html or _h25d_gen_html
                _h25d_vd["css"] = _h25d_css or _h25d_gen_css
                _h25d_vd["svg"] = _h25d_svg or _h25d_gen_svg
            _h25d_lottie = _h25d_vd.get("lottie") if isinstance(_h25d_vd.get("lottie"), Mapping) else None
            _h25d_blocks = [
                str((b.get("label") if isinstance(b, Mapping) else b) or "").strip()
                for b in (_h25d_vd.get("blocks") or [])
                if str((b.get("label") if isinstance(b, Mapping) else b) or "").strip()
            ][:3]
            _h25d_lottie = _h25d_lottie or _build_html25d_lottie(
                str(_h25d_vd.get("title") or _h25d_sc.get("title") or ""),
                str(_h25d_sc.get("role") or "content").upper(),
                str(_h25d_vd.get("accent") or "#60a5fa"),
                _h25d_blocks,
            )
            _h25d_vd["lottie"] = _h25d_lottie
            _sync_html_card_data(_h25d_sc, _h25d_vd, lottie_data=_h25d_lottie)
        # Ensure every HTML 2.5D scene carries runnable engine code (never silently
        # dropped). Trigger live AI enrichment when a real provider ran OR when
        # the caller explicitly requests html25d_engine_mode.
        try:
            from core.html25d_engines import enrich_timeline_engines, ALL_ENGINE_KEYS as _ALL_EK
            _st_code = get_ai_director_status()
            _real_provider_ok = _st_code.startswith(
                ("gemini:", "groq:", "claude:", "openrouter:", "mistral:")
            ) and "test-model" not in _st_code
            # Forcefully populate ALL 45 Advance JS/WebGL/Shader/Chart/Graph/Physics engines
            # (AI writes each scene's recommended trio; verified topic-matched adapters fill the rest)
            # + grid-free Blender 5.3 studio script on every scene, with zero legacy template overrides.
            _explicit_engine_mode = str((viral_context or {}).get("html25d_engine_mode") or "all").strip().lower()
            _llm_fn = _llm_complete_raw_json if _real_provider_ok else None
            enrich_timeline_engines(scenes, text, llm_complete_fn=_llm_fn, mode=_explicit_engine_mode)
            from core.blender_engine import detect_blender as _detect_blender, generate_local_blender_script as _gen_bpy
            from core.html25d_engines import apply_auto_mix_routing as _auto_mix
            _vc = viral_context or {}
            _bl_avail = bool(_detect_blender().get("available"))
            _want_bl_mp4 = bool(_vc.get("use_blender_3d", False)) and _bl_avail
            for _bi, _bsc in enumerate(scenes):
                _bvd = _bsc.setdefault("visual_data", {})
                _bhcd = _bsc.setdefault("html_card_data", {})
                # Guarantee Core Web (HTML / CSS / SVG / Lottie) are populated for every scene
                _st_t = str(_bvd.get("title") or _bsc.get("title") or f"Scene {_bi + 1}").strip()
                if not str(_bhcd.get("html") or _bvd.get("html") or "").strip():
                    _safe_h = f'<div class="scene"><h1 class="title">{_st_t}</h1></div>'
                    _bvd["html"] = _safe_h
                    _bhcd["html"] = _safe_h
                if not str(_bhcd.get("css") or _bvd.get("css") or "").strip():
                    _safe_c = ".scene{display:flex;flex-direction:column;align-items:center;padding:120px 64px;text-align:center;}.title{font-weight:900;letter-spacing:-0.02em;color:#f8fafc;}"
                    _bvd["css"] = _safe_c
                    _bhcd["css"] = _safe_c
                if not str(_bhcd.get("svg") or _bvd.get("svg") or "").strip():
                    _safe_s = '<svg viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg"><defs><radialGradient id="g" cx="50%" cy="35%" r="55%"><stop offset="0%" stop-color="#38bdf8" stop-opacity="0.22"/><stop offset="100%" stop-color="#050914" stop-opacity="0"/></radialGradient></defs><rect width="1080" height="1920" fill="url(#g)"/></svg>'
                    _bvd["svg"] = _safe_s
                    _bhcd["svg"] = _safe_s
                if not (_bhcd.get("lottie") or _bvd.get("lottie")):
                    _safe_l = {"v": "5.7.4", "fr": 30, "ip": 0, "op": 90, "w": 540, "h": 960, "nm": f"Scene {_bi + 1}", "ddd": 0, "assets": [], "layers": []}
                    _bvd["lottie"] = _safe_l
                    _bhcd["lottie"] = _safe_l
                _existing_bpy = str(_bhcd.get("blender_py") or _bvd.get("blender_py") or "").strip()
                if not _existing_bpy:
                    _bpy_src = _gen_bpy(_bsc, text, _bi)
                    _bvd["blender_py"] = _bpy_src
                    _bhcd["blender_py"] = _bpy_src
                    _bvd["engine_source_blender_py"] = "studio_5layout"
                    _bhcd["engine_source_blender_py"] = "studio_5layout"
                _bsc["studio_renderer_mode"] = "advance_50"
                _bvd["studio_renderer_mode"] = "advance_50"
            _auto_mix(scenes, text, blender_available=_want_bl_mp4, max_blender_scenes=3)
        except Exception:
            pass
    # Additive public repository art. With a selected repository, all scenes
    # keep their Director-chosen visual modes and receive a matching asset layer.
    repository_sources = normalize_github_repos((viral_context or {}).get("repository_sources") or (viral_context or {}).get("repository_source"))
    repository_source = repository_sources[0] if repository_sources else ""
    if bool((viral_context or {}).get("public_hero_cards", False)) and scenes:
        # Repository art is optional and supplementary; the native scene
        # compositions remain in control of diagrams, code, charts and motion.
        used_public_icon_paths: set = set()
        used_repository_asset_keys: set = set()
        for scene_index, scene in enumerate(scenes):
            hero_data = scene.setdefault("visual_data", {})
            # Repository files supplement the generated scene; they must not
            # replace the Director's topic-specific diagram, code, chart or
            # animation layout with one repeated icon-card mode.
            if repository_source:
                hero_data["repository_visual_layer"] = True
            hero_data["public_hero_label"] = "REPOSITORY HERO CARD"
            hero_data["public_hero_source"] = "https://github.com/themesberg/flowbite-illustrations | https://github.com/antvis/Infographic | https://github.com/tabler/tabler-icons"
            semantic_query = build_scene_asset_query(scene, text)
            icon_query = " ".join(
                str(value or "") for value in (
                    scene.get("title"), hero_data.get("title"),
                    scene.get("subtitle"), hero_data.get("subtitle"),
                    scene.get("semantic_visual_brief"), hero_data.get("semantic_visual_brief"),
                )
            ).strip() or semantic_query
            # Without a configured GitHub repository, don't turn on the generic
            # public-hero fallback. It repeats stock artwork across scenes and
            # hides the topic-specific native composition.
            if not repository_source:
                hero_data["repository_visual_layer"] = False
                hero_data["repository_asset_status"] = "native_fallback"
                hero_data["public_hero_asset"] = ""
                hero_data["public_hero_asset_path"] = ""
                hero_data["public_hero_source"] = ""
                hero_data["public_hero_label"] = ""
                hero_data["public_brand_icon_svg"] = ""
                hero_data["public_brand_icon_id"] = ""
                hero_data["public_brand_icon_label"] = ""
                continue
            icon_item = choose_public_icon(icon_query, scene_index, exclude_paths=used_public_icon_paths)
            icon_path = str(icon_item.get("path") or "")
            if icon_path:
                used_public_icon_paths.add(icon_path)
            hero_data["public_brand_icon_svg"] = icon_path
            hero_data["public_brand_icon_id"] = str(icon_item.get("id") or "server")
            hero_data["public_brand_icon_label"] = str(icon_item.get("label") or "Server")
            hero_data["public_hero_render_format"] = "png"
            if repository_source:
                hero_data["repository_asset_query"] = semantic_query[:700]
                repo_pick = choose_repository_asset(
                    repository_sources,
                    semantic_query,
                    scene_index=scene_index,
                    hero_only=False,
                    prefer_3d=True,
                    prefer_png=False,
                    exclude_asset_keys=used_repository_asset_keys,
                    max_assets=3,
                )
                picked = repo_pick.get("asset") if isinstance(repo_pick.get("asset"), Mapping) else None
                picked_assets = [asset for asset in (repo_pick.get("assets") or []) if isinstance(asset, Mapping)]
                if not picked_assets and picked:
                    picked_assets = [picked]
                if picked:
                    if icon_path:
                        used_public_icon_paths.add(icon_path)
                    for asset in picked_assets:
                        asset_key = str(asset.get("asset_key") or repository_asset_key(str(asset.get("repository_url") or ""), str(asset.get("path") or "")))
                        used_repository_asset_keys.add(asset_key)
                    hero_data["repository_visual_layer"] = True
                    hero_data["repository_asset_status"] = "matched"
                    hero_data["repository_asset_match_score"] = int(repo_pick.get("relevance_score") or 0)
                    hero_data["repository_source"] = str(picked.get("repository_url") or repository_source)
                    hero_data["public_hero_asset"] = str(picked.get("local_path") or "")
                    hero_data["public_hero_asset_path"] = str(picked.get("path") or "")
                    hero_data["repository_asset_key"] = str(picked.get("asset_key") or repository_asset_key(str(picked.get("repository_url") or ""), str(picked.get("path") or "")))
                    hero_data["repository_asset_kind"] = str(picked.get("asset_kind") or picked.get("kind") or "hero")
                    hero_data["repository_visual_assets"] = [dict(asset) for asset in picked_assets[:3]]
                    hero_data["public_hero_source"] = str(picked.get("repository_url") or repository_source)
                else:
                    hero_data["repository_visual_layer"] = False
                    hero_data["repository_visual_assets"] = []
                    hero_data["repository_asset_status"] = "native_fallback"
                    hero_data["repository_asset_match_score"] = int(repo_pick.get("relevance_score") or 0)
                    hero_data["repository_asset_error"] = str(repo_pick.get("error") or "No confidently topic-matched repository artwork was found.")
                    hero_data["repository_source"] = ""
                    hero_data["public_hero_source"] = ""
                    hero_data["public_brand_icon_svg"] = ""
                    hero_data["public_brand_icon_id"] = ""
                    hero_data["public_brand_icon_label"] = ""
                hero_data["repository_sources"] = repository_sources
                hero_data["repository_assets_found"] = int(repo_pick.get("assets_found") or 0)
                hero_data["repository_3d_assets_available"] = str(hero_data.get("repository_asset_kind") or "").lower() == "3d"
    for scene in scenes:
        scene["beats"] = structured_scene_beats(scene)
    seed_repo = "|".join(normalize_github_repos((viral_context or {}).get("repository_sources") or (viral_context or {}).get("repository_source")))
    seed_tag = f"{text}|{duration_mode}|{seed_repo}|v{eff_variation_run}" if eff_variation_run > 0 else f"{text}|{duration_mode}|{seed_repo}"
    timeline["render_seed"] = int(hashlib.sha256(seed_tag.encode("utf-8")).hexdigest()[:8], 16)
    for scene in scenes:
        scene.setdefault("visual_data", {})["native_nanopro_visual"] = True
        scene["visual_data"]["reel_seed"] = int(timeline["render_seed"])
    clay_status: Dict[str, Any] = {}
    if bool((viral_context or {}).get("auto_generate_3d", False)):
        try:
            clay_status = ensure_topic_clay_sprite(
                text,
                domain=domain,
                style_family=_detect_style_3d_family(notes, domain),
                auto_generate=True,
                sync_full_manifest=(sys.platform == "win32"),
                upload_r2=True,
            )
        except Exception:
            clay_status = {}
    selection = _inject_assets(scenes, text, domain, notes, tone=intent["tone"], variation_run=eff_variation_run)
    if eff_variation_run > 0:
        _chosen_modes = [str((sc.get("visual_data") or {}).get("visual_mode") or (sc.get("visual_data") or {}).get("layout") or "") for sc in scenes]
        _save_variation_state(topic_key, eff_variation_run, _chosen_modes)
    timeline["assets"] = {
        "palette": selection["palette_entry"],
        "background": selection["background"],
        "font": selection["font"],
        "summary": asset_summary(selection),
        "clay_3d_status": clay_status.get("status") or "existing",
    }
    # Pacing: give every scene a length derived from its own spoken line and
    # narrative beat, then lay the scenes out end-to-end so the blueprint
    # storyboard shows real start/end times (refined against measured TTS later).
    _allocate_scene_durations(scenes, duration_mode, intent_structure, speech_rate_pct=speech_rate_pct)
    mode_min = _MODE_MIN_SCENE_SEC.get(str(duration_mode or "auto").lower(), _MIN_SCENE_SEC)
    cursor = 0.0
    for scene in scenes:
        scene["beats"] = structured_scene_beats(scene)
        dur = max(mode_min, _num(scene.get("duration"), mode_min))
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
            if scene.get("visual_type") not in ("topic_block", "web_scene"):
                raise ValueError("New NanoPro scene contains a non-isolated visual type")
        beats = scene.get("beats")
        if beats is not None and (not isinstance(beats, list) or len(beats) > 5):
            raise ValueError("Scene beats must be a list of at most five structured beats")
        flow = (scene.get("visual_data") or {}).get("data_flow") if isinstance(scene.get("visual_data"), Mapping) else None
        if flow is not None and (not isinstance(flow, Mapping) or len(flow.get("nodes") or []) > 6 or len(flow.get("edges") or []) > 10):
            raise ValueError("Scene data-flow graph exceeds safe node/edge bounds")
