"""Render independent PNG sequences or an MP4 preview for discovered plugins."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hero_card_plugins.plugin_registry import capability_catalog, list_adapters
from hero_card_plugins.plugin_renderer import close_browser, registry, render_plugin_frame, resolve_renderer_id


def _sample(renderer_id: str) -> Dict[str, Any]:
    """Small generic preview payloads; the self-contained templates contain no sample topic text."""
    if renderer_id == "animated_beam_flow":
        return {
            "title": "Event Flow Preview", "kicker": "FRAME-SYNCED DATA FLOW",
            "subtitle": "Source → transform → target",
            "metric": {"label": "EVENTS PROCESSED", "start": 0, "value": 24500, "unit": ""},
            "nodes": [
                {"id": "source", "title": "Source", "subtitle": "Input stream", "icon_key": "database"},
                {"id": "transform", "title": "Transform", "subtitle": "Validate + enrich", "icon_key": "api"},
                {"id": "target", "title": "Target", "subtitle": "Serving layer", "icon_key": "cloud"},
            ],
            "edges": [{"from": "source", "to": "transform", "label": "events"}, {"from": "transform", "to": "target", "label": "clean records", "packet_color": "#34d399"}],
        }
    if renderer_id == "live_typing_terminal":
        return {
            "title": "Query Preview", "filename": "query.sql", "language": "sql",
            "code": "SELECT customer_id, COUNT(*) AS orders\nFROM order_events\nWHERE status = 'complete'\nGROUP BY customer_id\nORDER BY orders DESC;",
            "active_lines": [3], "output_lines": ["rows scanned: 12840", "result: ready"], "status": "COMPLETE",
        }
    return {
        "title": "Service Reliability", "kicker": "LIVE METRICS", "value": 99.95, "unit": "%", "status": "HEALTHY",
        "gauge_label": "SLA COMPLIANCE", "gauge_subtitle": "Monthly objective", "latency_start_ms": 850,
        "latency_ms": 120, "latency_label": "P95 LATENCY", "latency_unit": "ms", "icon_key": "gauge",
    }


def _load_slots(path: str) -> Dict[str, Any]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    slots = raw.get("slots", raw.get("plugin_slots", raw)) if isinstance(raw, dict) else {}
    if not isinstance(slots, dict):
        raise ValueError("JSON payload must be an object of plugin slots")
    return slots


def _render_sequence(renderer_id: str, slots: Mapping[str, Any], duration_ms: int, fps: int, outdir: Path, theme=None) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    count = max(1, int(round(duration_ms * fps / 1000)))
    theme = theme or (str(slots.get("accent_primary") or "#38bdf8"), str(slots.get("accent_secondary") or "#34d399"))
    for index in range(count):
        time_ms = min(duration_ms, index * 1000.0 / fps)
        image = render_plugin_frame(renderer_id, slots, time_ms, duration_ms, theme=theme)
        image.save(outdir / f"frame_{index:05d}.png", format="PNG", optimize=False)
        if index % max(1, fps) == 0:
            print(f"{renderer_id}: rendered {index + 1}/{count} frames", flush=True)
    return count


def _ffmpeg_path():
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        return ffmpeg
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _encode_mp4(outdir: Path, output: Path, fps: int) -> None:
    ffmpeg = _ffmpeg_path()
    if not ffmpeg:
        raise RuntimeError("MP4 requested but FFmpeg is unavailable; PNG frames are still available")
    pattern = str(outdir / "frame_%05d.png")
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", pattern, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)], check=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--card", "--renderer", dest="renderer_id", help="Registered adapter ID or alias")
    parser.add_argument("--json", dest="json_path", help="JSON file containing plugin slots")
    parser.add_argument("--storyboard", help="JSON storyboard with scenes and scene-local renderer_id/plugin_slots")
    parser.add_argument("--list-adapters", action="store_true", help="List all valid auto-discovered adapters and licenses")
    parser.add_argument("--duration", type=int, default=3000, help="Single-card duration in milliseconds (default: 3000)")
    parser.add_argument("--fps", type=int, default=30, help="Output frame rate (default: 30)")
    parser.add_argument("--output", type=Path, help="Output directory")
    parser.add_argument("--mp4", action="store_true", help="Also encode preview MP4(s)")
    args = parser.parse_args(argv)
    if args.list_adapters:
        print(json.dumps(capability_catalog(), ensure_ascii=False, indent=2))
        return 0
    if args.duration <= 0 or args.fps <= 0 or args.fps > 120:
        parser.error("--duration must be positive and --fps must be between 1 and 120")
    default_root = args.output or (REPO_ROOT / "output" / "hero_card_plugin_previews")
    try:
        if args.storyboard:
            storyboard = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
            scenes = storyboard.get("scenes", []) if isinstance(storyboard, dict) else storyboard
            if not isinstance(scenes, list) or not scenes:
                raise ValueError("storyboard JSON must contain a non-empty scenes array")
            root = default_root.resolve()
            total = 0
            for index, scene in enumerate(scenes, 1):
                if not isinstance(scene, dict):
                    continue
                requested = scene.get("plugin_renderer_id") or scene.get("renderer_id") or scene.get("adapter_id")
                topic = scene.get("topic") or scene.get("title") or ""
                renderer_id = resolve_renderer_id(requested, str(topic))
                if not renderer_id:
                    raise ValueError(f"scene {index}: unknown/missing renderer ID and no topic route matched")
                slots = scene.get("plugin_slots") or scene.get("slots") or scene.get("data") or {}
                if not isinstance(slots, dict):
                    raise ValueError(f"scene {index}: plugin slots must be an object")
                for key in ("word_timestamps", "animation_beats"):
                    if key not in slots and isinstance(scene.get(key), list):
                        slots[key] = scene[key]
                duration_ms = int(scene.get("duration_ms") or float(scene.get("duration_sec") or scene.get("duration") or args.duration / 1000) * 1000)
                scene_dir = root / f"scene_{index:02d}_{renderer_id}"
                frames = _render_sequence(renderer_id, slots, duration_ms, args.fps, scene_dir)
                total += frames
                if args.mp4:
                    _encode_mp4(scene_dir, scene_dir / f"{renderer_id}_preview.mp4", args.fps)
            print(f"Storyboard preview: {root} ({total} frames across {len(scenes)} scenes)")
            return 0
        requested = args.renderer_id or "animated_beam_flow"
        renderer_id = resolve_renderer_id(requested)
        if not renderer_id:
            raise ValueError(f"unknown renderer ID: {requested}")
        slots = _load_slots(args.json_path) if args.json_path else _sample(renderer_id)
        output = default_root.resolve() / renderer_id
        frame_count = _render_sequence(renderer_id, slots, args.duration, args.fps, output)
        if args.mp4:
            mp4 = output / f"{renderer_id}_preview.mp4"
            _encode_mp4(output, mp4, args.fps)
            print(f"MP4: {mp4}")
        print(f"PNG sequence: {output} ({frame_count} frames, 960x820)")
        return 0
    except Exception as exc:
        print(f"plugin preview failed: {exc}", file=sys.stderr)
        return 2
    finally:
        close_browser()


if __name__ == "__main__":
    raise SystemExit(main())
