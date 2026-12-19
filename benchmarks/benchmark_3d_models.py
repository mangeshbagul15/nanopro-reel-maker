#!/usr/bin/env python3
"""Benchmark NanoPro's eight advanced 3D visual renderers.

Run from the repository root:
    PYTHONPATH=. python3 benchmarks/benchmark_3d_models.py --frames 60
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
import tracemalloc
from pathlib import Path

from core.new_models import (
    render_3d_pipeline_flow, render_3d_database_explorer,
    render_isometric_3d_architecture, render_holographic_terminal,
    render_3d_security_command_center, render_orbiting_3d_system,
    render_3d_git_universe, render_split_screen_3d_compare,
)

MODELS = {
    "3d_pipeline_flow": render_3d_pipeline_flow,
    "3d_database_explorer": render_3d_database_explorer,
    "isometric_3d_architecture": render_isometric_3d_architecture,
    "holographic_terminal": render_holographic_terminal,
    "3d_security_command_center": render_3d_security_command_center,
    "orbiting_3d_system": render_orbiting_3d_system,
    "3d_git_universe": render_3d_git_universe,
    "split_screen_3d_compare": render_split_screen_3d_compare,
}


def scene_for(model: str) -> dict:
    return {
        "title": model.replace("_", " ").title(),
        "stages": ["INGEST", "PROCESS", "SERVE"],
        "tables": [{"name": "USERS", "fields": ["id", "email"]}],
        "layers": ["CLIENT", "API", "DATA"],
        "lines": ["> deploy --prod", "STATUS: ONLINE"],
        "alerts": ["THREAT", "IAM", "PII", "AUDIT"],
        "nodes": ["API", "AI", "DB", "EDGE"],
        "branches": [{"label": "main"}, {"label": "feature"}, {"label": "release"}],
        "left_title": "LEGACY", "right_title": "MODERN",
        "camera_angle": 18, "lighting_intensity": 1.15, "lighting_angle": 35,
    }


def benchmark(fn, scene, frames: int, size: tuple[int, int]) -> dict:
    # Warm up font caches and import-time paths before timing measured frames.
    fn(scene, 0, 30.0, size)
    tracemalloc.start()
    samples = []
    rss_before = _rss_bytes()
    for frame in range(frames):
        start = time.perf_counter()
        image = fn(scene, frame, 30.0, size)
        image.load()
        samples.append((time.perf_counter() - start) * 1000)
    _, peak_python = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss_after = _rss_bytes()
    return {
        "frames": frames,
        "size": list(size),
        "avg_ms": round(statistics.mean(samples), 3),
        "p50_ms": round(statistics.median(samples), 3),
        "p95_ms": round(sorted(samples)[max(0, int(frames * .95) - 1)], 3),
        "fps": round(1000.0 / max(.001, statistics.mean(samples)), 2),
        "peak_python_mb": round(peak_python / (1024 * 1024), 3),
        "rss_delta_mb": round((rss_after - rss_before) / (1024 * 1024), 3),
    }


def _rss_bytes() -> int:
    try:
        import resource
        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    except (ImportError, AttributeError):
        return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--width", type=int, default=360)
    parser.add_argument("--height", type=int, default=640)
    parser.add_argument("--output", type=Path, default=Path("benchmarks/3d_models_benchmark.json"))
    args = parser.parse_args()
    result = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "models": {}}
    for name, fn in MODELS.items():
        result["models"][name] = benchmark(fn, scene_for(name), max(1, args.frames), (args.width, args.height))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
