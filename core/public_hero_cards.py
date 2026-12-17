"""Opt-in public GitHub card sources for NanoPro.

The canonical NanoPro asset manifest is intentionally untouched. This registry
contains only vendored, MIT-licensed public sources used by the Hero Card layer.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, List, Optional, Set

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
PUBLIC_DIAGRAM_TEMPLATES = (
    ("Mermaid", "flowchart"), ("Mermaid", "timeline"),
    ("Apache ECharts", "bar"), ("Apache ECharts", "radar"),
    ("D2", "cloud-architecture"), ("D2", "deployment"),
    ("Vega-Lite", "data-story"),
)

PUBLIC_ILLUSTRATIONS = [
    {"source": "Flowbite Illustrations", "license": "MIT", "dir": FLOWBITE_DIR, "files": [x["file"] for x in PUBLIC_HERO_CARDS]},
]

PUBLIC_EMOJI_SOURCES = [
    {"source": "OpenMoji", "license": "CC BY-SA 4.0", "dir": PUBLIC_DIR / "openmoji", "files": ["1F4A1.svg", "1F4CA.svg", "1F512.svg", "1F525.svg", "1F680.svg", "1F916.svg"]},
    {"source": "Microsoft Fluent Emoji", "license": "MIT", "dir": PUBLIC_DIR / "fluent_emoji", "files": ["chart_increasing.svg", "fire.svg", "light_bulb.svg", "locked.svg", "robot.svg", "rocket.svg"]},
    {"source": "Google Noto Emoji", "license": "Apache-2.0 / vendored terms", "dir": PUBLIC_DIR / "noto_emoji", "files": ["1f4a1.svg", "1f4ca.svg", "1f512.svg", "1f525.svg", "1f680.svg", "1f916.svg"]},
    {"source": "Twemoji", "license": "CC-BY 4.0 graphics", "dir": PUBLIC_DIR / "twemoji", "files": ["1f4a1.svg", "1f4ca.svg", "1f512.svg", "1f525.svg", "1f680.svg", "1f916.svg"]},
]

PUBLIC_CARD_REGISTRY = {
    "illustrations": PUBLIC_ILLUSTRATIONS,
    "emoji": PUBLIC_EMOJI_SOURCES,
    "icons": PUBLIC_ICON_SOURCES,
    "brand_logos": [{"source": "Simple Icons", "dir": PUBLIC_DIR / "simple_icons"}],
    "infographics": [{"source": "AntV Infographic", "templates": ANTV_TEMPLATES}],
    "diagrams": [{"source": "Mermaid", "templates": ["flowchart", "sequence", "timeline", "state"]}, {"source": "D2", "templates": ["cloud-architecture", "deployment"]}],
    "charts": [{"source": "Apache ECharts", "templates": ["bar", "line", "pie", "radar", "funnel", "gauge"]}, {"source": "Vega-Lite", "templates": ["bar", "line", "scatter", "area"]}],
    "animation_adapters": [{"source": "Lottie Web"}, {"source": "Rive"}, {"source": "Motion"}],
    "three_d_adapters": [
        {"source": "Three.js", "license": "MIT", "source_url": "https://github.com/mrdoob/three.js"},
        {"source": "React Three Fiber", "license": "MIT", "source_url": "https://github.com/pmndrs/react-three-fiber"},
        {"source": "glTF Sample Assets", "license": "Per-model license", "source_url": "https://github.com/KhronosGroup/glTF-Sample-Assets"},
        {"source": "Blender", "license": "GPL-3.0", "source_url": "https://github.com/blender/blender"},
        {"source": "Godot", "license": "MIT", "source_url": "https://github.com/godotengine/godot"},
    ],
    "motion_engines": [
        {"source": "GSAP", "license": "GreenSock Standard License", "source_url": "https://github.com/greensock/GSAP"},
        {"source": "Lottie Web", "license": "MIT", "source_url": "https://github.com/airbnb/lottie-web"},
        {"source": "Rive", "license": "MIT", "source_url": "https://github.com/rive-app/rive"},
    ],
}


def choose_public_hero(topic: str, scene_index: int = 0) -> Dict[str, str]:
    key = f"{str(topic or '').strip().lower()}|{int(scene_index)}|illustration".encode("utf-8")
    digest = hashlib.sha256(key).hexdigest()
    illustration_sources = PUBLIC_ILLUSTRATIONS + PUBLIC_EMOJI_SOURCES
    source = illustration_sources[int(digest[:8], 16) % len(illustration_sources)]
    file_name = source["files"][int(digest[8:16], 16) % len(source["files"])]
    return {"id": Path(file_name).stem, "label": Path(file_name).stem, "file": file_name, "path": str(Path(source["dir"]) / file_name), "source": str(source["source"]), "license": str(source["license"])}


_BRAND_ICON_ALIASES = (
    ("python", {"python", "pandas", "numpy", "django", "flask"}, "Python"),
    ("docker", {"docker", "containerization"}, "Docker"),
    ("kubernetes", {"kubernetes", "k8s"}, "Kubernetes"),
    ("react", {"react", "reactjs"}, "React"),
    ("github", {"github", "git"}, "GitHub"),
    ("copilot", {"copilot"}, "Copilot"),
)
_SEMANTIC_ICON_ALIASES = (
    ("database", {"database", "db", "sql", "postgres", "postgresql", "mysql", "query", "table", "schema", "warehouse", "datastore", "join", "index"}),
    ("api", {"api", "rest", "graphql", "endpoint", "http", "request", "response", "microservice", "integration"}),
    ("security", {"security", "auth", "authentication", "authorization", "oauth", "jwt", "token", "permission", "access", "iam", "encryption", "privacy"}),
    ("cloud", {"cloud", "aws", "azure", "gcp", "serverless", "infrastructure", "storage", "vpc"}),
    ("pipeline", {"pipeline", "etl", "kafka", "stream", "streaming", "event", "workflow", "deploy", "deployment", "cicd", "batch", "orchestration"}),
    ("metrics", {"analytics", "metric", "metrics", "chart", "dashboard", "monitoring", "observability", "performance", "latency", "kpi", "trend", "growth"}),
    ("timeline", {"timeline", "roadmap", "schedule", "sequence", "history", "milestone"}),
    ("server", {"server", "backend", "cluster", "host", "hosting", "compute", "node", "service"}),
)


def choose_public_icon(
    topic: str,
    scene_index: int = 0,
    exclude_paths: Optional[Set[str]] = None,
) -> Dict[str, str]:
    """Choose a local SVG icon that matches the scene topic, not a random glyph.

    Technology brands use their own Simple Icons asset. Concept icons rotate
    across compatible MIT/ISC icon families for visual variety; ``exclude_paths``
    keeps a reel from reusing the same SVG while another matching variant exists.
    """
    raw = str(topic or "").lower()
    words = set(re.findall(r"[a-z0-9]+", raw))
    matches = []
    for key, aliases, brand_label in _BRAND_ICON_ALIASES:
        score = len(words & aliases)
        if score:
            matches.append((score, 1, key, brand_label))
    for key, aliases in _SEMANTIC_ICON_ALIASES:
        score = len(words & aliases)
        if score:
            matches.append((score, 0, key, key.replace("_", " ").title()))
    item_key, label = ("server", "Server")
    if matches:
        _, _, item_key, label = max(matches, key=lambda match: (match[0], match[1]))

    candidates = []
    for source_name, source in PUBLIC_ICON_SOURCES.items():
        file_name = dict(source["files"]).get(item_key)
        if not file_name:
            continue
        path = Path(source["dir"]) / str(file_name)
        if path.is_file() and path.suffix.lower() == ".svg":
            candidates.append((source_name, source, str(file_name), path))

    # Vendored Tabler files are maintained as the safe, universal SVG fallback.
    if not candidates:
        item_key, label = "server", "Server"
        fallback = PUBLIC_ICON_SOURCES["tabler"]
        fallback_path = Path(fallback["dir"]) / str(dict(fallback["files"]).get("server", "server.svg"))
        candidates = [("tabler", fallback, fallback_path.name, fallback_path)] if fallback_path.is_file() else []

    excluded = {str(Path(p)) for p in (exclude_paths or set())}
    unused = [candidate for candidate in candidates if str(candidate[3]) not in excluded]
    if unused:
        available = unused
    elif exclude_paths is not None:
        # A reel may have fewer icon variants than scenes. Omit the minor badge
        # rather than silently repeating the same glyph in every remaining scene.
        return {"id": item_key, "label": label, "file": "", "path": "", "source": "", "license": "", "category": item_key}
    else:
        available = candidates
    if not available:
        return {"id": item_key, "label": label, "file": "", "path": "", "source": "tabler", "license": "MIT", "category": item_key}

    digest = hashlib.sha256(f"{raw}|{item_key}|{int(scene_index)}|public-svg".encode("utf-8")).hexdigest()
    selected = available[int(digest[:8], 16) % len(available)]
    source_name, source, file_name, path = selected
    return {
        "id": item_key,
        "label": label,
        "file": file_name,
        "path": str(path),
        "source": source_name,
        "license": str(source["license"]),
        "category": item_key,
    }


def choose_antv_template(topic: str, scene_index: int = 0) -> str:
    key = f"{str(topic or '').strip().lower()}|{int(scene_index)}|antv".encode("utf-8")
    return ANTV_TEMPLATES[int(hashlib.sha256(key).hexdigest()[:8], 16) % len(ANTV_TEMPLATES)]


def choose_public_diagram(topic: str, scene_index: int = 0) -> Dict[str, str]:
    key = f"{str(topic or '').strip().lower()}|{int(scene_index)}|diagram".encode("utf-8")
    source, template = PUBLIC_DIAGRAM_TEMPLATES[int(hashlib.sha256(key).hexdigest()[:8], 16) % len(PUBLIC_DIAGRAM_TEMPLATES)]
    return {"source": source, "template": template}


def public_hero_manifest() -> Dict[str, object]:
    return {
        "sources": [
            *[{"name": str(source["source"]), "source": str(source["source"]), "license": str(source["license"]), "role": "Hero illustrations", "assets": [{"file": f, "path": str(Path(source["dir"]) / f)} for f in source["files"]]} for source in PUBLIC_ILLUSTRATIONS],
            *[{"name": name, "source": str(info["source"]), "license": str(info["license"]), "role": "Card icons", "assets": [{"id": k, "path": str(Path(info["dir"]) / str(v))} for k, v in dict(info["files"]).items()]} for name, info in PUBLIC_ICON_SOURCES.items()],
            {"name": "AntV Infographic", "source": "https://github.com/antvis/Infographic", "license": "MIT", "role": "Infographic templates", "templates": list(ANTV_TEMPLATES)},
        ],
        "total_indexed": len(PUBLIC_HERO_CARDS) + len(TABLER_ICONS),
    }
