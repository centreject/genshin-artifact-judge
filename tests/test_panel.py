import cv2
import numpy as np
import pytest
from test_labels import LABELS, SCREENS

from gaj.images import load_image
from gaj.vision.panel import find_panel, read_icons

BY_FILE = {label["file"]: label for label in LABELS}
FULL = sorted((SCREENS / "full_masked").glob("*.png"))


def icons(label):
    return label["rarity"], label["locked"], label["starred"], label["equipped"]


@pytest.mark.parametrize("width", [1280, 1920, 2560, 3840])
@pytest.mark.parametrize("path", FULL, ids=lambda p: p.name)
def test_panel_is_found_at_any_resolution(path, width):
    screen = load_image(path)
    screen = cv2.resize(screen, (width, width * 9 // 16), interpolation=cv2.INTER_AREA)

    panel = find_panel(screen)

    assert read_icons(panel) == icons(BY_FILE[path.name])


def test_panel_is_found_anywhere_on_the_screen():
    """창이나 화면 비율이 달라져 패널 위치가 바뀌어도 찾는다."""
    screen = load_image(FULL[0])
    moved = np.zeros((1600, 3440, 3), np.uint8)
    moved[100:1540, 400:2960] = screen

    assert np.array_equal(find_panel(moved), find_panel(screen))


@pytest.mark.parametrize("label", LABELS, ids=lambda label: label["file"])
def test_icons_match_the_label(label):
    assert read_icons(find_panel(load_image(SCREENS / "panels" / label["file"]))) == icons(label)


@pytest.mark.parametrize("color", [0, 255])
def test_screen_without_a_panel(color):
    assert find_panel(np.full((1080, 1920, 3), color, np.uint8)) is None


def test_small_paper_colored_button_is_not_a_panel():
    screen = np.zeros((1080, 1920, 3), np.uint8)
    screen[980:1040, 1560:1800] = (216, 229, 236)

    assert find_panel(screen) is None


def test_partly_covered_stars_are_not_counted_as_a_lower_rarity():
    panel = find_panel(load_image(FULL[0])).copy()
    panel[318:360, 165:270] = (60, 120, 180)

    assert read_icons(panel)[0] is None


def test_covered_icons_are_not_guessed():
    """다른 창이나 알림이 아이콘을 가리면 모른다고 답한다."""
    panel = find_panel(load_image(FULL[0])).copy()
    panel[:] = 180

    assert read_icons(panel) == (None, None, None, False)


def test_screen_cut_below_the_text_is_not_equipped():
    """장착 표시는 글 바탕 바로 아래에 붙는다. 그 아래가 잘린 이미지도 나머지는 읽는다."""
    label = next(label for label in LABELS if label["equipped"])
    panel = load_image(SCREENS / "panels" / label["file"])[:1059]

    assert read_icons(find_panel(panel)) == (*icons(label)[:3], False)
