"""Regression tests for the six additional non-overlapping 3D visual models."""
from PIL import Image
import pytest

from core.extended_3d_models import MODEL_IDS, MODEL_LABELS, RENDERERS
from core.model_registry import VISUAL_MODEL_RENDERERS, render_new_visual_model
from core.visual_model_catalog import VISUAL_MODEL_IDS, TIMELINE_VISUAL_MODEL_LABELS


SCENE = {
    "topic": "Custom operational scenario",
    "title": "Topic-derived decision flow",
    "narration": "Review the signal, apply policy, route the result and retire the resource.",
    "steps": [{"label": "Input"}, {"label": "Review"}, {"label": "Result"}],
}


@pytest.mark.parametrize("model", MODEL_IDS)
def test_extended_model_renders_full_canvas_and_sparse_fallback(model):
    assert model in VISUAL_MODEL_IDS
    assert model in VISUAL_MODEL_RENDERERS
    assert TIMELINE_VISUAL_MODEL_LABELS[model] == MODEL_LABELS[model]
    for scene in (SCENE, {}):
        image = RENDERERS[model](scene, 11, 30, (360, 640))
        assert isinstance(image, Image.Image)
        assert image.size == (360, 640)
        assert image.getbbox() == (0, 0, 360, 640)
    routed = render_new_visual_model(model, SCENE, 12, 30, (270, 480))
    assert routed.size == (270, 480)


@pytest.mark.parametrize("model", MODEL_IDS)
def test_extended_model_motion_and_focus_are_dynamic(model):
    first = RENDERERS[model]({**SCENE, "_active_step": 0}, 0, 30, (360, 640))
    second = RENDERERS[model]({**SCENE, "_active_step": 2}, 17, 30, (360, 640))
    assert first.tobytes() != second.tobytes()
