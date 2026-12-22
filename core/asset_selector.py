"""Deterministic, manifest-driven asset selection for the New NanoPro flow.

Every reel is planned from the topic alone: the selector reads the bounded
``assets/manifest_selector.json`` index derived from canonical
``assets/manifest.json`` and chooses a palette,
background, node icons, motion overlay, caption component, font and SFX cues for
that topic.  Selection is *deterministic* (the same topic always yields the same
reel) and *topic-sensitive* (a different topic yields a different selection), and
nothing about any topic is hardcoded.

The manifest ``selection_policy`` is honoured: candidates are first filtered by
``role`` + ``colour`` + ``layer`` and then ranked by *meaning*. Ranking uses the
vector-space search in :mod:`core.asset_embed` (embed the topic, keep the
nearest asset neighbours) when a query is available, and falls back to exact
``semantic_tags`` token hits otherwise. A per-topic seed breaks the final tie so
results vary by topic while staying reproducible.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from core import asset_embed

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
# The full manifest remains the canonical catalog, but the deployed runtime
# uses this prebuilt bounded index so Cloud never parses 254k records at once.
MANIFEST_PATH = ASSETS_DIR / "manifest_selector.json"
DATA_ENGINEER_MANIFEST_PATH = ASSETS_DIR / "data-engineer-assets" / "manifest.json"

# Asset ids/paths containing these substrings are skipped so the resulting
# blueprint can never trip the New-flow legacy-marker validation. Mirrors
# ``new_nanopro_flow.LEGACY_MARKERS`` (kept local to avoid a circular import).
_BLOCKED_MARKERS = (
    "classic nanopro", "1,221", "1221", "specialist mode", "specialist_modes",
    "studio v", "studio_v", "lofi_cyber", "hologram", "v41_", "v40_",
    "option 1", "option1", "all_in_one_tech_canvas",
)

# Per-domain colour family, background shape, motion family, palette mood and
# SFX cue. These are *style hints*, not topics — they map a classified domain to
# which slice of the indexed assets best fits it.
_DOMAIN_COLORS: Dict[str, List[str]] = {
    "streaming": ["cyan", "sky", "teal", "azure", "blue"],
    "databases": ["amber", "gold", "orange", "bronze", "yellow"],
    "data_engineering": ["emerald", "green", "lime", "teal", "cyan"],
    "ai_ml": ["purple", "violet", "fuchsia", "pink", "indigo"],
    "security": ["emerald", "teal", "red", "crimson", "slate"],
    "cloud_devops": ["indigo", "blue", "violet", "sky", "purple"],
    "web_api": ["sky", "azure", "blue", "teal", "indigo"],
    "python": ["blue", "yellow", "sky", "gold", "azure"],
    "general": ["cyan", "violet", "sky", "purple", "emerald"],
}
_DOMAIN_BG_SHAPES: Dict[str, List[str]] = {
    "streaming": ["waves", "particle", "radial", "dot", "gradient"],
    "databases": ["blueprint", "isometric", "hex", "dark", "triangle"],
    "data_engineering": ["circuit", "topo", "hex", "isometric", "blueprint"],
    "ai_ml": ["particle", "radial", "gradient", "dot", "noise"],
    "security": ["hex", "dark", "circuit", "topo", "blueprint"],
    "cloud_devops": ["isometric", "hex", "gradient", "linear", "triangle"],
    "web_api": ["dark", "linear", "dot", "gradient", "blueprint"],
    "python": ["dark", "dot", "blueprint", "linear", "topo"],
    "general": ["dark", "gradient", "particle", "hex", "circuit"],
}
_DOMAIN_PALETTES: Dict[str, List[str]] = {
    "streaming": ["cyberpunk", "neon", "carbon", "ice", "lux"],
    "databases": ["lux", "sunset", "magma", "sand", "corporate"],
    "data_engineering": ["eco", "mint", "steel", "carbon", "corporate"],
    "ai_ml": ["cyberpunk", "neon", "lux", "plum", "mono"],
    "security": ["carbon", "steel", "mono", "eco", "noir"],
    "cloud_devops": ["neon", "carbon", "ice", "mono", "lux"],
    "web_api": ["ice", "neon", "corporate", "minimal", "carbon"],
    "python": ["corporate", "minimal", "ice", "glass", "mono"],
    "general": ["minimal", "carbon", "neon", "dusk", "glass"],
}
_ARCHETYPE_MOTION: Dict[str, List[str]] = {
    "pipeline": ["beams", "stream", "chevrons", "particles", "circuit"],
    "timeline": ["equalizer", "stream", "beams", "waves"],
    "radar": ["orbit", "particles", "mesh", "beams"],
    "hub": ["orbit", "mesh", "particles", "chevrons"],
    "layers": ["isogrid", "hexgrid", "mesh", "chevrons"],
    "compare": ["bokeh", "starlines", "gradwave", "confetti"],
    "hero_alert_card": ["beams", "pulseborder", "particles"],
    "split_vs_hook": ["bokeh", "gradwave", "starlines"],
    "dag_flow_pipeline": ["stream", "circuit", "beams"],
    "terminal_log_view": ["scanline", "equalizer", "circuit"],
    "step_timeline_card": ["equalizer", "stream", "waves"],
    "checklist_takeaway": ["gradwave", "particles", "waves"],
    "cta_summary_card": ["confetti", "particles", "beams"],
}

# Additional full-tree visual families are selected by the actual scene layout,
# then composited as a restrained underlay behind the foreground card.
_LAYOUT_SCENE_VISUAL: Dict[str, str] = {
    "pipeline": "flow_nodes_edges", "dag_flow_pipeline": "flow_nodes_edges",
    "timeline": "timelines", "step_timeline_card": "timelines",
    "compare": "comparison_matrices", "split_vs_hook": "comparison_matrices",
    "terminal_log_view": "screen_recordings",
    "hero_alert_card": "infographics",
    "checklist_takeaway": "takeaway_summaries", "cta_summary_card": "takeaway_summaries",
    "radar": "heatmaps", "hub": "mindmaps", "layers": "roadmaps",
}
_SCENE_VISUAL_CATEGORIES = frozenset(_LAYOUT_SCENE_VISUAL.values())

# Shape vocabularies used ONLY to *detect* an asset's visual pattern so adjacent
# scenes can be kept different — never tied to a topic. The tags below are the
# real shape tokens present in the manifest's ``backgrounds`` / ``3d_motion``.
_BG_SHAPE_TAGS = (
    "waves", "band", "particle", "radial", "dot", "gradient", "blueprint",
    "isometric", "hex", "grid", "mesh", "dark", "triangle", "circuit", "topo",
    "linear", "noise", "rings", "stripes", "bars",
)
_MOTION_SHAPE_TAGS = (
    "stream", "beams", "chevrons", "particles", "circuit", "radar", "scanline",
    "equalizer", "waves", "orbit", "rings", "pulseborder", "mesh", "isogrid",
    "hexgrid", "bokeh", "starlines", "gradwave", "confetti",
)
# The animated primitives the renderer can actually draw. A manifest motion asset
# names a *pattern* (stream/radar/rings...); each pattern maps onto the nearest
# primitive. This is a style vocabulary only — it never references a topic, and
# the primitive is re-derived per scene from the manifest-selected asset so the
# reel never falls back to a single default effect across scenes.
MOTION_PRIMITIVES: tuple = ("flow", "sweep", "orbit", "ripple", "grid", "bars", "particles")
_MOTION_FAMILY_PRIMITIVE: Dict[str, str] = {
    "stream": "flow", "beams": "flow", "chevrons": "flow", "gradwave": "flow",
    "scanline": "sweep", "radar": "sweep",
    "orbit": "orbit",
    "rings": "ripple", "waves": "ripple", "pulseborder": "ripple",
    "mesh": "grid", "isogrid": "grid", "hexgrid": "grid", "circuit": "grid",
    "equalizer": "bars",
    "particles": "particles", "bokeh": "particles", "confetti": "particles", "starlines": "particles",
}
# Narrative beat -> preferred backdrop shape / extra motion families. A beat is
# derived purely from a scene's position and role, so the same mapping narrates
# every topic: hook, concept breakdown, comparison/flow, edge case/gotcha,
# summary/takeaway. This is what makes an opening hook never resemble the outro.
_ASSET_BEATS = ("concept", "comparison", "flow", "edge")
_BEAT_BG_SHAPES: Dict[str, List[str]] = {
    "hook": ["radial", "particle", "band", "rings"],
    "concept": ["blueprint", "isometric", "hex", "grid", "mesh"],
    "comparison": ["triangle", "linear", "stripes", "blueprint", "band"],
    "flow": ["circuit", "topo", "waves", "linear", "mesh"],
    "edge": ["noise", "dark", "rings", "stripes", "hex"],
    "summary": ["gradient", "dot", "bars", "waves"],
}
_BEAT_MOTION: Dict[str, List[str]] = {
    "hook": ["beams", "particles", "gradwave", "chevrons", "orbit"],
    "concept": ["isogrid", "hexgrid", "mesh", "chevrons"],
    "comparison": ["starlines", "gradwave", "bokeh", "chevrons"],
    "flow": ["stream", "circuit", "equalizer", "beams"],
    "edge": ["equalizer", "bokeh", "confetti", "starlines"],
    "summary": ["gradwave", "particles", "beams", "bokeh", "orbit"],
}
_ROLE_CAPTION: Dict[str, List[str]] = {
    "hook": ["highlight", "number", "pro", "caption", "tip"],
    "content": ["caption", "lower", "checklist", "kpi", "step", "progress", "quote"],
    "summary": ["save", "subscribe", "rating", "pro", "follow"],
    "trap": ["warning", "error", "trap"],
}
# Structural/style tags are not topic evidence. Without this separation, a
# subject-specific badge (for example Redis or Power BI) can win merely because
# it shares the requested colour and role with a generic step badge.
_GENERIC_UI_TAGS = frozenset({
    "caption", "card", "hero", "banner", "badge", "progress", "lower", "third",
    "checklist", "error", "follow", "highlight", "pill", "kpi", "stat",
    "number", "pro", "tip", "bar", "ring", "quote", "rating", "stars",
    "save", "step", "subscribe", "tag", "chip", "trap", "warning", "cta",
    "ui", "overlay", "text", "title", "amber", "azure", "blue", "cyan",
    "crimson", "emerald", "fuchsia", "gold", "green", "indigo", "lime",
    "mint", "orange", "pink", "purple", "red", "sky", "teal", "violet",
    "yellow", "neutral", "dark", "light", "infographics", "timeline",
    "timelines", "flow", "nodes", "edges", "comparison", "matrices",
    "screen", "recordings", "takeaway", "summaries", "mindmap", "mindmaps",
    "heatmap", "heatmaps", "roadmap", "roadmaps",
    "snippet", "codeblock", "transition", "transitions",
    "beams", "binaryrain", "stream", "particles", "chevrons", "orbit", "mesh",
    "scanline", "equalizer", "waves", "isogrid", "hexgrid", "bokeh", "starlines",
    "gradwave", "confetti", "radial", "glow", "dot", "matrix", "blueprint",
    "circuit", "hex", "topo", "bars", "rings", "triangle", "isometric", "noise",
    "gradient", "wash", "band", "linear", "stripes", "motion", "backdrop", "overlay",
})
_STRICT_TOPIC_CATEGORIES = frozenset(
    {
        "captions_ui", "backgrounds", "3d_motion", "code_snippets", "charts_graphs", "transitions", "it_hero_cards",
        "interactive_process_motion", "data_storytelling_motion", "micro_interactions_motion",
        "logos_brands", "cloud_providers",
        "file_transfer_streams", "warehouse_star_schemas", "sql_execution_plans",
        "python_execution_traces", "audit_compliance_seals", "zero_trust_gates",
        "bi_drilldown_cards", "interactive_alert_popups", "etl_pipeline_stages",
        "emoji_reaction_stickers", "laptop_web_demos", "viewport_scroll_frames",
        "callout_annotations", "interactive_cursor_buttons",
        "before_after_slider_cards", "marker_callout_draws", "bento_tile_grids",
        "kinetic_helix_tunnels", "browser_highlighter_demos", "extrude_typography_stats",
        "claude_ai_agents", "database_cylinders_3d", "server_rack_clusters",
        "network_vpc_tunnels", "mobile_app_devices", "git_branch_workflows",
    }
    | _SCENE_VISUAL_CATEGORIES
)
_TOPIC_BLEED_PENALTY = 48.0
# End/CTA caption + icon tags. These belong on the closing scene, never on the
# opening hook, so the hook filter below drops any candidate carrying them.
_CTA_TAGS = ("cta", "follow", "subscribe")
# Curated, readable geometric/sans-serif fonts (all present in assets/fonts).
_FONT_POOL = (
    "Inter", "PlusJakartaSans", "SpaceGrotesk", "Manrope", "DM_Sans", "DMSans",
    "Poppins", "Roboto", "Rubik", "Outfit", "Nunito", "WorkSans", "Barlow",
    "Sora", "Urbanist", "Karla", "OpenSans", "Lato", "Montserrat",
)
_FONT_BOLD_FALLBACK = "fonts/DejaVuSans-Bold.ttf"
_FONT_REG_FALLBACK = "fonts/DejaVuSans.ttf"
# Curated real SFX (excludes the generated tone_sine/tone_square test tones).
_SFX_POOL = {
    "hook": ["riser", "impact_boom", "whoosh_hard", "swoosh_up", "sub_boom", "laser"],
    "content": ["ui_tick", "key_tick", "pop_snap", "whoosh_soft", "ui_click", "swipe", "notification", "sticky_pop", "swoosh_down", "zap"],
    "summary": ["success_chime", "sparkle", "bell", "coin", "ui_toggle"],
    "trap": ["error_buzz", "glitch", "alert_ping", "heartbeat", "zap"],
}
_SFX_EXISTS = {
    "alert_ping", "bell", "camera_shutter", "coin", "error_buzz", "glitch",
    "heartbeat", "impact_boom", "key_tick", "laser", "marker_scribble",
    "notification", "pop_snap", "riser", "sparkle", "sticky_pop", "sub_boom",
    "success_chime", "swipe", "swoosh_down", "swoosh_up", "tape_stop", "ui_click",
    "ui_tick", "ui_toggle", "whoosh_hard", "whoosh_soft", "zap",
}


def manifest_signature() -> tuple:
    """Identity of the on-disk ``manifest.json`` as ``(path, mtime_ns, size)``.

    The signature changes the moment the manifest is rebuilt, which is what lets
    the caches below notice a new file instead of serving a stale asset count.
    """
    signature = []
    for path in (MANIFEST_PATH, DATA_ENGINEER_MANIFEST_PATH):
        try:
            stat = path.stat()
            signature.append((str(path), stat.st_mtime_ns, stat.st_size))
        except OSError:
            signature.append((str(path), 0, 0))
    return tuple(signature)


def _supplemental_assets() -> List[Dict[str, Any]]:
    """Load the curated data-engineering view without copying source SVGs.

    The supplemental catalog deliberately maps back to the repository's
    canonical asset paths. It enriches the existing 270+ category catalog and
    is therefore safe to disable or rebuild independently.
    """
    try:
        payload = json.loads(DATA_ENGINEER_MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    category_map = {
        "icons": "icons",
        "diagrams": "flow_nodes_edges",
        "cards": "kpi_cards",
        "backgrounds": "backgrounds",
        "overlays": "callout_annotations",
    }
    result: List[Dict[str, Any]] = []
    for item in payload.get("assets", []) if isinstance(payload, dict) else []:
        if not isinstance(item, dict) or not item.get("path"):
            continue
        kind = str(item.get("id", "")).split("_")[2] if str(item.get("id", "")).count("_") >= 2 else ""
        category = category_map.get(kind)
        if not category:
            continue
        result.append({
            "asset_id": str(item.get("id")),
            "category": category,
            "path": str(item.get("path")),
            "role": {"icons": "node", "flow_nodes_edges": "diagram", "kpi_cards": "ui_overlay", "backgrounds": "bg_ambient", "callout_annotations": "ui_overlay"}.get(category, "ui_overlay"),
            "layer_fit": [1] if category == "backgrounds" else [2, 4],
            "intent": "neutral",
            "semantic_tags": list(item.get("tags") or []),
            "domain": list(item.get("domain") or ["data_engineering"]),
            "scene_type": list(item.get("scene_type") or []),
            "style": item.get("style", "dark_neon_data_engineering"),
            "cooldown_group": item.get("cooldown_group", f"data_engineer:{kind}"),
            "supports_seek_frame": bool(item.get("supports_seek_frame", True)),
            "source_hash": item.get("source_hash", ""),
            "canonical": True,
        })
    return result


@lru_cache(maxsize=4)
def _load_manifest_for(signature: tuple) -> Dict[str, Any]:
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("assets"), list):
            selected: Dict[str, List[Dict[str, Any]]] = {}
            # Put the curated data-engineering view first so the bounded
            # runtime cap cannot discard it behind the generated 2k icon slice.
            all_assets = _supplemental_assets() + list(data["assets"])
            for asset in all_assets:
                category = str(asset.get("category") or "")
                if not category:
                    continue
                cap = _RUNTIME_CATEGORY_CAP if category in _RUNTIME_CATEGORIES else 64
                bucket = selected.setdefault(category, [])
                if len(bucket) < cap:
                    bucket.append(asset)
            data["assets"] = [asset for cat in sorted(selected) for asset in selected[cat]]
            return data
    except (OSError, ValueError):
        pass
    return {"assets": [], "defaults": {}, "categories": {}}


def load_manifest() -> Dict[str, Any]:
    """Current manifest, re-read whenever the file changes (never stale)."""
    return _load_manifest_for(manifest_signature())


@lru_cache(maxsize=4)
def _indexed_for(signature: tuple) -> Dict[str, List[Dict[str, Any]]]:
    """Group manifest assets by category (filtering unsafe ids), per signature."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for a in _load_manifest_for(signature).get("assets", []):
        blob = f"{a.get('asset_id', '')} {a.get('path', '')}".lower()
        if any(m in blob for m in _BLOCKED_MARKERS):
            continue
        cat = str(a.get("category") or "")
        out.setdefault(cat, []).append(a)
    return out


