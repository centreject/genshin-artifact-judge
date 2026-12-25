from pathlib import Path

import numpy as np
import pytest
from collect import shows_panel

from gaj.images import load_image

SCREENS = Path(__file__).parent / "fixtures" / "screens"


def screen(panel_color):
    """1440p 화면 흉내. 상세 패널의 글 바탕만 칠한다."""
    img = np.full((1440, 2560, 3), (70, 60, 50), np.uint8)
    img[540:1280, 1745:2399] = panel_color
    return img


def test_only_the_bag_detail_panel_is_collected():
    assert shows_panel(screen((216, 229, 236)))
    assert not shows_panel(screen((70, 60, 50)))  # 패널이 없는 화면


def test_white_loading_screen_is_not_a_panel():
    assert not shows_panel(np.full((1440, 2560, 3), 255, np.uint8))


@pytest.mark.parametrize("path", sorted((SCREENS / "full_masked").glob("*.png")), ids=lambda p: p.name)
def test_real_bag_screens_are_collected(path):
    assert shows_panel(load_image(path))
