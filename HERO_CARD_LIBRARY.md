# NanoPro Hero Card Library

NanoPro Reel Maker now ships a deterministic library of **2,000 direct-use hero-card contracts** in `assets/hero_card_catalog.json`.

The catalog is generated as 20 domains × 10 topic patterns × 10 visual variants. Every card contains:

- topology nodes and labeled connectors
- reusable component/icon SVG paths
- a local Lottie JSON animation
- a local SVG fallback
- mouse-click interaction cue and cursor asset
- error/failure state asset and copy
- NanoPro tip callout
- web-search query/result slots
- palette and searchable metadata

All referenced assets are already inside this repository. The source marker is `NanoPro repository assets only`; no similar external repository or remote artwork is selected by the catalog.

## Build or refresh the catalog

```bash
python3 scripts/build_hero_card_catalog.py
```

The generator is deterministic and validates to exactly 2,000 records.

## Use it in code

```python
from core.hero_card_catalog import card_for_topic, search_cards

card = card_for_topic("Snowflake Dynamic Tables", scene_index=2)
results = search_cards("429 rate limit", domain="api", limit=12)
```

## Streamlit page

The Enterprise dashboard (`app_new.py → studio_v24.py`) includes **Hero Card Library**. Search by topic, domain, or primitive and inspect the complete JSON contract for direct reuse.

## Lottie rendering

`core/lottie_frame.py` uses the repository-local `core/assets/lottie.min.js` runtime and seeks the local JSON animation at the scene timestamp. If the runtime, browser, or JSON animation fails, NanoPro keeps rendering the same card's local SVG fallback; the video pipeline does not fail.
