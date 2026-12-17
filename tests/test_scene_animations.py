from PIL import Image, ImageChops, ImageFont, ImageStat

from core.new_nanopro_renderer import (
    _draw_code_snippet_card,
    _draw_funnel_gauge_card,
    _draw_metric_bars_card,
)


def _base():
    return Image.new("RGBA", (720, 1280), (5, 9, 20, 255))


def _font(size, bold=False):
    return ImageFont.load_default()


def _different(first, second):
    diff = ImageChops.difference(first.convert("RGB"), second.convert("RGB"))
    return ImageStat.Stat(diff).mean[0] > 0.001


def test_code_card_reveals_characters_with_frame_progress():
    args = dict(
        img=_base(),
        panel=(50, 180, 670, 1050),
        raw_code="SELECT customer_id, COUNT(*) FROM orders WHERE status = 'paid';",
        node_labels=["Read source", "Filter rows", "Aggregate"],
        active_step=1,
        bg0=(7, 10, 18),
        bg1=(17, 24, 39),
        accents=((56, 189, 248), (168, 85, 247), (34, 211, 238), (52, 211, 153)),
        white=(245, 250, 255),
        muted=(148, 163, 184),
        font_fn=_font,
        width=720,
        height=1280,
        domain="data engineering",
    )
    first = _draw_code_snippet_card(**{**args, "img": _base()}, progress=0.0)
    middle = _draw_code_snippet_card(**{**args, "img": _base()}, progress=0.5)
    final = _draw_code_snippet_card(**{**args, "img": _base()}, progress=1.0)
    assert _different(first, middle)
    assert _different(middle, final)


def test_funnel_sla_gauge_animates_with_frame_progress():
    args = dict(
        img=_base(),
        panel=(50, 180, 670, 1050),
        node_labels=["Ingest", "Validate", "Publish"],
        metrics=[{"label": "SLA", "value": 99.5, "unit": "%"}],
        active_step=2,
        bg0=(7, 10, 18),
        accents=((56, 189, 248), (168, 85, 247), (34, 211, 238), (52, 211, 153)),
        white=(245, 250, 255),
        font_fn=_font,
        width=720,
        height=1280,
    )
    first = _draw_funnel_gauge_card(**{**args, "img": _base()}, progress=0.0)
    final = _draw_funnel_gauge_card(**{**args, "img": _base()}, progress=1.0)
    assert _different(first, final)


def test_metric_sla_gauge_and_bars_animate_together():
    args = dict(
        img=_base(),
        panel=(50, 180, 670, 1050),
        metrics=[
            {"label": "SLA Uptime", "value": 99.9, "unit": "%", "tone": "good"},
            {"label": "Latency", "value": 42, "unit": "ms", "tone": "fast"},
            {"label": "Events", "value": 800, "unit": "k", "tone": "clean"},
        ],
        active_step=0,
        p=0.0,
        bg0=(7, 10, 18),
        bg1=(17, 24, 39),
        accents=((56, 189, 248), (168, 85, 247), (34, 211, 238), (52, 211, 153)),
        white=(245, 250, 255),
        muted=(148, 163, 184),
        font_fn=_font,
        width=720,
        height=1280,
    )
    first = _draw_metric_bars_card(**{**args, "img": _base()})
    args["p"] = 0.7
    final = _draw_metric_bars_card(**{**args, "img": _base()})
    assert _different(first, final)
