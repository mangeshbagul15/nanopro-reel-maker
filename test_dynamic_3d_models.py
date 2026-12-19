"""Regression coverage for the topic-agnostic dynamic 3D visual family."""
from PIL import Image

from core.dynamic_3d_models import (
    render_3d_microservices_mesh,
    render_3d_kubernetes_cluster,
    render_3d_api_request_journey,
    render_3d_deployment_rolling,
    render_3d_failure_cascade,
    render_3d_ai_agent_workflow,
    render_3d_event_stream,
    render_3d_authentication_flow,
    render_3d_cache_hierarchy,
    render_3d_backup_recovery,
    render_3d_ml_training_pipeline,
    render_3d_vector_search_pipeline,
    render_3d_distributed_consensus,
    render_3d_database_transaction,
    render_3d_observability_trace,
    render_3d_cost_optimization,
    render_prompt_to_product_hero, render_integration_ecosystem_hero,
    render_live_product_dashboard_hero, render_trust_compliance_proof_hero,
    render_soft_3d_product_stage_hero,
    render_query_plan_waterfall, render_cdc_log_stream, render_data_lineage_graph,
    render_retry_backoff_timeline, render_rag_vector_space, render_agent_tool_trace,
    render_partition_skew_visualizer, render_schema_evolution_diff,
    render_layered_3d_stack, render_audit_shield_card, render_orbiting_metric_ring,
    render_split_diff_terminal, render_video_scrubber_zoom, render_command_palette_overlay,
    render_state_machine_transition, render_queue_worker_flow, render_fanout_fanin_dag,
    render_agent_plan_execution, render_rag_grounding_chain, render_data_contract_validation,
    render_dependency_impact_blast_radius, render_deployment_progressive_delivery,
    render_realtime_backpressure_river, render_incident_timeline_reconstruction,
    render_privacy_redaction_pipeline, render_model_evaluation_rubric,
)
from core.model_registry import render_new_visual_model, VISUAL_MODEL_RENDERERS


MODELS = {
    "3d_microservices_mesh": render_3d_microservices_mesh,
    "3d_kubernetes_cluster": render_3d_kubernetes_cluster,
    "3d_api_request_journey": render_3d_api_request_journey,
    "3d_deployment_rolling": render_3d_deployment_rolling,
    "3d_failure_cascade": render_3d_failure_cascade,
    "3d_ai_agent_workflow": render_3d_ai_agent_workflow,
    "3d_event_stream": render_3d_event_stream,
    "3d_authentication_flow": render_3d_authentication_flow,
    "3d_cache_hierarchy": render_3d_cache_hierarchy,
    "3d_backup_recovery": render_3d_backup_recovery,
    "3d_ml_training_pipeline": render_3d_ml_training_pipeline,
    "3d_vector_search_pipeline": render_3d_vector_search_pipeline,
    "3d_distributed_consensus": render_3d_distributed_consensus,
    "3d_database_transaction": render_3d_database_transaction,
    "3d_observability_trace": render_3d_observability_trace,
    "3d_cost_optimization": render_3d_cost_optimization,
    "prompt_to_product_hero": render_prompt_to_product_hero,
    "integration_ecosystem_hero": render_integration_ecosystem_hero,
    "live_product_dashboard_hero": render_live_product_dashboard_hero,
    "trust_compliance_proof_hero": render_trust_compliance_proof_hero,
    "soft_3d_product_stage_hero": render_soft_3d_product_stage_hero,
    "query_plan_waterfall": render_query_plan_waterfall,
    "cdc_log_stream": render_cdc_log_stream,
    "data_lineage_graph": render_data_lineage_graph,
    "retry_backoff_timeline": render_retry_backoff_timeline,
    "rag_vector_space": render_rag_vector_space,
    "agent_tool_trace": render_agent_tool_trace,
    "partition_skew_visualizer": render_partition_skew_visualizer,
    "schema_evolution_diff": render_schema_evolution_diff,
    "layered_3d_stack": render_layered_3d_stack,
    "audit_shield_card": render_audit_shield_card,
    "orbiting_metric_ring": render_orbiting_metric_ring,
    "split_diff_terminal": render_split_diff_terminal,
    "video_scrubber_zoom": render_video_scrubber_zoom,
    "command_palette_overlay": render_command_palette_overlay,
    "state_machine_transition": render_state_machine_transition,
    "queue_worker_flow": render_queue_worker_flow,
    "fanout_fanin_dag": render_fanout_fanin_dag,
    "agent_plan_execution": render_agent_plan_execution,
    "rag_grounding_chain": render_rag_grounding_chain,
    "data_contract_validation": render_data_contract_validation,
    "dependency_impact_blast_radius": render_dependency_impact_blast_radius,
    "deployment_progressive_delivery": render_deployment_progressive_delivery,
    "realtime_backpressure_river": render_realtime_backpressure_river,
    "incident_timeline_reconstruction": render_incident_timeline_reconstruction,
    "privacy_redaction_pipeline": render_privacy_redaction_pipeline,
    "model_evaluation_rubric": render_model_evaluation_rubric,
}


def test_every_dynamic_model_renders_custom_topic_data():
    scene = {
        "title": "Community Garden Watering",
        "subtitle": "A domain unrelated to software infrastructure",
        "nodes": [
            {"id": "sensor", "label": "Soil Sensor", "status": "DRY"},
            {"id": "controller", "label": "Garden Controller", "metric": "42% moisture"},
            {"id": "valve", "label": "Water Valve", "status": "OPEN"},
        ],
        "edges": [{"from": "sensor", "to": "controller", "label": "telemetry"}, ["controller", "valve", "activate"]],
        "metric": "Save water · keep plants healthy",
    }
    for name, renderer in MODELS.items():
        for frame in (0, 15):
            result = renderer(scene, frame, 30, (540, 960))
            assert isinstance(result, Image.Image)
            assert result.size == (540, 960)
            assert result.getbbox() == (0, 0, 540, 960)
        assert name in VISUAL_MODEL_RENDERERS
        assert render_new_visual_model(name, scene, 10, 30, (360, 640)).size == (360, 640)


def test_renderers_fallback_with_missing_or_sparse_data():
    for renderer in MODELS.values():
        result = renderer({}, 0, 30, (320, 568))
        assert result.size == (320, 568)
