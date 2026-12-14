"""Expand the NanoPro asset library and rebuild assets/manifest.json.

Guarantees at least 200 assets in every folder so the Asset Mapper has a rich,
topic-matched library:
  * 200+ Iconify icons  (curated aliases + auto-pulled collection icons)
  * 200+ animated 3D-motion SVG overlays  (archetype x colour matrix)
  * 200+ procedurally synthesised SFX  (wave module, no external deps)
  * 200+ web/display fonts  (Google Fonts, OFL)
  * 200+ theme palettes
Every asset carries topic tags so the blueprint matcher can pick assets per topic.

Run:  python3 scripts/expand_assets.py
"""
from __future__ import annotations

import colorsys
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
ICONS_DIR = ASSETS / "icons"

for d in (ICONS_CACHE, MOTION_DIR, SFX_DIR, FONTS_DIR, PALETTE_DIR, ICONS_DIR):
    d.mkdir(parents=True, exist_ok=True)

from core.svg_engine import ICON_ALIASES, _safe_cache_name  # noqa: E402

FTP = 8  # network timeout for icon/font fetches
ICON_TARGET = 220
MOTION_TARGET = 220
SFX_TARGET = 220
FONT_TARGET = 200
PALETTE_TARGET = 220


def pretty(key: str) -> str:
    return re.sub(r"\s+", " ", key.replace("_", " ").replace("-", " ")).strip().title()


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


def _tags_for(key: str, icon_id: str) -> list[str]:
    tags = {key, *[t for t in re.split(r"[_\-\s]+", key) if t]}
    lowered = key.lower()
    for cat, keys in CATEGORY_HINT.items():
        if any(k in lowered for k in keys):
            tags.add(cat)
    prefix = icon_id.split(":", 1)[0]
    tags.add(prefix)
    return sorted(tags)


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


