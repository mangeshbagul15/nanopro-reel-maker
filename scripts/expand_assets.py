"""Expand the NanoPro asset library and rebuild assets/manifest.json.

Adds, in one reproducible pass:
  * ~160+ Iconify icons (every alias in core.svg_engine.ICON_ALIASES)
  * 24 animated 3D-motion SVG overlays
  * 24 procedurally synthesised SFX (wave module, no external deps)
  * 8 web/display fonts (Google Fonts, OFL) on top of the bundled DejaVu set
  * 12 theme palettes
Every asset carries topic tags so the blueprint matcher can pick assets per topic.

Run:  python3 scripts/expand_assets.py
"""
from __future__ import annotations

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


def pretty(key: str) -> str:
    return re.sub(r"\s+", " ", key.replace("_", " ").replace("-", " ")).strip().title()


# ---------------------------------------------------------------------------
# 1. ICONS
# ---------------------------------------------------------------------------
CATEGORY_HINT: dict[str, list[str]] = {
    "cloud": ["aws", "s3", "lambda", "eks", "rds", "dynamodb", "sqs", "cloudfront", "iam", "gcp", "azure", "cloudflare", "vercel", "cloud"],
    "data": ["spark", "kafka", "airflow", "dbt", "snowflake", "postgres", "mysql", "sqlite", "mongodb", "redis", "cassandra", "elasticsearch", "clickhouse", "duckdb", "bigquery", "databricks", "hadoop", "flink", "trino", "pandas", "numpy", "parquet", "etl", "lakehouse", "looker", "tableau", "powerbi", "airbyte"],
    "devops": ["docker", "kubernetes", "k8s", "helm", "terraform", "ansible", "jenkins", "argocd", "git", "github", "gitlab", "jira", "prometheus", "grafana", "datadog", "sentry", "sonarqube"],
    "testing": ["selenium", "playwright", "cypress", "jest", "postman", "sonarqube"],
    "language": ["python", "java", "javascript", "typescript", "cpp", "csharp", "go", "rust", "php", "ruby", "scala", "r", "swift", "kotlin", "dart", "bash", "sql", "html5", "css3"],
    "web": ["react", "nextjs", "fastapi", "graphql", "stripe", "supabase", "firebase", "nginx", "envoy", "vscode"],
    "ai": ["openai", "anthropic", "gemini", "brain", "ml", "llm", "huggingface", "ollama"],
    "network": ["cisco", "router", "switch", "hub", "ethernet", "firewall", "vpn", "wireshark", "server", "cpu", "hard_drive"],
    "device": ["laptop", "desktop", "monitor", "mobile", "smartphone", "tablet"],
    "security": ["lock", "shield", "firewall", "vpn", "cloudflare"],
}


def _tags_for(key: str, icon_id: str) -> list[str]:
    tags = {key, *[t for t in re.split(r"[_\-\s]+", key) if t]}
    for cat, keys in CATEGORY_HINT.items():
        if any(k in key for k in keys):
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


