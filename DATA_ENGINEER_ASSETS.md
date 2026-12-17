# NanoPro v2.5 Data-Engineer Asset Catalog

This change is scoped only to the `studio_v24.py` Streamlit flow. It adds original, deterministic data-engineering assets under `assets/data-engineer-assets/`; these are generated for this NanoPro repository and are not substituted from a similar repository.

## Included

- **180 actual SVG files**: icons, diagrams, cards, backgrounds and overlays.
- **165 deduplicated manifest entries** with zero unresolved requested names.
- SHA-256 content deduplication and a `cooldown_group` per asset.
- Structured metadata: `id`, `name`, `path`, `type`, `tags`, `domain`, `palette`, `scene_type`, `style`, `aspect_ratio`, `visual_density`, `contrast_tier`, `supports_seek_frame`.
- **21 animated Lottie JSON files**, including `spinner_to_checkmark.json`, `success_burst.json`, `packet_flow.json`, `loading_ring.json`, `tick_success.json`, alert, retry, metric, security and sync animations.
- **5 hero-card scene templates** for interview, comparison, code tuning, BFSI compliance and AI/RAG topics.
- **4 motion presets** for card entry, spotlight focus, caption pulse and ambient blending.
- Runtime merge into `core/asset_selector.py`, with the generated canonical assets placed before bounded category caps so they remain available to v2.5 selection.
- Streamlit catalog status in the Assets Tree section of `studio_v24.py`.

## Rebuild

```bash
python3 scripts/generate_data_engineer_assets.py
python3 scripts/build_data_engineer_manifest.py
```

The generated SVGs are dark, high-contrast, 9:16-safe vector artwork with category-specific layouts. The Lottie files contain seekable animated layers and can be wired to a Lottie player when renderer integration is enabled.
