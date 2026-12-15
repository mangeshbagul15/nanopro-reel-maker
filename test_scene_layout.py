from core.new_nanopro_flow import route_scene_layout


def test_hook_routes_to_hero_or_split_layout():
    assert route_scene_layout(0, 8, role="hook", stage="incident") == "hero_alert_card"
    assert route_scene_layout(0, 8, role="hook", stage="compare two options", prefer_compare=True) == "split_vs_hook"


def test_middle_scenes_route_by_narrative_job():
    assert route_scene_layout(1, 8, stage="check Airflow logs") == "terminal_log_view"
    assert route_scene_layout(2, 8, stage="data pipeline flow") == "dag_flow_pipeline"
    assert route_scene_layout(3, 8, stage="manual recovery step") == "step_timeline_card"


def test_final_scene_routes_to_summary_layout():
    assert route_scene_layout(7, 8, role="summary", stage="takeaway") == "checklist_takeaway"
    assert route_scene_layout(7, 8, role="summary", stage="save and follow") == "cta_summary_card"