def build_icons() -> list[dict]:
    entries: list[dict] = []
    ok = miss = 0
    for key, icon_id in sorted(ICON_ALIASES.items()):
        fname = download_icon(icon_id)
        if not fname:
            miss += 1
            continue
        ok += 1
        entries.append({
            "id": f"icons.{key}", "kind": "icon", "name": pretty(key),
            "path": f"assets/icons_cache/{fname}", "tags": _tags_for(key, icon_id),
        })
    # hand-curated extras (avatars + emoji) that are not Iconify aliases
    extras = [
        ("icons.avatar_candidate_m", "Candidate (M)", "assets/icons/v41_candidate_3d.png", ["avatar", "candidate", "3d", "interview"]),
        ("icons.avatar_candidate_f", "Candidate (F)", "assets/icons/v41_candidate_female_3d.png", ["avatar", "candidate", "female", "3d", "interview"]),
        ("icons.avatar_interviewer_m", "Interviewer (M)", "assets/icons/v41_interviewer_3d.png", ["avatar", "interviewer", "3d", "interview"]),
        ("icons.avatar_interviewer_f", "Interviewer (F)", "assets/icons/v41_interviewer_female_3d.png", ["avatar", "interviewer", "female", "3d", "interview"]),
        ("icons.brain_emoji", "Brain Emoji", "assets/icons_cache/fluent-emoji-flat_brain.svg", ["brain", "ai", "ml", "llm", "emoji"]),
        ("icons.rocket_emoji", "Rocket Emoji", "assets/icons_cache/fluent-emoji-flat_rocket.svg", ["rocket", "launch", "growth", "emoji"]),
    ]
    for aid, name, path, tags in extras:
        if (BASE / path).exists():
            entries.append({"id": aid, "kind": "icon", "name": name, "path": path, "tags": tags})
    print(f"[icons] downloaded {ok}, missing {miss}, manifest entries {len(entries)}")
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
        pts = " ".join(f"{cx + r*math.cos(math.radians(a))},{cy + r*math.sin(math.radians(a))}" for a in range(0, 360, 60))
        return pts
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


