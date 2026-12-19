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


def test_clay_match_threshold_and_auto_fallback_without_network(monkeypatch):
    from core import asset_selector, clay_sprite_gen

    pool = asset_selector._indexed().get("clay_3d", [])
    assert len(pool) >= 13
    hit, score = clay_sprite_gen.best_clay_match("SQL B-Tree Index Query", pool, style_family="claymorphism")
    assert hit and score >= 0.45

    miss, miss_score = clay_sprite_gen.best_clay_match("Zookeeper QuorumPaxos Election", pool, style_family="claymorphism")
    assert miss is not None and miss_score < 0.45

    monkeypatch.setattr(clay_sprite_gen, "_generate_gemini_image_bytes", lambda _p, _k: None)
    res = clay_sprite_gen.ensure_topic_clay_sprite(
        "Zookeeper Quorum Election",
        auto_generate=False,
        sync_full_manifest=False,
        upload_r2=False,
    )
    assert res["status"] == "fallback_existing"
    assert res["asset"] is not None


def test_ensure_topic_clay_sprite_generates_registers_and_backs_up(monkeypatch):
    import io
    import json
    import tempfile
    from pathlib import Path
    from PIL import Image
    from core import asset_selector, clay_sprite_gen, uploader

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        clay_dir = tmp / "clay_3d"
        sel_p = tmp / "manifest_selector.json"
        rt_p = tmp / "manifest_runtime.json"
        sel_p.write_text(json.dumps({"assets": [], "categories": {}}), encoding="utf-8")
        rt_p.write_text(json.dumps({"total_indexed": 254883, "assets": [], "categories": {}}), encoding="utf-8")

        monkeypatch.setattr(clay_sprite_gen, "CLAY_DIR", clay_dir)
        monkeypatch.setattr(clay_sprite_gen, "MANIFEST_SELECTOR_PATH", sel_p)
        monkeypatch.setattr(clay_sprite_gen, "MANIFEST_RUNTIME_PATH", rt_p)
        monkeypatch.setattr(clay_sprite_gen, "MANIFEST_FULL_PATH", tmp / "missing_full.json")
        monkeypatch.setattr(clay_sprite_gen, "MANIFEST_COMPACT_PATH", tmp / "missing_compact.json")
        monkeypatch.setattr(asset_selector, "_indexed", lambda: {"clay_3d": []})

        # Create a 64x64 test studio image: dark background #070B14 + cyan rounded square at center
        img = Image.new("RGB", (64, 64), (7, 11, 20))
        for y in range(16, 48):
            for x in range(16, 48):
                img.putpixel((x, y), (56, 189, 248))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()

        monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key")
        monkeypatch.setattr(clay_sprite_gen, "_generate_gemini_image_bytes", lambda _p, _k: png_bytes)
        r2_calls = []
        monkeypatch.setattr(
            clay_sprite_gen,
            "backup_clay_to_r2",
            lambda p, meta: r2_calls.append((p.name, list(meta.get("semantic_tags") or []))) or True,
        )

        res = clay_sprite_gen.ensure_topic_clay_sprite(
            "Zookeeper Quorum Consensus",
            domain="data_engineering",
            style_family="claymorphism",
            auto_generate=True,
            sync_full_manifest=False,
            upload_r2=True,
        )
        assert res["status"] == "generated"
        assert res["r2_backup"] is True
        assert r2_calls and r2_calls[0][0].startswith("claymorphism_zookeeper")

        out_png = clay_dir / Path(res["asset"]["path"]).name
        assert out_png.exists()
        saved = Image.open(out_png).convert("RGBA")
        assert saved.getpixel((0, 0))[3] == 0
        assert saved.getpixel((32, 32))[3] >= 200

        sel_data = json.loads(sel_p.read_text(encoding="utf-8"))
        rt_data = json.loads(rt_p.read_text(encoding="utf-8"))
        assert sel_data["categories"]["clay_3d"]["count_expected"] == 1
        assert rt_data["total_indexed"] == 254884

        # Verify list_r2_videos filters out clay_3d/ sprites & metadata JSONs
        from datetime import datetime, timezone

        class FakeS3:
            def list_objects_v2(self, **_kw):
                dt = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)
                return {
                    "Contents": [
                        {"Key": "clay_3d/clay_sql.png", "Size": 1024, "LastModified": dt},
                        {"Key": "clay_3d/_meta/clay_sql.json", "Size": 128, "LastModified": dt},
                        {"Key": "nanopro_sql_9x16.mp4", "Size": 5000000, "LastModified": dt},
                    ]
                }

        monkeypatch.setattr(uploader, "_get_s3_client", lambda: FakeS3())
        vids = uploader.list_r2_videos()
        assert [v["name"] for v in vids] == ["nanopro_sql_9x16.mp4"]