def _indexed() -> Dict[str, List[Dict[str, Any]]]:
    """Category index for the current manifest (rebuilt when the file changes)."""
    return _indexed_for(manifest_signature())


def topic_tokens(topic: str) -> List[str]:
    text = " ".join(str(topic or "").lower().split())
    return [t for t in re.split(r"[^a-z0-9]+", text) if len(t) >= 3]


# Words a creator writes to *forbid* a look ("radar nako", "no particles",
# "avoid minimal"). Embeddings cannot express negation on their own, so a
# forbidden term is parsed out up front: it is dropped from the embedding query
# and used to exclude matching assets. English/Marathi postpositions ("nako",
# "nahi", "नको") forbid the *preceding* word; English prepositions ("no", "not",
# "avoid") forbid the *following* word.
_PREFIX_NEGATORS = {"no", "not", "without", "avoid", "exclude", "remove"}
_POSTFIX_NEGATORS = {"nako", "nahi", "nay", "nakos", "nakoy", "टाळा", "नको", "नाही", "नकोय"}
_WORD_RE = re.compile(r"[a-z0-9\u0900-\u097f]+")


def _negative_terms(notes: str) -> set:
    """Content words the creator forbade, parsed from simple negation patterns."""
    words = _WORD_RE.findall(str(notes or "").lower())
    neg: set = set()
    for i, word in enumerate(words):
        target = ""
        if word in _POSTFIX_NEGATORS and i > 0:
            target = words[i - 1]
        elif word in _PREFIX_NEGATORS and i + 1 < len(words):
            target = words[i + 1]
        if target and target not in _PREFIX_NEGATORS and target not in _POSTFIX_NEGATORS and len(target) >= 3:
            neg.add(target)
    return neg


