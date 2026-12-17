# NanoPro Hero Card Plugins

This package contains eight opt-in, self-contained 960×820 HTML card renderers. Their `body` stays transparent so the host reel's Layer 1 background and Layer 2 effects remain visible. On a 1080×1920 reel the renderer composites the plugin at `(60, 430)`; other reel sizes use proportional scaling. The cards themselves are local SVG/HTML because code, labels, and numeric values need deterministic, readable frame output.

## Deterministic template contract

Each template exposes `window.setData(slotsJson)`, `window.setTheme(accentPrimary, accentSecondary, bgMode)`, and `window.seekToFrame(currentTimeMs, durationMs, activeWordIndex)`. `seekToFrame` derives its state from the frame timestamp, completes at 80% of the supplied duration, and holds the final state for the remainder. There are no timer loops, animation-frame clocks, remote fonts, or CDN assets. The Playwright bridge reuses one page and captures a transparent 960×820 PNG for each frame.

Cards: `animated_beam_flow` accepts arbitrary `nodes` and directed `edges`; `live_typing_terminal` accepts code in a supplied language; and `animated_sla_gauge` accepts an arbitrary percentage/score, status and latency values. The new `dynamic_architecture_diagram` renders structured nodes/edges and a documented Mermaid-like flowchart subset (unsupported source is expected to be converted to structured slots by the Director); `comparison_matrix` renders two entities with bullets and trade-offs; `table_transformation` renders bounded tables with row reveals and explicit column masking; `spatial_depth_scene` uses deterministic CSS depth/orbit and a 2D HTML fallback, not WebGL or Three.js; and `ambient_micro_motion` provides a restrained particle layer. Titles are ellipsized after 18 characters. Icons are loaded from the local `icons/` folder and embedded inline; unknown icon keys fall back to a monogram.

Example scene payload:

```json
{
  "plugin_renderer_id": "animated_beam_flow",
  "plugin_slots": {
    "title": "Change Data Flow",
    "nodes": [{"id":"source","title":"Source","icon_key":"database"},{"id":"target","title":"Serving","icon_key":"cloud"}],
    "edges": [{"from":"source","to":"target","label":"events"}],
    "word_timestamps": [{"word":"events","start_ms":600,"end_ms":920}],
    "animation_beats": [{"trigger_word_range":[0,0],"target_element_id":"source","action":"send_packet"}]
  }
}
```

Word timestamps use scene-local milliseconds. Beats may include `trigger_word_range`, `target_element_id`, `action`, and card-specific fields such as `line` or `callout_text`. The host supplies the active word index when available; otherwise the bridge resolves it from the timestamp array. The renderer automatically falls back to existing NanoPro cards if a plugin ID, template, browser, or capture fails.

## Adapter discovery

Each `adapters/<name>/manifest.json` declares its adapter ID, upstream repository/inspirations, license, capabilities, intent tags, dimension mode, JSON input schema, HTML entry point and local assets. `plugin_registry.py` scans these folders at startup, validates licenses against a monetization-safe allowlist and publishes a capability catalog via `capability_catalog()`. The New NanoPro content Director receives that live catalog in its prompt and may return an optional `hero_card_plugin` per scene; IDs and required slots are validated before the renderer accepts the selection. Omitted, invalid, or unavailable plugins keep the native card path. To add an adapter, add a folder and manifest/template/assets; the core renderer does not need a new card branch. All templates are original offline implementations using local HTML/SVG/CSS; the repository fields record compatible inspirations/provenance and do not imply that third-party package code is bundled. Mermaid.js, AntV S2, Three.js and animation libraries are not bundled, so the architecture adapter is a deterministic structured/subset renderer and the spatial adapter is CSS 2.5D rather than full WebGL 3D.

`core/visual_planner.py` is the scene-level semantic bridge. It scores the scene title, narration, blocks, and visual brief, then chooses a grammar such as architecture, comparison, table transformation, terminal, metric, flow, or spatial. When the AI Director leaves the optional plugin empty, the planner builds bounded slots from that scene's own content, validates them against the live discovered manifest, and uses the plugin only when evidence is strong. Explicit valid Director choices remain authoritative; invalid choices fall back to the native card. The planner also avoids repeating the same plugin consecutively and records `scene_intent`, `visual_grammar`, and `visual_selection_reason` for diagnostics.

## Preview CLI

From the repository root:

```bash
python test_plugins.py --card animated_beam_flow --duration 3000 --fps 30
python hero_card_plugins/test_plugins.py --list-adapters
python hero_card_plugins/test_plugins.py --storyboard sample_mixed_storyboard.json --fps 30
python hero_card_plugins/test_plugins.py --card live_typing_terminal --json payload.json --mp4
```

PNG sequences are written under `output/hero_card_plugin_previews/` by default. A storyboard JSON may be either a list of scenes or `{"scenes": [...]}`; each scene can set `plugin_renderer_id`, `plugin_slots`, `duration_ms`, `word_timestamps`, and `animation_beats`.
