# NanoPro advanced 3D visual models

NanoPro Reel Maker now includes eight full-canvas 9:16 visual models for technical reels. Each model is a PIL renderer with deterministic frame timing, safe defaults, dark cinematic styling, and registry-based dispatch.

## Models and use cases

| Model ID | Visual treatment | Best use |
|---|---|---|
| `3d_pipeline_flow` | Perspective stage blocks with moving data packets | ETL, streaming, ingestion and serving |
| `3d_database_explorer` | Connected table cards with fields and relationships | Schema, ERD and data modeling |
| `isometric_3d_architecture` | Layered isometric service stack | Cloud and microservice architecture |
| `holographic_terminal` | Neon terminal panel with progressive command output | CLI, deployment and observability |
| `3d_security_command_center` | Central threat radar with connected security controls | SOC, IAM, PII and incident response |
| `orbiting_3d_system` | Central core with animated orbiting services | AI systems, APIs and ecosystems |
| `3d_git_universe` | Branch rays with animated commit particles | Git, releases and CI/CD |
| `split_screen_3d_compare` | Old/new perspective layer comparison | Migration, optimization and before/after explainers |

## Implementation path

The renderers live in `core/new_models.py`. `core/model_registry.py` owns model IDs, labels and renderer dispatch. `core/new_nanopro_renderer.py` detects the IDs and gives them the full canvas instead of the generic card shell. `studio_v24.py` exposes the models in the timeline editor. `core/new_nanopro_flow.py` includes AI Director mode validation, semantic routing and creative-pool rotation.

Every renderer follows the contract:

```python
render(scene: dict, frame: int, fps: float, size: tuple[int, int]) -> PIL.Image.Image
```

The output is an RGB frame at the requested size. Missing scene data falls back to a safe illustrative layout.

## 3D pipeline camera and lighting controls

`3d_pipeline_flow` accepts these scene-level values:

| Key | Range | Default | Effect |
|---|---:|---:|---|
| `camera_angle` | `-45` to `45` degrees | `0` | Tilts the stage path and increases perspective skew |
| `lighting_intensity` | `0.15` to `2.0` | `1.0` | Brightens or dims stage faces |
| `lighting_angle` | `0` to `360` degrees | `35` | Changes the directional shade pattern |

The Streamlit scene editor shows these controls when `3d_pipeline_flow` is selected. The values are stored in `visual_data` and are therefore preserved in JSON edits, checkpoints and production renders.

Example:

```json
{
  "visual_mode": "3d_pipeline_flow",
  "stages": ["INGEST", "PROCESS", "SERVE"],
  "camera_angle": 24,
  "lighting_intensity": 1.25,
  "lighting_angle": 210
}
```

## Performance benchmark

The benchmark ran 60 frames per model at `360x640` with a 30 FPS target. It measures average frame time, p50, p95, theoretical throughput, Python allocation peak and process RSS delta.

| Model | Avg ms/frame | P95 ms | Theoretical FPS | Peak Python MB |
|---|---:|---:|---:|---:|
| `3d_pipeline_flow` | 4.446 | 4.583 | 224.92 | 0.045 |
| `3d_database_explorer` | 3.896 | 4.036 | 256.70 | 0.011 |
| `isometric_3d_architecture` | 4.161 | 4.290 | 240.31 | 0.014 |
| `holographic_terminal` | 4.044 | 4.244 | 247.26 | 0.012 |
| `3d_security_command_center` | 4.425 | 4.538 | 225.99 | 0.033 |
| `orbiting_3d_system` | 4.143 | 4.285 | 241.39 | 0.025 |
| `3d_git_universe` | 3.832 | 3.984 | 260.99 | 0.014 |
| `split_screen_3d_compare` | 5.547 | 5.676 | 180.29 | 0.025 |

The slowest model in this run was `split_screen_3d_compare` at 5.547 ms per frame. It still measured above the 30 FPS target on the benchmark environment. The full machine-readable result is stored in `benchmarks/3d_models_benchmark.json`.

## Validation

The focused visual-model suite covers full-size RGB output, dispatch without fallback, dropdown wiring, AI Director flags, and the new pipeline camera/lighting controls.

Run it from the repository root:

```bash
PYTHONPATH=. pytest -q tests/test_new_visual_models.py
```

Run the benchmark again after renderer changes:

```bash
PYTHONPATH=. python3 benchmarks/benchmark_3d_models.py --frames 60
```
