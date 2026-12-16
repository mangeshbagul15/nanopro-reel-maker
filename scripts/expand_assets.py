"""Expand the NanoPro asset library and rebuild assets/manifest.json.

Guarantees at least 500 assets in every folder so the Asset Mapper / blueprint
matcher has a rich, topic-matched library:
  * 500+ Iconify icons                (curated aliases + auto-pulled collections,
                                       with a per-scene topical guarantee)
  * 500+ animated 3D-motion overlays  (archetype x colour matrix)
  * 500+ procedurally synthesised SFX (wave module, no external deps)
  * 500+ web/display fonts            (Google Fonts, OFL)
  * 500+ theme palettes
  * 500+ caption / UI overlay cards   (captions_ui/)
  * 500+ backgrounds                  (backgrounds/)

Every asset carries context metadata so the matcher can pick assets per topic:
  id, kind, name, path, tags, role, mood, category, use_when, avoid_with,
  fallback_id

Run:  python3 scripts/expand_assets.py
"""
from __future__ import annotations

import colorsys
import hashlib
import json
import math
import re
import sys
import wave
from pathlib import Path

import numpy as np
import requests

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

ASSETS = BASE / "assets"
ICONS_CACHE = ASSETS / "icons_cache"
MOTION_DIR = ASSETS / "3d_motion"
SFX_DIR = ASSETS / "sfx"
FONTS_DIR = ASSETS / "fonts"
PALETTE_DIR = ASSETS / "theme_palettes"
CAPTION_DIR = ASSETS / "captions_ui"
BG_DIR = ASSETS / "backgrounds"
ICONS_DIR = ASSETS / "icons"

for d in (ICONS_CACHE, MOTION_DIR, SFX_DIR, FONTS_DIR, PALETTE_DIR, CAPTION_DIR, BG_DIR, ICONS_DIR):
    d.mkdir(parents=True, exist_ok=True)

from core.svg_engine import ICON_ALIASES, _safe_cache_name  # noqa: E402

FTP = 8  # network timeout for icon/font fetches
TARGET = 500        # fonts stay at 500 (Devanagari-ready UI set)
BIG_TARGET = 3000   # every other category carries 3000 varied, topic-tagged assets
ICON_TARGET = MOTION_TARGET = SFX_TARGET = PALETTE_TARGET = BIG_TARGET
CAPTION_TARGET = BG_TARGET = BIG_TARGET
FONT_TARGET = TARGET

# Every data-engineering scene must keep at least this many *topically tagged*
# icons so the matcher never runs dry on a specialised topic (governance, cdc,
# lakehouse ...). The scene keyword is baked into the cached file name, so the
# filename-driven manifest indexes each icon under its topic.
PER_TOPIC_ICON_TARGET = 50


def pretty(key: str) -> str:
    return re.sub(r"\s+", " ", key.replace("_", " ").replace("-", " ")).strip().title()


# ---------------------------------------------------------------------------
# Shared colour palette (25) — drives motion / captions / backgrounds
# ---------------------------------------------------------------------------
COLORS: list[tuple[str, str, str, list[str]]] = [
    ("azure", "#38BDF8", "neutral", ["blue", "cool", "data"]),
    ("cyan", "#22D3EE", "neutral", ["blue", "tech", "flow"]),
    ("sky", "#0EA5E9", "neutral", ["blue", "cloud"]),
    ("blue", "#60A5FA", "neutral", ["blue", "corporate"]),
    ("indigo", "#818CF8", "neutral", ["ai", "indigo"]),
    ("violet", "#A855F7", "neutral", ["purple", "creative"]),
    ("purple", "#C084FC", "neutral", ["purple", "creative"]),
    ("fuchsia", "#E879F9", "neutral", ["pink", "creative"]),
    ("pink", "#F472B6", "neutral", ["pink", "soft"]),
    ("rose", "#FB7185", "neutral", ["rose", "soft"]),
    ("red", "#F87171", "alert", ["red", "danger"]),
    ("crimson", "#EF4444", "alert", ["red", "hot"]),
    ("orange", "#FB923C", "warning", ["orange", "warm"]),
    ("amber", "#FBBF24", "warning", ["amber", "warm"]),
    ("gold", "#FDE047", "warning", ["gold", "luxury"]),
    ("yellow", "#FACC15", "warning", ["yellow", "bright"]),
    ("lime", "#A3E635", "success", ["lime", "eco"]),
    ("green", "#4ADE80", "success", ["green", "eco"]),
    ("emerald", "#34D399", "success", ["green", "calm"]),
    ("teal", "#2DD4BF", "success", ["teal", "calm"]),
    ("slate", "#CBD5E1", "neutral", ["slate", "neutral"]),
    ("gray", "#9CA3AF", "neutral", ["gray", "mono"]),
    ("white", "#F8FAFC", "neutral", ["white", "light"]),
    ("black", "#0B1220", "neutral", ["black", "dark"]),
    ("bronze", "#B45309", "neutral", ["bronze", "warm"]),
]


# ---------------------------------------------------------------------------
# Topic taxonomy (topic priority).
# Every generated motion / caption / background is crossed with these topics so
# the library is genuinely rich in the subjects the reels actually talk about.
# Topic tags flow into the manifest, so the matcher prefers topic-relevant
# artwork (zero hardcode). Tags[0] is the topic's *primary* key — it becomes the
# file-name prefix, so the filename-indexed manifest always tags those assets
# under that key.
# ---------------------------------------------------------------------------
TOPICS: list[tuple[str, list[str]]] = [
    # --- data-engineering scenes (kept, unchanged) ---
    ("pipeline", ["pipeline", "etl", "workflow", "dag"]),
    ("ingestion", ["ingestion", "ingest", "source", "connector"]),
    ("warehouse", ["warehouse", "snowflake", "redshift", "bigquery"]),
    ("lakehouse", ["lakehouse", "delta", "iceberg", "hudi"]),
    ("streaming", ["streaming", "kafka", "realtime", "eventbus"]),
    ("spark", ["spark", "bigdata", "batch", "distributed"]),
    ("orchestration", ["airflow", "orchestration", "scheduler", "dag"]),
    ("dbt", ["dbt", "transform", "model", "sql"]),
    ("sql", ["sql", "query", "joins", "database"]),
    ("python", ["python", "pandas", "numpy", "code"]),
    ("scala", ["scala", "jvm", "functional", "spark"]),
    ("machine_learning", ["ml", "model", "training", "sklearn"]),
    ("llm", ["llm", "rag", "genai", "embedding"]),
    ("mlops", ["mlops", "serving", "deployment", "monitoring"]),
    ("vector_db", ["vector", "embedding", "similarity", "index"]),
    ("data_quality", ["quality", "validation", "testing", "dq"]),
    ("governance", ["governance", "catalog", "lineage", "compliance"]),
    ("observability", ["observability", "monitoring", "logging", "metrics"]),
    ("cloud", ["cloud", "aws", "gcp", "azure"]),
    ("containers", ["containers", "docker", "kubernetes", "devops"]),
    ("cdc", ["cdc", "replication", "debezium", "sync"]),
    ("api", ["api", "rest", "graphql", "microservice"]),
    ("analytics", ["analytics", "bi", "dashboard", "reporting"]),
    ("forecasting", ["forecasting", "timeseries", "prediction", "trend"]),
    ("security", ["security", "pii", "rbac", "encryption"]),
    # --- technologies & platforms ---
    ("aws", ["aws", "s3", "lambda", "ec2", "cloud"]),
    ("snowflake", ["snowflake", "warehouse", "sql", "cloud"]),
    ("docker", ["docker", "container", "image", "devops"]),
    ("kubernetes", ["kubernetes", "k8s", "helm", "pod", "cluster"]),
    ("postman", ["postman", "rest", "api", "testing"]),
    ("git", ["git", "versioncontrol", "commit", "branch", "merge"]),
    ("github", ["github", "git", "repository", "actions"]),
    ("data_engineering", ["data", "engineering", "etl", "pipeline", "warehouse"]),
    ("software_engineering", ["software", "engineer", "engineering", "sdlc", "developer"]),
    ("ai", ["ai", "artificial", "intelligence", "genai", "llm"]),
    ("agent", ["agent", "aiagent", "agentic", "autonomous", "ai"]),
    ("agentic", ["agentic", "autonomous", "multiagent", "workflow", "ai"]),
    ("claude", ["claude", "anthropic", "ai", "llm", "assistant"]),
    ("gemini", ["gemini", "google", "ai", "llm", "assistant"]),
    ("openai", ["openai", "gpt", "chatgpt", "ai", "llm"]),
    ("dashboard", ["dashboard", "bi", "kpi", "reporting", "metrics"]),
    ("powerbi", ["powerbi", "bi", "report", "dashboard", "analytics"]),
    ("tips", ["tips", "tricks", "hacks", "shortcuts"]),
    # --- content formats ---
    ("coding", ["coding", "code", "programming", "developer"]),
    ("theory", ["theory", "concept", "explained", "fundamentals"]),
    ("mcq", ["mcq", "quiz", "question", "interview"]),
    ("guide", ["guide", "tutorial", "howto", "steps"]),
    ("flow", ["flow", "flowchart", "diagram", "process"]),
    ("news", ["news", "technews", "update", "announcement"]),
    ("animation", ["animation", "motion", "animated", "kinetic"]),
    # --- core data engineering & big-data tools ---
    ("pyspark", ["pyspark", "spark", "partition", "dataframe", "distributed"]),
    ("kafka", ["kafka", "streaming", "event", "broker", "partition"]),
    ("data_modeling", ["modeling", "schema", "star", "dimensional", "normalization"]),
    ("medallion", ["medallion", "bronze", "silver", "gold", "lakehouse"]),
    ("iceberg", ["iceberg", "delta", "parquet", "tableformat", "lakehouse"]),
    # --- ai & llm engineering stack ---
    ("rag", ["rag", "retrieval", "embedding", "chunking", "augmented"]),
    ("mcp", ["mcp", "protocol", "toolcall", "server", "integration"]),
    ("ai_coding", ["cursor", "copilot", "vibe", "codeassistant", "pairprogramming"]),
    ("local_llm", ["ollama", "llama", "qwen", "huggingface", "opensource"]),
    ("vectorstore", ["pinecone", "qdrant", "chroma", "weaviate", "faiss"]),
    # --- databases & storage ---
    ("postgres", ["postgres", "postgresql", "rdbms", "oltp", "database"]),
    ("mysql", ["mysql", "mariadb", "rdbms", "database", "sql"]),
    ("oracle", ["oracle", "rdbms", "plsql", "enterprise", "database"]),
    ("oltp", ["oltp", "olap", "transaction", "analytical", "rdbms"]),
    ("mongodb", ["mongodb", "nosql", "document", "json", "database"]),
    ("redis", ["redis", "cache", "inmemory", "keyvalue", "nosql"]),
    ("dynamodb", ["dynamodb", "nosql", "keyvalue", "aws", "database"]),
    # --- devops, cloud & security basics ---
    ("cicd", ["cicd", "actions", "jenkins", "deploy", "automation"]),
    ("linux", ["linux", "bash", "shell", "cron", "terminal"]),
    ("terraform", ["terraform", "iac", "infrastructure", "provisioning", "hcl"]),
    ("auth", ["oauth", "jwt", "iam", "authentication", "apikeys"]),
    # --- software engineering & system design ---
    ("system_design", ["architecture", "loadbalancer", "microservices", "ratelimit", "webhooks"]),
    ("testing", ["pytest", "unittest", "testing", "coverage", "qa"]),
    ("debugging", ["debugging", "rca", "troubleshooting", "incident", "fix"]),
    # --- extra high-engagement video formats ---
    ("comparison", ["comparison", "versus", "diff", "tradeoff", "contrast"]),
    ("roadmap", ["roadmap", "career", "learning", "path", "interview"]),
    ("project", ["project", "endtoend", "build", "architecture", "pipeline"]),
]

# Six accent colours (spread across success / warning / alert moods) crossed with
# every topic x 20 archetypes yields a balanced, exactly-(topics x 6 x 20) set.
SCENE_COLOR_SLUGS = ["azure", "indigo", "violet", "amber", "crimson", "emerald"]
SCENE_COLORS = [c for c in COLORS if c[0] in SCENE_COLOR_SLUGS]

_WH_RE = re.compile(r'width="(\d+)"\s+height="(\d+)"')


def _seed(*parts: str) -> int:
    """Deterministic, process-stable seed derived from string parts."""
    return sum((i + 1) * ord(ch) for i, part in enumerate(parts) for ch in part) % (2 ** 31)


def _decorate(svg: str, label: str, accent: str, seed: int) -> str:
    """Add a deterministic, scene-tagged decoration to a rendered SVG document.

    This makes every (archetype x scene x colour) file genuinely unique (its own
    seeded accent ticks) and surfaces the data-engineering topic as a small
    corner chip — kept inside the layer-safe margins so it never clashes with
    the reel's own captions.
    """
    m = _WH_RE.search(svg)
    w = int(m.group(1)) if m else 1080
    h = int(m.group(2)) if m else 1920
    rng = np.random.default_rng(seed)
    ticks = ""
    for _ in range(8):
        x = int(rng.integers(8, max(9, w - 60)))
        y = int(rng.integers(8, max(9, h - 10)))
        tw = int(rng.integers(18, max(19, int(w * 0.16))))
        ticks += f'<rect x="{x}" y="{y}" width="{tw}" height="2" rx="1" fill="{accent}" opacity="0.10"/>'
    fs = int(max(10, min(30, w / 52)))
    th = int(fs * 1.8)
    tw2 = int(16 + len(label) * fs * 0.62)
    tx = int(w * 0.035)
    ty = max(2, h - th - int(h * 0.03))
    chip = (
        f'<g opacity="0.5"><rect x="{tx}" y="{ty}" width="{tw2}" height="{th}" rx="{th // 2}" '
        f'fill="none" stroke="{accent}" stroke-width="2"/>'
        f'<text x="{tx + th // 2}" y="{ty + int(th * 0.72)}" fill="{accent}" '
        f'font-family="monospace" font-size="{fs}">{label}</text></g>'
    )
    return svg.replace("</svg>", ticks + chip + "</svg>", 1)


_RESERVED_FILTER: set[str] | None = None


def _reserved_filter_tokens() -> set[str]:
    """Tokens ``core.asset_selector._filter()`` reads back out of a *file name*.

    The selector matches a slot's accent colour / motion family / caption family
    against the file-name-derived ``semantic_tags``. A topic synonym that happens
    to equal one of these must therefore stay *out* of the file name (it is still
    kept in the entry's ``tags``), or it would masquerade as a colour/family tag.
    """
    global _RESERVED_FILTER
    if _RESERVED_FILTER is None:
        colour = {c[0] for c in COLORS} | {"bronze"}  # 'bronze' is a domain colour family
        family: set[str] = set()
        for slug, *_ in MOTION_ARCHETYPES + CAPTION_TYPES + BG_TYPES:
            family |= set(slug.split("_"))
        _RESERVED_FILTER = colour | family
    return _RESERVED_FILTER


def _supp_tokens(sc_tags: list[str], limit: int = 4) -> list[str]:
    """Bounded, filter-safe supplementary topic tokens for a file name.

    The manifest indexes assets purely by *file name*, so a topic's synonyms only
    reach ``semantic_tags`` (hence ``prefilter`` / ``asset_selector``) when they
    appear in the name. We append the few synonyms that follow the primary slug,
    skipping reserved colour/family tokens and keeping the total short enough that
    ``build_manifest.extract_tags`` (which keeps the first 8 tokens) never drops
    them. A unique accent (``cslug``) and archetype (``slug``) prefix is always
    kept so the colour/family filters stay authoritative.
    """
    primary = sc_tags[0] if sc_tags else ""
    reserved = _reserved_filter_tokens()
    out: list[str] = []
    for tok in sc_tags[1:]:
        if tok == primary or tok in reserved or tok in out:
            continue
        out.append(tok)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# 1. ICONS
# ---------------------------------------------------------------------------
CATEGORY_HINT: dict[str, list[str]] = {
    "cloud": ["aws", "s3", "lambda", "eks", "rds", "dynamodb", "sqs", "cloudfront", "iam", "gcp", "azure", "cloudflare", "vercel", "cloud"],
    "data": ["spark", "kafka", "airflow", "dbt", "snowflake", "postgres", "mysql", "sqlite", "mongodb", "redis", "cassandra", "elasticsearch", "clickhouse", "duckdb", "bigquery", "databricks", "hadoop", "flink", "trino", "pandas", "numpy", "parquet", "etl", "lakehouse", "looker", "tableau", "powerbi", "airbyte", "database", "server", "data"],
    "devops": ["docker", "kubernetes", "k8s", "helm", "terraform", "ansible", "jenkins", "argocd", "git", "github", "gitlab", "jira", "prometheus", "grafana", "datadog", "sentry", "sonarqube", "container", "deploy"],
    "testing": ["selenium", "playwright", "cypress", "jest", "postman", "sonarqube", "bug", "test"],
    "language": ["python", "java", "javascript", "typescript", "cpp", "csharp", "go", "rust", "php", "ruby", "scala", "swift", "kotlin", "dart", "bash", "sql", "html5", "css3", "code", "terminal"],
    "web": ["react", "nextjs", "fastapi", "graphql", "stripe", "supabase", "firebase", "nginx", "envoy", "vscode", "globe", "browser", "api"],
    "ai": ["openai", "anthropic", "gemini", "brain", "ml", "llm", "huggingface", "ollama", "robot", "sparkles", "neural", "cpu"],
    "network": ["cisco", "router", "switch", "hub", "ethernet", "firewall", "vpn", "wireshark", "server", "cpu", "hard_drive", "wifi", "signal"],
    "device": ["laptop", "desktop", "monitor", "mobile", "smartphone", "tablet", "keyboard", "mouse"],
    "security": ["lock", "shield", "firewall", "vpn", "cloudflare", "key", "fingerprint", "eye"],
    "ui": ["arrow", "chevron", "check", "close", "menu", "search", "settings", "user", "home", "star", "heart", "clock", "calendar", "bell", "trash", "edit", "plus", "minus", "play", "pause"],
}
ICON_COLLECTIONS = ["lucide", "tabler", "ph", "carbon", "bi", "ri", "mdi", "simple-icons", "logos"]

_CONNECTOR_HINTS = ("arrow", "chevron", "link", "route", "flow", "corner", "undo", "redo", "shuffle", "repeat", "send", "share", "forward", "reply", "swap", "connector", "move", "drag")
_BADGE_HINTS = ("star", "heart", "check", "shield", "award", "rocket", "key", "lock", "bell", "badge", "verified", "bookmark", "flag", "medal", "crown", "sparkle", "trophy", "target", "gem", "gift")
_ALERT_HINTS = ("error", "fail", "danger", "crash", "broken", "bug", "cross", "x-circle")
_WARN_HINTS = ("warning", "warn", "alert", "risk", "caution", "triangle")
_SUCCESS_HINTS = ("success", "check", "done", "complete", "verified", "shield", "lock", "award", "trophy", "medal", "crown", "star", "rocket", "heart", "thumbs")


def _icon_category(key: str) -> str:
    lowered = key.lower()
    for cat, keys in CATEGORY_HINT.items():
        if any(k in lowered for k in keys):
            return cat
    return "ui"


def _icon_role(key: str) -> str:
    k = key.lower()
    if any(t in k for t in _CONNECTOR_HINTS):
        return "connector"
    if any(t in k for t in _BADGE_HINTS):
        return "badge"
    return "node"


def _icon_mood(key: str) -> str:
    k = key.lower()
    if any(t in k for t in _ALERT_HINTS):
        return "alert"
    if any(t in k for t in _WARN_HINTS):
        return "warning"
    if any(t in k for t in _SUCCESS_HINTS):
        return "success"
    return "neutral"


