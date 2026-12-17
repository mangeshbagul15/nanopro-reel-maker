from core import new_nanopro_flow


def test_repository_sources_are_additive_to_scene_layout(monkeypatch):
    monkeypatch.setattr(new_nanopro_flow, "_llm_plan_scenes", lambda *args, **kwargs: None)
    monkeypatch.setattr(new_nanopro_flow, "_load_variation_state", lambda *args, **kwargs: {})
    monkeypatch.setattr(new_nanopro_flow, "_save_variation_state", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        new_nanopro_flow,
        "choose_repository_asset",
        lambda *args, **kwargs: {"asset": None, "assets_found": 0, "error": "fixture: no files"},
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
