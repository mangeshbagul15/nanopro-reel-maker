"""Single source of truth for NanoPro's visual model options and Director contract."""
from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any, Dict, List, Optional, Sequence, Tuple

VISUAL_MODEL_IDS = ('mobile_app_mockup', 'chat_thread', 'pr_diff_card', 'mcq_quiz_card', 'prompt_agent_card', 'kpi_glass_card', 'notification_stack', 'iam_security_matrix', 'api_request_card', 'roadmap_timeline', 'flashcard_flip', 'scoreboard_leaderboard', 'file_transfer', 'laptop_demo', 'before_after_slider', 'marker_draw', 'bento_grid', 'tunnel_helix', 'browser_highlight', 'extrude_stat', 'star_hub', 'normalized_chain', 'side_by_side_vs', 'metric_bars', 'code_snippet', 'page_scroll', 'sql_table', 'venn', 'funnel', 'mistake_diff', 'public_hero_all', 'public_hero_flowbite', 'public_hero_antv', 'public_hero_tabler', 'public_hero_authentication', 'public_hero_analytics', 'public_hero_server', 'public_hero_metrics', 'public_hero_security', 'public_hero_mobile', 'pie_donut_chart', 'network_graph', 'isometric_3d_card', 'glowing_timeline_chart', 'terminal_typing', 'git_branch_flow', 'data_pipeline_3d', 'heatmap_grid', 'database_schema_3d', 'security_lock_matrix', '3d_pipeline_flow', '3d_database_explorer', 'isometric_3d_architecture', 'holographic_terminal', '3d_security_command_center', 'orbiting_3d_system', '3d_git_universe', 'split_screen_3d_compare', '3d_microservices_mesh', '3d_kubernetes_cluster', '3d_api_request_journey', '3d_deployment_rolling', '3d_failure_cascade', '3d_ai_agent_workflow', '3d_event_stream', '3d_authentication_flow', '3d_cache_hierarchy', '3d_backup_recovery', '3d_ml_training_pipeline', '3d_vector_search_pipeline', '3d_distributed_consensus', '3d_database_transaction', '3d_observability_trace', '3d_cost_optimization', 'prompt_to_product_hero', 'integration_ecosystem_hero', 'live_product_dashboard_hero', 'trust_compliance_proof_hero', 'soft_3d_product_stage_hero', 'query_plan_waterfall', 'cdc_log_stream', 'data_lineage_graph', 'retry_backoff_timeline', 'rag_vector_space', 'agent_tool_trace', 'partition_skew_visualizer', 'schema_evolution_diff', 'layered_3d_stack', 'audit_shield_card', 'orbiting_metric_ring', 'split_diff_terminal', 'video_scrubber_zoom', 'command_palette_overlay', 'state_machine_transition', 'queue_worker_flow', 'fanout_fanin_dag', 'agent_plan_execution', 'rag_grounding_chain', 'data_contract_validation', 'dependency_impact_blast_radius', 'deployment_progressive_delivery', 'realtime_backpressure_river', 'incident_timeline_reconstruction', 'privacy_redaction_pipeline', 'model_evaluation_rubric', '3d_clay_squad_pipeline', '3d_human_in_loop_review', '3d_uncertainty_confidence_field', '3d_time_series_anomaly_river', '3d_policy_simulation_matrix', '3d_spatial_route_map', '3d_resource_lifecycle')
TIMELINE_VISUAL_MODELS = ("auto",) + VISUAL_MODEL_IDS
TIMELINE_VISUAL_MODEL_LABELS = {'auto': 'Auto (AI Director)', 'pie_donut_chart': 'Pie / Donut Chart', 'network_graph': 'Network Graph', 'isometric_3d_card': '3D Isometric Card', 'glowing_timeline_chart': 'Glowing Timeline Chart', 'terminal_typing': 'Terminal Typing', 'git_branch_flow': 'Git Branch Flow', 'data_pipeline_3d': '3D Data Pipeline', 'heatmap_grid': 'Heatmap Grid', 'database_schema_3d': '3D Database Schema', 'security_lock_matrix': 'Security Lock Matrix', '3d_pipeline_flow': '3D Pipeline Flow', '3d_database_explorer': '3D Database Explorer', 'isometric_3d_architecture': 'Isometric 3D Architecture', 'holographic_terminal': 'Holographic Terminal', '3d_security_command_center': '3D Security Command Center', 'orbiting_3d_system': 'Orbiting 3D System', '3d_git_universe': '3D Git Universe', 'split_screen_3d_compare': 'Split Screen 3D Compare', '3d_microservices_mesh': '3D Microservices Mesh', '3d_kubernetes_cluster': '3D Kubernetes Cluster', '3d_api_request_journey': '3D API Request Journey', '3d_deployment_rolling': '3D Rolling Deployment', '3d_failure_cascade': '3D Failure Cascade', '3d_ai_agent_workflow': '3D AI Agent Workflow', '3d_event_stream': '3D Event Stream', '3d_authentication_flow': '3D Authentication Flow', '3d_cache_hierarchy': '3D Cache Hierarchy', '3d_backup_recovery': '3D Backup & Recovery', '3d_ml_training_pipeline': '3D ML Training Pipeline', '3d_vector_search_pipeline': '3D Vector Search Pipeline', '3d_distributed_consensus': '3D Distributed Consensus', '3d_database_transaction': '3D Database Transaction', '3d_observability_trace': '3D Observability Trace', '3d_cost_optimization': '3D Cost Optimization', 'prompt_to_product_hero': 'Prompt → Live Output Hero', 'integration_ecosystem_hero': 'Integration Ecosystem Hero', 'live_product_dashboard_hero': 'Live Product Dashboard Hero', 'trust_compliance_proof_hero': 'Trust & Compliance Proof Hero', 'soft_3d_product_stage_hero': 'Soft 3D Product Stage Hero', 'query_plan_waterfall': 'Query Plan Waterfall', 'cdc_log_stream': 'CDC Log Stream', 'data_lineage_graph': 'Data Lineage Graph', 'retry_backoff_timeline': 'Retry Backoff Timeline', 'rag_vector_space': 'RAG Vector Space', 'agent_tool_trace': 'Agent Tool Trace', 'partition_skew_visualizer': 'Partition Skew Visualizer', 'schema_evolution_diff': 'Schema Evolution Diff', 'layered_3d_stack': 'Layered 3D Stack', 'audit_shield_card': 'Audit Shield Card', 'orbiting_metric_ring': 'Orbiting Metric Ring', 'split_diff_terminal': 'Split Diff Terminal', 'video_scrubber_zoom': 'Video Scrubber Zoom', 'command_palette_overlay': 'Command Palette Overlay'}