def _tags_for(key: str, icon_id: str) -> list[str]:
    tags = {key, *[t for t in re.split(r"[_\-\s]+", key) if t]}
    lowered = key.lower()
    for cat, keys in CATEGORY_HINT.items():
        if any(k in lowered for k in keys):
            tags.add(cat)
    prefix = icon_id.split(":", 1)[0]
    tags.add(prefix)
    return sorted(tags)


def _icon_entry(key: str, icon_id: str, name: str, path: str, extra_tags: list[str] | None = None) -> dict:
    tags = _tags_for(key, icon_id)
    if extra_tags:
        tags = sorted(set(tags) | set(extra_tags))
    cat = _icon_category(key)
    use_when = sorted({cat, *[t for t in tags if t not in ("icon", cat) and len(t) > 2]})[:6]
    prefix = icon_id.split(":", 1)[0]
    clean = [t for t in tags if t not in (prefix, key)]
    return {
        "id": f"icons.{key}", "kind": "icon", "name": name, "path": path, "tags": tags,
        "role": _icon_role(key), "mood": _icon_mood(key), "category": cat,
        "use_when": use_when, "avoid_with": [] if _icon_role(key) != "connector" else ["icon_dense_grid"],
        "meta": {"source": prefix, "aliases": clean[:6]},
    }


def download_icon(icon_id: str) -> str | None:
    if ":" not in icon_id:
        return None
    prefix, name = icon_id.split(":", 1)
    fname = f"{_safe_cache_name(prefix)}_{_safe_cache_name(name)}.svg"
    dst = ICONS_CACHE / fname
    if dst.exists() and dst.stat().st_size > 0:
        return fname
    try:
        r = requests.get(f"https://api.iconify.design/{prefix}/{name}.svg", timeout=FTP)
        if r.status_code == 200 and "<svg" in r.text:
            dst.write_text(r.text, encoding="utf-8")
            return fname
    except Exception:
        pass
    return None


def _collection_icon_names(prefix: str) -> list[str]:
    try:
        r = requests.get("https://api.iconify.design/collection", params={"prefix": prefix}, timeout=FTP)
        if r.status_code != 200:
            return []
        data = r.json()
    except Exception:
        return []
    names = list(data.get("uncategorized") or [])
    for cat_names in (data.get("categories") or {}).values():
        names.extend(cat_names)
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def _fetch_icon_batch(prefix: str, names: list[str]) -> dict[str, str]:
    """Fetch many icons from one collection in a single request (max 40 at a time)."""
    out: dict[str, str] = {}
    for i in range(0, len(names), 40):
        chunk = names[i : i + 40]
        try:
            r = requests.get(f"https://api.iconify.design/{prefix}.json", params={"icons": ",".join(chunk)}, timeout=FTP)
            if r.status_code != 200:
                continue
            data = r.json()
            w = data.get("width", 24)
            h = data.get("height", 24)
            for nm, meta in (data.get("icons") or {}).items():
                body = meta.get("body") or ""
                if body:
                    out[nm] = (
                        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                        f'viewBox="0 0 {w} {h}">{body}</svg>'
                    )
        except Exception:
            continue
    return out


# brand / product-logo collections: distinct glyphs, preferred when filling a
# topic so a reel gets recognisable tech logos before generic style variants.
_BRAND_PREFIXES = {"simple-icons", "logos", "cib", "devicon", "skill-icons", "file-icons", "token"}

# extra search terms used *only* to reach PER_TOPIC_ICON_TARGET on scenes whose
# core tag set is narrow.
ICON_SCENE_EXTRA: dict[str, list[str]] = {
    "streaming": ["stream", "live", "broadcast"],
    "observability": ["monitor", "log", "gauge", "pulse", "trace", "activity"],
    "warehouse": ["storage", "archive", "inventory", "database", "box", "server"],
    "python": ["python", "code", "script", "terminal", "function"],
    "api": ["api", "endpoint", "plug", "connector", "interface", "rest"],
    "cloud": ["cloud", "server", "hosting", "network", "deployment"],
    "containers": ["container", "docker", "box", "package", "cube", "shipping"],
    "sql": ["sql", "database", "query", "table", "server", "data"],
    "scala": ["scala", "code", "function", "lambda", "brackets"],
    "orchestration": ["workflow", "scheduler", "pipeline", "dag", "automation", "sequence", "flow", "routing", "gears", "robot", "network", "settings"],
    "lakehouse": ["lake", "warehouse", "storage", "database", "server", "building", "analytics", "chart", "data"],
    "mlops": ["deployment", "server", "monitor", "pipeline", "automation", "cloud", "model", "gear", "rocket", "dashboard"],
    "cdc": ["sync", "replication", "exchange", "arrows", "refresh", "database", "copy", "swap", "transfer", "repeat"],
    "forecasting": ["chart", "trend", "graph", "growth", "analytics", "prediction", "probability", "target", "indicator", "line"],
    "vector_db": ["vector", "database", "node", "network", "graph", "search", "points"],
    # technologies & platforms
    "aws": ["aws", "server", "cloud", "database", "storage", "compute", "network", "bucket"],
    "snowflake": ["snow", "database", "warehouse", "cloud", "analytics", "chart", "diamond"],
    "docker": ["docker", "container", "box", "cube", "package", "ship", "whale", "layers"],
    "kubernetes": ["kubernetes", "container", "cluster", "hexagon", "ship", "helm", "node", "network"],
    "postman": ["postman", "mail", "send", "api", "request", "letter", "envelope", "collection", "request"],
    "git": ["git", "branch", "merge", "commit", "code", "version", "source", "fork"],
    "github": ["github", "git", "repository", "code", "branch", "actions", "octocat"],
    "data_engineering": ["data", "database", "pipeline", "server", "etl", "chart", "network", "flow", "storage"],
    "software_engineering": ["software", "code", "developer", "engineer", "terminal", "bug", "wrench", "laptop", "settings"],
    "ai": ["ai", "brain", "robot", "chip", "cpu", "neural", "sparkles", "magic", "network"],
    "agent": ["robot", "agent", "bot", "android", "automation", "sparkles", "network", "cpu"],
    "agentic": ["robot", "network", "automation", "workflow", "nodes", "hub", "orbit", "sitemap"],
    "claude": ["anthropic", "sparkle", "star", "ai", "assistant", "chat", "brain", "message"],
    "gemini": ["gemini", "star", "sparkle", "ai", "assistant", "chat", "twin", "zodiac"],
    "openai": ["openai", "chat", "ai", "assistant", "sparkle", "brain", "message", "robot"],
    "dashboard": ["dashboard", "chart", "graph", "gauge", "analytics", "kpi", "grid", "panel", "speedometer"],
    "powerbi": ["chart", "bar", "analytics", "dashboard", "report", "graph", "kpi", "presentation"],
    "tips": ["lightbulb", "idea", "star", "wand", "magic", "sparkle", "key", "thumb", "bulb"],
    # content formats
    "coding": ["code", "terminal", "brackets", "programming", "laptop", "keyboard", "braces", "function", "script"],
    "theory": ["book", "idea", "lightbulb", "graduation", "academic", "read", "concept", "puzzle", "school"],
    "mcq": ["quiz", "question", "checklist", "exam", "faq", "survey", "pencil", "test", "help"],
    "guide": ["book", "map", "compass", "list", "steps", "tutorial", "route", "checklist", "navigation"],
    "flow": ["flowchart", "diagram", "process", "sitemap", "hierarchy", "network", "route", "arrows", "git-branch"],
    "news": ["news", "newspaper", "rss", "megaphone", "broadcast", "announcement", "feed", "speaker", "bullhorn"],
    "animation": ["play", "film", "video", "motion", "frame", "camera", "clapper", "movie", "cinema"],
    # --- core data engineering & big-data tools ---
    "pyspark": ["spark", "lightning", "distributed", "cluster", "dataframe", "code", "server"],
    "kafka": ["stream", "event", "message", "queue", "broker", "pipeline", "flow", "arrows", "network"],
    "data_modeling": ["schema", "diagram", "model", "star", "cube", "grid", "database", "table", "structure", "blueprint"],
    "medallion": ["medal", "award", "trophy", "layers", "tier", "bronze", "silver", "gold", "badge", "stack"],
    "iceberg": ["iceberg", "snow", "lake", "storage", "table", "layers", "cube", "database", "academic"],
    # --- ai & llm engineering stack ---
    "rag": ["search", "magnify", "document", "book", "database", "brain", "layers", "context", "knowledge", "stack"],
    "mcp": ["plug", "connector", "protocol", "server", "tool", "wrench", "link", "node", "network", "api"],
    "ai_coding": ["code", "cursor", "terminal", "robot", "magic", "wand", "ai", "developer", "keyboard", "sparkles"],
    "local_llm": ["server", "chip", "cpu", "robot", "brain", "llama", "terminal", "computer", "hardware", "device"],
    "vectorstore": ["vector", "database", "search", "node", "graph", "points", "network", "layers", "cube", "orbit"],
    # --- databases & storage ---
    "postgres": ["database", "elephant", "server", "table", "sql", "storage", "archive", "inventory"],
    "mysql": ["database", "dolphin", "server", "table", "sql", "storage", "archive", "query"],
    "oracle": ["database", "server", "cloud", "enterprise", "storage", "table", "eye", "search"],
    "oltp": ["database", "transaction", "server", "storage", "table", "sync", "exchange", "swap", "arrows"],
    "mongodb": ["leaf", "database", "document", "nosql", "server", "storage", "json", "tree"],
    "redis": ["cloud", "cache", "memory", "database", "speed", "bolt", "server", "storage", "flash"],
    "dynamodb": ["database", "table", "cloud", "server", "storage", "key", "aws", "nosql", "bolt"],
    # --- devops, cloud & security basics ---
    "cicd": ["pipeline", "gear", "deploy", "rocket", "automation", "flow", "build", "check", "infinity", "sync"],
    "linux": ["linux", "terminal", "shell", "command", "console", "code", "server", "penguin", "system", "cpu"],
    "terraform": ["cloud", "infrastructure", "server", "blocks", "layers", "cube", "network", "building", "settings"],
    "auth": ["lock", "key", "shield", "security", "fingerprint", "user", "password", "badge", "certificate", "verified"],
    # --- software engineering & system design ---
    "system_design": ["network", "sitemap", "architecture", "nodes", "server", "cloud", "diagram", "hierarchy", "structure", "hub"],
    "testing": ["test", "check", "checklist", "bug", "verify", "done", "clipboard", "flask", "quality", "pass"],
    "debugging": ["bug", "debug", "fix", "wrench", "troubleshoot", "search", "magnify", "error", "code", "terminal"],
    # --- extra high-engagement video formats ---
    "comparison": ["compare", "versus", "scale", "balance", "split", "arrows", "diff", "contrast", "separate", "git-compare"],
    "roadmap": ["map", "path", "route", "milestone", "flag", "target", "steps", "navigation", "compass", "signpost"],
    "project": ["folder", "blueprint", "architecture", "build", "layers", "diagram", "structure", "puzzle", "gear", "sitemap"],
}

# Within one scene a base glyph may repeat at most this many times (preferring
# different collections), so a topic keeps visual variety — "warehouse" shows a
# couple of warehouse drawings, not the same one from 40 different icon sets.
PER_GLYPH_CAP = 2

# decorative / app-store / emoji collections whose glyphs are visually rich but
# semantically irrelevant to data-engineering scenes (and, for the ``withicons``
# / ``catppuccin`` families, ship the *same* drawing in dozens of art styles).
# Excluded from the topic fill pool so a scene is topped up with meaningful
# glyphs instead of colour/theme variants of one icon.
_BLOCK_PREFIX_FAMILIES = (
    "arcticons", "emojione", "fluent-emoji", "noto", "twemoji", "openmoji",
    "dinkie-icons", "game-icons", "withicons", "catppuccin",
)

# trailing tokens that only describe an icon *style* (not its meaning). Stripping
# them collapses visual near-duplicates so a topic keeps distinct glyphs instead
# of six weights of the same drawing.
_STYLE_SUFFIX = re.compile(
    r"[-_](?:duotone|outline|outlined|solid|filled|fill|sharp|rounded|round|regular|bold|thin|block|"
    r"twotone|two|duocolor|duo|bulk|light|dark|color|colour|wordmark|icon|off|line|"
    r"large|small|alt|logo|brand|plain|mono)$",
    re.I,
)


def _is_blocked_prefix(prefix: str) -> bool:
    low = prefix.lower()
    return any(low == fam or low.startswith(fam + "-") for fam in _BLOCK_PREFIX_FAMILIES)


def _glyph_base(name: str) -> str:
    """Collapse style variants of one glyph (``governance-outline-bold`` -> ``governance``)."""
    prev = None
    while prev != name:
        prev = name
        name = _STYLE_SUFFIX.sub("", name)
    return name or "x"


def _icon_relevance(icon_id: str, keywords: list[str]) -> float:
    """Rank a candidate icon for the query: exact/leading keyword hits and brand
    collections score high; long, decorated names score lower (less noise)."""
    prefix, name = icon_id.split(":", 1)
    low = name.lower()
    toks = set(re.split(r"[^a-z0-9]+", low)) | {low}
    score = 0.0
    for kw in keywords:
        if low == kw:
            score += 4.0
        elif low.startswith(kw):
            score += 3.0
        elif kw in toks:
            score += 2.0
        elif kw in low:
            score += 1.0
    if prefix in _BRAND_PREFIXES:
        score += 2.0
    return score - 0.15 * len(toks)


def _iconify_search(query: str, limit: int = 200) -> list[str]:
    """Return ``prefix:name`` icon ids matching a free-text query (Iconify search)."""
    try:
        r = requests.get("https://api.iconify.design/search", params={"query": query, "limit": limit}, timeout=FTP)
        if r.status_code != 200:
            return []
        return list(r.json().get("icons") or [])
    except Exception:
        return []


def _fetch_icons_batched(icon_ids: list[str]) -> dict[str, str]:
    """Fetch a mixed list of icons, grouped by collection and batched (40/request)."""
    by_prefix: dict[str, list[str]] = {}
    for icon_id in icon_ids:
        if ":" in icon_id:
            prefix, nm = icon_id.split(":", 1)
            by_prefix.setdefault(prefix, []).append(nm)
    out: dict[str, str] = {}
    for prefix, names in by_prefix.items():
        for n, svg in _fetch_icon_batch(prefix, names).items():
            out[f"{prefix}:{n}"] = svg
    return out


def build_icons() -> list[dict]:
    entries: list[dict] = []
    seen: set[str] = set()

    def add(key: str, icon_id: str) -> bool:
        fname = download_icon(icon_id)
        if not fname or fname in seen:
            return False
        seen.add(fname)
        entries.append(_icon_entry(key, icon_id, pretty(key), f"assets/icons_cache/{fname}"))
        return True

    ok = 0
    for key, icon_id in sorted(ICON_ALIASES.items()):
        ok += 1 if add(key, icon_id) else 0

    # hand-curated extras (avatars + emoji) that are not Iconify aliases
    for aid, name, path, tags, icon_id in [
        ("icons.avatar_candidate_m", "Candidate (M)", "assets/icons/v41_candidate_3d.png", ["avatar", "candidate", "3d", "interview"], "icons"),
        ("icons.avatar_candidate_f", "Candidate (F)", "assets/icons/v41_candidate_female_3d.png", ["avatar", "candidate", "female", "3d", "interview"], "icons"),
        ("icons.avatar_interviewer_m", "Interviewer (M)", "assets/icons/v41_interviewer_3d.png", ["avatar", "interviewer", "3d", "interview"], "icons"),
        ("icons.avatar_interviewer_f", "Interviewer (F)", "assets/icons/v41_interviewer_female_3d.png", ["avatar", "interviewer", "female", "3d", "interview"], "icons"),
        ("icons.brain_emoji", "Brain Emoji", "assets/icons_cache/fluent-emoji-flat_brain.svg", ["brain", "ai", "ml", "llm", "emoji"], "fluent-emoji-flat"),
        ("icons.rocket_emoji", "Rocket Emoji", "assets/icons_cache/fluent-emoji-flat_rocket.svg", ["rocket", "launch", "growth", "emoji"], "fluent-emoji-flat"),
    ]:
        if (BASE / path).exists() and aid not in {e["id"] for e in entries}:
            e = _icon_entry(aid.replace("icons.", ""), f"{icon_id}:x", name, path, tags)
            e["id"] = aid
            entries.append(e)

    # top up from live Iconify collections until we hit the target
    for prefix in ICON_COLLECTIONS:
        if len(entries) >= ICON_TARGET:
            break
        names = _collection_icon_names(prefix)
        for i in range(0, len(names), 40):
            if len(entries) >= ICON_TARGET:
                break
            for nm, svg in _fetch_icon_batch(prefix, names[i : i + 40]).items():
                if len(entries) >= ICON_TARGET:
                    break
                fname = f"{_safe_cache_name(prefix)}_{_safe_cache_name(nm)}.svg"
                if fname in seen:
                    continue
                (ICONS_CACHE / fname).write_text(svg, encoding="utf-8")
                seen.add(fname)
                entries.append(_icon_entry(f"{prefix}_{nm}", f"{prefix}:{nm}", pretty(nm), f"assets/icons_cache/{fname}"))
    # --- per-topic coverage guarantee -------------------------------------
    # Every data-engineering scene keeps PER_TOPIC_ICON_TARGET *distinct* icons.
    # Previously generated topic icons are wiped first so re-runs stay exact; the
    # scene keyword is prefixed onto each cached file name so the filename-indexed
    # manifest tags the icon under that topic. Style variants of one glyph are
    # collapsed and candidates are relevance-ranked, so a topic keeps variety
    # instead of six weights of the same drawing.
    from build_manifest import extract_tags

    fill_keys = {tags[0] for _, tags in TOPICS}
    for p in list(ICONS_CACHE.glob("*.svg")):
        if p.stem.split("_", 1)[0] in fill_keys:
            p.unlink()

    def scene_have(scene_tags: list[str]) -> int:
        tset = {t.lower() for t in scene_tags}
        return sum(1 for p in ICONS_CACHE.glob("*.svg") if tset & set(extract_tags(p.stem)))

    def scene_glyphs(scene_tags: list[str]) -> dict[str, int]:
        """How many times each base glyph already appears in this scene."""
        tset = {t.lower() for t in scene_tags}
        out: dict[str, int] = {}
        for p in ICONS_CACHE.glob("*.svg"):
            if tset & set(extract_tags(p.stem)):
                g = _glyph_base(p.stem.split("_")[-1].lower())
                out[g] = out.get(g, 0) + 1
        return out

    for scene_name, scene_tags in TOPICS:
        have = scene_have(scene_tags)
        need = PER_TOPIC_ICON_TARGET - have
        if need <= 0:
            continue
        keywords = [w.lower() for k in (scene_name.replace("_", " "), *scene_tags) for w in k.split()]
        pool: list[str] = []
        for q in (scene_name.replace("_", " "), *scene_tags, *ICON_SCENE_EXTRA.get(scene_name, [])):
            pool.extend(_iconify_search(q))
        per_glyph = scene_glyphs(scene_tags)  # glyph -> current count in the scene
        # score every candidate, then walk best-first keeping at most
        # PER_GLYPH_CAP of each base glyph so the scene stays visually varied.
        scored: list[tuple[float, str, str]] = []
        for icon_id in dict.fromkeys(i for i in pool if ":" in i):
            prefix, nm = icon_id.split(":", 1)
            if _is_blocked_prefix(prefix):
                continue
            scored.append((_icon_relevance(icon_id, keywords), _glyph_base(nm.lower()), icon_id))
        scored.sort(key=lambda x: -x[0])
        ranked: list[str] = []
        picked: dict[str, int] = dict(per_glyph)
        for _score, glyph, icon_id in scored:
            if picked.get(glyph, 0) >= PER_GLYPH_CAP:
                continue
            picked[glyph] = picked.get(glyph, 0) + 1
            ranked.append(icon_id)
            if len(ranked) >= need:
                break
        fill_key = scene_tags[0]  # a tag the scene counts by — guarantees indexing
        candidates = ranked
        fetched: dict[str, str] = {}
        missing: list[str] = []
        for icon_id in candidates:  # reuse already-cached icons, fetch the rest in bulk
            prefix, nm = icon_id.split(":", 1)
            plain = ICONS_CACHE / f"{_safe_cache_name(prefix)}_{_safe_cache_name(nm)}.svg"
            if plain.exists():
                fetched[icon_id] = plain.read_text(encoding="utf-8")
            else:
                missing.append(icon_id)
        fetched.update(_fetch_icons_batched(missing))
        added = 0
        for icon_id in candidates:
            if added >= need:
                break
            svg = fetched.get(icon_id)
            if not svg:
                continue
            prefix, nm = icon_id.split(":", 1)
            fname = f"{fill_key}_{_safe_cache_name(prefix)}_{_safe_cache_name(nm)}.svg"
            if fname in seen:
                continue
            (ICONS_CACHE / fname).write_text(svg, encoding="utf-8")
            seen.add(fname)
            added += 1
        print(f"[icons] scene {scene_name}: +{added} (now {scene_have(scene_tags)})")

    print(f"[icons] aliases {ok}, total entries {len(entries)}")
    return entries


