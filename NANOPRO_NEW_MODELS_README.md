# NanoPro Reel Maker v2.5.0 — दोन नवीन Card / Visual Models

या commit मध्ये पूर्ण renderers आणि integration guide जोडल्या आहेत:

- `pie_donut_chart` — percentage, market-share, split, comparison scenes
- `network_graph` — microservices, API architecture, integrations, mesh topology

## नवीन files

```text
core/new_models.py       # दोन्ही animated renderers
core/model_registry.py   # model names, labels आणि renderer map
NANOPRO_NEW_MODELS_README.md  # हा guide
```

## 1) Dropdown मध्ये models add करणे — studio_v24.py

`TIMELINE_VISUAL_MODELS` list मध्ये हे दोन names add करा:

```python
TIMELINE_VISUAL_MODELS = [
    # existing 41 options (auto सह)... list तशीच ठेवा
    "pie_donut_chart",
    "network_graph",
]
```

Dropdown मध्ये readable नाव हवे असल्यास label map मध्ये:

```python
VISUAL_MODEL_LABELS.update({
    "pie_donut_chart": "Pie / Donut Chart",
    "network_graph": "Network Graph",
})
```

Label map नसेल, तर raw names चालतील.

## 2) Frame renderer मध्ये जोडणे — core/new_nanopro_renderer.py

`_topic_canvas()` मध्ये flags जोडा:

```python
is_pie_donut = visual_mode == "pie_donut_chart"
is_network_graph = visual_mode == "network_graph"
```

`elif` chain मध्ये (dispatch block मध्ये):

```python
elif is_pie_donut:
    from core.new_models import render_pie_donut_chart
    img = render_pie_donut_chart(vd, p, fps, (width, height))
elif is_network_graph:
    from core.new_models import render_network_graph
    img = render_network_graph(vd, p, fps, (width, height))
```

नवीन renderers स्वतःचा full-frame background काढतात, म्हणून ते `img` वर थेट draw करतात.

तसेच `_any_new_modern_card` आणि camera-stable `stage_scene` grouping मध्ये `pie_donut_chart`, `network_graph` add करा.

## 3) `auto` साठी AI Director selection — core/new_nanopro_flow.py

`valid_modes` set मध्ये:

```python
valid_modes = valid_modes | {"pie_donut_chart", "network_graph"}
```

`_CREATIVE_CARD_POOL` list मध्ये शेवटी दोन्ही add करा.

AI Director prompt मधील `visual_mode` enum string मध्ये हे दोन values जोडा, आणि selection rules add करा:

```text
- Use pie_donut_chart when the scene explains percentages, market share,
  distribution, split, ratio, survey results, or category comparison.
- Use network_graph when the scene explains services, APIs, integrations,
  dependencies, system architecture, data flow between nodes, or a mesh.
```

## Scene data examples

### Pie / Donut Chart

```python
{
    "visual_mode": "pie_donut_chart",
    "title": "Market Share 2026",
    "data": [
        {"label": "NanoPro", "value": 42},
        {"label": "Rival A", "value": 28},
        {"label": "Rival B", "value": 18},
        {"label": "Others", "value": 12},
    ],
    "center_stat": "42%",
    "center_sub": "NanoPro",
    "accent": (56, 189, 248),
}
```

### Network Graph

```python
{
    "visual_mode": "network_graph",
    "title": "Service Mesh",
    "nodes": [
        {"id": "gateway", "label": "API Gateway", "hub": True},
        {"id": "auth", "label": "Auth"},
        {"id": "orders", "label": "Orders"},
        {"id": "billing", "label": "Billing"},
    ],
    "edges": [
        ["gateway", "auth"],
        ["gateway", "orders"],
        ["orders", "billing"],
    ],
    "accent": (56, 189, 248),
}
```

`data`, `nodes`, `edges`, colors किंवा center text न दिल्यास renderer usable default scene दाखवतो.

## Verification

Sample rendering दोन्ही models साठी pass झाले आहेत (1080x1920 portrait):

- donut ring draw-on animation + staggered legend entrance
- network node/edge reveal + traveling data packets
