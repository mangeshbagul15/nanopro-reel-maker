from core.asset_selector import select_reel_assets
from core.new_nanopro_flow import generate_new_timeline


def test_auto_and_short_pacing_stay_in_retention_window():
    topic = "ETL pipeline failed at 9 AM; check Airflow and Snowflake logs, notify compliance, run a fallback"
    for mode in ("auto", "short"):
        timeline = generate_new_timeline(topic, duration_mode=mode, voice="hi-IN-MadhurNeural")
        total = sum(float(scene["duration"]) for scene in timeline["scenes"])
        assert 45.0 <= total <= 55.0


def test_sfx_rotation_avoids_adjacent_repeats():
    selection = select_reel_assets(
        "ETL pipeline incident",
        "data_engineering",
        8,
        roles=["hook"] + ["content"] * 6 + ["summary"],
    )
    assert all(a != b for a, b in zip(selection["sfx"], selection["sfx"][1:]))
