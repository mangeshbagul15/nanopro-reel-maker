"""Repository-aware visual asset discovery for NanoPro v2.5.

Only public GitHub repositories are fetched. Files are cached under the local
assets cache so rendering remains deterministic and does not require a network
request for every video frame.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / "assets" / "repository_cache"
_RASTER_ALLOWED = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".apng", ".tif", ".tiff"}
_ALLOWED = _RASTER_ALLOWED | {".svg", ".glb", ".gltf", ".fbx", ".obj"}
_HERO_ALLOWED = _RASTER_ALLOWED | {".svg"}
_THREE_D_ALLOWED = {".glb", ".gltf", ".fbx", ".obj"}
_GENERIC_ASSET_TERMS = {
    "a", "an", "and", "app", "architecture", "asset", "card", "concept", "data",
    "diagram", "event", "flow", "image", "model", "node", "pipeline", "process",
    "real", "reel", "scene", "server", "system", "the", "visual", "workflow",
}


def normalize_github_repo(value: str) -> str:
    """Return a canonical public GitHub repository URL, or an empty string."""
    raw = str(value or "").strip().strip("`<>")
    if not raw:
        return ""
    if raw.startswith("git@github.com:"):
        raw = "https://github.com/" + raw.split(":", 1)[1]
    elif not raw.startswith(("http://", "https://")):
        raw = "https://github.com/" + raw
    parsed = urllib.parse.urlparse(raw)
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        return ""
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        return ""
    owner, repo = parts[0], re.sub(r"\.git$", "", parts[1])
    if not re.match(r"^[A-Za-z0-9_.-]+$", owner + repo):
        return ""
    return f"https://github.com/{owner}/{repo}"


def normalize_github_repos(value: Any) -> List[str]:
    """Normalize newline/comma/pipe separated public repository URLs."""
    if isinstance(value, (list, tuple, set)):
        raw_values = [str(item or "") for item in value]
    else:
        raw_values = re.split(r"[\n,|]+", str(value or ""))
    result: List[str] = []
    for raw in raw_values:
        canonical = normalize_github_repo(raw)
        if canonical and canonical not in result:
            result.append(canonical)
    return result


def _repo_parts(repo_url: str) -> Optional[tuple[str, str]]:
    canonical = normalize_github_repo(repo_url)
    if not canonical:
        return None
    parts = urllib.parse.urlparse(canonical).path.strip("/").split("/")
    return (parts[0], parts[1]) if len(parts) == 2 else None


def _json_get(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "NanoPro-Reel-Maker/2.5"})
    with urllib.request.urlopen(req, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def _cache_key(repo_url: str) -> str:
    return hashlib.sha256(normalize_github_repo(repo_url).encode()).hexdigest()[:20]


@lru_cache(maxsize=32)
def discover_repository_assets(repo_url: str, max_items: int = 120) -> Dict[str, Any]:
    """Discover repository visual files through the GitHub contents API."""
    canonical = normalize_github_repo(repo_url)
    parts = _repo_parts(canonical)
    if not parts:
        return {"repo_url": "", "assets": [], "error": "Enter a valid public GitHub repository URL."}
    owner, repo = parts
    try:
        repo_info = _json_get(f"https://api.github.com/repos/{owner}/{repo}")
        default_branch = str(repo_info.get("default_branch") or "main")
        tree = _json_get(f"https://api.github.com/repos/{owner}/{repo}/git/trees/{urllib.parse.quote(default_branch, safe='')}?recursive=1")
        assets: List[Dict[str, str]] = []
        for item in tree.get("tree", []) if isinstance(tree, dict) else []:
            path = str(item.get("path") or "")
            suffix = Path(path).suffix.lower()
            if item.get("type") == "blob" and suffix in _ALLOWED:
                assets.append({
                    "path": path,
                    "kind": "hero" if suffix in _HERO_ALLOWED else "3d",
                    "raw_url": f"https://raw.githubusercontent.com/{owner}/{repo}/{urllib.parse.quote(default_branch, safe='')}/{urllib.parse.quote(path, safe='/')}"
                })
            if len(assets) >= max_items:
                break
        return {"repo_url": canonical, "branch": default_branch, "assets": assets, "error": ""}
    except Exception as exc:  # network/rate limit/private repository
        return {"repo_url": canonical, "assets": [], "error": str(exc)[:240]}


def _download_asset(item: Dict[str, str], repo_url: str) -> str:
    key = hashlib.sha256((normalize_github_repo(repo_url) + "|" + item["path"]).encode()).hexdigest()[:24]
    suffix = Path(item["path"]).suffix.lower()
    target = CACHE_DIR / f"{key}{suffix}"
    if target.exists() and target.stat().st_size > 0:
        return str(target)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(item["raw_url"], headers={"User-Agent": "NanoPro-Reel-Maker/2.5"})
    with urllib.request.urlopen(req, timeout=12) as response:
        data = response.read(12 * 1024 * 1024 + 1)
    if len(data) > 12 * 1024 * 1024:
        raise ValueError("repository asset is larger than 12 MB")
    target.write_bytes(data)
    return str(target)


_TOPIC_ALIASES = {
    "kafka": {"kafka", "stream", "streaming", "event", "events", "message", "queue", "broker", "pipeline", "data", "server", "cluster"},
    "rabbitmq": {"rabbitmq", "rabbit", "queue", "message", "broker", "event", "stream"},
    "data engineering": {"data", "etl", "pipeline", "warehouse", "database", "stream", "event", "table", "server"},
    "sql": {"sql", "database", "query", "table", "schema", "server", "data"},
    # Database / SQL-Join topics must pull database, query and diagram artwork
    # rather than generic or brand illustrations.
    "database": {"sql", "database", "db", "query", "table", "schema", "join", "index", "rdbms", "warehouse", "datastore", "server", "data", "diagram"},
    "diagram": {"diagram", "flowchart", "flow", "graph", "node", "edge", "topology", "architecture", "pipeline", "model"},
    "api": {"api", "server", "request", "response", "code", "cloud", "integration"},
    "cloud": {"cloud", "server", "database", "network", "cluster", "storage"},
}
_UNRELATED_GROUPS = {
    "account": {"account", "profile", "user", "login", "customer", "crm"},
    "commerce": {"commerce", "ecommerce", "shopping", "shop", "cart", "payment", "marketing", "sale"},
}

# Repositories that are brand/logo collections. Their icons are valid artwork
# only when the topic itself names a brand or technology; they must never
# supply generic hero art for a database/SQL/pipeline topic.
_BRAND_REPO_HINTS = ("simple-icons", "skill-icons", "devicon", "logos", "brand", "svg-logos", "icon-pack")

# Path fragments that mark documentation, demo, test or social-preview assets
# rather than real product/diagram artwork.
_DOC_PATH_HINTS = (
    "docs/", "/doc/", ".vitepress/", "test", "example", "sample", "screenshot",
    "readme", "changelog", "fixture", ".github/", "/ci/", "ogimage", "og-template", "og_template",
)


def _topic_tokens(topic: str) -> set[str]:
    raw = str(topic or "").lower()
    raw_tokens = set(re.findall(r"[a-z0-9]+", raw))
    tokens = set(raw_tokens)
    for key, aliases in _TOPIC_ALIASES.items():
        key_tokens = set(re.findall(r"[a-z0-9]+", key))
        specific_aliases = aliases - _GENERIC_ASSET_TERMS
        if (key_tokens and key_tokens.issubset(raw_tokens)) or bool(raw_tokens & specific_aliases):
            tokens.update(aliases)
    return tokens


def _is_doc_path(path: str) -> bool:
    """True when an asset path marks a doc/demo/test/social asset, not artwork."""
    lower = str(path or "").lower()
    return any(hint in lower for hint in _DOC_PATH_HINTS)


def _is_model_path(item: Dict[str, str]) -> bool:
    """True when a repository candidate is a real 3D model file."""
    return Path(str(item.get("path") or "")).suffix.lower() in _THREE_D_ALLOWED or item.get("kind") == "3d"


def repository_asset_key(repository_url: str, path: str) -> str:
    """Return a stable per-repository key suitable for reel-level de-duplication."""
    normalized_path = "/".join(part for part in str(path or "").replace("\\", "/").split("/") if part)
    return f"{normalize_github_repo(repository_url).lower()}|{normalized_path.lower()}"


def build_scene_asset_query(scene: Dict[str, Any], topic: str = "") -> str:
    """Build a focused search query from one scene's semantic blueprint fields."""
    data = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    parts: List[str] = []
    for value in (
        data.get("semantic_visual_brief"),
        scene.get("semantic_visual_brief"),
        data.get("title"), scene.get("title"),
        data.get("subtitle"), scene.get("subtitle"),
        data.get("scene_intent"), scene.get("scene_intent"),
        data.get("visual_grammar"), scene.get("visual_grammar"),
    ):
        text = str(value or "").strip()
        if text:
            parts.append(text)
    blocks = data.get("blocks") or scene.get("blocks") or []
    if isinstance(blocks, (list, tuple)):
        for block in blocks[:6]:
            label = block.get("label") if isinstance(block, dict) else block
            if str(label or "").strip():
                parts.append(str(label).strip())
    flow = data.get("data_flow") if isinstance(data.get("data_flow"), dict) else {}
    nodes = flow.get("nodes") or data.get("nodes") or []
    if isinstance(nodes, (list, tuple)):
        for node in nodes[:6]:
            if isinstance(node, dict):
                parts.extend(str(node.get(key) or "").strip() for key in ("label", "payload", "role"))
    beats = scene.get("beats") or data.get("beats") or []
    if isinstance(beats, (list, tuple)):
        for beat in beats[:4]:
            if isinstance(beat, dict):
                parts.extend(str(beat.get(key) or "").strip() for key in ("callout_text", "visual_hint"))
    narration = str(scene.get("narration") or "").strip()
    if narration:
        parts.append(narration)
    if not parts and str(topic or "").strip():
        parts.append(str(topic).strip())
    seen: set[str] = set()
    unique = []
    for part in parts:
        normalized = re.sub(r"\s+", " ", part).strip()
        key = normalized.casefold()
        if normalized and key not in seen:
            seen.add(key)
            unique.append(normalized)
    return " | ".join(unique)[:900]


