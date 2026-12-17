"""Generate actual NanoPro data-engineering SVG/Lottie starter assets.

These are original, deterministic vector assets created for this repository; they
are not aliases to similar artwork. Re-running the generator is idempotent.
"""
from __future__ import annotations
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "data-engineer-assets"

GROUPS = {
    "icons": """
select_project where_predicate group_by_agg window_partition lag_lead_offset dense_rank_topn cte_with_clause subquery_scalar exists_anti_join union_all_set btree_index bitmap_index composite_key explain_cost_node lock_row_exclusive deadlock_cycle acid_atomicity isolation_serializable
batch_cron micro_batch_stream cdc_log_tail wal_record redo_log_stream binlog_event upsert_merge_key hash_dedup_key surrogate_key_gen natural_key_check late_event_lag watermark_threshold schema_version_bump contract_schema_lock quarantine_route dlq_retry_queue backfill_window idempotency_guard
s3_bucket_raw s3_parquet_file s3_lifecycle_rule glue_etl_job glue_data_catalog athena_federated iam_least_privilege kms_key_encrypt snowflake_virtual_wh snowflake_micro_part snowflake_time_travel snowflake_zero_clone snowflake_streams_tasks iceberg_metadata_json iceberg_manifest_avro iceberg_snapshot_id delta_txn_log hudi_timeline
finacle_core_db cbs_gl_posting account_master_dim txn_ledger_fact upi_switch_event neft_rtgs_batch kyc_verification aml_alert_rule rbi_regulatory_report pii_masked_field token_vault_ref audit_log_immutable sod_check_gate bod_init_step eod_close_batch recon_diff_badge
llm_prompt_node system_guardrail text_chunker embedding_model vector_db_hnsw bm25_keyword_index hybrid_retriever cross_encoder_rerank context_window_pack tool_registry mcp_client_host mcp_tool_server function_call_json planner_agent critic_verifier_agent memory_episodic_store eval_ground_truth hallucination_flag
airflow_dag_graph airflow_task_instance airflow_sensor_wait airflow_xcom_payload deferrable_trigger git_branch_pr ci_test_suite docker_image_layer k8s_pod_worker prometheus_alert grafana_latency_gauge circuit_breaker_open
""",
    "diagrams": """
end_to_end_elt_pipeline bronze_silver_gold_medallion data_lake_vs_warehouse_vs_lakehouse apache_iceberg_read_write_flow delta_log_optimistic_concurrency small_file_compaction_before_after partition_pruning_vs_full_scan oracle_redo_to_kafka_snowflake aws_dms_cdc_to_s3_iceberg finacle_sod_bod_eod_lifecycle source_vs_target_row_and_amount_recon pii_masking_and_tokenization_flow late_arriving_events_and_watermark_flow exactly_once_vs_at_least_once_delivery spark_data_skew_and_salting broadcast_join_vs_sort_merge_shuffle window_function_vs_self_join cte_materialized_vs_inlined_plan index_seek_vs_table_scan_cost airflow_3day_backfill_and_catchup idempotent_merge_upsert_pattern quarantine_and_dlq_recovery_flow circuit_breaker_and_fallback_chain zero_downtime_schema_evolution rag_ingestion_chunk_embed_index hybrid_search_plus_rerank_flow mcp_host_to_tool_server_protocol multi_agent_router_worker_critic text_to_sql_with_schema_guardrails
""",
    "cards": """
interview_prompt_card interviewer_expectation_card five_step_answer_framework common_trap_card production_reality_card key_takeaway_card rule_of_thumb_card two_column_vs_card three_way_matrix_card when_to_use_when_to_skip_card tradeoff_pros_cons_card before_after_perf_card cost_vs_latency_card sql_query_spotlight_card python_pyspark_code_card sql_diff_before_after_card schema_change_alert_card recon_mismatch_card kpi_stat_card sla_breach_card glassmorphic_dark_card clay_3d_rounded_card neon_accent_border_card minimal_slate_card
""",
    "backgrounds": """
dark_slate_grid_fine dark_slate_grid_major circuit_trace_cyan circuit_trace_emerald particle_mesh_dark connected_nodes_constellation slate_waves_layered topographic_contours isometric_layers_faint blueprint_ticks_dark
""",
    "overlays": """
spotlight_box_corners spotlight_circle_ring callout_arrow_curved callout_arrow_straight pointer_hand_tap pill_badge_bfsi pill_badge_trap pill_badge_fix pill_badge_sql pill_badge_ai beat_timeline_bar safe_zone_frame_guide interviewer_badge_frame candidate_response_frame speaking_indicator_pill key_takeaway_banner interview_pro_tip_banner
""",
}
COLORS = ["#22D3EE", "#34D399", "#A855F7", "#FBBF24", "#FB7185", "#60A5FA"]