# ---------------------------------------------------------------------------
# 2. 3D MOTION SVG OVERLAYS (animated, standalone)
# ---------------------------------------------------------------------------
def _svg(body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920" '
        'preserveAspectRatio="xMidYMid slice" width="1080" height="1920">' + body + "</svg>"
    )


def _particles(c: str, n: int = 26) -> str:
    rng = np.random.default_rng(7)
    dots = ""
    for i in range(n):
        x, y, r = rng.integers(60, 1020), rng.integers(80, 1840), rng.integers(3, 11)
        d = round(float(rng.uniform(1.4, 3.2)), 2)
        dots += (
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"><animate attributeName="opacity" '
            f'values="0.15;0.9;0.15" dur="{d}s" repeatCount="indefinite"/>'
            f'<animateTransform attributeName="transform" type="translate" values="0 0; 0 -60; 0 0" '
            f'dur="{d*1.6:.2f}s" repeatCount="indefinite"/></circle>'
        )
    return _svg(f'<g fill-opacity="0.9">{dots}</g>')


def _waves(c: str) -> str:
    paths = ""
    for k in range(5):
        off = 160 * k
        paths += (
            f'<path d="M0 {900+off} C 270 {820+off}, 540 {980+off}, 810 {900+off} S 1080 {820+off}, 1080 {900+off}" '
            f'fill="none" stroke="{c}" stroke-width="{4-k*0.4:.1f}" stroke-opacity="0.5">'
            f'<animate attributeName="stroke-opacity" values="0.15;0.7;0.15" dur="{3+k*0.4:.1f}s" repeatCount="indefinite"/>'
            "</path>"
        )
    return _svg(paths)


def _stream(c: str, cols: int = 18) -> str:
    rng = np.random.default_rng(3)
    out = ""
    for i in range(cols):
        x = int(60 + i * (960 / max(1, cols - 1)))
        d = round(float(rng.uniform(1.2, 2.6)), 2)
        out += (
            f'<rect x="{x}" y="-300" width="6" height="300" rx="3" fill="{c}">'
            f'<animate attributeName="y" values="-300;1920" dur="{d}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0.85;0" dur="{d}s" repeatCount="indefinite"/></rect>'
        )
    return _svg(out)


def _rings(c: str) -> str:
    out = ""
    for k in range(4):
        out += (
            f'<circle cx="540" cy="960" r="60" fill="none" stroke="{c}" stroke-width="3">'
            f'<animate attributeName="r" values="60;520" dur="3.2s" begin="{k*0.8}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0.8;0" dur="3.2s" begin="{k*0.8}s" repeatCount="indefinite"/></circle>'
        )
    return _svg(out)


def _orbit(c: str, n: int = 10) -> str:
    out = ""
    for i in range(n):
        a = round(360 / n * i, 1)
        out += (
            f'<g transform="translate(540 960)"><g><animateTransform attributeName="transform" type="rotate" '
            f'from="{a}" to="{a+360}" dur="{6+i*0.3:.1f}s" repeatCount="indefinite"/>'
            f'<circle cx="360" cy="0" r="9" fill="{c}"/></g></g>'
        )
    return _svg(out)


def _chevrons(c: str, n: int = 7) -> str:
    out = ""
    for i in range(n):
        y = 220 + i * 220
        out += (
            f'<path d="M380 {y} L540 {y-70} L700 {y}" fill="none" stroke="{c}" stroke-width="7" stroke-linecap="round">'
            f'<animate attributeName="opacity" values="0.1;1;0.1" dur="1.6s" begin="{i*0.18:.2f}s" repeatCount="indefinite"/></path>'
        )
    return _svg(out)


def _hexgrid(c: str) -> str:
    out = ""

    def hexagon(cx, cy, r):
        return " ".join(f"{cx + r*math.cos(math.radians(a))},{cy + r*math.sin(math.radians(a))}" for a in range(0, 360, 60))

    for row in range(8):
        for col in range(5):
            cx = 140 + col * 210 + (105 if row % 2 else 0)
            cy = 140 + row * 182
            out += (f'<polygon points="{hexagon(cx, cy, 78)}" fill="none" stroke="{c}" stroke-width="2">'
                    f'<animate attributeName="stroke-opacity" values="0.08;0.6;0.08" dur="2.6s" begin="{ (row+col)*0.15:.2f}s" repeatCount="indefinite"/></polygon>')
    return _svg(out)


def _beams(c: str, n: int = 9) -> str:
    out = ""
    for i in range(n):
        a = round(360 / n * i, 1)
        out += (f'<g transform="translate(540 960)"><g><animateTransform attributeName="transform" type="rotate" '
                f'from="{a}" to="{a+360}" dur="{10+i*0.5:.1f}s" repeatCount="indefinite"/>'
                f'<rect x="-6" y="-900" width="12" height="900" rx="6" fill="{c}" opacity="0.5"/></g></g>')
    return _svg(out)


def _bokeh(c: str, n: int = 16) -> str:
    rng = np.random.default_rng(11)
    out = ""
    for i in range(n):
        x, y, r = rng.integers(80, 1000), rng.integers(100, 1820), rng.integers(30, 130)
        d = round(float(rng.uniform(4, 8)), 1)
        out += (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity="0.16" filter="blur(8px)">'
                f'<animate attributeName="cy" values="{y};{y-120};{y}" dur="{d}s" repeatCount="indefinite"/></circle>')
    return _svg(out)


def _radar(c: str) -> str:
    return _svg(
        f'<g transform="translate(540 960)">'
        f'<circle r="420" fill="none" stroke="{c}" stroke-width="2" opacity="0.35"/>'
        f'<circle r="280" fill="none" stroke="{c}" stroke-width="2" opacity="0.25"/>'
        f'<circle r="140" fill="none" stroke="{c}" stroke-width="2" opacity="0.2"/>'
        f'<path d="M0 0 L420 0 A420 420 0 0 1 297 297 Z" fill="{c}" opacity="0.28">'
        f'<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="4s" repeatCount="indefinite"/></path></g>'
    )


def _equalizer(c: str, bars: int = 22) -> str:
    rng = np.random.default_rng(5)
    out = ""
    for i in range(bars):
        x = 80 + i * 42
        h = int(rng.integers(120, 640))
        d = round(float(rng.uniform(0.7, 1.6)), 2)
        out += (f'<rect x="{x}" y="{1760-h}" width="24" height="{h}" rx="8" fill="{c}" opacity="0.75">'
                f'<animate attributeName="height" values="{h};{int(h*0.35)};{h}" dur="{d}s" repeatCount="indefinite"/></rect>')
    return _svg(out)


def _mesh(c: str, nodes: int = 18) -> str:
    rng = np.random.default_rng(9)
    pts = [(int(rng.integers(90, 990)), int(rng.integers(180, 1740))) for _ in range(nodes)]
    out = ""
    for i in range(nodes):
        for j in range(i + 1, nodes):
            if (i * 7 + j * 3) % 4 == 0:
                out += (f'<line x1="{pts[i][0]}" y1="{pts[i][1]}" x2="{pts[j][0]}" y2="{pts[j][1]}" '
                        f'stroke="{c}" stroke-width="1.4" opacity="0.25"><animate attributeName="opacity" '
                        f'values="0.06;0.4;0.06" dur="{2+ (i+j)%5 *0.4:.1f}s" repeatCount="indefinite"/></line>')
    for x, y in pts:
        out += f'<circle cx="{x}" cy="{y}" r="7" fill="{c}" opacity="0.85"/>'
    return _svg(out)


def _confetti(c: str, n: int = 60) -> str:
    rng = np.random.default_rng(13)
    out = ""
    for i in range(n):
        x, y = int(rng.integers(40, 1040)), int(rng.integers(-200, 200))
        rot = int(rng.integers(0, 360))
        d = round(float(rng.uniform(2.5, 5.5)), 2)
        out += (f'<rect x="{x}" y="{y}" width="14" height="22" rx="3" fill="{c}" opacity="0.8" '
                f'transform="rotate({rot} {x} {y})"><animate attributeName="y" values="-200;1920" dur="{d}s" '
                f'repeatCount="indefinite"/></rect>')
    return _svg(out)


def _starlines(c: str, n: int = 90) -> str:
    rng = np.random.default_rng(17)
    out = ""
    for i in range(n):
        x, y = int(rng.integers(0, 1080)), int(rng.integers(0, 1920))
        d = round(float(rng.uniform(0.6, 1.8)), 2)
        out += (f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y-120}" stroke="{c}" stroke-width="2" opacity="0.6">'
                f'<animate attributeName="y1" values="{y};1920" dur="{d}s" repeatCount="indefinite"/>'
                f'<animate attributeName="y2" values="{y-120};1800" dur="{d}s" repeatCount="indefinite"/></line>')
    return _svg(out)


def _pulse_border(c: str) -> str:
    return _svg(
        f'<rect x="34" y="34" width="1012" height="1852" rx="40" fill="none" stroke="{c}" stroke-width="6">'
        f'<animate attributeName="stroke-opacity" values="0.15;0.9;0.15" dur="2.4s" repeatCount="indefinite"/></rect>'
        f'<rect x="52" y="52" width="976" height="1816" rx="32" fill="none" stroke="{c}" stroke-width="2" opacity="0.4"/>'
    )


def _binary_rain(c: str, cols: int = 14) -> str:
    rng = np.random.default_rng(23)
    out = ""
    for i in range(cols):
        x = int(70 + i * (940 / max(1, cols - 1)))
        d = round(float(rng.uniform(2.2, 4.2)), 2)
        digits = "".join(str(int(rng.integers(0, 2))) for _ in range(12))
        out += (f'<text x="{x}" y="-260" fill="{c}" font-family="monospace" font-size="28" opacity="0.7">'
                f'{"".join(d + chr(10) for d in digits)}'
                f'<animate attributeName="y" values="-260;1920" dur="{d}s" repeatCount="indefinite"/></text>')
    return _svg(out)


def _gradient_wave(c1: str, c2: str) -> str:
    return _svg(
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>'
        f'<path d="M0 1300 C 300 1120, 500 1500, 780 1280 S 1080 1100, 1080 1200 L1080 1920 L0 1920 Z" fill="url(#g)" opacity="0.5">'
        f'<animate attributeName="opacity" values="0.25;0.7;0.25" dur="5s" repeatCount="indefinite"/></path>'
        f'<path d="M0 1420 C 340 1300, 540 1620, 820 1440 S 1080 1300, 1080 1380 L1080 1920 L0 1920 Z" fill="url(#g)" opacity="0.35">'
        f'<animate attributeName="opacity" values="0.6;0.2;0.6" dur="5s" repeatCount="indefinite"/></path>'
    )


def _strobescan(c: str) -> str:
    return _svg(
        f'<rect x="0" y="0" width="1080" height="8" fill="{c}" opacity="0.7">'
        f'<animate attributeName="y" values="0;1920" dur="2.2s" repeatCount="indefinite"/></rect>'
        f'<rect x="0" y="0" width="1080" height="140" fill="{c}" opacity="0.12">'
        f'<animate attributeName="y" values="-140;1920" dur="2.2s" repeatCount="indefinite"/></rect>'
    )


def _circuit(c: str) -> str:
    out = ""
    rng = np.random.default_rng(31)
    for i in range(14):
        y = 120 + i * 130
        x0 = int(rng.integers(40, 300))
        x1 = int(rng.integers(700, 1040))
        out += (f'<path d="M{x0} {y} H{(x0+x1)//2} V{y+ (60 if i%2 else -60)} H{x1}" fill="none" stroke="{c}" '
                f'stroke-width="3" opacity="0.35"><animate attributeName="stroke-opacity" values="0.1;0.6;0.1" '
                f'dur="{2+ (i%5)*0.4:.1f}s" repeatCount="indefinite"/></path>'
                f'<circle cx="{x0}" cy="{y}" r="6" fill="{c}"/><circle cx="{x1}" cy="{y}" r="6" fill="{c}"/>')
    return _svg(out)


def _isometric(c: str) -> str:
    return _svg('<defs><pattern id="ig" width="120" height="60" patternUnits="userSpaceOnUse">'
                f'<path d="M0 30 L60 0 L120 30 L60 60 Z" fill="none" stroke="{c}" stroke-width="1.2" opacity="0.35"/></pattern></defs>'
                '<rect width="1080" height="1920" fill="url(#ig)"><animateTransform attributeName="transform" type="translate" '
                'values="0 0; 60 30; 0 0" dur="6s" repeatCount="indefinite"/></rect>')


# (slug, label, archetype-tags, builder(color, alt_color) -> svg)
MOTION_ARCHETYPES: list[tuple[str, str, list[str], object]] = [
    ("particles", "Spark Particles", ["particles", "spark", "energy", "dust"], lambda c, a: _particles(c)),
    ("waves", "Energy Waves", ["waves", "flow", "ambient", "data"], lambda c, a: _waves(c)),
    ("stream", "Data Stream", ["stream", "matrix", "data", "pipeline"], lambda c, a: _stream(c)),
    ("rings", "Pulse Rings", ["rings", "pulse", "focus", "radar"], lambda c, a: _rings(c)),
    ("orbit", "Orbit Nodes", ["orbit", "nodes", "network", "satellite"], lambda c, a: _orbit(c)),
    ("chevrons", "Flow Chevrons", ["chevrons", "arrows", "direction", "pipeline"], lambda c, a: _chevrons(c)),
    ("hexgrid", "Hex Grid", ["hex", "grid", "tech", "backdrop"], lambda c, a: _hexgrid(c)),
    ("beams", "Light Beams", ["beams", "light", "cinematic", "stage"], lambda c, a: _beams(c)),
    ("bokeh", "Bokeh Orbs", ["bokeh", "orbs", "ambient", "blur"], lambda c, a: _bokeh(c)),
    ("radar", "Radar Sweep", ["radar", "sweep", "scan", "monitor"], lambda c, a: _radar(c)),
    ("equalizer", "Equalizer Bars", ["equalizer", "audio", "music", "bars"], lambda c, a: _equalizer(c)),
    ("mesh", "Network Mesh", ["mesh", "network", "graph", "nodes"], lambda c, a: _mesh(c)),
    ("confetti", "Confetti Burst", ["confetti", "celebrate", "success", "party"], lambda c, a: _confetti(c)),
    ("starlines", "Starfield Warp", ["stars", "warp", "space", "speed"], lambda c, a: _starlines(c)),
    ("pulseborder", "Pulse Border", ["border", "frame", "pulse", "ui"], lambda c, a: _pulse_border(c)),
    ("binaryrain", "Binary Rain", ["binary", "code", "matrix", "terminal"], lambda c, a: _binary_rain(c)),
    ("gradwave", "Gradient Wave", ["gradient", "wave", "background", "soft"], lambda c, a: _gradient_wave(c, a)),
    ("scanline", "Scanline Sweep", ["scan", "scanline", "crt", "tech"], lambda c, a: _strobescan(c)),
    ("circuit", "Circuit Traces", ["circuit", "pcb", "hardware", "traces"], lambda c, a: _circuit(c)),
    ("isogrid", "Isometric Grid", ["isometric", "grid", "backdrop", "3d"], lambda c, a: _isometric(c)),
]
_BUSY_MOTION = {"particles", "confetti", "bokeh", "starlines", "mesh", "equalizer"}


def build_motion() -> list[dict]:
    entries = []
    # keep pre-existing reference backdrops
    for name, label, tags in [
        ("banking_pipeline", "Banking Pipeline Backdrop", ["backdrop", "reference", "etl", "banking"]),
        ("cinematic", "Cinematic Backdrop", ["backdrop", "reference", "cinematic"]),
        ("corporate", "Corporate Backdrop", ["backdrop", "reference", "corporate"]),
        ("pipeline", "Pipeline Backdrop", ["backdrop", "reference", "pipeline"]),
    ]:
        p = ASSETS / "reference_etl" / f"{name}.png"
        if p.exists():
            entries.append({
                "id": f"motion.{name}", "kind": "motion", "name": label, "path": f"assets/reference_etl/{name}.png",
                "tags": tags, "role": "effect", "mood": "neutral", "category": "motion",
                "use_when": tags, "avoid_with": [], "meta": {"source": "reference_etl"},
            })
    # wipe previously generated overlays so the manifest count stays exact
    for p in MOTION_DIR.glob("*.svg"):
        p.unlink()
    for slug, label, tags, fn in MOTION_ARCHETYPES:
        for elt in SCENE_COLORS:  # 6 accent colours
            cslug, chex, cmood, ctags = elt
            alt = COLORS[(COLORS.index(elt) + 8) % len(COLORS)][1]
            for sc_slug, sc_tags in TOPICS:  # every topic x colour x archetype
                stem = "_".join([slug, cslug, sc_slug, *_supp_tokens(sc_tags)])
                svg = _decorate(fn(chex, alt), sc_slug.upper(), chex, _seed(slug, cslug, sc_slug))
                (MOTION_DIR / f"{stem}.svg").write_text(svg, encoding="utf-8")
                entries.append({
                    "id": f"motion.{stem}", "kind": "motion",
                    "name": f"{label} {pretty(sc_slug)} {cslug.title()}",
                    "path": f"assets/3d_motion/{stem}.svg",
                    "tags": sorted(set(tags) | set(ctags) | set(sc_tags) | {"3d", "overlay", "motion", "topic"}),
                    "role": "effect", "mood": cmood, "category": "motion",
                    "use_when": sorted(set(tags) | set(sc_tags))[:6],
                    "avoid_with": ["dense_code", "caption_dense"] if slug in _BUSY_MOTION else [],
                    "meta": {"archetype": slug, "color": cslug, "scene": sc_slug},
                })
    print(f"[motion] {len(entries)} overlays")
    return entries


# ---------------------------------------------------------------------------
# 3. SFX (procedural synthesis)
# ---------------------------------------------------------------------------
SR = 44100


