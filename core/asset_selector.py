"""Deterministic, manifest-driven asset selection for the New NanoPro flow.

Every reel is planned from the topic alone: the selector reads
``assets/manifest.json`` (the 3500-asset index) and chooses a palette,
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
from typing import Any, Dict, List, Optional, Sequence

from core import asset_embed

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
MANIFEST_PATH = ASSETS_DIR / "manifest.json"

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
# which slice of the 3500 assets best fits it.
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
    "pipeline": ["stream", "beams", "chevrons", "particles", "circuit", "radar"],
    "timeline": ["scanline", "equalizer", "waves", "stream"],
    "radar": ["radar", "orbit", "rings", "pulseborder"],
    "hub": ["orbit", "mesh", "particles", "rings"],
    "layers": ["isogrid", "hexgrid", "mesh", "chevrons"],
    "compare": ["bokeh", "starlines", "gradwave", "confetti"],
}
_ROLE_CAPTION: Dict[str, List[str]] = {
    "hook": ["highlight", "follow", "number", "pro", "subscribe"],
    "content": ["caption", "lower", "checklist", "kpi", "step", "progress", "quote"],
    "summary": ["save", "subscribe", "rating", "pro", "follow"],
    "trap": ["warning", "error", "trap"],
}
# Curated, readable display fonts (all present in assets/fonts). Chosen by topic
# seed so the same topic keeps one consistent typeface across its scenes.
_FONT_POOL = (
    "Poppins", "Lato", "Montserrat", "Roboto", "Oswald", "Anton", "Rubik",
    "Nunito", "Manrope", "SpaceGrotesk", "OpenSans", "Raleway", "WorkSans",
    "Barlow", "Inter", "Cabin", "Sora", "Outfit", "Mulish", "Karla", "Urbanist",
)
_FONT_BOLD_FALLBACK = "fonts/DejaVuSans-Bold.ttf"
_FONT_REG_FALLBACK = "fonts/DejaVuSans.ttf"
# Curated real SFX (excludes the generated tone_sine/tone_square test tones).
_SFX_POOL = {
    "hook": ["riser", "impact_boom", "whoosh_hard", "swoosh_up", "sub_boom", "laser"],
    "content": ["ui_tick", "key_tick", "pop_snap", "whoosh_soft", "ui_click", "swipe", "notification"],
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


@lru_cache(maxsize=1)
def load_manifest() -> Dict[str, Any]:
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("assets"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"assets": [], "defaults": {}, "categories": {}}


@lru_cache(maxsize=1)
def _indexed() -> Dict[str, List[Dict[str, Any]]]:
    """Group manifest assets by category once (filtering unsafe ids)."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for a in load_manifest().get("assets", []):
        blob = f"{a.get('asset_id', '')} {a.get('path', '')}".lower()
        if any(m in blob for m in _BLOCKED_MARKERS):
            continue
        cat = str(a.get("category") or "")
        out.setdefault(cat, []).append(a)
    return out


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