def test_progressive_beat_pop_in_changes_every_card_across_beats():
    base_pal = ["#060912", "#0f172a", "#38bdf8", "#a855f7", "#34d399"]
    test_cases = [
        ("code_snippet", {"topic": "SQL Index", "domain": "databases", "archetype": "layers", "code_line": "SELECT id FROM txns WHERE status = 'OK'", "blocks": [{"label": "Seek"}, {"label": "Filter"}, {"label": "Output"}]}),
        ("tree", {"topic": "B-Tree Lookup", "visual_mode": "tree", "archetype": "hub", "blocks": [{"label": "Root"}, {"label": "Left"}, {"label": "Right"}, {"label": "Page Hit"}]}),
        ("funnel", {"topic": "Bronze Silver Gold", "visual_mode": "funnel", "archetype": "layers", "metrics": [{"label": "Raw", "value": 100, "unit": "%"}, {"label": "Clean", "value": 85, "unit": "%"}, {"label": "Gold", "value": 99, "unit": "%"}]}),
        ("venn", {"topic": "INNER JOIN", "visual_mode": "venn", "archetype": "compare", "blocks": [{"label": "Orders"}, {"label": "Customers"}, {"label": "Only matching keys"}]}),
        ("cta_summary", {"topic": "Key Takeaways", "archetype": "cta_summary_card", "blocks": [{"label": "Partition"}, {"label": "Mask PII"}, {"label": "Monitor SLA"}]}),
        ("terminal_log", {"topic": "Runtime Trace", "archetype": "terminal_log_view", "code_line": "pipeline.run()", "blocks": [{"label": "Extract"}, {"label": "Validate"}, {"label": "Commit"}]}),
        ("checklist", {"topic": "Audit Checks", "archetype": "checklist_takeaway", "blocks": [{"label": "Encrypt"}, {"label": "Audit"}, {"label": "Verify"}]}),
        ("metric_bars", {"topic": "Latency Benchmark", "archetype": "compare", "metrics": [{"label": "Scan", "value": 400, "unit": "ms", "tone": "warn"}, {"label": "Seek", "value": 12, "unit": "ms", "tone": "good"}, {"label": "Cache", "value": 2, "unit": "ms", "tone": "good"}]}),
    ]
    for name, extra_vd in test_cases:
        vd = dict(extra_vd, palette=base_pal)
        sc0 = {
            "title": name,
            "duration": 3.2,
            "_voice_beat_index": 0,
            "visual_data": vd,
            "beats": [{"focus_id": "A", "camera": {"zoom": 1.0}}, {"focus_id": "B", "camera": {"zoom": 1.0}}, {"focus_id": "C", "camera": {"zoom": 1.0}}],
        }
        sc2 = dict(sc0, _voice_beat_index=2 if name != "metric_bars" else 1)
        im0 = _topic_canvas(sc0, 0.15, 0, 4, 360, 640)
        im2 = _topic_canvas(sc2, 0.72, 0, 4, 360, 640)
        diff = ImageChops.difference(im0, im2)
        assert diff.getbbox() is not None, f"{name} did not visually change between beat 0 and later beat"
        # Count clearly changed pixels so tiny clock noise cannot pass accidentally.
        changed = sum(1 for px in diff.getdata() if px[0] + px[1] + px[2] > 45)
        assert changed >= 180, f"{name} progressive pop-in changed too few pixels ({changed})"


