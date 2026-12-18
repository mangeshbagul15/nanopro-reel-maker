"""Registry additions for NanoPro Reel Maker visual models."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from .new_models import (
    NETWORK_GRAPH_MODEL,
    PIE_DONUT_CHART_MODEL,
    render_network_graph,
    render_pie_donut_chart,
)

NEW_TIMELINE_VISUAL_MODELS: List[str] = [
    PIE_DONUT_CHART_MODEL,
    NETWORK_GRAPH_MODEL,
]

VISUAL_MODEL_LABELS: Dict[str, str] = {
    PIE_DONUT_CHART_MODEL: "Pie / Donut Chart",
    NETWORK_GRAPH_MODEL: "Network Graph",
}

VISUAL_MODEL_RENDERERS = {
    PIE_DONUT_CHART_MODEL: render_pie_donut_chart,
    NETWORK_GRAPH_MODEL: render_network_graph,
}


def extend_visual_model_options(existing: Iterable[str]) -> List[str]:
    """Return existing options plus new models, without duplicate entries."""
    options = list(existing)
    for model in NEW_TIMELINE_VISUAL_MODELS:
        if model not in options:
            options.append(model)
    return options


def render_new_visual_model(
    model: str,
    scene: Dict[str, Any],
    frame: int,
    fps: float,
    size: tuple,
) -> Optional[Any]:
    """Render a new model, or return None for an existing model."""
    renderer = VISUAL_MODEL_RENDERERS.get(model)
    if renderer is None:
        return None
    return renderer(scene, frame, fps, size)