def _write_wav(name: str, audio: np.ndarray) -> None:
    audio = np.asarray(audio, dtype=np.float32)
    peak = float(np.max(np.abs(audio)) or 1.0)
    pcm = np.int16(audio / peak * 32767 * 0.85)
    with wave.open(str(SFX_DIR / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _env(n: int, a=0.01, d=0.2) -> np.ndarray:
    t = np.linspace(0, 1, n)
    at = max(1, int(n * a))
    dt = max(1, int(n * d))
    e = np.ones(n)
    e[:at] = np.linspace(0, 1, at)
    e[-dt:] = np.linspace(1, 0, dt)
    return e


def _tone(freq, dur, kind="sine", a=0.01, d=0.4):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    if kind == "sine":
        w = np.sin(2 * np.pi * freq * t)
    elif kind == "tri":
        w = 2 * np.abs(2 * (t * freq - np.floor(t * freq + 0.5))) - 1
    else:
        w = np.sign(np.sin(2 * np.pi * freq * t))
    return w * _env(len(t), a, d)


def _sweep(f0, f1, dur, a=0.01, d=0.4):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = np.linspace(f0, f1, len(t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * _env(len(t), a, d)


def _noise(dur, a=0.005, d=0.4):
    n = int(SR * dur)
    return np.random.default_rng(1).uniform(-1, 1, n) * _env(n, a, d)


def _mix(*parts) -> np.ndarray:
    n = max(len(p) for p in parts)
    out = np.zeros(n, dtype=np.float64)
    for p in parts:
        out[: len(p)] += p
    return out


def _note_seq(freqs, note_dur: float, kind: str = "sine", a: float = 0.004, d: float = 0.5) -> np.ndarray:
    parts = [np.zeros(int(SR * 0.012), dtype=np.float32)]
    for f in freqs:
        parts.append(_tone(f, note_dur, kind, a, d))
    return np.concatenate(parts)


def _chord(root: float, intervals, dur: float) -> np.ndarray:
    sig = np.zeros(int(SR * dur), dtype=np.float32)
    for iv in intervals:
        sig = _mix(sig, _tone(root * (2 ** (iv / 12)), dur, "sine", 0.008, 0.5))
    return sig


def _arp(root: float, pattern: str, note_dur: float) -> np.ndarray:
    ivs = [0, 4, 7, 12]
    if pattern == "down":
        ivs = ivs[::-1]
    elif pattern == "updown":
        ivs = [0, 4, 7, 12, 7, 4]
    elif pattern == "spread":
        ivs = [0, 7, 12, 16]
    return _note_seq([root * (2 ** (iv / 12)) for iv in ivs], note_dur)


CHORD_TYPES = [("major", (0, 4, 7)), ("minor", (0, 3, 7)), ("sus", (0, 5, 7)),
               ("dim", (0, 3, 6)), ("aug", (0, 4, 8))]
ARP_PATTERNS = [("up", "Up"), ("down", "Down"), ("updown", "Up-Down"), ("spread", "Spread")]
DE_SFX_EVENTS = [
    ("start", ["start", "launch", "intro"], lambda: _sweep(300, 1600, 0.28, 0.01, 0.6)),
    ("complete", ["complete", "success", "done"],
     lambda: _tone(660, 0.4, "sine", 0.004, 0.7) + _tone(990, 0.4, "sine", 0.004, 0.7) * 0.6),
    ("error", ["error", "fail", "alert"], lambda: _tone(140, 0.32, "square", 0.003, 0.8)),
    ("transition", ["transition", "whoosh", "move"], lambda: _sweep(1800, 400, 0.22, 0.01, 0.6)),
    ("notify", ["notify", "alert", "ping"],
     lambda: np.concatenate([_tone(1180, 0.1, "sine", 0.003, 0.5), _tone(1560, 0.18, "sine", 0.003, 0.6)])),
    ("tick", ["tick", "ui", "timer"], lambda: _tone(2200, 0.03, "tri", 0.001, 0.95)),
]


SFX_SPECS = [
    ("ui_click", "UI Click", ["click", "ui", "tap"], lambda: _tone(1800, 0.05, "tri", 0.002, 0.9)),
    ("ui_tick", "UI Tick", ["tick", "ui", "timer"], lambda: _tone(2600, 0.03, "tri", 0.001, 0.95)),
    ("ui_toggle", "UI Toggle", ["toggle", "switch", "ui"], lambda: _tone(900, 0.09, "tri", 0.004, 0.7)),
    ("pop_snap", "Pop Snap", ["pop", "snap", "ui"], lambda: _sweep(1400, 240, 0.08, 0.002, 0.8)),
    ("swoosh_up", "Swoosh Up", ["swoosh", "transition", "up"], lambda: _sweep(300, 3200, 0.35, 0.02, 0.7)),
    ("swoosh_down", "Swoosh Down", ["swoosh", "transition", "down"], lambda: _sweep(3000, 260, 0.35, 0.02, 0.7)),
    ("whoosh_soft", "Whoosh Soft", ["whoosh", "transition", "soft"], lambda: (_noise(0.3, 0.01, 0.8) * 0.5 + _sweep(400, 1800, 0.3) * 0.5)),
    ("whoosh_hard", "Whoosh Hard", ["whoosh", "transition", "impact"], lambda: (_noise(0.25, 0.004, 0.7) + _sweep(700, 120, 0.25)) * 0.8),
    ("riser", "Riser Tension", ["riser", "tension", "buildup"], lambda: _sweep(180, 2400, 1.2, 0.05, 0.5)),
    ("impact_boom", "Impact Boom", ["impact", "boom", "hit"], lambda: _mix(_tone(70, 0.5, "sine", 0.002, 0.9), _noise(0.4, 0.001, 0.9) * 0.4)),
    ("sub_boom", "Sub Boom", ["sub", "boom", "bass"], lambda: _tone(45, 0.7, "sine", 0.005, 0.85)),
    ("success_chime", "Success Chime", ["success", "chime", "reward"],
     lambda: _tone(660, 0.5, "sine", 0.004, 0.8) + _tone(990, 0.5, "sine", 0.004, 0.8) * 0.6 + _tone(1320, 0.5, "sine", 0.004, 0.8) * 0.4),
    ("bell", "Bell", ["bell", "notify", "ring"], lambda: _tone(880, 0.7, "sine", 0.003, 0.85) + _tone(1318, 0.7, "sine", 0.003, 0.85) * 0.5),
    ("notification", "Notification", ["notify", "alert", "pop"],
     lambda: np.concatenate([_tone(1180, 0.12, "sine", 0.004, 0.5), _tone(1560, 0.2, "sine", 0.004, 0.7)])),
    ("coin", "Coin Collect", ["coin", "reward", "game"],
     lambda: np.concatenate([_tone(988, 0.08, "tri", 0.002, 0.6), _tone(1319, 0.25, "tri", 0.002, 0.7)])),
    ("error_buzz", "Error Buzz", ["error", "fail", "buzz"], lambda: _tone(130, 0.35, "square", 0.003, 0.8)),
    ("alert_ping", "Alert Ping", ["alert", "warning", "attention"], lambda: np.concatenate([_tone(1400, 0.1, "sine", 0.002, 0.6)] * 2)),
    ("glitch", "Glitch", ["glitch", "digital", "error"], lambda: _noise(0.18, 0.001, 0.6) * np.sign(np.sin(2 * np.pi * 40 * np.linspace(0, 1, int(SR * 0.18))))),
    ("zap", "Zap", ["zap", "electric", "energy"], lambda: _mix(_sweep(2400, 400, 0.15, 0.001, 0.7) * 0.9, _noise(0.12) * 0.3)),
    ("laser", "Laser", ["laser", "sci-fi", "beam"], lambda: _sweep(3200, 700, 0.2, 0.001, 0.6)),
    ("key_tick", "Key Tick", ["tick", "typing", "keyboard"], lambda: _noise(0.02, 0.001, 0.9) * 0.7 + _tone(2200, 0.02, "tri", 0.001, 0.9)),
    ("heartbeat", "Heartbeat", ["heartbeat", "pulse", "thump"],
     lambda: np.concatenate([_tone(60, 0.12, "sine", 0.002, 0.8), np.zeros(int(SR * 0.08)), _tone(55, 0.14, "sine", 0.002, 0.8)])),
    ("sparkle", "Sparkle", ["sparkle", "magic", "shimmer"],
     lambda: _tone(1760, 0.35, "sine", 0.002, 0.7) + _tone(2637, 0.35, "sine", 0.002, 0.7) * 0.5),
    ("camera_shutter", "Camera Shutter", ["camera", "shutter", "photo"], lambda: (_noise(0.05, 0.001, 0.5) + _noise(0.05, 0.001, 0.5)) * 0.8),
    ("swipe", "Swipe", ["swipe", "gesture", "transition"], lambda: _noise(0.22, 0.02, 0.7) * 0.6 + _sweep(600, 1200, 0.22) * 0.4),
    ("tape_stop", "Tape Stop", ["tape", "stop", "retro"], lambda: _sweep(1200, 60, 0.5, 0.01, 0.6)),
]
_SFX_ALERT = ("error", "fail", "buzz", "glitch", "danger")
_SFX_WARN = ("alert", "warning", "attention")
_SFX_SUCCESS = ("success", "chime", "coin", "reward", "notify", "bell")


def _sfx_tags(freq: int | None, dur: float | None, extra: list[str]) -> list[str]:
    tags = {"sfx", *extra}
    if freq is not None:
        if freq < 250:
            tags |= {"bass", "sub", "impact", "low"}
        elif freq < 800:
            tags |= {"mid", "ui", "tone"}
        else:
            tags |= {"high", "bright", "notify", "ui"}
    if dur is not None:
        if dur <= 0.1:
            tags.add("short")
        elif dur >= 0.4:
            tags |= {"long", "ambience"}
    return sorted(tags)


def _sfx_mood(extra: list[str]) -> str:
    joined = " ".join(extra).lower()
    if any(t in joined for t in _SFX_ALERT):
        return "alert"
    if any(t in joined for t in _SFX_WARN):
        return "warning"
    if any(t in joined for t in _SFX_SUCCESS):
        return "success"
    return "neutral"


def _sfx_entry(slug: str, label: str, tags: list[str]) -> dict:
    return {
        "id": f"sfx.{slug}", "kind": "sfx", "name": label, "path": f"assets/sfx/{slug}.wav",
        "tags": tags, "role": "sfx", "mood": _sfx_mood(tags), "category": "audio",
        "use_when": [t for t in tags if t not in ("sfx",)][:6], "avoid_with": [],
        "meta": {"source": "synth"},
    }


MANUAL_SFX = {"lofi_cyber_bgm", "dark_cyber_suspense", "upbeat_electro_pulse",
              "marker_scribble", "sticky_pop"}


def build_sfx() -> list[dict]:
    entries: list[dict] = []
    # wipe generated wavs (keep the hand-crafted beds) so the count stays exact
    for p in SFX_DIR.glob("*.wav"):
        if p.stem not in MANUAL_SFX:
            p.unlink()

    def full() -> bool:
        return len(entries) >= SFX_TARGET

    def add(slug: str, label: str, tags: list[str], audio) -> None:
        if full():
            return
        _write_wav(slug, audio())
        entries.append(_sfx_entry(slug, label, tags))

    # 1) hand-crafted beds already on disk (indexed as-is, kept from git history)
    for slug, label, tags in [
        ("lofi_cyber_bgm", "Lofi Cyber BGM", ["bgm", "lofi", "calm"]),
        ("dark_cyber_suspense", "Dark Cyber Suspense", ["bgm", "suspense", "tension"]),
        ("upbeat_electro_pulse", "Upbeat Electro Pulse", ["bgm", "upbeat", "energetic"]),
        ("marker_scribble", "Marker Scribble", ["scribble", "draw", "whiteboard"]),
        ("sticky_pop", "Sticky Pop", ["pop", "sticky", "ui"]),
    ]:
        if (SFX_DIR / f"{slug}.wav").exists():
            entries.append(_sfx_entry(slug, label, tags))

    # 2) named one-shots
    for slug, label, tags, fn in SFX_SPECS:
        add(slug, label, tags, fn)

    # 3) data-engineering scene cues (topic priority: 25 scenes x 6 events)
    for sc_slug, sc_tags in TOPICS:
        supp = "_".join(_supp_tokens(sc_tags))
        for ev, evtags, fn in DE_SFX_EVENTS:
            stem = f"de_{sc_slug}_{ev}" + (f"_{supp}" if supp else "")
            add(stem, f"{pretty(sc_slug)} {pretty(ev)}",
                ["sfx", "de_scene", sc_slug] + evtags, fn)

    # 4) musical families
    roots = [110.0 * (2 ** (i / 12)) for i in range(15)]
    for cd_slug, ivs in CHORD_TYPES:
        for r in roots:
            for d in (0.3, 0.5, 0.75, 1.0):
                if full():
                    break
                add(f"chord_{cd_slug}_{int(r)}hz_{int(d * 1000)}ms",
                    f"{pretty(cd_slug)} Chord {int(r)} Hz {int(d * 1000)} ms",
                    ["sfx", "chord", "musical", cd_slug, "tone"],
                    (lambda ivs=ivs, r=r, d=d: _chord(r, ivs, d)))
    for pat, plabel in ARP_PATTERNS:
        for r in roots:
            for nd in (0.09, 0.13, 0.2):
                if full():
                    break
                add(f"arp_{pat}_{int(r)}hz_{int(nd * 1000)}ms",
                    f"{plabel} Arp {int(r)} Hz {int(nd * 1000)} ms",
                    ["sfx", "arp", "musical", pat, "tone"],
                    (lambda r=r, pat=pat, nd=nd: _arp(r, pat, nd)))

    # 5) noise textures
    for i, d in enumerate((0.2, 0.35, 0.5, 0.75, 1.0, 1.4)):
        add(f"noise_tex_{int(d * 1000)}ms", f"Noise Texture {int(d * 1000)} ms",
            _sfx_tags(400, d, ["noise", "texture", "ambient"]),
            (lambda d=d: _noise(d, 0.01, 0.8) * 0.7))

    # 6) tone grid (fills the remainder)
    kinds = {"sine": ["soft", "ambient"], "tri": ["bright", "retro"], "square": ["chip", "arcade"]}
    freqs = list(range(80, 2010, 20))
    durs = [0.04, 0.08, 0.12, 0.2, 0.3, 0.45, 0.65, 0.9]
    for kind, ktags in kinds.items():
        for f in freqs:
            for d in durs:
                if full():
                    break
                add(f"tone_{kind}_{f}hz_{int(d * 1000)}ms",
                    f"{ktags[0].title()} Tone {f} Hz {int(d * 1000)} ms",
                    _sfx_tags(f, d, ktags + ["tone"]),
                    (lambda f=f, d=d, kind=kind: _tone(f, d, kind, 0.005, 0.6)))

    # 7) sweeps (any remainder)
    for f0, f1 in [(180, 2400), (300, 3200), (3000, 260), (2400, 400), (600, 1200),
                   (1200, 60), (400, 1800), (90, 900), (2600, 200), (700, 120), (3200, 700), (60, 1200)]:
        for d in (0.15, 0.3, 0.5, 0.75, 1.0, 1.3):
            if full():
                break
            add(f"sweep_{f0}to{f1}hz_{int(d * 1000)}ms",
                f"Sweep {f0}-{f1} Hz {int(d * 1000)} ms",
                _sfx_tags(f1, d, ["sweep", "transition", "riser", "whoosh"]),
                (lambda f0=f0, f1=f1, d=d: _sweep(f0, f1, d)))
    print(f"[sfx] {len(entries)} sounds")
    return entries


# ---------------------------------------------------------------------------
# 4. FONTS
# ---------------------------------------------------------------------------
FONT_SPECS = [
    ("Poppins-Regular.ttf", "Poppins Regular", "ofl/poppins/Poppins-Regular.ttf", ["sans", "heading", "modern"]),
    ("Poppins-Bold.ttf", "Poppins Bold", "ofl/poppins/Poppins-Bold.ttf", ["sans", "bold", "heading"]),
    ("Lato-Regular.ttf", "Lato Regular", "ofl/lato/Lato-Regular.ttf", ["sans", "body", "clean"]),
    ("Lato-Bold.ttf", "Lato Bold", "ofl/lato/Lato-Bold.ttf", ["sans", "bold", "body"]),
    ("BebasNeue-Regular.ttf", "Bebas Neue", "ofl/bebasneue/BebasNeue-Regular.ttf", ["display", "condensed", "poster"]),
    ("Anton-Regular.ttf", "Anton", "ofl/anton/Anton-Regular.ttf", ["display", "bold", "impact"]),
    ("Inter-Variable.ttf", "Inter Variable", "ofl/inter/Inter%5Bopsz,wght%5D.ttf", ["sans", "ui", "modern"]),
    ("JetBrainsMono-Variable.ttf", "JetBrains Mono Variable", "ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf", ["mono", "code", "terminal"]),
]
FONT_BASES = [
    "https://cdn.jsdelivr.net/gh/google/fonts@main/",
    "https://raw.githubusercontent.com/google/fonts/main/",
]
MAX_FONT_BYTES = 3_000_000  # skip giant CJK/specialty faces to keep the repo lean
FONT_LIST_FILE = Path(__file__).resolve().parent / "fonts_ofl.txt"


def _load_font_paths() -> list[str]:
    try:
        return [ln.strip() for ln in FONT_LIST_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except Exception:
        return []


def _font_tags(family: str) -> list[str]:
    n = family.lower()
    tags = {"google", "font"}
    if any(k in n for k in ("mono", "code")):
        tags |= {"mono", "code", "terminal"}
    if any(k in n for k in ("serif", "garamond", "caslon", "baskerville", "playfair", "merriweather", "rokkitt", "rufina", "vollkorn")):
        tags.add("serif")
    if any(k in n for k in ("display", "poster", "black", "bungee", "anton", "bebas", "staatliches", "sigmar", "squada")):
        tags |= {"display", "heading", "poster"}
    if any(k in n for k in ("script", "hand", "brush", "calligraph", "caveat", "pacifico", "yellowtail", "tangerine", "pinyon", "zeyada")):
        tags |= {"script", "handwritten", "elegant"}
    if any(k in n for k in ("tech", "orbitron", "oxanium", "sci", "nova", "unbounded")):
        tags |= {"tech", "futuristic", "heading"}
    if "condensed" in n:
        tags.add("condensed")
    if "italic" in n:
        tags.add("italic")
    if not ({"serif", "mono", "script", "display"} & tags):
        tags.add("sans")
    return sorted(tags)


def _font_mood(tags: list[str]) -> str:
    if "display" in tags or "poster" in tags:
        return "warning"
    if "success" in tags:
        return "success"
    return "neutral"


def _font_use_when(tags: list[str]) -> list[str]:
    base = [t for t in tags if t in ("heading", "body", "caption", "code", "terminal", "poster", "elegant", "ui", "condensed")]
    return base or ["body"]


def _font_avoid(tags: list[str]) -> list[str]:
    if "script" in tags or "handwritten" in tags:
        return ["code_block", "dense_ui"]
    if "display" in tags or "poster" in tags:
        return ["long_body_text"]
    if "mono" in tags:
        return ["marketing_headline"]
    return []


def _safe_font_name(rel: str) -> tuple[str, str]:
    base = rel.split("/")[-1]
    stem = re.sub(r"[^A-Za-z0-9]+", "_", base[:-4]).strip("_")
    fname = f"{stem}.ttf"
    label = re.sub(r"\s+", " ", re.sub(r"([a-z])([A-Z])", r"\1 \2", base[:-4].replace("-", " "))).strip()
    return fname, label


def _download_font(rel: str, dst: Path) -> bool:
    if dst.exists() and 2000 < dst.stat().st_size <= MAX_FONT_BYTES:
        return True
    for base in FONT_BASES:
        try:
            r = requests.get(base + rel, timeout=25)
            if r.status_code == 200 and 2000 < len(r.content) <= MAX_FONT_BYTES and r.content[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"):
                dst.write_bytes(r.content)
                return True
        except Exception:
            continue
    return dst.exists() and 2000 < dst.stat().st_size <= MAX_FONT_BYTES


def build_fonts() -> list[dict]:
    entries: list[dict] = []

    def add(fname: str, label: str, tags: list[str]) -> None:
        entries.append({
            "id": "fonts." + re.sub(r"[^a-z0-9]+", "_", fname.lower()).strip("_"),
            "kind": "font", "name": label, "path": f"assets/fonts/{fname}",
            "tags": sorted(set(tags)), "role": "text", "mood": _font_mood(tags), "category": "font",
            "use_when": _font_use_when(tags), "avoid_with": _font_avoid(tags),
            "meta": {"family": label},
        })

    for fname, label, tags in [
        ("DejaVuSans.ttf", "DejaVu Sans (UI)", ["sans", "heading", "caption", "ui"]),
        ("DejaVuSans-Bold.ttf", "DejaVu Sans Bold", ["sans", "bold", "heading"]),
        ("DejaVuSansMono.ttf", "DejaVu Sans Mono", ["mono", "code", "terminal"]),
    ]:
        add(fname, label, tags)
    seen: set[str] = {e["path"].split("/")[-1] for e in entries}

    for fname, label, rel, tags in FONT_SPECS:
        if _download_font(rel, FONTS_DIR / fname) and fname not in seen:
            add(fname, label, tags)
            seen.add(fname)

    for rel in _load_font_paths():
        if len(entries) >= FONT_TARGET:
            break
        fname, label = _safe_font_name(rel)
        if fname in seen:
            continue
        if _download_font(rel, FONTS_DIR / fname):
            add(fname, label, _font_tags(rel.split("/")[1]))
            seen.add(fname)
    print(f"[fonts] {len(entries)} fonts")
    return entries


# ---------------------------------------------------------------------------
# 5. THEME PALETTES
# ---------------------------------------------------------------------------
def _hsl(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))


HUE_NAMES = ["red", "orange", "amber", "yellow", "lime", "green", "emerald", "teal", "cyan", "sky", "blue", "indigo", "violet", "purple", "fuchsia", "pink", "rose", "crimson", "brown", "graphite"]
PALETTE_STYLES: list[tuple[str, str, list[str], bool, str]] = [
    ("neon", "Neon", ["neon", "dark", "glow", "tech"], False, "neutral"),
    ("pastel", "Pastel", ["pastel", "soft", "light", "friendly"], True, "neutral"),
    ("corporate", "Corporate", ["corporate", "business", "clean"], False, "neutral"),
    ("retro", "Retro", ["retro", "vintage", "warm"], False, "neutral"),
    ("cyberpunk", "Cyberpunk", ["cyberpunk", "edgy", "dark", "tech"], False, "alert"),
    ("minimal", "Minimal", ["minimal", "clean", "studio", "light"], True, "neutral"),
    ("lux", "Luxury", ["luxury", "gold", "premium"], False, "warning"),
    ("eco", "Eco", ["eco", "green", "calm", "nature"], False, "success"),
    ("sunset", "Sunset", ["sunset", "warm", "gradient", "creative"], False, "warning"),
    ("mono", "Mono", ["mono", "neutral", "slate", "corporate"], False, "neutral"),
    ("candy", "Candy", ["candy", "bright", "playful", "light"], True, "neutral"),
    ("aurora", "Aurora", ["aurora", "gradient", "cool", "dreamy"], False, "neutral"),
    ("magma", "Magma", ["magma", "hot", "bold", "energy"], False, "alert"),
    ("ice", "Ice", ["ice", "cool", "frost", "clean"], True, "neutral"),
    ("sand", "Sand", ["sand", "earthy", "warm", "calm"], True, "neutral"),
    ("plum", "Plum", ["plum", "purple", "rich", "elegant"], False, "neutral"),
    ("mint", "Mint", ["mint", "fresh", "light", "clean"], True, "success"),
    ("citrus", "Citrus", ["citrus", "bright", "fresh", "energy"], True, "warning"),
    ("berry", "Berry", ["berry", "sweet", "playful", "pink"], False, "neutral"),
    ("steel", "Steel", ["steel", "industrial", "cold", "corporate"], False, "neutral"),
    ("carbon", "Carbon", ["carbon", "dark", "pro", "tech"], False, "neutral"),
    ("glass", "Glass", ["glass", "translucent", "modern", "clean"], False, "neutral"),
    ("paper", "Paper", ["paper", "print", "soft", "light"], True, "neutral"),
    ("dusk", "Dusk", ["dusk", "muted", "evening", "calm"], False, "neutral"),
    ("noir", "Noir", ["noir", "mono", "cinematic", "dark"], False, "alert"),
]
# Six intensity variants per (style x hue) => 25 styles x 20 hues x 6 = 3000.
PALETTE_VARIANTS: list[tuple[str, str, float, float, list[str]]] = [
    ("base", "Base", 1.0, 1.0, ["balanced"]),
    ("soft", "Soft", 0.72, 1.04, ["soft", "calm"]),
    ("vivid", "Vivid", 1.25, 0.98, ["vivid", "bold"]),
    ("deep", "Deep", 1.0, 0.86, ["deep", "rich"]),
    ("pale", "Pale", 0.55, 1.12, ["pale", "airy"]),
    ("contrast", "Contrast", 1.12, 0.92, ["contrast", "punchy"]),
]


def build_palettes() -> list[dict]:
    entries = []
    fields = ["base", "surface", "surface_alt", "primary", "secondary", "accent", "success", "warning", "danger", "text", "text_muted", "grid", "glow"]
    # wipe previously generated palettes so the manifest count stays exact
    for p in PALETTE_DIR.glob("*.json"):
        p.unlink()
    stop = False
    for style, slabel, stags, light, smood in PALETTE_STYLES:
        if stop:
            break
        for hi in range(20):
            if stop:
                break
            for vslug, vlabel, smul, lmul, vtags in PALETTE_VARIANTS:
                if len(entries) >= PALETTE_TARGET:
                    stop = True
                    break
                hue = hi * 18
                sat = min(1.0, (0.35 if style in ("minimal", "mono") else 0.7) * smul)
                lum = min(0.95, (0.55 if style in ("pastel", "minimal", "candy") else 0.6) * lmul)
                primary = _hsl(hue, sat, lum)
                cols = {
                    "base": _hsl(hue, 0.3, 0.97) if light else _hsl(hue, 0.35, 0.05),
                    "surface": "#FFFFFF" if light else _hsl(hue, 0.3, 0.09),
                    "surface_alt": _hsl(hue, 0.15, 0.93) if light else _hsl(hue, 0.3, 0.14),
                    "primary": primary,
                    "secondary": _hsl(hue + 40, sat, lum),
                    "accent": _hsl(hue + 180, sat, lum),
                    "success": _hsl(140, 0.6, 0.45),
                    "warning": _hsl(42, 0.9, 0.5),
                    "danger": _hsl(0, 0.75, 0.55),
                    "text": _hsl(hue, 0.25, 0.12) if light else _hsl(hue, 0.1, 0.95),
                    "text_muted": _hsl(hue, 0.12, 0.42) if light else _hsl(hue, 0.12, 0.65),
                    "grid": _hsl(hue, 0.12, 0.86) if light else _hsl(hue, 0.2, 0.24),
                    "glow": primary,
                }
                name = f"{slabel} {HUE_NAMES[hi % len(HUE_NAMES)].title()} {vlabel}"
                slug = f"{style}_{hue:03d}_{vslug}"
                data = {"id": slug, "name": name}
                data.update({k: cols[k] for k in fields})
                (PALETTE_DIR / f"{slug}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
                entries.append({
                    "id": f"palette.{slug}", "kind": "palette", "name": name,
                    "path": f"assets/theme_palettes/{slug}.json",
                    "tags": sorted(set(stags) | set(vtags) | {HUE_NAMES[hi % len(HUE_NAMES)], "palette", "theme"}),
                    "role": "theme", "mood": smood, "category": "theme",
                    "use_when": sorted(set(stags) | set(vtags))[:6],
                    "avoid_with": ["dark_background"] if light else ["light_background"],
                    "meta": {"style": style, "hue": HUE_NAMES[hi % len(HUE_NAMES)], "variant": vslug},
                })
    print(f"[palettes] {len(entries)}")
    return entries


# ---------------------------------------------------------------------------
# 6. CAPTIONS / UI OVERLAYS  (Layer 4 + Layer 5)
# ---------------------------------------------------------------------------
_FONT_STACK = "'Inter','Poppins','DejaVu Sans',sans-serif"


def _cap(width: int, height: int, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">{body}</svg>')


def _card(c: str, w, h, title: str, sub: str = "") -> str:
    sub_t = (f'<text x="48" y="{h-34}" fill="#cbd5e1" font-family="{_FONT_STACK}" font-size="20">{sub}</text>' if sub else "")
    return _cap(w, h,
                f'<rect x="3" y="3" width="{w-6}" height="{h-6}" rx="26" fill="#0b1220" stroke="{c}" stroke-width="3" opacity="0.96"/>'
                f'<rect x="3" y="{h//2-30}" width="10" height="60" rx="5" fill="{c}"/>'
                f'<text x="48" y="{h//2+8}" fill="#f8fafc" font-family="{_FONT_STACK}" font-size="34" font-weight="700">{title}</text>{sub_t}')


def _pill(c: str, label: str) -> str:
    w = 120 + len(label) * 20
    return _cap(w, 92,
                f'<rect x="3" y="3" width="{w-6}" height="86" rx="43" fill="{c}" opacity="0.9"/>'
                f'<text x="{w//2}" y="60" text-anchor="middle" fill="#04121f" font-family="{_FONT_STACK}" font-size="30" font-weight="800">{label}</text>')


def _banner(c: str, label: str, fg="#04121f") -> str:
    return _cap(900, 120,
                f'<rect x="0" y="0" width="900" height="120" rx="16" fill="{c}"/>'
                f'<text x="450" y="76" text-anchor="middle" fill="{fg}" font-family="{_FONT_STACK}" font-size="38" font-weight="800">{label}</text>')


def _progress_bar(c: str) -> str:
    return _cap(820, 60,
                f'<rect x="4" y="18" width="812" height="24" rx="12" fill="#1e293b"/>'
                f'<rect x="4" y="18" width="500" height="24" rx="12" fill="{c}"/>'
                f'<circle cx="504" cy="30" r="16" fill="{c}"/>')


def _step_badge(c: str, n: int) -> str:
    return _cap(360, 120,
                f'<circle cx="60" cy="60" r="46" fill="{c}"/>'
                f'<text x="60" y="76" text-anchor="middle" fill="#04121f" font-family="{_FONT_STACK}" font-size="52" font-weight="800">{n}</text>'
                f'<text x="128" y="70" fill="#f8fafc" font-family="{_FONT_STACK}" font-size="30" font-weight="700">Step</text>')


def _kpi(c: str, value: str, label: str) -> str:
    return _cap(520, 240,
                f'<rect x="3" y="3" width="514" height="234" rx="24" fill="#0b1220" stroke="{c}" stroke-width="3"/>'
                f'<text x="40" y="118" fill="{c}" font-family="{_FONT_STACK}" font-size="76" font-weight="800">{value}</text>'
                f'<text x="40" y="180" fill="#cbd5e1" font-family="{_FONT_STACK}" font-size="28">{label}</text>')


def _quote(c: str) -> str:
    return _cap(820, 260,
                f'<rect x="3" y="3" width="814" height="254" rx="24" fill="#0b1220" stroke="{c}" stroke-width="2"/>'
                f'<text x="36" y="110" fill="{c}" font-family="Georgia,serif" font-size="120">&#8220;</text>'
                f'<text x="120" y="120" fill="#f8fafc" font-family="{_FONT_STACK}" font-size="30" font-style="italic">Key insight goes here</text>'
                f'<text x="120" y="180" fill="#94a3b8" font-family="{_FONT_STACK}" font-size="22">— speaker</text>')


def _stars(c: str) -> str:
    stars = "".join(
        f'<path d="M{60+i*70} 60 l14 30 33 5 -24 24 6 33 -29 -16 -29 16 6 -33 -24 -24 33 -5 z" fill="{c}"/>'
        for i in range(5))
    return _cap(420, 140, stars)


def _chip(c: str, label: str) -> str:
    w = 90 + len(label) * 16
    return _cap(w, 70,
                f'<rect x="2" y="2" width="{w-4}" height="66" rx="16" fill="none" stroke="{c}" stroke-width="3"/>'
                f'<text x="{w//2}" y="46" text-anchor="middle" fill="{c}" font-family="{_FONT_STACK}" font-size="26" font-weight="700">{label}</text>')


def _checklist(c: str) -> str:
    rows = "".join(
        f'<circle cx="40" cy="{45+i*64}" r="18" fill="none" stroke="{c}" stroke-width="3"/>'
        f'<path d="M{31} {45+i*64} l6 7 12 -15" fill="none" stroke="{c}" stroke-width="3"/>'
        f'<text x="76" y="{53+i*64}" fill="#e2e8f0" font-family="{_FONT_STACK}" font-size="26">Checklist item {i+1}</text>'
        for i in range(4))
    return _cap(560, 320, f'<rect x="3" y="3" width="554" height="314" rx="22" fill="#0b1220" stroke="{c}" stroke-width="2"/>{rows}')


def _ring(c: str) -> str:
    circ = 2 * math.pi * 70
    return _cap(220, 220,
                f'<circle cx="110" cy="110" r="70" fill="none" stroke="#1e293b" stroke-width="18"/>'
                f'<circle cx="110" cy="110" r="70" fill="none" stroke="{c}" stroke-width="18" stroke-linecap="round" '
                f'stroke-dasharray="{circ*0.72:.1f} {circ:.1f}" transform="rotate(-90 110 110)"/>'
                f'<text x="110" y="122" text-anchor="middle" fill="#f8fafc" font-family="{_FONT_STACK}" font-size="42" font-weight="800">72%</text>')


def _cta(c: str, label: str) -> str:
    return _cap(560, 130,
                f'<rect x="3" y="3" width="554" height="124" rx="62" fill="{c}"/>'
                f'<text x="280" y="84" text-anchor="middle" fill="#04121f" font-family="{_FONT_STACK}" font-size="44" font-weight="900">{label}</text>')


# (slug, label, role, mood, use_when, avoid_with, builder(color))
CAPTION_TYPES: list[tuple[str, str, str, str, list[str], list[str], object]] = [
    ("caption_card", "Caption Card", "badge", "neutral", ["caption", "lower_third", "narrate"], [], lambda c: _card(c, 820, 220, "Dynamic Caption", "word-sync subtitle")),
    ("lower_third", "Lower Third", "badge", "neutral", ["intro", "name", "lower_third"], [], lambda c: _card(c, 820, 180, "Speaker Name", "role · context")),
    ("highlight_pill", "Highlight Pill", "badge", "neutral", ["keyword", "highlight", "emphasis"], [], lambda c: _pill(c, "HIGHLIGHT")),
    ("progress_bar", "Progress Bar", "effect", "neutral", ["progress", "timeline", "step"], [], _progress_bar),
    ("step_badge", "Step Badge", "badge", "neutral", ["step", "sequence", "tutorial"], [], lambda c: _step_badge(c, 1)),
    ("pro_tip", "Pro Tip", "badge", "success", ["tip", "advice", "best_practice"], [], lambda c: _banner(c, "PRO TIP")),
    ("trap", "Common Trap", "badge", "warning", ["trap", "mistake", "pitfall"], ["dense_code"], lambda c: _banner(c, "WATCH OUT")),
    ("interview_q", "Interview Q", "badge", "neutral", ["interview", "question", "hr"], [], lambda c: _banner(c, "INTERVIEW Q", "#04121f")),
    ("kpi_stat", "KPI Stat", "badge", "neutral", ["metric", "kpi", "stat"], [], lambda c: _kpi(c, "98%", "accuracy")),
    ("quote_card", "Quote Card", "badge", "neutral", ["quote", "testimonial"], [], _quote),
    ("save_cta", "SAVE CTA", "badge", "success", ["cta", "save", "engagement"], [], lambda c: _cta(c, "SAVE")),
    ("follow_cta", "FOLLOW CTA", "badge", "success", ["cta", "follow", "engagement"], [], lambda c: _cta(c, "FOLLOW")),
    ("subscribe_cta", "SUBSCRIBE CTA", "badge", "success", ["cta", "subscribe", "engagement"], [], lambda c: _cta(c, "SUBSCRIBE")),
    ("rating_stars", "Rating Stars", "badge", "success", ["rating", "review", "score"], [], _stars),
    ("tag_chip", "Tag Chip", "badge", "neutral", ["tag", "label", "chip"], [], lambda c: _chip(c, "TOPIC")),
    ("checklist", "Checklist", "badge", "neutral", ["checklist", "steps", "summary"], ["dense_code"], _checklist),
    ("warning_banner", "Warning Banner", "badge", "warning", ["warning", "caution", "alert"], [], lambda c: _banner(c, "WARNING", "#1a1205")),
    ("error_banner", "Error Banner", "badge", "alert", ["error", "fail", "danger"], [], lambda c: _banner(c, "ERROR", "#1a0505")),
    ("number_badge", "Number Badge", "badge", "neutral", ["number", "count", "rank"], [], lambda c: _step_badge(c, 7)),
    ("progress_ring", "Progress Ring", "effect", "neutral", ["progress", "percent", "health"], [], _ring),
]


def build_captions() -> list[dict]:
    entries = []
    # wipe previously generated overlays so the manifest count stays exact
    for p in CAPTION_DIR.glob("*.svg"):
        p.unlink()
    for slug, label, role, mood, use_when, avoid_with, fn in CAPTION_TYPES:
        for cslug, chex, cmood, ctags in SCENE_COLORS:
            for sc_slug, sc_tags in TOPICS:
                stem = "_".join([slug, cslug, sc_slug, *_supp_tokens(sc_tags)])
                svg = _decorate(fn(chex), sc_slug.upper(), chex, _seed(slug, cslug, sc_slug))
                (CAPTION_DIR / f"{stem}.svg").write_text(svg, encoding="utf-8")
                entries.append({
                    "id": f"caption.{stem}", "kind": "caption",
                    "name": f"{label} {pretty(sc_slug)} {cslug.title()}",
                    "path": f"assets/captions_ui/{stem}.svg",
                    "tags": sorted(set(use_when) | set(ctags) | set(sc_tags) | {"caption", "ui", "overlay"}),
                    "role": role, "mood": mood if mood != "neutral" else cmood, "category": "caption",
                    "use_when": sorted(set(use_when) | set(sc_tags))[:6],
                    "avoid_with": avoid_with, "meta": {"type": slug, "color": cslug, "scene": sc_slug},
                })
    print(f"[captions] {len(entries)}")
    return entries


# ---------------------------------------------------------------------------
# 7. BACKGROUNDS (Layer 1)
# ---------------------------------------------------------------------------
def _bg(dark: bool, body: str) -> str:
    base = "#0B1220" if dark else "#F8FAFC"
    return _cap(1080, 1920, f'<rect width="1080" height="1920" fill="{base}"/>{body}')


def _bg_grid(c: str, dark: bool) -> str:
    lines = ""
    for x in range(0, 1081, 90):
        lines += f'<line x1="{x}" y1="0" x2="{x}" y2="1920" stroke="{c}" stroke-width="1.5" opacity="0.22"/>'
    for y in range(0, 1921, 90):
        lines += f'<line x1="0" y1="{y}" x2="1080" y2="{y}" stroke="{c}" stroke-width="1.5" opacity="0.22"/>'
    return _bg(dark, lines)


def _bg_dots(c: str, dark: bool) -> str:
    out = ""
    for row in range(0, 1921, 64):
        for col in range(0, 1081, 64):
            out += f'<circle cx="{col}" cy="{row}" r="3.5" fill="{c}" opacity="0.35"/>'
    return _bg(dark, out)


def _bg_waves(c: str, dark: bool) -> str:
    out = ""
    for k in range(9):
        off = 200 * k
        out += (f'<path d="M0 {300+off} C 300 {200+off}, 600 {400+off}, 1080 {280+off}" fill="none" '
                f'stroke="{c}" stroke-width="2" opacity="0.28"/>')
    return _bg(dark, out)


def _bg_gradient_mesh(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><radialGradient id="r1"><stop offset="0" stop-color="{c}" stop-opacity="0.55"/>'
               f'<stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>'
               f'<radialGradient id="r2"><stop offset="0" stop-color="#ffffff" stop-opacity="0.25"/>'
               f'<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient></defs>'
               f'<circle cx="300" cy="500" r="700" fill="url(#r1)"/>'
               f'<circle cx="820" cy="1400" r="650" fill="url(#r2)"/>')


def _bg_hex(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><pattern id="hx" width="90" height="78" patternUnits="userSpaceOnUse">'
               f'<polygon points="45,2 88,26 88,74 45,98 2,74 2,26" fill="none" stroke="{c}" stroke-width="1.4" opacity="0.3"/></pattern>'
               f'</defs><rect width="1080" height="1920" fill="url(#hx)"/>')


def _bg_stripes(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><pattern id="st" width="60" height="60" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
               f'<rect width="30" height="60" fill="{c}" opacity="0.16"/></pattern></defs>'
               f'<rect width="1080" height="1920" fill="url(#st)"/>')


def _bg_noise(c: str, dark: bool) -> str:
    rng = np.random.default_rng(2)
    out = ""
    for _ in range(260):
        x, y, s = rng.integers(0, 1080), rng.integers(0, 1920), rng.integers(2, 6)
        out += f'<rect x="{x}" y="{y}" width="{s}" height="{s}" fill="{c}" opacity="0.18"/>'
    return _bg(dark, out)


def _bg_circuit(c: str, dark: bool) -> str:
    rng = np.random.default_rng(41)
    out = ""
    for i in range(20):
        y = 90 + i * 90
        x0, x1 = int(rng.integers(30, 400)), int(rng.integers(650, 1050))
        out += (f'<path d="M{x0} {y} H{(x0+x1)//2} V{y + (50 if i % 2 else -50)} H{x1}" fill="none" '
                f'stroke="{c}" stroke-width="2" opacity="0.28"/>'
                f'<circle cx="{x0}" cy="{y}" r="4" fill="{c}" opacity="0.7"/>'
                f'<circle cx="{x1}" cy="{y}" r="4" fill="{c}" opacity="0.7"/>')
    return _bg(dark, out)


def _bg_topo(c: str, dark: bool) -> str:
    out = ""
    for k in range(12):
        r = 60 + k * 90
        out += (f'<path d="M{540-r} 960 q {r} {-r*0.6} {2*r} 0 q {-r} {r*0.6} {-2*r} 0" fill="none" '
                f'stroke="{c}" stroke-width="1.6" opacity="0.22"/>')
    return _bg(dark, out)


def _bg_radial(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><radialGradient id="rg"><stop offset="0" stop-color="{c}" stop-opacity="0.6"/>'
               f'<stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient></defs>'
               f'<circle cx="540" cy="700" r="900" fill="url(#rg)"/>')


def _bg_beam(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><linearGradient id="lb" x1="0" y1="0" x2="1" y2="1">'
               f'<stop offset="0" stop-color="{c}" stop-opacity="0"/><stop offset="0.5" stop-color="{c}" stop-opacity="0.5"/>'
               f'<stop offset="1" stop-color="{c}" stop-opacity="0"/></linearGradient></defs>'
               f'<rect x="-200" y="700" width="1600" height="420" fill="url(#lb)" transform="rotate(-20 540 900)"/>')


def _bg_blueprint(c: str, dark: bool) -> str:
    body = _bg_grid(c, True).split(">", 1)[1]  # reuse grid interior
    body = body.rsplit("</svg>", 1)[0]
    crosses = ""
    for x in range(120, 1081, 240):
        for y in range(120, 1921, 240):
            crosses += f'<path d="M{x-12} {y} H{x+12} M{x} {y-12} V{y+12}" stroke="{c}" stroke-width="2" opacity="0.5"/>'
    return _bg(True, f'<rect width="1080" height="1920" fill="#0B1220"/>'
                     f'<rect width="1080" height="1920" fill="{c}" opacity="0.05"/>{crosses}')


def _bg_particles(c: str, dark: bool) -> str:
    rng = np.random.default_rng(19)
    out = ""
    for _ in range(220):
        x, y, r = rng.integers(0, 1080), rng.integers(0, 1920), rng.integers(1, 4)
        out += f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity="0.5"/>'
    return _bg(dark, out)


def _bg_wash(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><linearGradient id="gw" x1="0" y1="0" x2="0" y2="1">'
               f'<stop offset="0" stop-color="{c}" stop-opacity="0.45"/><stop offset="0.6" stop-color="{c}" stop-opacity="0"/>'
               f'<stop offset="1" stop-color="#000000" stop-opacity="0.35"/></linearGradient></defs>'
               f'<rect width="1080" height="1920" fill="url(#gw)"/>')


def _bg_band_waves(c: str, dark: bool) -> str:
    out = ""
    for k in range(6):
        y = 400 + k * 220
        out += (f'<path d="M0 {y} q 270 {-120} 540 0 t 540 0" fill="none" stroke="{c}" '
                f'stroke-width="{6-k*0.6:.1f}" opacity="0.3"/>')
    return _bg(dark, out)


def _bg_vbars(c: str, dark: bool) -> str:
    out = ""
    for i in range(18):
        x = i * 60
        out += f'<rect x="{x}" y="0" width="22" height="1920" fill="{c}" opacity="0.14"/>'
    return _bg(dark, out)


def _bg_rings(c: str, dark: bool) -> str:
    out = ""
    for k in range(14):
        out += f'<circle cx="540" cy="960" r="{60+k*70}" fill="none" stroke="{c}" stroke-width="1.6" opacity="0.2"/>'
    return _bg(dark, out)


def _bg_tri(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><pattern id="tr" width="80" height="70" patternUnits="userSpaceOnUse">'
               f'<path d="M40 4 L76 66 L4 66 Z" fill="none" stroke="{c}" stroke-width="1.2" opacity="0.28"/></pattern></defs>'
               f'<rect width="1080" height="1920" fill="url(#tr)"/>')


def _bg_iso(c: str, dark: bool) -> str:
    return _bg(dark,
               f'<defs><pattern id="is" width="120" height="60" patternUnits="userSpaceOnUse">'
               f'<path d="M0 30 L60 0 L120 30 L60 60 Z" fill="none" stroke="{c}" stroke-width="1.2" opacity="0.26"/></pattern></defs>'
               f'<rect width="1080" height="1920" fill="url(#is)"/>')


# (slug, label, use_when, builder(color, dark))
BG_TYPES: list[tuple[str, str, list[str], object]] = [
    ("dark_grid", "Dark Grid", ["dark", "grid", "tech", "backdrop"], lambda c: _bg_grid(c, True)),
    ("light_grid", "Light Grid", ["light", "grid", "clean", "backdrop"], lambda c: _bg_grid(c, False)),
    ("dot_matrix", "Dot Matrix", ["dots", "matrix", "tech"], lambda c: _bg_dots(c, True)),
    ("subtle_waves", "Subtle Waves", ["waves", "soft", "ambient"], lambda c: _bg_waves(c, True)),
    ("gradient_mesh", "Gradient Mesh", ["gradient", "mesh", "colorful"], lambda c: _bg_gradient_mesh(c, True)),
    ("hex_backdrop", "Hex Backdrop", ["hex", "tech", "grid"], lambda c: _bg_hex(c, True)),
    ("diagonal_stripes", "Diagonal Stripes", ["stripes", "diagonal", "motion"], lambda c: _bg_stripes(c, True)),
    ("noise_tech", "Noise Tech", ["noise", "grain", "texture"], lambda c: _bg_noise(c, True)),
    ("circuit_trace", "Circuit Trace", ["circuit", "pcb", "hardware"], lambda c: _bg_circuit(c, True)),
    ("topo_lines", "Topo Lines", ["topo", "contour", "data"], lambda c: _bg_topo(c, True)),
    ("radial_glow", "Radial Glow", ["glow", "focus", "dark"], lambda c: _bg_radial(c, True)),
    ("linear_beam", "Linear Beam", ["beam", "light", "cinematic"], lambda c: _bg_beam(c, True)),
    ("blueprint", "Blueprint", ["blueprint", "engineering", "grid"], lambda c: _bg_blueprint(c, True)),
    ("particle_field", "Particle Field", ["particles", "space", "stars"], lambda c: _bg_particles(c, True)),
    ("gradient_wash", "Gradient Wash", ["gradient", "wash", "soft"], lambda c: _bg_wash(c, True)),
    ("band_waves", "Band Waves", ["waves", "bands", "flow"], lambda c: _bg_band_waves(c, True)),
    ("vertical_bars", "Vertical Bars", ["bars", "stripes", "ui"], lambda c: _bg_vbars(c, True)),
    ("concentric_rings", "Concentric Rings", ["rings", "radar", "focus"], lambda c: _bg_rings(c, True)),
    ("triangle_mesh", "Triangle Mesh", ["triangles", "mesh", "low_poly"], lambda c: _bg_tri(c, True)),
    ("isometric_tiles", "Isometric Tiles", ["isometric", "3d", "tiles"], lambda c: _bg_iso(c, True)),
]


def build_backgrounds() -> list[dict]:
    entries = []
    # wipe previously generated backdrops so the manifest count stays exact
    for p in BG_DIR.glob("*.svg"):
        p.unlink()
    for slug, label, use_when, fn in BG_TYPES:
        for cslug, chex, cmood, ctags in SCENE_COLORS:
            for sc_slug, sc_tags in TOPICS:
                stem = "_".join([slug, cslug, sc_slug, *_supp_tokens(sc_tags)])
                svg = _decorate(fn(chex), sc_slug.upper(), chex, _seed(slug, cslug, sc_slug))
                (BG_DIR / f"{stem}.svg").write_text(svg, encoding="utf-8")
                entries.append({
                    "id": f"background.{stem}", "kind": "background",
                    "name": f"{label} {pretty(sc_slug)} {cslug.title()}",
                    "path": f"assets/backgrounds/{stem}.svg",
                    "tags": sorted(set(use_when) | set(ctags) | set(sc_tags) | {"background", "layer1", "backdrop"}),
                    "role": "background", "mood": cmood, "category": "background",
                    "use_when": sorted(set(use_when) | set(sc_tags))[:6],
                    "avoid_with": ["dark_text"] if cslug in ("white",) else (["light_text"] if cslug in ("black",) else []),
                    "meta": {"type": slug, "color": cslug, "scene": sc_slug},
                })
    print(f"[backgrounds] {len(entries)}")
    return entries


# ---------------------------------------------------------------------------
# 8. EXTENDED LIBRARY  (data-driven — see scripts/library_registry.py)
# ---------------------------------------------------------------------------
# One generic renderer per *kind* (see library_registry.KIND_META).  Each takes
# an accent colour + a dark flag and returns a compact, self-contained SVG.  The
# builder crosses every category with every topic (suitable match) x colour
# variants, so the filename-derived manifest indexes each asset under its
# category *and* topic.
LIB_VARIANTS = 12  # threefold variants per (category x topic) -> 924 assets / category


def _libsvg(w: int, h: int, body: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>'


def _obsidian_card_defs(c: str, tag: str = "oc") -> str:
    return (
        f'<defs>'
        f'<radialGradient id="{tag}g" cx="30%" cy="22%" r="75%">'
        f'<stop offset="0%" stop-color="{c}" stop-opacity="0.28"/>'
        f'<stop offset="55%" stop-color="#0C1426" stop-opacity="0.96"/>'
        f'<stop offset="100%" stop-color="#060A14" stop-opacity="1"/>'
        f'</radialGradient>'
        f'<linearGradient id="{tag}b" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.22"/>'
        f'<stop offset="45%" stop-color="{c}" stop-opacity="0.55"/>'
        f'<stop offset="100%" stop-color="{c}" stop-opacity="0.16"/>'
        f'</linearGradient>'
        f'<linearGradient id="{tag}p" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{c}" stop-opacity="0.44"/>'
        f'<stop offset="100%" stop-color="#0B1324" stop-opacity="0.92"/>'
        f'</linearGradient>'
        f'</defs>'
    )


def _clay_shell(x: int, y: int, w: int, h: int, c: str, rx: int = 28, tag: str = "oc") -> str:
    return (
        f'<rect x="{x}" y="{y+12}" width="{w}" height="{h}" rx="{rx}" fill="#02040A" opacity="0.72"/>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="url(#{tag}g)" stroke="url(#{tag}b)" stroke-width="3"/>'
        f'<line x1="{x+rx}" y1="{y+2}" x2="{x+w-rx}" y2="{y+2}" stroke="#FFFFFF" stroke-width="2" stroke-opacity="0.22"/>'
    )


def _lib_overlay(c: str, dark: bool) -> str:
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "ov")
        + f'<circle cx="280" cy="640" r="380" fill="{c}" opacity="0.10"/>'
        + f'<circle cx="800" cy="1280" r="320" fill="{c}" opacity="0.08"/>'
        + f'<path d="M120 420 Q 540 280 960 460" fill="none" stroke="{c}" stroke-width="3" opacity="0.32"/>'
        + f'<path d="M120 1480 Q 540 1620 960 1440" fill="none" stroke="{c}" stroke-width="3" opacity="0.24"/>',
    )


def _lib_wallpaper(c: str, dark: bool) -> str:
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="2.2" fill="{c}" opacity="0.22"/>'
        for y in range(96, 1860, 128) for x in range(96, 1020, 128)
    )
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "wp")
        + f'<rect width="1080" height="1920" fill="#060A14"/>'
        + f'<circle cx="540" cy="520" r="640" fill="{c}" opacity="0.10"/>{dots}',
    )


def _lib_card(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "cd") + _clay_shell(110, 620, 860, 620, c, 32, "cd")
    body += f'<rect x="154" y="666" width="240" height="44" rx="22" fill="{c}" opacity="0.24" stroke="{c}" stroke-width="2"/>'
    body += f'<rect x="182" y="681" width="160" height="14" rx="7" fill="#EAF2FF" opacity="0.85"/>'
    for i in range(3):
        yy = 768 + i * 136
        op = "0.34" if i == 0 else "0.14"
        body += f'<rect x="154" y="{yy}" width="772" height="104" rx="22" fill="{c}" fill-opacity="{op}" stroke="{c}" stroke-opacity="{"0.85" if i == 0 else "0.30"}" stroke-width="2.5"/>'
        body += f'<circle cx="204" cy="{yy+52}" r="16" fill="{c}" opacity="0.9"/>'
        body += f'<rect x="242" y="{yy+41}" width="{440 - i*70}" height="20" rx="10" fill="#EAF2FF" opacity="{"0.92" if i == 0 else "0.52"}"/>'
    return _libsvg(1080, 1920, body)


def _lib_badge(c: str, dark: bool) -> str:
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "bg")
        + _clay_shell(230, 840, 620, 210, c, 54, "bg")
        + f'<circle cx="322" cy="945" r="46" fill="url(#bgp)" stroke="{c}" stroke-width="3"/>'
        + f'<rect x="398" y="914" width="360" height="24" rx="12" fill="#EAF2FF" opacity="0.9"/>'
        + f'<rect x="398" y="954" width="230" height="16" rx="8" fill="{c}" opacity="0.72"/>',
    )


def _lib_diagram(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "dg") + _clay_shell(100, 560, 880, 740, c, 34, "dg")
    satellites = [(270, 720), (810, 720), (250, 1140), (830, 1140)]
    for sx, sy in satellites:
        body += f'<line x1="540" y1="930" x2="{sx}" y2="{sy}" stroke="{c}" stroke-width="4" stroke-opacity="0.65"/>'
        body += _clay_shell(sx - 115, sy - 54, 230, 108, c, 24, "dg")
        body += f'<rect x="{sx-70}" y="{sy-10}" width="140" height="20" rx="10" fill="#EAF2FF" opacity="0.82"/>'
    body += f'<circle cx="540" cy="944" r="98" fill="#02040A" opacity="0.75"/>'
    body += f'<circle cx="540" cy="930" r="94" fill="url(#dgp)" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="3"/>'
    body += f'<rect x="476" y="918" width="128" height="24" rx="12" fill="#FFFFFF" opacity="0.92"/>'
    return _libsvg(1080, 1920, body)


def _lib_grid(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "tb") + _clay_shell(100, 580, 880, 700, c, 32, "tb")
    body += f'<rect x="132" y="616" width="816" height="76" rx="20" fill="url(#tbp)" stroke="{c}" stroke-width="2"/>'
    for cx, w in ((170, 150), (390, 200), (650, 170)):
        body += f'<rect x="{cx}" y="644" width="{w}" height="20" rx="10" fill="#FFFFFF" opacity="0.9"/>'
    for r in range(4):
        yy = 724 + r * 126
        focus = r == 1
        body += f'<rect x="132" y="{yy}" width="816" height="98" rx="20" fill="{c}" fill-opacity="{"0.28" if focus else "0.09"}" stroke="{c}" stroke-opacity="{"0.95" if focus else "0.28"}" stroke-width="2.5"/>'
        body += f'<rect x="168" y="{yy+36}" width="120" height="24" rx="12" fill="{c}" opacity="{"0.9" if focus else "0.45"}"/>'
        body += f'<rect x="330" y="{yy+36}" width="340" height="24" rx="12" fill="#EAF2FF" opacity="{"0.95" if focus else "0.52"}"/>'
        body += f'<rect x="740" y="{yy+30}" width="160" height="38" rx="19" fill="{"#34D399" if focus else c}" fill-opacity="{"0.35" if focus else "0.18"}"/>'
    return _libsvg(1080, 1920, body)


def _lib_split_vs(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "sv") + _clay_shell(92, 600, 896, 680, c, 34, "sv")
    body += _clay_shell(128, 650, 384, 520, "#F87171", 26, "sv")
    body += _clay_shell(568, 650, 384, 520, "#34D399", 26, "sv")
    body += f'<rect x="160" y="690" width="220" height="36" rx="18" fill="#F87171" fill-opacity="0.30"/>'
    body += f'<rect x="600" y="690" width="220" height="36" rx="18" fill="#34D399" fill-opacity="0.30"/>'
    for i in range(3):
        yy = 780 + i * 106
        body += f'<rect x="160" y="{yy}" width="{280 - i*40}" height="24" rx="12" fill="#FCA5A5" opacity="0.75"/>'
        body += f'<rect x="600" y="{yy}" width="{280 - i*30}" height="24" rx="12" fill="#86EFAC" opacity="0.90"/>'
    body += f'<circle cx="540" cy="910" r="44" fill="url(#svp)" stroke="#FFFFFF" stroke-width="3"/>'
    body += f'<rect x="518" y="900" width="44" height="20" rx="10" fill="#FFFFFF"/>'
    return _libsvg(1080, 1920, body)


def _lib_venn(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "vn") + _clay_shell(100, 580, 880, 680, c, 34, "vn")
    body += f'<circle cx="400" cy="900" r="210" fill="{c}" fill-opacity="0.26" stroke="{c}" stroke-width="5"/>'
    body += f'<circle cx="680" cy="900" r="210" fill="#A855F7" fill-opacity="0.26" stroke="#A855F7" stroke-width="5"/>'
    body += _clay_shell(442, 825, 196, 150, "#34D399", 28, "vn")
    body += f'<rect x="476" y="888" width="128" height="24" rx="12" fill="#FFFFFF" opacity="0.92"/>'
    body += f'<rect x="220" y="1160" width="640" height="58" rx="22" fill="{c}" fill-opacity="0.22" stroke="{c}" stroke-width="2"/>'
    return _libsvg(1080, 1920, body)


def _lib_funnel(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "fn") + _clay_shell(100, 560, 880, 740, c, 34, "fn")
    widths = [740, 580, 420]
    for i, w in enumerate(widths):
        x = 540 - w // 2
        y = 630 + i * 136
        body += _clay_shell(x, y, w, 96, c, 28, "fn")
        body += f'<rect x="{540 - w//4}" y="{y+36}" width="{w//2}" height="24" rx="12" fill="#EAF2FF" opacity="{0.92 - i*0.12:.2f}"/>'
    body += f'<path d="M360 1210 A 180 180 0 0 1 720 1210" fill="none" stroke="#1E293B" stroke-width="28" stroke-linecap="round"/>'
    body += f'<path d="M360 1210 A 180 180 0 0 1 680 1090" fill="none" stroke="#34D399" stroke-width="28" stroke-linecap="round"/>'
    return _libsvg(1080, 1920, body)


def _lib_tree(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "tr") + _clay_shell(100, 560, 880, 740, c, 34, "tr")
    body += f'<line x1="540" y1="730" x2="310" y2="880" stroke="{c}" stroke-width="4" stroke-opacity="0.45"/>'
    body += f'<line x1="540" y1="730" x2="770" y2="880" stroke="{c}" stroke-width="6" stroke-opacity="0.92"/>'
    body += f'<line x1="770" y1="990" x2="770" y2="1100" stroke="#34D399" stroke-width="6" stroke-opacity="0.95"/>'
    body += _clay_shell(370, 620, 340, 110, c, 26, "tr")
    body += _clay_shell(165, 880, 290, 110, c, 24, "tr")
    body += _clay_shell(625, 880, 290, 110, "#34D399", 24, "tr")
    body += _clay_shell(615, 1100, 310, 126, "#34D399", 30, "tr")
    body += f'<ellipse cx="770" cy="1116" rx="145" ry="26" fill="#34D399" fill-opacity="0.35"/>'
    return _libsvg(1080, 1920, body)


def _lib_flow(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "fl") + _clay_shell(92, 580, 896, 680, c, 34, "fl")
    xs = [146, 434, 722]
    for i, x in enumerate(xs):
        y = 780 if i % 2 == 0 else 860
        body += _clay_shell(x, y, 224, 150, c, 26, "fl")
        body += f'<rect x="{x+40}" y="{y+60}" width="144" height="22" rx="11" fill="#EAF2FF" opacity="0.88"/>'
        if i < 2:
            nx = xs[i + 1]
            ny = 780 if (i + 1) % 2 == 0 else 860
            body += f'<path d="M{x+224} {y+75} C {x+260} {y+75}, {nx-36} {ny+75}, {nx} {ny+75}" fill="none" stroke="{c}" stroke-width="5"/>'
            body += f'<circle cx="{(x+224+nx)//2}" cy="{(y+ny)//2+75}" r="11" fill="#FFFFFF"/>'
    return _libsvg(1080, 1920, body)


def _lib_chart(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ch") + _clay_shell(100, 560, 880, 740, c, 34, "ch")
    body += f'<line x1="170" y1="1200" x2="910" y2="1200" stroke="{c}" stroke-width="4" opacity="0.4"/>'
    heights = [200, 320, 440, 260, 500]
    for i, h in enumerate(heights):
        x = 190 + i * 145
        y = 1200 - h
        col = "#34D399" if i == 4 else ("#F87171" if i == 2 else c)
        body += f'<rect x="{x}" y="{y}" width="88" height="{h}" rx="20" fill="{col}" fill-opacity="0.72" stroke="#FFFFFF" stroke-opacity="0.28" stroke-width="2"/>'
    return _libsvg(1080, 1920, body)


def _lib_gauge(c: str, dark: bool) -> str:
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "gg")
        + _clay_shell(120, 620, 840, 620, c, 34, "gg")
        + f'<path d="M240 1070 A 300 300 0 1 1 840 1070" fill="none" stroke="#1E293B" stroke-width="34" stroke-linecap="round"/>'
        + f'<path d="M240 1070 A 300 300 0 0 1 730 760" fill="none" stroke="{c}" stroke-width="34" stroke-linecap="round"/>'
        + f'<circle cx="540" cy="960" r="38" fill="url(#ggp)" stroke="#FFFFFF" stroke-width="3"/>',
    )


