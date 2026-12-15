from core.asset_selector import (
    _remove_topic_bleed,
    _topic_bleed_penalty,
    select_reel_assets,
)


def _asset(asset_id, tags):
    return {
        "asset_id": asset_id,
        "path": f"captions_ui/{asset_id}.svg",
        "category": "captions_ui",
        "semantic_tags": tags,
    }


def test_topic_specific_caption_gets_penalty_when_subject_is_absent():
    redis_badge = _asset("step_badge_emerald_redis_cache", ["step", "badge", "emerald", "redis", "cache"])
    assert _topic_bleed_penalty(redis_badge, "ETL Airflow Snowflake logs", ["etl", "airflow", "snowflake", "logs"], "captions_ui") > 0


def test_generic_caption_survives_strict_topic_filter():
    generic = _asset("step_badge_emerald_01", ["step", "badge", "emerald"])
    assert _remove_topic_bleed([generic], "ETL Airflow", ["etl", "airflow"], "captions_ui") == [generic]


def test_relevant_topic_specific_caption_is_retained():
    etl_badge = _asset("step_badge_emerald_etl_pipeline", ["step", "badge", "emerald", "etl", "pipeline"])
    redis_badge = _asset("step_badge_emerald_redis_cache", ["step", "badge", "emerald", "redis", "cache"])
    result = _remove_topic_bleed([etl_badge, redis_badge], "ETL pipeline recovery", ["etl", "pipeline"], "captions_ui")
    assert etl_badge in result
    assert redis_badge not in result


def test_etl_selection_does_not_bleed_unmentioned_products_into_captions():
    selection = select_reel_assets(
        "ETL pipeline failed; check Airflow and Snowflake logs, run a delta load, use a validated snapshot",
        "data_engineering",
        8,
        roles=["hook", "content", "trap", "content", "content", "content", "content", "summary"],
    )
    paths = [str(item.get("path", "")).lower() for item in selection["captions_ui"] if item]
    assert not any(any(term in path for term in ("redis", "powerbi", "pandas", "numpy")) for path in paths)
