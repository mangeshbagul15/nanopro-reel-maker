#!/usr/bin/env python3
"""Materialize the exact 8502 Lottie names from repository-owned valid sources."""
from pathlib import Path
import shutil
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'data-engineer-assets' / 'lottie'
SOURCES = {
    'packet_flow': 'batch_stream_bridge.json',
    'tick_success': 'circuit_trip.json',
    'loading_ring': 'compaction_merge_files.json',
    'alert_pulse': 'counter_burst.json',
    'mouse_click_ripple': 'dedup_collapse.json',
    'error_shake': 'merge_upsert_rows.json',
    'sync_spin': 'metric_up_arrow.json',
    'pipeline_pulse': 'batch_stream_bridge.json',
}
OUT.mkdir(parents=True, exist_ok=True)
for target, source in SOURCES.items():
    src = OUT / source
    if not src.is_file():
        raise SystemExit(f'missing repository Lottie source: {src}')
    shutil.copyfile(src, OUT / f'{target}.json')
print('materialized', len(SOURCES), 'named 8502 Lottie assets from repository sources')