def _lib_progress(c: str, dark: bool) -> str:
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "pr")
        + _clay_shell(120, 760, 840, 340, c, 32, "pr")
        + f'<rect x="180" y="906" width="720" height="44" rx="22" fill="#0B1324" stroke="{c}" stroke-opacity="0.35" stroke-width="2"/>'
        + f'<rect x="180" y="906" width="490" height="44" rx="22" fill="{c}" opacity="0.88"/>'
        + f'<circle cx="670" cy="928" r="30" fill="#FFFFFF" opacity="0.94"/>',
    )


def _lib_layout(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ly") + _clay_shell(100, 560, 880, 740, c, 34, "ly")
    blocks = [(140, 610, 800, 120), (140, 760, 480, 480), (650, 760, 290, 224), (650, 1016, 290, 224)]
    for x, y, w, h in blocks:
        body += _clay_shell(x, y, w, h, c, 24, "ly")
    return _libsvg(1080, 1920, body)


def _lib_textart(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "tx") + _clay_shell(110, 620, 860, 620, c, 32, "tx")
    body += f'<rect x="180" y="690" width="380" height="62" rx="20" fill="{c}" opacity="0.88"/>'
    for i, w in enumerate((620, 480, 540)):
        body += _clay_shell(180, 800 + i * 124, w, 82, c, 20, "tx")
    return _libsvg(1080, 1920, body)


def _lib_audio(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "au") + _clay_shell(100, 720, 880, 460, c, 34, "au")
    for i in range(28):
        h = int(abs(math.sin(i * 0.55)) * 220 + 44)
        body += f'<rect x="{150 + i * 28}" y="{950 - h // 2}" width="16" height="{h}" rx="8" fill="{c}" opacity="0.86"/>'
    return _libsvg(1080, 1920, body)


def _lib_code(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "co") + _clay_shell(90, 560, 900, 760, c, 32, "co")
    body += f'<rect x="90" y="560" width="900" height="72" rx="32" fill="{c}" fill-opacity="0.22"/>'
    for k, dc in enumerate(("#F87171", "#FACC15", "#34D399")):
        body += f'<circle cx="{150 + k * 40}" cy="596" r="11" fill="{dc}"/>'
    for i, w in enumerate((480, 640, 390, 680, 420)):
        yy = 696 + i * 100
        if i == 1:
            body += f'<rect x="128" y="{yy-14}" width="824" height="58" rx="14" fill="{c}" fill-opacity="0.22" stroke="{c}" stroke-width="2"/>'
        body += f'<rect x="164" y="{yy}" width="{w}" height="24" rx="12" fill="{"#FFFFFF" if i == 1 else c}" opacity="{"0.92" if i == 1 else "0.48"}"/>'
    return _libsvg(1080, 1920, body)


def _lib_frame(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "fr") + _clay_shell(120, 560, 840, 760, c, 34, "fr")
    body += f'<rect x="120" y="560" width="840" height="74" rx="34" fill="{c}" fill-opacity="0.20"/>'
    body += _clay_shell(176, 680, 728, 580, c, 24, "fr")
    return _libsvg(1080, 1920, body)


def _lib_node(c: str, dark: bool) -> str:
    pts = " ".join(f"{540 + 210 * math.cos(math.radians(a)):.0f},{940 + 210 * math.sin(math.radians(a)):.0f}" for a in range(0, 360, 60))
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "nd")
        + _clay_shell(140, 600, 800, 680, c, 34, "nd")
        + f'<polygon points="{pts}" fill="url(#ndp)" stroke="{c}" stroke-width="5"/>'
        + f'<circle cx="540" cy="940" r="68" fill="#0B1324" stroke="#FFFFFF" stroke-opacity="0.65" stroke-width="4"/>',
    )


