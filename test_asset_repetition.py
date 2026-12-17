from core.asset_selector import select_reel_assets, _indexed
from core.new_nanopro_flow import _style_rotation


def test_motion_and_icons_are_unique_per_scene():
    contexts = [
        {"title": "Hook", "stage": "incident alert", "narration": "ETL crashed"},
        {"title": "Logs", "stage": "Airflow logs", "narration": "check OOM error"},
        {"title": "Impact", "stage": "data impact", "narration": "staging tables"},
        {"title": "Alert", "stage": "stakeholders", "narration": "notify compliance"},
        {"title": "Fallback", "stage": "incremental load", "narration": "hotfix node"},
        {"title": "Sanity", "stage": "validation", "narration": "row counts and keys"},
        {"title": "Submit", "stage": "report export", "narration": "upload portal"},
        {"title": "Summary", "stage": "post mortem", "narration": "monitoring and runbook"},
    ]
    selection = select_reel_assets(
        "ETL data engineering incident",
        "data_engineering",
        8,
        roles=["hook"] + ["content"] * 6 + ["summary"],
        archetypes=["hero_alert_card", "terminal_log_view", "dag_flow_pipeline", "step_timeline_card", "step_timeline_card", "step_timeline_card", "step_timeline_card", "checklist_takeaway"],
        scene_contexts=contexts,
    )
    motion_ids = [item["asset_id"] for item in selection["motion"] if item]
    background_ids = [item["asset_id"] for item in selection["backgrounds"] if item]
    caption_ids = [item["asset_id"] for item in selection["captions_ui"] if item]
    icon_groups = [[item["asset_id"] for item in group] for group in selection["icons_by_scene"]]
    icon_ids = [asset_id for group in icon_groups for asset_id in group]
    assert len(motion_ids) == len(set(motion_ids))
    assert len(background_ids) == len(set(background_ids))
    assert len(caption_ids) == len(set(caption_ids))
    assert len(icon_ids) == len(set(icon_ids))
    assert all(len(group) == 4 for group in icon_groups)


def test_runtime_catalog_has_deeper_visual_and_transition_pools():
    indexed = _indexed()
    for category, minimum in {
        "backgrounds": 1400,
        "3d_motion": 1400,
        "captions_ui": 1400,
        "transitions": 700,
        "flow_nodes_edges": 450,
        "interactive_process_motion": 350,
        "data_storytelling_motion": 350,
    }.items():
        assert len(indexed.get(category, [])) >= minimum, category
    assert len(indexed.get("chat_bubbles", [])) >= 64


def test_scene_style_rotation_is_topic_specific_and_repeatable():
    first = _style_rotation("AWS Lambda", "", False)
    assert first == _style_rotation("AWS Lambda", "", False)
    assert first != _style_rotation("Snowflake warehouse", "", False)
    assert _style_rotation("AWS Lambda", "new visual treatment", True) != _style_rotation("AWS Lambda", "", False)
