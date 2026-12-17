import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from core.asset_selector import select_reel_assets
from core.new_nanopro_flow import _inject_assets

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"


def test_it_hero_card_svg_pool_is_unique_and_in_both_manifests():
    svg_files = sorted((ASSETS / "it_hero_cards").glob("*.svg"))
    assert len(svg_files) == 32
    hashes = set()
    for path in svg_files:
        ET.parse(path)
        hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
    assert len(hashes) == len(svg_files)

    full = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    runtime = json.loads((ASSETS / "manifest_selector.json").read_text(encoding="utf-8"))
    full_paths = {a["path"] for a in full["assets"] if a.get("category") == "it_hero_cards"}
    runtime_paths = {a["path"] for a in runtime["assets"] if a.get("category") == "it_hero_cards"}
    expected = {f"it_hero_cards/{path.name}" for path in svg_files}
    assert full_paths == expected
    assert runtime_paths == expected


def test_kubernetes_topic_selects_a_matching_it_hero_card():
    selection = select_reel_assets(
        "Kubernetes cluster orchestration",
        "cloud_devops",
        1,
        roles=["hook"],
        archetypes=["hero_alert_card"],
        scene_contexts=[{"title": "Kubernetes cluster orchestration", "archetype": "hero_alert_card"}],
    )
    selected = selection["it_hero_card"]
    assert selected is not None
    assert selected["category"] == "it_hero_cards"
    assert "kubernetes" in selected["path"]
    assert (ASSETS / selected["path"]).is_file()


def test_scene_flow_attaches_it_hero_card_only_to_opening_scene():
    scenes = [
        {
            "role": "hook",
            "title": "Kubernetes cluster",
            "visual_data": {"title": "Kubernetes cluster", "archetype": "hero_alert_card"},
            "narration": "A Kubernetes cluster schedules container workloads.",
        },
        {
            "role": "content",
            "title": "Pod scheduling",
            "visual_data": {"title": "Pod scheduling", "archetype": "pipeline"},
            "narration": "The scheduler places workloads on worker nodes.",
        },
    ]
    _inject_assets(scenes, "Kubernetes cluster", "cloud_devops")
    opening_path = scenes[0]["visual_data"].get("it_hero_card")
    assert opening_path and opening_path.startswith("it_hero_cards/")
    assert (ASSETS / opening_path).is_file()
    assert scenes[1]["visual_data"].get("it_hero_card") is None