def _lib_avatar(c: str, dark: bool) -> str:
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "av")
        + _clay_shell(160, 580, 760, 720, c, 38, "av")
        + f'<circle cx="540" cy="830" r="140" fill="url(#avp)" stroke="{c}" stroke-width="5"/>'
        + f'<path d="M320 1200 Q 540 990 760 1200" fill="{c}" fill-opacity="0.26" stroke="{c}" stroke-width="5"/>',
    )


def _lib_map(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "mp") + _clay_shell(100, 560, 880, 740, c, 34, "mp")
    body += f'<path d="M190 760 Q 540 620 890 820 T 830 1120" fill="none" stroke="{c}" stroke-width="4" opacity="0.5"/>'
    for x, y in ((340, 820), (700, 940), (520, 1120)):
        body += f'<circle cx="{x}" cy="{y}" r="36" fill="url(#mpp)" stroke="{c}" stroke-width="3"/><circle cx="{x}" cy="{y}" r="12" fill="#FFFFFF"/>'
    return _libsvg(1080, 1920, body)


def _lib_sticker(c: str, dark: bool) -> str:
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "st")
        + _clay_shell(220, 660, 640, 560, c, 96, "st")
        + f'<circle cx="430" cy="880" r="24" fill="#EAF2FF"/><circle cx="650" cy="880" r="24" fill="#EAF2FF"/>'
        + f'<path d="M430 1000 Q 540 1090 650 1000" fill="none" stroke="{c}" stroke-width="10" stroke-linecap="round"/>',
    )


