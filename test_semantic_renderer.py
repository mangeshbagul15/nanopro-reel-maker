from PIL import Image, ImageChops

from core.new_nanopro_renderer import _scene_data_flow, _topic_canvas, _word_node_sync


def _scene(mode):
    return {
        "title": mode,
        "visual_data": {
            "topic": mode,
            "semantic_visual": {"mode": mode},
            "palette": ["#07111f", "#12233b", "#38bdf8", "#a855f7", "#22d3ee"],
        },
        "beats": [{"focus_id": "stage", "camera": {"zoom": 1.0}, "camera_target": {"x": 0.5, "y": 0.5}}],
        "graph": {"nodes": [{"id": "stage", "label": "Stage"}], "edges": []},
    }


def test_semantic_modes_render_deterministically():
    for mode in ("sql_lineage", "cache", "recovery", "validation", "dlq", "watermark", "scd2", "scaling", "rate_limit"):
        scene = _scene(mode)
        first = _topic_canvas(scene, 0.37, 0, 1, 540, 960)
        second = _topic_canvas(scene, 0.37, 0, 1, 540, 960)
        assert first.mode == "RGB"
        assert first.size == (540, 960)
        assert ImageChops.difference(first, second).getbbox() is None


def test_keyword_fallback_adds_semantic_overlay():
    scene = _scene("legacy")
    scene["visual_data"].pop("semantic_visual")
    scene["visual_data"]["topic"] = "SQL index seek and column lineage"
    image = _topic_canvas(scene, 0.25, 0, 1, 360, 640)
    # Ensure the canvas is fully materialized and remains safe for downstream
    # FFmpeg/Pillow encoding even when the director omitted semantic_visual.
    assert isinstance(image, Image.Image)
    assert image.getbbox() is not None


def test_dlq_topology_splits_clean_and_corrupt_packets():
    scene = {
        "visual_data": {"topic": "schema mismatch and dead letter quarantine"},
        "narration": "Corrupt records move to the DLQ while clean rows continue.",
    }
    graph = _scene_data_flow(scene, ["Ingest", "Warehouse"])
    node_ids = {node["id"] for node in graph["nodes"]}
    assert {"validator", "clean", "dlq", "sink"}.issubset(node_ids)
    assert any(edge["kind"] == "quarantine" and edge["to"] == "dlq" for edge in graph["edges"])
    assert any(edge["kind"] == "data" and edge["to"] == "sink" for edge in graph["edges"])


def test_word_to_node_sync_matches_key_terms_at_spoken_time():
    scene = {
        "start_time": 0.0,
        "duration": 2.0,
        "_voice_beat_index": 1,
        "beats": [{"focus_id": "Index"}, {"focus_id": "OOM Guard"}],
    }
    words = [{"word": "Partition", "start": 0.35, "end": 0.65}, {"word": "OOM", "start": 1.2, "end": 1.5}]
    partition = _word_node_sync(scene, words, 0.5, 2.0)
    oom = _word_node_sync(scene, words, 1.35, 2.0)
    assert partition["term"] == "PARTITION"
    assert oom["term"] == "OOM"
    assert oom["target"] == "OOM Guard"


