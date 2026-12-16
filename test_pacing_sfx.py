from core.asset_selector import select_reel_assets
from core.new_nanopro_flow import generate_new_timeline


def test_auto_and_short_pacing_stay_in_retention_window():
    rich_topic = "ETL pipeline failed at 9 AM; check Airflow and Snowflake logs, notify compliance, run a fallback"
    simple_topic = "SQL WHERE vs HAVING"
    short_tl = generate_new_timeline(rich_topic, duration_mode="short", voice="hi-IN-MadhurNeural")
    short_total = round(sum(float(scene["duration"]) for scene in short_tl["scenes"]), 2)
    assert 18.0 <= short_total <= 32.0
    assert 8 <= len(short_tl["scenes"]) <= 14

    simple_tl = generate_new_timeline(simple_topic, duration_mode="auto", voice="hi-IN-MadhurNeural")
    simple_total = round(sum(float(scene["duration"]) for scene in simple_tl["scenes"]), 2)
    assert 20.0 <= simple_total <= 30.5
    assert 8 <= len(simple_tl["scenes"]) <= 12

    rich_tl = generate_new_timeline(rich_topic, duration_mode="auto", voice="hi-IN-MadhurNeural")
    rich_total = round(sum(float(scene["duration"]) for scene in rich_tl["scenes"]), 2)
    assert 29.0 <= rich_total <= 44.0
    assert 13 <= len(rich_tl["scenes"]) <= 18
    assert len(simple_tl["scenes"]) < len(rich_tl["scenes"])


def test_sfx_rotation_avoids_adjacent_repeats():
    selection = select_reel_assets(
        "ETL pipeline incident",
        "data_engineering",
        8,
        roles=["hook"] + ["content"] * 6 + ["summary"],
    )
    assert all(a != b for a, b in zip(selection["sfx"], selection["sfx"][1:]))
