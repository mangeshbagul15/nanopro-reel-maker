"""
Studio V31 — Mega Catalog of 1,000 Unique Morphable 2.5D Archetypes across 25 Engineering Pillars.

Covers:
  SQL/DB, Python, AI/RAG/Agents, ML/MLOps, Data Eng/Lakehouse, Cloud/K8s,
  System Design/Distributed, Algorithms/DSA, Cyber Security, Frontend/React,
  Backend APIs, SRE/Observability, OS/Hardware, SAP/ERP, Brand AI/Cloud Ecosystems,
  Testing/QA, Mobile/Edge, Universal Modes,
  PLUS 7 New Enterprise & Systems Pillars:
  DevOps/CI-CD, Blockchain/Web3, FinTech/BFSI Core, Real-Time Streaming,
  Data Governance/Mesh, Deep Networking, Robotics & Embedded IoT.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

PILLAR_ARCHETYPES_220: Dict[str, Tuple[str, ...]] = {
    # 1. SQL & Database Internals (50)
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
        "sql_adaptive_query_plan_flip", "sql_lateral_join_correlated_pipe", "sql_recursive_cte_hierarchy_walk",
        "sql_upsert_merge_conflict_gate", "sql_table_bloat_autovacuum_gauge", "sql_lock_wait_queue_chain",
        "sql_gap_nextkey_phantom_shield", "sql_isolation_serializable_ssi", "sql_row_level_security_policy",
        "sql_partial_filtered_index_gate", "sql_index_only_visibility_map", "sql_toast_oversized_column_store",
        "sql_prepared_stmt_plan_cache", "sql_explain_analyze_buffer_tree", "sql_star_vs_snowflake_schema_map",
        "sql_slow_changing_dim_scd2", "sql_temporal_range_exclusion_lock", "sql_logical_replication_slot_bus",
        "sql_parallel_seq_scan_workers", "sql_jsonb_path_gin_lookup", "sql_window_lead_lag_diff",
        "sql_pivot_unpivot_cross_tab",
    ),
    # 2. Python & Language Runtime Internals (45)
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
        "py_fastapi_asgi_uvicorn_workers", "py_celery_worker_broker_queue", "py_uv_resolver_wheel_cache",
        "py_pydantic_v2_rust_validator", "py_polars_lazy_query_optimizer", "py_cython_c_extension_bridge",
        "py_asyncio_taskgroup_cancel_tree", "py_contextvars_async_isolation", "py_protocol_duck_typing_gate",
        "py_pytest_fixture_dependency_dag", "py_typing_generics_variance_tree", "py_itertools_streaming_chain",
        "py_argparse_click_cli_pipeline", "py_sqlalchemy_session_unit_of_work", "py_traceback_exception_group_stack",
        "py_pickle_vs_json_security_wall", "py_mmap_zero_copy_file_slice", "py_memoryview_buffer_slice",
        "py_profiler_cprofile_flamegraph",
    ),
    # 3. AI, LLMs, RAG & Agentic Systems (60)
    "ai": (
        "ai_token_prism", "ai_rag_funnel", "ai_react_agent_orbit",
        "ai_attention_heatmap_matrix", "ai_kv_cache_sliding_shelf", "ai_embedding_vector_constellation",
        "ai_lora_adapter_ribbon", "ai_moe_router_switchboard", "ai_hallucination_grounded_shield",
        "ai_multi_agent_supervisor_mesh", "ai_mcp_tool_protocol_bus", "ai_context_window_compactor",
        "ai_speculative_decoding_draft", "ai_hybrid_bm25_vector_rrf", "ai_structured_json_constrained_fsm",
        "ai_semantic_cache_hit_gate", "ai_prompt_injection_sandbox_wall", "ai_long_context_rope_scaling",
        "ai_graph_rag_knowledge_mesh", "ai_eval_judge_rubric_scorer", "ui_agent_trace_inspector",
        "ai_rag_icon_pipeline", "ai_claude_code_agent_workflow", "ai_agentic_memory_tiers",
        "ai_tool_retry_reflection_loop", "ai_vision_multimodal_encoder", "ai_streaming_sse_token_flow",
        "ai_guardrail_pii_redactor", "ai_agent_handoff_protocol", "ai_function_calling_schema",
        "ai_reranker_cross_encoder", "ai_context_caching_prefix",
        "ai_beam_search_vs_top_p_sampling", "ai_paged_attention_vllm_blocks", "ai_continuous_batching_scheduler",
        "ai_hnsw_vector_graph_layers", "ai_ivf_pq_quantized_centroids", "ai_parent_doc_retriever_tree",
        "ai_hyde_hypothetical_query_pipe", "ai_self_rag_critic_reflection", "ai_crag_web_fallback_router",
        "ai_agent_tree_of_thoughts_bfs", "ai_plan_and_execute_dag", "ai_parallel_tool_fanout_join",
        "ai_human_in_loop_approval_gate", "ai_voice_vad_stt_llm_tts_pipe", "ai_realtime_duplex_audio_stream",
        "ai_diffusion_unet_denoise_steps", "ai_latent_space_vae_decoder", "ai_synthetic_data_teacher_student",
        "ai_distillation_logits_transfer", "ai_reasoning_chain_verify_step", "ai_code_sandbox_exec_isolator",
        "ai_browser_dom_action_grounding", "ai_ocr_layout_chunker_pipeline", "ai_colbert_late_interaction_mat",
        "ai_model_router_cost_tiering", "ai_prompt_version_ab_eval_gate", "ai_rl_verifiable_reward_trainer",
        "ai_agent_memory_episodic_graph",
    ),
    # 4. Machine Learning, Deep Learning & MLOps (45)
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
        "ml_xgboost_split_gain_tree", "ml_random_forest_bagging_vote", "ml_k_fold_stratified_cv_grid",
        "ml_pca_svd_dim_reduction", "ml_umap_manifold_projection", "ml_kmeans_centroid_convergence",
        "ml_dbscan_density_clusters", "ml_multi_armed_bandit_ucb", "ml_thompson_sampling_reward",
        "ml_kalman_time_series_filter", "ml_prophet_seasonality_decomp", "ml_layer_norm_vs_rms_norm",
        "ml_mixed_precision_amp_scaler", "ml_fsdp_sharded_optimizer_ring", "ml_triton_dynamic_batch_queue",
        "ml_data_centric_label_audit", "ml_offline_vs_online_feature_skew", "ml_calibration_platt_isotonic",
        "ml_uplift_causal_propensity",
    ),
    # 5. Data Engineering, Spark & Lakehouse (60)
    "de": (
        "de_cdc_wal_stream", "de_partition_pruning", "de_medallion_tiers",
        "de_spark_shuffle_mesh", "de_delta_iceberg_time_travel", "de_bloom_filter_bitarray",
        "de_dag_orchestrator_graph", "de_backpressure_buffer_tank", "de_columnar_parquet_stripes",
        "de_schema_evolution_guard", "de_watermark_late_event_gate", "de_exactly_once_idempotent_sink",
        "de_kafka_consumer_group_rebalance", "de_zorder_clustering_cube", "de_broadcast_vs_sortmerge_join",
        "de_small_files_compactor_binpack", "de_dbt_lineage_contract_mesh", "de_snowpipe_microbatch_ingest",
        "de_lakehouse_entity_er_map", "de_etl_icon_pipeline", "de_elt_modern_icon_flow",
        "de_parquet_columnar_cubes", "de_snowflake_virtual_warehouse", "de_oracle_to_lakehouse_cdc",
        "de_iceberg_hidden_partitioning", "de_flink_stateful_window_agg", "de_spark_aqe_adaptive_join",
        "de_kafka_exactly_once_tx", "de_snowflake_micro_partition", "de_cdc_schema_drift_dlq",
        "de_databricks_photon_vectorized", "de_delta_liquid_clustering_cube", "de_iceberg_compaction_rewrite",
        "de_hudi_mor_vs_cow_merge", "de_duckdb_out_of_core_spill", "de_arrow_flight_zero_copy_rpc",
        "de_dbt_incremental_merge_key", "de_dbt_snapshot_scd_type2", "de_airflow_dynamic_task_map",
        "de_dagster_software_asset_dag", "de_prefect_flow_retry_backoff", "de_great_expectations_gate",
        "de_soda_contract_anomaly_check", "de_spark_skew_salting_buckets", "de_spark_catalyst_plan_opt",
        "de_spark_tungsten_offheap_pool", "de_trino_coordinator_worker_splits", "de_bigquery_slot_capacities",
        "de_redshift_ra3_managed_storage", "de_snowflake_dynamic_tables_dag", "de_snowflake_zero_copy_clone",
        "de_snowflake_search_opt_service", "de_fivetran_connector_sync_loop", "de_airbyte_cdk_stream_catalog",
        "de_debezium_snapshot_then_binlog", "de_olap_star_cube_rollup", "de_olap_bitmap_roaring_index",
        "de_late_arriving_dimension_quarantine", "de_idempotent_date_partition_overwrite", "de_lakehouse_vacuum_retention_sweep",
    ),
    # 6. Cloud, Kubernetes, Serverless & Infra (55)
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
        "cloud_eks_irsa_iam_oidc", "cloud_alb_waf_shield_edge", "cloud_route53_failover_dns",
        "cloud_lambda_snapstart_restore",
        "cloud_k8s_vpa_vertical_sizer", "cloud_karpenter_node_binpack", "cloud_cilium_ebpf_cni_datapath",
        "cloud_istio_mtls_traffic_split", "cloud_k8s_operator_reconcile_loop", "cloud_k8s_network_policy_wall",
        "cloud_aws_privatelink_endpoint", "cloud_aws_step_functions_fsm", "cloud_aws_sqs_sns_fanout_dlq",
        "cloud_aws_eventbridge_bus_rules", "cloud_aws_dynamodb_gsi_partition", "cloud_aws_aurora_storage_quorum",
        "cloud_aws_s3_intelligent_tier", "cloud_gcp_cloud_run_concurrency", "cloud_gcp_spanner_truetime_lock",
        "cloud_azure_aks_managed_identity", "cloud_azure_frontdoor_anycast", "cloud_cloudflare_r2_egress_zero",
        "cloud_terraform_drift_reconcile", "cloud_pulumi_typed_iac_graph", "cloud_crossplane_control_plane",
        "cloud_finops_spot_savings_plan", "cloud_dr_rpo_rto_pilot_light", "cloud_serverless_provisioned_warm",
        "cloud_container_rootless_seccomp",
    ),
    # 7. System Design, Caching, Queues & Distributed (50)
    "system": (
        "sys_circuit_breaker", "sys_rate_limiter", "sys_consistent_hash_ring",
        "sys_cdn_cache_hit_shield", "sys_load_balancer_health_mesh", "sys_dlq_quarantine_chute",
        "sys_cap_theorem_triangle", "sys_write_through_vs_behind_cache", "sys_raft_leader_election_quorum",
        "sys_two_phase_saga_orchestrator", "sys_bloom_read_repair_ring", "sys_outbox_pattern_relay",
        "sys_token_bucket_leaky_valve", "sys_idempotency_key_vault", "sys_cache_stampede_singleflight",
        "sys_vector_clock_conflict_merge", "sys_snowflake_64bit_id_forge", "sys_crdt_gossip_convergence",
        "arch_microservice_boundary_map", "sys_quadtree_geo_sharding", "sys_merkle_tree_anti_entropy",
        "sys_gossip_failure_detector", "sys_write_ahead_log_compaction", "sys_read_your_writes_sticky",
        "sys_consistent_ring_vnodes", "sys_geohash_proximity_grid", "sys_leaky_bucket_smoothing",
        "sys_leader_lease_fencing_token",
        "sys_pacelc_latency_tradeoff", "sys_lsm_memtable_sstable_levels", "sys_sstable_compaction_tiered",
        "sys_two_phase_commit_coord", "sys_choreography_vs_orchestration", "sys_saga_compensating_tx",
        "sys_redis_resp_pipelining", "sys_redis_cluster_hash_slots", "sys_memcached_slab_allocator",
        "sys_write_around_cache_miss", "sys_negative_caching_shield", "sys_probabilistic_count_min_sketch",
        "sys_hyperloglog_cardinality", "sys_crdt_lww_element_set", "sys_paxos_prepare_promise_quorum",
        "sys_distributed_lock_redlock", "sys_zookeeper_ephemeral_znode", "sys_backpressure_load_shedding",
        "sys_adaptive_concurrency_limit", "sys_request_hedging_tail_cut", "sys_cell_based_bulkhead_arch",
        "sys_multi_tenant_noisy_neighbor",
    ),
    # 8. Algorithms, Data Structures & Complexity (45)
    "algo": (
        "algo_two_pointer_pincer", "algo_dp_memo_grid", "algo_bfs_dfs_wavefront",
        "algo_sliding_window_bracket", "algo_binary_search_halving", "algo_monotonic_stack_bars",
        "algo_trie_prefix_cascade", "algo_union_find_disjoint_islands", "algo_heap_priority_sift",
        "algo_topological_kahn_sort", "algo_backtracking_pruning_tree", "algo_lru_cache_dll_hashmap",
        "algo_dijkstra_shortest_relax", "algo_segment_tree_range_query", "algo_fast_slow_cycle_floyd",
        "algo_kmp_lps_prefix_jump", "algo_bitmask_subset_xor", "algo_merge_intervals_sweep_line",
        "algo_branch_flowchart", "algo_fenwick_bit_prefix", "algo_bellman_ford_negative_edge",
        "algo_kadane_max_subarray", "algo_a_star_heuristic_grid", "algo_reservoir_sampling_stream",
        "algo_lfu_freq_bucket_list", "algo_monotonic_deque_window", "algo_rabin_karp_rolling_hash",
        "algo_z_algorithm_pattern_match", "algo_manacher_palindrome_mirror", "algo_suffix_array_lcp_search",
        "algo_tarjan_scc_bridges", "algo_kosaraju_two_pass_dfs", "algo_kruskal_mst_union_edge",
        "algo_prim_mst_priority_cut", "algo_floyd_warshall_all_pairs", "algo_dinic_max_flow_level",
        "algo_bipartite_hopcroft_karp", "algo_digit_dp_state_machine", "algo_bitmask_tsp_hamiltonian",
        "algo_knapsack_1d_space_opt", "algo_lis_patience_binary_search", "algo_quickselect_kth_partition",
        "algo_skip_list_prob_towers", "algo_b_plus_tree_leaf_chain", "algo_rope_data_structure_edits",
    ),
    # 9. Cyber Security, Zero-Trust & Auth (45)
    "security": (
        "sec_zero_trust_jwt_gateway", "sec_tls_handshake_key_exchange", "sec_sql_injection_param_shield",
        "sec_oauth2_pkce_token_flow", "sec_ddos_waf_scrubbing_wall", "sec_cors_preflight_inspector",
        "sec_mtls_cert_chain_verify", "sec_secret_vault_dynamic_lease",
        "sec_xss_csp_sanitizer_gate", "sec_csrf_samesite_token_guard", "sec_passkey_webauthn_challenge",
        "sec_sbom_supply_chain_attestation", "sec_kms_envelope_encryption_box", "sec_ssrf_egress_allowlist_wall",
        "sec_jwt_rotation_jwks_endpoint", "sec_opa_policy_decision_engine", "sec_api_key_hmac_nonce_guard",
        "sec_iam_cross_account_assume_role", "sec_container_image_cosign_verify", "sec_runtime_falco_syscall_alert",
        "sec_spiffe_spiffe_id_svid", "sec_kms_key_rotation_envelope", "sec_rbac_vs_abac_matrix",
        "sec_waf_owasp_top10_shield",
        "sec_oidc_id_vs_access_token", "sec_saml_sso_assertion_flow", "sec_argon2id_password_hashing",
        "sec_aes_gcm_authenticated_enc", "sec_ecdh_forward_secrecy_key", "sec_hsm_hardware_root_trust",
        "sec_shamir_secret_sharing", "sec_certificate_transparency_log", "sec_acme_auto_cert_renewal",
        "sec_siem_log_correlation_rule", "sec_soar_automated_containment", "sec_dlp_sensitive_data_redact",
        "sec_ransomware_immutable_backup", "sec_idor_object_ownership_check", "sec_xxe_xml_parser_disable",
        "sec_prototype_pollution_guard", "sec_rate_limit_credential_stuff", "sec_slsa_provenance_build_gate",
        "sec_sigstore_rekor_transparency", "sec_ebpf_tetragon_enforcement", "sec_devsecops_sast_dast_sca",
    ),
    # 10. Frontend, Browser Engine & React Internals (42)
    "frontend": (
        "fe_critical_render_path_dom_cssom", "fe_react_fiber_reconciliation_tree", "fe_event_loop_microtask_macrotask",
        "fe_virtual_dom_diff_patch", "fe_hydration_ssr_streaming_chunks", "fe_web_worker_offload_channel",
        "fe_debounce_vs_throttle_timeline", "fe_service_worker_offline_cache", "fe_gpu_compositor_transform_layer",
        "fe_code_splitting_lazy_bundle", "fe_intersection_observer_viewport", "fe_optimistic_ui_rollback_queue",
        "fe_shadow_dom_encapsulation_shell", "fe_core_web_vitals_lcp_inp_cls",
        "fe_rsc_server_vs_client_boundary", "fe_zustand_atomic_selector_store", "fe_tanstack_query_stale_cache",
        "fe_indexeddb_local_first_sync", "fe_view_transitions_morph_frame", "fe_signal_fine_grained_reactivity",
        "fe_react_compiler_memoize", "fe_suspense_streaming_boundary", "fe_wasm_canvas_offscreen",
        "fe_csp_nonce_script_guard",
        "fe_nextjs_isr_revalidate_tag", "fe_nextjs_ppr_partial_prerender", "fe_layout_reflow_vs_composite",
        "fe_speculation_rules_prefetch", "fe_bfcache_back_forward_restore", "fe_worklet_paint_audio_thread",
        "fe_virtual_scroll_windowing_list", "fe_drag_drop_pointer_events", "fe_a11y_aria_focus_trap_tree",
        "fe_i18n_icu_locale_bundle", "fe_tailwind_jit_purge_css", "fe_css_container_queries_grid",
        "fe_microfrontend_module_federation", "fe_shared_worker_multi_tab_bus", "fe_broadcast_channel_sync",
        "fe_webgpu_compute_shader_pipe", "fe_vite_esm_hmr_graph", "fe_tree_shaking_dead_code_prune",
    ),
    # 11. Backend APIs, Protocols & Microservices (42)
    "backend_api": (
        "api_rest_vs_graphql_vs_grpc_hub", "api_grpc_protobuf_http2_mux", "api_websocket_full_duplex_pipe",
        "api_sse_server_push_stream", "api_webhook_hmac_retry_backoff", "api_graphql_dataloader_batch",
        "api_bff_gateway_aggregator", "api_cursor_vs_offset_pagination", "api_etag_conditional_304_cache",
        "api_cqrs_command_query_split", "api_event_sourcing_append_log", "api_schema_registry_avro_contract",
        "api_bulkhead_threadpool_isolator", "api_timeout_budget_deadline_chain",
        "api_rate_limit_sliding_counter", "api_idempotent_stripe_retry_key", "api_long_poll_vs_ws_vs_sse",
        "api_openapi_contract_first_gen", "api_grpc_bidirectional_stream", "api_gateway_canary_shadow_tap",
        "api_rest_hateoas_hal_links", "api_graphql_persisted_queries", "api_grpc_health_probe_watch",
        "api_webhook_exponential_jitter",
        "api_http3_quic_0rtt_mux", "api_graphql_federation_subgraph", "api_trpc_end_to_end_typesafety",
        "api_asyncapi_event_driven_spec", "api_protobuf_backward_compat", "api_content_negotiation_accept",
        "api_compression_zstd_brotli", "api_multitenant_tenant_resolver", "api_outbox_cdc_event_bus",
        "api_distributed_trace_w3c_ctx", "api_circuit_breaker_envoy_retry", "api_dark_launch_feature_flag",
        "api_api_versioning_header_uri", "api_file_upload_multipart_s3", "api_signed_url_short_ttl",
        "api_json_rpc_batch_pipeline", "api_sidecar_envoy_ratelimit", "api_soap_xml_to_rest_adapter",
    ),
    # 12. Observability, SRE & Incident Reliability (40)
    "sre": (
        "sre_opentelemetry_trace_spans", "sre_slo_error_budget_burn_gauge", "sre_prometheus_pull_scrape_ring",
        "sre_ebpf_kernel_uprobe_xray", "sre_chaos_fault_injection_sandbox", "sre_canary_automated_rollback",
        "sre_log_structured_correlation_id", "sre_red_golden_signals_hud", "sre_alert_fatigue_dedup_funnel",
        "sre_blameless_postmortem_timeline", "sre_incident_triage_flowchart",
        "sre_pager_escalation_oncall_ring", "sre_distributed_tail_sampling", "sre_flamegraph_cpu_hotspot",
        "sre_synthetic_probe_uptime_mesh", "sre_saturation_queue_depth_alarm", "sre_graceful_shutdown_sigterm",
        "sre_runbook_auto_remediation",
        "sre_ebpf_xdp_packet_trace", "sre_multiwindow_burn_alert", "sre_runbook_gitops_rollback",
        "sre_golden_signals_latency_sat",
        "sre_use_method_cpu_mem_disk", "sre_histogram_hdr_p99_buckets", "sre_prometheus_remote_write",
        "sre_thanos_mimir_longterm_store", "sre_loki_label_index_chunks", "sre_clickhouse_log_analytics",
        "sre_pyroscope_continuous_prof", "sre_otel_collector_pipeline", "sre_k8s_liveness_readiness_probe",
        "sre_pdb_pod_disruption_budget", "sre_gameday_failover_drill", "sre_toil_automation_ratio",
        "sre_mttr_mttd_incident_funnel", "sre_dependency_blast_radius_map", "sre_statuspage_incident_comm",
        "sre_capacity_forecast_headroom", "sre_memory_leak_heap_snapshot", "sre_thread_dump_deadlock_inspect",
    ),
    # 13. OS, Hardware, Memory & Concurrency (36)
    "os_hw": (
        "os_cpu_l1_l2_ram_cache_hierarchy", "os_virtual_memory_tlb_pagetable", "os_zero_copy_sendfile_dma",
        "os_epoll_io_multiplex_reactor", "os_mutex_vs_rwlock_vs_spinlock", "os_cas_lockfree_atomic_ring",
        "os_thread_vs_green_fiber_switch", "os_nvme_ssd_io_queue_depth", "os_mmap_shared_memory_region",
        "os_simd_vectorized_avx_lanes", "os_fork_cow_copy_on_write", "os_false_sharing_cacheline_pad",
        "os_io_uring_submission_ring", "os_numa_node_memory_locality", "os_context_switch_register_spill",
        "os_branch_predictor_pipeline_flush", "os_page_fault_minor_vs_major", "os_syscall_user_kernel_trap",
        "os_cfs_vruntime_scheduler_tree", "os_linux_cgroups_v2_throttle", "os_namespaces_pid_net_mount",
        "os_seccomp_bpf_syscall_filter", "os_jemalloc_arena_thread_cache", "os_arena_bump_allocator_pool",
        "os_stack_canary_aslr_nx_shield", "os_interrupt_irq_bottom_half", "os_pcie_dma_ring_descriptor",
        "os_gpu_warps_simt_occupancy", "os_gpu_hbm_vs_shared_sram", "os_nvlink_allreduce_topology",
        "os_ssd_wear_leveling_ftl_gc", "os_ext4_journaling_inode_tree", "os_zfs_copy_on_write_merkle",
        "os_futex_userspace_fast_lock", "os_rcu_read_copy_update_grace", "os_hugepages_2mb_tlb_miss",
    ),
    # 14. SAP, ERP & Enterprise Architecture (36)
    "sap_erp": (
        "sap_3tier_enterprise_stack", "sap_hana_columnar_inmemory", "sap_abap_dispatcher_workprocess",
        "sap_idoc_edi_async_bus", "sap_rfc_bapi_sync_bridge", "sap_odata_gateway_fiori_ui",
        "sap_btp_cloud_extension_mesh", "sap_s4hana_universal_journal_acdoca", "sap_cds_view_pushdown_engine",
        "sap_slt_real_time_replication", "sap_cpi_integration_iflow", "sap_bw4hana_adso_pipeline",
        "sap_datasphere_semantic_layer", "sap_events_mesh_publish_subscribe", "sap_fiori_launchpad_tile_rbac",
        "sap_abap_internal_table_hash", "sap_lock_object_enqueue_server", "sap_transport_tms_dev_qa_prod",
        "sap_bg_rfc_queue_scheduler", "sap_clean_core_side_by_side",
        "sap_rap_restful_abap_behavior", "sap_cap_nodejs_java_btp_app", "sap_hana_delta_merge_main",
        "sap_hana_partition_hash_range", "sap_mm_p2p_procure_to_pay_flow", "sap_sd_o2c_order_to_cash_flow",
        "sap_fi_co_gl_posting_reconcile", "sap_ewm_warehouse_task_queue", "sap_ariba_procurement_cxml",
        "sap_successfactors_odata_sync", "sap_grc_access_control_sod", "sap_solution_manager_chaRm",
        "sap_cloud_alm_monitoring", "sap_build_process_automation", "sap_abap_amdp_sqlscript_hana",
        "sap_basis_kernel_memory_pipes",
    ),
    # 15. Brand AI & Cloud Ecosystem Workflows (32)
    "brand_eco": (
        "brand_ai_cloud_ecosystem_grid", "eco_claude_vs_chatgpt_vs_gemini_hub", "eco_claude_code_mcp_loop",
        "eco_cursor_antigravity_agent_ide", "eco_aws_to_snowflake_sync_bus", "eco_gcp_bigquery_vertex_flow",
        "eco_oracle_to_postgres_migration", "eco_github_actions_docker_eks", "eco_databricks_unity_catalog_mesh",
        "eco_openai_realtime_webrtc_pipe", "eco_gemini_context_cache_flow", "eco_langgraph_supervisor_nodes",
        "eco_ray_distributed_gpu_cluster", "eco_trino_federated_query_engine", "eco_confluent_kafka_schema_mesh",
        "eco_terraform_aws_gcp_multicloud", "eco_cloudflare_workers_d1_edge", "eco_redis_streams_consumer_mesh",
        "eco_vercel_nextjs_edge_kv", "eco_supabase_postgres_auth_rls", "eco_stripe_webhook_ledger_sync",
        "eco_temporal_durable_workflow", "eco_clickhouse_kafka_sink_pipe", "eco_qdrant_hybrid_rag_cluster",
        "eco_modal_serverless_gpu_jobs", "eco_huggingface_safetensors_hub", "eco_ollama_local_gguf_runner",
        "eco_grafana_otel_tempo_loki", "eco_sentry_sourcemap_trace_link", "eco_elastic_kibana_ingest_pipe",
        "eco_dbt_snowflake_airflow_stack", "eco_sap_btp_snowflake_federation",
    ),
    # 16. Testing, QA & Verification Engineering (32)
    "testing_qa": (
        "qa_test_pyramid_unit_int_e2e", "qa_contract_testing_pact_broker", "qa_playwright_deterministic_dom",
        "qa_property_based_fuzz_generator", "qa_mutation_testing_kill_score", "qa_load_test_k6_ramp_curve",
        "qa_flaky_test_quarantine_gate", "qa_snapshot_visual_pixel_diff", "qa_mock_vs_stub_vs_fake_matrix",
        "qa_canary_shadow_traffic_diff", "qa_chaos_monkey_resilience_check", "qa_coverage_branch_vs_line",
        "qa_ci_parallel_shard_runner", "qa_synthetic_data_factory_seed", "qa_regression_bisect_binary",
        "qa_quality_gate_auto_heal_loop", "qa_bdd_gherkin_acceptance", "qa_chaos_network_partition_test",
        "qa_testcontainers_ephemeral_db", "qa_wiremock_http_fault_stub", "qa_locust_distributed_swarm",
        "qa_accessibility_axe_wcag_scan", "qa_lighthouse_ci_budget_gate", "qa_api_schema_fuzz_schemathesis",
        "qa_llm_eval_golden_dataset", "qa_rag_faithfulness_eval_grid", "qa_security_pentest_burp_flow",
        "qa_soak_endurance_memory_leak", "qa_spike_burst_autoscale_test", "qa_blue_green_smoke_verifier",
        "qa_visual_regression_percy_diff", "qa_ci_flaky_retry_quarantine",
    ),
    # 17. Mobile, Edge & Embedded Systems (30)
    "mobile_edge": (
        "mob_react_native_jsi_bridge", "mob_flutter_impeller_render_tree", "mob_offline_sqlite_crdt_sync",
        "mob_push_notification_apns_fcm", "mob_deep_link_universal_router", "mob_app_cold_launch_waterfall",
        "mob_background_workmanager_battery", "mob_certificate_pinning_tls_guard", "mob_webrtc_stun_turn_p2p",
        "mob_graphql_normalized_apollo", "mob_ota_bundle_delta_update", "mob_frame_drop_jank_profiler",
        "mob_wasm_edge_worker_sandbox", "mob_iot_mqtt_broker_qos_levels", "mob_ble_gatt_packet_exchange",
        "mob_edge_cdn_kv_replication",
        "mob_swiftui_state_diff_graph", "mob_jetpack_compose_recompose", "mob_kotlin_coroutines_dispatcher",
        "mob_swift_actor_concurrency", "mob_coreml_tflite_on_device", "mob_biometric_secure_enclave_key",
        "mob_adaptive_bitrate_hls_dash", "mob_image_cache_disk_lru_pool", "mob_paging3_infinite_scroll",
        "mob_app_bundle_r8_shrink_tree", "mob_crashlytics_symbolication_map", "mob_geofencing_battery_wake",
        "mob_nfc_hce_emv_tap_pay", "mob_edge_sqlite_turso_replica",
    ),
    # 18. Universal Cross-Domain Studio Modes (20)
    "universal": (
        "code_telemetry_hud", "sys_3am_outage_radar", "logic_before_after_race",
        "quiz_mascot_verdict", "arch_cheat_blueprint_board", "scenario_incident_postmortem_timeline",
        "uni_tradeoff_matrix_quadrant", "uni_decision_flowchart_router", "logic_decision_flowchart",
        "ui_terminal_cli_runner", "ui_diff_before_after_panel", "ui_focus_callout_spotlight",
        "uni_lifecycle_state_machine", "uni_dependency_impact_graph", "uni_cost_latency_pareto",
        "uni_before_after_architecture", "uni_checklist_prod_readiness", "uni_myth_vs_reality_split",
        "uni_scale_milestone_ladder", "uni_root_cause_5_whys_tree",
    ),
    # 19. DevOps, GitOps & Software Supply Chain (42)
    "devops_cicd": (
        "devops_git_dag_commit_tree", "devops_git_rebase_vs_merge_flow", "devops_monorepo_affected_graph",
        "devops_bazel_remote_cache_cas", "devops_github_actions_matrix_fan", "devops_docker_multistage_layer",
        "devops_buildkit_cache_mount_pipe", "devops_container_distroless_slim", "devops_argocd_gitops_sync_loop",
        "devops_flux_reconcile_helm_diff", "devops_argo_rollouts_canary_step", "devops_feature_flag_trunk_dev",
        "devops_dora_four_keys_hud", "devops_pr_ephemeral_preview_env", "devops_renovate_dep_bot_flow",
        "devops_nexus_artifactory_proxy", "devops_packer_golden_ami_bake", "devops_ansible_idempotent_play",
        "devops_terraform_plan_apply_lock", "devops_terragrunt_dry_hierarchy", "devops_vault_agent_injector",
        "devops_external_secrets_sync", "devops_cert_manager_dns01_loop", "devops_harbor_trivy_vuln_gate",
        "devops_sonarqube_quality_gate", "devops_release_please_semver_tag", "devops_rollback_digest_pinning",
        "devops_blue_green_dns_cutover", "devops_shadow_mirror_traffic", "devops_self_hosted_runner_pool",
        "devops_nix_reproducible_store", "devops_dagger_pipeline_as_code", "devops_devbox_devcontainer_spec",
        "devops_backstage_developer_portal", "devops_golden_path_template_cli", "devops_env_promotion_dev_prod",
        "devops_zero_downtime_db_migrate", "devops_expand_contract_schema", "devops_post_deploy_synth_verify",
        "devops_incident_auto_revert_pr", "devops_artifact_attest_slsa3", "devops_cache_key_lockfile_hash",
    ),
    # 20. Blockchain, Web3 & Cryptography (34)
    "blockchain_web3": (
        "web3_merkle_patricia_state_trie", "web3_utxo_vs_account_ledger", "web3_evm_stack_opcode_gas",
        "web3_eip1559_base_priority_fee", "web3_mempool_mev_searcher_flow", "web3_pos_slashing_finality",
        "web3_bft_tendermint_consensus", "web3_optimistic_rollup_fraud_proof", "web3_zk_rollup_snark_verifier",
        "web3_stark_polynomial_commit", "web3_data_availability_eip4844", "web3_cross_chain_bridge_relayer",
        "web3_erc20_erc721_erc1155_hub", "web3_account_abstraction_erc4337", "web3_multisig_gnosis_threshold",
        "web3_reentrancy_cei_guard", "web3_flash_loan_atomic_arb", "web3_amm_constant_product_curve",
        "web3_uniswap_v3_concentrated_liq", "web3_oracle_chainlink_twap_feed", "web3_ipfs_cid_content_dht",
        "web3_zero_knowledge_circom_gate", "web3_mpc_tss_key_shards", "web3_ecdsa_secp256k1_sig_verify",
        "web3_bls_signature_aggregation", "web3_proxy_uups_upgrade_pattern", "web3_diamond_facet_storage_slot",
        "web3_event_log_bloom_topic_idx", "web3_thegraph_subgraph_indexer", "web3_rpc_node_archive_pruned",
        "web3_state_channel_offchain_tx", "web3_lightning_htlc_payment_hop", "web3_governance_timelock_dao",
        "web3_verifiable_random_vrf_rng",
    ),
    # 21. FinTech, Core Banking (BFSI) & Payments (42)
    "fintech_bfsi": (
        "bfsi_double_entry_ledger_atomic", "bfsi_upi_switch_npci_routing", "bfsi_iso8583_card_auth_switch",
        "bfsi_iso20022_xml_payment_bus", "bfsi_hsm_pin_block_encryption", "bfsi_pci_dss_card_vault_token",
        "bfsi_3ds2_emv_challenge_flow", "bfsi_idempotent_payment_intent", "bfsi_sod_bod_eod_batch_cycle",
        "bfsi_three_way_recon_psp_bank", "bfsi_realtime_fraud_feature_score", "bfsi_aml_kyc_sanctions_screen",
        "bfsi_velocity_rule_sliding_win", "bfsi_chargeback_dispute_workflow", "bfsi_settlement_t_plus_1_clearing",
        "bfsi_nostro_vostro_fx_liquidity", "bfsi_escrow_split_payout_engine", "bfsi_ach_neft_rtgs_imps_hub",
        "bfsi_cbs_active_active_dr_sync", "bfsi_optimistic_balance_lock", "bfsi_saga_wallet_debit_credit",
        "bfsi_webhook_delivery_guarantee", "bfsi_audit_trail_immutable_log", "bfsi_rate_limiter_merchant_tier",
        "bfsi_subscription_billing_dunning", "bfsi_proration_invoice_calc", "bfsi_fx_quote_lock_ttl_cache",
        "bfsi_risk_underwriting_scorecard", "bfsi_open_banking_aa_consent", "bfsi_mandate_autopay_scheduler",
        "bfsi_card_network_visa_mc_flow", "bfsi_pos_terminal_tlv_emv_flow", "bfsi_virtual_account_routing",
        "bfsi_split_ledger_commission", "bfsi_gl_subledger_rollup_sync", "bfsi_npa_loan_dpd_bucket_engine",
        "bfsi_interest_accrual_daily_job", "bfsi_tax_tds_gst_deduct_engine", "bfsi_reconciliation_break_queue",
        "bfsi_pci_network_cde_isolation", "bfsi_swift_mt103_pacs008_bridge", "bfsi_realtime_balance_cache_sync",
    ),
    # 22. Real-Time Streaming & Event Platforms (42)
    "streaming_rt": (
        "rt_kafka_kraft_quorum_log", "rt_kafka_partition_offset_index", "rt_kafka_isr_min_ack_all_gate",
        "rt_kafka_consumer_rebalance_coop", "rt_kafka_zero_copy_sendfile", "rt_kafka_log_compaction_tombstone",
        "rt_kafka_streams_ktable_kstream", "rt_flink_tumbling_sliding_win", "rt_flink_session_gap_window",
        "rt_flink_watermark_out_of_order", "rt_flink_chandy_lamport_chkpt", "rt_flink_rocksdb_state_backend",
        "rt_flink_cep_pattern_detector", "rt_pulsar_bookkeeper_tiered_log", "rt_nats_jetstream_subject_tree",
        "rt_rabbitmq_exchange_routing_key", "rt_redis_streams_xreadgroup_ack", "rt_clickhouse_mergetree_parts",
        "rt_clickhouse_materialized_agg", "rt_druid_realtime_segment_handoff", "rt_pinot_upsert_partition_idx",
        "rt_debezium_outbox_smt_router", "rt_schema_registry_protobuf_evol", "rt_dead_letter_retry_topic_hop",
        "rt_backpressure_credit_flow_ctrl", "rt_event_time_vs_processing_time", "rt_side_output_late_data_sink",
        "rt_temporal_stream_table_join", "rt_interval_join_bounded_cache", "rt_exactly_once_2pc_sink_commit",
        "rt_websockets_fanout_pubsub", "rt_mqtt_broker_retained_topic", "rt_kinesis_shard_split_merge",
        "rt_redpanda_thread_per_core_io", "rt_ksqldb_continuous_push_query", "rt_risingwave_streaming_mv_dag",
        "rt_bytewax_python_dataflow_pipe", "rt_vector_dev_log_router_sink", "rt_fluentbit_tail_parser_buffer",
        "rt_sse_realtime_dashboard_feed", "rt_change_streams_mongo_oplog", "rt_cdc_snapshot_lockless_chunk",
    ),
    # 23. Data Governance, Mesh & Security Contracts (36)
    "data_gov_mesh": (
        "gov_data_mesh_domain_ownership", "gov_federated_computational_policy", "gov_data_product_ports_contract",
        "gov_openlineage_column_lineage", "gov_unity_catalog_3level_ns", "gov_pii_classification_auto_tag",
        "gov_dynamic_data_masking_role", "gov_row_level_filter_entitlement", "gov_k_anonymity_differential_priv",
        "gov_gdpr_right_to_erasure_pipe", "gov_schema_contract_ci_breaking", "gov_sla_freshness_completeness",
        "gov_data_catalog_glossary_map", "gov_impact_analysis_downstream", "gov_retention_ttl_purge_policy",
        "gov_audit_access_query_history", "gov_clean_room_privacy_join", "gov_synthetic_pii_mirror_vault",
        "gov_iceberg_branch_tag_audit", "gov_dbt_exposures_bi_trust", "gov_steward_approval_workflow",
        "gov_domain_interop_global_id", "gov_zero_trust_data_egress", "gov_cost_chargeback_by_domain",
        "gov_metadata_lake_entity_graph", "gov_quality_quarantine_branch", "gov_write_audit_publish_wap",
        "gov_data_sharing_delta_clean", "gov_cross_cloud_policy_sync", "gov_rbac_abac_tag_mask_matrix",
        "gov_lineage_root_cause_trace", "gov_schema_registry_compat_lock", "gov_pii_tokenizer_vault_bridge",
        "gov_observability_volume_schema", "gov_regulatory_sox_basel_trail", "gov_ai_training_data_consent",
    ),
    # 24. Deep Networking, DNS, TCP/QUIC & CDN (42)
    "networking": (
        "net_dns_recursive_authoritative", "net_dnssec_rrsig_trust_chain", "net_bgp_anycast_as_path_route",
        "net_tcp_3way_handshake_syn_ack", "net_tcp_bbr_vs_cubic_congestion", "net_tcp_head_of_line_blocking",
        "net_http2_stream_multiplexing", "net_http3_quic_udp_0rtt", "net_tls13_1rtt_key_schedule",
        "net_arp_mac_l2_switch_table", "net_ip_cidr_subnet_nat_gateway", "net_cgnat_port_mapping_table",
        "net_l4_dsr_vs_l7_reverse_proxy", "net_consistent_maglev_lb_hash", "net_envoy_xds_dynamic_config",
        "net_vpn_wireguard_noise_tunnel", "net_ipsec_esp_ikev2_tunnel", "net_sdn_vxlan_overlay_encap",
        "net_ebpf_xdp_ddos_drop_nic", "net_cdn_edge_pop_cache_shield", "net_websocket_upgrade_101_frame",
        "net_webrtc_ice_stun_turn_relay", "net_mtu_mss_fragmentation_pmtu", "net_keepalive_connection_reuse",
        "net_socket_backlog_syn_cookie", "net_time_wait_ephemeral_port", "net_reverse_dns_ptr_spf_dkim",
        "net_doh_dot_encrypted_dns", "net_ipv6_slaac_dual_stack_happy", "net_traceroute_ttl_icmp_hops",
        "net_ecmp_equal_cost_multipath", "net_vlan_8021q_trunk_tagging", "net_nat_traversal_hole_punching",
        "net_mpls_label_switch_path", "net_sctp_multihomed_stream", "net_sct_ntp_ptp_clock_sync",
        "net_proxy_protocol_client_ip", "net_cors_options_preflight_hop", "net_gslb_geo_latency_dns_route",
        "net_packet_capture_tcpdump_flow", "net_zero_packet_loss_roce_rdma", "net_tailscale_derp_mesh_relay",
    ),
    # 25. Robotics, Autonomous Control & Embedded IoT (37)
    "robotics_iot": (
        "rob_ros2_dds_discovery_pubsub", "rob_ros2_qos_reliability_durability", "rob_sensor_fusion_ekf_kalman",
        "rob_imu_lidar_camera_time_sync", "rob_slam_occupancy_grid_loop", "rob_astar_rrt_star_path_plan",
        "rob_dwa_local_obstacle_avoid", "rob_pid_control_loop_feedback", "rob_mpc_model_predictive_horizon",
        "rob_inverse_kinematics_arm_chain", "rob_tf2_coordinate_frame_tree", "rob_behavior_tree_fallback_seq",
        "rob_finite_state_machine_safety", "rob_gazebo_isaac_sim2real_gap", "rob_vision_yolo_depth_pointcloud",
        "rob_apriltag_fiducial_pose_est", "rob_can_bus_arbitration_frame", "rob_ethercat_realtime_1khz_ring",
        "rob_pwm_esc_motor_closed_loop", "rob_rtos_freertos_priority_preempt", "rob_watchdog_timer_fail_safe",
        "rob_safety_plc_estop_interlock", "rob_fleet_orchestrator_vda5050", "rob_amr_charging_dock_scheduler",
        "rob_drone_px4_mavlink_telemetry", "rob_iot_lora_wan_gateway_hop", "rob_zigbee_thread_matter_mesh",
        "rob_coap_udp_constrained_rest", "rob_edge_tinyml_int8_inference", "rob_ota_ab_partition_rollback",
        "rob_digital_twin_shadow_sync", "rob_edge_ring_buffer_offline", "rob_ble_mesh_beacon_rssi",
        "rob_lidar_voxel_downsample_pipe", "rob_apriltag_camera_calibration", "rob_bms_battery_soc_soh_monitor",
        "rob_gripper_force_torque_control",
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

    if any(k in a for k in ("matrix", "quadrant", "cost_tree", "covering", "composite", "flash_attention", "pagetable", "false_sharing", "pyramid", "brin_vs_gin", "scorecard")):
        topo = "matrix"
    elif any(k in a for k in ("ring", "cycle", "orbit", "wheel", "allreduce", "quorum", "raft", "gossip", "deadlock", "floyd", "rlhf", "escalation", "loop", "reconcile")):
        topo = "ring_cycle"
    elif any(k in a for k in ("handshake", "pkce", "mtls", "cors", "webhook", "websocket", "sse", "rest_vs", "grpc", "etag", "lock", "cas_", "sendfile", "rfc_", "idoc", "webrtc", "mqtt", "ble_", "iso8583", "swift", "quic", "dnssec")):
        topo = "sequence_bus"
    elif any(k in a for k in ("sandbox", "shell", "onion", "layers", "helm", "isolation", "envelope", "cache_hierarchy", "cow", "clean_core", "numa", "distroless", "namespace", "cde_")):
        topo = "concentric"
    elif any(k in a for k in ("vs_", "cold_warm", "slots", "before_after", "pagination", "budget", "burn", "smote", "lcp", "throughput", "latency", "coverage", "jank", "diff", "split")):
        topo = "split_compare"
    elif any(k in a for k in ("shield", "wall", "guard", "gate", "valve", "filter", "injector", "validator", "sanitizer", "allowlist", "pool", "pinning", "quarantine", "redactor", "interlock", "estop", "slashing", "reentrancy")):
        topo = "gate_shield"
    elif any(k in a for k in ("mesh", "supervisor", "bus", "router", "bff", "canary", "multi_region", "scheduler", "epoll", "dbt", "graph_rag", "eco_", "unity_catalog", "trino", "ray_", "federation", "switch", "fleet", "tailscale")):
        topo = "comm_mesh"
    elif any(k in a for k in ("tree", "trie", "mro", "fiber", "vdom", "cascade", "lineage", "backtracking", "segment", "kahn", "union_find", "merkle", "quadtree", "bisect", "dag", "hierarchy")):
        topo = "hierarchy_tree"
    else:
        topo = "isometric_pipe"

    formula_hints = {
        "sql": "Query Plan -> Zero Full-Scan Overhead",
        "python": "CPython Frame -> Deterministic Execution",
        "ai": "Tokens -> Verified Grounded Output",
        "ml": "Loss -> Generalized Optimum",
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
        "devops_cicd": "Immutable Artifacts -> Zero-Downtime Ship",
        "blockchain_web3": "Cryptographic Proof -> Deterministic Consensus",
        "fintech_bfsi": "Double-Entry Invariant -> Zero Leakage",
        "streaming_rt": "Ordered Log -> Bounded Watermark Latency",
        "data_gov_mesh": "Contract + Lineage -> Trusted Data Product",
        "networking": "Low-RTT Anycast -> Zero Packet Loss",
        "robotics_iot": "Real-Time Control Loop -> Fail-Safe Motion",
    }
    prefix = a.split("_")[0]
    p_map = {
        "py": "python", "de": "de", "sec": "security", "fe": "frontend",
        "api": "backend_api", "os": "os_hw", "sys": "system", "sap": "sap_erp",
        "eco": "brand_eco", "qa": "testing_qa", "mob": "mobile_edge", "uni": "universal",
        "devops": "devops_cicd", "web3": "blockchain_web3", "bfsi": "fintech_bfsi",
        "rt": "streaming_rt", "gov": "data_gov_mesh", "net": "networking", "rob": "robotics_iot",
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