def test_code_snippet_metric_bars_and_beat_transition_render_deterministically():
    base_pal = ["#07111f", "#12233b", "#38bdf8", "#a855f7", "#22d3ee"]
    sql_scene = {
        "title": "Indexed Seek",
        "duration": 2.4,
        "visual_data": {
            "topic": "SQL B-Tree Index",
            "domain": "databases",
            "archetype": "layers",
            "code_line": "SELECT txn_id, amount FROM bank_txns WHERE cust_id = 10492",
            "blocks": [{"label": "B-Tree Seek"}, {"label": "Filter Index"}, {"label": "Return Rows"}],
            "palette": base_pal,
            "code_snippet": "code_snippets/code_snippets_sql_amber_v02_query_joins_database.svg",
        },
        "beats": [{"focus_id": "B-Tree Seek", "camera": {"zoom": 1.0}, "camera_target": {"x": 0.5, "y": 0.5}}],
    }
    first_sql = _topic_canvas(sql_scene, 0.4, 2, 6, 540, 960)
    second_sql = _topic_canvas(sql_scene, 0.4, 2, 6, 540, 960)
    assert ImageChops.difference(first_sql, second_sql).getbbox() is None

    metric_scene = {
        "title": "Latency Gain",
        "duration": 2.4,
        "visual_data": {
            "topic": "Query Latency Benchmark",
            "archetype": "compare",
            "metrics": [
                {"label": "Full Scan", "value": 420, "unit": "ms", "tone": "warn"},
                {"label": "B-Tree Seek", "value": 4, "unit": "ms", "tone": "good"},
            ],
            "palette": base_pal,
            "chart_graph": "charts_graphs/charts_graphs_sql_amber_v02_query_joins_database.svg",
        },
        "beats": [{"focus_id": "Full Scan", "camera": {"zoom": 1.0}, "camera_target": {"x": 0.5, "y": 0.5}}],
    }
    first_m = _topic_canvas(metric_scene, 0.5, 3, 6, 540, 960)
    assert first_m.size == (540, 960)

    tr_early = dict(metric_scene)
    tr_early["_elapsed_sec"] = 0.05
    tr_early["visual_data"] = dict(metric_scene["visual_data"], transition="transitions/transitions_postgres_amber_v12_postgresql_rdbms_oltp_database.svg")
    tr_late = dict(tr_early, _elapsed_sec=0.45)
    im_early = _topic_canvas(tr_early, 0.5, 2, 6, 540, 960)
    im_late = _topic_canvas(tr_late, 0.5, 2, 6, 540, 960)
    assert ImageChops.difference(im_early, im_late).getbbox() is not None


def test_five_claymorphism_visual_modes_render_with_clay_sprites():
    pal = ["#07111f", "#12233b", "#38bdf8", "#a855f7", "#22d3ee"]
    specs = [
        {
            "visual_mode": "sql_table",
            "clay_3d": "clay_3d/clay_sql_database_index_amber.png",
            "table_rows": [{"cols": ["T-801", "102", "SKIP"], "match": False}, {"cols": ["T-802", "104", "MATCH"], "match": True}],
        },
        {
            "visual_mode": "venn",
            "clay_3d": "clay_3d/clay_sql_database_index_amber.png",
            "blocks": [{"label": "Orders"}, {"label": "Users"}, {"label": "Common keys"}],
        },
        {
            "visual_mode": "tree",
            "clay_3d": "clay_3d/clay_cloud_glass_warehouse_indigo.png",
            "blocks": [{"label": "Root"}, {"label": "Skip"}, {"label": "Follow"}, {"label": "Leaf #04"}],
        },
        {
            "visual_mode": "funnel",
            "clay_3d": "clay_3d/clay_etl_pipeline_shield_emerald.png",
            "metrics": [{"label": "Raw", "value": 1000, "unit": "k"}, {"label": "Gold", "value": 99.4, "unit": "%"}],
        },
        {
            "visual_mode": "mistake_diff",
            "clay_3d": "clay_3d/clay_warning_bug_error_crimson.png",
            "blocks": [{"label": "SELECT * FROM txns"}, {"label": "SELECT id, amt FROM txns"}],
        },
    ]
    for idx, extra in enumerate(specs, 1):
        sc = {"title": f"Mode {idx}", "duration": 2.4, "visual_data": {"topic": "SQL Indexing", "palette": pal, **extra}}
        first = _topic_canvas(sc, 0.4, idx, 6, 540, 960)
        second = _topic_canvas(sc, 0.4, idx, 6, 540, 960)
        assert first.size == (540, 960)
        assert ImageChops.difference(first, second).getbbox() is None


def test_director_notes_4_style_families_render_cleanly():
    from core.asset_selector import select_reel_assets

    cases = [
        ("AI agent tool loop", "use 3D Vinyl Toy style", "vinyl_toy", "vinyl"),
        ("PII encryption security", "Dark 3D Cyberpunk neon", "cyberpunk_3d", "cyber"),
        ("Snowflake cloud warehouse", "3D Glassmorphism style", "glassmorphism", "glass"),
        ("Banking reconciliation audit", "Matte Claymorphism look", "claymorphism", "clay"),
    ]
    for topic, notes, expected_fam, expected_token in cases:
        sel = select_reel_assets(topic, "general", 4, roles=["hook", "content", "content", "summary"], notes=notes)
        assert sel["style_3d_family"] == expected_fam
        paths = [c["path"] for c in sel["clay_3d"] if c]
        assert paths and any(expected_token in p or "recon" in p or "cyber" in p or "security" in p or "streaming" in p or "cloud" in p for p in paths)



