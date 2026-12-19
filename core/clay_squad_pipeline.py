"""Universal 3D Clay Squad visual mode for NanoPro Reel Maker 8502.

The module is deliberately topic-agnostic: roles are inferred from the supplied
scene/blueprint vocabulary and all visible copy comes from the input payload.
No topic catalog or demo labels are used.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageFilter

MODEL_ID = "3d_clay_squad_pipeline"
BG_TOP = "#070B14"
BG_BOTTOM = "#0B1220"
BRAND = "@MangeshDataAI"
SAFE = {"top": 120, "right": 72, "bottom": 220, "left": 72}

ROLE_SPECS: Tuple[Tuple[str, str, Tuple[str, ...], Tuple[int, int, int]], ...] = (
    ("ingest_partition", "Ingest / Partition Bot", ("ingest", "partition", "chunk", "slice", "shard", "date", "key", "input", "source"), (56, 189, 248)),
    ("transform_dedup_rank", "Transform / Dedup / Rank Bot", ("transform", "dedup", "duplicate", "filter", "compare", "diff", "rewrite", "rank", "sort", "clean"), (167, 139, 250)),
    ("guardrail_audit", "Guardrail / Audit Bot", ("guardrail", "audit", "validate", "schema", "pii", "sla", "retry", "citation", "quality", "check", "reconcile"), (251, 191, 36)),
    ("route_switch", "Route / Switch Bot", ("route", "switch", "blue", "green", "load", "balance", "fallback", "cache", "hit", "miss", "branch"), (52, 211, 153)),
    ("delivery_vault", "Delivery / Vault Bot", ("deliver", "commit", "warehouse", "sink", "emit", "summary", "publish", "output", "vault", "store"), (244, 114, 182)),
)
LAYOUTS = ("conveyor_left", "conveyor_right", "split_station", "vault_center", "orbit_station")
_ASCII_OR_DEVANAGARI = re.compile(r"^[\x20-\x7E\u0900-\u097F\n\r\t]*$")


def _clean(value: Any, limit: int = 42) -> str:
    text = " ".join(str(value or "").split())
    text = "".join(ch for ch in text if _ASCII_OR_DEVANAGARI.match(ch))
    return text[: max(1, int(limit))].rstrip()


def safe_label(value: Any, limit: int = 42, fallback: str = "Step") -> str:
    """Return bounded ASCII/Devanagari copy suitable for a rendered overlay."""
    return _clean(value, limit) or fallback


def _probe(scene: Mapping[str, Any]) -> str:
    values: List[str] = []
    for key in ("topic", "domain", "title", "subtitle", "narration", "scene_role", "role", "label", "status"):
        values.append(str(scene.get(key) or ""))
    for key in ("steps", "blocks", "nodes", "edges", "metrics"):
        value = scene.get(key)
        if isinstance(value, list):
            values.extend(json.dumps(value, ensure_ascii=False) for _ in [0])
    return " ".join(values).lower()


def _role_for(scene: Mapping[str, Any], index: int) -> str:
    explicit = str(scene.get("scene_role") or scene.get("role") or "").strip().lower()
    for role, _label, _terms, _color in ROLE_SPECS:
        if explicit == role or explicit.replace(" ", "_") == role:
            return role
    text = _probe(scene)
    scored = [(sum(1 for term in terms if re.search(r"\b" + re.escape(term) + r"\b", text)), -pos, role) for pos, (role, _label, terms, _color) in enumerate(ROLE_SPECS)]
    best = max(scored)
    return best[2] if best[0] else ROLE_SPECS[index % len(ROLE_SPECS)][0]


def map_roles(scenes: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Assign roles and diverse layouts; adjacent role/layout/cooldown never repeat."""
    out: List[Dict[str, Any]] = []
    previous_role = previous_layout = ""
    for index, raw in enumerate(scenes):
        scene = dict(raw or {})
        role = _role_for(scene, index)
        if role == previous_role:
            role = next(spec[0] for spec in ROLE_SPECS if spec[0] != previous_role and spec[0] not in {x["scene_role"] for x in out[-2:]})
        layout = str(scene.get("layout") or "").strip().lower()
        if layout not in LAYOUTS or layout == previous_layout:
            layout = next(item for item in LAYOUTS if item != previous_layout and item != str((out[-2] if len(out) > 1 else {}).get("layout") or ""))
        spec = next(item for item in ROLE_SPECS if item[0] == role)
        scene.update({
            "scene_role": role,
            "role_label": spec[1],
            "role_color": spec[3],
            "cooldown_group": f"{role}:{layout}",
            "layout": layout,
            "scene_index": index,
        })
        out.append(scene)
        previous_role, previous_layout = role, layout
    return out


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/inter/Inter-Bold.ttf" if bold else "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, max(10, int(size)))
        except OSError:
            pass
    return ImageFont.load_default()