def build_icons() -> list[dict]:
    entries: list[dict] = []
    seen: set[str] = set()

    def add(key: str, icon_id: str, extra_tags: list[str] | None = None) -> bool:
        fname = download_icon(icon_id)
        if not fname or fname in seen:
            return False
        seen.add(fname)
        tags = _tags_for(key, icon_id)
        if extra_tags:
            tags = sorted(set(tags) | set(extra_tags))
        entries.append({
            "id": f"icons.{key}", "kind": "icon", "name": pretty(key),
            "path": f"assets/icons_cache/{fname}", "tags": tags,
        })
        return True

    ok = 0
    for key, icon_id in sorted(ICON_ALIASES.items()):
        ok += 1 if add(key, icon_id) else 0

    # hand-curated extras (avatars + emoji) that are not Iconify aliases
    for aid, name, path, tags in [
        ("icons.avatar_candidate_m", "Candidate (M)", "assets/icons/v41_candidate_3d.png", ["avatar", "candidate", "3d", "interview"]),
        ("icons.avatar_candidate_f", "Candidate (F)", "assets/icons/v41_candidate_female_3d.png", ["avatar", "candidate", "female", "3d", "interview"]),
        ("icons.avatar_interviewer_m", "Interviewer (M)", "assets/icons/v41_interviewer_3d.png", ["avatar", "interviewer", "3d", "interview"]),
        ("icons.avatar_interviewer_f", "Interviewer (F)", "assets/icons/v41_interviewer_female_3d.png", ["avatar", "interviewer", "female", "3d", "interview"]),
        ("icons.brain_emoji", "Brain Emoji", "assets/icons_cache/fluent-emoji-flat_brain.svg", ["brain", "ai", "ml", "llm", "emoji"]),
        ("icons.rocket_emoji", "Rocket Emoji", "assets/icons_cache/fluent-emoji-flat_rocket.svg", ["rocket", "launch", "growth", "emoji"]),
    ]:
        if (BASE / path).exists():
            entries.append({"id": aid, "kind": "icon", "name": name, "path": path, "tags": tags})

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
                key = f"{prefix}_{nm}"
                entries.append({
                    "id": f"icons.{key}", "kind": "icon", "name": pretty(nm),
                    "path": f"assets/icons_cache/{fname}",
                    "tags": _tags_for(key, f"{prefix}:{nm}"),
                })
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
MOTION_COLORS: list[tuple[str, str, list[str]]] = [
    ("azure", "#38BDF8", ["cool", "accent", "data", "blue"]),
    ("cyan", "#22D3EE", ["cool", "flow", "tech", "blue"]),
    ("violet", "#A855F7", ["creative", "premium", "purple"]),
    ("emerald", "#34D399", ["data", "success", "calm", "green"]),
    ("amber", "#FBBF24", ["warning", "warm", "alert", "yellow"]),
    ("rose", "#F472B6", ["creative", "soft", "pink"]),
    ("red", "#F87171", ["error", "danger", "hot", "red"]),
    ("blue", "#60A5FA", ["cloud", "corporate", "blue"]),
    ("indigo", "#818CF8", ["ai", "ml", "indigo"]),
    ("lime", "#A3E635", ["eco", "bright", "lime"]),
    ("slate", "#CBD5E1", ["neutral", "mono", "slate"]),
    ("gold", "#FDE047", ["luxury", "gold", "warm"]),
]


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
            entries.append({"id": f"motion.{name}", "kind": "motion", "name": label, "path": f"assets/reference_etl/{name}.png", "tags": tags})
    for slug, label, tags, fn in MOTION_ARCHETYPES:
        for ci, (cslug, chex, ctags) in enumerate(MOTION_COLORS):
            if len(entries) >= MOTION_TARGET:
                break
            alt = MOTION_COLORS[(ci + 5) % len(MOTION_COLORS)][1]
            (MOTION_DIR / f"{slug}_{cslug}.svg").write_text(fn(chex, alt), encoding="utf-8")
            entries.append({
                "id": f"motion.{slug}_{cslug}", "kind": "motion", "name": f"{label} {cslug.title()}",
                "path": f"assets/3d_motion/{slug}_{cslug}.svg",
                "tags": sorted(set(tags) | set(ctags) | {"3d", "overlay", "motion"}),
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
    """Sum parts of possibly different lengths, zero-padding to the longest."""
    n = max(len(p) for p in parts)
    out = np.zeros(n, dtype=np.float64)
    for p in parts:
        out[: len(p)] += p
    return out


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


def build_sfx() -> list[dict]:
    entries = []
    for slug, label, tags, fn in SFX_SPECS:
        _write_wav(slug, fn())
        entries.append({"id": f"sfx.{slug}", "kind": "sfx", "name": label, "path": f"assets/sfx/{slug}.wav", "tags": tags})
    # keep the existing long BGM tracks
    for slug, label, tags in [
        ("lofi_cyber_bgm", "Lofi Cyber BGM", ["bgm", "lofi", "calm"]),
        ("dark_cyber_suspense", "Dark Cyber Suspense", ["bgm", "suspense", "tension"]),
        ("upbeat_electro_pulse", "Upbeat Electro Pulse", ["bgm", "upbeat", "energetic"]),
        ("marker_scribble", "Marker Scribble", ["scribble", "draw", "whiteboard"]),
        ("sticky_pop", "Sticky Pop", ["pop", "sticky", "ui"]),
    ]:
        if (SFX_DIR / f"{slug}.wav").exists():
            entries.append({"id": f"sfx.{slug}", "kind": "sfx", "name": label, "path": f"assets/sfx/{slug}.wav", "tags": tags})

    # generated variety to guarantee >= 200 sounds
    kinds = {"sine": ["soft", "ambient"], "tri": ["bright", "retro"], "square": ["chip", "arcade"]}
    freqs = [110, 140, 180, 220, 280, 330, 440, 520, 620, 760, 880, 1100, 1320, 1600, 1980, 2200, 2600, 3200]
    durs = [0.05, 0.1, 0.18, 0.3, 0.5]
    for kind, ktags in kinds.items():
        for f in freqs:
            for d in durs:
                if len(entries) >= SFX_TARGET:
                    break
                slug = f"tone_{kind}_{f}hz_{int(d * 1000)}ms"
                _write_wav(slug, _tone(f, d, kind, 0.005, 0.6))
                entries.append({
                    "id": f"sfx.{slug}", "kind": "sfx",
                    "name": f"{ktags[0].title()} Tone {f} Hz {int(d * 1000)} ms",
                    "path": f"assets/sfx/{slug}.wav", "tags": _sfx_tags(f, d, ktags + ["tone"]),
                })
    for f0, f1 in [(180, 2400), (300, 3200), (3000, 260), (2400, 400), (600, 1200), (1200, 60), (400, 1800)]:
        for d in (0.15, 0.3, 0.5):
            if len(entries) >= SFX_TARGET:
                break
            slug = f"sweep_{f0}to{f1}hz_{int(d * 1000)}ms"
            _write_wav(slug, _sweep(f0, f1, d))
            entries.append({
                "id": f"sfx.{slug}", "kind": "sfx",
                "name": f"Sweep {f0}-{f1} Hz {int(d * 1000)} ms",
                "path": f"assets/sfx/{slug}.wav", "tags": _sfx_tags(f1, d, ["sweep", "transition", "riser", "whoosh"]),
            })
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
# A diverse, evenly-spread slice of Google Fonts (OFL) picked from the repo tree.
FONT_PATHS = """
ofl/42dotsans/42dotSans[wght].ttf
ofl/acme/Acme-Regular.ttf
ofl/afacadflux/AfacadFlux[slnt,wght].ttf
ofl/akayakanadaka/AkayaKanadaka-Regular.ttf
ofl/alansans/AlanSans[wght].ttf
ofl/alegreyasans/AlegreyaSans-Regular.ttf
ofl/alice/Alice-Regular.ttf
ofl/allerta/Allerta-Regular.ttf
ofl/almendradisplay/AlmendraDisplay-Regular.ttf
ofl/alumnisanssc/AlumniSansSC-Italic[wght].ttf
ofl/amiko/Amiko-Regular.ttf
ofl/ancizarserif/AncizarSerif-Italic[wght].ttf
ofl/anekkannada/AnekKannada[wdth,wght].ttf
ofl/annapurnasil/AnnapurnaSIL-Regular.ttf
ofl/anton/Anton-Regular.ttf
ofl/arbutus/Arbutus-Regular.ttf
ofl/arefruqaaink/ArefRuqaaInk-Regular.ttf
ofl/arsenal/Arsenal-Regular.ttf
ofl/asapsharp/AsapSharp-Italic[wdth,wght].ttf
ofl/asul/Asul-Regular.ttf
ofl/aubrey/Aubrey-Regular.ttf
ofl/averiasanslibre/AveriaSansLibre-Regular.ttf
ofl/badeendisplay/BadeenDisplay-Regular.ttf
ofl/ballet/Ballet[opsz].ttf
ofl/baloopaaji2/BalooPaaji2[wght].ttf
ofl/barlow/Barlow-Regular.ttf
ofl/baskervvillesc/BaskervvilleSC[wght].ttf
ofl/bbhbogle/BBHBogle-Regular.ttf
ofl/bellefair/Bellefair-Regular.ttf
ofl/berkshireswash/BerkshireSwash-Regular.ttf
ofl/bethellen/BethEllen-Regular.ttf
ofl/bigshoulders/BigShoulders[opsz,wght].ttf
ofl/bigshouldersinlinetextsc/BigShouldersInlineTextSC[wght].ttf
ofl/bigshoulderstextsc/BigShouldersTextSC[wght].ttf
ofl/biryani/Biryani-Regular.ttf
ofl/bitcountpropdouble/BitcountPropDouble[CRSV,ELSH,ELXP,slnt,wght].ttf
ofl/bizudgothic/BIZUDGothic-Regular.ttf
ofl/blackopsone/BlackOpsOne-Regular.ttf
ofl/bokor/Bokor-Regular.ttf
ofl/borel/Borel-Regular.ttf
ofl/brawler/Brawler-Regular.ttf
ofl/bubblegumsans/BubblegumSans-Regular.ttf
ofl/bungeeinline/BungeeInline-Regular.ttf
ofl/bytesized/Bytesized-Regular.ttf
ofl/cagliostro/Cagliostro-Regular.ttf
ofl/cambay/Cambay-Regular.ttf
ofl/capriola/Capriola[wght].ttf
ofl/carroisgothicsc/CarroisGothicSC-Regular.ttf
ofl/caudex/Caudex-Regular.ttf
ofl/changa/Changa[wght].ttf
ofl/chauphilomeneone/ChauPhilomeneOne-Regular.ttf
ofl/chicle/Chicle-Regular.ttf
ofl/chocolateclassicalsans/ChocolateClassicalSans-Regular.ttf
ofl/climatecrisis/ClimateCrisis[YEAR].ttf
ofl/comforterbrush/ComforterBrush-Regular.ttf
ofl/content/Content-Regular.ttf
ofl/corinthia/Corinthia-Regular.ttf
ofl/cossettetexte/CossetteTexte-Regular.ttf
ofl/creepster/Creepster-Regular.ttf
ofl/cutive/Cutive-Regular.ttf
ofl/darkergrotesque/DarkerGrotesque[wght].ttf
ofl/dekko/Dekko-Regular.ttf
ofl/denkone/DenkOne-Regular.ttf
ofl/diplomata/Diplomata-Regular.ttf
ofl/dokdo/Dokdo-Regular.ttf
ofl/dotgothic16/DotGothic16-Regular.ttf
ofl/dynapuff/DynaPuff[wdth,wght].ttf
ofl/eduauvicwantarrows/EduAUVICWANTArrows[wght].ttf
ofl/edusabeginner/EduSABeginner[wght].ttf
ofl/elsie/Elsie-Regular.ttf
ofl/encodesanssc/EncodeSansSC[wdth,wght].ttf
ofl/epilogue/Epilogue[wght].ttf
ofl/euphoriascript/EuphoriaScript-Regular.ttf
ofl/facultyglyphic/FacultyGlyphic-Regular.ttf
ofl/fascinateinline/FascinateInline-Regular.ttf
ofl/felipa/Felipa-Regular.ttf
ofl/finlandicatext/FinlandicaText[wght].ttf
ofl/fjallaone/FjallaOne-Regular.ttf
ofl/flowrounded/FlowRounded-Regular.ttf
ofl/frankruhllibre/FrankRuhlLibre[wght].ttf
ofl/fresca/Fresca-Regular.ttf
ofl/fustat/Fustat[wght].ttf
ofl/galada/Galada-Regular.ttf
ofl/gayathri/Gayathri-Regular.ttf
ofl/genos/Genos[wght].ttf
ofl/georama/Georama[wdth,wght].ttf
ofl/gidole/Gidole-Regular.ttf
ofl/gloock/Gloock-Regular.ttf
ofl/golostext/GolosText[wght].ttf
ofl/graduate/Graduate-Regular.ttf
ofl/grechenfuemen/GrechenFuemen-Regular.ttf
ofl/gugi/Gugi-Regular.ttf
ofl/gurajada/Gurajada-Regular.ttf
ofl/hammersmithone/HammersmithOne-Regular.ttf
ofl/hannari/Hannari-Regular.ttf
ofl/heebo/Heebo[wght].ttf
ofl/hinamincho/HinaMincho-Regular.ttf
ofl/hindmysuru/HindMysuru-Regular.ttf
ofl/hubballi/Hubballi-Regular.ttf
ofl/ibmplexsans/IBMPlexSans[wdth,wght].ttf
ofl/ibmplexsansthai/IBMPlexSansThai-Regular.ttf
ofl/imfelldoublepica/IMFELLDoublePica-Regular.ttf
ofl/imfellfrenchcanonsc/IMFeFCsc28P.ttf
ofl/inder/Inder-Regular.ttf
ofl/inspiration/Inspiration-Regular.ttf
ofl/iosevkacharonmono/IosevkaCharonMono-Regular.ttf
ofl/jacquard12/Jacquard12-Regular.ttf
ofl/jacquesfrancoisshadow/JacquesFrancoisShadow-Regular.ttf
ofl/jejumyeongjo/JejuMyeongjo-Regular.ttf
ofl/jersey25/Jersey25-Regular.ttf
ofl/jomhuria/Jomhuria-Regular.ttf
ofl/judson/Judson-Regular.ttf
ofl/kablammo/Kablammo[MORF].ttf
ofl/kalnia/Kalnia[wdth,wght].ttf
ofl/karantina/Karantina-Regular.ttf
ofl/kavivanar/Kavivanar-Regular.ttf
ofl/kenia/Kenia-Regular.ttf
ofl/kiteone/KiteOne-Regular.ttf
ofl/kohsantepheap/KohSantepheap-Regular.ttf
ofl/kreon/Kreon[wght].ttf
ofl/kumarone/KumarOne-Regular.ttf
ofl/laila/Laila-Regular.ttf
ofl/lavishlyyours/LavishlyYours-Regular.ttf
ofl/lemon/Lemon-Regular.ttf
ofl/lexendmega/LexendMega[wght].ttf
ofl/libertinussans/LibertinusSans-Regular.ttf
ofl/librebarcode39extendedtext/LibreBarcode39ExtendedText-Regular.ttf
ofl/librecaslontext/LibreCaslonText[wght].ttf
ofl/limelight/Limelight-Regular.ttf
ofl/liujianmaocao/LiuJianMaoCao-Regular.ttf
ofl/londrinaoutline/LondrinaOutline-Regular.ttf
ofl/lovelight/LoveLight-Regular.ttf
ofl/lustria/Lustria-Regular.ttf
ofl/macondoswashcaps/MacondoSwashCaps-Regular.ttf
ofl/mako/Mako-Regular.ttf
ofl/mansalva/Mansalva-Regular.ttf
ofl/marhey/Marhey[wght].ttf
ofl/martianmono/MartianMono[wdth,wght].ttf
ofl/mavenpro/MavenPro[wght].ttf
ofl/meerainimai/MeeraInimai-Regular.ttf
ofl/merriweather/Merriweather[opsz,wdth,wght].ttf
ofl/metropolitanline/MetropolitanLine-Regular.ttf
ofl/miltoniantattoo/MiltonianTattoo-Regular.ttf
ofl/missfajardose/MissFajardose-Regular.ttf
ofl/mogra/Mogra-Regular.ttf
ofl/momotrustsans/MomoTrustSans[wght].ttf
ofl/monsieurladoulaise/MonsieurLaDoulaise-Regular.ttf
ofl/montserratsubrayada/MontserratSubrayada-Regular.ttf
ofl/mousememoirs/MouseMemoirs-Regular.ttf
ofl/mpluscodelatin/MPLUSCodeLatin[wdth,wght].ttf
ofl/mrssheppards/MrsSheppards-Regular.ttf
ofl/murecho/Murecho[wght].ttf
ofl/namdhinggo/Namdhinggo-Regular.ttf
ofl/natasans/NataSans[wght].ttf
ofl/nevermind/Nevermind[wght].ttf
ofl/niconne/Niconne-Regular.ttf
ofl/nosifer/Nosifer-Regular.ttf
ofl/notoemoji/NotoEmoji[wght].ttf
ofl/notosans/NotoSans[wdth,wght].ttf
ofl/notosansgujarati/NotoSansGujarati[wdth,wght].ttf
ofl/notosansjavanese/NotoSansJavanese[wght].ttf
ofl/notosanslaolooped/NotoSansLaoLooped[wdth,wght].ttf
ofl/notosansmyanmar/NotoSansMyanmar[wdth,wght].ttf
ofl/notosansoriya/NotoSansOriya[wdth,wght].ttf
ofl/notosanssc/NotoSansSC[wght].ttf
ofl/notosanstc/NotoSansTC[wght].ttf
ofl/notoserifdevanagari/NotoSerifDevanagari[wdth,wght].ttf
ofl/notoserifgujarati/NotoSerifGujarati[wght].ttf
ofl/notoserifsinhala/NotoSerifSinhala[wdth,wght].ttf
ofl/novaflat/NovaFlat.ttf
ofl/ntr/NTR-Regular.ttf
ofl/offside/Offside-Regular.ttf
ofl/oleoscript/OleoScript-Regular.ttf
ofl/orbitron/Orbitron[wght].ttf
ofl/outfit/Outfit[wght].ttf
ofl/oxanium/Oxanium[wght].ttf
ofl/palanquindark/PalanquinDark-Regular.ttf
ofl/passeroone/PasseroOne-Regular.ttf
ofl/pattaya/Pattaya-Regular.ttf
ofl/petitformalscript/PetitFormalScript-Regular.ttf
ofl/pinyonscript/PinyonScript-Regular.ttf
ofl/playfair/Playfair[opsz,wdth,wght].ttf
ofl/playpensansthai/PlaypenSansThai[wght].ttf
ofl/pollerone/PollerOne.ttf
ofl/poorstory/PoorStory-Regular.ttf
ofl/praise/Praise-Regular.ttf
ofl/prompt/Prompt-Regular.ttf
ofl/ptmono/PTM55FT.ttf
ofl/puppiesplay/PuppiesPlay-Regular.ttf
ofl/quattrocento/Quattrocento-Regular.ttf
ofl/racingsansone/RacingSansOne-Regular.ttf
ofl/ralewaydots/RalewayDots-Regular.ttf
ofl/ranchers/Ranchers-Regular.ttf
ofl/redacted/Redacted-Regular.ttf
ofl/redaction50/Redaction50-Regular.ttf
ofl/redhattext/RedHatText[wght].ttf
ofl/rem/REM[wght].ttf
ofl/risque/Risque-Regular.ttf
ofl/rock3d/Rock3D-Regular.ttf
ofl/rosarivo/Rosarivo-Regular.ttf
ofl/rubikbeastly/RubikBeastly-Regular.ttf
ofl/rubikdoodletriangles/RubikDoodleTriangles-Regular.ttf
ofl/rubikmarkerhatch/RubikMarkerHatch-Regular.ttf
ofl/rubikpuddles/RubikPuddles-Regular.ttf
ofl/rufina/Rufina-Regular.ttf
ofl/ruwudu/Ruwudu-Regular.ttf
ofl/sairaextracondensed/SairaExtraCondensed-Regular.ttf
ofl/sankofadisplay/SankofaDisplay-Regular.ttf
ofl/sarina/Sarina-Regular.ttf
ofl/scheherazadenew/ScheherazadeNew-Regular.ttf
ofl/sedan/Sedan-Regular.ttf
ofl/sevillana/Sevillana-Regular.ttf
ofl/shanti/Shanti-Regular.ttf
ofl/shipporiminchob1/ShipporiMinchoB1-Regular.ttf
ofl/sigmarone/SigmarOne-Regular.ttf
ofl/singleday/SingleDay-Regular.ttf
ofl/sixtyfour/Sixtyfour[BLED,SCAN].ttf
ofl/smoochsans/SmoochSans[wght].ttf
ofl/sofia/Sofia-Regular.ttf
ofl/sometypemono/SometypeMono[wght].ttf
ofl/sourcecodepro/SourceCodePro[wght].ttf
ofl/specialgothiccondensedone/SpecialGothicCondensedOne-Regular.ttf
ofl/splash/Splash-Regular.ttf
ofl/squadaone/SquadaOne-Regular.ttf
ofl/staatliches/Staatliches-Regular.ttf
ofl/sticknobills/StickNoBills[wght].ttf
ofl/stintultracondensed/StintUltraCondensed-Regular.ttf
ofl/tangerine/Tangerine-Regular.ttf
ofl/teko/Teko[wght].ttf
ofl/tenaliramakrishna/TenaliRamakrishna-Regular.ttf
ofl/thegirlnextdoor/TheGirlNextDoor-Regular.ttf
ofl/tinos/Tinos-Regular.ttf
ofl/trirong/Trirong-Regular.ttf
ofl/ubuntu/Ubuntu-Regular.ttf
ofl/ultra/Ultra-Regular.ttf
ofl/unbounded/Unbounded[wght].ttf
ofl/underdog/Underdog-Regular.ttf
ofl/varelaround/VarelaRound-Regular.ttf
ofl/vazirmatn/Vazirmatn[wght].ttf
ofl/vollkorn/Vollkorn[wght].ttf
ofl/walterturncoat/WalterTurncoat-Regular.ttf
ofl/workbench/Workbench[BLED,SCAN].ttf
ofl/yellowtail/Yellowtail-Regular.ttf
ofl/zenantique/ZenAntique-Regular.ttf
ofl/zeyada/Zeyada-Regular.ttf
""".split()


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


def _safe_font_name(rel: str) -> tuple[str, str]:
    family = rel.split("/")[1]
    base = rel.split("/")[-1]
    stem = re.sub(r"[^A-Za-z0-9]+", "_", base[:-4]).strip("_")
    fname = f"{stem}.ttf"
    label = re.sub(r"\s+", " ", re.sub(r"([a-z])([A-Z])", r"\1 \2", base[:-4].replace("-", " "))).strip()
    return fname, label


def build_fonts() -> list[dict]:
    entries = [
        {"id": "fonts.dejavu", "kind": "font", "name": "DejaVu Sans (UI)", "path": "assets/fonts/DejaVuSans.ttf", "tags": ["sans", "heading", "caption", "ui"]},
        {"id": "fonts.dejavu_bold", "kind": "font", "name": "DejaVu Sans Bold", "path": "assets/fonts/DejaVuSans-Bold.ttf", "tags": ["sans", "bold", "heading"]},
        {"id": "fonts.dejavu_mono", "kind": "font", "name": "DejaVu Sans Mono", "path": "assets/fonts/DejaVuSansMono.ttf", "tags": ["mono", "code", "terminal"]},
    ]
    seen: set[str] = {e["path"].split("/")[-1] for e in entries}

    def add(fname: str, label: str, tags: list[str]) -> None:
        seen.add(fname)
        entries.append({
            "id": "fonts." + re.sub(r"[^a-z0-9]+", "_", fname.lower()).strip("_"),
            "kind": "font", "name": label, "path": f"assets/fonts/{fname}", "tags": sorted(set(tags)),
        })

    # curated favourites first
    for fname, label, rel, tags in FONT_SPECS:
        dst = FONTS_DIR / fname
        if not dst.exists() or dst.stat().st_size < 2000:
            for base in FONT_BASES:
                try:
                    r = requests.get(base + rel, timeout=25)
                    if r.status_code == 200 and 2000 < len(r.content) <= MAX_FONT_BYTES and r.content[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"):
                        dst.write_bytes(r.content)
                        break
                except Exception:
                    continue
        if dst.exists() and 2000 < dst.stat().st_size <= MAX_FONT_BYTES and fname not in seen:
            add(fname, label, tags)

    # top up from the OFL slice until we hit the target
    for rel in FONT_PATHS:
        if len(entries) >= FONT_TARGET:
            break
        fname, label = _safe_font_name(rel)
        if fname in seen:
            continue
        dst = FONTS_DIR / fname
        if not dst.exists() or dst.stat().st_size < 2000:
            for base in FONT_BASES:
                try:
                    r = requests.get(base + rel, timeout=25)
                    if r.status_code == 200 and 2000 < len(r.content) <= MAX_FONT_BYTES and r.content[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"):
                        dst.write_bytes(r.content)
                        break
                except Exception:
                    continue
        if dst.exists() and 2000 < dst.stat().st_size <= MAX_FONT_BYTES:
            add(fname, label, _font_tags(rel.split("/")[1]))
    print(f"[fonts] {len(entries)} fonts")
    return entries


# ---------------------------------------------------------------------------
# 5. THEME PALETTES
# ---------------------------------------------------------------------------
def _hsl(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))


HUE_NAMES = ["red", "orange", "amber", "yellow", "lime", "green", "emerald", "teal", "cyan", "sky", "blue", "indigo", "violet", "purple", "fuchsia", "pink", "rose", "crimson", "brown", "graphite"]
PALETTE_STYLES: list[tuple[str, str, list[str], bool]] = [
    ("neon", "Neon", ["neon", "dark", "glow", "tech"], False),
    ("pastel", "Pastel", ["pastel", "soft", "light", "friendly"], True),
    ("corporate", "Corporate", ["corporate", "business", "clean"], False),
    ("retro", "Retro", ["retro", "vintage", "warm"], False),
    ("cyberpunk", "Cyberpunk", ["cyberpunk", "edgy", "dark", "tech"], False),
    ("minimal", "Minimal", ["minimal", "clean", "studio", "light"], True),
    ("lux", "Luxury", ["luxury", "gold", "premium"], False),
    ("eco", "Eco", ["eco", "green", "calm", "nature"], False),
    ("sunset", "Sunset", ["sunset", "warm", "gradient", "creative"], False),
    ("mono", "Mono", ["mono", "neutral", "slate", "corporate"], False),
    ("candy", "Candy", ["candy", "bright", "playful", "light"], True),
]


def build_palettes() -> list[dict]:
    entries = []
    fields = ["base", "surface", "surface_alt", "primary", "secondary", "accent", "success", "warning", "danger", "text", "text_muted", "grid", "glow"]
    for style, slabel, stags, light in PALETTE_STYLES:
        for hi in range(20):
            if len(entries) >= PALETTE_TARGET:
                break
            hue = hi * 18
            sat = 0.35 if style in ("minimal", "mono") else 0.7
            lum = 0.55 if style in ("pastel", "minimal", "candy") else 0.6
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
            name = f"{slabel} {HUE_NAMES[hi % len(HUE_NAMES)].title()}"
            slug = f"{style}_{hue:03d}"
            data = {"id": slug, "name": name}
            data.update({k: cols[k] for k in fields})
            (PALETTE_DIR / f"{slug}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            entries.append({
                "id": f"palette.{slug}", "kind": "palette", "name": name,
                "path": f"assets/theme_palettes/{slug}.json",
                "tags": sorted(set(stags) | {HUE_NAMES[hi % len(HUE_NAMES)], "palette", "theme"}),
            })
    print(f"[palettes] {len(entries)}")
    return entries


# ---------------------------------------------------------------------------
# 6. MANIFEST
# ---------------------------------------------------------------------------
def rebuild_manifest(icons, motion, sfx, fonts, palettes) -> None:
    manifest = {
        "version": "2.4.0",
        "edition": "Enterprise",
        "app": "NanoPro Reel Maker",
        "description": "Asset registry for NanoPro Reel Maker v2.4 — icons, 3D motion overlays, SFX, fonts and theme palettes consumed by the blueprint matcher.",
        "folders": [
            {"id": "icons", "label": "icons/", "path": "assets/icons", "kind": "icon", "icon": "◈"},
            {"id": "3d_motion", "label": "3d_motion/", "path": "assets/3d_motion", "kind": "motion", "icon": "❖"},
            {"id": "sfx", "label": "sfx/", "path": "assets/sfx", "kind": "sfx", "icon": "♪"},
            {"id": "fonts", "label": "fonts/", "path": "assets/fonts", "kind": "font", "icon": "T"},
            {"id": "theme_palettes", "label": "theme_palettes/", "path": "assets/theme_palettes", "kind": "palette", "icon": "◐"},
        ],
        "assets": icons + motion + sfx + fonts + palettes,
    }
    (ASSETS / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for a in manifest["assets"]:
        counts[a["kind"]] = counts.get(a["kind"], 0) + 1
    print(f"[manifest] total {len(manifest['assets'])} -> {counts}")
    for kind, target in (("icon", ICON_TARGET), ("motion", MOTION_TARGET), ("sfx", SFX_TARGET), ("font", FONT_TARGET), ("palette", PALETTE_TARGET)):
        if counts.get(kind, 0) < 200:
            print(f"[manifest] WARNING: {kind} has {counts.get(kind, 0)} (<200)")


if __name__ == "__main__":
    rebuild_manifest(build_icons(), build_motion(), build_sfx(), build_fonts(), build_palettes())
    print("DONE")
