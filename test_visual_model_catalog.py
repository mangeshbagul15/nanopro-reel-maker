"""Coverage for NanoPro's unified Director model catalog and visual-data safety."""
from core.visual_model_catalog import (
    VISUAL_MODEL_IDS,
    TIMELINE_VISUAL_MODELS,
    route_visual_model,
    provider_neutral_director_prompt,
    validate_visual_payload,
)
from core.model_registry import VISUAL_MODEL_REGISTRY
from core.new_nanopro_flow import _resolve_meaning_visuals


def test_streamlit_and_unified_registry_have_all_74_same_visual_models():
    assert len(VISUAL_MODEL_IDS) == 106
    assert len(TIMELINE_VISUAL_MODELS) == 107  # includes the Auto control
    assert TIMELINE_VISUAL_MODELS[0] == "auto"
    assert set(TIMELINE_VISUAL_MODELS[1:]) == set(VISUAL_MODEL_IDS)
    assert set(VISUAL_MODEL_REGISTRY) == set(VISUAL_MODEL_IDS)
    assert all(VISUAL_MODEL_REGISTRY[m]["label"] for m in VISUAL_MODEL_IDS)
    assert all(VISUAL_MODEL_REGISTRY[m]["renderer"] for m in VISUAL_MODEL_IDS)


def test_intent_and_semantics_route_to_specific_models():
    cases = [
        ({"title": "Kubernetes pod scaling"}, "3d_kubernetes_cluster"),
        ({"narration": "Trace an API request through validation"}, "3d_api_request_journey"),
        ({"title": "Canary release rollout"}, "3d_deployment_rolling"),
        ({"scene_intent": "failure"}, "3d_failure_cascade"),
        ({"title": "AI agent tool workflow"}, "3d_ai_agent_workflow"),
        ({"title": "Kafka event stream and consumer lag"}, "3d_event_stream"),
        ({"title": "OAuth authentication flow with access token"}, "3d_authentication_flow"),
        ({"title": "Multi-level cache hierarchy hit and miss"}, "3d_cache_hierarchy"),
        ({"title": "Disaster recovery backup restore point"}, "3d_backup_recovery"),
        ({"title": "Machine learning training pipeline evaluation"}, "3d_ml_training_pipeline"),
        ({"title": "RAG vector search with embedding retrieval"}, "3d_vector_search_pipeline"),
        ({"title": "Raft leader election and quorum vote"}, "3d_distributed_consensus"),
        ({"title": "ACID database transaction with row locks"}, "3d_database_transaction"),
        ({"title": "OpenTelemetry distributed trace spans"}, "3d_observability_trace"),
        ({"title": "FinOps cloud spend and cost optimization"}, "3d_cost_optimization"),
        ({"title": "Prompt engineering to live output code generation"}, "prompt_to_product_hero"),
        ({"title": "AWS, Snowflake, Airflow and MCP integration ecosystem"}, "integration_ecosystem_hero"),
        ({"title": "Live Snowflake credits analytics dashboard metrics"}, "live_product_dashboard_hero"),
        ({"title": "BFSI RBAC and PII masking compliance proof"}, "trust_compliance_proof_hero"),
        ({"title": "2.5D product stage with floating panels"}, "soft_3d_product_stage_hero"),
        ({"title": "SQL EXPLAIN query plan with hash join spill-to-disk"}, "query_plan_waterfall"),
        ({"title": "Oracle redo log to Kafka CDC insert update delete events"}, "cdc_log_stream"),
        ({"title": "Table-to-column data lineage impact analysis"}, "data_lineage_graph"),
        ({"title": "Airflow exponential retry backoff and dead-letter queue"}, "retry_backoff_timeline"),
        ({"title": "RAG chunking embeddings top-k retrieval rerank context window"}, "rag_vector_space"),
        ({"title": "Multi-agent MCP execution planner SQL tool guardrail trace"}, "agent_tool_trace"),
        ({"title": "PySpark partition data skew after salting"}, "partition_skew_visualizer"),
        ({"title": "Iceberg Delta schema evolution column drop nullable mismatch"}, "schema_evolution_diff"),
        ({"title": "Ingestion staging curated serving layered 3D stack"}, "layered_3d_stack"),
        ({"title": "RBI audit PII masking and SOD reconciliation audit shield"}, "audit_shield_card"),
        ({"title": "AWS cost savings and SLA completion metric ring"}, "orbiting_metric_ring"),
        ({"title": "SQL SELECT star versus pruned columns split diff"}, "split_diff_terminal"),
        ({"title": "Airflow DAG retry timeline video scrubber zoom"}, "video_scrubber_zoom"),
        ({"title": "Ctrl-K MCP skill command palette overlay"}, "command_palette_overlay"),
        ({"title": "Order lifecycle state machine status transition"}, "state_machine_transition"),
        ({"title": "Queue worker pool consumer queue lag"}, "queue_worker_flow"),
        ({"title": "Fan-out fan-in DAG parallel branches"}, "fanout_fanin_dag"),
        ({"title": "Agent plan execution planner executor tools"}, "agent_plan_execution"),
        ({"title": "RAG retrieval grounding chain with citations"}, "rag_grounding_chain"),
        ({"title": "Data contract schema validation compatibility gate"}, "data_contract_validation"),
        ({"title": "Dependency impact blast radius downstream"}, "dependency_impact_blast_radius"),
        ({"title": "Progressive delivery canary wave traffic shifting"}, "deployment_progressive_delivery"),
        ({"title": "Realtime stream backpressure consumer lag buffer drain"}, "realtime_backpressure_river"),
        ({"title": "Incident timeline root cause analysis alert recovery"}, "incident_timeline_reconstruction"),
        ({"title": "Privacy redaction PII masking tokenization pipeline"}, "privacy_redaction_pipeline"),
        ({"title": "LLM model evaluation rubric faithfulness grounding"}, "model_evaluation_rubric"),
        ({"scene_intent": "comparison"}, "side_by_side_vs"),
    ]
    for scene, expected in cases:
        assert route_visual_model(scene) == expected
    assert route_visual_model({"title": "Other", "visual_mode": "network_graph"}) == "network_graph"