TIMELINE_VISUAL_MODEL_LABELS["3d_clay_squad_pipeline"] = "3D Clay Squad Pipeline"
TIMELINE_VISUAL_MODEL_LABELS.update({
    "3d_human_in_loop_review": "3D Human-in-the-Loop Review",
    "3d_uncertainty_confidence_field": "3D Uncertainty / Confidence Field",
    "3d_time_series_anomaly_river": "3D Time-Series Anomaly River",
    "3d_policy_simulation_matrix": "3D Policy Simulation Matrix",
    "3d_spatial_route_map": "3D Spatial Route Map",
    "3d_resource_lifecycle": "3D Resource Lifecycle",
})


TIMELINE_VISUAL_MODEL_LABELS.update({
    "state_machine_transition": "State Machine Transition",
    "queue_worker_flow": "Queue Worker Flow",
    "fanout_fanin_dag": "Fan-out / Fan-in DAG",
    "agent_plan_execution": "Agent Plan Execution",
    "rag_grounding_chain": "RAG Grounding Chain",
    "data_contract_validation": "Data Contract Validation",
    "dependency_impact_blast_radius": "Dependency Impact Blast Radius",
    "deployment_progressive_delivery": "Progressive Delivery",
    "realtime_backpressure_river": "Realtime Backpressure River",
    "incident_timeline_reconstruction": "Incident Timeline Reconstruction",
    "privacy_redaction_pipeline": "Privacy Redaction Pipeline",
    "model_evaluation_rubric": "Model Evaluation Rubric",
})


# Intent-to-model defaults are deliberately conservative; semantic signals below
# take precedence, and generic intents only select when no explicit model exists.
SCENE_INTENT_DEFAULTS = {
    "architecture": "isometric_3d_architecture",
    "mechanism": "3d_api_request_journey",
    "process": "3d_pipeline_flow",
    "failure": "3d_failure_cascade",
    "comparison": "side_by_side_vs",
    "transformation": "before_after_slider",
    "optimization": "split_screen_3d_compare",
    "streaming": "3d_event_stream",
    "authentication": "3d_authentication_flow",
    "caching": "3d_cache_hierarchy",
    "recovery": "3d_backup_recovery",
    "machine_learning": "3d_ml_training_pipeline",
    "retrieval": "3d_vector_search_pipeline",
    "distributed_consensus": "3d_distributed_consensus",
    "transaction": "3d_database_transaction",
    "observability": "3d_observability_trace",
    "cost_analysis": "3d_cost_optimization",
}