def _is_negative(asset: Dict[str, Any], negative: set) -> bool:
    if not negative:
        return False
    blob = " ".join(str(t) for t in (asset.get("semantic_tags") or [])) + " " + str(asset.get("path", ""))
    blob = blob.lower()
    return any(term in blob for term in negative)


def _detect_style_3d_family(notes: str, domain: str) -> str:
    """Resolve user-requested 3D visual family from Director Notes or domain."""
    text = f" {str(notes or '').lower()} "
    if any(k in text for k in ("vinyl", "toy", "glossy robot")):
        return "vinyl_toy"
    if any(k in text for k in ("cyberpunk", "neon 3d", "dark 3d", "isometric", "voxel", "modular")):
        return "cyberpunk_3d"
    if any(k in text for k in ("glassmorphism", "glass", "frosted")):
        return "glassmorphism"
    if any(k in text for k in ("claymorphism", "clay", "matte")):
        return "claymorphism"
    if domain == "security":
        return "cyberpunk_3d"
    if domain == "cloud_devops":
        return "glassmorphism"
    return "claymorphism"


def _pick_series_clay_candidates(clay_pool: List[Dict[str, Any]], style_family: str) -> List[Dict[str, Any]]:
    """Prefer sprites matching the requested 3D family when available."""
    tag_map = {
        "vinyl_toy": {"vinyl", "toy", "robot"},
        "cyberpunk_3d": {"cyberpunk", "neon", "isometric"},
        "glassmorphism": {"glassmorphism", "glass", "frosted"},
        "claymorphism": {"claymorphism", "clay"},
    }
    wanted = tag_map.get(style_family, set())
    if not wanted or not clay_pool:
        return clay_pool
    matched = [a for a in clay_pool if wanted & {str(t).lower() for t in (a.get("semantic_tags") or [])}]
    return matched or clay_pool


def _topic_specific_terms(asset: Dict[str, Any]) -> set:
    """Return subject-matter tags while excluding UI and palette vocabulary."""
    tags = {str(t).lower() for t in (asset.get("semantic_tags") or [])}
    return {tag for tag in tags if tag not in _GENERIC_UI_TAGS and len(tag) >= 3}


def _topic_tokens_for_query(query: str, tokens: Sequence[str]) -> set:
    """Build a normalized vocabulary from the topic and optional director notes."""
    values = {str(token).lower() for token in tokens if len(str(token)) >= 3}
    values.update(topic_tokens(query))
    expanded = set(values)
    for token in values:
        if token.endswith("s") and len(token) > 4:
            expanded.add(token[:-1])
        if token.endswith("ing") and len(token) > 6:
            expanded.add(token[:-3])
    return expanded


def _topic_bleed_penalty(asset: Dict[str, Any], query: str, tokens: Sequence[str], category: str = "") -> float:
    """Penalize a subject-specific UI asset when its subject is absent from the query."""
    if category not in _STRICT_TOPIC_CATEGORIES:
        return 0.0
    specific = _topic_specific_terms(asset)
    if not specific:
        return 0.0
    query_terms = _topic_tokens_for_query(query, tokens)
    overlap = len(specific & query_terms)
    if overlap > 0:
        return 0.0
    # Penalize stronger when asset carries multiple off-topic product tags (e.g. rag/linux).
    return _TOPIC_BLEED_PENALTY + min(12.0, float(len(specific)))