def test_every_model_has_sanitized_payload_and_bad_graphs_get_fallback():
    for model in VISUAL_MODEL_IDS:
        normalized = validate_visual_payload(
            model,
            {
                "title": "Test topic",
                "data_flow": {
                    "nodes": [
                        {"id": "x", "label": "  Custom   topic node  "},
                        {"id": "y", "label": "Second"},
                        {"id": "y", "label": "duplicate ID"},
                    ],
                    "edges": [
                        {"from": "x", "to": "y", "label": "valid"},
                        {"from": "missing", "to": "x"},
                        {"from": "x", "to": "x"},
                    ],
                },
                "metrics": [{"label": "bad", "value": "nan"}, {"label": "ok", "value": 2}],
            },
        )
        assert normalized["_visual_validation"]["valid_model"]
        assert len({node["id"] for node in normalized["nodes"]}) == len(normalized["nodes"])
        assert all(edge["from"] in {n["id"] for n in normalized["nodes"]} for edge in normalized["edges"])
        assert len(normalized["metrics"]) == 1
    for model in ("network_graph", "prompt_to_product_hero", "integration_ecosystem_hero", "trust_compliance_proof_hero", "soft_3d_product_stage_hero", "query_plan_waterfall", "cdc_log_stream", "data_lineage_graph", "retry_backoff_timeline", "rag_vector_space", "agent_tool_trace", "partition_skew_visualizer", "schema_evolution_diff", "layered_3d_stack", "audit_shield_card", "orbiting_metric_ring", "split_diff_terminal", "video_scrubber_zoom", "command_palette_overlay", "state_machine_transition", "queue_worker_flow", "fanout_fanin_dag", "agent_plan_execution", "rag_grounding_chain", "data_contract_validation", "dependency_impact_blast_radius", "deployment_progressive_delivery", "realtime_backpressure_river", "incident_timeline_reconstruction", "privacy_redaction_pipeline", "model_evaluation_rubric", "3d_microservices_mesh", "3d_kubernetes_cluster", "3d_api_request_journey", "3d_deployment_rolling", "3d_failure_cascade", "3d_ai_agent_workflow", "3d_event_stream", "3d_authentication_flow", "3d_cache_hierarchy", "3d_backup_recovery", "3d_ml_training_pipeline", "3d_vector_search_pipeline", "3d_distributed_consensus", "3d_database_transaction", "3d_observability_trace", "3d_cost_optimization"):
        normalized = validate_visual_payload(model, {"title": "Water cycle"})
        assert normalized["_visual_validation"]["fallback_used"]
        assert normalized["edges"]


def test_five_new_models_preserve_their_native_data_arrays():
    payloads = [
        ("3d_vector_search_pipeline", "retrieval_steps", [{"id": "q", "label": "Query embedding"}]),
        ("3d_distributed_consensus", "replicas", [{"id": "r1", "label": "Replica one"}]),
        ("3d_database_transaction", "transactions", [{"id": "tx", "label": "Commit record"}]),
        ("3d_observability_trace", "spans", [{"id": "span", "label": "Gateway span"}]),
        ("3d_cost_optimization", "resources", [{"id": "cpu", "label": "Compute pool", "cost": 12}]),
    ]
    for model, key, rows in payloads:
        normalized = validate_visual_payload(model, {"title": "Topic-derived data", key: rows})
        assert normalized["nodes"][0]["label"] == rows[0]["label"]
        assert not normalized["_visual_validation"]["fallback_used"]


def test_one_provider_neutral_prompt_contains_all_official_modes():
    shared_prompt = provider_neutral_director_prompt("Write EXACTLY 2 scenes.")
    assert "NANOPRO_VISUAL_CONTRACT=v1" in shared_prompt
    assert "Gemini, Groq, Claude, OpenRouter, Mistral" in shared_prompt
    assert all(model in shared_prompt for model in VISUAL_MODEL_IDS)
    assert shared_prompt.endswith("Write EXACTLY 2 scenes.")


def test_scene_intent_routing_is_applied_by_the_real_planner():
    scenes = [
        {"role": "hook", "narration": "A surprising opening", "visual_data": {"visual_mode": "auto"}},
        {"role": "content", "narration": "A dependency stops and impact spreads downstream.", "visual_data": {"visual_mode": "auto", "scene_intent": "failure", "title": "Operational impact"}},
        {"role": "summary", "narration": "Remember the core rule.", "visual_data": {"visual_mode": "auto"}},
    ]
    _resolve_meaning_visuals(scenes)
    assert scenes[1]["visual_data"]["visual_mode"] == "3d_failure_cascade"
    locked = [
        {"role": "hook", "narration": "Hook", "visual_data": {"visual_mode": "auto"}},
        {"role": "content", "narration": "Star schema central fact table connects dimensions.", "visual_data": {"visual_mode": "auto", "scene_intent": "architecture"}},
        {"role": "summary", "narration": "Takeaway", "visual_data": {"visual_mode": "auto"}},
    ]
    _resolve_meaning_visuals(locked)
    assert locked[1]["visual_data"]["visual_mode"] == "star_hub"
