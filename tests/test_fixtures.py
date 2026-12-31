"""커밋할 테스트 이미지에 UID가 남지 않는지 확인한다."""

from pathlib import Path

import numpy as np
import pytest
from export_fixtures import export, uid_is_hidden

from gaj.images import load_image, save_png

SCREENS = Path(__file__).parent / "fixtures" / "screens"


def committed(folder):
    return [p for p in sorted((SCREENS / folder).rglob("*")) if p.is_file() and p.suffix != ".json"]


@pytest.fixture
def raw(tmp_path):
    """1080p 화면 흉내. 상세 패널의 양 끝 모서리와 UID 자리에만 색이 있다."""
    img = np.zeros((1080, 1920, 3), np.uint8)
    img[120, 1308] = (255, 0, 0)  # 패널 왼쪽 위
    img[959, 1799] = (0, 255, 0)  # 패널 오른쪽 아래
    img[1056:1073, 1680:1860] = (0, 0, 255)  # UID
    path = tmp_path / "raw" / "a.png"
    save_png(path, img)
    return path


def test_panel_crop_has_the_whole_panel_but_not_the_uid(raw, tmp_path):
    export(raw, tmp_path / "out", full=False)

    colors = {tuple(c) for c in load_image(tmp_path / "out" / "panels" / "a.png").reshape(-1, 3).tolist()}

    assert colors == {(0, 0, 0), (255, 0, 0), (0, 255, 0)}
    assert not (tmp_path / "out" / "full_masked").exists()


def test_full_screen_keeps_everything_but_the_uid(raw, tmp_path):
    export(raw, tmp_path / "out", full=True)

    full = load_image(tmp_path / "out" / "full_masked" / "a.png")
    colors = {tuple(c) for c in full.reshape(-1, 3).tolist()}

    assert full.shape == (1080, 1920, 3)
    assert colors == {(0, 0, 0), (255, 0, 0), (0, 255, 0)}
    assert uid_is_hidden(full)
    assert not uid_is_hidden(load_image(raw))


def test_salvage_screen_crop_has_its_wider_panel(tmp_path):
    """분해 화면의 패널은 가방 화면보다 오른쪽에 있고 더 넓다."""
    img = np.zeros((1080, 1920, 3), np.uint8)
    img[405:864, 1347:1873] = (216, 229, 236)  # 글 바탕
    img[120, 1346] = (255, 0, 0)  # 패널 왼쪽 위
    img[863, 1873] = (0, 255, 0)  # 패널 오른쪽 아래
    img[1056:1073, 1680:1860] = (0, 0, 255)  # UID
    save_png(tmp_path / "a.png", img)

    export(tmp_path / "a.png", tmp_path / "out", full=False)

    colors = {tuple(c) for c in load_image(tmp_path / "out" / "panels" / "a.png").reshape(-1, 3).tolist()}
    assert colors == {(0, 0, 0), (216, 229, 236), (255, 0, 0), (0, 255, 0)}


def test_other_aspect_ratios_are_refused(tmp_path):
    path = tmp_path / "wide.png"
    save_png(path, np.zeros((1080, 2560, 3), np.uint8))

    with pytest.raises(ValueError, match="16:9"):
        export(path, tmp_path / "out", full=True)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("path", committed("full_masked"), ids=lambda p: p.name)
def test_committed_full_screen_hides_the_uid(path):
    assert uid_is_hidden(load_image(path))


@pytest.mark.parametrize("path", committed("panels"), ids=lambda p: p.name)
def test_committed_panel_is_not_a_full_screen(path):
    height, width = load_image(path).shape[:2]
    assert height > width
