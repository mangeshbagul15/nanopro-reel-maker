from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageChops, ImageStat

from core.public_hero_cards import choose_public_icon, choose_public_hero
from core.new_nanopro_renderer import _raster_svg, _repository_vfx_card


def _base():
    return Image.new("RGBA", (360, 640), (5, 9, 20, 255))


def _args(path, is_3d=False):
    return dict(
        base=_base(),
        public_path=str(path),
        source_repo="https://github.com/example/repository",
        title="Data pipeline",
        label="3D REPOSITORY ASSET" if is_3d else "2D REPOSITORY ASSET",
        width=360,
        height=640,
        scene_idx=1,
        total_scenes=3,
        accent=(56, 189, 248),
        accent2=(52, 211, 153),
        is_3d=is_3d,
        word_action="forward",
        word_intensity=0.7,
    )


def test_repository_2d_card_is_nonblank_and_animates(tmp_path: Path):
    asset = tmp_path / "pipeline.png"
    Image.new("RGBA", (240, 160), (30, 120, 210, 255)).save(asset)
    first = _repository_vfx_card(progress=0.0, **_args(asset))
    middle = _repository_vfx_card(progress=0.5, **_args(asset))
    assert first.size == (360, 640)
    assert first.getbbox() is not None
    assert ImageStat.Stat(ImageChops.difference(first, middle)).mean[0] > 0.1


def test_repository_3d_card_is_nonblank_and_animates(tmp_path: Path):
    asset = tmp_path / "cube.obj"
    asset.write_text(
        "v -1 -1 -1\nv 1 -1 -1\nv 1 1 -1\nv -1 1 -1\n"
        "v -1 -1 1\nv 1 -1 1\nv 1 1 1\nv -1 1 1\n"
        "f 1 2 3 4\nf 5 8 7 6\nf 1 5 6 2\nf 2 6 7 3\nf 3 7 8 4\nf 5 1 4 8\n",
        encoding="utf-8",
    )
    first = _repository_vfx_card(progress=0.0, **_args(asset, is_3d=True))
    middle = _repository_vfx_card(progress=0.5, **_args(asset, is_3d=True))
    assert first.getbbox() is not None
    assert ImageStat.Stat(ImageChops.difference(first, middle)).mean[0] > 0.1


def test_missing_repository_asset_keeps_animated_safe_card(tmp_path: Path):
    missing = tmp_path / "missing.glb"
    first = _repository_vfx_card(progress=0.0, **_args(missing, is_3d=True))
    middle = _repository_vfx_card(progress=0.5, **_args(missing, is_3d=True))
    assert first.getbbox() is not None
    assert ImageStat.Stat(ImageChops.difference(first, middle)).mean[0] > 0.05


def test_repository_only_card_contains_svg_brand_badge_and_raster_fallback(tmp_path: Path):
    missing = tmp_path / "missing.svg"
    icon = choose_public_icon("PostgreSQL database schema", 0)
    fallback = choose_public_hero("PostgreSQL database schema", 0)
    args = _args(missing)
    args["brand_icon_path"] = icon["path"]
    args["brand_label"] = icon["label"]
    args["fallback_visual_path"] = fallback["path"]

    with_brand = _repository_vfx_card(progress=0.35, **args)
    without_brand_args = dict(args)
    without_brand_args.pop("brand_icon_path")
    without_brand_args.pop("brand_label")
    without_brand = _repository_vfx_card(progress=0.35, **without_brand_args)

    assert with_brand.getbbox() is not None
    assert Path(icon["path"]).suffix.lower() == ".svg"
    raster_icon = _raster_svg(icon["path"], 40, 40, tint="#F1F5F9")
    assert raster_icon is not None and raster_icon.getchannel("A").getbbox() is not None
    badge_crop = (int(360 * .58), int(640 * .18), int(360 * .96), int(640 * .34))
    delta = ImageChops.difference(with_brand.crop(badge_crop), without_brand.crop(badge_crop))
    assert ImageStat.Stat(delta).mean[0] > 1.0