def test_star_hub_normalized_chain_and_vs_split_render_and_pop():
    base_pal = ["#060912", "#0f172a", "#38bdf8", "#a855f7", "#34d399"]
    new_cards = [
        ("star_hub", {"topic": "Star Schema", "visual_mode": "star_hub", "archetype": "step_timeline_card", "blocks": [{"label": "Fact Table"}, {"label": "Dim Date"}, {"label": "Dim Product"}, {"label": "Dim Customer"}]}),
        ("normalized_chain", {"topic": "Snowflake", "visual_mode": "normalized_chain", "archetype": "layers", "blocks": [{"label": "Fact Sales"}, {"label": "Dim Product"}, {"label": "Sub-Dim Category"}]}),
        ("side_by_side_vs", {"topic": "Star vs Snowflake", "visual_mode": "side_by_side_vs", "archetype": "compare", "blocks": [{"label": "Star: Fast BI Joins"}, {"label": "Snowflake: Normalized Low Storage"}, {"label": "Pick by BI SLA vs Storage"}]}),
    ]
    for name, extra_vd in new_cards:
        vd = dict(extra_vd, palette=base_pal)
        sc0 = {"title": name, "duration": 3.4, "_voice_beat_index": 0, "visual_data": vd, "beats": [{"focus_id": "A", "camera": {"zoom": 1.0}}, {"focus_id": "B", "camera": {"zoom": 1.0}}, {"focus_id": "C", "camera": {"zoom": 1.0}}]}
        sc2 = dict(sc0, _voice_beat_index=2)
        im0 = _topic_canvas(sc0, 0.15, 0, 4, 360, 640)
        im2 = _topic_canvas(sc2, 0.78, 0, 4, 360, 640)
        diff = ImageChops.difference(im0, im2)
        assert diff.getbbox() is not None, f"{name} failed progressive pop-in"
        changed = sum(1 for px in diff.getdata() if px[0] + px[1] + px[2] > 45)
        assert changed >= 180, f"{name} changed only {changed} px"


def test_file_transfer_animation_alert_toast_and_brand_badge_render():
    import core.asset_selector as selector

    base_pal = ["#060912", "#0f172a", "#38bdf8", "#a855f7", "#34d399"]
    badge = selector._match_real_brand_badge("Snowflake S3 Parquet ingestion", "Snowflake", set())
    vd = {
        "topic": "S3 to Snowflake Parquet Transfer",
        "domain": "data_engineering",
        "visual_mode": "file_transfer",
        "archetype": "pipeline",
        "palette": base_pal,
        "brand_icon": (badge or {}).get("path"),
        "brand_label": (badge or {}).get("label", "SNOWFLAKE"),
        "alert_popup": {"title": "SCHEMA DRIFT ALERT", "detail": "Auto-check before write", "level": "warn"},
        "blocks": [{"label": "S3 Raw Bucket"}, {"label": "PII + Schema Gate"}, {"label": "Snowflake DW"}],
    }
    sc = {
        "title": "Live File Transfer",
        "duration": 3.5,
        "_voice_beat_index": 1,
        "visual_data": vd,
        "beats": [{"focus_id": "A", "camera": {"zoom": 1.0}}, {"focus_id": "B", "camera": {"zoom": 1.0}}, {"focus_id": "C", "camera": {"zoom": 1.0}}],
    }
    im_early = _topic_canvas(sc, 0.14, 0, 4, 360, 640)
    im_mid = _topic_canvas(sc, 0.62, 0, 4, 360, 640)
    diff = ImageChops.difference(im_early, im_mid)
    assert diff.getbbox() is not None
    changed = sum(1 for px in diff.getdata() if px[0] + px[1] + px[2] > 45)
    assert changed >= 350, f"file_transfer packet motion changed too few pixels ({changed})"


