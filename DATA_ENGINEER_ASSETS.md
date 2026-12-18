# NanoPro v2.5 Data-Engineer Asset Catalog

This change is scoped only to the `studio_v24.py` Streamlit flow. It adds original, deterministic data-engineering assets under `assets/data-engineer-assets/`; these assets are generated for this NanoPro repository and are not substituted from a similar repository.

## Current catalog size

- **501 icons**
- **500 diagrams**
- **500 cards**
- **501 backgrounds**
- **500 overlays**
- **500 Lottie JSON animations**
- **5 hero-card templates**
- **4 motion presets**
- **23,011 total manifest records** (including 20,000 direct-use animated hero cards)

The one extra icon/background is the attachment's exact named seed asset retained in addition to the 500 generated topic variants.

## Topic coverage

Every major visual family is generated with semantic filename tags for: `git`, `api`, `data_engineer`, `bfsi`, `sql`, `python`, `aws`, `snowflake`, `airflow`, `data_modeling`, `data_analysis`, `ai_agentic`, `rag`, `claude`, `networking`, `data_warehouse`, and `tips_tricks`.

The manifest includes `id`, `name`, `path`, `type`, `tags`, `domain`, `palette`, `scene_type`, `style`, `aspect_ratio`, `visual_density`, `contrast_tier`, `cooldown_group`, and `supports_seek_frame`. SHA-256 content deduplication is applied, and the requested attachment names currently have zero unresolved entries.

## Rebuild

```bash
python3 scripts/generate_data_engineer_assets.py
python3 scripts/build_data_engineer_manifest.py
```

The generated SVGs are dark, high-contrast, 9:16-safe vector artwork with category-specific layouts. The Lottie files contain seekable animated layers, including packet flow, loading, success, spinner-to-checkmark, success burst, alert, retry, metric, security and sync states.


## Direct-use 8502 hero cards

The `assets/data-engineer-assets/hero_cards/` directory contains **20,000** deterministic JSON hero-card contracts across 20 related technical domains. Each card is direct-use and animation-ready: dark glassmorphic styling, modular grid metadata, local Lottie/SVG references, four timed visual beats, camera motion grammar, interaction cues, state badges, captions, and scrubber/up-next metadata.

The generator is `hero_card_plugins/generator/build_2000_cards.py`; rebuild with:

```bash
python3 hero_card_plugins/generator/build_2000_cards.py
```

Exact cards can be selected with their `np8502_*` ID. The v2.5 renderer loads those JSON contracts directly and keeps the local SVG fallback if Lottie rendering is unavailable.
