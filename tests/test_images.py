import numpy as np
import pytest

from gaj.images import load_image, region, save_png


def test_region_takes_the_same_part_at_every_resolution():
    for width, height, want in [(1920, 1080, (540, 960)), (3840, 2160, (1080, 1920))]:
        img = np.zeros((height, width, 3), np.uint8)
        img[height // 2, width // 4] = 255

        got = region(img, (0.25, 0.5, 0.75, 1.0))

        assert got.shape[:2] == want
        assert got[0, 0].tolist() == [255, 255, 255]


def test_png_survives_a_korean_path(tmp_path):
    img = np.random.default_rng(0).integers(0, 256, (8, 12, 3), np.uint8)
    path = tmp_path / "한글 폴더" / "성유물.png"

    save_png(path, img)

    assert np.array_equal(load_image(path), img)


def test_broken_image_is_an_error(tmp_path):
    path = tmp_path / "broken.png"
    path.write_bytes(b"not a png")

    with pytest.raises(ValueError, match="broken.png"):
        load_image(path)