def _asset_relevance(path: str, topic: str) -> tuple[int, int]:
    """Return (topic score, penalty), requiring a real path-token match.

    Direct scene terms outweigh broad aliases. Substring matches are avoided so
    ``data`` cannot accidentally match ``database`` or ``sql`` match ``mysql``.
    """
    path_tokens = set(re.findall(r"[a-z0-9]+", str(path or "").lower()))
    raw_tokens = set(re.findall(r"[a-z0-9]+", str(topic or "").lower()))
    direct_tokens = raw_tokens - _GENERIC_ASSET_TERMS
    expanded_tokens = _topic_tokens(topic) - raw_tokens - _GENERIC_ASSET_TERMS
    direct_matches = direct_tokens & path_tokens
    alias_matches = expanded_tokens & path_tokens
    positive = 4 * len(direct_matches) + len(alias_matches)
    penalty = sum(1 for group in _UNRELATED_GROUPS.values() if path_tokens & group)
    if _is_doc_path(path):
        penalty += 3
    if path_tokens & {"logo", "logos", "avatar", "avatars", "brand", "branding", "social", "preview"}:
        penalty += 2
    return positive, penalty


def choose_repository_asset(
    repo_url: str,
    topic: str,
    scene_index: int = 0,
    hero_only: bool = True,
    prefer_3d: bool = False,
    prefer_png: bool = False,
    exclude_asset_keys: Optional[Iterable[str]] = None,
    max_assets: int = 1,
) -> Dict[str, Any]:
    """Choose and cache a stable repository asset based on repo + topic + scene.

    Repository-card mode can include real 3D model files. When ``prefer_3d`` is
    enabled, a supported model receives deterministic tie priority. ``prefer_png``
    is only a tie preference; it cannot override semantic relevance or remove
    an otherwise better-matched SVG/3D candidate.
    """
    repositories = normalize_github_repos(repo_url)
    if not repositories:
        return {"repo_url": "", "error": "Enter at least one valid public GitHub repository URL.", "asset": None, "assets_found": 0}
    discovered_all = [discover_repository_assets(repo) for repo in repositories]
    candidates = []
    for discovered in discovered_all:
        for asset in discovered.get("assets", []):
            if not hero_only or asset.get("kind") == "hero":
                candidates.append({**asset, "repository_url": discovered.get("repo_url") or ""})
    if not candidates:
        return {"repo_url": "|".join(repositories), "error": next((d.get("error") for d in discovered_all if d.get("error")), "No supported visual assets found."), "asset": None, "assets_found": 0}
    excluded = {str(key or "").strip().lower() for key in (exclude_asset_keys or ()) if str(key or "").strip()}
    if excluded:
        candidates = [
            item for item in candidates
            if repository_asset_key(str(item.get("repository_url") or ""), str(item.get("path") or "")) not in excluded
        ]
    if not candidates:
        return {"repo_url": "|".join(repositories), "error": "No unused repository visual assets remain for this reel.", "asset": None, "assets_found": 0}
    # Drop documentation/demo/test files first so real product or diagram
    # artwork is never beaten by a README/screenshot asset.
    doc_free = [item for item in candidates if not _is_doc_path(str(item.get("path") or ""))]
    if doc_free:
        candidates = doc_free
    scored = []
    for item in candidates:
        path = str(item.get("path") or "")
        positive, penalty = _asset_relevance(path, topic)
        repo_name = Path(str(item.get("repository_url") or "")).name.lower()
        brand_repo = any(hint in repo_name for hint in _BRAND_REPO_HINTS)
        # A logo/brand repository only helps when the topic names a brand;
        # otherwise its brand icons are unrelated artwork and must not win.
        brand_only = brand_repo and positive == 0
        icon_repo = any(hint in repo_name for hint in ("lucide", "simple-icons", "skill-icons", "tabler-icons", "heroicons", "icon-pack"))
        # Icon collections are useful as small node marks, not as a scene's main artwork.
        if icon_repo or Path(path).stem.lower().endswith(("-icon", "_icon")) or Path(path).stem.lower() in {"icon", "logo", "avatar", "brand"}:
            penalty += 4
        scored.append((item, positive, penalty, brand_only))
    content = [row for row in scored if not row[3]]
    if content:
        scored = content
    best_positive = max(row[1] for row in scored)
    # Do not turn a no-match into a random-looking stock image. Let the native
    # scene renderer handle the visual when the repositories have no strong fit.
    if best_positive < 4:
        return {
            "repo_url": "|".join(repositories),
            "error": "No confidently topic-matched repository artwork was found.",
            "asset": None,
            "assets_found": len(candidates),
            "relevance_score": best_positive,
        }
    relevant = [row for row in scored if row[1] >= 4]
    top_score = max(row[1] - row[2] for row in relevant)
    if top_score < 3:
        return {
            "repo_url": "|".join(repositories),
            "error": "The only topic-matched repository files are generic icons or preview artwork.",
            "asset": None,
            "assets_found": len(candidates),
            "relevance_score": best_positive,
        }
    # Allow a small relevance band for supporting art: one exact match remains
    # the hero, while up to two close semantic matches can add visual depth.
    # Weak or merely generic matches never enter the bundle.
    max_assets = max(1, min(4, int(max_assets or 1)))
    ranked = [row for row in relevant if row[1] - row[2] >= max(3, top_score - 2)]
    # Format and 3D preferences break ties only; they can never displace a
    # stronger scene-specific match or force a PNG over a relevant SVG.
    ranked.sort(
        key=lambda row: (
            0 if prefer_3d and _is_model_path(row[0]) else 1,
            0 if prefer_png and Path(str(row[0].get("path") or "")).suffix.lower() == ".png" else 1,
            str(row[0].get("path") or "").lower(),
            str(row[0].get("repository_url") or "").lower(),
        )
    )
    digest = hashlib.sha256(f"{'|'.join(repositories)}|{str(topic).strip().lower()}|{int(scene_index)}".encode()).hexdigest()
    # Rotate only among equally-scored candidates. Supporting art is then
    # selected for file-type and repository diversity, with stable ordering.
    best_rows = [row for row in ranked if row[1] - row[2] == top_score]
    offset = int(digest[:8], 16) % max(1, len(best_rows))
    ordered = best_rows[offset:] + best_rows[:offset]
    ordered.extend(row for row in ranked if row not in best_rows)
    # Keep the strongest semantic match as the visible hero. Diversity affects
    # supporting slots only, so an unrelated repository can never take over
    # the main frame merely because it has a different extension or origin.
    selected_rows = [ordered[0]] if ordered else []
    used_suffixes: set[str] = set()
    used_repositories: set[str] = set()
    if selected_rows:
        used_suffixes.add(Path(str(selected_rows[0][0].get("path") or "")).suffix.lower())
        used_repositories.add(str(selected_rows[0][0].get("repository_url") or "").lower())
    remaining = list(ordered)
    remaining = [row for row in remaining if row is not selected_rows[0]] if selected_rows else remaining
    while remaining and len(selected_rows) < max_assets:
        choice_index = min(
            range(len(remaining)),
            key=lambda index: (
                1 if str(remaining[index][0].get("repository_url") or "").lower() in used_repositories else 0,
                1 if Path(str(remaining[index][0].get("path") or "")).suffix.lower() in used_suffixes else 0,
                -(remaining[index][1] - remaining[index][2]),
                index,
            ),
        )
        row = remaining.pop(choice_index)
        selected_rows.append(row)
        used_suffixes.add(Path(str(row[0].get("path") or "")).suffix.lower())
        used_repositories.add(str(row[0].get("repository_url") or "").lower())

    selected_assets: List[Dict[str, Any]] = []
    download_errors: List[str] = []
    for row in selected_rows:
        item, positive, penalty, _ = row
        try:
            local_path = _download_asset(item, str(item.get("repository_url") or repositories[0]))
        except Exception as exc:
            download_errors.append(str(exc)[:120])
            continue
        selected_assets.append({
            **item,
            "local_path": local_path,
            "asset_key": repository_asset_key(str(item.get("repository_url") or ""), str(item.get("path") or "")),
            "asset_kind": "3d" if Path(str(item.get("path") or "")).suffix.lower() in _THREE_D_ALLOWED or item.get("kind") == "3d" else "hero",
            "relevance_score": positive,
            "adjusted_score": positive - penalty,
            "visual_role": "hero" if not selected_assets else "supporting",
        })
    if not selected_assets:
        return {"repo_url": "|".join(repositories), "error": (download_errors[0] if download_errors else "Matched repository assets could not be downloaded."), "asset": None, "assets": [], "assets_found": len(candidates), "relevance_score": best_positive}
    return {
        "repo_url": "|".join(repositories),
        "error": "",
        "asset": selected_assets[0],
        "assets": selected_assets,
        "assets_found": len(candidates),
        "relevance_score": best_positive,
    }
