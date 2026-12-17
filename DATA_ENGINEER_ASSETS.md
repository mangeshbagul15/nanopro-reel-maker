# NanoPro v2.5 Data-Engineer Asset Catalog

This change is scoped only to the `studio_v24.py` Streamlit flow. It adds a semantic `assets/data-engineer-assets/manifest.json` over the canonical SVG files already in this NanoPro repository; it does not import or substitute artwork from a similar repository.

## Included

- 118 unique SVG mappings across icons, diagrams, cards, backgrounds, and overlays.
- SHA-256 content deduplication and a `cooldown_group` per asset.
- Structured metadata: `id`, `name`, `path`, `type`, `tags`, `domain`, `palette`, `scene_type`, `style`, `aspect_ratio`, `visual_density`, `contrast_tier`, `supports_seek_frame`.
- 19 minimal seekable animated Lottie contracts for packet flow, loading, success, alerts, retries, metrics, security and sync states.
- 5 hero-card scene templates for interview, comparison, code tuning, BFSI compliance and AI/RAG topics.
- Runtime merge into `core/asset_selector.py`, with curated entries placed before bounded category caps so they remain available to v2.5 selection.
- Streamlit catalog status in the Assets Tree section of `studio_v24.py`.

## Rebuild

```bash
python3 scripts/build_data_engineer_manifest.py
```

The builder intentionally leaves requested names unresolved when the repository has no exact or safely token-matched canonical SVG. This prevents a visually similar but semantically wrong asset from being silently selected.