ROUTING_RULES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("3d_human_in_loop_review", (r"human.?in.?the.?loop", r"human review", r"approval gate", r"reviewer", r"escalation")),
    ("3d_uncertainty_confidence_field", (r"uncertainty", r"confidence score", r"calibrat(?:ed|ion)", r"evidence strength", r"decision boundary")),
    ("3d_time_series_anomaly_river", (r"time series", r"anomal(?:y|ies)", r"trend", r"seasonality", r"signal drift", r"spike detection")),
    ("3d_policy_simulation_matrix", (r"policy simulation", r"allow.?deny", r"authorization rules?", r"policy what.?if", r"decision policy")),
    ("3d_spatial_route_map", (r"spatial route", r"geospatial", r"geo.?map", r"origin.{0,20}destination", r"location route")),
    ("3d_resource_lifecycle", (r"resource lifecycle", r"asset lifecycle", r"provision.{0,20}(?:active|retire)", r"decommission", r"resource state")),
    ("prompt_to_product_hero", (r"prompt.{0,20}(?:live )?output", r"prompt engineering", r"code generation", r"prompt to product")),
    ("integration_ecosystem_hero", (r"integration ecosystem", r"aws.{0,30}(?:snowflake|airflow|mcp|api)", r"(?:aws|snowflake|airflow|mcp) integrations?", r"connected platforms?")),
    ("live_product_dashboard_hero", (r"live product dashboard", r"snowflake credits?", r"analytics dashboard", r"observability dashboard", r"dashboard metrics?")),
    ("audit_shield_card", (r"audit shield", r"sod|bod|eod recon", r"rbi.{0,25}audit", r"grain.{0,20}freshness")),
    ("privacy_redaction_pipeline", (r"privacy redaction", r"pii redaction", r"masking pipeline", r"tokeniz(?:e|ation)")),
    ("trust_compliance_proof_hero", (r"trust and compliance", r"security proof", r"rbac.{0,25}pii", r"pii masking", r"bfsi", r"compliance proof")),
    ("soft_3d_product_stage_hero", (r"soft 3d", r"2\.5d", r"floating panels?", r"product stage", r"3d product hero")),
    ("query_plan_waterfall", (r"sql explain", r"query plan", r"execution waterfall", r"partition pruning", r"hash join", r"spill.?to.?disk")),
    ("cdc_log_stream", (r"cdc log", r"change data capture", r"wal", r"redo log", r"oracle.{0,25}(?:kafka|dms|sink)", r"insert.?update.?delete events?")),
    ("data_lineage_graph", (r"data lineage", r"table.?to.?column lineage", r"impact analysis", r"column lineage", r"lineage graph")),
    ("retry_backoff_timeline", (r"retry backoff", r"exponential backoff", r"dead.?letter queue", r"circuit.?breaker", r"airflow.{0,20}failure")),
    ("rag_grounding_chain", (r"grounding chain", r"retrieval grounding", r"citation chain", r"context grounding")),
    ("rag_vector_space", (r"rag (?:chunk|pipeline|retrieval)", r"chunking.{0,30}embedding", r"top.?k retrieval", r"rerank", r"context window")),
    ("agent_tool_trace", (r"agent tool trace", r"multi.?agent", r"mcp execution", r"planner.{0,25}sql tool", r"guardrail check")),
    ("partition_skew_visualizer", (r"partition skew", r"data skew", r"salting", r"rows.{0,20}partition", r"worker skew")),
    ("schema_evolution_diff", (r"schema evolution", r"breaking schema", r"column drop", r"nullable mismatch", r"iceberg.{0,20}delta")),
    ("layered_3d_stack", (r"layered 3d stack", r"ingestion.{0,25}staging", r"fact.{0,20}dimension", r"chunks?.{0,20}reranker", r"dns.{0,20}tls")),
    ("orbiting_metric_ring", (r"orbiting metric", r"cost savings", r"sla completion", r"eval score progression", r"roi|time saved", r"storage.{0,20}compute ratio")),
    ("split_diff_terminal", (r"split diff", r"select \*.{0,20}pruned columns", r"list.{0,20}generator", r"payload.{0,20}schema diff", r"merge.{0,20}rebase")),
    ("video_scrubber_zoom", (r"video scrubber", r"lag\(\).{0,20}lead\(\)", r"dag task retry", r"cohort.{0,20}funnel", r"429 retry", r"commit history")),
    ("command_palette_overlay", (r"command palette", r"ctrl.?k", r"profiler|benchmark run", r"model.{0,20}prompt switch", r"mcp.{0,20}skill trigger", r"shortcuts?")),
    ("state_machine_transition", (r"state machine", r"finite state", r"status transition", r"lifecycle transition")),
    ("queue_worker_flow", (r"queue worker", r"worker pool", r"consumer queue", r"queue lag")),
    ("fanout_fanin_dag", (r"fan.?out", r"fan.?in", r"dag execution", r"parallel branches")),
    ("agent_plan_execution", (r"agent plan", r"plan execution", r"planner.{0,20}executor", r"tool plan")),
    ("data_contract_validation", (r"data contract", r"schema validation", r"contract gate", r"compatibility check")),
    ("dependency_impact_blast_radius", (r"dependency impact", r"blast radius", r"downstream impact", r"impact propagation")),
    ("deployment_progressive_delivery", (r"progressive delivery", r"traffic shifting", r"blue.?green", r"canary wave")),
    ("realtime_backpressure_river", (r"backpressure", r"buffer drain", r"producer.{0,20}consumer")),
    ("incident_timeline_reconstruction", (r"incident timeline", r"root cause analysis", r"rca", r"alert.{0,20}recovery")),
    ("model_evaluation_rubric", (r"model evaluation", r"evaluation rubric", r"faithfulness.{0,20}grounding", r"llm judge")),
    ("3d_kubernetes_cluster", (r"\bkubernetes\b", r"\bk8s\b", r"\bcluster\b", r"\bpods?\b")),
    ("3d_api_request_journey", (r"api request", r"request journey", r"request path", r"http request", r"trace a request", r"api call flow")),
    ("3d_deployment_rolling", (r"rolling deployment", r"rollout", r"blue.?green deployment", r"canary release", r"zero.?downtime deploy")),
    ("3d_failure_cascade", (r"failure cascade", r"cascading failure", r"blast radius", r"service outage", r"incident propagation", r"dependency failure")),
    ("3d_ai_agent_workflow", (r"agent workflow", r"ai agent", r"tool.?using agent", r"agentic workflow", r"agent tool call")),
    ("3d_microservices_mesh", (r"microservices? mesh", r"service mesh", r"microservice architecture", r"distributed services")),
    ("3d_event_stream", (r"event stream", r"event streaming", r"kafka topic", r"message broker", r"consumer lag", r"stream processing")),
    ("3d_authentication_flow", (r"authentication flow", r"oauth", r"single sign.?on", r"\bsso\b", r"identity provider", r"access token", r"authorization flow")),
    ("3d_cache_hierarchy", (r"cache hierarchy", r"cache hit.?miss", r"cache layer", r"cdn cache", r"cache invalidation", r"multi.?level cache")),
    ("3d_backup_recovery", (r"backup and recovery", r"backup recovery", r"disaster recovery", r"restore point", r"data restore", r"backup replication")),
    ("3d_ml_training_pipeline", (r"ml training pipeline", r"machine learning (?:training )?pipeline", r"model training", r"training and evaluation", r"feature engineering pipeline", r"mlops training")),
    ("3d_vector_search_pipeline", (r"vector search", r"semantic search", r"vector database", r"embedding retrieval", r"retrieval augmented generation", r"\brag\b pipeline", r"nearest neighbor search")),
    ("3d_distributed_consensus", (r"distributed consensus", r"leader election", r"quorum vote", r"raft consensus", r"paxos", r"replica agreement")),
    ("3d_database_transaction", (r"database transaction", r"transaction isolation", r"commit or rollback", r"row lock", r"deadlock detection", r"acid transaction")),
    ("3d_observability_trace", (r"distributed trace", r"trace spans?", r"observability trace", r"opentelemetry", r"span waterfall", r"trace correlation")),
    ("3d_cost_optimization", (r"cloud cost", r"cost optimization", r"cloud spend", r"finops", r"cost allocation", r"resource utilization savings")),
)


