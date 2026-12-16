"""Opt-in public GitHub Hero Card assets for NanoPro.

This module is deliberately separate from the canonical asset manifest. It is
used only when the Public Hero Cards switch is enabled.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
PUBLIC_HERO_DIR = ASSETS_DIR / "public_hero_cards" / "flowbite"

PUBLIC_HERO_CARDS: List[Dict[str, str]] = [
    {"id": "public_authentication", "label": "Authentication", "file": "authentication-form-fields-dark.svg"},
    {"id": "public_analytics", "label": "Analytics", "file": "employees-working-charts-dark.svg"},
    {"id": "public_server", "label": "Server Reliability", "file": "laptop-server-error-dark.svg"},
    {"id": "public_metrics", "label": "Metrics", "file": "man-clock-shopping-charts-dark.svg"},
    {"id": "public_security", "label": "Security", "file": "password-lock-key-dark.svg"},
    {"id": "public_mobile", "label": "Mobile Product", "file": "smartphone-charts-dark.svg"},
]


def choose_public_hero(topic: str, scene_index: int = 0) -> Dict[str, str]:
    """Choose a deterministic public illustration without touching NanoPro assets."""
    key = f"{str(topic or '').strip().lower()}|{int(scene_index)}".encode("utf-8")
    idx = int(hashlib.sha256(key).hexdigest()[:8], 16) % len(PUBLIC_HERO_CARDS)
    item = dict(PUBLIC_HERO_CARDS[idx])
    item["path"] = str(PUBLIC_HERO_DIR / item["file"])
    return item


def public_hero_manifest() -> Dict[str, object]:
    return {
        "source": "https://github.com/themesberg/flowbite-illustrations",
        "license": "MIT",
        "assets": [dict(x, path=str(PUBLIC_HERO_DIR / x["file"])) for x in PUBLIC_HERO_CARDS],
        "total_indexed": len(PUBLIC_HERO_CARDS),
    }
