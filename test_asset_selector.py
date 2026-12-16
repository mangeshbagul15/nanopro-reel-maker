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


def test_background_and_caption_queries_include_each_scene_narration(monkeypatch):
    import core.asset_selector as selector

    queries = {"backgrounds": [], "captions_ui": []}
    original_pick = selector._pick

    def capture_pick(*args, **kwargs):
        category = kwargs.get("category", args[7] if len(args) > 7 else "")
        query = kwargs.get("query", args[4] if len(args) > 4 else "")
        if category in queries:
            queries[category].append(str(query).lower())
        return original_pick(*args, **kwargs)

    monkeypatch.setattr(selector, "_pick", capture_pick)
    selector.select_reel_assets(
        "general analytics overview",
        "data_engineering",
        2,
        roles=["content", "content"],
        scene_contexts=[
            {"title": "Battery anode stability", "narration": "Lithium ions cross the porous membrane."},
            {"title": "Rainforest canopy diversity", "narration": "Toucans and orchids depend on upper forest layers."},
        ],
    )

    assert len(queries["backgrounds"]) == 2
    assert len(queries["captions_ui"]) == 2
    assert all("battery" in query for query in [queries["backgrounds"][0], queries["captions_ui"][0]])
    assert all("rainforest" in query for query in [queries["backgrounds"][1], queries["captions_ui"][1]])


def test_layouts_select_relevant_additional_visual_categories_without_repeats():
    from core.asset_selector import asset_summary

    layouts = [
        "hero_alert_card", "pipeline", "timeline", "compare", "terminal_log_view",
        "checklist_takeaway", "radar", "hub", "layers", "pipeline",
    ]
    selection = select_reel_assets(
        "Kafka consumer groups, partition lag and recovery",
        "streaming",
        len(layouts),
        roles=["hook"] + ["content"] * (len(layouts) - 2) + ["summary"],
        archetypes=layouts,
        scene_contexts=[
            {"title": f"{layout} about Kafka lag", "narration": "Partition progress stays visible while consumers recover."}
            for layout in layouts
        ],
    )

    visuals = selection["scene_visuals"]
    categories = [visual["category"] for visual in visuals]
    assert categories == [
        "infographics", "flow_nodes_edges", "timelines", "comparison_matrices",
        "screen_recordings", "takeaway_summaries", "heatmaps", "mindmaps",
        "roadmaps", "flow_nodes_edges",
    ]
    assert all(visual and visual["path"] for visual in visuals)
    assert len({visual["asset_id"] for visual in visuals}) == len(visuals)
    assert "scene visuals" in asset_summary(selection)


def test_dark_backgrounds_cover_diverse_families_and_avoid_light_grid():
    import core.asset_selector as selector

    bgs = selector._indexed().get("backgrounds", [])
    assert len(bgs) >= 700
    assert not any("light_grid" in str(a.get("path", "")).lower() for a in bgs)
    families = {
        str(a.get("path", "")).split("/")[-1].split("_")[0]
        for a in bgs
    }
    assert len(families) >= 12
    sel = selector.select_reel_assets(
        "Snowflake Lakehouse ETL Streaming Architecture",
        "data_engineering",
        8,
        roles=["hook"] + ["content"] * 6 + ["summary"],
    )
    picked = [str(b.get("path", "")) for b in sel.get("backgrounds", []) if b]
    assert len(picked) == 8 and len(set(picked)) == 8
    assert not any("light_grid" in p.lower() for p in picked)


def test_star_snowflake_warehouse_blocks_unrelated_rag_or_linux_bleed():
    sel = select_reel_assets(
        "Data Warehousing & Dimensional Modeling: Schema Design (Star Schema vs Snowflake Schema)",
        "databases",
        10,
        roles=["hook"] + ["content"] * 8 + ["summary"],
        archetypes=["hero_alert_card", "step_timeline_card", "layers", "compare", "pipeline", "hub", "radar", "split_vs_hook", "checklist_takeaway", "cta_summary_card"],
        scene_contexts=[
            {"title": "Star Schema Structure", "narration": "Central fact table direct dimensions se judti hai"},
            {"title": "Snowflake Schema Performance", "narration": "Snowflake mein joins badhte hain toh performance hit hota hai"},
            {"title": "Snowflake Best Use", "narration": "Storage aur integrity ke liye Snowflake chuno"},
        ] * 4,
    )
    bad = ("rag", "embedding", "chunking", "linux", "bash", "cron")
    for key in ("3d_motion", "captions_ui", "backgrounds"):
        paths = [str((a or {}).get("path", "")).lower() for a in sel.get(key, []) if a]
        assert not any(any(b in p for b in bad) for p in paths), f"{key} leaked off-topic assets: {paths}"


