#!/usr/bin/env python3
"""Generate NanoPro 8502's 20,000 direct-use animated hero cards."""
from __future__ import annotations
import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSET_ROOT = ROOT / "assets" / "data-engineer-assets"
OUT = ASSET_ROOT / "hero_cards"
MANIFEST = ASSET_ROOT / "manifest.json"
LOTTIES = ["packet_flow", "tick_success", "loading_ring", "alert_pulse", "mouse_click_ripple", "error_shake", "sync_spin", "pipeline_pulse"]
BEATS = [
    ("data_transfer", "Data Transfer", "packet_flow", "data_transfer_track"),
    ("pipeline", "Pipeline Processing", "pipeline_pulse", "pipeline_steps"),
    ("data_warehouse", "Data Warehouse", "loading_ring", "warehouse_vault"),
    ("star_schema", "Star Schema", "sync_spin", "star_schema"),
]
ARCHETYPES = [
    "chat_interview_hook", "rejection_status_stamp", "save_cta_card", "isometric_architecture", "traffic_packet_flow", "state_gate_badges", "radial_hub_spoke", "zoom_to_node_pop", "tilted_browser_highlight", "word_sync_captions", "stage_scrubber_queue", "globe_orbit_arcs", "terrain_mesh_wave", "cube_stack_depth", "liquid_blob_morph", "line_draw_marker", "torus_wire_helix", "command_palette_phone_scroll", "split_screen_wipe", "modal_toast_log_view",
]
PREMIUM = ["bento_telemetry_grid", "liquid_glass_spotlight", "before_after_split_wipe", "terminal_trace_card", "topology_pulse_stage", "cursor_action_demo", "bfsi_audit_shield_card", "key_takeaway_glass_pill", "chat_interview_stack", "rejection_stamp_hook", "radial_node_zoom", "tilted_browser_repo", "stage_scrubber_deck", "globe_orbit_depth", "terrain_mesh_particles", "cube_stack_camera", "liquid_blob_morph", "torus_helix_wire", "command_palette_mobile", "multi_card_modular_grid"]
ACCENTS = ["#38BDF8", "#34D399", "#FBBF24", "#FB7185", "#A78BFA", "#22D3EE", "#F472B6", "#F97316"]
SCENES = ["hook", "explain", "comparison", "error", "takeaway", "cta", "interview", "architecture", "demo", "timeline"]
DOMAINS = {
    "git": ["merge vs rebase", "revert vs reset", "PR CI-CD", "secret leak fix", "branch strategy", "rollback safely"],
    "api": ["REST GraphQL gRPC", "pagination", "429 rate limit", "idempotency", "502 504", "webhooks", "contract testing"],
    "data_engineer": ["batch vs stream", "ETL ELT", "Medallion", "SCD 1 2 3", "CDC", "backfill", "data quality", "late data", "lineage", "DLQ recovery"],
    "bfsi": ["Finacle CBS", "SOD BOD EOD", "PII masking", "audit trail", "reconciliation", "RBI checks", "maker checker", "settlement"],
    "sql": ["window functions", "CTE", "EXISTS vs IN", "MERGE", "index", "explain plan", "dedup", "joins", "partition pruning"],
    "python": ["generators", "chunksize", "asyncio multiprocessing", "decorators", "type hints", "testing", "profiling"],
    "aws": ["S3 compaction", "Glue", "Athena", "IAM", "KMS", "DMS CDC", "Lambda", "VPC endpoints"],
    "snowflake": ["Virtual WH", "pruning", "Time Travel", "zero-copy clone", "Dynamic Tables", "streams", "tasks", "cost tuning"],
    "airflow": ["DAGs", "retries SLA", "backfill", "XCom vs S3", "dynamic mapping", "deferrable", "sensors", "lineage"],
    "data_modeling": ["Star vs Snowflake", "grain", "fact types", "SCD", "late-arriving dims", "bridge tables", "semantic layer"],
    "data_analysis": ["EDA", "outliers", "skew", "cohort funnel", "A/B test", "p-value", "KPI", "forecasting"],
    "ai_agentic": ["tool calling", "planning loop", "guardrails", "HITL", "multi-agent", "memory", "evaluation", "routing"],
    "rag": ["chunking", "embeddings", "hybrid search", "rerank", "grounding", "metadata filters", "vector index", "citation"],
    "claude": ["Claude Code", "MCP", "skills rules", "structured output", "rubrics", "hooks", "agent loop"],
    "networking": ["VPC subnets", "NAT vs VPCE", "DNS", "TCP TLS", "load balancer", "timeouts", "firewall", "zero trust"],
    "data_warehouse": ["OLTP vs OLAP", "Kimball Inmon", "columnar", "partitioning", "cost", "materialized views", "data marts"],
    "tips_tricks": ["shortcuts", "cost hacks", "interview traps", "Do vs Don't", "debug checklist", "production tip", "quick win"],
    "system_design": ["scalability", "availability", "caching", "queues", "sharding", "consistency", "rate limiting", "failure isolation"],
    "devops": ["CI/CD", "containers", "Kubernetes", "GitOps", "infrastructure as code", "release strategy", "health checks", "SLO"],
    "cybersecurity": ["secrets", "least privilege", "encryption", "threat model", "audit", "supply chain", "incident response", "secure defaults"],
}

