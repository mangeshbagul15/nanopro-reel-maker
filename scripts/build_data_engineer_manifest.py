"""Build the curated data-engineer asset catalog used by NanoPro v2.5.

The catalog is a semantic view over the existing NanoPro asset repository. It does
not copy SVGs: every entry points at the canonical file already under assets/.
Content hashes remove duplicate SVGs, while filename aliases make the catalog
stable even when the source filename differs from the requested display name.

Run from the repository root:
    python3 scripts/build_data_engineer_manifest.py
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OUT = ASSETS / "data-engineer-assets"

# requested_name: (catalog type, source folders, search aliases, scene types)
REQUESTS: dict[str, tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {}

def add(names: Iterable[str], kind: str, folders: tuple[str, ...], scenes: tuple[str, ...]):
    for name in names:
        tokens = tuple(dict.fromkeys(re.findall(r"[a-z0-9]+", name.lower().replace("_", " "))))
        REQUESTS[name] = (kind, folders, tokens, scenes)

add((
    "select_project", "where_predicate", "group_by_agg", "window_partition", "lag_lead_offset",
    "dense_rank_topn", "cte_with_clause", "subquery_scalar", "exists_anti_join", "union_all_set",
    "btree_index", "bitmap_index", "composite_key", "explain_cost_node", "lock_row_exclusive",
    "deadlock_cycle", "acid_atomicity", "isolation_serializable", "sql_query_spotlight",
), "icons", ("icons_cache", "icons", "sql_execution_plans", "query_plans", "sql_tables"), ("sql", "query", "database", "index", "transaction"))
add((
    "batch_cron", "micro_batch_stream", "cdc_log_tail", "wal_record", "redo_log_stream", "binlog_event",
    "upsert_merge_key", "hash_dedup_key", "surrogate_key_gen", "natural_key_check", "late_event_lag",
    "watermark_threshold", "schema_version_bump", "contract_schema_lock", "quarantine_route",
    "dlq_retry_queue", "backfill_window", "idempotency_guard",
), "icons", ("icons_cache", "etl_pipeline_stages", "cdc_streams", "file_transfer_streams", "icons"), ("etl", "pipeline", "streaming", "cdc", "reliability"))
add((
    "s3_bucket_raw", "s3_parquet_file", "s3_lifecycle_rule", "glue_etl_job", "glue_data_catalog",
    "athena_federated", "iam_least_privilege", "kms_key_encrypt", "snowflake_virtual_wh",
    "snowflake_micro_part", "snowflake_time_travel", "snowflake_zero_clone", "snowflake_streams_tasks",
    "iceberg_metadata_json", "iceberg_manifest_avro", "iceberg_snapshot_id", "delta_txn_log", "hudi_timeline",
), "icons", ("icons_cache", "cloud_providers", "storage_buckets", "warehouse_star_schemas", "icons"), ("cloud", "storage", "lakehouse", "warehouse"))
add((
    "finacle_core_db", "cbs_gl_posting", "account_master_dim", "txn_ledger_fact", "upi_switch_event",
    "neft_rtgs_batch", "kyc_verification", "aml_alert_rule", "rbi_regulatory_report", "pii_masked_field",
    "token_vault_ref", "audit_log_immutable", "sod_check_gate", "bod_init_step", "eod_close_batch", "recon_diff_badge",
), "icons", ("icons_cache", "audit_compliance_seals", "audit_logs", "pii_masking_overlays", "icons"), ("bfsi", "banking", "compliance", "audit", "security"))
add((
    "llm_prompt_node", "system_guardrail", "text_chunker", "embedding_model", "vector_db_hnsw",
    "bm25_keyword_index", "hybrid_retriever", "cross_encoder_rerank", "context_window_pack", "tool_registry",
    "mcp_client_host", "mcp_tool_server", "function_call_json", "planner_agent", "critic_verifier_agent",
    "memory_episodic_store", "eval_ground_truth", "hallucination_flag",
), "icons", ("icons_cache", "rag_pipelines", "embedding_vectors", "guardrail_filters", "tool_calling_nodes", "icons"), ("ai", "llm", "rag", "agentic"))
add((
    "end_to_end_elt_pipeline", "bronze_silver_gold_medallion", "data_lake_vs_warehouse_vs_lakehouse",
    "apache_iceberg_read_write_flow", "delta_log_optimistic_concurrency", "small_file_compaction_before_after",
    "partition_pruning_vs_full_scan", "oracle_redo_to_kafka_snowflake", "aws_dms_cdc_to_s3_iceberg",
    "finacle_sod_bod_eod_lifecycle", "source_vs_target_row_and_amount_recon", "pii_masking_and_tokenization_flow",
    "late_arriving_events_and_watermark_flow", "exactly_once_vs_at_least_once_delivery", "spark_data_skew_and_salting",
    "broadcast_join_vs_sort_merge_shuffle", "window_function_vs_self_join", "cte_materialized_vs_inlined_plan",
    "index_seek_vs_table_scan_cost", "airflow_3day_backfill_and_catchup", "idempotent_merge_upsert_pattern",
    "quarantine_and_dlq_recovery_flow", "circuit_breaker_and_fallback_chain", "zero_downtime_schema_evolution",
    "rag_ingestion_chunk_embed_index", "hybrid_search_plus_rerank_flow", "mcp_host_to_tool_server_protocol",
    "multi_agent_router_worker_critic", "text_to_sql_with_schema_guardrails",
), "diagrams", ("diagrams", "flow_nodes_edges", "lakehouse_layers", "lineage_graphs", "query_plans", "etl_pipeline_stages"), ("pipeline", "architecture", "comparison", "flow"))
add((
    "interview_prompt_card", "interviewer_expectation_card", "five_step_answer_framework", "common_trap_card",
    "production_reality_card", "key_takeaway_card", "rule_of_thumb_card", "two_column_vs_card",
    "three_way_matrix_card", "when_to_use_when_to_skip_card", "tradeoff_pros_cons_card", "before_after_perf_card",
    "cost_vs_latency_card", "sql_query_spotlight_card", "python_pyspark_code_card", "sql_diff_before_after_card",
    "schema_change_alert_card", "recon_mismatch_card", "kpi_stat_card", "sla_breach_card",
), "cards", ("kpi_cards", "comparison_matrices", "before_after_slider_cards", "interview_scorecards", "sql_tables", "cards", "overlays"), ("interview", "comparison", "code", "audit", "takeaway"))
add((
    "dark_slate_grid_fine", "dark_slate_grid_major", "circuit_trace_cyan", "circuit_trace_emerald",
    "particle_mesh_dark", "connected_nodes_constellation", "slate_waves_layered", "topographic_contours",
    "isometric_layers_faint", "blueprint_ticks_dark",
), "backgrounds", ("backgrounds", "noise_fields", "fractal_patterns", "textures"), ("all",))
add((
    "spotlight_box_corners", "spotlight_circle_ring", "callout_arrow_curved", "callout_arrow_straight",
    "pointer_hand_tap", "pill_badge_bfsi", "pill_badge_trap", "pill_badge_fix", "pill_badge_sql", "pill_badge_ai",
    "beat_timeline_bar", "safe_zone_frame_guide", "interviewer_badge_frame", "candidate_response_frame",
    "speaking_indicator_pill", "key_takeaway_banner", "interview_pro_tip_banner",
), "overlays", ("overlays", "callout_annotations", "callouts", "safe_zones", "badges"), ("overlay", "callout", "interview", "takeaway"))


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def token_score(path: Path, aliases: tuple[str, ...]) -> int:
    stem = norm(path.stem)
    toks = set(stem.split("_"))
    score = 0
    for alias in aliases:
        a = norm(alias)
        # Match complete filename tokens; substring matches create false positives
        # such as `where` inside `pythonanywhere`.
        if a in toks:
            score += 10 if a == aliases[0] else 5
        elif a.replace("_", "") == stem.replace("_", ""):
            score += 10 if a == aliases[0] else 5
    return score


def svg_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_candidates(folders: tuple[str, ...]) -> list[Path]:
    out: list[Path] = []
    seen: set[Path] = set()
    for folder in folders:
        # Prefer the purpose-built catalog folder, then fall back to the
        # broader NanoPro library for any name not generated locally.
        roots = (ASSETS / "data-engineer-assets" / folder, ASSETS / folder)
        for root in roots:
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if path.is_file() and path.suffix.lower() == ".svg" and path not in seen:
                    seen.add(path)
                    out.append(path)
    return out


def entry(name: str, kind: str, path: Path, scenes: tuple[str, ...], digest: str) -> dict:
    rel = path.relative_to(ASSETS).as_posix()
    tags = list(dict.fromkeys(re.findall(r"[a-z0-9]+", norm(name) + " " + norm(path.stem))))[:20]
    palette = {"bg": "#070B14", "surface": "#0B1220", "primary": "#22D3EE", "text": "#F8FAFC"}
    role = {"icons": "node", "diagrams": "diagram", "cards": "card", "backgrounds": "background", "overlays": "overlay"}[kind]
    scene_types = list(scenes)
    return {
        "id": f"data_engineer_{kind}_{norm(name)}",
        "name": name,
        "path": rel,
        "type": "svg",
        "tags": tags,
        "domain": ["data_engineering"],
        "palette": palette,
        "scene_type": scene_types,
        "style": "dark_neon_data_engineering",
        "aspect_ratio": "9:16",
        "visual_density": "medium" if kind in {"diagrams", "cards"} else "minimal",
        "contrast_tier": "high_legibility" if kind != "backgrounds" else "ambient_low",
        "cooldown_group": f"{kind}:{norm(name).split('_')[0]}",
        "supports_seek_frame": True,
        "source_hash": digest,
        "source_repository": "mangeshbagul15/nanopro-reel-maker",
        "canonical": True,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    used_hashes: set[str] = set()
    records: list[dict] = []
    unresolved: list[str] = []
    for name, (kind, folders, aliases, scenes) in REQUESTS.items():
        candidates = find_candidates(folders)
        ranked = sorted(candidates, key=lambda p: (-token_score(p, aliases), p.as_posix()))
        chosen = None
        for path in ranked:
            score = token_score(path, aliases)
            if score <= 0:
                continue
            digest = svg_hash(path)
            if digest not in used_hashes:
                chosen = (path, digest)
                break
        if chosen is None:
            unresolved.append(name)
            continue
        path, digest = chosen
        used_hashes.add(digest)
        records.append(entry(name, kind, path, scenes, digest))

    # Include every generated variant, not only the attachment's named seed set.
    generated_dirs = {
        "icons": ("icons", ("icon", "node", "topic")),
        "diagrams": ("diagrams", ("diagram", "flow", "architecture")),
        "cards": ("cards", ("card", "comparison", "kpi")),
        "backgrounds": ("backgrounds", ("background", "ambient", "topic")),
        "overlays": ("overlays", ("overlay", "callout", "safe_zone")),
    }
    for kind, (folder, scenes) in generated_dirs.items():
        for path in sorted((OUT / folder).glob("*.svg")):
            digest = svg_hash(path)
            if digest in used_hashes:
                continue
            used_hashes.add(digest)
            records.append(entry(path.stem, kind, path, scenes, digest))

    categories = {k: sum(1 for r in records if r["id"].split("_")[2] == k) for k in ("icons", "diagrams", "cards", "backgrounds", "overlays")}
    manifest = {
        "manifest_version": "data-engineer-1.0",
        "project": "NanoPro Reel Maker v2.5.0 Enterprise",
        "source_repository": "https://github.com/mangeshbagul15/nanopro-reel-maker",
        "catalog_root": "assets/data-engineer-assets",
        "selection_policy": {
            "dedupe": "sha256_svg_content",
            "prefer_canonical": True,
            "avoid_consecutive_cooldown_group": True,
            "scene_aware": True,
        },
        "categories": categories,
        "total_indexed": len(records),
        "assets": records,
        "unresolved_requested_names": unresolved,
    }
    # Lottie and hero-card blueprints are intentionally small, deterministic
    # JSON assets. They are consumed as metadata/timing contracts by v2.5; SVG
    # rendering remains the reliable fallback for the visual layer.
    lottie_dir = OUT / "lottie"
    template_dir = OUT / "templates"
    lottie_dir.mkdir(exist_ok=True)
    template_dir.mkdir(exist_ok=True)
    lottie_specs = {
        "packet_flow": ("Data packet flow", "streaming"),
        "batch_stream_bridge": ("Batch to stream bridge", "etl"),
        "pipeline_pulse": ("Pipeline pulse", "pipeline"),
        "dedup_collapse": ("Duplicate rows collapse", "dedup"),
        "merge_upsert_rows": ("Merge upsert rows", "upsert"),
        "partition_prune_scan": ("Partition pruning scan", "query"),
        "compaction_merge_files": ("Small file compaction", "lakehouse"),
        "tick_success": ("Success checkmark", "success"),
        "loading_ring": ("Loading ring", "loading"),
        "alert_pulse": ("Alert pulse", "alert"),
        "error_shake": ("Error shake", "error"),
        "retry_backoff_spin": ("Retry backoff", "retry"),
        "circuit_trip": ("Circuit breaker trip", "reliability"),
        "sla_countdown_ring": ("SLA countdown", "sla"),
        "counter_burst": ("Metric counter burst", "metric"),
        "metric_up_arrow": ("Metric up", "metric"),
        "shield_lock_verify": ("Shield verification", "security"),
        "search_vector_pulse": ("Vector search pulse", "rag"),
        "sync_arrows_loop": ("Sync arrows", "sync"),
        "spinner_to_checkmark": ("Spinner to checkmark", "success"),
        "success_burst": ("Success burst", "success"),
    }
    for slug, (label, tag) in lottie_specs.items():
        payload = {
            "v": "5.7.4", "fr": 30, "ip": 0, "op": 30, "w": 128, "h": 128,
            "nm": f"NanoPro {label}", "ddd": 0, "assets": [],
            "layers": [{
                "ddd": 0, "ind": 1, "ty": 4, "nm": label, "sr": 1, "ip": 0, "op": 30,
                "st": 0, "bm": 0,
                "ks": {"o": {"a": 0, "k": 100}, "r": {"a": 0, "k": 0}, "p": {"a": 0, "k": [64, 64, 0]},
                       "a": {"a": 0, "k": [0, 0, 0]}, "s": {"a": 1, "k": [{"t": 0, "s": [70, 70, 100], "e": [110, 110, 100]}, {"t": 15, "s": [110, 110, 100], "e": [70, 70, 100]}, {"t": 30, "s": [70, 70, 100]}]}},
                "shapes": [{"ty": "el", "p": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [34, 34]}, "nm": "pulse"},
                           {"ty": "fl", "c": {"a": 0, "k": [0.13, 0.83, 0.93, 1]}, "o": {"a": 0, "k": 100}, "r": 1, "nm": "accent"}]
            }],
            "meta": {"generator": "NanoPro Reel Maker v2.5", "tags": ["data_engineering", tag], "supports_seek_frame": True},
        }
        (lottie_dir / f"{slug}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    motion_dir = OUT / "motion_presets"
    motion_dir.mkdir(exist_ok=True)
    motion_presets = {
        "card_enter_snappy": {"duration_ms": 360, "easing": "cubic-bezier(0.22, 1, 0.36, 1)", "from": {"opacity": 0, "scale": 0.92, "translate_y": 24}, "to": {"opacity": 1, "scale": 1, "translate_y": 0}},
        "spotlight_focus_pan": {"duration_ms": 720, "easing": "ease-in-out", "focus": [0.5, 0.5], "zoom": 1.08},
        "word_sync_caption_pulse": {"duration_ms": 180, "easing": "ease-out", "scale": [1, 1.04, 1], "opacity": [0.86, 1, 0.92]},
        "ambient_loop_blend": {"duration_ms": 1200, "easing": "linear", "opacity": [0.18, 0.28, 0.18], "foreground_max_opacity": 0.34},
    }
    for slug, payload in motion_presets.items():
        payload = {"preset_id": slug, "version": 1, "supports_seek_frame": True, **payload}
        (motion_dir / f"{slug}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    templates = {
        "hero_interview_scenario_v1": ["hook", "key_concepts", "edge_case", "production_solution", "takeaway"],
        "hero_vs_comparison_v1": ["left_focus", "right_focus", "tradeoff", "verdict"],
        "hero_code_and_tuning_v1": ["bottleneck", "code_highlight", "before_after"],
        "hero_bfsi_compliance_v1": ["core_source", "cdc", "controls", "audit_report"],
        "hero_ai_agent_rag_v1": ["query", "retrieval_tools", "guardrails", "grounded_output"],
    }
    for slug, beats in templates.items():
        payload = {"template_id": slug, "version": 1, "aspect_ratio": "9:16", "scene_beats": beats, "transition": "card_enter_snappy", "safe_zone": "safe_zone_frame_guide"}
        (template_dir / f"{slug}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    # JSON assets also receive manifest records so blueprint planning can query
    # them by name/domain instead of treating them as invisible sidecars.
    for kind, folder in (("lottie", "lottie"), ("template", "templates"), ("motion_preset", "motion_presets")):
        for path in sorted((OUT / folder).glob("*.json")):
            records.append({
                "id": f"data_engineer_{kind}_{path.stem}", "name": path.stem,
                "path": path.relative_to(ASSETS).as_posix(), "type": "json",
                "tags": list(dict.fromkeys(re.findall(r"[a-z0-9]+", path.stem.lower())))[:20],
                "domain": ["data_engineering"], "palette": {"bg": "#070B14", "surface": "#0B1220", "primary": "#22D3EE", "text": "#F8FAFC"},
                "scene_type": ["motion", "status"] if kind == "lottie" else ["scene"],
                "style": "dark_neon_data_engineering", "aspect_ratio": "9:16",
                "visual_density": "minimal", "contrast_tier": "high_legibility",
                "cooldown_group": f"{kind}:{path.stem.split('_')[0]}", "supports_seek_frame": True,
                "source_hash": hashlib.sha256(path.read_bytes()).hexdigest(), "canonical": True,
            })
    manifest["categories"] = {**categories, "lottie": len(list((OUT / "lottie").glob("*.json"))), "template": len(templates), "motion_preset": len(motion_presets)}
    manifest["total_indexed"] = len(records)
    manifest["assets"] = records
    manifest["supplemental"] = {
        "lottie": [f"lottie/{path.stem}.json" for path in sorted(lottie_dir.glob("*.json"))],
        "templates": [f"templates/{name}.json" for name in templates],
        "motion_presets": [f"motion_presets/{name}.json" for name in motion_presets],
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "# NanoPro data-engineer-assets\n\n"
        "This is a deduplicated semantic index over the canonical SVGs already shipped in `assets/`. "
        "The renderer uses the referenced source paths; assets are not copied or substituted from a similar repository.\n\n"
        f"Indexed: **{len(records)}** unique SVGs across `{len(categories)}` categories.\n\n"
        "Rebuild with `python3 scripts/build_data_engineer_manifest.py`.\n",
        encoding="utf-8",
    )
    print(json.dumps({"total_indexed": len(records), "categories": categories, "unresolved": unresolved}, indent=2))


if __name__ == "__main__":
    main()