def test_brand_icons_and_new_motion_categories_selected_without_bleed():
    import core.asset_selector as selector

    indexed = selector._indexed()
    for cat in ("interactive_process_motion", "data_storytelling_motion", "micro_interactions_motion", "logos_brands"):
        assert len(indexed.get(cat, [])) >= 64, f"Missing {cat} in selector manifest"

    sel = selector.select_reel_assets(
        "Snowflake Lakehouse & Apache Airflow ETL Pipeline",
        "data_engineering",
        6,
        roles=["hook", "content", "content", "trap", "content", "summary"],
        scene_contexts=[
            {"title": "Snowflake Schema", "narration": "Snowflake schema handles cloud warehouse queries"},
            {"title": "Airflow DAG", "narration": "Apache Airflow orchestrates daily ETL pipelines"},
            {"title": "Pipeline Flow", "narration": "Data flows continuously through interactive stages"},
            {"title": "Alert Watch", "narration": "Catch schema drift alerts automatically"},
            {"title": "Micro Steps", "narration": "Fast verification keeps SLA clean"},
            {"title": "Summary", "narration": "Review metrics and optimize queries"},
        ],
    )
    bad = ("rag", "embedding", "chunking", "linux", "bash", "cron")
    im_cats = {str((m or {}).get("category", "")) for m in sel.get("interactive_motions", []) if m}
    assert im_cats & {"interactive_process_motion", "data_storytelling_motion", "micro_interactions_motion"}
    assert all(not any(b in str((m or {}).get("path", "")).lower() for b in bad) for m in sel.get("interactive_motions", []))
    assert len(sel.get("brand_logos") or []) == 6 and all(sel["brand_logos"])
    all_scene_icons = [str(i.get("path", "")).lower() for grp in sel["icons_by_scene"] for i in grp if i]
    assert any("airflow" in p or "snowflake" in p or "logos_" in p or "devicon" in p or "simple-icons" in p for p in all_scene_icons)


def test_extended_10_categories_and_real_brand_badges_indexed():
    import json
    from pathlib import Path
    import core.asset_selector as selector

    rt = json.loads((Path(__file__).resolve().parent / "assets" / "manifest_selector.json").read_text(encoding="utf-8"))
    assert int(rt.get("total_indexed", 0)) >= 269600
    assert len(rt.get("categories", {})) >= 270

    indexed = selector._indexed()
    for cat in (
        "file_transfer_streams", "warehouse_star_schemas", "sql_execution_plans",
        "python_execution_traces", "audit_compliance_seals", "zero_trust_gates",
        "bi_drilldown_cards", "interactive_alert_popups", "etl_pipeline_stages",
        "emoji_reaction_stickers", "laptop_web_demos", "viewport_scroll_frames",
        "callout_annotations", "interactive_cursor_buttons",
        "before_after_slider_cards", "marker_callout_draws", "bento_tile_grids",
        "kinetic_helix_tunnels", "browser_highlighter_demos", "extrude_typography_stats",
        "claude_ai_agents", "database_cylinders_3d", "server_rack_clusters",
        "network_vpc_tunnels", "mobile_app_devices", "git_branch_workflows",
    ):
        assert len(indexed.get(cat, [])) >= 16, f"Missing new category {cat} in selector manifest"

    sel = selector.select_reel_assets(
        "Snowflake Python Airflow S3 Parquet Data Transfer",
        "data_engineering",
        6,
        scene_contexts=[
            {"title": "S3 File Transfer", "narration": "Copy Parquet files from AWS S3 to Snowflake"},
            {"title": "Python Validation", "narration": "Python checks schema drift alerts"},
            {"title": "Airflow Orchestration", "narration": "Apache Airflow triggers downstream SQL execution"},
            {"title": "Audit Compliance", "narration": "RBI compliance and PII encryption active"},
            {"title": "Power BI KPIs", "narration": "BI analytics dashboard updates live"},
            {"title": "Summary", "narration": "End-to-end automated pipeline"},
        ],
    )
    badges = [b for b in (sel.get("brand_badges") or []) if b]
    assert badges, "Expected real brand_badges from icons_cache"
    assert any("SNOWFLAKE" in b["label"] or "PYTHON" in b["label"] or "AIRFLOW" in b["label"] for b in badges)
    ext_cats = {str((e or {}).get("category", "")) for e in (sel.get("extended_visuals") or []) if e}
    assert ext_cats & {
        "file_transfer_streams", "warehouse_star_schemas", "sql_execution_plans",
        "python_execution_traces", "audit_compliance_seals", "zero_trust_gates",
        "bi_drilldown_cards", "interactive_alert_popups", "etl_pipeline_stages",
    }




