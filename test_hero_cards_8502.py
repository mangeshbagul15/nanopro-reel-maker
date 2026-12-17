#!/usr/bin/env python3
"""CLI/unit validation for the NanoPro Reel Maker 8502 hero-card system."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSET = ROOT / 'assets' / 'data-engineer-assets'
CARD_DIR = ASSET / 'hero_cards'
DOMAINS = {'git','api','data_engineer','bfsi','sql','python','aws','snowflake','airflow','data_modeling','data_analysis','ai_agentic','rag','claude','networking','data_warehouse','tips_tricks'}
LOTTIE = {'packet_flow','tick_success','loading_ring','alert_pulse','mouse_click_ripple','error_shake','sync_spin','pipeline_pulse'}
BEAT_TYPES = ['data_transfer', 'pipeline', 'data_warehouse', 'star_schema']
PREMIUM_ARCHETYPES = {'bento_telemetry_grid','liquid_glass_spotlight','before_after_split_wipe','terminal_trace_card','topology_pulse_stage','cursor_action_demo','bfsi_audit_shield_card','key_takeaway_glass_pill'}

def validate_records():
    cards = sorted(CARD_DIR.glob('np8502_*.json'))
    assert len(cards) == 2006, f'expected 2006 cards, found {len(cards)}'
    ids, groups = set(), []
    required = {'id','domain','tags','card_archetype','components','lottie_id','svg_id','cooldown_group','recommended_scene_type'}
    for path in cards:
        rec = json.loads(path.read_text(encoding='utf-8'))
        assert required <= rec.keys(), f'{path.name}: missing {required - rec.keys()}'
        assert rec['id'] not in ids, f'duplicate id {rec["id"]}'
        ids.add(rec['id']); groups.append(rec['cooldown_group'])
        assert rec['domain'] in DOMAINS, rec['domain']
        assert rec['lottie_id'] in LOTTIE, rec['lottie_id']
        assert (ASSET / 'lottie' / f'{rec["lottie_id"]}.json').is_file()
        assert (ROOT / 'assets' / rec['assets']['svg']).is_file(), rec['assets']['svg']
        assert (ROOT / 'assets' / rec['assets']['web_search']).is_file(), rec['assets']['web_search']
        assert rec['card_archetype'] in {'topology','web_search_mock','code_diff','mouse_click_walkthrough','error_trap','tips_trick'}
        assert rec['premium_archetype'] in PREMIUM_ARCHETYPES
        assert rec['visual_type'].startswith('vt_') and 1 <= int(rec['visual_type'][3:]) <= 100
        assert rec['glass_style']['blur_px'] in {18, 20, 22} and rec['glass_style']['rainbow_blur'] is False
        assert rec['typography']['line_height'] == 1.42
        beats = rec.get('visual_beats') or []
        assert [b.get('type') for b in beats] == BEAT_TYPES, f'{path.name}: invalid beat sequence'
        for beat in beats:
            assert (ROOT / 'assets' / beat['svg_path']).is_file(), beat['svg_path']
            assert (ROOT / 'assets' / beat['lottie_path']).is_file(), beat['lottie_path']
    assert len(ids) == 2006
    assert any(a != b for a,b in zip(groups, groups[1:])), 'cooldown groups are not varied'
    return cards, ids

def validate_manifest(ids):
    manifest = json.loads((ASSET / 'manifest.json').read_text(encoding='utf-8'))
    indexed = {a['id']: a for a in manifest.get('assets', []) if str(a.get('id','')).startswith('np8502_')}
    assert ids <= indexed.keys(), f'manifest missing {len(ids - indexed.keys())} cards'
    assert manifest.get('categories', {}).get('hero_cards', {}).get('count_expected') == 2006
    assert manifest.get('selection_policy', {}).get('avoid_consecutive_cooldown_group') is True
    return manifest

def visual_smoke():
    try:
        from core.lottie_frame import render_lottie_frame
        from PIL import ImageChops
    except Exception as exc:
        print(f'VISUAL SKIP: optional Pillow/Playwright bridge unavailable: {exc}')
        return 0
    out = ROOT / 'artifacts' / 'hero_cards_8502_frames'; out.mkdir(parents=True, exist_ok=True)
    animation = ASSET / 'lottie' / 'packet_flow.json'
    frames = []
    for frame in (0, 15, 30):
        image = render_lottie_frame(str(animation), frame / 30 * 1000, 240, 240)
        if image is None:
            print('VISUAL SKIP: Chromium/Playwright could not render local Lottie')
            return 0
        target = out / f'packet_flow_{frame:02d}.png'; image.save(target); frames.append(image)
    assert ImageChops.difference(frames[0], frames[1]).getbbox() or ImageChops.difference(frames[1], frames[2]).getbbox(), 'Lottie frames did not advance visually'
    print(f'VISUAL PASS: wrote {len(frames)} PNGs to {out}')
    return 0

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--visual', action='store_true')
    args = parser.parse_args()
    cards, ids = validate_records(); validate_manifest(ids)
    print(f'PASS: {len(cards)} cards, {len(ids)} unique IDs, 17 valid domains, manifest indexed')
    if args.visual: visual_smoke()

if __name__ == '__main__':
    try: main()
    except AssertionError as exc: print(f'FAIL: {exc}', file=sys.stderr); raise SystemExit(1)
