from pathlib import Path

from core import new_nanopro_flow, repository_assets
from core.public_hero_cards import choose_public_icon
from core.new_nanopro_renderer import _local_hero_card


def test_repository_sources_are_additive_to_scene_layout(monkeypatch):
    monkeypatch.setattr(new_nanopro_flow, "_llm_plan_scenes", lambda *args, **kwargs: None)
    monkeypatch.setattr(new_nanopro_flow, "_load_variation_state", lambda *args, **kwargs: {})
    monkeypatch.setattr(new_nanopro_flow, "_save_variation_state", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        new_nanopro_flow,
        "choose_repository_asset",
        lambda *args, **kwargs: {
            "asset": {
                "path": "visuals/kafka.png",
                "local_path": "/tmp/kafka-visual.png",
                "repository_url": "https://github.com/lucide-icons/lucide",
                "asset_kind": "hero",
            },
            "assets_found": 1,
            "error": "",
        },
    )

    timeline = new_nanopro_flow.generate_new_timeline(
        "How Kafka event streaming works",
        viral_context={
            "public_hero_cards": True,
            "repository_sources": ["https://github.com/lucide-icons/lucide"],
        },
    )

    scenes = timeline["scenes"]
    assert scenes
    assert all(scene["visual_data"].get("repository_visual_layer") for scene in scenes)
    assert all(scene["visual_data"].get("layout") for scene in scenes)
    assert all(scene["visual_data"].get("visual_mode") != "public_hero_all" for scene in scenes)
    assert all(scene["visual_data"].get("public_hero_render_format") == "png" for scene in scenes)
    assert all(Path(scene["visual_data"]["public_brand_icon_svg"]).suffix.lower() == ".svg" for scene in scenes)
    assert all(Path(scene["visual_data"]["public_brand_icon_svg"]).is_file() for scene in scenes)
    assert all(Path(scene["visual_data"]["public_hero_asset_path"]).suffix.lower() == ".png" for scene in scenes)
    assert len({scene["visual_data"]["public_brand_icon_svg"] for scene in scenes}) > 1


def test_native_scene_is_marked_and_public_asset_cannot_take_canvas_ownership(monkeypatch):
    monkeypatch.setattr(new_nanopro_flow, "_llm_plan_scenes", lambda *args, **kwargs: None)
    monkeypatch.setattr(new_nanopro_flow, "_load_variation_state", lambda *args, **kwargs: {})
    monkeypatch.setattr(new_nanopro_flow, "_save_variation_state", lambda *args, **kwargs: None)
    timeline = new_nanopro_flow.generate_new_timeline(
        "Kafka event streaming pipeline",
        viral_context={"public_hero_cards": True, "repository_sources": []},
    )
    first = timeline["scenes"][0]["visual_data"]
    assert first["native_nanopro_visual"] is True
    assert first["reel_seed"] == timeline["render_seed"]
    assert first.get("layout") and not str(first.get("visual_mode") or "").startswith("public_hero_")


def test_first_scene_card_changes_by_seed_but_repeats_for_same_seed():
    a = _local_hero_card({"title": "Kafka", "reel_seed": 101}, "Kafka streaming", 1)
    b = _local_hero_card({"title": "Kafka", "reel_seed": 101}, "Kafka streaming", 1)
    c = _local_hero_card({"title": "Kafka", "reel_seed": 202}, "Kafka streaming", 1)
    assert a["id"] == b["id"]
    assert a["id"] != c["id"]


def test_bundled_public_sources_cover_every_scene_without_repository_urls(monkeypatch):
    monkeypatch.setattr(new_nanopro_flow, "_llm_plan_scenes", lambda *args, **kwargs: None)
    monkeypatch.setattr(new_nanopro_flow, "_load_variation_state", lambda *args, **kwargs: {})
    monkeypatch.setattr(new_nanopro_flow, "_save_variation_state", lambda *args, **kwargs: None)

    timeline = new_nanopro_flow.generate_new_timeline(
        "OAuth security and access control",
        viral_context={"public_hero_cards": True, "repository_sources": []},
    )
    scenes = timeline["scenes"]
    assert scenes
    assert all(scene["visual_data"].get("native_nanopro_visual") is True for scene in scenes)
    assert all(Path(scene["visual_data"].get("public_brand_icon_svg") or "").is_file() for scene in scenes)


def test_repository_miss_uses_bundled_scene_visual_fallback(monkeypatch):
    monkeypatch.setattr(new_nanopro_flow, "_llm_plan_scenes", lambda *args, **kwargs: None)
    monkeypatch.setattr(new_nanopro_flow, "_load_variation_state", lambda *args, **kwargs: {})
    monkeypatch.setattr(new_nanopro_flow, "_save_variation_state", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        new_nanopro_flow,
        "choose_repository_asset",
        lambda *args, **kwargs: {"asset": None, "assets_found": 0, "error": "fixture: no suitable art"},
    )

    timeline = new_nanopro_flow.generate_new_timeline(
        "API authorization token security",
        viral_context={"public_hero_cards": True, "repository_sources": ["https://github.com/example/no-art"]},
    )
    scenes = timeline["scenes"]
    assert scenes
    assert all(scene["visual_data"].get("repository_visual_layer") for scene in scenes)
    assert all(Path(scene["visual_data"].get("public_hero_asset") or "").is_file() for scene in scenes)
    assert all(Path(scene["visual_data"].get("public_brand_icon_svg") or "").is_file() for scene in scenes)
    assert all(scene["visual_data"].get("repository_asset_error") for scene in scenes)


def test_public_icons_are_semantic_svg_and_vary_across_scenes():
    expected = {
        "PostgreSQL query plan and indexes": "database",
        "REST API request and response": "api",
        "OAuth security and access control": "security",
        "Kafka event streaming pipeline": "pipeline",
        "Kubernetes cluster orchestration": "kubernetes",
    }
    for topic, key in expected.items():
        icon = choose_public_icon(topic, 0)
        assert icon["id"] == key
        assert Path(icon["path"]).suffix.lower() == ".svg"
        assert Path(icon["path"]).is_file()

    used = set()
    paths = []
    for index in range(2):
        icon = choose_public_icon("Kafka event streaming pipeline", index, exclude_paths=used)
        used.add(icon["path"])
        paths.append(icon["path"])
    assert len(set(paths)) == len(paths)


def test_repository_selector_prefers_png_but_falls_back_when_none_exists(monkeypatch, tmp_path):
    repo = "https://github.com/example/public-art"
    assets = [
        {"path": "visuals/kafka.svg", "kind": "hero", "raw_url": "https://raw.test/kafka.svg"},
        {"path": "visuals/kafka.png", "kind": "hero", "raw_url": "https://raw.test/kafka.png"},
    ]
    monkeypatch.setattr(repository_assets, "discover_repository_assets", lambda *args, **kwargs: {"repo_url": repo, "assets": assets, "error": ""})
    monkeypatch.setattr(repository_assets, "_download_asset", lambda item, repo_url: str(tmp_path / Path(item["path"]).name))

    selected = repository_assets.choose_repository_asset(repo, "Kafka event stream", hero_only=False, prefer_png=True)
    assert Path(selected["asset"]["path"]).suffix.lower() == ".png"

    assets[:] = [assets[0]]
    fallback = repository_assets.choose_repository_asset(repo, "Kafka event stream", hero_only=False, prefer_png=True)
    assert Path(fallback["asset"]["path"]).suffix.lower() == ".svg"