def route_visual_model(scene: Mapping[str, Any], current_mode: str = "") -> Optional[str]:
    """Route a scene by explicit model, semantic phrases, then scene intent."""
    current = str(current_mode or scene.get("visual_mode") or "").strip().lower()
    if current in VISUAL_MODEL_IDS:
        return current
    parts = [scene.get(k, "") for k in ("title", "subtitle", "narration", "narration_hinglish", "semantic_visual_brief")]
    blocks = scene.get("blocks") or []
    if isinstance(blocks, list):
        parts.extend((b.get("label", "") if isinstance(b, Mapping) else b) for b in blocks)
    probe = " ".join(str(x or "") for x in parts).lower()
    for model, patterns in ROUTING_RULES:
        if any(re.search(pattern, probe) for pattern in patterns):
            return model
    intent = str(scene.get("scene_intent") or "").strip().lower()
    candidate = SCENE_INTENT_DEFAULTS.get(intent)
    return candidate if candidate in VISUAL_MODEL_IDS else None


def provider_neutral_director_prompt(prompt: str) -> str:
    """Attach the identical model-routing/JSON contract sent to every provider."""
    ids = "|".join(VISUAL_MODEL_IDS)
    return (
        "NANOPRO_VISUAL_CONTRACT=v1\n"
        "Provider-neutral contract: use the same scene schema and model IDs regardless of Gemini, Groq, Claude, OpenRouter, Mistral, or another provider.\n"
        f"Allowed visual_mode values: auto|{ids}.\n"
    "For each scene, respect scene_intent. Prefer specific semantic matches: Kubernetes/cluster→3d_kubernetes_cluster; API request journey→3d_api_request_journey; staged rollout→3d_deployment_rolling; cause-impact failure chain→3d_failure_cascade; AI actor/tool workflow→3d_ai_agent_workflow; connected services→3d_microservices_mesh; event/message streaming→3d_event_stream; identity/token authorization→3d_authentication_flow; layered caches→3d_cache_hierarchy; snapshots and restore→3d_backup_recovery; model training/evaluation→3d_ml_training_pipeline. Otherwise use intent defaults only when they fit the narration.\n"
        "Also route vector/RAG retrieval→3d_vector_search_pipeline; quorum/leader consensus→3d_distributed_consensus; ACID locks/commit→3d_database_transaction; telemetry spans→3d_observability_trace; cloud spend/utilization→3d_cost_optimization. Prefer realtime_backpressure_river for explicit producer/buffer/consumer pressure; incident_timeline_reconstruction for alert→symptom→root-cause→recovery; privacy_redaction_pipeline for PII detection/masking/tokenization; model_evaluation_rubric for rubric dimensions, judge scores, and pass/fail evaluation.\n"
        "Emit topic-derived data_flow.nodes/edges (IDs must match), short labels and optional state/role/payload; never paste fixed example labels. On missing data, the application will build a safe minimal fallback. Return one JSON object with scenes[].\n"
        + str(prompt)
    )