def _seed(topic: str, domain: str) -> int:
    digest = hashlib.sha256(f"{domain}|{topic}".encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


_EMBEDDER: Optional[asset_embed.AssetEmbedder] = None


def _embedder() -> asset_embed.AssetEmbedder:
    """Lazily build (once) the vector index over every manifest asset."""
    global _EMBEDDER
    if _EMBEDDER is None:
        items = [
            (a.get("asset_id"), asset_embed.asset_text(a))
            for assets in _indexed().values()
            for a in assets
        ]
        _EMBEDDER = asset_embed.AssetEmbedder(items)
    return _EMBEDDER


def _pick(candidates: List[Dict[str, Any]], tokens: Sequence[str], rng: random.Random, used: set, query: str = "", negative: set = frozenset()) -> Optional[Dict[str, Any]]:
    """Pick a candidate by meaning, then deterministically break near-ties.

    When ``query`` is given the candidates are ranked by embedding cosine
    similarity (nearest neighbours first); otherwise the legacy exact-token
    scoring is used. ``negative`` holds terms the creator forbade, which are
    filtered out first. In both modes the topic-seeded ``rng`` chooses among the
    top matches so results stay deterministic per topic yet still varied.
    """
    if not candidates:
        return None
    if negative:
        candidates = [a for a in candidates if not _is_negative(a, negative)] or candidates
    if str(query).strip():
        sims = _embedder().similarities(query, [a.get("asset_id") for a in candidates])
        if sims:
            ranked = sorted(candidates, key=lambda a: sims.get(a.get("asset_id"), -1.0), reverse=True)
            pool = ranked[: min(len(ranked), 6)]
            fresh = [a for a in pool if a.get("asset_id") not in used] or pool
            choice = fresh[rng.randrange(len(fresh))]
            used.add(choice.get("asset_id"))
            return choice
    # Fallback: rank by semantic-tag token hits.
    scored = []
    for a in candidates:
        tags = set(a.get("semantic_tags", []))
        score = sum(1 for t in tokens if t in tags)
        scored.append((score, a))
    top_score = max(s for s, _ in scored)
    pool = [a for s, a in scored if s == top_score] or [a for _, a in scored]
    fresh = [a for a in pool if a.get("asset_id") not in used] or pool
    choice = fresh[rng.randrange(len(fresh))]
    used.add(choice.get("asset_id"))
    return choice


def _filter(cat: str, *, colors: Sequence[str] = (), family: Sequence[str] = (), layer: Optional[int] = None) -> List[Dict[str, Any]]:
    items = _indexed().get(cat, [])
    result = []
    for a in items:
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
    pool = [f for f in fonts if any(name.lower() in str(f.get("path", "")).lower() for name in _FONT_POOL)]
    regular = _pick(pool, (), rng, set()) if pool else _pick(fonts, (), rng, set())
    reg_path = regular.get("path") if regular else _FONT_REG_FALLBACK
    stem = Path(str(reg_path)).name.split("-")[0].split("_")[0]
    bolds = [f for f in fonts if "bold" in str(f.get("path", "")).lower()]
    bold_path = _FONT_BOLD_FALLBACK
    for f in bolds:
        if stem.lower() in str(f.get("path", "")).lower():
            bold_path = f["path"]
            break
    return {"path": str(reg_path), "bold_path": str(bold_path), "name": stem}


def select_reel_assets(topic: str, domain: str, scene_count: int, roles: Sequence[str] = (), notes: str = "") -> Dict[str, Any]:
    """Choose the palette/background/icons/motion/captions/font/SFX for a topic.

    ``roles`` are the per-scene narrative roles (hook/content/summary/trap) used
    to pick a fitting caption component and SFX cue per scene.

    ``notes`` is the creator's free-text direction ("radar nako, particle hav",
    "green palette") and is folded into the same embedding query as the topic, so
    those preferences are matched by meaning. Simple negation ("radar nako",
    "no particles", "avoid minimal") is parsed out: the forbidden term is removed
    from the query and matching assets are excluded. The RNG seed stays keyed to
    the topic alone, so notes only re-rank candidates — they never scramble the reel.
    """
    domain = domain if domain in _DOMAIN_COLORS else "general"
    tokens = topic_tokens(topic)
    negative = _negative_terms(notes)
    notes_clean = " ".join(w for w in _WORD_RE.findall(str(notes or "").lower()) if w not in negative)
    query = f"{topic} {notes_clean}".strip()
    rng = random.Random(_seed(topic, domain))
    used: set = set()
    colors = _DOMAIN_COLORS[domain]
    n = max(1, int(scene_count))

    # Palettes: the New flow's canvas assumes a dark stage, so prefer dark-base
    # palettes within the domain colour family before widening to any palette.
    palette_candidates = _filter("theme_palettes", colors=colors) or _filter("theme_palettes")
    dark_palettes = [a for a in palette_candidates if _palette_is_dark(a)]
    palette_entry = _pick(dark_palettes or palette_candidates, tokens, rng, used, query, negative)
    palette = _palette_colors(palette_entry)

    background_entry = _pick(_filter("backgrounds", colors=colors, family=_DOMAIN_BG_SHAPES[domain]), tokens, rng, used, query, negative) \
        or _pick(_filter("backgrounds", colors=colors), tokens, rng, used, query, negative) \
        or _pick(_filter("backgrounds"), tokens, rng, used, query, negative)

    font = _font_entry(_indexed().get("fonts", []), rng)

    # Icons: nearest-neighbour shortlist by embedding, filled best-first so the
    # most relevant icons for the topic come first (name/tag words included).
    icon_pool = _indexed().get("icons", [])
    if negative:
        icon_pool = [a for a in icon_pool if not _is_negative(a, negative)]
    if str(query).strip():
        icon_sims = _embedder().similarities(query, [a.get("asset_id") for a in icon_pool])
        icon_pool = sorted(icon_pool, key=lambda a: icon_sims.get(a.get("asset_id"), -1.0), reverse=True)
    icons: List[Dict[str, Any]] = []
    for a in icon_pool:
        if len(icons) >= n * 4:
            break
        if a.get("asset_id") in used:
            continue
        used.add(a.get("asset_id"))
        icons.append(a)

    def _caption_for(role: str) -> Optional[Dict[str, Any]]:
        key = "trap" if role == "trap" else ("hook" if role == "hook" else ("summary" if role == "summary" else "content"))
        return _pick(_filter("captions_ui", colors=colors, family=_ROLE_CAPTION[key]), tokens, rng, used, query, negative) \
            or _pick(_filter("captions_ui", colors=colors), tokens, rng, used, query, negative)

    scene_roles = list(roles) or ["content"] * n
    captions: List[Optional[Dict[str, Any]]] = [_caption_for(str(r)) for r in scene_roles]

    # 3D motion: one overlay per scene, matched to that scene's archetype.
    motion_list: List[Optional[Dict[str, Any]]] = []
    for i in range(n):
        fam = _ARCHETYPE_MOTION.get(str(scene_roles[i]) if str(scene_roles[i]) in _ARCHETYPE_MOTION else "pipeline", _ARCHETYPE_MOTION["pipeline"])
        motion_list.append(
            _pick(_filter("3d_motion", colors=colors, family=fam), tokens, rng, used, query, negative)
            or _pick(_filter("3d_motion", colors=colors), tokens, rng, used, query, negative)
        )

    def _sfx_for(role: str) -> str:
        key = "trap" if role == "trap" else ("hook" if role == "hook" else ("summary" if role == "summary" else "content"))
        pool = [s for s in _SFX_POOL[key] if s in _SFX_EXISTS]
        return pool[rng.randrange(len(pool))] if pool else "whoosh"

    sfx = [_sfx_for(str(r)) for r in scene_roles]

    def _brief(a: Optional[Dict[str, Any]]) -> Optional[Dict[str, str]]:
        if not a:
            return None
        return {"asset_id": str(a.get("asset_id")), "path": str(a.get("path")), "category": str(a.get("category"))}

    return {
        "domain": domain,
        "seed": _seed(topic, domain),
        "palette_entry": _brief(palette_entry),
        "palette": palette,
        "background": _brief(background_entry),
        "font": font,
        "icons": [_brief(a) for a in icons],
        "captions_ui": [_brief(a) for a in captions],
        "motion": [_brief(a) for a in motion_list],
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
    return " · ".join(parts)
