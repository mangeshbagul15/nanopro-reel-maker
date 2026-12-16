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


def choose_repository_asset(repo_url: str, topic: str, scene_index: int = 0, hero_only: bool = True) -> Dict[str, Any]:
    """Choose and cache a stable repository asset based on repo + topic + scene."""
    discovered = discover_repository_assets(repo_url)
    candidates = [x for x in discovered.get("assets", []) if not hero_only or x.get("kind") == "hero"]
    if not candidates:
        return {"repo_url": discovered.get("repo_url", normalize_github_repo(repo_url)), "error": discovered.get("error") or "No supported visual assets found.", "asset": None, "assets_found": len(discovered.get("assets", []))}
    digest = hashlib.sha256(f"{normalize_github_repo(repo_url)}|{str(topic).strip().lower()}|{int(scene_index)}".encode()).hexdigest()
    item = candidates[int(digest[:8], 16) % len(candidates)]
    try:
        local_path = _download_asset(item, repo_url)
    except Exception as exc:
        return {"repo_url": discovered.get("repo_url", normalize_github_repo(repo_url)), "error": str(exc)[:240], "asset": None, "assets_found": len(candidates)}
    return {"repo_url": discovered.get("repo_url", normalize_github_repo(repo_url)), "error": "", "asset": {**item, "local_path": local_path}, "assets_found": len(candidates)}