def validate_visual_payload(model: str, scene: Mapping[str, Any]) -> Dict[str, Any]:
    """Normalize potentially sparse/malformed scene data for every registered mode.

    Non-fatal errors are reported in _visual_validation; a tiny topic-derived
    node/edge graph is added only when the chosen visual is graph-like and empty.
    """
    result = dict(scene or {})
    issues: List[str] = []
    if model not in VISUAL_MODEL_IDS:
        issues.append("unknown_model")
    flow = result.get("data_flow") if isinstance(result.get("data_flow"), Mapping) else {}
    raw_nodes = result.get("nodes") or flow.get("nodes") or result.get("stages") or result.get("steps") or result.get("items") or result.get("blocks") or result.get("retrieval_steps") or result.get("replicas") or result.get("transactions") or result.get("spans") or result.get("resources") or []
    if isinstance(raw_nodes, str):
        raw_nodes = [x.strip() for x in raw_nodes.split(",") if x.strip()]
    if not isinstance(raw_nodes, list):
        raw_nodes = []
        issues.append("nodes_not_list")
    nodes = []
    ids = set()
    for i, raw in enumerate(raw_nodes[:12]):
        node = dict(raw) if isinstance(raw, Mapping) else {"label": raw}
        label = " ".join(str(node.get("label") or node.get("name") or node.get("title") or node.get("text") or "").split())[:40]
        if not label:
            label = f"Step {i+1}"
            issues.append("empty_node_label")
        node_id = str(node.get("id") or f"node_{i+1}")[:40]
        if node_id in ids:
            node_id = f"{node_id}_{i+1}"
            issues.append("duplicate_node_id")
        ids.add(node_id)
        node.update({"id": node_id, "label": label})
        nodes.append(node)
    if len(raw_nodes) > 12:
        issues.append("nodes_truncated")
    raw_edges = result.get("edges") or flow.get("edges") or result.get("connections") or []
    if not isinstance(raw_edges, list):
        raw_edges = []
        issues.append("edges_not_list")
    edges = []
    for raw in raw_edges[:24]:
        if isinstance(raw, Mapping):
            a, b = str(raw.get("from") or raw.get("source") or ""), str(raw.get("to") or raw.get("target") or "")
            edge = dict(raw); edge["from"], edge["to"] = a, b
        elif isinstance(raw, (list, tuple)) and len(raw) >= 2:
            a, b = str(raw[0]), str(raw[1]); edge = {"from": a, "to": b}
            if len(raw) > 2: edge["label"] = str(raw[2])[:24]
        else:
            issues.append("malformed_edge")
            continue
        if a not in ids or b not in ids or a == b:
            issues.append("dangling_edge")
            continue
        edge["label"] = str(edge.get("label") or edge.get("kind") or "")[:24]
        edges.append(edge)
    if len(raw_edges) > 24:
        issues.append("edges_truncated")
    graph_models = {"network_graph", "3d_pipeline_flow", "3d_microservices_mesh", "3d_kubernetes_cluster", "3d_api_request_journey", "3d_deployment_rolling", "3d_failure_cascade", "3d_ai_agent_workflow", "3d_event_stream", "3d_authentication_flow", "3d_cache_hierarchy", "3d_backup_recovery", "3d_ml_training_pipeline", "3d_vector_search_pipeline", "3d_distributed_consensus", "3d_database_transaction", "3d_observability_trace", "3d_cost_optimization", "prompt_to_product_hero", "integration_ecosystem_hero", "trust_compliance_proof_hero", "soft_3d_product_stage_hero", "query_plan_waterfall", "cdc_log_stream", "data_lineage_graph", "retry_backoff_timeline", "rag_vector_space", "agent_tool_trace", "partition_skew_visualizer", "schema_evolution_diff", "layered_3d_stack", "audit_shield_card", "orbiting_metric_ring", "split_diff_terminal", "video_scrubber_zoom", "command_palette_overlay", "state_machine_transition", "queue_worker_flow", "fanout_fanin_dag", "agent_plan_execution", "rag_grounding_chain", "data_contract_validation", "dependency_impact_blast_radius", "deployment_progressive_delivery", "realtime_backpressure_river", "incident_timeline_reconstruction", "privacy_redaction_pipeline", "model_evaluation_rubric", "3d_clay_squad_pipeline", "3d_human_in_loop_review", "3d_uncertainty_confidence_field", "3d_time_series_anomaly_river", "3d_policy_simulation_matrix", "3d_spatial_route_map", "3d_resource_lifecycle", "git_branch_flow", "data_pipeline_3d", "3d_git_universe", "orbiting_3d_system"}
    fallback = False
    if model in graph_models and not nodes:
        title = " ".join(str(result.get("title") or result.get("topic") or "Concept").split())[:40] or "Concept"
        nodes = [{"id": "topic", "label": title}, {"id": "result", "label": "Result"}]
        edges = [{"from": "topic", "to": "result", "label": "explains"}]
        fallback = True
        issues.append("graph_fallback_created")
    if raw_nodes or fallback:
        result["nodes"] = nodes
    if raw_edges or fallback or raw_nodes:
        result["edges"] = edges
    if flow:
        result["data_flow"] = {**dict(flow), "nodes": nodes, "edges": edges}
    metrics = result.get("metrics")
    if isinstance(metrics, list):
        clean = []
        for metric in metrics[:8]:
            if not isinstance(metric, Mapping):
                issues.append("malformed_metric"); continue
            try: value = float(metric.get("value"))
            except (TypeError, ValueError):
                issues.append("invalid_metric_value"); continue
            if not math.isfinite(value):
                issues.append("nonfinite_metric_value"); continue
            clean.append({**dict(metric), "label": " ".join(str(metric.get("label") or "Metric").split())[:32], "value": value})
        result["metrics"] = clean
    result["_visual_validation"] = {"model": model, "valid_model": model in VISUAL_MODEL_IDS, "issues": sorted(set(issues)), "fallback_used": fallback}
    return result