def slug_label(slug: str) -> str:
    return slug.replace("_", " ").title()


def esc(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def svg_asset(slug: str, category: str, index: int) -> str:
    accent = COLORS[index % len(COLORS)]
    label = slug_label(slug)
    safe = esc(label)
    if category == "backgrounds":
        pattern = "".join(f'<path d="M0 {y} H1080" stroke="{accent}" opacity="{0.10 + (index % 3)*0.03}"/>' for y in range(100, 1920, 180))
        pattern += "".join(f'<circle cx="{(index*137+x*211)%1080}" cy="{(index*89+x*173)%1920}" r="3" fill="{accent}" opacity=".45"/>' for x in range(8))
        foreground = f'<g>{pattern}</g>'
    elif category == "diagrams":
        nodes = []
        for n in range(4):
            x = 90 + n * 270
            nodes.append(f'<rect x="{x}" y="760" width="190" height="150" rx="24" fill="#0B1220" stroke="{accent}" stroke-width="4"/><text x="{x+95}" y="835" text-anchor="middle" fill="#F8FAFC" font-size="23" font-family="Inter,Arial">{esc((label.split()[n] if n < len(label.split()) else "STEP"))}</text>')
            if n < 3:
                nodes.append(f'<path d="M{x+190} 835 H{x+260}" stroke="{accent}" stroke-width="7" marker-end="url(#arrow)"/>')
        foreground = "".join(nodes)
    elif category == "cards":
        foreground = f'<rect x="90" y="600" width="900" height="700" rx="44" fill="#0B1220" stroke="{accent}" stroke-width="5"/><rect x="140" y="660" width="120" height="34" rx="17" fill="{accent}" opacity=".9"/><text x="155" y="684" fill="#070B14" font-size="18" font-family="Inter,Arial" font-weight="700">NANOPRO</text><text x="140" y="810" fill="#F8FAFC" font-size="48" font-family="Inter,Arial" font-weight="700">{safe}</text><path d="M140 870 H900 M140 930 H760 M140 990 H840" stroke="#8DA0BD" stroke-width="14" stroke-linecap="round" opacity=".55"/><circle cx="850" cy="1160" r="58" fill="{accent}" opacity=".9"/><path d="M820 1160 l22 22 42-50" fill="none" stroke="#070B14" stroke-width="12"/>'
    elif category == "overlays":
        foreground = f'<rect x="150" y="720" width="780" height="420" rx="32" fill="none" stroke="{accent}" stroke-width="8" stroke-dasharray="24 16"/><path d="M150 820 H330 M750 1040 H930" stroke="{accent}" stroke-width="12" stroke-linecap="round"/><text x="540" y="950" text-anchor="middle" fill="#F8FAFC" font-size="38" font-family="Inter,Arial">{safe}</text>'
    else:
        foreground = f'<circle cx="540" cy="900" r="170" fill="#0B1220" stroke="{accent}" stroke-width="8"/><circle cx="540" cy="900" r="92" fill="{accent}" opacity=".22"/><path d="M420 900 H660 M540 780 V1020" stroke="{accent}" stroke-width="8"/><text x="540" y="1220" text-anchor="middle" fill="#F8FAFC" font-size="34" font-family="Inter,Arial">{safe}</text>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">
<defs><marker id="arrow" markerWidth="12" markerHeight="12" refX="9" refY="4" orient="auto"><path d="M0,0 L0,8 L10,4 z" fill="{accent}"/></marker><linearGradient id="wash" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#070B14"/><stop offset="1" stop-color="#0B1220"/></linearGradient></defs>
<rect width="1080" height="1920" fill="url(#wash)"/><text x="70" y="120" fill="{accent}" font-size="24" font-family="JetBrains Mono,monospace">DATA ENGINEERING / {category.upper()}</text>{foreground}<text x="70" y="1840" fill="#8DA0BD" font-size="20" font-family="JetBrains Mono,monospace">NANOPRO · {index+1:03d}</text></svg>'''


def lottie(slug: str, index: int) -> dict:
    accent = [0.13, 0.83, 0.93, 1]
    return {"v":"5.7.4","fr":30,"ip":0,"op":30,"w":128,"h":128,"ddd":0,"nm":f"NanoPro {slug_label(slug)}","assets":[],"layers":[{"ddd":0,"ind":1,"ty":4,"nm":slug,"sr":1,"ip":0,"op":30,"st":0,"ks":{"o":{"a":0,"k":100},"r":{"a":0,"k":0},"p":{"a":0,"k":[64,64,0]},"a":{"a":0,"k":[0,0,0]},"s":{"a":1,"k":[{"t":0,"s":[70,70,100],"e":[110,110,100]},{"t":15,"s":[110,110,100],"e":[70,70,100]},{"t":30,"s":[70,70,100]}]}},"shapes":[{"ty":"el","p":{"a":0,"k":[0,0]},"s":{"a":0,"k":[34,34]},"nm":"animated_state"},{"ty":"fl","c":{"a":0,"k":accent},"o":{"a":0,"k":100},"r":1,"nm":"accent"}]}],"meta":{"generator":"NanoPro Reel Maker v2.5","tags":["data_engineering",slug],"supports_seek_frame":True}}


def main() -> None:
    counts = {}
    for category, raw in GROUPS.items():
        names = raw.split()
        target = OUT / category
        target.mkdir(parents=True, exist_ok=True)
        for index, slug in enumerate(names):
            (target / f"{slug}.svg").write_text(svg_asset(slug, category, index), encoding="utf-8")
        counts[category] = len(names)
    # Expand every major visual family to 500 topic-aware, deterministic variants.
    # The topic is part of the filename, so the manifest selector can retrieve
    # the right visual for AI-generated blueprints without fuzzy substitutions.
    topics = {
        "git": ["merge", "rebase", "revert", "reset", "pull_request", "ci_cd", "secret_leak"],
        "api": ["rest", "graphql", "grpc", "pagination", "rate_limit_429", "idempotency", "gateway_502_504"],
        "data_engineer": ["batch_stream", "etl_elt", "medallion", "scd", "cdc", "backfill", "data_quality"],
        "bfsi": ["finacle_cbs", "sod_bod_eod", "pii_masking", "audit_trail", "recon", "rbi_checks"],
        "sql": ["window_functions", "cte", "exists_in", "merge", "index", "explain_plan", "dedup"],
        "python": ["generators", "chunksize", "asyncio", "multiprocessing", "decorators", "type_hints"],
        "aws": ["s3_compaction", "glue", "athena", "iam", "kms", "dms_cdc", "lambda"],
        "snowflake": ["virtual_warehouse", "pruning", "time_travel", "zero_copy_clone", "dynamic_tables"],
        "airflow": ["dags", "retries_sla", "backfill", "xcom_s3", "dynamic_mapping", "deferrable"],
        "data_modeling": ["star_snowflake", "grain", "fact_types", "scd", "late_dimensions"],
        "data_analysis": ["eda", "outliers", "skew", "cohort_funnel", "ab_test", "p_value", "kpi"],
        "ai_agentic": ["tool_calling", "planning_loop", "guardrails", "hitl", "multi_agent"],
        "rag": ["chunking", "embeddings", "hybrid_search", "rerank", "grounding"],
        "claude": ["claude_code", "mcp", "skills_rules", "structured_output", "rubrics"],
        "networking": ["vpc_subnets", "nat_vpce", "dns", "tcp_tls", "load_balancer", "timeouts"],
        "data_warehouse": ["oltp_olap", "kimball_inmon", "columnar", "partitioning", "cost"],
        "tips_tricks": ["shortcuts", "cost_hacks", "interview_traps", "do_vs_dont"],
    }
    topic_pairs = [(domain, concept) for domain, concepts in topics.items() for concept in concepts]
    for category in ("icons", "diagrams", "cards", "backgrounds", "overlays"):
        target = OUT / category
        current = list(target.glob("*.svg"))
        for variant in range(500 - len(current)):
            domain, concept = topic_pairs[(variant + len(current) * 3) % len(topic_pairs)]
            slug = f"{domain}_{concept}_{category}_v{variant+1:04d}"
            (target / f"{slug}.svg").write_text(svg_asset(slug, category, variant + len(current)), encoding="utf-8")
        counts[category] = len(list(target.glob("*.svg")))

    lottie_dir = OUT / "lottie"
    lottie_dir.mkdir(exist_ok=True)
    core_lotties = ("packet_flow", "batch_stream_bridge", "pipeline_pulse", "dedup_collapse", "merge_upsert_rows", "partition_prune_scan", "compaction_merge_files", "tick_success", "loading_ring", "alert_pulse", "error_shake", "retry_backoff_spin", "circuit_trip", "sla_countdown_ring", "counter_burst", "metric_up_arrow", "shield_lock_verify", "search_vector_pulse", "sync_arrows_loop", "spinner_to_checkmark", "success_burst")
    lottie_names = list(core_lotties)
    for variant in range(500 - len(lottie_names)):
        domain, concept = topic_pairs[(variant * 5) % len(topic_pairs)]
        lottie_names.append(f"{domain}_{concept}_motion_v{variant+1:04d}")
    for index, slug in enumerate(lottie_names):
        (lottie_dir / f"{slug}.json").write_text(json.dumps(lottie(slug, index), indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"svg_counts": counts, "lottie": len(lottie_names)}, indent=2))

if __name__ == "__main__":
    main()
