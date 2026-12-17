#!/usr/bin/env python3
"""Materialize NanoPro's deterministic 2,000-card local hero-card catalog."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.hero_card_catalog import write_catalog

if __name__ == "__main__":
    print(f"Wrote {write_catalog():,} cards to assets/hero_card_catalog.json")