def _rgb(hex_color: str) -> Tuple[int, int, int]:
    value = hex_color.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _cache_path(root: Path, kind: str, payload: Mapping[str, Any]) -> Path:
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:24]
    path = root / "cache" / kind / f"{digest}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _bot_sprite(root: Path, role: str, color: Tuple[int, int, int]) -> Image.Image:
    path = _cache_path(root, "bots", {"role": role, "color": color, "version": 1})
    if path.exists():
        return Image.open(path).convert("RGBA")
    size = 260
    sprite = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(sprite)
    d.ellipse((35, 48, 225, 238), fill=(*color, 230), outline=(240, 248, 255, 180), width=5)
    d.rounded_rectangle((62, 18, 198, 90), radius=28, fill=(17, 27, 46, 245), outline=(*color, 230), width=5)
    d.ellipse((94, 43, 113, 62), fill=(240, 248, 255, 240)); d.ellipse((147, 43, 166, 62), fill=(240, 248, 255, 240))
    d.arc((100, 66, 160, 96), 10, 170, fill=(*color, 240), width=5)
    d.rounded_rectangle((82, 133, 178, 198), radius=18, fill=(7, 11, 20, 180), outline=(255, 255, 255, 120), width=3)
    sprite.save(path, "PNG")
    return sprite


