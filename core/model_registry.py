"""Registry additions for NanoPro Reel Maker visual models."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from .new_models import (
    NETWORK_GRAPH_MODEL,
    PIE_DONUT_CHART_MODEL,
    render_network_graph,
    render_pie_donut_chart,
    ISOMETRIC_3D_CARD_MODEL,
    GLOWING_TIMELINE_CHART_MODEL,
    render_isometric_3d_card,
    render_glowing_timeline_chart,
    TERMINAL_TYPING_MODEL,
    GIT_BRANCH_FLOW_MODEL,
    DATA_PIPELINE_3D_MODEL,
    HEATMAP_GRID_MODEL,
    DATABASE_SCHEMA_3D_MODEL,
    SECURITY_LOCK_MATRIX_MODEL,
    render_terminal_typing,
    render_git_branch_flow,
    render_data_pipeline_3d,
    render_heatmap_grid,
    render_database_schema_3d,
    render_security_lock_matrix,
    THREE_D_PIPELINE_FLOW_MODEL, THREE_D_DATABASE_EXPLORER_MODEL,
    ISOMETRIC_3D_ARCHITECTURE_MODEL, HOLOGRAPHIC_TERMINAL_MODEL,
    THREE_D_SECURITY_COMMAND_CENTER_MODEL, ORBITING_3D_SYSTEM_MODEL,
    THREE_D_GIT_UNIVERSE_MODEL, SPLIT_SCREEN_3D_COMPARE_MODEL,
    render_3d_pipeline_flow, render_3d_database_explorer,
    render_isometric_3d_architecture, render_holographic_terminal,
    render_3d_security_command_center, render_orbiting_3d_system,
    render_3d_git_universe, render_split_screen_3d_compare,
)

NEW_TIMELINE_VISUAL_MODELS: List[str] = [
    PIE_DONUT_CHART_MODEL,
    NETWORK_GRAPH_MODEL,
    ISOMETRIC_3D_CARD_MODEL,
    GLOWING_TIMELINE_CHART_MODEL,
    TERMINAL_TYPING_MODEL,
    GIT_BRANCH_FLOW_MODEL,
    DATA_PIPELINE_3D_MODEL,
    HEATMAP_GRID_MODEL,
    DATABASE_SCHEMA_3D_MODEL,
    SECURITY_LOCK_MATRIX_MODEL,
    THREE_D_PIPELINE_FLOW_MODEL, THREE_D_DATABASE_EXPLORER_MODEL,
    ISOMETRIC_3D_ARCHITECTURE_MODEL, HOLOGRAPHIC_TERMINAL_MODEL,
    THREE_D_SECURITY_COMMAND_CENTER_MODEL, ORBITING_3D_SYSTEM_MODEL,
    THREE_D_GIT_UNIVERSE_MODEL, SPLIT_SCREEN_3D_COMPARE_MODEL,
]

VISUAL_MODEL_LABELS: Dict[str, str] = {
    PIE_DONUT_CHART_MODEL: "Pie / Donut Chart",
    NETWORK_GRAPH_MODEL: "Network Graph",
    ISOMETRIC_3D_CARD_MODEL: "3D Isometric Card",
    GLOWING_TIMELINE_CHART_MODEL: "Glowing Timeline Chart",
    TERMINAL_TYPING_MODEL: "Terminal Typing",
    GIT_BRANCH_FLOW_MODEL: "Git Branch Flow",
    DATA_PIPELINE_3D_MODEL: "3D Data Pipeline",
    HEATMAP_GRID_MODEL: "Heatmap Grid",
    DATABASE_SCHEMA_3D_MODEL: "3D Database Schema",
    SECURITY_LOCK_MATRIX_MODEL: "Security Lock Matrix",
    THREE_D_PIPELINE_FLOW_MODEL: "3D Pipeline Flow",
    THREE_D_DATABASE_EXPLORER_MODEL: "3D Database Explorer",
    ISOMETRIC_3D_ARCHITECTURE_MODEL: "Isometric 3D Architecture",
    HOLOGRAPHIC_TERMINAL_MODEL: "Holographic Terminal",
    THREE_D_SECURITY_COMMAND_CENTER_MODEL: "3D Security Command Center",
    ORBITING_3D_SYSTEM_MODEL: "Orbiting 3D System",
    THREE_D_GIT_UNIVERSE_MODEL: "3D Git Universe",
    SPLIT_SCREEN_3D_COMPARE_MODEL: "Split Screen 3D Compare",
}

VISUAL_MODEL_RENDERERS = {
    PIE_DONUT_CHART_MODEL: render_pie_donut_chart,
    NETWORK_GRAPH_MODEL: render_network_graph,
    ISOMETRIC_3D_CARD_MODEL: render_isometric_3d_card,
    GLOWING_TIMELINE_CHART_MODEL: render_glowing_timeline_chart,
    TERMINAL_TYPING_MODEL: render_terminal_typing,
    GIT_BRANCH_FLOW_MODEL: render_git_branch_flow,
    DATA_PIPELINE_3D_MODEL: render_data_pipeline_3d,
    HEATMAP_GRID_MODEL: render_heatmap_grid,
    DATABASE_SCHEMA_3D_MODEL: render_database_schema_3d,
    SECURITY_LOCK_MATRIX_MODEL: render_security_lock_matrix,
    THREE_D_PIPELINE_FLOW_MODEL: render_3d_pipeline_flow,
    THREE_D_DATABASE_EXPLORER_MODEL: render_3d_database_explorer,
    ISOMETRIC_3D_ARCHITECTURE_MODEL: render_isometric_3d_architecture,
    HOLOGRAPHIC_TERMINAL_MODEL: render_holographic_terminal,
    THREE_D_SECURITY_COMMAND_CENTER_MODEL: render_3d_security_command_center,
    ORBITING_3D_SYSTEM_MODEL: render_orbiting_3d_system,
    THREE_D_GIT_UNIVERSE_MODEL: render_3d_git_universe,
    SPLIT_SCREEN_3D_COMPARE_MODEL: render_split_screen_3d_compare,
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