LIB_RENDERERS = {
    "overlay": _lib_overlay, "wallpaper": _lib_wallpaper, "card": _lib_card, "badge": _lib_badge,
    "diagram": _lib_diagram, "grid": _lib_grid, "tree": _lib_tree, "flow": _lib_flow,
    "chart": _lib_chart, "gauge": _lib_gauge, "progress": _lib_progress, "layout": _lib_layout,
    "textart": _lib_textart, "audio": _lib_audio, "code": _lib_code, "frame": _lib_frame,
    "node": _lib_node, "avatar": _lib_avatar, "map": _lib_map, "sticker": _lib_sticker,
}

def _lib_process_motion(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "pm") + _clay_shell(100, 600, 880, 640, c, 34, "pm")
    pts = [(220, 920), (540, 820), (860, 920)]
    body += f'<path d="M220 920 Q 380 760 540 820 T 860 920" fill="none" stroke="{c}" stroke-width="6" stroke-dasharray="16 10" opacity="0.88"/>'
    for i, (px, py) in enumerate(pts):
        body += f'<circle cx="{px}" cy="{py}" r="{46 if i == 1 else 36}" fill="url(#pmp)" stroke="#FFFFFF" stroke-width="3"/>'
        body += f'<circle cx="{px}" cy="{py}" r="14" fill="#FFFFFF" opacity="0.95"/>'
    body += f'<circle cx="380" cy="835" r="11" fill="#34D399"/><circle cx="700" cy="835" r="11" fill="#38BDF8"/>'
    return _libsvg(1080, 1920, body)


def _lib_story_motion(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "sm") + _clay_shell(100, 590, 880, 660, c, 34, "sm")
    body += f'<path d="M180 1120 C 340 1080, 420 760, 560 800 S 760 980, 900 700" fill="none" stroke="{c}" stroke-width="7" opacity="0.92"/>'
    for x, y, r in ((180, 1120, 20), (560, 800, 26), (900, 700, 32)):
        body += f'<circle cx="{x}" cy="{y}" r="{r+16}" fill="{c}" fill-opacity="0.22"/><circle cx="{x}" cy="{y}" r="{r}" fill="url(#smp)" stroke="#FFFFFF" stroke-width="3"/>'
    return _libsvg(1080, 1920, body)


def _lib_micro_motion(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "mm") + _clay_shell(160, 640, 760, 560, c, 38, "mm")
    body += f'<circle cx="540" cy="900" r="150" fill="none" stroke="{c}" stroke-width="4" opacity="0.35"/>'
    body += f'<circle cx="540" cy="900" r="96" fill="none" stroke="{c}" stroke-width="5" opacity="0.65"/>'
    body += _clay_shell(410, 850, 260, 100, c, 50, "mm")
    body += f'<circle cx="606" cy="900" r="32" fill="#FFFFFF" opacity="0.94"/>'
    return _libsvg(1080, 1920, body)


def _lib_brand_crest(c: str, dark: bool) -> str:
    pts = " ".join(f"{540 + 180 * math.cos(math.radians(a)):.0f},{920 + 180 * math.sin(math.radians(a)):.0f}" for a in range(30, 390, 60))
    return _libsvg(
        1080, 1920,
        _obsidian_card_defs(c, "br")
        + _clay_shell(210, 630, 660, 580, c, 44, "br")
        + f'<polygon points="{pts}" fill="url(#brp)" stroke="#FFFFFF" stroke-opacity="0.72" stroke-width="4"/>'
        + f'<circle cx="540" cy="920" r="64" fill="#0B1324" stroke="{c}" stroke-width="5"/>'
        + f'<circle cx="540" cy="920" r="22" fill="#FFFFFF" opacity="0.95"/>',
    )