def _remove_topic_bleed(candidates: List[Dict[str, Any]], query: str, tokens: Sequence[str], category: str = "") -> List[Dict[str, Any]]:
    """Keep relevant subject-specific candidates and generic UI fallbacks."""
    if category not in _STRICT_TOPIC_CATEGORIES:
        return candidates
    clean = [a for a in candidates if _topic_bleed_penalty(a, query, tokens, category) == 0.0]
    if clean:
        return clean
    generic = [a for a in candidates if not _topic_specific_terms(a)]
    if generic:
        return generic
    # Last resort: prefer assets with the fewest unrelated topic tags (never rag/linux if closer exists).
    ranked_fallback = sorted(candidates, key=lambda a: _topic_bleed_penalty(a, query, tokens, category))
    return ranked_fallback[: max(4, len(ranked_fallback) // 3)] if ranked_fallback else candidates


def _is_cta(asset: Dict[str, Any]) -> bool:
    """True when an asset is an end/CTA asset (tagged subscribe/follow/cta).

    Matched on the exact ``semantic_tags`` tokens so unrelated words (e.g. an
    ``api_endpoint`` icon) are never mistaken for a call-to-action.
    """
    tags = {str(t).lower() for t in (asset.get("semantic_tags") or [])}
    return any(tag in tags for tag in _CTA_TAGS)


def _tags_of(asset: Optional[Dict[str, Any]]) -> set:
    """Lower-cased ``semantic_tags`` set of an asset (empty when None)."""
    return {str(t).lower() for t in ((asset or {}).get("semantic_tags") or [])}


def _shape_tag(asset: Optional[Dict[str, Any]], vocab: Sequence[str]) -> str:
    """The asset's *primary* visual pattern name, from its filename token order.

    An asset can carry several shape tags (e.g. ``band`` and ``waves``), but the
    manifest encodes the primary one as the first shape token after the index in
    its id/path. Reading that token keeps pattern comparisons unambiguous; it is
    used only to compare a scene with the previous one — never to match a topic.
    """
    if not asset:
        return ""
    text = f"{asset.get('asset_id', '')}_{asset.get('path', '')}".lower()
    vocab_set = set(vocab)
    tokens = re.split(r"[^a-z0-9]+", text)
    return next((t for t in tokens if t in vocab_set), "")


def _scene_beat(index: int, role: str, total: int) -> str:
    """Map a scene's position/role onto a narrative beat (topic-independent).

    Opening scene -> ``hook``; risk scene -> ``edge`` (gotcha); final scene ->
    ``summary``; middle scenes are spread across concept/comparison/flow/edge.
    """
    label = str(role or "content")
    if index == 0 or label == "hook":
        return "hook"
    if label == "trap":
        return "edge"
    if index == total - 1 or label == "summary":
        return "summary"
    middles = total - 2
    if middles <= 0:
        return "concept"
    order = index - 1
    slot = 0 if middles <= 1 else round(order * (len(_ASSET_BEATS) - 1) / (middles - 1))
    return _ASSET_BEATS[slot]


def motion_family(asset: Optional[Dict[str, Any]]) -> str:
    """The manifest motion asset's pattern token (e.g. "stream", "radar").

    Derived from the asset's own id/path, so it reflects whatever the manifest
    actually contains; returns "" when the asset has no recognised pattern.
    """
    return _shape_tag(asset, _MOTION_SHAPE_TAGS)


def motion_primitive(asset: Optional[Dict[str, Any]], index: int = 0) -> str:
    """Map a manifest motion asset onto an animated primitive the renderer draws.

    A recognised pattern maps directly (stream -> flow, radar -> sweep, ...). An
    unknown/missing pattern rotates through :data:`MOTION_PRIMITIVES` by
    ``index`` so a scene is never locked to one default effect.
    """
    primitive = _MOTION_FAMILY_PRIMITIVE.get(motion_family(asset))
    if primitive:
        return primitive
    return MOTION_PRIMITIVES[index % len(MOTION_PRIMITIVES)]


def _seed(topic: str, domain: str) -> int:
    digest = hashlib.sha256(f"{domain}|{topic}".encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


_EMBEDDER: Optional[asset_embed.AssetEmbedder] = None
_EMBEDDER_SIGNATURE: Optional[tuple] = None
_EMBED_CATEGORIES = frozenset({
    "theme_palettes", "backgrounds", "icons", "captions_ui", "3d_motion",
    "flow_nodes_edges", "timelines", "comparison_matrices", "screen_recordings",
    "takeaway_summaries", "mindmaps", "heatmaps", "roadmaps", "infographics",
    "code_snippets", "charts_graphs", "transitions", "clay_3d",
    "interactive_process_motion", "data_storytelling_motion", "micro_interactions_motion",
    "logos_brands", "cloud_providers",
})
_EMBED_CATEGORY_CAP = 1536
_RUNTIME_CATEGORIES = frozenset(_EMBED_CATEGORIES | {"fonts"})
_RUNTIME_CATEGORY_CAP = 2048
# The curated data-engineer catalog maps cards/overlays onto these existing
# renderer families. Keep the full 500-item pools instead of the generic 64
# fallback cap used by rarely queried legacy categories.
_RUNTIME_CATEGORIES = frozenset(_RUNTIME_CATEGORIES | {"kpi_cards", "callout_annotations"})


def _embedder() -> asset_embed.AssetEmbedder:
    """Lazily build a bounded vector index over runtime-ranked asset families.

    The full manifest remains available to deterministic category filtering, but
    embedding every asset is needlessly expensive for Cloud runtimes: the New
    flow only ranks five visual families semantically. Capping each of those
    families keeps the index representative while preventing a multi-gigabyte
    allocation when the expanded 254k manifest is loaded.
    """
    global _EMBEDDER, _EMBEDDER_SIGNATURE
    signature = manifest_signature()
    if _EMBEDDER is None or _EMBEDDER_SIGNATURE != signature:
        items = []
        for category in sorted(_EMBED_CATEGORIES):
            assets = _indexed().get(category, [])
            # Keep deterministic coverage across the category rather than always
            # selecting only the first generated variants.
            step = max(1, len(assets) // _EMBED_CATEGORY_CAP)
            sampled = assets[::step][:_EMBED_CATEGORY_CAP]
            items.extend((a.get("asset_id"), asset_embed.asset_text(a)) for a in sampled)
        _EMBEDDER = asset_embed.AssetEmbedder(items)
        _EMBEDDER_SIGNATURE = signature
    return _EMBEDDER


def _pick(candidates: List[Dict[str, Any]], tokens: Sequence[str], rng: random.Random, used: set, query: str = "", negative: set = frozenset(), avoid_tags: set = frozenset(), category: str = "", strict_topic: bool = False, shortlist_cap: int = 6) -> Optional[Dict[str, Any]]:
    """Pick a candidate by meaning, then deterministically break near-ties.

    When ``query`` is given the candidates are ranked by embedding cosine
    similarity (nearest neighbours first); otherwise the legacy exact-token
    scoring is used. ``negative`` holds terms the creator forbade, which are
    filtered out first. ``avoid_tags`` names the *previous* scene's visual
    pattern so an adjacent scene prefers a different one. In both modes the
    topic-seeded ``rng`` chooses among the top matches so results stay
    deterministic per topic yet still varied.
    """
    if not candidates:
        return None
    if negative:
        candidates = [a for a in candidates if not _is_negative(a, negative)] or candidates
    if strict_topic:
        candidates = _remove_topic_bleed(candidates, query, tokens, category)
    ranked: List[Dict[str, Any]] = []
    if str(query).strip():
        sims = _embedder().similarities(query, [a.get("asset_id") for a in candidates])
        if sims:
            ranked = sorted(
                candidates,
                key=lambda a: sims.get(a.get("asset_id"), -1.0)
                - _topic_bleed_penalty(a, query, tokens, category),
                reverse=True,
            )
    if not ranked:
        # Fallback: rank by semantic-tag token hits.
        scored = []
        for a in candidates:
            tags = set(a.get("semantic_tags", []))
            score = sum(1 for t in tokens if t in tags)
            scored.append((score, a))
        top_score = max((s for s, _ in scored), default=0)
        ranked = [a for s, a in scored if s == top_score] + [a for s, a in scored if s != top_score]
    pool = ranked[: min(len(ranked), max(6, int(shortlist_cap)))] if str(query).strip() else ranked
    # A bounded semantic index can make several scene queries share the same
    # top-six candidates. Expand only when that shortlist is exhausted so the
    # anti-repetition ladder still has unused choices across a reel.
    if used and pool and not any(a.get("asset_id") not in used for a in pool):
        pool = ranked

    def _choose(bucket: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return bucket[rng.randrange(len(bucket))] if bucket else None

    # Anti-repetition ladder: unused + pattern-different -> unused -> pattern-different -> reuse.
    choice = (
        _choose([a for a in pool if a.get("asset_id") not in used and not (avoid_tags & _tags_of(a))])
        or _choose([a for a in pool if a.get("asset_id") not in used])
        or _choose([a for a in pool if not (avoid_tags & _tags_of(a))])
        or _choose(pool)
    )
    if choice is None:
        return None
    used.add(choice.get("asset_id"))
    return choice


def _filter(cat: str, *, colors: Sequence[str] = (), family: Sequence[str] = (), layer: Optional[int] = None) -> List[Dict[str, Any]]:
    items = _indexed().get(cat, [])
    result = []
    for a in items:
        if cat == "backgrounds" and "light_grid" in str(a.get("path") or "").lower():
            continue
        tags = a.get("semantic_tags", [])
        if colors and not any(c in tags for c in colors):
            continue
        if family and not any(f in tags for f in family):
            continue
        if layer is not None and layer not in a.get("layer_fit", []):
            continue
        result.append(a)
    return result


def _palette_colors(entry: Optional[Dict[str, Any]]) -> Dict[str, str]:
    """Read a palette JSON, returning a normalised colour map."""
    fallback = {
        "base": "#070A12", "surface": "#111827", "primary": "#38BDF8",
        "secondary": "#A855F7", "accent": "#22D3EE", "text": "#EAF2FF",
        "muted": "#8DA0BD", "grid": "#1E2A44", "glow": "#38BDF8",
    }
    if not entry:
        return fallback
    try:
        raw = json.loads((ASSETS_DIR / entry["path"]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback
    return {
        "base": str(raw.get("base") or fallback["base"]),
        "surface": str(raw.get("surface") or fallback["surface"]),
        "primary": str(raw.get("primary") or fallback["primary"]),
        "secondary": str(raw.get("secondary") or fallback["secondary"]),
        "accent": str(raw.get("accent") or fallback["accent"]),
        "text": str(raw.get("text") or fallback["text"]),
        "muted": str(raw.get("text_muted") or fallback["muted"]),
        "grid": str(raw.get("grid") or fallback["grid"]),
        "glow": str(raw.get("glow") or fallback["glow"]),
    }


def _luminance(hex_color: str) -> float:
    """Perceptual brightness (0-255) of a hex colour, 0.0 when unparseable."""
    text = str(hex_color or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return 0.0
    try:
        r, g, b = (int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return 0.0
    return 0.299 * r + 0.587 * g + 0.114 * b


def _palette_is_dark(entry: Dict[str, Any]) -> bool:
    """True when the palette base colour is dark enough for light-on-dark text.

    The New flow's canvas, glow, grid and footer all assume a dark stage, so a
    light-base palette renders a washed-out reel; those are skipped when any
    dark alternative exists for the domain.
    """
    return _luminance(_palette_colors(entry).get("base", "")) < 128


def _font_entry(fonts: List[Dict[str, Any]], rng: random.Random) -> Dict[str, str]:
    # Discover clean geometric/sans TTFs directly on disk when the sampled
    # manifest slice (500 A-D entries) omits modern tech fonts like Inter/Roboto.
    fonts_dir = ASSETS_DIR / "fonts"
    preferred_disk: List[Dict[str, Any]] = []
    if fonts_dir.exists():
        for name in ("Inter", "SpaceGrotesk", "Manrope", "PlusJakarta", "Poppins", "Roboto", "Rubik", "Outfit", "WorkSans"):
            for p in sorted(fonts_dir.glob(f"{name}*.ttf")):
                if "italic" in p.name.lower() or "thin" in p.name.lower() or "light" in p.name.lower():
                    continue
                preferred_disk.append({"asset_id": f"disk_{p.stem}", "path": f"fonts/{p.name}", "semantic_tags": []})
    pool = [f for f in fonts if any(name.lower() in str(f.get("path", "")).lower() for name in _FONT_POOL) and "croissant" not in str(f.get("path", "")).lower() and "anton" not in str(f.get("path", "")).lower()]
    if preferred_disk:
        pool = preferred_disk + [f for f in pool if f.get("path") not in {d["path"] for d in preferred_disk}]
    regular = _pick(pool, (), rng, set()) if pool else _pick(fonts, (), rng, set())
    reg_path = regular.get("path") if regular else _FONT_REG_FALLBACK
    stem = Path(str(reg_path)).name.split("-")[0].split("_")[0]
    bolds = preferred_disk + [f for f in fonts if "bold" in str(f.get("path", "")).lower()]
    bold_path = _FONT_BOLD_FALLBACK
    for f in bolds:
        if stem.lower() in str(f.get("path", "")).lower() and "bold" in str(f.get("path", "")).lower():
            bold_path = f["path"]
            break
    if bold_path == _FONT_BOLD_FALLBACK and fonts_dir.exists():
        for p in sorted(fonts_dir.glob(f"{stem}*Bold*.ttf")):
            bold_path = f"fonts/{p.name}"
            break
    return {"path": str(reg_path), "bold_path": str(bold_path), "name": stem}


# Multi-word / brand & hardware object display mapping from Iconify SVGs in assets/icons_cache/
_BRAND_SPEC_ORDER: Tuple[Tuple[Tuple[str, ...], str, str], ...] = (
    (("claude", "anthropic", "coding agent"), "CLAUDE CODE", "anthropic"),
    (("airflow", "dag", "orchestr", "sod", "eod", "bod"), "AIRFLOW", "airflow"),
    (("snowflake",), "SNOWFLAKE", "snowflake"),
    (("duckdb",), "DUCKDB", "duckdb"),
    (("bigquery", "bq"), "BIGQUERY", "googlebigquery"),
    (("databricks", "delta lake"), "DATABRICKS", "databricks"),
    (("redshift",), "REDSHIFT", "aws-redshift"),
    (("kafka", "stream", "topic", "broker"), "KAFKA", "kafka"),
    (("spark", "pyspark", "executor"), "APACHE SPARK", "apache-spark"),
    (("dbt",), "DBT CORE", "dbt"),
    (("python", "dataframe", "pandas"), "PYTHON", "python"),
    (("postgres", "postgresql"), "POSTGRESQL", "postgresql"),
    (("mysql",), "MYSQL", "mysql"),
    (("s3", "bucket", "raw", "dms", "glue"), "AWS S3", "aws-s3"),
    (("aws", "cloud", "lambda", "ec2"), "AWS CLOUD", "aws"),
    (("gcp", "google cloud"), "BIGQUERY", "google-cloud"),
    (("azure",), "AZURE", "azure"),
    (("power bi", "powerbi", "bi", "analyst", "dashboard"), "POWER BI", "power-bi"),
    (("tableau",), "TABLEAU", "tableau"),
    (("looker",), "LOOKER", "looker"),
    (("docker", "container"), "DOCKER", "docker-icon"),
    (("kubernetes", "k8s", "pod"), "KUBERNETES", "kubernetes"),
    (("terraform",), "TERRAFORM", "terraform"),
    (("github", "pull request", "actions", "ci/cd", "cicd"), "GITHUB", "github-actions"),
    (("git", "branch", "commit", "merge", "repo"), "GIT", "git-icon"),
    (("api", "rest", "webhook", "endpoint", "graphql"), "REST API", "api-1"),
    (("mobile", "phone", "ios", "android", "smartphone", "app"), "MOBILE APP", "tablet-smartphone"),
    (("laptop", "ide", "vs code", "workspace", "browser"), "LAPTOP DEV", "laptop-minimal"),
    (("server", "rack", "compute", "worker", "host", "node"), "SERVER RACK", "mdi_server"),
    (("network", "vpn", "sftp", "vpc", "tunnel", "dns", "connect"), "NETWORK", "mdi_network"),
    (("redis", "cache"), "REDIS", "redis"),
    (("mongo", "mongodb", "nosql"), "MONGODB", "mongodb"),
    (("fastapi",), "FASTAPI", "fastapi"),
    (("grafana", "monitor", "observab"), "GRAFANA", "grafana"),
    (("prometheus",), "PROMETHEUS", "prometheus"),
    (("pytorch", "llm", "rag", "agent", "neural", "ai"), "AI AGENT", "pytorch"),
    (("linux", "bash", "shell"), "LINUX", "linux-tux"),
    (("security", "aes", "pii", "encrypt", "audit", "compliance", "zero trust", "vault", "shield", "iam", "mask"), "SECURITY", "compliance-shield"),
    (("database", "db", "oracle", "sql", "warehouse", "schema", "fact", "dim", "table", "dw", "storage"), "DATABASE", "database-check"),
)


@lru_cache(maxsize=1)
def _disk_brand_svgs() -> Tuple[Tuple[str, str], ...]:
    cache = ASSETS_DIR / "icons_cache"
    if not cache.exists():
        return ()
    out: List[Tuple[str, str]] = []
    for p in sorted(cache.glob("*.svg")):
        low = p.name.lower()
        if "thesvg" in low:
            continue
        if any(
            k in low
            for k in (
                "logos_", "devicon", "simple-icons", "warehouse_",
                "api_", "architecture_", "governance_", "coding_", "lucide_",
                "fluent-emoji-flat_locked", "cdc_uix",
            )
        ):
            out.append((low, f"icons_cache/{p.name}"))
    return tuple(out)


def _match_real_brand_badge(query_text: str, topic_text: str, used_paths: set) -> Optional[Dict[str, str]]:
    """Find a genuine recognizable brand/object logo SVG from icons_cache matching query or topic."""
    q_low = f" {query_text.lower()} "
    t_low = f" {topic_text.lower()} "
    disk = _disk_brand_svgs()
    if not disk:
        return None
    for probe in (q_low, t_low):
        for keywords, display_label, file_token in _BRAND_SPEC_ORDER:
            if not any(kw in probe for kw in keywords):
                continue
            exact = [rel for fname, rel in disk if file_token in fname]
            logos_first = [rel for rel in exact if any(k in rel.lower() for k in ("logos_", "fluent-emoji-flat"))]
            dev_next = [rel for rel in exact if any(k in rel.lower() for k in ("devicon", "simple-icons"))]
            pool = logos_first or dev_next or exact
            if not pool:
                continue
            fresh = [rel for rel in pool if rel not in used_paths]
            chosen = fresh[0] if fresh else pool[0]
            return {"path": chosen, "label": display_label}
    return None


@lru_cache(maxsize=256)
def match_node_icon_for_label(label: str, domain: str = "") -> Optional[Dict[str, str]]:
    """Resolve one crisp Brand/Object SVG + kind hint (`brand`/`db`/`server`/`laptop`/`mobile`/`security`/`git`/`api`/`network`) for a node."""
    low = f" {str(label or '').lower()} {str(domain or '').lower()} "
    res = _match_real_brand_badge(low, low, set())
    if res:
        return res
    # Hardware/category default by domain
    dom_fallbacks = {
        "databases": "SQL",
        "data_engineering": "Server Rack",
        "cloud_devops": "AWS",
        "security": "Security Shield",
        "ai_ml": "Claude Code",
        "python": "Python",
        "streaming": "Kafka",
        "web_api": "REST API",
    }
    fb = dom_fallbacks.get(domain, "")
    return _match_real_brand_badge(fb, fb, set()) if fb else None


def select_reel_assets(topic: str, domain: str, scene_count: int, roles: Sequence[str] = (), notes: str = "", archetypes: Sequence[str] = (), variety: bool = False, scene_contexts: Sequence[Mapping[str, Any]] = (), variation_seed: int = 0) -> Dict[str, Any]:
    """Choose the palette/background/icons/motion/captions/font/SFX for a topic.

    ``roles`` are the per-scene narrative roles (hook/content/summary/trap) and
    ``archetypes`` the per-scene layout archetypes (pipeline/timeline/...). Both
    drive which asset family each scene draws from, so an opening hook never
    looks like the outro and consecutive scenes never reuse the same visual
    pairing. Everything is derived from scene position/role and the user's words
    — no topic name is ever hardcoded.

    ``notes`` is the creator's free-text direction ("radar nako, particle hav",
    "green palette") and is folded into the same embedding query as the topic, so
    those preferences are matched by meaning. Simple negation ("radar nako",
    "no particles", "avoid minimal") is parsed out: the forbidden term is removed
    from the query and matching assets are excluded. The RNG seed stays keyed to
    the topic alone, so notes only re-rank candidates — they never scramble the reel.

    ``variety`` is True when the notes asked for a different/varied style. It
    re-keys that same topic seed, so an otherwise identical topic draws a
    *different* palette, background family and motion set — the style visibly
    changes while each (topic, variety) pair stays deterministic.
    """
    domain = domain if domain in _DOMAIN_COLORS else "general"
    tokens = topic_tokens(topic)
    negative = _negative_terms(notes)
    notes_clean = " ".join(w for w in _WORD_RE.findall(str(notes or "").lower()) if w not in negative)
    query = f"{topic} {notes_clean}".strip()
    # ``variety`` (a "use a different style" note) re-keys the deterministic RNG
    # so the SAME topic selects a visibly different palette/background/motion
    # slice — a genuine style change rather than only a re-rank.
    var_int = abs(int(variation_seed or 0))
    eff_seed = _seed(topic, domain) ^ (0x51ED270B if variety else 0) ^ (var_int * 0x9E3779B1 if var_int else 0)
    rng = random.Random(eff_seed)
    used: set = set()
    colors = _DOMAIN_COLORS[domain]
    n = max(1, int(scene_count))
    scene_roles = list(roles) or ["content"] * n
    scene_arch = list(archetypes) or [""] * n
    scene_context_list = list(scene_contexts or ())
    beats = [_scene_beat(i, scene_roles[i], n) for i in range(n)]

    def _scene_query(index: int) -> str:
        context = scene_context_list[index] if index < len(scene_context_list) else {}
        details = " ".join(
            str(context.get(key) or "")
            for key in ("title", "stage", "narration", "subtitle", "archetype")
        ).strip()
        return f"{query} {details}".strip()

    # Palettes: the New flow's canvas assumes a dark stage, so prefer dark-base
    # palettes within the domain colour family before widening to any palette.
    palette_candidates = _filter("theme_palettes", colors=colors) or _filter("theme_palettes")
    dark_palettes = [a for a in palette_candidates if _palette_is_dark(a)]
    pal_pool = dark_palettes or palette_candidates
    if var_int and len(pal_pool) > 6:
        palette_entry = pal_pool[(rng.randrange(len(pal_pool)))]
    else:
        palette_entry = _pick(pal_pool, tokens, rng, used, query, negative, shortlist_cap=12 if var_int else 6)
    palette = _palette_colors(palette_entry)

    # Backgrounds: one dark backdrop per scene, rotating BOTH pattern family and
    # dark accent colour across scenes so the whole reel is never monochrome.
    backgrounds: List[Optional[Dict[str, Any]]] = []
    used_bg_shapes: set = set()
    _bg_color_cycle = (
        list(colors) if colors else ["cyan"],
        ["azure", "indigo"],
        ["amber", "gold"],
        ["violet", "purple"],
        ["emerald", "teal"],
        ["crimson", "rose"],
    )
    has_explicit_color = bool(re.search(
        r"\b(green|blue|red|gold|amber|purple|violet|cyan|pink|orange|emerald|crimson|azure|indigo|lime)\b",
        str(notes or "").lower(),
    ))
    for i in range(n):
        beat = beats[i]
        scene_query = _scene_query(i)
        scene_colors = colors if (has_explicit_color or (i == 0 and not var_int)) else _bg_color_cycle[(i + var_int) % len(_bg_color_cycle)]
        pool = _filter("backgrounds", colors=scene_colors, family=_BEAT_BG_SHAPES.get(beat, ())) \
            or _filter("backgrounds", colors=scene_colors, family=_DOMAIN_BG_SHAPES[domain]) \
            or _filter("backgrounds", colors=scene_colors) \
            or _filter("backgrounds", colors=colors) \
            or _filter("backgrounds")
        entry = _pick(pool, topic_tokens(scene_query), rng, used, scene_query, negative, set(used_bg_shapes), category="backgrounds", strict_topic=True, shortlist_cap=14 if var_int else 6)
        backgrounds.append(entry)
        shape = _shape_tag(entry, _BG_SHAPE_TAGS)
        if shape:
            used_bg_shapes.add(shape)
    background_entry = backgrounds[0] if backgrounds else None

    font = _font_entry(_indexed().get("fonts", []), rng)

    # One topic-matched, original IT hero-card frame per reel. The renderer
    # layers this only on the opening scene so it adds a distinct hook treatment
    # without repeating the same card across all scenes.
    hero_query = _scene_query(0)
    hero_card_entry = _pick(
        _filter("it_hero_cards"),
        topic_tokens(hero_query),
        rng,
        used,
        hero_query,
        negative,
        category="it_hero_cards",
        strict_topic=True,
        shortlist_cap=24,
    )

    # Icons: rank separately for every scene using its title/narration/action
    # context. Keep the renderer's maximum of four icons in every composition,
    # while drawing each icon only once across the reel.
    # Icons: rank separately for every scene using its title/narration/action
    # context. Prefer topic-matching brand logos (Iconify logos/simple-icons/devicon)
    # first so real tech brand icons appear cleanly alongside process icons.
    icon_pool = _indexed().get("icons", [])
    if negative:
        icon_pool = [a for a in icon_pool if not _is_negative(a, negative)]
    brand_subpool = [
        a for a in icon_pool
        if any(m in str(a.get("path", "")).lower() for m in ("logos_", "simple-icons", "devicon"))
    ]
    icons: List[Dict[str, Any]] = []
    icons_by_scene: List[List[Dict[str, Any]]] = []
    used_icons: set = set()
    for idx, role in enumerate(scene_roles):
        scene_query = _scene_query(idx)
        scene_tokens = topic_tokens(scene_query)
        q_tok_set = _topic_tokens_for_query(scene_query, scene_tokens)
        pool = [a for a in icon_pool if not _is_cta(a)] if str(role) == "hook" else icon_pool
        b_pool = [a for a in brand_subpool if not _is_cta(a)] if str(role) == "hook" else brand_subpool
        # Only pick a brand icon when its brand/tech keyword explicitly matches this scene/topic.
        b_match = [
            a for a in b_pool
            if a.get("asset_id") not in used_icons
            and (_topic_specific_terms(a) & q_tok_set)
        ]
        scene_icons: List[Dict[str, Any]] = []
        if b_match:
            brand_pick = _pick(b_match, scene_tokens, rng, used_icons, scene_query, negative)
            if brand_pick:
                scene_icons.append(brand_pick)
                icons.append(brand_pick)
        icon_count = 4
        while len(scene_icons) < icon_count:
            icon = _pick(pool, scene_tokens, rng, used_icons, scene_query, negative)
            if not icon:
                break
            scene_icons.append(icon)
            icons.append(icon)
        icons_by_scene.append(scene_icons)

    _ERROR_CAPTION_TOKENS = ("error", "warning", "trap", "alert", "fail", "crash", "danger", "incident")

    def _is_error_caption(asset: Dict[str, Any]) -> bool:
        blob = f"{asset.get('path', '')} {asset.get('asset_id', '')} {' '.join(str(t) for t in (asset.get('semantic_tags') or []))}".lower()
        return any(tok in blob for tok in _ERROR_CAPTION_TOKENS)

    def _caption_for(index: int, role: str) -> Optional[Dict[str, Any]]:
        key = "trap" if role == "trap" else ("hook" if role == "hook" else ("summary" if role == "summary" else "content"))
        scene_query = _scene_query(index)
        q_toks = topic_tokens(scene_query)
        fam_pool = _filter("captions_ui", colors=colors, family=_ROLE_CAPTION[key])
        if key != "trap":
            fam_pool = [a for a in fam_pool if not _is_error_caption(a)] or fam_pool
        if key == "hook":
            fam_pool = [a for a in fam_pool if not _is_cta(a)] or fam_pool
        has_clean = any(_topic_bleed_penalty(a, scene_query, q_toks, "captions_ui") == 0.0 for a in fam_pool)
        if has_clean:
            pool = fam_pool
        else:
            wide_pool = _filter("captions_ui", colors=colors) or _filter("captions_ui")
            if key != "trap":
                safe_wide = [a for a in wide_pool if not _is_error_caption(a)]
                wide_pool = safe_wide or wide_pool
            if key == "hook":
                wide_pool = [a for a in wide_pool if not _is_cta(a)] or wide_pool
            if key == "summary":
                summary_pref = [a for a in wide_pool if any(t in str(a.get("path", "")).lower() for t in ("checklist", "save", "summary", "takeaway", "rating", "subscribe", "caption"))]
                wide_pool = summary_pref or wide_pool
            pool = [a for a in wide_pool if _topic_bleed_penalty(a, scene_query, q_toks, "captions_ui") == 0.0] or fam_pool or wide_pool
        return _pick(
            pool,
            q_toks,
            rng,
            used,
            scene_query,
            negative,
            category="captions_ui",
            strict_topic=True,
        )

    captions: List[Optional[Dict[str, Any]]] = [_caption_for(i, str(r)) for i, r in enumerate(scene_roles)]

    # 3D motion: one overlay per scene, matched to the scene's layout archetype and
    # its narrative beat. Motion patterns already used in the reel are avoided so
    # the reel keeps moving instead of looping one effect across scenes.
    motion_list: List[Optional[Dict[str, Any]]] = []
    used_motion: set = set()
    used_motion_ids: set = set()
    for i in range(n):
        arch = str(scene_arch[i]) if str(scene_arch[i]) in _ARCHETYPE_MOTION else "pipeline"
        fam = list(dict.fromkeys(list(_BEAT_MOTION.get(beats[i], ())) + list(_ARCHETYPE_MOTION[arch])))
        avoid = set(used_motion)
        motion_query = _scene_query(i)
        candidates = _filter("3d_motion", colors=colors, family=fam)
        # Filter topic bleed BEFORE accepting a narrow family slice so off-topic
        # effects (e.g. rag_retrieval in a warehouse reel) never leak through.
        clean_cand = _remove_topic_bleed(candidates, motion_query, topic_tokens(motion_query), "3d_motion")
        has_clean = any(_topic_bleed_penalty(a, motion_query, topic_tokens(motion_query), "3d_motion") == 0.0 for a in clean_cand)
        if not has_clean:
            wide = _filter("3d_motion", colors=colors) or _filter("3d_motion")
            wide_clean = [a for a in wide if _topic_bleed_penalty(a, motion_query, topic_tokens(motion_query), "3d_motion") == 0.0]
            candidates = wide_clean or clean_cand or wide
        else:
            candidates = clean_cand
        entry = _pick(candidates, topic_tokens(motion_query), rng, used_motion_ids, motion_query, negative, avoid, category="3d_motion", strict_topic=True)
        if entry is None:
            entry = _pick(_filter("3d_motion", colors=colors), topic_tokens(motion_query), rng, used_motion_ids, motion_query, negative, avoid, category="3d_motion", strict_topic=True)
        motion_list.append(entry)
        shape = _shape_tag(entry, _MOTION_SHAPE_TAGS)
        if shape:
            used_motion.add(shape)

    # One extra full-tree schematic per scene, selected from the category that
    # best matches its layout. A shared used-id set prevents repeats in a reel.
    scene_visuals: List[Optional[Dict[str, Any]]] = []
    used_scene_visuals: set = set()
    for i in range(n):
        arch = str(scene_arch[i]).strip().lower()
        category = _LAYOUT_SCENE_VISUAL.get(arch, "infographics")
        scene_query = _scene_query(i)
        pool = _filter(category, colors=colors) or _filter(category)
        entry = _pick(
            pool,
            topic_tokens(scene_query),
            rng,
            used_scene_visuals,
            scene_query,
            negative,
            category=category,
            strict_topic=True,
        )
        scene_visuals.append(entry)

    def _pick_series(category_name: str, skip_first: bool = False) -> List[Optional[Dict[str, Any]]]:
        items: List[Optional[Dict[str, Any]]] = []
        used_series: set = set()
        for i in range(n):
            if skip_first and i == 0:
                items.append(None)
                continue
            scene_query = _scene_query(i)
            pool = _filter(category_name, colors=colors) or _filter(category_name)
            entry = _pick(
                pool,
                topic_tokens(scene_query),
                rng,
                used_series,
                scene_query,
                negative,
                category=category_name,
                strict_topic=True,
            )
            items.append(entry)
        return items

    transitions_list = _pick_series("transitions", skip_first=True)
    code_snippets_list = _pick_series("code_snippets")
    charts_graphs_list = _pick_series("charts_graphs")

    # Select Interactive Process Motion, Data Storytelling Motion & Micro-Interactions Motion
    interactive_motions: List[Optional[Dict[str, Any]]] = []
    used_im: set = set()
    for i in range(n):
        beat = beats[i]
        m_cat = (
            "micro_interactions_motion"
            if beat in {"edge"} or str(scene_roles[i]) == "trap"
            else ("data_storytelling_motion" if beat in {"hook", "comparison", "summary"} else "interactive_process_motion")
        )
        sq = _scene_query(i)
        m_pool = _filter(m_cat, colors=colors) or _filter(m_cat)
        m_entry = _pick(m_pool, topic_tokens(sq), rng, used_im, sq, negative, category=m_cat, strict_topic=True)
        interactive_motions.append(m_entry)

    # Select matching Brand Crests + real Iconify brand SVGs per scene
    brand_logos: List[Optional[Dict[str, Any]]] = []
    brand_badges: List[Optional[Dict[str, str]]] = []
    used_brands: set = set()
    used_brand_paths: set = set()
    brand_candidates = (_filter("logos_brands", colors=colors) or _filter("logos_brands")) + (
        _filter("cloud_providers", colors=colors) or _filter("cloud_providers")
    )
    for i in range(n):
        sq = _scene_query(i)
        real_badge = _match_real_brand_badge(sq, query, used_brand_paths)
        if real_badge:
            used_brand_paths.add(real_badge["path"])
        brand_badges.append(real_badge)
        b_pick = _pick(brand_candidates, topic_tokens(sq), rng, used_brands, sq, negative, category="logos_brands", strict_topic=True)
        brand_logos.append(b_pick)

    # Select topic-matched extended visuals from ALL categories (schema_tables,
    # venn_diagrams, funnels, glassmorphism_cards, file_transfer_streams,
    # sql_execution_plans, python_execution_traces, audit_compliance_seals, etc.)
    _EXT_DOMAIN_MAP: Dict[str, Tuple[str, ...]] = {
        "databases": ("warehouse_star_schemas", "sql_execution_plans", "schema_tables", "sql_tables", "query_plans", "comparison_matrices"),
        "data_engineering": ("file_transfer_streams", "etl_pipeline_stages", "lakehouse_layers", "lineage_graphs", "interactive_alert_popups"),
        "ai_ml": ("agent_loops", "rag_pipelines", "prompt_cards", "embedding_vectors", "model_comparisons"),
        "security": ("zero_trust_gates", "audit_compliance_seals", "encryption_locks", "security_shields", "pii_masking_overlays"),
        "cloud_devops": ("cicd_pipelines", "file_transfer_streams", "deployment_strategies", "containers_pods", "cluster_topologies"),
        "streaming": ("file_transfer_streams", "cdc_streams", "webhooks_events", "etl_pipeline_stages", "interactive_alert_popups"),
        "web_api": ("api_schemas", "rest_endpoints", "request_response_pairs", "json_xml_trees", "bi_drilldown_cards"),
        "python": ("python_execution_traces", "glassmorphism_cards", "decision_trees", "before_after_splits", "emoji_reaction_stickers"),
        "general": ("bi_drilldown_cards", "glassmorphism_cards", "kpi_cards", "before_after_splits", "emoji_reaction_stickers"),
    }
    ext_pool_cats = _EXT_DOMAIN_MAP.get(domain, _EXT_DOMAIN_MAP["general"])
    extended_visuals: List[Optional[Dict[str, Any]]] = []
    used_ext: set = set()
    for i in range(n):
        sq = _scene_query(i)
        sql = sq.lower()
        if any(k in sql for k in ("transfer", "file", "ingest", "parquet", "sync", "copy", "s3", "bucket", "cdc")):
            ecat = "file_transfer_streams"
        elif any(k in sql for k in ("star", "hub", "central", "fact")):
            ecat = "warehouse_star_schemas"
        elif any(k in sql for k in ("snowflake", "normaliz", "lineage", "hierarchy", "chain")):
            ecat = "lineage_graphs"
        elif any(k in sql for k in ("inner join", "left join", "venn", "intersect", "overlap")):
            ecat = "venn_diagrams"
        elif any(k in sql for k in ("alert", "oom", "drift", "error", "warning", "fail", "crash")):
            ecat = "interactive_alert_popups"
        elif any(k in sql for k in ("audit", "rbi", "gdpr", "compliance", "soc2")):
            ecat = "audit_compliance_seals"
        elif any(k in sql for k in ("pii", "encrypt", "aes", "zero trust", "security", "auth")):
            ecat = "zero_trust_gates"
        elif any(k in sql for k in ("python", "pandas", "dataframe", "script", "def ")):
            ecat = "python_execution_traces"
        elif any(k in sql for k in ("sql", "where", "having", "select", "group by")):
            ecat = "sql_execution_plans"
        elif any(k in sql for k in ("claude", "anthropic", "ai agent", "coding agent")):
            ecat = "claude_ai_agents"
        elif any(k in sql for k in ("postgres", "duckdb", "database", "db", "oracle", "mysql", "cylinder")):
            ecat = "database_cylinders_3d"
        elif any(k in sql for k in ("server", "rack", "linux", "worker", "compute", "docker", "kubernetes")):
            ecat = "server_rack_clusters"
        elif any(k in sql for k in ("network", "vpc", "vpn", "sftp", "tunnel", "api", "webhook")):
            ecat = "network_vpc_tunnels"
        elif any(k in sql for k in ("mobile", "phone", "ios", "android", "smartphone")):
            ecat = "mobile_app_devices"
        elif any(k in sql for k in ("git", "branch", "commit", "pull request", "pr")):
            ecat = "git_branch_workflows"
        elif any(k in sql for k in ("before", "after", "slider", "swipe", "legacy")):
            ecat = "before_after_slider_cards"
        elif any(k in sql for k in ("marker", "obvious", "circle", "secret", "rule", "truth")):
            ecat = "marker_callout_draws"
        elif any(k in sql for k in ("bento", "tile", "toolkit", "modules", "features")):
            ecat = "bento_tile_grids"
        elif any(k in sql for k in ("helix", "tunnel", "scale", "concurrency", "throughput")):
            ecat = "kinetic_helix_tunnels"
        elif any(k in sql for k in ("github", "repo", "stars", "promo", "docs", "readme")):
            ecat = "browser_highlighter_demos"
        elif any(k in sql for k in ("10x", "50+", "99%", "extrude", "speedup", "fast")):
            ecat = "extrude_typography_stats"
        elif any(k in sql for k in ("laptop", "website", "browser", "demo", "web app", "run pipeline", "click", "button", "ui")):
            ecat = "laptop_web_demos"
        elif any(k in sql for k in ("scroll", "viewport", "document", "walkthrough", "section", "page")):
            ecat = "viewport_scroll_frames"
        elif any(k in sql for k in ("cursor", "ripple", "hover", "tooltip")):
            ecat = "interactive_cursor_buttons"
        elif any(k in sql for k in ("callout", "badge", "pointer", "pii safe", "connector")):
            ecat = "callout_annotations"
        elif any(k in sql for k in ("bi", "powerbi", "power bi", "analyst", "dashboard", "kpi")):
            ecat = "bi_drilldown_cards"
        elif any(k in sql for k in ("etl", "airflow", "bronze", "silver", "gold", "pipeline")):
            ecat = "etl_pipeline_stages"
        elif any(k in sql for k in ("funnel", "sla", "%", "drop")):
            ecat = "funnels"
        elif any(k in sql for k in ("vs", "versus", "compare", "tradeoff")):
            ecat = "comparison_matrices"
        elif any(k in sql for k in ("b-tree", "btree", "index")):
            ecat = "index_trees"
        else:
            ecat = ext_pool_cats[i % len(ext_pool_cats)]
        epool = _filter(ecat, colors=colors) or _filter(ecat) or _filter("glassmorphism_cards")
        epick = _pick(epool, topic_tokens(sq), rng, used_ext, sq, negative, category=ecat, strict_topic=True)
        extended_visuals.append(epick)

    style_3d_family = _detect_style_3d_family(notes, domain)
    style_hint_words = {
        "vinyl_toy": "vinyl toy robot",
        "cyberpunk_3d": "cyberpunk neon isometric dark",
        "glassmorphism": "glassmorphism glass frosted",
        "claymorphism": "claymorphism clay",
    }.get(style_3d_family, "claymorphism")
    clay_pool = _indexed().get("clay_3d", [])
    if negative:
        clay_pool = [a for a in clay_pool if not _is_negative(a, negative)] or clay_pool
    explicit_style_note = any(
        k in f" {str(notes or '').lower()} "
        for k in ("vinyl", "toy", "cyberpunk", "neon 3d", "isometric", "glassmorphism", "glass", "frosted", "claymorphism", "clay")
    )
    active_clay_pool = _pick_series_clay_candidates(clay_pool, style_3d_family) if explicit_style_note else clay_pool
    clay_list: List[Optional[Dict[str, Any]]] = []
    used_clay: set = set()
    for i in range(n):
        scene_query = f"{_scene_query(i)} {style_hint_words}"
        role_hint = str(scene_roles[i] or "")
        if role_hint == "trap":
            scene_query = f"{scene_query} warning bug error"
        elif role_hint == "summary":
            scene_query = f"{scene_query} deploy rocket success"
        entry = _pick(
            active_clay_pool,
            topic_tokens(scene_query),
            rng,
            used_clay,
            scene_query,
            negative,
            category="clay_3d",
            strict_topic=False,
        ) or (active_clay_pool[i % len(active_clay_pool)] if active_clay_pool else None)
        clay_list.append(entry)

    sfx: List[str] = []

    def _sfx_for(role: str) -> str:
        key = "trap" if role == "trap" else ("hook" if role == "hook" else ("summary" if role == "summary" else "content"))
        pool = [s for s in _SFX_POOL[key] if s in _SFX_EXISTS]
        if not pool:
            return "whoosh"
        last = sfx[-1] if sfx else ""
        fresh = [cue for cue in pool if cue != last and cue not in sfx]
        choices = fresh or [cue for cue in pool if cue != last] or pool
        return choices[rng.randrange(len(choices))]

    for scene_role in scene_roles:
        sfx.append(_sfx_for(str(scene_role)))

    def _brief(a: Optional[Dict[str, Any]]) -> Optional[Dict[str, str]]:
        if not a:
            return None
        return {"asset_id": str(a.get("asset_id")), "path": str(a.get("path")), "category": str(a.get("category"))}

    return {
        "domain": domain,
        "seed": eff_seed,
        "palette_entry": _brief(palette_entry),
        "palette": palette,
        "background": _brief(background_entry),
        "backgrounds": [_brief(a) for a in backgrounds],
        "font": font,
        "it_hero_card": _brief(hero_card_entry),
        "icons": [_brief(a) for a in icons],
        "icons_by_scene": [[_brief(a) for a in group] for group in icons_by_scene],
        "captions_ui": [_brief(a) for a in captions],
        "motion": [_brief(a) for a in motion_list],
        "scene_visuals": [_brief(a) for a in scene_visuals],
        "transitions": [_brief(a) for a in transitions_list],
        "code_snippets": [_brief(a) for a in code_snippets_list],
        "charts_graphs": [_brief(a) for a in charts_graphs_list],
        "interactive_motions": [_brief(a) for a in interactive_motions],
        "brand_logos": [_brief(a) for a in brand_logos],
        "brand_badges": brand_badges,
        "extended_visuals": [_brief(a) for a in extended_visuals],
        "clay_3d": [_brief(a) for a in clay_list],
        "style_3d_family": style_3d_family,
        "sfx": sfx,
    }


def asset_summary(selection: Dict[str, Any]) -> str:
    """Short one-line summary of what was selected (for the UI/storyboard)."""
    parts: List[str] = []
    pal = selection.get("palette_entry")
    if pal:
        parts.append(f"palette {Path(pal['path']).stem}")
    bg = selection.get("background")
    if bg:
        parts.append(f"bg {Path(bg['path']).stem}")
    font = selection.get("font") or {}
    if font.get("name"):
        parts.append(f"font {font['name']}")
    motion = [m for m in (selection.get("motion") or []) if m]
    if motion:
        parts.append(f"motion {Path(motion[0]['path']).stem}")
    visual_categories = sorted({str(v.get("category")) for v in (selection.get("scene_visuals") or []) if v})
    if visual_categories:
        parts.append("scene visuals " + ", ".join(visual_categories[:4]))
    return " · ".join(parts)
