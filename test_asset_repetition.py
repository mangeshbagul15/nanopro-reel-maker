from core.asset_selector import select_reel_assets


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
    assert all(2 <= len(group) <= 4 for group in icon_groups)
    assert len({len(group) for group in icon_groups}) >= 3