def test_laptop_demo_page_scroll_cursor_ripple_and_no_top_progress_bar():
    base_pal = ["#060912", "#0f172a", "#38bdf8", "#a855f7", "#34d399"]
    for vm, title in (("laptop_demo", "Live Dashboard UI"), ("page_scroll", "Schema Walkthrough")):
        vd = {
            "topic": title,
            "domain": "data_engineering",
            "visual_mode": vm,
            "archetype": "pipeline",
            "palette": base_pal,
            "blocks": [{"label": "Ingest"}, {"label": "Transform"}, {"label": "Validate"}, {"label": "Publish"}],
        }
        sc = {
            "title": title,
            "duration": 3.5,
            "_voice_beat_index": 1,
            "visual_data": vd,
            "beats": [{"focus_id": "A", "camera": {"zoom": 1.0}}, {"focus_id": "B", "camera": {"zoom": 1.0}}],
        }
        im_start = _topic_canvas(sc, 0.10, 0, 4, 360, 640)
        im_end = _topic_canvas(sc, 0.78, 0, 4, 360, 640)
        assert im_start.mode == "RGB"
        diff = ImageChops.difference(im_start, im_end)
        assert diff.getbbox() is not None, f"{vm} failed live animation across progress"
        changed = sum(1 for px in diff.getdata() if px[0] + px[1] + px[2] > 40)
        assert changed >= 400, f"{vm} changed too few pixels ({changed})"


def test_full_canvas_missing_adapter_uses_native_card_fallback(monkeypatch):
    from core import model_registry
    from core import new_nanopro_renderer as renderer

    seen = {}

    def fallback(img, panel, labels, *args):
        seen["labels"] = labels
        return img

    monkeypatch.setattr(model_registry, "render_new_visual_model", lambda *args: None)
    monkeypatch.setattr(renderer, "_draw_normalized_chain_card", fallback)
    scene = {
        "title": "Rank within a partition",
        "narration": "Row number assigns each row its position.",
        "visual_data": {
            "title": "Rank within a partition",
            "subtitle": "Keep each transaction row",
            "topic": "SQL window functions",
            "visual_mode": "terminal_typing",
            "layout": "pipeline",
            "archetype": "pipeline",
            "blocks": [{"label": "Partition"}, {"label": "Order rows"}, {"label": "Row number"}],
        },
    }

    image = renderer._topic_canvas(scene, 0.5, 1, 3, 360, 640)

    assert image.size == (360, 640)
    assert len(seen["labels"]) >= 2
    assert any("Partition" in label for label in seen["labels"])

    def failing_adapter(*args):
        raise ValueError("adapter render failed")

    monkeypatch.setattr(model_registry, "render_new_visual_model", failing_adapter)
    recovered = renderer._topic_canvas(scene, 0.5, 1, 3, 360, 640)
    assert recovered.size == (360, 640)
    assert len(seen["labels"]) >= 2


def test_full_canvas_card_keeps_its_original_title_without_duplicate_header(monkeypatch):
    from core import model_registry
    from core.new_nanopro_renderer import _topic_canvas

    monkeypatch.setattr(
        model_registry,
        "render_new_visual_model",
        lambda model, scene, frame, fps, size: Image.new("RGBA", size, (9, 14, 24, 255)),
    )

    def render(title, subtitle):
        return _topic_canvas({
            "title": title,
            "narration": "Window functions preserve detail.",
            "visual_data": {
                "topic": "SQL window functions",
                "title": title,
                "subtitle": subtitle,
                "visual_mode": "terminal_typing",
                "layout": "pipeline",
                "archetype": "pipeline",
                "blocks": [{"label": "Partition"}, {"label": "Order"}, {"label": "Rank"}],
            },
        }, 0.5, 1, 4, 360, 640)

    first = render("Gaps & Islands Logic", "Subtract row numbers from dates")
    second = render("Gaps and Islands Logic", "Group uninterrupted dates")
    header = (0, int(640 * 0.08), 360, int(640 * 0.17))
    assert ImageChops.difference(first.crop(header), second.crop(header)).getbbox() is None


