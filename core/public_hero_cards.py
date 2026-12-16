"""Opt-in public GitHub card sources for NanoPro.

The canonical NanoPro asset manifest is intentionally untouched. This registry
contains only vendored, MIT-licensed public sources used by the Hero Card layer.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
PUBLIC_DIR = ASSETS_DIR / "public_hero_cards"
FLOWBITE_DIR = PUBLIC_DIR / "flowbite"
TABLER_DIR = PUBLIC_DIR / "tabler"

PUBLIC_HERO_CARDS: List[Dict[str, str]] = [
    {"id": "public_authentication", "label": "Authentication", "file": "authentication-form-fields-dark.svg"},
    {"id": "public_analytics", "label": "Analytics", "file": "employees-working-charts-dark.svg"},
    {"id": "public_server", "label": "Server Reliability", "file": "laptop-server-error-dark.svg"},
    {"id": "public_metrics", "label": "Metrics", "file": "man-clock-shopping-charts-dark.svg"},
    {"id": "public_security", "label": "Security", "file": "password-lock-key-dark.svg"},
    {"id": "public_mobile", "label": "Mobile Product", "file": "smartphone-charts-dark.svg"},
]

TABLER_ICONS: Dict[str, str] = {
    "api": "api.svg", "github": "brand-github.svg", "metrics": "chart-bar.svg",
    "cloud": "cloud.svg", "database": "database.svg", "pipeline": "git-branch.svg",
    "server": "server.svg", "security": "shield-lock.svg", "timeline": "timeline.svg",
}

PUBLIC_ICON_SOURCES: Dict[str, Dict[str, object]] = {
    "tabler": {"license": "MIT", "source": "https://github.com/tabler/tabler-icons", "dir": TABLER_DIR, "files": TABLER_ICONS},
    "heroicons": {"license": "MIT", "source": "https://github.com/tailwindlabs/heroicons", "dir": PUBLIC_DIR / "heroicons", "files": {"cloud": "cloud.svg", "server": "server.svg", "security": "shield-check.svg", "metrics": "chart-bar.svg", "trend": "arrow-trending-up.svg"}},
    "phosphor": {"license": "MIT", "source": "https://github.com/phosphor-icons/core", "dir": PUBLIC_DIR / "phosphor", "files": {"cloud": "cloud-bold.svg", "database": "database-bold.svg", "security": "shield-check-bold.svg", "metrics": "chart-bar-bold.svg", "pipeline": "git-branch-bold.svg"}},
    "lucide": {"license": "ISC", "source": "https://github.com/lucide-icons/lucide", "dir": PUBLIC_DIR / "lucide", "files": {"cloud": "cloud.svg", "database": "database.svg", "server": "server.svg", "security": "shield-check.svg", "metrics": "chart-bar.svg"}},
    "remix": {"license": "Remix Icon License v1.0", "source": "https://github.com/Remix-Design/RemixIcon", "dir": PUBLIC_DIR / "remix", "files": {"metrics": "bar-chart-line.svg", "cloud": "cloud-line.svg", "database": "database-2-line.svg", "server": "server-line.svg", "security": "shield-check-line.svg"}},
    "material_design": {"license": "See vendored LICENSE", "source": "https://github.com/Templarian/MaterialDesign", "dir": PUBLIC_DIR / "material_design", "files": {"cloud": "cloud.svg", "database": "database.svg", "server": "server.svg", "security": "shield-check.svg", "metrics": "chart-bar.svg"}},
    "simple_icons": {"license": "See vendored LICENSE", "source": "https://github.com/simple-icons/simple-icons", "dir": PUBLIC_DIR / "simple_icons", "files": {"github": "github.svg", "python": "python.svg", "docker": "docker.svg", "react": "react.svg", "kubernetes": "kubernetes.svg", "copilot": "githubcopilot.svg"}},
}

# AntV Infographic built-in templates represented in the Python renderer while
# preserving their public template identity and data-driven semantics.
ANTV_TEMPLATES = ("list-zigzag", "sequence-stairs", "compare-quadrant", "relation-dagre-flow", "chart-pie")


def choose_public_hero(topic: str, scene_index: int = 0) -> Dict[str, str]:
    key = f"{str(topic or '').strip().lower()}|{int(scene_index)}".encode("utf-8")
    idx = int(hashlib.sha256(key).hexdigest()[:8], 16) % len(PUBLIC_HERO_CARDS)
    item = dict(PUBLIC_HERO_CARDS[idx])
    item.update({"path": str(FLOWBITE_DIR / item["file"]), "source": "Flowbite Illustrations", "license": "MIT"})
    return item


def choose_public_icon(topic: str, scene_index: int = 0) -> Dict[str, str]:
    source_keys = list(PUBLIC_ICON_SOURCES)
    source_digest = hashlib.sha256(f"{topic}|{scene_index}|public-source".encode("utf-8")).hexdigest()
    source_name = source_keys[int(source_digest[:8], 16) % len(source_keys)]
    source = PUBLIC_ICON_SOURCES[source_name]
    files = dict(source["files"])
    keys = list(files)
    item_key = keys[int(source_digest[8:16], 16) % len(keys)]
    return {"id": item_key, "file": str(files[item_key]), "path": str(Path(source["dir"]) / str(files[item_key])), "source": source_name, "license": str(source["license"])}


def choose_antv_template(topic: str, scene_index: int = 0) -> str:
    key = f"{str(topic or '').strip().lower()}|{int(scene_index)}|antv".encode("utf-8")
    return ANTV_TEMPLATES[int(hashlib.sha256(key).hexdigest()[:8], 16) % len(ANTV_TEMPLATES)]


def public_hero_manifest() -> Dict[str, object]:
    return {
        "sources": [
            {"name": "Flowbite Illustrations", "source": "https://github.com/themesberg/flowbite-illustrations", "license": "MIT", "role": "Hero illustrations", "assets": [dict(x, path=str(FLOWBITE_DIR / x["file"])) for x in PUBLIC_HERO_CARDS]},
            *[{"name": name, "source": str(info["source"]), "license": str(info["license"]), "role": "Card icons", "assets": [{"id": k, "path": str(Path(info["dir"]) / str(v))} for k, v in dict(info["files"]).items()]} for name, info in PUBLIC_ICON_SOURCES.items()],
            {"name": "AntV Infographic", "source": "https://github.com/antvis/Infographic", "license": "MIT", "role": "Infographic templates", "templates": list(ANTV_TEMPLATES)},
        ],
        "total_indexed": len(PUBLIC_HERO_CARDS) + len(TABLER_ICONS),
    }