def _lib_file_transfer(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ft") + _clay_shell(90, 620, 900, 600, c, 34, "ft")
    body += f'<line x1="250" y1="900" x2="830" y2="900" stroke="{c}" stroke-width="6" stroke-dasharray="16 10" opacity="0.72"/>'
    body += _clay_shell(130, 810, 210, 180, c, 28, "ft")
    body += _clay_shell(740, 810, 210, 180, "#34D399", 28, "ft")
    body += _clay_shell(430, 825, 220, 150, "#38BDF8", 24, "ft")
    body += f'<rect x="464" y="862" width="152" height="22" rx="11" fill="#FFFFFF" opacity="0.92"/>'
    body += f'<rect x="464" y="902" width="110" height="16" rx="8" fill="#38BDF8" opacity="0.85"/>'
    body += f'<circle cx="716" cy="900" r="14" fill="#34D399" opacity="0.95"/>'
    return _libsvg(1080, 1920, body)


def _lib_alert_popup(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ap") + _clay_shell(130, 680, 820, 500, "#F87171", 34, "ap")
    body += f'<polygon points="235,770 295,880 175,880" fill="#F87171" fill-opacity="0.32" stroke="#F87171" stroke-width="4"/>'
    body += f'<rect x="340" y="790" width="460" height="28" rx="14" fill="#FFFFFF" opacity="0.92"/>'
    body += f'<rect x="340" y="840" width="340" height="20" rx="10" fill="#FCA5A5" opacity="0.78"/>'
    body += _clay_shell(180, 940, 720, 160, c, 24, "ap")
    body += f'<rect x="220" y="998" width="480" height="22" rx="11" fill="#34D399" opacity="0.86"/>'
    return _libsvg(1080, 1920, body)


def _lib_security_gate(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "zg") + _clay_shell(150, 610, 780, 640, c, 38, "zg")
    body += f'<circle cx="540" cy="920" r="200" fill="none" stroke="{c}" stroke-width="4" opacity="0.36"/>'
    body += f'<circle cx="540" cy="920" r="140" fill="none" stroke="#34D399" stroke-width="5" stroke-dasharray="18 10" opacity="0.68"/>'
    body += f'<path d="M475 895 V850 C475 805 605 805 605 850 V895" fill="none" stroke="#FFFFFF" stroke-width="10" stroke-linecap="round"/>'
    body += _clay_shell(445, 895, 190, 150, "#34D399", 26, "zg")
    return _libsvg(1080, 1920, body)


_SPLIT_VS_SLUGS = {"comparison_matrices", "before_after_splits", "ab_test_variants", "model_comparisons", "diff_highlights"}
_VENN_SLUGS = {"venn_diagrams", "confusion_matrices"}
_FUNNEL_SLUGS = {"funnels", "revenue_funnels"}
_TREE_SLUGS = {"decision_trees", "index_trees", "tree_traversals", "branch_merge_trees", "root_cause_trees", "git_commit_graphs", "json_xml_trees"}
_FLOW_SLUGS = {"lineage_graphs", "lakehouse_layers", "feature_pipelines", "rag_pipelines", "cicd_pipelines", "cdc_streams", "deployment_strategies", "flow_nodes_edges", "etl_pipeline_stages"}
_HUB_SLUGS = {"diagrams", "mindmaps", "network_topologies", "cluster_topologies", "tool_calling_nodes", "warehouse_star_schemas"}
def _lib_laptop_demo(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ld") + _clay_shell(90, 580, 900, 620, c, 34, "ld")
    body += f'<rect x="90" y="580" width="900" height="62" rx="34" fill="{c}" fill-opacity="0.22"/>'
    for i, dc in enumerate(("#F87171", "#FACC15", "#34D399")):
        body += f'<circle cx="{150 + i * 38}" cy="611" r="10" fill="{dc}"/>'
    body += _clay_shell(130, 670, 220, 480, c, 20, "ld")
    body += _clay_shell(380, 670, 560, 260, "#38BDF8", 22, "ld")
    body += _clay_shell(380, 960, 560, 190, "#34D399", 22, "ld")
    body += f'<circle cx="780" cy="1055" r="56" fill="none" stroke="{c}" stroke-width="4" opacity="0.55"/>'
    body += f'<polygon points="780,1045 812,1078 792,1084 800,1112 786,1116 778,1088 764,1096" fill="#FFFFFF"/>'
    return _libsvg(1080, 1920, body)


def _lib_viewport_scroll(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "vs") + _clay_shell(120, 540, 800, 840, c, 32, "vs")
    body += _clay_shell(165, 585, 710, 170, c, 20, "vs")
    body += _clay_shell(145, 795, 750, 250, "#38BDF8", 24, "vs")
    body += f'<rect x="145" y="795" width="750" height="250" rx="24" fill="none" stroke="#38BDF8" stroke-width="5"/>'
    body += _clay_shell(165, 1085, 710, 190, c, 20, "vs")
    body += f'<rect x="944" y="610" width="14" height="680" rx="7" fill="#1E293B"/><rect x="944" y="810" width="14" height="210" rx="7" fill="#38BDF8"/>'
    return _libsvg(1080, 1920, body)


def _lib_callout_shapes(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ca") + _clay_shell(120, 620, 840, 620, c, 32, "ca")
    body += _clay_shell(180, 690, 210, 84, "#38BDF8", 42, "ca")
    body += _clay_shell(390, 880, 300, 96, c, 48, "ca")
    body += _clay_shell(680, 1080, 230, 84, "#34D399", 42, "ca")
    body += f'<path d="M290 774 Q 420 810 470 880" fill="none" stroke="#38BDF8" stroke-width="5" stroke-dasharray="12 8"/>'
    body += f'<path d="M620 976 Q 740 1000 790 1080" fill="none" stroke="#34D399" stroke-width="5" stroke-dasharray="12 8"/>'
    return _libsvg(1080, 1920, body)


def _lib_cursor_button(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "cb") + _clay_shell(140, 680, 800, 500, c, 34, "cb")
    body += f'<circle cx="540" cy="930" r="170" fill="none" stroke="{c}" stroke-width="4" opacity="0.35"/>'
    body += f'<circle cx="540" cy="930" r="115" fill="none" stroke="{c}" stroke-width="5" opacity="0.65"/>'
    body += _clay_shell(320, 880, 440, 104, "#38BDF8", 26, "cb")
    body += f'<polygon points="620,930 660,972 636,980 646,1012 630,1016 620,984 602,994" fill="#FFFFFF" stroke="#0B1220" stroke-width="3"/>'
    return _libsvg(1080, 1920, body)


def _lib_before_after_slider(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ba") + _clay_shell(110, 610, 860, 620, c, 34, "ba")
    body += _clay_shell(150, 660, 380, 500, "#F87171", 24, "ba")
    body += _clay_shell(530, 660, 400, 500, "#34D399", 24, "ba")
    body += f'<line x1="530" y1="620" x2="530" y2="1220" stroke="#FFFFFF" stroke-width="5"/>'
    body += f'<circle cx="530" cy="910" r="28" fill="#0B1324" stroke="#FFFFFF" stroke-width="4"/>'
    return _libsvg(1080, 1920, body)


def _lib_marker_draw(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "mk") + _clay_shell(110, 620, 860, 600, c, 34, "mk")
    body += f'<rect x="210" y="750" width="440" height="44" rx="18" fill="#EAF2FF" opacity="0.88"/>'
    body += f'<ellipse cx="520" cy="920" rx="260" ry="96" fill="none" stroke="{c}" stroke-width="7"/>'
    body += f'<path d="M840 700 Q 900 840 740 880" fill="none" stroke="#FFFFFF" stroke-width="6" stroke-linecap="round"/>'
    return _libsvg(1080, 1920, body)


def _lib_bento_grid(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "bg2") + _clay_shell(100, 560, 880, 740, c, 34, "bg2")
    for r in range(3):
        for col in range(3):
            x, y = 148 + col * 268, 608 + r * 224
            focus = (r == 1 and col == 1)
            body += _clay_shell(x, y, 240, 196, c if focus else "#64748B", 26, "bg2")
    return _libsvg(1080, 1920, body)


def _lib_helix_tunnel(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ht") + _clay_shell(110, 580, 860, 700, c, 34, "ht")
    for k in range(5):
        s = 120 + k * 56
        body += f'<rect x="{540-s}" y="{930-int(s*0.6)}" width="{2*s}" height="{int(s*1.2)}" rx="18" fill="none" stroke="{c}" stroke-width="3" opacity="{0.9 - k*0.14:.2f}"/>'
    return _libsvg(1080, 1920, body)


def _lib_browser_highlighter(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "bh") + _clay_shell(100, 560, 880, 720, c, 34, "bh")
    body += _clay_shell(140, 620, 260, 68, "#FACC15", 34, "bh")
    body += f'<rect x="170" y="750" width="740" height="58" rx="14" fill="#FACC15" fill-opacity="0.34" stroke="#FACC15" stroke-width="2"/>'
    body += f'<rect x="170" y="845" width="600" height="36" rx="12" fill="#EAF2FF" opacity="0.68"/>'
    body += f'<rect x="170" y="920" width="680" height="36" rx="12" fill="#EAF2FF" opacity="0.52"/>'
    return _libsvg(1080, 1920, body)


def _lib_extrude_stat(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ex") + _clay_shell(120, 620, 840, 620, c, 36, "ex")
    for d in (24, 16, 8):
        body += f'<rect x="{340+d}" y="{780+d}" width="380" height="220" rx="34" fill="#0B1324" stroke="{c}" stroke-width="3" opacity="0.65"/>'
    body += _clay_shell(340, 780, 380, 220, c, 34, "ex")
    return _libsvg(1080, 1920, body)


def _lib_db_cylinder(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "db3") + _clay_shell(180, 620, 720, 640, c, 38, "db3")
    for yy in (1040, 910, 780):
        body += f'<ellipse cx="540" cy="{yy+44}" rx="200" ry="44" fill="#0B1324" stroke="{c}" stroke-width="4"/>'
        body += f'<rect x="340" y="{yy-42}" width="400" height="86" fill="#111C33"/>'
        body += f'<line x1="340" y1="{yy-42}" x2="340" y2="{yy+44}" stroke="{c}" stroke-width="4"/>'
        body += f'<line x1="740" y1="{yy-42}" x2="740" y2="{yy+44}" stroke="{c}" stroke-width="4"/>'
        body += f'<ellipse cx="540" cy="{yy-42}" rx="200" ry="44" fill="url(#db3p)" stroke="{c}" stroke-width="4"/>'
    return _libsvg(1080, 1920, body)


def _lib_server_rack(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "sr") + _clay_shell(180, 600, 720, 680, c, 36, "sr")
    for i in range(3):
        yy = 670 + i * 184
        body += _clay_shell(240, yy, 600, 144, c, 24, "sr")
        body += f'<circle cx="300" cy="{yy+72}" r="14" fill="#34D399"/><circle cx="348" cy="{yy+72}" r="14" fill="{c}"/>'
        body += f'<rect x="410" y="{yy+58}" width="340" height="28" rx="14" fill="#EAF2FF" opacity="0.45"/>'
    return _libsvg(1080, 1920, body)


def _lib_mobile_device(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "mb") + _clay_shell(290, 520, 500, 860, c, 54, "mb")
    body += _clay_shell(326, 610, 428, 680, "#38BDF8", 28, "mb")
    body += f'<rect x="470" y="556" width="140" height="18" rx="9" fill="#0B1324" stroke="{c}" stroke-width="2"/>'
    body += f'<circle cx="540" cy="1334" r="18" fill="#FFFFFF" opacity="0.65"/>'
    return _libsvg(1080, 1920, body)


def _lib_network_globe(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "nw") + _clay_shell(140, 600, 800, 680, c, 36, "nw")
    body += f'<circle cx="540" cy="940" r="210" fill="url(#nwp)" stroke="{c}" stroke-width="5"/>'
    body += f'<ellipse cx="540" cy="940" rx="100" ry="210" fill="none" stroke="#FFFFFF" stroke-opacity="0.55" stroke-width="3"/>'
    body += f'<ellipse cx="540" cy="940" rx="210" ry="74" fill="none" stroke="#FFFFFF" stroke-opacity="0.55" stroke-width="3"/>'
    return _libsvg(1080, 1920, body)


_COMPACT_LIB_SLUGS = {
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


def _lib_chat_bubbles(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "ch") + _clay_shell(100, 580, 880, 720, c, 34, "ch")
    rows = [(150, 650, 560, 120, c), (370, 800, 560, 120, "#38BDF8"), (150, 950, 520, 120, c), (390, 1100, 540, 120, "#34D399")]
    for i, (bx, by, bw, bh, bc) in enumerate(rows):
        body += _clay_shell(bx, by, bw, bh, bc, 26, "ch")
        body += f'<rect x="{bx+36}" y="{by+48}" width="{bw-110}" height="22" rx="11" fill="#EAF2FF" opacity="0.86"/>'
    return _libsvg(1080, 1920, body)


def _lib_pr_diff(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "pr") + _clay_shell(100, 580, 880, 700, "#A855F7", 34, "pr")
    body += f'<rect x="148" y="622" width="180" height="48" rx="18" fill="#8B5CF6"/><rect x="356" y="634" width="380" height="24" rx="12" fill="#EAF2FF" opacity="0.86"/>'
    for i in range(4):
        yy = 716 + i * 130
        rc = "#F87171" if i == 0 else "#34D399"
        body += f'<rect x="148" y="{yy}" width="784" height="98" rx="18" fill="{rc}" fill-opacity="0.18" stroke="{rc}" stroke-width="2.5"/>'
        body += f'<rect x="184" y="{yy+38}" width="{420 + (i % 2) * 140}" height="20" rx="10" fill="#EAF2FF" opacity="0.86"/>'
    return _libsvg(1080, 1920, body)


def _lib_mcq_quiz(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "mq") + _clay_shell(100, 560, 880, 740, c, 34, "mq")
    body += f'<rect x="148" y="608" width="784" height="84" rx="22" fill="{c}" fill-opacity="0.22" stroke="{c}" stroke-width="2"/>'
    for i in range(4):
        yy = 724 + i * 134
        win = i == 1
        bc = "#34D399" if win else c
        body += _clay_shell(148, yy, 784, 104, bc, 22, "mq")
        body += f'<circle cx="204" cy="{yy+52}" r="24" fill="{bc}"/><rect x="250" y="{yy+40}" width="{440 - i*40}" height="22" rx="11" fill="#EAF2FF" opacity="{"0.95" if win else "0.55"}"/>'
    return _libsvg(1080, 1920, body)


def _lib_prompt_agent(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "pa") + _clay_shell(100, 570, 880, 730, c, 34, "pa")
    body += _clay_shell(148, 616, 784, 170, c, 24, "pa")
    for i in range(3):
        body += _clay_shell(148 + i * 270, 820, 244, 120, "#38BDF8" if i == 1 else c, 20, "pa")
    body += _clay_shell(148, 976, 784, 270, "#34D399", 24, "pa")
    body += f'<rect x="190" y="1032" width="520" height="24" rx="12" fill="#EAF2FF" opacity="0.88"/><rect x="190" y="1084" width="400" height="20" rx="10" fill="#34D399" opacity="0.72"/>'
    return _libsvg(1080, 1920, body)


def _lib_kpi_spark(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "kp") + _clay_shell(100, 570, 880, 720, c, 34, "kp")
    for r in range(2):
        for col in range(2):
            tx, ty = 144 + col * 408, 614 + r * 324
            tc = "#34D399" if (r + col) % 2 == 0 else c
            body += _clay_shell(tx, ty, 380, 294, tc, 26, "kp")
            body += f'<rect x="{tx+32}" y="{ty+42}" width="180" height="44" rx="16" fill="{tc}" opacity="0.82"/>'
            body += f'<polyline points="{tx+34},{ty+235} {tx+114},{ty+198} {tx+196},{ty+214} {tx+280},{ty+152} {tx+344},{ty+126}" fill="none" stroke="{tc}" stroke-width="6" stroke-linecap="round"/>'
    return _libsvg(1080, 1920, body)


def _lib_api_payload(c: str, dark: bool) -> str:
    body = _obsidian_card_defs(c, "rq") + _clay_shell(100, 580, 880, 700, c, 34, "rq")
    body += _clay_shell(148, 628, 784, 150, c, 24, "rq")
    body += f'<rect x="178" y="668" width="130" height="68" rx="16" fill="{c}"/><rect x="334" y="688" width="460" height="28" rx="14" fill="#EAF2FF" opacity="0.88"/>'
    body += f'<line x1="540" y1="778" x2="540" y2="862" stroke="#38BDF8" stroke-width="5"/><circle cx="540" cy="820" r="12" fill="#FFFFFF"/>'
    body += _clay_shell(148, 862, 784, 368, "#34D399", 24, "rq")
    body += f'<rect x="184" y="906" width="210" height="44" rx="14" fill="#34D399"/>'
    for i in range(3):
        body += f'<rect x="184" y="{982 + i * 70}" width="{520 - i * 80}" height="22" rx="11" fill="#EAF2FF" opacity="0.72"/>'
    return _libsvg(1080, 1920, body)


_SECONDARY_HEX_RING = (
    "#38BDF8", "#34D399", "#A855F7", "#FBBF24", "#FB7185", "#22D3EE",
    "#818CF8", "#4ADE80", "#F472B6", "#FB923C", "#2DD4BF", "#E879F9",
)


def _unique_svg_variant(svg: str, slug: str, idx: int, c_hex: str) -> str:
    """Inject genuine deterministic vector variation per (slug, idx) so 1000/1000 SVGs are distinct."""
    h = int(hashlib.md5(f"{slug}:{idx}".encode("utf-8")).hexdigest()[:12], 16)
    c2 = _SECONDARY_HEX_RING[(h + idx) % len(_SECONDARY_HEX_RING)]
    if c2.upper() == c_hex.upper():
        c2 = _SECONDARY_HEX_RING[(h + idx + 3) % len(_SECONDARY_HEX_RING)]
    cx = 18 + (h % 64)
    cy = 14 + ((h >> 6) % 58)
    dx = ((h >> 12) % 33) - 16
    dy = ((h >> 18) % 41) - 20
    rx = 180 + ((h >> 22) % 240)
    ry = 620 + ((h >> 28) % 620)
    r_orb = 85 + ((h >> 32) % 190)
    v_mode = idx % 8
    if v_mode == 0:
        deco = f'<circle cx="{rx}" cy="{ry}" r="{r_orb}" fill="{c2}" opacity="0.09"/><circle cx="{1080-rx}" cy="{1920-ry}" r="{r_orb//2}" fill="none" stroke="{c2}" stroke-width="2.5" opacity="0.28"/>'
    elif v_mode == 1:
        deco = f'<path d="M{120+dx} {460+dy} Q {540+dx} {360+(h%140)} {960-dx} {480-dy}" fill="none" stroke="{c2}" stroke-width="3" stroke-dasharray="10 8" opacity="0.34"/><circle cx="{540+dx}" cy="{430+dy}" r="7" fill="{c2}" opacity="0.72"/>'
    elif v_mode == 2:
        pts = " ".join(f"{160 + k*125},{1370 + ((h >> (k*4)) % 64)}" for k in range(7))
        deco = f'<polyline points="{pts}" fill="none" stroke="{c2}" stroke-width="3.5" opacity="0.40" stroke-linecap="round"/>'
    elif v_mode == 3:
        deco = "".join(f'<rect x="{140 + k*190 + (dx//2)}" y="{455 + (k%2)*14}" width="64" height="10" rx="5" fill="{c2 if k%2 else c_hex}" opacity="0.42"/>' for k in range(4))
    elif v_mode == 4:
        deco = f'<ellipse cx="540" cy="{930+dy}" rx="{380+(h%90)}" ry="{280+(h%70)}" fill="none" stroke="{c2}" stroke-width="2" stroke-dasharray="14 12" opacity="0.24"/>'
    elif v_mode == 5:
        deco = "".join(f'<circle cx="{150 + k*155}" cy="{1410 + ((h >> (k*3)) % 48)}" r="{4 + (k%3)*3}" fill="{c2}" opacity="0.52"/>' for k in range(6))
    elif v_mode == 6:
        deco = f'<polygon points="{rx},{ry} {rx+36},{ry+24} {rx+14},{ry+62} {rx-22},{ry+38}" fill="{c2}" opacity="0.18" stroke="{c2}" stroke-width="2"/>'
    else:
        deco = f'<line x1="{120+dx}" y1="1388" x2="{960+dx}" y2="1388" stroke="{c2}" stroke-width="3" opacity="0.30"/><circle cx="{220 + (h%640)}" cy="1388" r="10" fill="{c2}" opacity="0.78"/>'

    # Shift radial glow origin & inject unique geometric accents inside SVG
    patched = re.sub(r'cx="30%" cy="22%"', f'cx="{cx}%" cy="{cy}%"', svg, count=1)
    if '</svg>' in patched:
        patched = patched.replace('</svg>', f'<g id="v{idx:04d}">{deco}</g></svg>')
    return patched


def _pick_category_renderer(slug: str, kind: str):
    if slug in {"chat_bubbles", "speech_bubbles", "comment_replies"}:
        return _lib_chat_bubbles
    if slug in {"pull_request_cards", "diff_highlights", "repo_structures"}:
        return _lib_pr_diff
    if slug in {"mcq_templates", "poll_cards", "fill_in_the_blanks", "flashcards", "myth_busters"}:
        return _lib_mcq_quiz
    if slug in {"prompt_cards", "prompt_templates", "rag_pipelines", "agent_loops"}:
        return _lib_prompt_agent
    if slug in {"kpi_cards", "executive_scorecards", "interview_scorecards", "dashboard_widgets", "trend_sparklines", "variance_bars"}:
        return _lib_kpi_spark
    if slug in {"api_schemas", "rest_endpoints", "request_response_pairs", "webhooks_events", "http_status_badges"}:
        return _lib_api_payload
    if slug in {"iam_access_cards", "audit_compliance_seals", "pii_masking_overlays", "encryption_locks", "security_shields"}:
        return _lib_security_gate
    if slug in {"notification_popups", "modal_dialogs", "monitoring_alerts", "schema_drift_alerts"}:
        return _lib_alert_popup
    if slug in {"timelines", "roadmaps"}:
        return _lib_process_motion
    if slug == "interactive_process_motion":
        return _lib_process_motion
    if slug == "data_storytelling_motion":
        return _lib_story_motion
    if slug == "micro_interactions_motion":
        return _lib_micro_motion
    if slug == "file_transfer_streams":
        return _lib_file_transfer
    if slug == "interactive_alert_popups":
        return _lib_alert_popup
    if slug == "zero_trust_gates":
        return _lib_security_gate
    if slug == "laptop_web_demos":
        return _lib_laptop_demo
    if slug == "viewport_scroll_frames":
        return _lib_viewport_scroll
    if slug == "callout_annotations":
        return _lib_callout_shapes
    if slug == "interactive_cursor_buttons":
        return _lib_cursor_button
    if slug == "before_after_slider_cards":
        return _lib_before_after_slider
    if slug == "marker_callout_draws":
        return _lib_marker_draw
    if slug == "bento_tile_grids":
        return _lib_bento_grid
    if slug == "kinetic_helix_tunnels":
        return _lib_helix_tunnel
    if slug == "browser_highlighter_demos":
        return _lib_browser_highlighter
    if slug == "extrude_typography_stats":
        return _lib_extrude_stat
    if slug == "claude_ai_agents":
        return _lib_code
    if slug == "database_cylinders_3d":
        return _lib_db_cylinder
    if slug == "server_rack_clusters":
        return _lib_server_rack
    if slug == "network_vpc_tunnels":
        return _lib_network_globe
    if slug == "mobile_app_devices":
        return _lib_mobile_device
    if slug == "git_branch_workflows":
        return _lib_tree
    if slug in {"logos_brands", "cloud_providers"}:
        return _lib_brand_crest
    if slug in _SPLIT_VS_SLUGS:
        return _lib_split_vs
    if slug in _VENN_SLUGS:
        return _lib_venn
    if slug in _FUNNEL_SLUGS:
        return _lib_funnel
    if slug in _TREE_SLUGS:
        return _lib_tree
    if slug in _FLOW_SLUGS:
        return _lib_flow
    if slug in _HUB_SLUGS:
        return _lib_diagram
    return LIB_RENDERERS.get(kind)


def build_library(only_slugs: set[str] | None = None) -> list[dict]:
    from library_registry import iter_categories

    entries: list[dict] = []
    for slug, kind, cat_tags in iter_categories():
        if only_slugs and slug not in only_slugs:
            continue
        render = _pick_category_renderer(slug, kind)
        if render is None:
            print(f"[library] WARNING: no renderer for kind '{kind}' ({slug})")
            continue
        folder = ASSETS / slug
        folder.mkdir(parents=True, exist_ok=True)
        for p in folder.glob("*.svg"):  # wipe so the count stays exact on re-runs
            p.unlink()
        for idx in range(1000):
            ti = idx % len(TOPICS)
            vi = idx // len(TOPICS)
            sc_slug, sc_tags = TOPICS[ti]
            supp = "_".join(_supp_tokens(sc_tags))
            cslug, chex, cmood, ctags = SCENE_COLORS[(ti + vi + len(slug) + idx) % len(SCENE_COLORS)]
            stem = "_".join([slug, sc_slug, cslug, f"v{vi + 1:02d}_{idx + 1:04d}"] + ([supp] if supp else []))
            dark = True
            svg_txt = _unique_svg_variant(render(chex, dark), slug, idx, chex)
            (folder / f"{stem}.svg").write_text(svg_txt, encoding="utf-8")
            entries.append({
                "id": f"lib.{stem}", "kind": kind, "name": f"{pretty(slug)} {pretty(sc_slug)} {cslug.title()}",
                "path": f"assets/{slug}/{stem}.svg",
                "tags": sorted(set(cat_tags) | set(ctags) | set(sc_tags) | {"library", kind, slug}),
                "role": {"overlay": "effect", "wallpaper": "background", "audio": "sfx"}.get(kind, "overlay"),
                "mood": cmood, "category": slug,
                "use_when": sorted(set(cat_tags) | set(sc_tags))[:6],
                "avoid_with": [], "meta": {"kind": kind, "color": cslug, "scene": sc_slug},
            })
    print(f"[library] {len(entries)} assets across {len({e['category'] for e in entries})} categories")
    return entries


# ---------------------------------------------------------------------------
# 9. MANIFEST  (delegated to build_manifest.py — the zero-hardcode indexer)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # 1) synthesise / refresh every asset file on disk ...
    #    (pass names to rebuild only those categories, e.g. `python3 scripts/expand_assets.py icons`)
    BUILDERS = [
        ("icons", build_icons), ("motion", build_motion), ("sfx", build_sfx),
        ("fonts", build_fonts), ("palettes", build_palettes),
        ("captions", build_captions), ("backgrounds", build_backgrounds),
        ("library", build_library),
    ]
    wanted = {a for a in sys.argv[1:] if not a.startswith("-")}
    only_slugs = set()
    for arg in list(wanted):
        if arg.startswith("slugs:"):
            wanted.discard(arg)
            wanted.add("library")
            only_slugs.update(s.strip() for s in arg.split(":", 1)[1].split(",") if s.strip())
    for name, fn in BUILDERS:
        if not wanted or name in wanted:
            if name == "library" and only_slugs:
                build_library(only_slugs=only_slugs)
            else:
                fn()
    # 2) ... then scan assets/ and (re)write manifest.json v3.0 + manifest_compact.json
    from build_manifest import build_manifests  # sibling module in scripts/
    build_manifests()
    print("DONE")
