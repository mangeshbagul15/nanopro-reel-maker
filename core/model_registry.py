"""Registry additions for NanoPro Reel Maker visual models."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from .visual_model_catalog import (
    VISUAL_MODEL_IDS, TIMELINE_VISUAL_MODEL_LABELS, SCENE_INTENT_DEFAULTS,
    ROUTING_RULES, route_visual_model, validate_visual_payload,
)

from .dynamic_3d_models import (
    MICROSERVICES_MESH_MODEL, KUBERNETES_CLUSTER_MODEL, API_REQUEST_JOURNEY_MODEL,
    DEPLOYMENT_ROLLING_MODEL, FAILURE_CASCADE_MODEL, AI_AGENT_WORKFLOW_MODEL,
    EVENT_STREAM_MODEL, AUTHENTICATION_FLOW_MODEL, CACHE_HIERARCHY_MODEL,
    BACKUP_RECOVERY_MODEL, ML_TRAINING_PIPELINE_MODEL,
    VECTOR_SEARCH_PIPELINE_MODEL, DISTRIBUTED_CONSENSUS_MODEL,
    DATABASE_TRANSACTION_MODEL, OBSERVABILITY_TRACE_MODEL, COST_OPTIMIZATION_MODEL,
    render_3d_microservices_mesh, render_3d_kubernetes_cluster,
    render_3d_api_request_journey, render_3d_deployment_rolling,
    render_3d_failure_cascade, render_3d_ai_agent_workflow,
    render_3d_event_stream, render_3d_authentication_flow,
    render_3d_cache_hierarchy, render_3d_backup_recovery,
    render_3d_ml_training_pipeline,
    render_3d_vector_search_pipeline, render_3d_distributed_consensus,
    render_3d_database_transaction, render_3d_observability_trace,
    render_3d_cost_optimization,
    PROMPT_TO_PRODUCT_HERO_MODEL, INTEGRATION_ECOSYSTEM_HERO_MODEL,
    LIVE_PRODUCT_DASHBOARD_HERO_MODEL, TRUST_COMPLIANCE_PROOF_HERO_MODEL,
    SOFT_3D_PRODUCT_STAGE_HERO_MODEL,
    render_prompt_to_product_hero, render_integration_ecosystem_hero,
    render_live_product_dashboard_hero, render_trust_compliance_proof_hero,
    render_soft_3d_product_stage_hero,
    QUERY_PLAN_WATERFALL_MODEL, CDC_LOG_STREAM_MODEL, DATA_LINEAGE_GRAPH_MODEL,
    RETRY_BACKOFF_TIMELINE_MODEL, RAG_VECTOR_SPACE_MODEL, AGENT_TOOL_TRACE_MODEL,
    PARTITION_SKEW_VISUALIZER_MODEL, SCHEMA_EVOLUTION_DIFF_MODEL,
    render_query_plan_waterfall, render_cdc_log_stream, render_data_lineage_graph,
    render_retry_backoff_timeline, render_rag_vector_space, render_agent_tool_trace,
    render_partition_skew_visualizer, render_schema_evolution_diff,
    LAYERED_3D_STACK_MODEL, AUDIT_SHIELD_CARD_MODEL, ORBITING_METRIC_RING_MODEL,
    SPLIT_DIFF_TERMINAL_MODEL, VIDEO_SCRUBBER_ZOOM_MODEL, COMMAND_PALETTE_OVERLAY_MODEL,
    render_layered_3d_stack, render_audit_shield_card, render_orbiting_metric_ring,
    render_split_diff_terminal, render_video_scrubber_zoom, render_command_palette_overlay,
    STATE_MACHINE_TRANSITION_MODEL, QUEUE_WORKER_FLOW_MODEL, FANOUT_FANIN_DAG_MODEL,
    AGENT_PLAN_EXECUTION_MODEL, RAG_GROUNDING_CHAIN_MODEL, DATA_CONTRACT_VALIDATION_MODEL,
    DEPENDENCY_IMPACT_BLAST_RADIUS_MODEL, DEPLOYMENT_PROGRESSIVE_DELIVERY_MODEL,
    render_state_machine_transition, render_queue_worker_flow, render_fanout_fanin_dag,
    render_agent_plan_execution, render_rag_grounding_chain, render_data_contract_validation,
    render_dependency_impact_blast_radius, render_deployment_progressive_delivery,
    REALTIME_BACKPRESSURE_RIVER_MODEL, INCIDENT_TIMELINE_RECONSTRUCTION_MODEL,
    PRIVACY_REDACTION_PIPELINE_MODEL, MODEL_EVALUATION_RUBRIC_MODEL,
    render_realtime_backpressure_river, render_incident_timeline_reconstruction,
    render_privacy_redaction_pipeline, render_model_evaluation_rubric,
)

from .new_models import (
    NETWORK_GRAPH_MODEL,
    PIE_DONUT_CHART_MODEL,
    render_network_graph,
    render_pie_donut_chart,
    ISOMETRIC_3D_CARD_MODEL,
    GLOWING_TIMELINE_CHART_MODEL,
    render_isometric_3d_card,
    render_glowing_timeline_chart,
    TERMINAL_TYPING_MODEL,
    GIT_BRANCH_FLOW_MODEL,
    DATA_PIPELINE_3D_MODEL,
    HEATMAP_GRID_MODEL,
    DATABASE_SCHEMA_3D_MODEL,
    SECURITY_LOCK_MATRIX_MODEL,
    render_terminal_typing,
    render_git_branch_flow,
    render_data_pipeline_3d,
    render_heatmap_grid,
    render_database_schema_3d,
    render_security_lock_matrix,
    THREE_D_PIPELINE_FLOW_MODEL, THREE_D_DATABASE_EXPLORER_MODEL,
    ISOMETRIC_3D_ARCHITECTURE_MODEL, HOLOGRAPHIC_TERMINAL_MODEL,
    THREE_D_SECURITY_COMMAND_CENTER_MODEL, ORBITING_3D_SYSTEM_MODEL,
    THREE_D_GIT_UNIVERSE_MODEL, SPLIT_SCREEN_3D_COMPARE_MODEL,
    render_3d_pipeline_flow, render_3d_database_explorer,
    render_isometric_3d_architecture, render_holographic_terminal,
    render_3d_security_command_center, render_orbiting_3d_system,
    render_3d_git_universe, render_split_screen_3d_compare,
)

from .clay_squad_pipeline import MODEL_ID as CLAY_SQUAD_PIPELINE_MODEL, render_scene as render_clay_squad_scene
from .extended_3d_models import MODEL_IDS as EXTENDED_3D_MODEL_IDS, MODEL_LABELS as EXTENDED_3D_MODEL_LABELS, RENDERERS as EXTENDED_3D_RENDERERS

NEW_TIMELINE_VISUAL_MODELS: List[str] = [
    CLAY_SQUAD_PIPELINE_MODEL,
    *EXTENDED_3D_MODEL_IDS,
    PIE_DONUT_CHART_MODEL,
    NETWORK_GRAPH_MODEL,
    ISOMETRIC_3D_CARD_MODEL,
    GLOWING_TIMELINE_CHART_MODEL,
    TERMINAL_TYPING_MODEL,
    GIT_BRANCH_FLOW_MODEL,
    DATA_PIPELINE_3D_MODEL,
    HEATMAP_GRID_MODEL,
    DATABASE_SCHEMA_3D_MODEL,
    SECURITY_LOCK_MATRIX_MODEL,
    THREE_D_PIPELINE_FLOW_MODEL, THREE_D_DATABASE_EXPLORER_MODEL,
    ISOMETRIC_3D_ARCHITECTURE_MODEL, HOLOGRAPHIC_TERMINAL_MODEL,
    THREE_D_SECURITY_COMMAND_CENTER_MODEL, ORBITING_3D_SYSTEM_MODEL,
    THREE_D_GIT_UNIVERSE_MODEL, SPLIT_SCREEN_3D_COMPARE_MODEL,
    EVENT_STREAM_MODEL, AUTHENTICATION_FLOW_MODEL, CACHE_HIERARCHY_MODEL,
    BACKUP_RECOVERY_MODEL, ML_TRAINING_PIPELINE_MODEL,
    VECTOR_SEARCH_PIPELINE_MODEL, DISTRIBUTED_CONSENSUS_MODEL,
    DATABASE_TRANSACTION_MODEL, OBSERVABILITY_TRACE_MODEL, COST_OPTIMIZATION_MODEL,
    PROMPT_TO_PRODUCT_HERO_MODEL, INTEGRATION_ECOSYSTEM_HERO_MODEL,
    LIVE_PRODUCT_DASHBOARD_HERO_MODEL, TRUST_COMPLIANCE_PROOF_HERO_MODEL,
    SOFT_3D_PRODUCT_STAGE_HERO_MODEL,
    QUERY_PLAN_WATERFALL_MODEL, CDC_LOG_STREAM_MODEL, DATA_LINEAGE_GRAPH_MODEL,
    RETRY_BACKOFF_TIMELINE_MODEL, RAG_VECTOR_SPACE_MODEL, AGENT_TOOL_TRACE_MODEL,
    PARTITION_SKEW_VISUALIZER_MODEL, SCHEMA_EVOLUTION_DIFF_MODEL,
    LAYERED_3D_STACK_MODEL, AUDIT_SHIELD_CARD_MODEL, ORBITING_METRIC_RING_MODEL,
    SPLIT_DIFF_TERMINAL_MODEL, VIDEO_SCRUBBER_ZOOM_MODEL, COMMAND_PALETTE_OVERLAY_MODEL,
    STATE_MACHINE_TRANSITION_MODEL, QUEUE_WORKER_FLOW_MODEL, FANOUT_FANIN_DAG_MODEL,
    AGENT_PLAN_EXECUTION_MODEL, RAG_GROUNDING_CHAIN_MODEL, DATA_CONTRACT_VALIDATION_MODEL,
    DEPENDENCY_IMPACT_BLAST_RADIUS_MODEL, DEPLOYMENT_PROGRESSIVE_DELIVERY_MODEL,
    REALTIME_BACKPRESSURE_RIVER_MODEL, INCIDENT_TIMELINE_RECONSTRUCTION_MODEL,
    PRIVACY_REDACTION_PIPELINE_MODEL, MODEL_EVALUATION_RUBRIC_MODEL,
]

VISUAL_MODEL_LABELS: Dict[str, str] = {
    CLAY_SQUAD_PIPELINE_MODEL: "3D Clay Squad Pipeline",
    **EXTENDED_3D_MODEL_LABELS,
    PIE_DONUT_CHART_MODEL: "Pie / Donut Chart",
    NETWORK_GRAPH_MODEL: "Network Graph",
    ISOMETRIC_3D_CARD_MODEL: "3D Isometric Card",
    GLOWING_TIMELINE_CHART_MODEL: "Glowing Timeline Chart",
    TERMINAL_TYPING_MODEL: "Terminal Typing",
    GIT_BRANCH_FLOW_MODEL: "Git Branch Flow",
    DATA_PIPELINE_3D_MODEL: "3D Data Pipeline",
    HEATMAP_GRID_MODEL: "Heatmap Grid",
    DATABASE_SCHEMA_3D_MODEL: "3D Database Schema",
    SECURITY_LOCK_MATRIX_MODEL: "Security Lock Matrix",
    THREE_D_PIPELINE_FLOW_MODEL: "3D Pipeline Flow",
    THREE_D_DATABASE_EXPLORER_MODEL: "3D Database Explorer",
    ISOMETRIC_3D_ARCHITECTURE_MODEL: "Isometric 3D Architecture",
    HOLOGRAPHIC_TERMINAL_MODEL: "Holographic Terminal",
    THREE_D_SECURITY_COMMAND_CENTER_MODEL: "3D Security Command Center",
    ORBITING_3D_SYSTEM_MODEL: "Orbiting 3D System",
    THREE_D_GIT_UNIVERSE_MODEL: "3D Git Universe",
    SPLIT_SCREEN_3D_COMPARE_MODEL: "Split Screen 3D Compare",
    MICROSERVICES_MESH_MODEL: "3D Microservices Mesh",
    KUBERNETES_CLUSTER_MODEL: "3D Kubernetes Cluster",
    API_REQUEST_JOURNEY_MODEL: "3D API Request Journey",
    DEPLOYMENT_ROLLING_MODEL: "3D Rolling Deployment",
    FAILURE_CASCADE_MODEL: "3D Failure Cascade",
    AI_AGENT_WORKFLOW_MODEL: "3D AI Agent Workflow",
    EVENT_STREAM_MODEL: "3D Event Stream",
    AUTHENTICATION_FLOW_MODEL: "3D Authentication Flow",
    CACHE_HIERARCHY_MODEL: "3D Cache Hierarchy",
    BACKUP_RECOVERY_MODEL: "3D Backup & Recovery",
    ML_TRAINING_PIPELINE_MODEL: "3D ML Training Pipeline",
    VECTOR_SEARCH_PIPELINE_MODEL: "3D Vector Search Pipeline",
    DISTRIBUTED_CONSENSUS_MODEL: "3D Distributed Consensus",
    DATABASE_TRANSACTION_MODEL: "3D Database Transaction",
    OBSERVABILITY_TRACE_MODEL: "3D Observability Trace",
    COST_OPTIMIZATION_MODEL: "3D Cost Optimization",
}

VISUAL_MODEL_RENDERERS = {
    CLAY_SQUAD_PIPELINE_MODEL: render_clay_squad_scene,
    **EXTENDED_3D_RENDERERS,
    PIE_DONUT_CHART_MODEL: render_pie_donut_chart,
    NETWORK_GRAPH_MODEL: render_network_graph,
    ISOMETRIC_3D_CARD_MODEL: render_isometric_3d_card,
    GLOWING_TIMELINE_CHART_MODEL: render_glowing_timeline_chart,
    TERMINAL_TYPING_MODEL: render_terminal_typing,
    GIT_BRANCH_FLOW_MODEL: render_git_branch_flow,
    DATA_PIPELINE_3D_MODEL: render_data_pipeline_3d,
    HEATMAP_GRID_MODEL: render_heatmap_grid,
    DATABASE_SCHEMA_3D_MODEL: render_database_schema_3d,
    SECURITY_LOCK_MATRIX_MODEL: render_security_lock_matrix,
    THREE_D_PIPELINE_FLOW_MODEL: render_3d_pipeline_flow,
    THREE_D_DATABASE_EXPLORER_MODEL: render_3d_database_explorer,
    ISOMETRIC_3D_ARCHITECTURE_MODEL: render_isometric_3d_architecture,
    HOLOGRAPHIC_TERMINAL_MODEL: render_holographic_terminal,
    THREE_D_SECURITY_COMMAND_CENTER_MODEL: render_3d_security_command_center,
    ORBITING_3D_SYSTEM_MODEL: render_orbiting_3d_system,
    THREE_D_GIT_UNIVERSE_MODEL: render_3d_git_universe,
    SPLIT_SCREEN_3D_COMPARE_MODEL: render_split_screen_3d_compare,
    MICROSERVICES_MESH_MODEL: render_3d_microservices_mesh,
    KUBERNETES_CLUSTER_MODEL: render_3d_kubernetes_cluster,
    API_REQUEST_JOURNEY_MODEL: render_3d_api_request_journey,
    DEPLOYMENT_ROLLING_MODEL: render_3d_deployment_rolling,
    FAILURE_CASCADE_MODEL: render_3d_failure_cascade,
    AI_AGENT_WORKFLOW_MODEL: render_3d_ai_agent_workflow,
    EVENT_STREAM_MODEL: render_3d_event_stream,
    AUTHENTICATION_FLOW_MODEL: render_3d_authentication_flow,
    CACHE_HIERARCHY_MODEL: render_3d_cache_hierarchy,
    BACKUP_RECOVERY_MODEL: render_3d_backup_recovery,
    ML_TRAINING_PIPELINE_MODEL: render_3d_ml_training_pipeline,
    VECTOR_SEARCH_PIPELINE_MODEL: render_3d_vector_search_pipeline,
    DISTRIBUTED_CONSENSUS_MODEL: render_3d_distributed_consensus,
    DATABASE_TRANSACTION_MODEL: render_3d_database_transaction,
    OBSERVABILITY_TRACE_MODEL: render_3d_observability_trace,
    COST_OPTIMIZATION_MODEL: render_3d_cost_optimization,
    PROMPT_TO_PRODUCT_HERO_MODEL: render_prompt_to_product_hero,
    INTEGRATION_ECOSYSTEM_HERO_MODEL: render_integration_ecosystem_hero,
    LIVE_PRODUCT_DASHBOARD_HERO_MODEL: render_live_product_dashboard_hero,
    TRUST_COMPLIANCE_PROOF_HERO_MODEL: render_trust_compliance_proof_hero,
    SOFT_3D_PRODUCT_STAGE_HERO_MODEL: render_soft_3d_product_stage_hero,
    QUERY_PLAN_WATERFALL_MODEL: render_query_plan_waterfall,
    CDC_LOG_STREAM_MODEL: render_cdc_log_stream,
    DATA_LINEAGE_GRAPH_MODEL: render_data_lineage_graph,
    RETRY_BACKOFF_TIMELINE_MODEL: render_retry_backoff_timeline,
    RAG_VECTOR_SPACE_MODEL: render_rag_vector_space,
    AGENT_TOOL_TRACE_MODEL: render_agent_tool_trace,
    PARTITION_SKEW_VISUALIZER_MODEL: render_partition_skew_visualizer,
    SCHEMA_EVOLUTION_DIFF_MODEL: render_schema_evolution_diff,
    LAYERED_3D_STACK_MODEL: render_layered_3d_stack,
    AUDIT_SHIELD_CARD_MODEL: render_audit_shield_card,
    ORBITING_METRIC_RING_MODEL: render_orbiting_metric_ring,
    SPLIT_DIFF_TERMINAL_MODEL: render_split_diff_terminal,
    VIDEO_SCRUBBER_ZOOM_MODEL: render_video_scrubber_zoom,
    COMMAND_PALETTE_OVERLAY_MODEL: render_command_palette_overlay,
    STATE_MACHINE_TRANSITION_MODEL: render_state_machine_transition,
    QUEUE_WORKER_FLOW_MODEL: render_queue_worker_flow,
    FANOUT_FANIN_DAG_MODEL: render_fanout_fanin_dag,
    AGENT_PLAN_EXECUTION_MODEL: render_agent_plan_execution,
    RAG_GROUNDING_CHAIN_MODEL: render_rag_grounding_chain,
    DATA_CONTRACT_VALIDATION_MODEL: render_data_contract_validation,
    DEPENDENCY_IMPACT_BLAST_RADIUS_MODEL: render_dependency_impact_blast_radius,
    DEPLOYMENT_PROGRESSIVE_DELIVERY_MODEL: render_deployment_progressive_delivery,
    REALTIME_BACKPRESSURE_RIVER_MODEL: render_realtime_backpressure_river,
    INCIDENT_TIMELINE_RECONSTRUCTION_MODEL: render_incident_timeline_reconstruction,
    PRIVACY_REDACTION_PIPELINE_MODEL: render_privacy_redaction_pipeline,
    MODEL_EVALUATION_RUBRIC_MODEL: render_model_evaluation_rubric,
}


# Canonical metadata registry covers every Streamlit visual mode, including
# legacy native modes whose drawing code lives in _topic_canvas itself.
VISUAL_MODEL_REGISTRY = {
    model: {
        "id": model,
        "label": TIMELINE_VISUAL_MODEL_LABELS.get(model, model.replace("_", " ").title()),
        "renderer": VISUAL_MODEL_RENDERERS.get(model) or "core.new_nanopro_renderer:_topic_canvas",
        "intent_defaults": tuple(k for k, v in SCENE_INTENT_DEFAULTS.items() if v == model),
        "semantic_routes": tuple(pattern for target, patterns in ROUTING_RULES if target == model for pattern in patterns),
    }
    for model in VISUAL_MODEL_IDS
}
VISUAL_MODEL_LABELS.update({model: meta["label"] for model, meta in VISUAL_MODEL_REGISTRY.items()})


def extend_visual_model_options(existing: Iterable[str]) -> List[str]:
    """Return existing options plus new models, without duplicate entries."""
    options = list(existing)
    for model in NEW_TIMELINE_VISUAL_MODELS:
        if model not in options:
            options.append(model)
    return options


def render_new_visual_model(
    model: str,
    scene: Dict[str, Any],
    frame: int,
    fps: float,
    size: tuple,
) -> Optional[Any]:
    """Render a new model, or return None for an existing model."""
    renderer = VISUAL_MODEL_RENDERERS.get(model)
    if renderer is None:
        return None
    return renderer(scene, frame, fps, size)
