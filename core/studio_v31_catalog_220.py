"""
Studio V31 — Expanded Catalog of 420+ Morphable 2.5D Archetypes across 18 Tech Pillars.

Covers:
  SQL/DB, Python, AI/RAG/Agents, ML/MLOps, Data Eng/Lakehouse, Cloud/K8s,
  System Design/Distributed, Algorithms/DSA, Cyber Security, Frontend/React,
  Backend APIs, SRE/Observability, OS/Hardware, Universal Studio Modes,
  PLUS 4 Enterprise Pillars: SAP/ERP, Brand AI/Cloud Ecosystems, ETL Icon Flows, Testing/QA.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

PILLAR_ARCHETYPES_220: Dict[str, Tuple[str, ...]] = {
    # 1. SQL & Database Internals (28)
    "sql": (
        "glass_filter_gate", "magnetic_buckets", "hologram_stack_slabs", "dual_laser_xray",
        "sorted_trophy_board", "join_magnet_bridge", "btree_index_seek",
        "sql_window_sliding_frame", "sql_cte_temp_vault", "sql_mvcc_snapshot_timeline",
        "sql_acid_vault_commit", "sql_sharding_partition_wheel", "sql_query_optimizer_cost_tree",
        "sql_deadlock_cycle_detector", "sql_covering_index_shortcut", "sql_vacuum_tombstone_sweeper",
        "sql_wal_crash_recovery_replay", "sql_read_replica_lag_monitor", "sql_n_plus_1_batch_collapse",
        "sql_composite_index_leftmost_rule", "sql_connection_pool_pgbouncer", "sql_materialized_view_refresh",
        "sql_er_chen_diagram", "sql_er_one_to_many_schema", "ui_sql_worksheet_grid",
        "sql_hash_join_vs_nested_loop", "sql_brin_vs_gin_index_scan", "sql_temp_spill_disk_sort",
    ),
    # 2. Python & Language Runtime Internals (26)
    "python": (
        "py_stack_heap_towers", "py_gil_toll_bridge", "py_event_loop_orbit",
        "py_generator_lazy_dispenser", "py_decorator_onion_rings", "py_dict_hash_buckets",
        "py_gc_refcount_sweep", "py_context_manager_airlock", "py_async_coro_lanes",
        "py_mro_c3_linearizer", "py_descriptor_protocol_valve", "py_multiprocessing_ipc_pipes",
        "py_slots_memory_compactor", "py_closure_freevar_cell", "py_dataclass_pydantic_validator",
        "py_shallow_vs_deepcopy_tree", "py_bytecode_pvm_disassembler", "py_weakref_cache_eviction",
        "py_lru_cache_decorator_gate", "py_structural_pattern_match_router", "ui_ide_editor_focus",
        "py_numpy_contiguous_stride", "py_pandas_vectorized_vs_iterrows", "py_subinterpreter_nogil_mesh",
        "py_import_sys_modules_cache", "py_metaclass_factory_pipeline",
    ),
    # 3. AI, LLMs, RAG & Agentic Systems (28)
    "ai": (
        "ai_token_prism", "ai_rag_funnel", "ai_react_agent_orbit",
        "ai_attention_heatmap_matrix", "ai_kv_cache_sliding_shelf", "ai_embedding_vector_constellation",
        "ai_lora_adapter_ribbon", "ai_moe_router_switchboard", "ai_hallucination_grounded_shield",
        "ai_multi_agent_supervisor_mesh", "ai_mcp_tool_protocol_bus", "ai_context_window_compactor",
        "ai_speculative_decoding_draft", "ai_hybrid_bm25_vector_rrf", "ai_structured_json_constrained_fsm",
        "ai_semantic_cache_hit_gate", "ai_prompt_injection_sandbox_wall", "ai_long_context_rope_scaling",
        "ai_graph_rag_knowledge_mesh", "ai_eval_judge_rubric_scorer", "ui_agent_trace_inspector",
        "ai_rag_icon_pipeline", "ai_claude_code_agent_workflow", "ai_agentic_memory_tiers",
        "ai_tool_retry_reflection_loop", "ai_vision_multimodal_encoder", "ai_streaming_sse_token_flow", "ai_guardrail_pii_redactor",
        "ai_agent_handoff_protocol", "ai_function_calling_schema", "ai_reranker_cross_encoder", "ai_context_caching_prefix",
    ),
    # 4. Machine Learning, Deep Learning & MLOps (26)
    "ml": (
        "ml_gradient_descent_valley", "ml_bias_variance_dartboard", "ml_overfit_regularization_damper",
        "ml_feature_store_sync_bridge", "ml_drift_detector_radar", "ml_roc_auc_threshold_slider",
        "ml_quantization_fp16_int4_press", "ml_rlhf_reward_loop", "ml_batch_norm_stabilizer",
        "ml_ab_shadow_deployment_split", "ml_backprop_chain_rule_flow", "ml_flash_attention_tiling_sram",
        "ml_distributed_ddp_allreduce_ring", "ml_onnx_tensorrt_compiler_pipe", "ml_smote_imbalance_resampler",
        "ml_hyperparam_bayesian_search", "ml_lora_vs_qlora_vram_bar", "ml_cosine_lr_warmup_schedule",
        "ml_shap_feature_attribution", "ml_embedding_contrastive_loss", "ml_canary_model_rollback",
        "ml_model_registry_lineage", "ml_gradient_clipping_norm", "ml_kv_quant_awq_gptq",
        "ml_tensor_parallel_split", "ml_dpo_preference_align",
    ),
    # 5. Data Engineering, Spark & Lakehouse (30)
    "de": (
        "de_cdc_wal_stream", "de_partition_pruning", "de_medallion_tiers",
        "de_spark_shuffle_mesh", "de_delta_iceberg_time_travel", "de_bloom_filter_bitarray",
        "de_dag_orchestrator_graph", "de_backpressure_buffer_tank", "de_columnar_parquet_stripes",
        "de_schema_evolution_guard", "de_watermark_late_event_gate", "de_exactly_once_idempotent_sink",
        "de_kafka_consumer_group_rebalance", "de_zorder_clustering_cube", "de_broadcast_vs_sortmerge_join",
        "de_small_files_compactor_binpack", "de_dbt_lineage_contract_mesh", "de_snowpipe_microbatch_ingest",
        "de_lakehouse_entity_er_map", "de_etl_icon_pipeline", "de_elt_modern_icon_flow",
        "de_parquet_columnar_cubes", "de_snowflake_virtual_warehouse", "de_oracle_to_lakehouse_cdc",
        "de_iceberg_hidden_partitioning", "de_flink_stateful_window_agg",
        "de_spark_aqe_adaptive_join", "de_kafka_exactly_once_tx", "de_snowflake_micro_partition", "de_cdc_schema_drift_dlq",
    ),
    # 6. Cloud, Kubernetes, Serverless & Infra (30)
    "cloud": (
        "cloud_k8s_pod_autoscale_hpa", "cloud_container_namespace_sandbox", "cloud_service_mesh_sidecar",
        "cloud_blue_green_canary_switch", "cloud_ci_cd_pipeline_conveyor", "cloud_terraform_state_diff_vault",
        "cloud_serverless_cold_warm_start", "cloud_vpc_subnet_nat_gateway", "cloud_ingress_tls_router",
        "cloud_iam_least_privilege_matrix", "cloud_helm_manifest_layers", "cloud_observability_traces_logs_metrics",
        "cloud_k8s_scheduler_taint_toleration", "cloud_etcd_quorum_control_plane", "cloud_spot_instance_preemption_drain",
        "cloud_multi_region_active_active", "cloud_s3_presigned_direct_upload", "cloud_edge_worker_isolate_mesh",
        "cloud_multi_region_architecture", "arch_vpc_subnet_zones", "ui_cloud_console_dashboard",
        "cloud_cicd_icon_conveyor", "cloud_aws_tgw_hub_spoke", "cloud_gcp_gke_autopilot_mesh",
        "cloud_k8s_pvc_storage_claim", "cloud_cdn_origin_shield_failover",
        "cloud_eks_irsa_iam_oidc", "cloud_alb_waf_shield_edge", "cloud_route53_failover_dns", "cloud_lambda_snapstart_restore",
    ),
    # 7. System Design, Caching, Queues & Distributed (28)
    "system": (
        "sys_circuit_breaker", "sys_rate_limiter", "sys_consistent_hash_ring",
        "sys_cdn_cache_hit_shield", "sys_load_balancer_health_mesh", "sys_dlq_quarantine_chute",
        "sys_cap_theorem_triangle", "sys_write_through_vs_behind_cache", "sys_raft_leader_election_quorum",
        "sys_two_phase_saga_orchestrator", "sys_bloom_read_repair_ring", "sys_outbox_pattern_relay",
        "sys_token_bucket_leaky_valve", "sys_idempotency_key_vault", "sys_cache_stampede_singleflight",
        "sys_vector_clock_conflict_merge", "sys_snowflake_64bit_id_forge", "sys_crdt_gossip_convergence",
        "arch_microservice_boundary_map", "sys_quadtree_geo_sharding", "sys_merkle_tree_anti_entropy",
        "sys_gossip_failure_detector", "sys_write_ahead_log_compaction", "sys_read_your_writes_sticky",
        "sys_consistent_ring_vnodes", "sys_geohash_proximity_grid", "sys_leaky_bucket_smoothing", "sys_leader_lease_fencing_token",
    ),
    # 8. Algorithms, Data Structures & Complexity (24)
    "algo": (
        "algo_two_pointer_pincer", "algo_dp_memo_grid", "algo_bfs_dfs_wavefront",
        "algo_sliding_window_bracket", "algo_binary_search_halving", "algo_monotonic_stack_bars",
        "algo_trie_prefix_cascade", "algo_union_find_disjoint_islands", "algo_heap_priority_sift",
        "algo_topological_kahn_sort", "algo_backtracking_pruning_tree", "algo_lru_cache_dll_hashmap",
        "algo_dijkstra_shortest_relax", "algo_segment_tree_range_query", "algo_fast_slow_cycle_floyd",
        "algo_kmp_lps_prefix_jump", "algo_bitmask_subset_xor", "algo_merge_intervals_sweep_line",
        "algo_branch_flowchart", "algo_fenwick_bit_prefix", "algo_bellman_ford_negative_edge",
        "algo_kadane_max_subarray", "algo_a_star_heuristic_grid", "algo_reservoir_sampling_stream",
    ),
    # 9. Cyber Security, Zero-Trust & Auth (20)
    "security": (
        "sec_zero_trust_jwt_gateway", "sec_tls_handshake_key_exchange", "sec_sql_injection_param_shield",
        "sec_oauth2_pkce_token_flow", "sec_ddos_waf_scrubbing_wall", "sec_cors_preflight_inspector",
        "sec_mtls_cert_chain_verify", "sec_secret_vault_dynamic_lease",
        "sec_xss_csp_sanitizer_gate", "sec_csrf_samesite_token_guard", "sec_passkey_webauthn_challenge",
        "sec_sbom_supply_chain_attestation", "sec_kms_envelope_encryption_box", "sec_ssrf_egress_allowlist_wall",
        "sec_jwt_rotation_jwks_endpoint", "sec_opa_policy_decision_engine", "sec_api_key_hmac_nonce_guard",
        "sec_iam_cross_account_assume_role", "sec_container_image_cosign_verify", "sec_runtime_falco_syscall_alert",
        "sec_spiffe_spiffe_id_svid", "sec_kms_key_rotation_envelope", "sec_rbac_vs_abac_matrix", "sec_waf_owasp_top10_shield",
    ),
    # 10. Frontend, Browser Engine & React Internals (24)
    "frontend": (
        "fe_critical_render_path_dom_cssom", "fe_react_fiber_reconciliation_tree", "fe_event_loop_microtask_macrotask",
        "fe_virtual_dom_diff_patch", "fe_hydration_ssr_streaming_chunks", "fe_web_worker_offload_channel",
        "fe_debounce_vs_throttle_timeline", "fe_service_worker_offline_cache", "fe_gpu_compositor_transform_layer",
        "fe_code_splitting_lazy_bundle", "fe_intersection_observer_viewport", "fe_optimistic_ui_rollback_queue",
        "fe_shadow_dom_encapsulation_shell", "fe_core_web_vitals_lcp_inp_cls",
        "fe_rsc_server_vs_client_boundary", "fe_zustand_atomic_selector_store", "fe_tanstack_query_stale_cache",
        "fe_indexeddb_local_first_sync", "fe_view_transitions_morph_frame", "fe_signal_fine_grained_reactivity",
        "fe_react_compiler_memoize", "fe_suspense_streaming_boundary", "fe_wasm_canvas_offscreen", "fe_csp_nonce_script_guard",
    ),
    # 11. Backend APIs, Protocols & Microservices (24)
    "backend_api": (
        "api_rest_vs_graphql_vs_grpc_hub", "api_grpc_protobuf_http2_mux", "api_websocket_full_duplex_pipe",
        "api_sse_server_push_stream", "api_webhook_hmac_retry_backoff", "api_graphql_dataloader_batch",
        "api_bff_gateway_aggregator", "api_cursor_vs_offset_pagination", "api_etag_conditional_304_cache",
        "api_cqrs_command_query_split", "api_event_sourcing_append_log", "api_schema_registry_avro_contract",
        "api_bulkhead_threadpool_isolator", "api_timeout_budget_deadline_chain",
        "api_rate_limit_sliding_counter", "api_idempotent_stripe_retry_key", "api_long_poll_vs_ws_vs_sse",
        "api_openapi_contract_first_gen", "api_grpc_bidirectional_stream", "api_gateway_canary_shadow_tap",
        "api_rest_hateoas_hal_links", "api_graphql_persisted_queries", "api_grpc_health_probe_watch", "api_webhook_exponential_jitter",
    ),
    # 12. Observability, SRE & Incident Reliability (22)
    "sre": (
        "sre_opentelemetry_trace_spans", "sre_slo_error_budget_burn_gauge", "sre_prometheus_pull_scrape_ring",
        "sre_ebpf_kernel_uprobe_xray", "sre_chaos_fault_injection_sandbox", "sre_canary_automated_rollback",
        "sre_log_structured_correlation_id", "sre_red_golden_signals_hud", "sre_alert_fatigue_dedup_funnel",
        "sre_blameless_postmortem_timeline", "sre_incident_triage_flowchart",
        "sre_pager_escalation_oncall_ring", "sre_distributed_tail_sampling", "sre_flamegraph_cpu_hotspot",
        "sre_synthetic_probe_uptime_mesh", "sre_saturation_queue_depth_alarm", "sre_graceful_shutdown_sigterm",
        "sre_runbook_auto_remediation",
        "sre_ebpf_xdp_packet_trace", "sre_multiwindow_burn_alert", "sre_runbook_gitops_rollback", "sre_golden_signals_latency_sat",
    ),
    # 13. OS, Hardware, Memory & Concurrency (18)
    "os_hw": (
        "os_cpu_l1_l2_ram_cache_hierarchy", "os_virtual_memory_tlb_pagetable", "os_zero_copy_sendfile_dma",
        "os_epoll_io_multiplex_reactor", "os_mutex_vs_rwlock_vs_spinlock", "os_cas_lockfree_atomic_ring",
        "os_thread_vs_green_fiber_switch", "os_nvme_ssd_io_queue_depth", "os_mmap_shared_memory_region",
        "os_simd_vectorized_avx_lanes", "os_fork_cow_copy_on_write", "os_false_sharing_cacheline_pad",
        "os_io_uring_submission_ring", "os_numa_node_memory_locality", "os_context_switch_register_spill",
        "os_branch_predictor_pipeline_flush", "os_page_fault_minor_vs_major", "os_syscall_user_kernel_trap",
    ),
    # 14. SAP, ERP & Enterprise Architecture (20)
    "sap_erp": (
        "sap_3tier_enterprise_stack", "sap_hana_columnar_inmemory", "sap_abap_dispatcher_workprocess",
        "sap_idoc_edi_async_bus", "sap_rfc_bapi_sync_bridge", "sap_odata_gateway_fiori_ui",
        "sap_btp_cloud_extension_mesh", "sap_s4hana_universal_journal_acdoca", "sap_cds_view_pushdown_engine",
        "sap_slt_real_time_replication", "sap_cpi_integration_iflow", "sap_bw4hana_adso_pipeline",
        "sap_datasphere_semantic_layer", "sap_events_mesh_publish_subscribe", "sap_fiori_launchpad_tile_rbac",
        "sap_abap_internal_table_hash", "sap_lock_object_enqueue_server", "sap_transport_tms_dev_qa_prod",
        "sap_bg_rfc_queue_scheduler", "sap_clean_core_side_by_side",
    ),
    # 15. Brand AI & Cloud Ecosystem Workflows (18)
    "brand_eco": (
        "brand_ai_cloud_ecosystem_grid", "eco_claude_vs_chatgpt_vs_gemini_hub", "eco_claude_code_mcp_loop",
        "eco_cursor_antigravity_agent_ide", "eco_aws_to_snowflake_sync_bus", "eco_gcp_bigquery_vertex_flow",
        "eco_oracle_to_postgres_migration", "eco_github_actions_docker_eks", "eco_databricks_unity_catalog_mesh",
        "eco_openai_realtime_webrtc_pipe", "eco_gemini_context_cache_flow", "eco_langgraph_supervisor_nodes",
        "eco_ray_distributed_gpu_cluster", "eco_trino_federated_query_engine", "eco_confluent_kafka_schema_mesh",
        "eco_terraform_aws_gcp_multicloud", "eco_cloudflare_workers_d1_edge", "eco_redis_streams_consumer_mesh",
    ),
    # 16. Testing, QA & Verification Engineering (16)
    "testing_qa": (
        "qa_test_pyramid_unit_int_e2e", "qa_contract_testing_pact_broker", "qa_playwright_deterministic_dom",
        "qa_property_based_fuzz_generator", "qa_mutation_testing_kill_score", "qa_load_test_k6_ramp_curve",
        "qa_flaky_test_quarantine_gate", "qa_snapshot_visual_pixel_diff", "qa_mock_vs_stub_vs_fake_matrix",
        "qa_canary_shadow_traffic_diff", "qa_chaos_monkey_resilience_check", "qa_coverage_branch_vs_line",
        "qa_ci_parallel_shard_runner", "qa_synthetic_data_factory_seed", "qa_regression_bisect_binary",
        "qa_quality_gate_auto_heal_loop", "qa_bdd_gherkin_acceptance", "qa_chaos_network_partition_test",
    ),
    # 17. Mobile, Edge & Embedded Systems (16)
    "mobile_edge": (
        "mob_react_native_jsi_bridge", "mob_flutter_impeller_render_tree", "mob_offline_sqlite_crdt_sync",
        "mob_push_notification_apns_fcm", "mob_deep_link_universal_router", "mob_app_cold_launch_waterfall",
        "mob_background_workmanager_battery", "mob_certificate_pinning_tls_guard", "mob_webrtc_stun_turn_p2p",
        "mob_graphql_normalized_apollo", "mob_ota_bundle_delta_update", "mob_frame_drop_jank_profiler",
        "mob_wasm_edge_worker_sandbox", "mob_iot_mqtt_broker_qos_levels", "mob_ble_gatt_packet_exchange",
        "mob_edge_cdn_kv_replication",
    ),
    # 18. Universal Cross-Domain Studio Modes (12)
    "universal": (
        "code_telemetry_hud", "sys_3am_outage_radar", "logic_before_after_race",
        "quiz_mascot_verdict", "arch_cheat_blueprint_board", "scenario_incident_postmortem_timeline",
        "uni_tradeoff_matrix_quadrant", "uni_decision_flowchart_router", "logic_decision_flowchart",
        "ui_terminal_cli_runner", "ui_diff_before_after_panel", "ui_focus_callout_spotlight",
    ),
}

ALL_220_ARCHETYPES: Tuple[str, ...] = tuple(
    a for grp in PILLAR_ARCHETYPES_220.values() for a in grp
)


def infer_topology_spec(arch: str) -> Dict[str, Any]:
    """Return high-detail topology type, formula banner, default steps & communication packets for any archetype."""
    a = str(arch or "")
    label_words = [w.upper() for w in a.split("_")[1:] if w] or [a.upper()]
    title = " ".join(label_words)[:26]

    if any(k in a for k in ("matrix", "quadrant", "cost_tree", "covering", "composite", "flash_attention", "pagetable", "false_sharing", "pyramid", "brin_vs_gin")):
        topo = "matrix"
    elif any(k in a for k in ("ring", "cycle", "orbit", "wheel", "allreduce", "quorum", "raft", "gossip", "deadlock", "floyd", "rlhf", "escalation", "loop")):
        topo = "ring_cycle"
    elif any(k in a for k in ("handshake", "pkce", "mtls", "cors", "webhook", "websocket", "sse", "rest_vs", "grpc", "etag", "lock", "cas_", "sendfile", "rfc_", "idoc", "webrtc", "mqtt", "ble_")):
        topo = "sequence_bus"
    elif any(k in a for k in ("sandbox", "shell", "onion", "layers", "helm", "isolation", "envelope", "cache_hierarchy", "cow", "clean_core", "numa")):
        topo = "concentric"
    elif any(k in a for k in ("vs_", "cold_warm", "slots", "before_after", "pagination", "budget", "burn", "smote", "lcp", "throughput", "latency", "coverage", "jank")):
        topo = "split_compare"
    elif any(k in a for k in ("shield", "wall", "guard", "gate", "valve", "filter", "injector", "validator", "sanitizer", "allowlist", "pool", "pinning", "quarantine", "redactor")):
        topo = "gate_shield"
    elif any(k in a for k in ("mesh", "supervisor", "bus", "router", "bff", "canary", "multi_region", "scheduler", "epoll", "dbt", "graph_rag", "eco_", "unity_catalog", "trino", "ray_")):
        topo = "comm_mesh"
    elif any(k in a for k in ("tree", "trie", "mro", "fiber", "vdom", "cascade", "lineage", "backtracking", "segment", "kahn", "union_find", "merkle", "quadtree", "bisect")):
        topo = "hierarchy_tree"
    else:
        topo = "isometric_pipe"

    formula_hints = {
        "sql": "Query Plan -> Zero Full-Scan Overhead",
        "python": "CPython Frame -> Deterministic Execution",
        "ai": "Tokens -> Verified Grounded Output",
        "ml": "Loss ∇L(θ) -> Generalized Optimum",
        "de": "Stream -> Pruned Contract Lakehouse",
        "cloud": "Desired State == Live Reconciled State",
        "system": "High Availability + Bounded p99 Latency",
        "algo": "Invariant Maintained -> O(log N) / O(N)",
        "security": "Verify Explicitly -> Least Privilege",
        "frontend": "16.6ms Frame Budget -> 60 FPS",
        "backend_api": "Idempotent Contract + Bounded Timeouts",
        "sre": "SLO Error Budget Guarded by Traces",
        "os_hw": "Cache-Aligned Zero-Copy Path",
        "sap_erp": "Clean Core + In-Memory HANA Pushdown",
        "brand_eco": "Unified Multi-Vendor Toolchain Flow",
        "testing_qa": "Deterministic Fast Feedback Gate",
        "mobile_edge": "60 FPS + Offline-First Low Battery",
        "universal": "Clarity -> Proof -> Production Safe",
    }
    prefix = a.split("_")[0]
    p_map = {
        "py": "python", "de": "de", "sec": "security", "fe": "frontend",
        "api": "backend_api", "os": "os_hw", "sys": "system", "sap": "sap_erp",
        "eco": "brand_eco", "qa": "testing_qa", "mob": "mobile_edge", "uni": "universal",
    }
    dom = p_map.get(prefix, prefix) if prefix in p_map or prefix in formula_hints else "universal"

    pretty = " ".join(w.capitalize() for w in a.split("_")[1:]) or arch
    return {
        "topology": topo,
        "title": title,
        "formula": formula_hints.get(dom, "Verified 2.5D Architecture"),
        "default_slabs": [
            f"1. {pretty[:20]} Ingest",
            "2. Core Rule / Transform",
            "3. Guard & Verification",
            "4. Optimal Output ✓",
        ],
        "packet_label": (label_words[0] if label_words else "PKT")[:8],
    }
