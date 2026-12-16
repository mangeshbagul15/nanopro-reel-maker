from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageChops, ImageStat

from core.new_nanopro_renderer import _repository_vfx_card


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
