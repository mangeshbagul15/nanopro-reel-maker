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


def test_streamlit_and_unified_registry_have_all_69_same_visual_models():
    assert len(VISUAL_MODEL_IDS) == 69
    assert len(TIMELINE_VISUAL_MODELS) == 70  # includes the Auto control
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
    for model in ("network_graph", "3d_microservices_mesh", "3d_kubernetes_cluster", "3d_api_request_journey", "3d_deployment_rolling", "3d_failure_cascade", "3d_ai_agent_workflow", "3d_event_stream", "3d_authentication_flow", "3d_cache_hierarchy", "3d_backup_recovery", "3d_ml_training_pipeline"):
        normalized = validate_visual_payload(model, {"title": "Water cycle"})
        assert normalized["_visual_validation"]["fallback_used"]
        assert normalized["edges"]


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
