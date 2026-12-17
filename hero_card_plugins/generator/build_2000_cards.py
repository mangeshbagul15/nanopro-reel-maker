#!/usr/bin/env python3
"""Build the repository-driven NanoPro 8502 hero-card manifest.

17 domains x 118 deterministic blueprints = 2,006 cards.  No external asset
URLs are emitted; every reference resolves below this repository's assets tree.
"""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSET_ROOT = ROOT / "assets" / "data-engineer-assets"
OUT = ASSET_ROOT / "hero_cards"
MANIFEST = ASSET_ROOT / "manifest.json"
COMPONENT_ROOT = ROOT / "hero_card_plugins" / "components"
Lottie_NAMES = ["packet_flow", "tick_success", "loading_ring", "alert_pulse", "mouse_click_ripple", "error_shake", "sync_spin", "pipeline_pulse"]
VISUAL_BEATS = [
    {"beat": 1, "type": "data_transfer", "label": "Data Transfer", "lottie_id": "packet_flow", "svg_id": "data_transfer_track"},
    {"beat": 2, "type": "pipeline", "label": "Pipeline Processing", "lottie_id": "pipeline_pulse", "svg_id": "pipeline_steps"},
    {"beat": 3, "type": "data_warehouse", "label": "Data Warehouse", "lottie_id": "loading_ring", "svg_id": "warehouse_vault"},
    {"beat": 4, "type": "star_schema", "label": "Star Schema", "lottie_id": "sync_spin", "svg_id": "star_schema"},
]
ARCHETYPES = ["topology", "web_search_mock", "code_diff", "mouse_click_walkthrough", "error_trap", "tips_trick"]
PREMIUM_ARCHETYPES = ["bento_telemetry_grid", "liquid_glass_spotlight", "before_after_split_wipe", "terminal_trace_card", "topology_pulse_stage", "cursor_action_demo", "bfsi_audit_shield_card", "key_takeaway_glass_pill"]
VISUAL_TYPES = [f"vt_{i:03d}" for i in range(1, 101)]
ACCENTS = ["#38BDF8", "#34D399", "#FBBF24", "#FB7185", "#A78BFA"]
DOMAINS = {
 "git": ["merge vs rebase", "revert vs reset", "PR CI-CD", "secret leak fix"],
 "api": ["REST GraphQL gRPC", "pagination", "429 rate limit", "idempotency", "502 504"],
 "data_engineer": ["batch vs stream", "ETL ELT", "Medallion", "SCD 1 2 3", "CDC", "backfill", "data quality"],
 "bfsi": ["Finacle CBS", "SOD BOD EOD", "PII masking", "audit trail", "reconciliation", "RBI checks"],
 "sql": ["window functions", "CTE", "EXISTS vs IN", "MERGE", "index", "explain plan", "dedup"],
 "python": ["generators", "chunksize", "asyncio multiprocessing", "decorators", "type hints"],
 "aws": ["S3 compaction", "Glue", "Athena", "IAM", "KMS", "DMS CDC", "Lambda"],
 "snowflake": ["Virtual WH", "pruning", "Time Travel", "zero-copy clone", "Dynamic Tables"],
 "airflow": ["DAGs", "retries SLA", "backfill", "XCom vs S3", "dynamic mapping", "deferrable"],
 "data_modeling": ["Star vs Snowflake", "grain", "fact types", "SCD", "late-arriving dims"],
 "data_analysis": ["EDA", "outliers", "skew", "cohort funnel", "A/B test", "p-value", "KPI"],
 "ai_agentic": ["tool calling", "planning loop", "guardrails", "HITL", "multi-agent"],
 "rag": ["chunking", "embeddings", "hybrid search", "rerank", "grounding"],
 "claude": ["Claude Code", "MCP", "skills rules", "structured output", "rubrics"],
 "networking": ["VPC subnets", "NAT vs VPCE", "DNS", "TCP TLS", "LB", "timeouts"],
 "data_warehouse": ["OLTP vs OLAP", "Kimball Inmon", "columnar", "partitioning", "cost"],
 "tips_tricks": ["shortcuts", "cost hacks", "interview traps", "Do vs Don't"],
}