MOTION_SPECS: list[tuple[str, str, list[str], str]] = [
    ("spark_burst", "Spark Burst", ["spark", "particles", "3d", "accent"], _particles("#38BDF8")),
    ("spark_burst_amber", "Spark Burst Amber", ["spark", "particles", "warning", "amber"], _particles("#FBBF24")),
    ("energy_waves", "Energy Waves", ["waves", "flow", "data", "3d"], _waves("#22D3EE")),
    ("energy_waves_violet", "Energy Waves Violet", ["waves", "flow", "creative", "violet"], _waves("#A855F7")),
    ("data_stream", "Data Stream", ["stream", "matrix", "data", "pipeline"], _stream("#34D399")),
    ("data_stream_blue", "Data Stream Blue", ["stream", "matrix", "data", "cloud"], _stream("#60A5FA")),
    ("pulse_rings", "Pulse Rings", ["rings", "pulse", "focus", "accent"], _rings("#22D3EE")),
    ("orbit_nodes", "Orbit Nodes", ["orbit", "nodes", "network", "3d"], _orbit("#A855F7")),
    ("flow_chevrons", "Flow Chevrons", ["flow", "arrows", "pipeline", "direction"], _chevrons("#38BDF8")),
    ("hex_grid", "Hex Grid", ["hex", "grid", "tech", "backdrop"], _hexgrid("#38BDF8")),
    ("light_beams", "Light Beams", ["beams", "light", "cinematic", "stage"], _beams("#FBBF24")),
    ("bokeh_orbs", "Bokeh Orbs", ["bokeh", "orbs", "ambient", "blur"], _bokeh("#22D3EE")),
    ("radar_sweep", "Radar Sweep", ["radar", "sweep", "scan", "monitor"], _radar("#34D399")),
    ("equalizer_bars", "Equalizer Bars", ["equalizer", "audio", "music", "bars"], _equalizer("#F472B6")),
    ("network_mesh", "Network Mesh", ["mesh", "network", "nodes", "graph"], _mesh("#38BDF8")),
    ("confetti_burst", "Confetti Burst", ["confetti", "celebrate", "success", "party"], _confetti("#34D399")),
    ("starfield_warp", "Starfield Warp", ["stars", "warp", "speed", "space"], _starlines("#E2E8F0")),
    ("pulse_border", "Pulse Border", ["border", "frame", "pulse", "ui"], _pulse_border("#38BDF8")),
    ("binary_rain", "Binary Rain", ["binary", "code", "matrix", "terminal"], _binary_rain("#34D399")),
    ("gradient_mesh_wave", "Gradient Mesh Wave", ["gradient", "wave", "background", "soft"], _gradient_wave("#38BDF8", "#A855F7")),
    ("scanline_sweep", "Scanline Sweep", ["scan", "scanline", "crt", "tech"], _strobescan("#22D3EE")),
    ("circuit_traces", "Circuit Traces", ["circuit", "pcb", "hardware", "traces"], _circuit("#34D399")),
    ("isometric_grid", "Isometric Grid", ["isometric", "grid", "backdrop", "3d"],
     _svg('<defs><pattern id="ig" width="120" height="60" patternUnits="userSpaceOnUse">'
          '<path d="M0 30 L60 0 L120 30 L60 60 Z" fill="none" stroke="#38BDF8" stroke-width="1.2" opacity="0.35"/></pattern></defs>'
          '<rect width="1080" height="1920" fill="url(#ig)"><animateTransform attributeName="transform" type="translate" '
          'values="0 0; 60 30; 0 0" dur="6s" repeatCount="indefinite"/></rect>')),
    ("aurora_flow", "Aurora Flow", ["aurora", "flow", "ambient", "gradient"], _gradient_wave("#22D3EE", "#34D399")),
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
    for slug, label, tags, svg in MOTION_SPECS:
        (MOTION_DIR / f"{slug}.svg").write_text(svg, encoding="utf-8")
        entries.append({"id": f"motion.{slug}", "kind": "motion", "name": label, "path": f"assets/3d_motion/{slug}.svg", "tags": tags})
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


def build_sfx() -> list[dict]:
    entries = []
    for slug, label, tags, fn in SFX_SPECS:
        audio = fn()
        _write_wav(slug, audio)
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


def build_fonts() -> list[dict]:
    entries = [
        {"id": "fonts.dejavu", "kind": "font", "name": "DejaVu Sans (UI)", "path": "assets/fonts/DejaVuSans.ttf", "tags": ["sans", "heading", "caption", "ui"]},
        {"id": "fonts.dejavu_bold", "kind": "font", "name": "DejaVu Sans Bold", "path": "assets/fonts/DejaVuSans-Bold.ttf", "tags": ["sans", "bold", "heading"]},
        {"id": "fonts.dejavu_mono", "kind": "font", "name": "DejaVu Sans Mono", "path": "assets/fonts/DejaVuSansMono.ttf", "tags": ["mono", "code", "terminal"]},
    ]
    got = 0
    for fname, label, path, tags in FONT_SPECS:
        dst = FONTS_DIR / fname
        if not dst.exists() or dst.stat().st_size < 2000:
            for base in FONT_BASES:
                try:
                    r = requests.get(base + path, timeout=25)
                    if r.status_code == 200 and len(r.content) > 2000 and r.content[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"):
                        dst.write_bytes(r.content)
                        break
                except Exception:
                    continue
        if dst.exists() and dst.stat().st_size > 2000:
            got += 1
            entries.append({"id": "fonts." + re.sub(r"[^a-z0-9]+", "_", fname.lower()).strip("_"), "kind": "font", "name": label, "path": f"assets/fonts/{fname}", "tags": tags})
    print(f"[fonts] {got} downloaded + {3} bundled = {len(entries)}")
    return entries


# ---------------------------------------------------------------------------
# 5. THEME PALETTES
# ---------------------------------------------------------------------------
PALETTES = [
    ("neon_synthwave", "Neon Synthwave", ["neon", "synthwave", "retro", "dark"], "#0A0514", "#160A2A", "#241043", "#FF2E97", "#7C3AED", "#22D3EE", "#34D399", "#FBBF24", "#F87171", "#F5E9FF", "#B9A8E0", "#2A1350", "#FF2E97"),
    ("ocean_deep", "Ocean Deep", ["ocean", "blue", "calm", "data"], "#04121E", "#0A2235", "#10314C", "#38BDF8", "#0EA5E9", "#22D3EE", "#2DD4BF", "#FBBF24", "#FB7185", "#E6F4FF", "#8FB3C9", "#123449", "#0EA5E9"),
    ("sunset_gradient", "Sunset Gradient", ["sunset", "warm", "gradient", "creative"], "#1A0B14", "#2A1220", "#3D1A2E", "#FB923C", "#F43F5E", "#FBBF24", "#34D399", "#F59E0B", "#EF4444", "#FFF1E6", "#D9A99A", "#3A1B29", "#FB923C"),
    ("forest_emerald", "Forest Emerald", ["forest", "green", "eco", "calm"], "#06140E", "#0C2419", "#123524", "#34D399", "#10B981", "#22D3EE", "#A3E635", "#FBBF24", "#F87171", "#EAFBF2", "#9BC9B2", "#153A28", "#34D399"),
    ("corporate_navy", "Corporate Navy", ["corporate", "navy", "business", "clean"], "#0A1224", "#111C33", "#1A2947", "#3B82F6", "#6366F1", "#38BDF8", "#22C55E", "#FACC15", "#F87171", "#EAF0FB", "#9DB0CF", "#1D2C4A", "#3B82F6"),
    ("cyberpunk_magenta", "Cyberpunk Magenta", ["cyberpunk", "magenta", "edgy", "tech"], "#0C0410", "#1A0722", "#2A0B36", "#FF2E97", "#A855F7", "#22D3EE", "#34D399", "#FBBF24", "#F87171", "#FFE6F6", "#C9A2DA", "#32103F", "#FF2E97"),
    ("minimal_light", "Minimal Light", ["light", "minimal", "clean", "studio"], "#F7F9FC", "#FFFFFF", "#EEF2F8", "#2563EB", "#7C3AED", "#0891B2", "#16A34A", "#D97706", "#DC2626", "#0F172A", "#64748B", "#E2E8F0", "#2563EB"),
    ("retro_terminal", "Retro Terminal", ["retro", "terminal", "hacker", "green"], "#040A06", "#08140C", "#0D2014", "#22C55E", "#16A34A", "#4ADE80", "#A3E635", "#EAB308", "#EF4444", "#D9FFE6", "#77B88C", "#10301E", "#22C55E"),
    ("royal_violet", "Royal Violet", ["violet", "royal", "premium", "creative"], "#0B0618", "#150A2E", "#20123F", "#A855F7", "#8B5CF6", "#22D3EE", "#34D399", "#FBBF24", "#FB7185", "#F3E9FF", "#B6A2DA", "#26164A", "#A855F7"),
    ("solar_gold", "Solar Gold", ["gold", "solar", "luxury", "warm"], "#160F04", "#241708", "#33210C", "#F59E0B", "#FBBF24", "#22D3EE", "#34D399", "#FDE047", "#EF4444", "#FFF7E6", "#D9BE93", "#3A2711", "#F59E0B"),
    ("mono_slate", "Mono Slate", ["mono", "slate", "neutral", "corporate"], "#0B0F14", "#151B23", "#1F2732", "#94A3B8", "#CBD5E1", "#38BDF8", "#34D399", "#FBBF24", "#F87171", "#E5EAF0", "#8A97A7", "#232C38", "#94A3B8"),
    ("candy_pastel", "Candy Pastel", ["pastel", "candy", "soft", "friendly"], "#FDF6FB", "#FFFFFF", "#F3E8F7", "#EC4899", "#8B5CF6", "#06B6D4", "#22C55E", "#F59E0B", "#EF4444", "#2A1B2E", "#7E6B86", "#EAD9F0", "#EC4899"),
]


def build_palettes() -> list[dict]:
    entries = []
    fields = ["base", "surface", "surface_alt", "primary", "secondary", "accent", "success", "warning", "danger", "text", "text_muted", "grid", "glow"]
    for slug, name, tags, *cols in PALETTES:
        data = {"id": slug, "name": name}
        data.update(dict(zip(fields, cols)))
        (PALETTE_DIR / f"{slug}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        entries.append({"id": f"palette.{slug}", "kind": "palette", "name": name, "path": f"assets/theme_palettes/{slug}.json", "tags": tags})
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
    counts = {}
    for a in manifest["assets"]:
        counts[a["kind"]] = counts.get(a["kind"], 0) + 1
    print(f"[manifest] total {len(manifest['assets'])} -> {counts}")


if __name__ == "__main__":
    rebuild_manifest(build_icons(), build_motion(), build_sfx(), build_fonts(), build_palettes())
    print("DONE")
