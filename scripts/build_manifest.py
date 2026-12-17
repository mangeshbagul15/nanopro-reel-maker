"""Zero-hardcode asset indexer for NanoPro Reel Maker.

Scans every file under ``assets/<category>/`` on disk and writes three manifests:

  * ``assets/manifest.json``          — full v3.0 manifest (schema documented below)
  * ``assets/manifest_compact.json``  — a tiny ``[id, cat, role, intent, tags]`` list
                                        meant for LLM prompts / pre-filtering.
  * ``assets/manifest_selector.json`` — a bounded, evenly sampled runtime index
                                        for fast topic/layout-based asset selection.

Nothing about any *topic* is hardcoded: ``asset_id``, ``semantic_tags`` and
``intent`` are all derived from the file name (plus, for theme palettes, the
palette JSON's own ``name``/colours). This keeps the index reproducible after
any new asset is dropped into a folder — just re-run the script.

Manifest v3.0 asset schema::

    {
      "asset_id": "icons_0001_lucide_git_branch",
      "category": "icons",
      "path": "icons_cache/lucide_git-branch.svg",
      "role": "node",
      "layer_fit": [2, 4],
      "intent": "neutral",
      "semantic_tags": ["lucide", "git", "branch"],
      "render" | "audio" | "typo" | "colors": { ... }   # category specific
    }

Run::

    python3 scripts/build_manifest.py
    python3 scripts/build_manifest.py --role ui_overlay --intent alert --layer 5 --limit 8
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"

# category -> scanning config. ``dirs`` lets one category span multiple folders
# (icons live in both ``icons/`` for the avatar PNGs and ``icons_cache/`` for the
# Iconify SVGs).
CATEGORIES: dict[str, dict] = {
    "icons": {"role": "node", "layers": [2, 4], "exts": {".png", ".svg", ".webp"}, "dirs": ["icons", "icons_cache"]},
    "3d_motion": {"role": "motion_fx", "layers": [3], "exts": {".svg", ".png", ".webp", ".mp4", ".mov", ".webm"}, "dirs": ["3d_motion", "reference_etl"]},
    "sfx": {"role": "sfx", "layers": [3], "exts": {".wav", ".mp3", ".ogg"}, "dirs": ["sfx"]},
    "fonts": {"role": "typography", "layers": [4, 5], "exts": {".ttf", ".otf", ".woff2"}, "dirs": ["fonts"]},
    "theme_palettes": {"role": "palette", "layers": [1, 2, 3, 4, 5], "exts": {".json"}, "dirs": ["theme_palettes"]},
    "captions_ui": {"role": "ui_overlay", "layers": [4, 5], "exts": {".svg", ".png", ".webp"}, "dirs": ["captions_ui"]},
    "backgrounds": {"role": "bg_ambient", "layers": [1], "exts": {".svg", ".png", ".jpg", ".jpeg", ".webp", ".mp4"}, "dirs": ["backgrounds"]},
    "clay_3d": {"role": "node", "layers": [4], "exts": {".png"}, "dirs": ["clay_3d"]},
}

# Min assets we expect per core category (fonts stay at 500). Used for the
# post-scan sanity warnings below.
CORE_EXPECTED: dict[str, int] = {
    "icons": 3000, "3d_motion": 3000, "sfx": 3000, "fonts": 500,
    "theme_palettes": 3000, "captions_ui": 3000, "backgrounds": 3000,
}

# The deployed selector is intentionally smaller than the canonical manifest,
# but a 16-item slice is too shallow for most of the 270 categories and makes
# different topics compete for the same handful of visuals. Keep a bounded,
# evenly sampled index with deeper pools for categories used in every scene.
RUNTIME_SELECTOR_CAPS: dict[str, int] = {
    "3d_motion": 1536, "backgrounds": 1536, "captions_ui": 1536,
    "fonts": 500, "icons": 2048, "theme_palettes": 1536,
    "flow_nodes_edges": 512, "timelines": 512, "comparison_matrices": 512,
    "screen_recordings": 512, "takeaway_summaries": 512, "mindmaps": 512,
    "heatmaps": 512, "roadmaps": 512, "infographics": 512,
    "code_snippets": 512, "charts_graphs": 512, "transitions": 768, "clay_3d": 64,
    "interactive_process_motion": 384, "data_storytelling_motion": 384, "micro_interactions_motion": 384,
    "logos_brands": 256, "cloud_providers": 256,
    "it_hero_cards": 64,
    "file_transfer_streams": 256, "warehouse_star_schemas": 256, "sql_execution_plans": 256,
    "python_execution_traces": 256, "audit_compliance_seals": 256, "zero_trust_gates": 256,
    "bi_drilldown_cards": 256, "interactive_alert_popups": 256, "etl_pipeline_stages": 256,
    "emoji_reaction_stickers": 256,
    "laptop_web_demos": 256, "viewport_scroll_frames": 256,
    "callout_annotations": 256, "interactive_cursor_buttons": 256,
    "before_after_slider_cards": 256, "marker_callout_draws": 256, "bento_tile_grids": 256,
    "kinetic_helix_tunnels": 256, "browser_highlighter_demos": 256, "extrude_typography_stats": 256,
    "claude_ai_agents": 256, "database_cylinders_3d": 256, "server_rack_clusters": 256,
    "network_vpc_tunnels": 256, "mobile_app_devices": 256, "git_branch_workflows": 256,
    "chat_bubbles": 256, "speech_bubbles": 256, "pull_request_cards": 256,
    "mcq_templates": 256, "poll_cards": 256, "flashcards": 256,
    "prompt_cards": 256, "kpi_cards": 256, "glassmorphism_cards": 256,
    "executive_scorecards": 256, "notification_popups": 256, "modal_dialogs": 256,
    "iam_access_cards": 256, "api_schemas": 256, "rest_endpoints": 256,
    "scoreboards": 256, "interview_scorecards": 256,
}

# The extended library (transitions, overlays, charts, mockups, quiz, cloud /
# db / ai visuals, maps, procedural …) is described as pure data in
# ``scripts/library_registry.py``. Merge its scanning config here so every extra
# category is indexed by the *same* filename-driven pipeline as the core seven —
# no per-category code, just data.
try:
    from library_registry import category_config as _library_category_config

    CATEGORIES.update(_library_category_config())
except Exception as _exc:  # pragma: no cover - standalone/degraded runs
    print(f"[manifest] WARNING: extended library categories unavailable: {_exc}")

# files that live inside an asset folder but must never be indexed
SKIP_NAMES = {"generate_sfx.py", "manifest.json", "manifest_compact.json", ".ds_store"}

ALERT_WORDS = {"alert", "warning", "warn", "trap", "error", "fail", "crash", "drift",
               "corrupt", "spike", "deadlock", "danger", "red", "crimson"}
SUCCESS_WORDS = {"success", "valid", "shield", "check", "pass", "healthy", "clean",
                 "done", "green", "emerald", "lime", "teal"}
WARNING_WORDS = {"caution", "amber", "gold", "orange", "yellow"}

# leading generator tokens some builders prepend to file names (icon_0001_...).
# The trailing ``(?![a-z])`` guards real category slugs that merely *begin* with
# one of these tokens (e.g. ``bgm`` must not lose its ``bg``, ``font_pairings``
# keeps ``font``) so the filename-derived tags stay faithful.
NAME_PREFIX = re.compile(r"^(?:icon|fx|sfx|font|palette|ui|bg)(?![a-z])_?\d*_?")


def infer_intent(tokens: list[str]) -> str:
    token_set = set(tokens)
    if token_set & ALERT_WORDS:
        return "alert"
    if token_set & SUCCESS_WORDS:
        return "success"
    if token_set & WARNING_WORDS:
        return "warning"
    return "neutral"


def extract_tags(stem: str) -> list[str]:
    clean = NAME_PREFIX.sub("", stem.lower())
    parts = [p for p in re.split(r"[^a-z0-9]+", clean) if len(p) > 1]
    seen = list(dict.fromkeys(parts))[:8]
    return seen or ["general"]


def _palette_extra(stem: str) -> tuple[list[str], dict | None]:
    """Read a palette JSON for richer tags + the ``colors`` block."""
    path = ASSETS_DIR / "theme_palettes" / f"{stem}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return [], None
    extra = [t for t in re.split(r"[^a-z0-9]+", str(data.get("name", "")).lower()) if len(t) > 1]
    colors = {
        "bg": data.get("base"),
        "surface": data.get("surface"),
        "primary": data.get("primary"),
        "secondary": data.get("secondary"),
        "success": data.get("success"),
        "alert": data.get("warning") or data.get("danger"),
        "text": data.get("text"),
    }
    return extra, {k: v for k, v in colors.items() if v}


def _font_style(tags: list[str]) -> str:
    if {"mono", "code"} & set(tags):
        return "code"
    if {"display", "poster", "script", "handwritten", "heading"} & set(tags):
        return "display"
    return "body"


def _category_block(cat: str, stem: str, tags: list[str], intent: str) -> dict:
    if cat in {"icons", "3d_motion", "captions_ui", "backgrounds"}:
        return {"render": {
            "anchor": "top_left" if cat == "backgrounds" else "center",
            "scale": 1.0,
            "blend": "screen" if cat == "3d_motion" else "normal",
            "safe_zone": cat != "backgrounds",
        }}
    if cat == "sfx":
        return {"audio": {"gain_db": -8.0 if intent == "alert" else -6.0, "duck_vo": intent == "alert"}}
    if cat == "fonts":
        return {"typo": {"style": _font_style(tags), "supports_devanagari": "devanagari" in stem.lower()}}
    return {}


def _sample_dark_backgrounds(candidates: list[dict], limit: int) -> list[dict]:
    """Sample dark #0B1220 backgrounds evenly across all visual pattern families and colors."""
    dark = [
        a for a in candidates
        if "light_grid" not in str(a.get("path") or "").lower()
    ]
    if len(dark) <= limit:
        return dark[:limit]
    buckets: dict[str, list[dict]] = {}
    order: list[str] = []
    for a in dark:
        stem = Path(str(a.get("path") or "")).stem.lower()
        parts = stem.split("_")
        fam = parts[0] if parts[0] == "blueprint" else "_".join(parts[:2])
        if fam not in buckets:
            buckets[fam] = []
            order.append(fam)
        buckets[fam].append(a)
    per_fam = max(1, limit // max(1, len(order)))
    sampled_buckets: dict[str, list[dict]] = {}
    for fam in order:
        items = buckets[fam]
        take = min(len(items), per_fam + 4)
        if len(items) > take > 1:
            sampled_buckets[fam] = [items[round(i * (len(items) - 1) / (take - 1))] for i in range(take)]
        else:
            sampled_buckets[fam] = list(items)
    out: list[dict] = []
    while len(out) < limit:
        progressed = False
        for fam in order:
            if len(out) >= limit:
                break
            bkt = sampled_buckets[fam]
            if bkt:
                out.append(bkt.pop(0))
                progressed = True
        if not progressed:
            break
    return out[:limit]


def _select_runtime_slice(assets_list: list[dict]) -> list[dict]:
    assets_by_category: dict[str, list[dict]] = {}
    for asset in assets_list:
        assets_by_category.setdefault(str(asset.get("category") or ""), []).append(asset)
    selector_assets: list[dict] = []
    # Keep core + primary layout categories at their tuned caps, AND include balanced
    # samples across ALL remaining categories (all 241 total) so Asset Mapper &
    # extended visual matching can preview and use the entire catalog.
    all_caps: dict[str, int] = dict(RUNTIME_SELECTOR_CAPS)
    for cat in assets_by_category:
        if cat not in all_caps:
            # Give every registered category enough candidates to avoid the
            # same tiny shortlist appearing in unrelated technical reels.
            all_caps[cat] = 64
    for category, limit in all_caps.items():
        candidates = assets_by_category.get(category, [])
        if category == "backgrounds":
            selected = _sample_dark_backgrounds(candidates, limit)
        elif category == "icons":
            # Always keep recognizable brand SVGs (Iconify logos/simple-icons/devicon)
            # inside the selector slice alongside general process/UI icons.
            brands = [
                a for a in candidates
                if any(tok in str(a.get("path") or "").lower() for tok in ("logos_", "simple-icons", "devicon"))
            ]
            other = [a for a in candidates if a not in brands]
            take_b = brands[: min(len(brands), max(limit // 2, 420))]
            rem = max(0, limit - len(take_b))
            if len(other) > rem > 1:
                take_o = [other[round(i * (len(other) - 1) / (rem - 1))] for i in range(rem)]
            else:
                take_o = other[:rem]
            selected = take_b + take_o
        elif category in {"3d_motion", "captions_ui", "fonts", "theme_palettes"}:
            selected = candidates[:limit]
        elif len(candidates) > limit > 1:
            selected = [candidates[round(i * (len(candidates) - 1) / (limit - 1))] for i in range(limit)]
        else:
            selected = candidates[:limit]
        selector_assets.extend(selected)
    return selector_assets


def build_manifests() -> dict:
    assets_list: list[dict] = []
    compact_list: list[dict] = []

    for cat, cfg in CATEGORIES.items():
        files: list[Path] = []
        for sub in cfg["dirs"]:
            folder = ASSETS_DIR / sub
            if folder.exists():
                files.extend(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in cfg["exts"])
        files = sorted({p.resolve() for p in files})

        for idx, file_path in enumerate(files, start=1):
            if file_path.name.lower() in SKIP_NAMES:
                continue
            rel_path = file_path.relative_to(ASSETS_DIR).as_posix()
            stem = file_path.stem
            tags = extract_tags(stem)
            intent = infer_intent(tags)
            block: dict = {}

            if cat == "theme_palettes":
                extra, colors = _palette_extra(stem)
                if extra:
                    tags = list(dict.fromkeys(tags + extra))[:8]
                    intent = infer_intent(tags)
                if colors:
                    block["colors"] = colors
            else:
                block = _category_block(cat, stem, tags, intent)

            stem_short = re.sub(r'[^a-z0-9]+', '_', stem.lower()).strip('_')[:24].rstrip('_')
            asset_id = f"{cat}_{idx:04d}_{stem_short}" if stem_short else f"{cat}_{idx:04d}"
            entry = {
                "asset_id": asset_id,
                "category": cat,
                "path": rel_path,
                "role": cfg["role"],
                "layer_fit": cfg["layers"],
                "intent": intent,
                "semantic_tags": tags,
            }
            entry.update(block)
            assets_list.append(entry)
            compact_list.append({"id": asset_id, "cat": cat, "role": cfg["role"], "intent": intent, "tags": tags})

    counts: dict[str, int] = {}
    for a in assets_list:
        counts[a["category"]] = counts.get(a["category"], 0) + 1

    full_manifest = {
        "manifest_version": "3.0",
        "project": "NanoPro Reel Maker",
        "handle": "@MangeshDataAI",
        "base_dir": "assets/",
        "total_assets_target": max(120000, len(assets_list)),
        "per_category_capacity": 3000,
        "total_indexed": len(assets_list),
        "selection_policy": {
            "hardcode_topics": False,
            "match_strategy": "role_plus_intent_plus_semantic_tags",
            "max_candidates_per_slot": 8,
            "avoid_repeat_within_reel": True,
            "fallback_order": ["role_default", "category_first_active", "system_safe_default"],
        },
        "defaults": {
            "icons": "icon_default_node",
            "3d_motion": "fx_default_stream",
            "sfx": "sfx_default_pop",
            "fonts": "font_default_ui",
            "theme_palettes": "palette_default_dark_neon",
            "captions_ui": "ui_default_pill",
            "backgrounds": "bg_default_dark_grid",
        },
        "categories": {
            cat: {
                "count_expected": counts.get(cat, CORE_EXPECTED.get(cat, 300)),
                "default_role": cfg["role"],
                "default_layers": cfg["layers"],
                "visual_style": "3d_obsidian_clay",
            }
            for cat, cfg in CATEGORIES.items()
        },
        "assets": assets_list,
    }

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "manifest.json").write_text(
        json.dumps(full_manifest, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    (ASSETS_DIR / "manifest_compact.json").write_text(
        json.dumps(compact_list, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")

    selector_assets = _select_runtime_slice(assets_list)
    selector_manifest = {
        "manifest_version": full_manifest["manifest_version"],
        "total_indexed": full_manifest["total_indexed"],
        "categories": dict(full_manifest["categories"]),
        "assets": selector_assets,
    }
    selector_json = json.dumps(selector_manifest, separators=(",", ":"), ensure_ascii=False) + "\n"
    (ASSETS_DIR / "manifest_selector.json").write_text(selector_json, encoding="utf-8")
    (ASSETS_DIR / "manifest_runtime.json").write_text(selector_json, encoding="utf-8")

    print(f"[manifest] indexed {len(assets_list)} assets across {len(counts)} categories")
    for cat in CATEGORIES:
        want = CORE_EXPECTED.get(cat, 1)
        if counts.get(cat, 0) < want:
            print(f"[manifest] WARNING: {cat} has {counts.get(cat, 0)} (<{want})")
    return full_manifest


def _diversify(ranked: list[dict], limit: int) -> list[dict]:
    """Round-robin a score-ranked list across ``intent`` buckets.

    Keeps a shortlist varied: no single ``intent`` can fill every slot, so a
    slot gets a spread of candidates instead of several near-identical picks.
    Topic-agnostic — it only reads the asset's own ``intent`` field.
    """
    buckets: dict[str, list[dict]] = {}
    order: list[str] = []
    for a in ranked:
        key = str(a.get("intent") or "")
        if key not in buckets:
            buckets[key] = []
            order.append(key)
        buckets[key].append(a)
    out: list[dict] = []
    while len(out) < limit:
        progressed = False
        for key in order:
            if len(out) >= limit:
                break
            bucket = buckets[key]
            if bucket:
                out.append(bucket.pop(0))
                progressed = True
        if not progressed:
            break
    return out


def prefilter(
    assets: list[dict],
    *,
    role: str | None = None,
    category: str | None = None,
    intent: str | None = None,
    layer: int | None = None,
    search: str | None = None,
    limit: int = 8,
) -> list[dict]:
    """Return at most ``limit`` candidates for a single slot.

    This is the "give the model a clean shortlist, not the whole library" step:
    filter by role / category / intent / layer, rank by how many ``search``
    tokens appear in the asset's ``semantic_tags``, drop duplicate ``asset_id``s,
    then round-robin the ranked list across ``intent`` so the shortlist stays
    diverse instead of repeating near-identical items.
    """
    want = [t for t in re.split(r"[^a-z0-9]+", (search or "").lower()) if t]
    scored: list[tuple[int, dict]] = []
    seen_ids: set = set()
    for a in assets:
        if role and a.get("role") != role:
            continue
        if category and a.get("category") != category:
            continue
        if intent and a.get("intent") != intent:
            continue
        if layer is not None and layer not in a.get("layer_fit", []):
            continue
        aid = a.get("asset_id")
        if aid in seen_ids:
            continue
        seen_ids.add(aid)
        score = sum(1 for t in want if t in a.get("semantic_tags", []))
        if want and score == 0:
            continue
        scored.append((score, a))
    scored.sort(key=lambda s: -s[0])
    ranked = [a for _, a in scored]
    # No query tokens -> keep pure deterministic order; with tokens -> diversify
    # so the shortlist is not dominated by one intent.
    return ranked[:limit] if not want else _diversify(ranked, limit)


def _cli() -> None:
    ap = argparse.ArgumentParser(description="Index assets/ into manifest.json (v3.0) + manifest_compact.json")
    ap.add_argument("--role")
    ap.add_argument("--category")
    ap.add_argument("--intent")
    ap.add_argument("--layer", type=int)
    ap.add_argument("--search")
    ap.add_argument("--limit", type=int, default=8)
    args = ap.parse_args()

    manifest = build_manifests()
    if any([args.role, args.category, args.intent, args.layer is not None, args.search]):
        picks = prefilter(manifest["assets"], role=args.role, category=args.category, intent=args.intent,
                          layer=args.layer, search=args.search, limit=args.limit)
        print(json.dumps([{"id": p["asset_id"], "role": p["role"], "intent": p["intent"],
                           "tags": p["semantic_tags"]} for p in picks], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    _cli()