def slug(v: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", v.lower()).strip("_")

def pick(values, key, salt=0):
    h = hashlib.sha256(f"{key}|{salt}".encode()).hexdigest()
    return values[int(h[:8], 16) % len(values)]

def build_cards():
    cards = []
    svg_names = ["topology_connector", "mouse_click_cursor", "error_hint_badge", "tips_trick_callout"]
    for domain, topics in DOMAINS.items():
        for n in range(118):
            topic = topics[n % len(topics)]
            archetype = ARCHETYPES[n % len(ARCHETYPES)]
            card_id = f"np8502_{domain}_{n+1:03d}_{slug(topic)}"
            cooldown = f"{domain}:{archetype}:{n % 17:02d}"
            key = f"{card_id}|{topic}"
            premium = PREMIUM_ARCHETYPES[n % len(PREMIUM_ARCHETYPES)]
            visual_type = VISUAL_TYPES[(n + list(DOMAINS).index(domain) * 7) % len(VISUAL_TYPES)]
            cards.append({
                "id": card_id, "domain": domain, "tags": sorted({domain, *[slug(x) for x in topic.split()], archetype}),
                "topic": topic, "card_archetype": archetype,
                "premium_archetype": premium, "visual_type": visual_type,
                "components": ["topology_connector", "mouse_click_cursor", "error_hint_badge", "tips_trick_callout", "web_search_mock"],
                "lottie_id": pick(Lottie_NAMES, key, 1),
                "svg_id": pick(["topology_connector", "mouse_click_cursor", "error_hint_badge", "tips_trick_callout"], key, 2),
                "cooldown_group": cooldown,
                "recommended_scene_type": ["hook", "explain", "comparison", "error", "takeaway"][n % 5],
                "palette": {"background": "#070B14", "surface": "#0B1220", "accent": pick(ACCENTS, key, 3), "text": "#FFFFFF"},
                "safe_zone": {"top": 140, "bottom": 220, "left": 64, "right": 64, "aspect": "9:16"},
                "typography": {"primary": "NotoSansDevanagari", "secondary": "Inter", "code": "JetBrainsMono", "line_height": 1.42},
                "glass_style": {"background": "#070B14", "surface": "#0B1220", "blur_px": 20, "rim": "rgba(255,255,255,0.12)", "rainbow_blur": False},
                "animation": {"fps": 30, "loop": True, "seek": "window.seekToFrame(frameIdx, fps)"},
                "visual_beats": [
                    {**beat, "timing": {"start_ms": (beat["beat"] - 1) * 1800, "duration_ms": 1800}, "svg_path": f"data-engineer-assets/components/{beat['svg_id']}.svg", "lottie_path": f"data-engineer-assets/lottie/{beat['lottie_id']}.json"}
                    for beat in VISUAL_BEATS
                ],
                "interaction": {"type": "mouse_click", "cue": "click to reveal next beat"},
                "error_state": {"type": "error_trap", "copy": f"Watch the failure boundary in {topic}."},
                "tip": {"type": "tips_trick", "copy": f"Do: make {topic} observable. Don't: hide the failure."},
                "assets": {
                    "lottie": f"data-engineer-assets/lottie/{pick(Lottie_NAMES, key, 1)}.json",
                    "svg": f"data-engineer-assets/components/{pick(svg_names, key, 2)}.svg",
                    "web_search": "data-engineer-assets/components/web_search_mock.html",
                },
                "source": "NanoPro repository only",
            })
    return cards

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cards = build_cards()
    for old in OUT.glob("np8502_*.json"):
        old.unlink()
    for card in cards:
        (OUT / f"{card['id']}.json").write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"assets": [], "categories": {}, "supplemental": {}}
    manifest["assets"] = [a for a in manifest.get("assets", []) if not str(a.get("id", "")).startswith("np8502_")]
    manifest["assets"].extend({"id": c["id"], "name": c["topic"], "path": f"data-engineer-assets/hero_cards/{c['id']}.json", "type": "hero_card", "tags": c["tags"], "domain": [c["domain"]], "card_archetype": c["card_archetype"], "premium_archetype": c["premium_archetype"], "visual_type": c["visual_type"], "lottie_id": c["lottie_id"], "svg_id": c["svg_id"], "cooldown_group": c["cooldown_group"], "scene_type": [c["recommended_scene_type"]], "supports_seek_frame": True, "source_repository": "mangeshbagul15/nanopro-reel-maker", "canonical": True} for c in cards)
    manifest.setdefault("categories", {})["hero_cards"] = {"count_expected": len(cards), "default_role": "direct_use_animated_hero_card", "card_archetypes": ARCHETYPES, "premium_archetypes": PREMIUM_ARCHETYPES, "visual_types": VISUAL_TYPES}
    manifest.setdefault("selection_policy", {}).update({"avoid_consecutive_cooldown_group": True, "avoid_recent_visual_type_window": 5, "avoid_recent_cooldown_window": 5})
    manifest["total_indexed"] = len(manifest["assets"])
    manifest.setdefault("supplemental", {})["hero_cards"] = {"count": len(cards), "directory": "data-engineer-assets/hero_cards", "generator": "hero_card_plugins/generator/build_2000_cards.py", "cooldown_policy": "avoid_consecutive_cooldown_group", "visual_type_policy": "track_last_5_visual_type_and_cooldown_group"}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(cards):,} cards in {OUT.relative_to(ROOT)} and indexed manifest.json")

if __name__ == "__main__":
    main()
