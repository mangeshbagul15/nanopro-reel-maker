# Public Hero Card assets

The SVG assets under `flowbite/` are vendored from:
https://github.com/themesberg/flowbite-illustrations

License: MIT. Source repository and license are preserved in the adjacent `flowbite/LICENSE` file.

NanoPro uses these illustrations only inside the opt-in Public Hero Cards layer. Existing NanoPro assets and manifests are not replaced.

## Tabler Icons

- Source: https://github.com/tabler/tabler-icons
- License: MIT
- Vendored subset: `assets/public_hero_cards/tabler/`

## AntV Infographic

- Source: https://github.com/antvis/Infographic
- License: MIT
- Integration: public template names and data-driven infographic card renderer; no canonical NanoPro assets are modified.

## Additional public card icon sources

- Heroicons: https://github.com/tailwindlabs/heroicons — MIT — `assets/public_hero_cards/heroicons/`
- Phosphor Icons: https://github.com/phosphor-icons/core — MIT — `assets/public_hero_cards/phosphor/`
- Lucide: https://github.com/lucide-icons/lucide — ISC — `assets/public_hero_cards/lucide/`
- Remix Icon: https://github.com/Remix-Design/RemixIcon — Remix Icon License v1.0 — `assets/public_hero_cards/remix/`
- Material Design Icons: https://github.com/Templarian/MaterialDesign — see vendored `LICENSE` — `assets/public_hero_cards/material_design/`
- Simple Icons: https://github.com/simple-icons/simple-icons — see vendored `LICENSE` — `assets/public_hero_cards/simple_icons/`

## Emoji and illustration card sources

- OpenMoji: https://github.com/hfg-gmuend/openmoji — CC BY-SA 4.0 — `assets/public_hero_cards/openmoji/`
- Microsoft Fluent Emoji: https://github.com/microsoft/fluentui-emoji — MIT — `assets/public_hero_cards/fluent_emoji/`
- Diagram/chart engine references: Mermaid (MIT), Apache ECharts (Apache-2.0), D2 (MPL-2.0), Vega-Lite (BSD-3-Clause). These are cataloged as renderer templates; existing Python video rendering remains unchanged.
- Animation engine references: Lottie Web (MIT), Rive (MIT), Motion (MIT). These are not loaded into the current Python renderer; they remain optional future animation adapters.

## Additional emoji sources

- Google Noto Emoji: https://github.com/googlefonts/noto-emoji — Apache-2.0 / font asset terms in vendored `LICENSE` — `assets/public_hero_cards/noto_emoji/`
- Twemoji: https://github.com/jdecked/twemoji — MIT code / CC-BY 4.0 graphics — see vendored licenses — `assets/public_hero_cards/twemoji/`
