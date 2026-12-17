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
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / "assets" / "repository_cache"
_ALLOWED = {".svg", ".png", ".jpg", ".jpeg", ".webp", ".glb", ".gltf", ".fbx", ".obj"}
_HERO_ALLOWED = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
_THREE_D_ALLOWED = {".glb", ".gltf", ".fbx", ".obj"}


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
    tokens = set(re.findall(r"[a-z0-9]+", raw))
    for key, aliases in _TOPIC_ALIASES.items():
        if key in raw or any(token in raw for token in aliases):
            tokens.update(aliases)
    return tokens


def _is_doc_path(path: str) -> bool:
    """True when an asset path marks a doc/demo/test/social asset, not artwork."""
    lower = str(path or "").lower()
    return any(hint in lower for hint in _DOC_PATH_HINTS)


def _is_model_path(item: Dict[str, str]) -> bool:
    """True when a repository candidate is a real 3D model file."""
    return Path(str(item.get("path") or "")).suffix.lower() in _THREE_D_ALLOWED or item.get("kind") == "3d"


def _asset_relevance(path: str, topic: str) -> tuple[int, int]:
    """Return (topic score, unrelated/doc penalty) from the asset path only.

    Topic words are matched as substrings so ``sql`` matches ``mysql``/
    ``postgresql`` artwork, and documentation/demo files are penalised so they
    never win over real product or diagram assets.
    """
    lower = str(path or "").lower()
    words = set(re.findall(r"[a-z0-9]+", lower))
    tokens = _topic_tokens(topic)
    positive = sum(1 for token in tokens if len(token) > 2 and token in lower)
    penalty = sum(1 for group in _UNRELATED_GROUPS.values() if words & group)
    if _is_doc_path(path):
        penalty += 3
    return positive, penalty


def choose_repository_asset(
    repo_url: str,
    topic: str,
    scene_index: int = 0,
    hero_only: bool = True,
    prefer_3d: bool = False,
    prefer_png: bool = False,
) -> Dict[str, Any]:
    """Choose and cache a stable repository asset based on repo + topic + scene.

    Repository-card mode can include real 3D model files. When ``prefer_3d`` is
    enabled, a supported model wins deterministic ties. ``prefer_png`` first
    narrows to topic-ranked PNG artwork when any PNG exists, with all existing
    SVG/image/3D choices retained as a fallback for repositories without PNGs.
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
    if prefer_png:
        png_candidates = [
            item for item in candidates
            if Path(str(item.get("path") or "")).suffix.lower() == ".png"
            and not _is_doc_path(str(item.get("path") or ""))
        ]
        if png_candidates:
            candidates = png_candidates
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
        scored.append((item, positive, penalty, brand_only))
    content = [row for row in scored if not row[3]]
    if content:
        scored = content
    best_positive = max(row[1] for row in scored)
    if best_positive > 0:
        # When the repository contains topic-named files, never select an
        # unrelated family merely because a hash landed on it.
        ranked = [row for row in scored if row[1] == best_positive]
    else:
        # Generic illustration repositories often have no Kafka/API filename.
        # Prefer neutral illustrations over obvious account/e-commerce artwork.
        lowest_penalty = min(row[2] for row in scored)
        ranked = [row for row in scored if row[2] == lowest_penalty]
        if prefer_3d:
            model_ranked = [row for row in ranked if _is_model_path(row[0])]
            if model_ranked:
                ranked = model_ranked
    # Keep both formats eligible for topic-specific matches, but make a model
    # win deterministic ties so 3D cards are actually exercised.
    ranked.sort(
        key=lambda row: (
            0 if prefer_3d and _is_model_path(row[0]) else 1,
            str(row[0].get("path") or "").lower(),
        )
    )
    digest = hashlib.sha256(f"{'|'.join(repositories)}|{str(topic).strip().lower()}|{int(scene_index)}".encode()).hexdigest()
    item = ranked[int(digest[:8], 16) % len(ranked)][0]
    try:
        local_path = _download_asset(item, str(item.get("repository_url") or repositories[0]))
    except Exception as exc:
        return {"repo_url": "|".join(repositories), "error": str(exc)[:240], "asset": None, "assets_found": len(candidates)}
    return {
        "repo_url": "|".join(repositories),
        "error": "",
        "asset": {
            **item,
            "local_path": local_path,
            "asset_kind": "3d" if Path(str(item.get("path") or "")).suffix.lower() in _THREE_D_ALLOWED or item.get("kind") == "3d" else "hero",
        },
        "assets_found": len(candidates),
    }