def slug(v): return re.sub(r"[^a-z0-9]+", "_", v.lower()).strip("_")
def pick(values, key, salt=0): return values[int(hashlib.sha256(f"{key}|{salt}".encode()).hexdigest()[:8], 16) % len(values)]

def make_card(domain, topics, n, di):
    topic = topics[n % len(topics)]
    archetype = ARCHETYPES[n % len(ARCHETYPES)]
    cid = f"np8502_{domain}_{n+1:04d}_{slug(topic)}"
    key = f"{cid}|{topic}|{di}"
    components = ["topology_connector", "mouse_click_cursor", "error_hint_badge", "tips_trick_callout", "web_search_mock"]
    svg_components = components[:4]
    beats = [{"beat": i, "type": typ, "label": label, "lottie_id": lid, "svg_id": sid, "timing": {"start_ms": (i-1)*1800, "duration_ms": 1800}, "svg_path": f"data-engineer-assets/components/{sid}.svg", "lottie_path": f"data-engineer-assets/lottie/{lid}.json"} for i,(typ,label,lid,sid) in enumerate(BEATS, 1)]
    return {
        "id": cid, "schema_version": "2.5-direct-hero-card", "domain": domain, "tags": sorted({domain, *map(slug, topic.split()), slug(archetype), "dark_glassmorphic", "modular_grid"}), "topic": topic,
        "card_archetype": archetype, "premium_archetype": PREMIUM[(n+di*3)%len(PREMIUM)], "visual_type": f"vt_{(n+di*17)%400+1:03d}", "components": components,
        "lottie_id": pick(LOTTIES, key, 1), "svg_id": pick(svg_components, key, 2), "cooldown_group": f"{domain}:{archetype}:{n%37:02d}", "recommended_scene_type": SCENES[n%len(SCENES)],
        "palette": {"background":"#070B14", "surface":"#0B1220", "accent":pick(ACCENTS,key,3), "text":"#FFFFFF"}, "safe_zone":{"top":140,"bottom":220,"left":64,"right":64,"aspect":"9:16"},
        "typography":{"primary":"NotoSansDevanagari","secondary":"Inter","code":"JetBrainsMono","line_height":1.42}, "glass_style":{"background":"#070B14","surface":"#0B1220","blur_px":20,"rim":"rgba(255,255,255,0.12)","rainbow_blur":False,"grid":"modular_3x3"},
        "animation":{"fps":30,"loop":True,"seek":"window.seekToFrame(frameIdx, fps)","camera":"smooth_zoom_pan","duration_ms":7200}, "visual_beats":beats,
        "motion_grammar":{"camera":["zoom_in","pan_focus","node_pop","depth_parallax"][n%4],"interaction":["typing_cursor","click_ripple","toggle_flip","status_morph","toast_slide","modal_zoom","scroll_focus","tab_switch","comparison_wipe","tooltip_pop"][n%10],"layout":"multi_card_modular_grid","caption_mode":"word_by_word_bottom_progress","scrubber":{"enabled":True,"format":"{current:02d}/{total:02d}","up_next":True}},
        "interaction":{"type":"mouse_click","cue":"click to reveal next beat","cursor_ripple":True}, "state_badges":["LIVE","APPROVED","STANDBY","NEXT RELEASE","LOGGED IN","CART SAFE"],
        "error_state":{"type":"error_trap","copy":f"Watch the failure boundary in {topic}."}, "tip":{"type":"tips_trick","copy":f"Do: make {topic} observable. Don't: hide the failure."},
        "assets":{"lottie":f"data-engineer-assets/lottie/{pick(LOTTIES,key,1)}.json","svg":f"data-engineer-assets/components/{pick(svg_components,key,2)}.svg","web_search":"data-engineer-assets/components/web_search_mock.html"}, "source":"NanoPro repository only"
    }

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cards = [make_card(domain, topics, n, di) for di,(domain,topics) in enumerate(DOMAINS.items()) for n in range(1000)]
    assert len(cards) == 20000
    for old in OUT.glob("np8502_*.json"): old.unlink()
    for c in cards: (OUT/f"{c['id']}.json").write_text(json.dumps(c, ensure_ascii=False, separators=(",",":"))+"\n", encoding="utf-8")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"assets":[],"categories":{},"supplemental":{}}
    manifest["assets"] = [a for a in manifest.get("assets",[]) if not str(a.get("id","")).startswith("np8502_")]
    manifest["assets"].extend({"id":c["id"],"name":c["topic"],"path":f"data-engineer-assets/hero_cards/{c['id']}.json","type":"hero_card","tags":c["tags"],"domain":[c["domain"]],"card_archetype":c["card_archetype"],"premium_archetype":c["premium_archetype"],"visual_type":c["visual_type"],"lottie_id":c["lottie_id"],"svg_id":c["svg_id"],"cooldown_group":c["cooldown_group"],"scene_type":[c["recommended_scene_type"]],"supports_seek_frame":True,"direct_use":True,"source_repository":"mangeshbagul15/nanopro-reel-maker","canonical":True} for c in cards)
    manifest.setdefault("categories",{})["hero_cards"] = {"count_expected":20000,"default_role":"direct_use_animated_hero_card","direct_use":True,"card_archetypes":ARCHETYPES,"premium_archetypes":PREMIUM,"visual_types":[f"vt_{i:03d}" for i in range(1,401)],"domains":list(DOMAINS),"grid_layout":"dark_glassmorphic_modular_grid"}
    manifest.setdefault("selection_policy",{}).update({"avoid_consecutive_cooldown_group":True,"avoid_recent_visual_type_window":5,"avoid_recent_cooldown_window":5,"direct_hero_card_selection":True})
    manifest["total_indexed"] = len(manifest["assets"])
    manifest.setdefault("supplemental",{})["hero_cards"] = {"count":20000,"directory":"data-engineer-assets/hero_cards","generator":"hero_card_plugins/generator/build_20000_cards.py","cooldown_policy":"avoid_consecutive_cooldown_group","visual_type_policy":"track_last_5_visual_type_and_cooldown_group","direct_use":True,"schema":"2.5-direct-hero-card"}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",",":"))+"\n", encoding="utf-8")
    print(json.dumps({"generated":20000,"domains":len(DOMAINS),"archetypes":len(ARCHETYPES),"manifest_total":manifest["total_indexed"]}, indent=2))
if __name__ == "__main__": main()