def test_bottom_icon_rail_stays_above_karaoke_safe_zone():
    from core.new_nanopro_renderer import _bottom_icon_rail_geometry

    for height in (640, 960, 1280, 1920):
        rail_y, rail_h = _bottom_icon_rail_geometry(height)
        karaoke_top = int(height * .79)
        min_gap = max(20, int(height * .025))
        assert rail_y < int(height * .735)
        assert rail_y + rail_h + min_gap <= karaoke_top


def test_six_reference_video_cards_animate_cleanly():
    base_pal = ["#060912", "#0f172a", "#38bdf8", "#a855f7", "#34d399"]
    modes = (
        ("before_after_slider", ["Full Scan", "Partition Index", "Zero Lag"]),
        ("marker_draw", ["Golden Rule", "Partition Key", "Cut I/O by 90%"]),
        ("bento_grid", ["Airflow", "Snowflake", "50x Speed", "dbt Core"]),
        ("tunnel_helix", ["Kafka", "Spark", "Delta"]),
        ("browser_highlight", ["Zero-Copy Parquet", "Deterministic Guard", "LIVE REPO"]),
        ("extrude_stat", ["10x Faster Query", "Columnar Scan"]),
    )
    for vm, labels in modes:
        sc = {
            "title": vm,
            "duration": 3.5,
            "_voice_beat_index": 1,
            "visual_data": {
                "topic": f"Demo {vm}",
                "domain": "data_engineering",
                "visual_mode": vm,
                "archetype": "pipeline",
                "palette": base_pal,
                "blocks": [{"label": lb} for lb in labels],
            },
            "beats": [{"focus_id": "A"}, {"focus_id": "B"}],
        }
        im1 = _topic_canvas(sc, 0.14, 1, 4, 360, 640)
        im2 = _topic_canvas(sc, 0.78, 1, 4, 360, 640)
        assert im1.mode == "RGB"
        diff = ImageChops.difference(im1, im2)
        assert diff.getbbox() is not None, f"{vm} did not animate across progress"
        changed = sum(1 for px in diff.getdata() if px[0] + px[1] + px[2] > 35)
        assert changed >= 180, f"{vm} changed too few pixels ({changed})"


def test_brand_and_hardware_object_badges_resolve_and_render_inside_cards():
    import core.asset_selector as selector

    for probe in (
        "Claude Code", "Apache Airflow", "AWS S3", "Snowflake", "Database",
        "REST API", "Git Branch", "Server Rack", "Network VPN",
        "DuckDB", "BigQuery", "Kafka", "Docker", "Kubernetes", "Python", "Mobile App", "Laptop", "Security",
    ):
        hit = selector.match_node_icon_for_label(probe)
        assert hit and hit.get("path"), f"Missing brand/object SVG icon for {probe}"

    base_pal = ["#060912", "#0f172a", "#38bdf8", "#a855f7", "#34d399"]
    sc = {
        "title": "AWS S3 to Snowflake",
        "duration": 3.5,
        "_voice_beat_index": 1,
        "visual_data": {
            "topic": "AWS S3 -> Snowflake Pipeline",
            "domain": "data_engineering",
            "visual_mode": "file_transfer",
            "archetype": "pipeline",
            "palette": base_pal,
            "blocks": [{"label": "AWS S3 Bucket"}, {"label": "Airflow DAG"}, {"label": "Snowflake DW"}],
        },
        "beats": [{"focus_id": "A"}, {"focus_id": "B"}, {"focus_id": "C"}],
    }
    im = _topic_canvas(sc, 0.54, 1, 4, 540, 960)
    assert im.mode == "RGB" and im.getbbox() is not None