def render_scene(scene: Mapping[str, Any], frame: int = 0, fps: float = 30, size: Tuple[int, int] = (1080, 1920), cache_root: str | os.PathLike[str] = "renders") -> Image.Image:
    """Render one deterministic 9:16 clay scene with typography as a Pillow overlay."""
    width, height = int(size[0]), int(size[1])
    role = _role_for(scene, int(scene.get("scene_index") or 0))
    spec = next(item for item in ROLE_SPECS if item[0] == role)
    layout = str(scene.get("layout") or LAYOUTS[int(scene.get("scene_index") or 0) % len(LAYOUTS)])
    root = Path(cache_root)
    bg = Image.new("RGB", (width, height), _rgb(BG_TOP))
    d = ImageDraw.Draw(bg, "RGBA")
    top, bottom = _rgb(BG_TOP), _rgb(BG_BOTTOM)
    for y in range(height):
        ratio = y / max(1, height - 1)
        col = tuple(int(top[i] + (bottom[i] - top[i]) * ratio) for i in range(3))
        d.line((0, y, width, y), fill=(*col, 255))
    grid = max(72, width // 8)
    for x in range(SAFE["left"], width - SAFE["right"], grid):
        d.line((x, SAFE["top"], x, height - SAFE["bottom"]), fill=(100, 130, 180, 18), width=1)
    for y in range(SAFE["top"], height - SAFE["bottom"], grid):
        d.line((SAFE["left"], y, width - SAFE["right"], y), fill=(100, 130, 180, 18), width=1)
    accent = spec[3]
    cx = width // 2 + (int(width * .19) if layout == "conveyor_right" else -int(width * .19) if layout == "conveyor_left" else 0)
    cy = int(height * (.47 + .02 * ((int(frame) % 30) / 30.0)))
    # Soft stage shadow and conveyor.
    d.ellipse((cx - 260, cy + 190, cx + 260, cy + 280), fill=(0, 0, 0, 100))
    d.rounded_rectangle((SAFE["left"], cy + 150, width - SAFE["right"], cy + 230), radius=30, fill=(15, 25, 43, 220), outline=(*accent, 130), width=3)
    for px in range(SAFE["left"] + 40, width - SAFE["right"] - 20, 90):
        d.ellipse((px, cy + 178, px + 26, cy + 204), fill=(*accent, 115))
    bot = _bot_sprite(root, role, accent)
    bg.paste(bot.resize((int(width * .32), int(width * .32))), (cx - int(width * .16), cy - int(width * .16)), bot.resize((int(width * .32), int(width * .32))))
    font_title = _font(max(28, width // 22), True)
    font_body = _font(max(22, width // 34), False)
    title = safe_label(scene.get("title") or scene.get("topic") or spec[1], 54)
    caption = safe_label(scene.get("caption") or scene.get("narration") or scene.get("subtitle") or "", 120)
    d.text((SAFE["left"], SAFE["top"]), BRAND, font=_font(max(20, width // 34), True), fill=(235, 241, 255, 235))
    d.text((SAFE["left"], SAFE["top"] + 70), title, font=font_title, fill=(248, 250, 252, 255))
    badge = safe_label(scene.get("role_label") or spec[1], 38)
    badge_w = min(width - SAFE["left"] - SAFE["right"], int(d.textlength(badge, font=font_body)) + 50)
    d.rounded_rectangle((SAFE["left"], int(height * .73), SAFE["left"] + badge_w, int(height * .73) + 64), radius=26, fill=(*accent, 50), outline=(*accent, 210), width=2)
    d.text((SAFE["left"] + 24, int(height * .73) + 32), badge, anchor="lm", font=font_body, fill=(245, 249, 255, 255))
    if caption:
        # Clamp to a safe bottom caption region and wrap without clipping.
        words, lines, current = caption.split(), [], ""
        max_chars = max(18, int(width / 27))
        for word in words:
            if len(current) + len(word) + 1 > max_chars and current:
                lines.append(current); current = word
            else:
                current = f"{current} {word}".strip()
        if current: lines.append(current)
        lines = lines[:3]
        base_y = height - SAFE["bottom"] + 12
        for idx, line in enumerate(lines):
            d.text((SAFE["left"], base_y + idx * 42), safe_label(line, max_chars), font=font_body, fill=(216, 226, 242, 240))
    d.text((width - SAFE["right"], SAFE["top"]), f"{int(scene.get('scene_index') or 1):02d}", anchor="ra", font=_font(max(22, width // 30), True), fill=(*accent, 240))
    return bg


def build_status(job_dir: Path, **fields: Any) -> Dict[str, Any]:
    status_path = job_dir / "status.json"
    current: Dict[str, Any] = {}
    if status_path.exists():
        try: current = json.loads(status_path.read_text(encoding="utf-8"))
        except (OSError, ValueError): current = {}
    current.update(fields, heartbeat=time.time())
    job_dir.mkdir(parents=True, exist_ok=True)
    tmp = status_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(current, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    tmp.replace(status_path)
    return current


def render_resumable_job(job_id: str, scenes: Sequence[Mapping[str, Any]], render_root: str | os.PathLike[str] = "renders", size: Tuple[int, int] = (1080, 1920), fps: float = 30) -> Path:
    """Render scenes with heartbeat and per-scene checkpoints; completed scenes resume."""
    job_dir = Path(render_root) / str(job_id)
    cache_root = job_dir
    build_status(job_dir, state="running", total=len(scenes), live_preview=False)
    for index, scene in enumerate(map_roles(scenes), 1):
        scene_dir = job_dir / f"scene_{index:02d}"
        done = scene_dir / "done.flag"
        if done.exists():
            build_status(job_dir, state="running", current=index, resumed=True)
            continue
        scene_dir.mkdir(parents=True, exist_ok=True)
        frame = render_scene({**scene, "scene_index": index}, 0, fps, size, cache_root)
        frame.save(scene_dir / "frame_0000.png", "PNG")
        done.write_text("done\n", encoding="utf-8")
        build_status(job_dir, state="running", current=index, resumed=False)
    build_status(job_dir, state="complete", current=len(scenes), output=str(job_dir))
    return job_dir


def audio_normalization_filter(mean_db: float | None = None) -> Tuple[str, str]:
    """Return an ffmpeg filter and diagnostic for clear mobile/reel voice audio."""
    diagnostic = "low_input_flag" if mean_db is not None and mean_db <= -20.0 else "input_ok"
    # loudnorm targets mobile-friendly integrated loudness; dynaudnorm catches quiet speech.
    return "dynaudnorm=f=150:g=15, loudnorm=I=-14:TP=-1.5:LRA=11", diagnostic


def mux_audio_command(video: str, audio: str, output: str, mean_db: float | None = None) -> List[str]:
    filt, _diagnostic = audio_normalization_filter(mean_db)
    return ["ffmpeg", "-y", "-i", video, "-i", audio, "-filter:a", filt, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-shortest", output]
