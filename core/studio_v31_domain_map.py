"""
Studio V31 — 110 Morphable 2.5D Cyber Hologram Archetypes across 10 Tech Pillars.

Handles:
  1. Complete 110-archetype catalog organized across 10 Engineering Pillars.
  2. Accurate domain & teaching-style classification (`classify_topic_domain_style`).
  3. Strict domain-affinity filtering so Algorithm/Python/AI/Cloud reels never pull
     irrelevant SQL/off-domain visuals (`allowed_archetypes_for_domain`).
  4. Post-LLM coherence enforcement + topic-derived visual_data synthesis so zero
     generic placeholders ever leak across domains (`enforce_scene_coherence`).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

PILLAR_ARCHETYPES: Dict[str, Tuple[str, ...]] = {
    # 1. SQL & Database Internals (14)
    "sql": (
        "glass_filter_gate",
        "magnetic_buckets",
        "hologram_stack_slabs",
        "dual_laser_xray",
        "sorted_trophy_board",
        "join_magnet_bridge",
        "btree_index_seek",
        "sql_window_sliding_frame",
        "sql_cte_temp_vault",
        "sql_mvcc_snapshot_timeline",
        "sql_acid_vault_commit",
        "sql_sharding_partition_wheel",
        "sql_query_optimizer_cost_tree",
        "sql_deadlock_cycle_detector",
    ),
    # 2. Python & Language Runtime Internals (12)
    "python": (
        "py_stack_heap_towers",
        "py_gil_toll_bridge",
        "py_event_loop_orbit",
        "py_generator_lazy_dispenser",
        "py_decorator_onion_rings",
        "py_dict_hash_buckets",
        "py_gc_refcount_sweep",
        "py_context_manager_airlock",
        "py_async_coro_lanes",
        "py_mro_c3_linearizer",
        "py_descriptor_protocol_valve",
        "py_multiprocessing_ipc_pipes",
    ),
    # 3. AI, LLMs, RAG & Agentic Systems (12)
    "ai": (
        "ai_token_prism",
        "ai_rag_funnel",
        "ai_react_agent_orbit",
        "ai_attention_heatmap_matrix",
        "ai_kv_cache_sliding_shelf",
        "ai_embedding_vector_constellation",
        "ai_lora_adapter_ribbon",
        "ai_moe_router_switchboard",
        "ai_hallucination_grounded_shield",
        "ai_multi_agent_supervisor_mesh",
        "ai_mcp_tool_protocol_bus",
        "ai_context_window_compactor",
    ),
    # 4. Machine Learning, Deep Learning & MLOps (10)
    "ml": (
        "ml_gradient_descent_valley",
        "ml_bias_variance_dartboard",
        "ml_overfit_regularization_damper",
        "ml_feature_store_sync_bridge",
        "ml_drift_detector_radar",
        "ml_roc_auc_threshold_slider",
        "ml_quantization_fp16_int4_press",
        "ml_rlhf_reward_loop",
        "ml_batch_norm_stabilizer",
        "ml_ab_shadow_deployment_split",
    ),
    # 5. Data Engineering, Spark & Lakehouse (12)
    "de": (
        "de_cdc_wal_stream",
        "de_partition_pruning",
        "de_medallion_tiers",
        "de_spark_shuffle_mesh",
        "de_delta_iceberg_time_travel",
        "de_bloom_filter_bitarray",
        "de_dag_orchestrator_graph",
        "de_backpressure_buffer_tank",
        "de_columnar_parquet_stripes",
        "de_schema_evolution_guard",
        "de_watermark_late_event_gate",
        "de_exactly_once_idempotent_sink",
    ),
    # 6. Cloud, Kubernetes, Containers & DevOps (12)
    "cloud": (
        "cloud_k8s_pod_autoscale_hpa",
        "cloud_container_namespace_sandbox",
        "cloud_service_mesh_sidecar",
        "cloud_blue_green_canary_switch",
        "cloud_ci_cd_pipeline_conveyor",
        "cloud_terraform_state_diff_vault",
        "cloud_serverless_cold_warm_start",
        "cloud_vpc_subnet_nat_gateway",
        "cloud_ingress_tls_router",
        "cloud_iam_least_privilege_matrix",
        "cloud_helm_manifest_layers",
        "cloud_observability_traces_logs_metrics",
    ),
    # 7. System Design, Caching, Queues & Distributed Systems (12)
    "system": (
        "sys_circuit_breaker",
        "sys_rate_limiter",
        "sys_consistent_hash_ring",
        "sys_cdn_cache_hit_shield",
        "sys_load_balancer_health_mesh",
        "sys_dlq_quarantine_chute",
        "sys_cap_theorem_triangle",
        "sys_write_through_vs_behind_cache",
        "sys_raft_leader_election_quorum",
        "sys_two_phase_saga_orchestrator",
        "sys_bloom_read_repair_ring",
        "sys_outbox_pattern_relay",
    ),
    # 8. Algorithms, Data Structures & Complexity (12)
    "algo": (
        "algo_two_pointer_pincer",
        "algo_dp_memo_grid",
        "algo_bfs_dfs_wavefront",
        "algo_sliding_window_bracket",
        "algo_binary_search_halving",
        "algo_monotonic_stack_bars",
        "algo_trie_prefix_cascade",
        "algo_union_find_disjoint_islands",
        "algo_heap_priority_sift",
        "algo_topological_kahn_sort",
        "algo_backtracking_pruning_tree",
        "algo_lru_cache_dll_hashmap",
    ),
    # 9. Cyber Security, Zero-Trust & Networking (8)
    "security": (
        "sec_zero_trust_jwt_gateway",
        "sec_tls_handshake_key_exchange",
        "sec_sql_injection_param_shield",
        "sec_oauth2_pkce_token_flow",
        "sec_ddos_waf_scrubbing_wall",
        "sec_cors_preflight_inspector",
        "sec_mtls_cert_chain_verify",
        "sec_secret_vault_dynamic_lease",
    ),
    # 10. Universal Cross-Domain Studio Archetypes (6)
    "universal": (
        "code_telemetry_hud",
        "sys_3am_outage_radar",
        "logic_before_after_race",
        "quiz_mascot_verdict",
        "arch_cheat_blueprint_board",
        "scenario_incident_postmortem_timeline",
    ),
}

ALL_V31_ARCHETYPES: Tuple[str, ...] = tuple(
    arch for group in PILLAR_ARCHETYPES.values() for arch in group
)

# Visual archetypes that can morph cleanly across any technical topic
CROSS_DOMAIN_VISUALS: Tuple[str, ...] = (
    "glass_filter_gate",
    "magnetic_buckets",
    "hologram_stack_slabs",
    "dual_laser_xray",
    "sorted_trophy_board",
    "code_telemetry_hud",
    "logic_before_after_race",
    "quiz_mascot_verdict",
    "arch_cheat_blueprint_board",
    "sys_3am_outage_radar",
    "scenario_incident_postmortem_timeline",
)

_ARCH_TO_PILLAR: Dict[str, str] = {
    arch: pillar for pillar, group in PILLAR_ARCHETYPES.items() for arch in group
}

# Domain -> neighbor pillars permitted without breaking topic fidelity
DOMAIN_COMPATIBLE_PILLARS: Dict[str, Tuple[str, ...]] = {
    "sql": ("sql", "de", "universal"),
    "python": ("python", "algo", "universal"),
    "ai": ("ai", "ml", "python", "universal"),
    "ml": ("ml", "ai", "python", "universal"),
    "de": ("de", "sql", "cloud", "universal"),
    "cloud": ("cloud", "system", "security", "universal"),
    "system": ("system", "cloud", "security", "universal"),
    "algo": ("algo", "python", "universal"),
    "security": ("security", "cloud", "system", "universal"),
}


def classify_topic_domain_style(topic: str) -> Tuple[str, str]:
    """Classify user topic into 1 of 9 engineering domains + 1 of 4 teaching styles."""
    low = f" {str(topic or '').lower()} "
    if any(k in low for k in (
        "jwt", "oauth", "pkce", "tls", "ssl", "mtls", "zero trust", "sql injection",
        "xss", "csrf", "cors", "waf", "ddos", "encryption", "secret", "rbac", "cyber",
    )):
        dom = "security"
    elif any(k in low for k in (
        "kubernetes", "k8s", "docker", "pod", "helm", "terraform", "ci/cd", "cicd",
        "serverless", "lambda", "vpc", "ingress", "canary", "blue green", "istio", "cloud", "aws", "gcp",
    )):
        dom = "cloud"
    elif any(k in low for k in (
        "two pointer", "sliding window", "binary search", "dynamic programming", "dp ",
        "bfs", "dfs", "trie", "union find", "dijkstra", "monotonic", "lru cache",
        "backtracking", "topological", "heap", "leetcode", "time complexity", "big o",
    )):
        dom = "algo"
    elif any(k in low for k in (
        "sql", "join", "where", "having", "group by", "window function", "cte",
        "b-tree", "btree", "index", "postgres", "mysql", "query", "null", "database",
        "select ", "acid", "mvcc", "sharding", "deadlock",
    )):
        dom = "sql"
    elif any(k in low for k in (
        "gradient descent", "bias variance", "overfit", "regularization", "roc", "auc",
        "quantization", "rlhf", "batch norm", "feature store", "model drift", "xgboost",
        "neural network", "backprop", "training", "fine-tuning",
    )):
        dom = "ml"
    elif any(k in low for k in (
        "rag", "llm", "agent", "mcp", "token", "embedding", "vector", "attention",
        "transformer", "prompt", "ai ", "langgraph", "lora", "moe", "kv cache", "hallucination",
    )):
        dom = "ai"
    elif any(k in low for k in (
        "kafka", "cdc", "debezium", "spark", "iceberg", "snowflake", "parquet", "etl",
        "elt", "medallion", "warehouse", "lakehouse", "pipeline", "airflow", "delta",
        "bloom filter", "backpressure", "watermark",
    )):
        dom = "de"
    elif any(k in low for k in (
        "python", "gil", "asyncio", "decorator", "generator", "stack", "heap", "memory",
        "thread", "pandas", "oop", "dict", "list", "with open", "file", "gc ", "mro",
        "descriptor", "multiprocessing", "yield",
    )):
        dom = "python"
    else:
        dom = "system"

    if any(k in low for k in (
        "3am", "outage", "incident", "crash", "deadlock", "prod", "down", "debug",
        "502", "503", "spike", "breach", "postmortem", "story", "scenario",
    )):
        style = "scenario"
    elif any(k in low for k in (
        "code", "query", "write", "function", "script", "implement", "how to", "example", "build",
    )):
        style = "practical"
    elif any(k in low for k in (
        "vs", "difference", "farak", "kyun", "why", "order", "trap", "mistake", "compare",
    )):
        style = "logical"
    else:
        style = "theoretical"
    return dom, style


def allowed_archetypes_for_domain(domain: str) -> Tuple[str, ...]:
    """Return strict domain-coherent archetypes so LLM never picks off-domain diagrams."""
    pillars = DOMAIN_COMPATIBLE_PILLARS.get(domain, ("system", "cloud", "universal"))
    seen: List[str] = []
    for p in pillars:
        for arch in PILLAR_ARCHETYPES.get(p, ()):
            if arch not in seen:
                seen.append(arch)
    for arch in CROSS_DOMAIN_VISUALS:
        if arch not in seen:
            seen.append(arch)
    return tuple(seen)


def domain_default_payload(domain: str, topic: str) -> Dict[str, Any]:
    """Synthesize domain-authentic labels & rows so zero SQL strings leak into non-SQL scenes."""
    words = [w for w in re.split(r"[^A-Za-z0-9_.+#/-]+", str(topic or "")) if w]
    short = " ".join(words[:3]) or domain.upper()
    presets: Dict[str, Dict[str, Any]] = {
        "sql": {
            "source_label": "orders_db", "gate_label": "WHERE filter",
            "left_label": "PARTITION A", "right_label": "PARTITION B",
            "rows": [
                {"id": "#1", "k": "row_101", "v": "55000", "status": "pass", "target": "left"},
                {"id": "#2", "k": "row_102", "v": "48000", "status": "pass", "target": "right"},
                {"id": "#3", "k": "row_103", "v": "NULL", "status": "drop", "target": "left"},
                {"id": "#4", "k": "row_104", "v": "64000", "status": "pass", "target": "right"},
            ],
            "slabs": ["FROM Scan", "WHERE Filter", "GROUP BY / Window", "SELECT + ORDER"],
        },
        "python": {
            "source_label": "cpython_vm", "gate_label": "RUNTIME CHECK",
            "left_label": "STACK / THREADS", "right_label": "HEAP / OUTPUT",
            "rows": [
                {"id": "x", "k": "frame_01", "v": "0x7F01 • ref=2", "status": "pass", "target": "left"},
                {"id": "y", "k": "alias_ref", "v": "0x7F01 • shared", "status": "pass", "target": "left"},
                {"id": "tmp", "k": "orphan", "v": "ref=0 -> GC", "status": "drop", "target": "right"},
                {"id": "res", "k": "yield item", "v": "O(1) memory ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Parse AST", "Bytecode Eval", "Object Allocation", "GC / Return"],
        },
        "ai": {
            "source_label": "prompt_stream", "gate_label": "CONTEXT GUARD",
            "left_label": "EMBEDDINGS / Q", "right_label": "GROUNDED GEN",
            "rows": [
                {"id": "#1", "k": "Doc Chunk 14", "v": "0.94 sim ✓", "status": "pass", "target": "left"},
                {"id": "#2", "k": "Doc Chunk 08", "v": "0.89 sim ✓", "status": "pass", "target": "right"},
                {"id": "#3", "k": "Off-Topic", "v": "0.14 PRUNED", "status": "drop", "target": "left"},
                {"id": "#4", "k": "MCP Tool", "v": "Verified ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["Tokenize + Embed", "Hybrid Retrieval", "Cross Rerank", "Grounded Answer"],
        },
        "ml": {
            "source_label": "feature_batch", "gate_label": "VALIDATION GATE",
            "left_label": "TRAIN LOSS", "right_label": "VAL METRIC",
            "rows": [
                {"id": "E1", "k": "baseline", "v": "0.71 AUC", "status": "drop", "target": "left"},
                {"id": "E2", "k": "reg L2", "v": "0.88 AUC ✓", "status": "pass", "target": "right"},
                {"id": "E3", "k": "quant FP16", "v": "2.4x fast ✓", "status": "pass", "target": "right"},
                {"id": "E4", "k": "drift spike", "v": "PSI 0.42 ⚠", "status": "drop", "target": "left"},
            ],
            "slabs": ["Feature Prep", "Gradient Step", "Regularize / Eval", "Shadow Deploy"],
        },
        "de": {
            "source_label": "cdc_wal_src", "gate_label": "SCHEMA CONTRACT",
            "left_label": "INGEST STREAM", "right_label": "LAKEHOUSE SINK",
            "rows": [
                {"id": "P01", "k": "valid_evt", "v": "parquet ✓", "status": "pass", "target": "left"},
                {"id": "P02", "k": "dedup_key", "v": "merged ✓", "status": "pass", "target": "right"},
                {"id": "P03", "k": "bad_schema", "v": "DLQ DROP", "status": "drop", "target": "left"},
                {"id": "P04", "k": "pruned_pt", "v": "92% skip ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["WAL Capture", "Kafka Partition", "Silver Dedupe", "Gold Lakehouse"],
        },
        "cloud": {
            "source_label": "ingress_edge", "gate_label": "HEALTH PROBE",
            "left_label": "ACTIVE PODS", "right_label": "TRAFFIC SPLIT",
            "rows": [
                {"id": "P1", "k": "pod-alpha", "v": "200 OK • 4ms", "status": "pass", "target": "left"},
                {"id": "P2", "k": "pod-beta", "v": "200 OK • 6ms", "status": "pass", "target": "right"},
                {"id": "P3", "k": "pod-stale", "v": "503 DRAIN", "status": "drop", "target": "left"},
                {"id": "P4", "k": "hpa-scale", "v": "+2 replicas ✓", "status": "pass", "target": "right"},
            ],
            "slabs": ["TLS Ingress", "Mesh Sidecar", "Healthy Pods", "Auto Scale HPA"],
        },
        "algo": {
            "source_label": "input_array", "gate_label": "INVARIANT CHECK",
            "left_label": "LEFT PTR (L)", "right_label": "RIGHT PTR (R)",
            "rows": [
                {"id": "0", "k": "idx[0]=2", "v": "step L++", "status": "pass", "target": "left"},
                {"id": "1", "k": "idx[1]=7", "v": "MATCH ✓", "status": "pass", "target": "right"},
                {"id": "2", "k": "idx[3]=15", "v": "prune R--", "status": "drop", "target": "right"},
                {"id": "3", "k": "idx[4]=19", "v": "MATCH ✓", "status": "pass", "target": "left"},
            ],
            "slabs": ["Init Pointers / State", "Maintain Window", "Prune Impossible", "O(N) Optimal Answer"],
        },
        "security": {
            "source_label": "client_req", "gate_label": "ZERO-TRUST GATE",
            "left_label": "TOKEN VERIFY", "right_label": "POLICY ALLOW",
            "rows": [
                {"id": "#1", "k": "valid_jwt", "v": "SIG OK ✓", "status": "pass", "target": "left"},
                {"id": "#2", "k": "mtls_cert", "v": "CA TRUST ✓", "status": "pass", "target": "right"},
                {"id": "#3", "k": "tampered", "v": "401 BLOCK", "status": "drop", "target": "left"},
                {"id": "#4", "k": "sqli_arg", "v": "WAF DROP", "status": "drop", "target": "right"},
            ],
            "slabs": ["TLS Handshake", "Verify Signature", "Check RBAC Scope", "Least Privilege OK"],
        },
        "system": {
            "source_label": "api_gateway", "gate_label": "BREAKER & LIMITER",
            "left_label": "CACHE / FAST", "right_label": "ORIGIN / QUEUE",
            "rows": [
                {"id": "R1", "k": "edge_hit", "v": "2ms ✓", "status": "pass", "target": "left"},
                {"id": "R2", "k": "quorum_ok", "v": "2/3 ACK ✓", "status": "pass", "target": "right"},
                {"id": "R3", "k": "flood_429", "v": "THROTTLED", "status": "drop", "target": "left"},
                {"id": "R4", "k": "poison_dlq", "v": "ISOLATED", "status": "drop", "target": "right"},
            ],
            "slabs": ["Rate Limiter", "Edge Cache", "Quorum Consensus", "Graceful Fallback"],
        },
    }
    base = dict(presets.get(domain, presets["system"]))
    base["short_topic"] = short
    return base


def enforce_scene_coherence(
    scenes: List[Dict[str, Any]],
    topic: str,
    domain: str,
    show_mascot: str = "auto",
    watermark: str = "MangeshDataAI",
) -> List[Dict[str, Any]]:
    """
    Validate & harden every LLM-generated scene so:
      1. Archetype strictly belongs to `allowed_archetypes_for_domain(domain)`.
      2. Zero consecutive duplicate archetypes.
      3. Missing `rows`/`slabs`/`source_label`/`gate_label`/`left_label`/`right_label`
         are populated from domain-authentic defaults (no stale SQL leaks!).
    """
    allowed = allowed_archetypes_for_domain(domain)
    allowed_set = set(allowed)
    pillar_primary = PILLAR_ARCHETYPES.get(domain, PILLAR_ARCHETYPES["system"])
    dom_def = domain_default_payload(domain, topic)

    cleaned: List[Dict[str, Any]] = []
    prev_arch = ""
    for i, raw_sc in enumerate(scenes):
        if not isinstance(raw_sc, dict):
            continue
        nar = str(raw_sc.get("narration") or "").strip()
        if not nar:
            continue
        vd = dict(raw_sc.get("visual_data") or {})
        arch = str(vd.get("archetype") or "").strip()

        # Domain coherence check: disallow off-domain archetypes like sql_* on an algo reel
        if arch not in ALL_V31_ARCHETYPES or (arch not in allowed_set):
            # Pick a domain-authentic archetype in round-robin
            arch = pillar_primary[i % len(pillar_primary)]
        if arch == prev_arch:
            idx_cur = allowed.index(arch) if arch in allowed else 0
            arch = allowed[(idx_cur + 1) % len(allowed)]
        prev_arch = arch

        vd["archetype"] = arch
        vd["watermark"] = watermark
        vd["domain"] = domain
        vd["show_mascot"] = show_mascot
        for key in ("source_label", "gate_label", "left_label", "right_label"):
            if not str(vd.get(key) or "").strip():
                vd[key] = dom_def[key]
        if not isinstance(vd.get("rows"), list) or not vd.get("rows"):
            vd["rows"] = list(dom_def["rows"])
        if not isinstance(vd.get("slabs"), list) or not vd.get("slabs"):
            vd["slabs"] = list(dom_def["slabs"])

        sc_out = dict(raw_sc)
        sc_out["visual_data"] = vd
        cleaned.append(sc_out)
    return cleaned
