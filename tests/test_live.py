"""화면이 바뀔 때 오버레이에 무엇을 보여 줄지 정하는 흐름."""

import cv2
import numpy as np
import pytest
from test_labels import SCREENS

from gaj.images import load_image
from gaj.live import HIDDEN, READING, read_screen, watch
from gaj.vision.panel import BAG, SALVAGE, find_place

PAPERS = {BAG: (405, 960, 1309, 1799), SALVAGE: (405, 864, 1347, 1873)}


def screen(text, place=BAG):
    """1080p 화면 흉내. 상세 패널의 글 바탕과 글자만 있다."""
    img = np.full((1080, 1920, 3), (70, 60, 50), np.uint8)
    top, bottom, left, right = PAPERS[place]
    img[top:bottom, left:right] = (216, 229, 236)
    cv2.putText(img, text, (1400, 600), cv2.FONT_HERSHEY_SIMPLEX, 1, (80, 70, 60), 2)
    return img


A, B, NO_PANEL = screen("CRIT+3.5%"), screen("CRIT+3.9%"), np.zeros((1080, 1920, 3), np.uint8)
STILL = 3


def run(*frames):
    """보여 준 것의 목록과, 읽은 화면의 목록."""
    read = []

    def fake_read(frame):
        read.append("A" if frame is A else "B" if frame is B else "?")
        return f"{read[-1]}{len(read)}"

    return [now for now, _ in watch(frames, fake_read, still=STILL)], read


def test_verdict_appears_once_the_panel_is_still():
    assert run(*[A] * 10) == (["A1"], ["A"])


def test_old_verdict_disappears_as_soon_as_the_panel_changes():
    shown, _ = run(*[A] * STILL, B)

    assert shown == ["A1", READING]


def test_every_artifact_gets_its_own_verdict_even_when_going_back():
    assert run(*[A] * STILL, *[B] * STILL, *[A] * STILL) == (["A1", READING, "B2", READING, "A3"], ["A", "B", "A"])


def test_panel_that_blinks_and_returns_is_not_read_again():
    assert run(*[A] * STILL, B, A) == (["A1", READING, "A1"], ["A"])


def test_overlay_hides_without_a_panel():
    assert run(*[A] * STILL, NO_PANEL, NO_PANEL, None)[0] == ["A1", HIDDEN]


def test_verdict_returns_at_once_when_the_game_comes_back_to_the_front():
    assert run(*[A] * STILL, None, A) == (["A1", HIDDEN, "A1"], ["A"])


def test_nothing_flashes_over_panels_that_are_not_artifacts():
    """무기 탭의 상세 패널은 바탕색이 같다. 읽어 보니 성유물이 아니면 계속 숨겨 둔다."""
    assert list(watch([A] * STILL + [B] * STILL, lambda _: HIDDEN, still=STILL)) == []


def test_salvage_screen_has_the_panel_in_another_place():
    """가방에서 분해 화면으로 바로 넘어가도 새 자리에서 다시 읽는다."""
    salvage = screen("CRIT+3.5%", SALVAGE)

    shown = list(watch([A] * STILL + [salvage] * STILL, lambda frame: "가방" if frame is A else "분해", still=STILL))

    assert shown == [("가방", BAG), (READING, SALVAGE), ("분해", SALVAGE)]


# ---- 실제 화면


def scrolled(path, notch=186):
    """상세 패널 위에서 휠을 한 칸 내린 모습. 이름과 부위가 위로 밀려나고, 맨 아래 `장착 중` 띠는 그대로다."""
    img = load_image(path)
    left, right, bottom = (1744, 2400, 1200) if find_place(img) == BAG else (1793, 2497, 1140)
    img[160 : bottom - notch, left:right] = img[160 + notch : bottom, left:right].copy()
    img[bottom - notch : bottom, left:right] = (216, 229, 236)
    return img


FULL = sorted((SCREENS / "full_masked").iterdir())


@pytest.mark.parametrize("path", FULL, ids=lambda p: p.name)
def test_scrolled_panel_asks_to_scroll_back(path):
    """휠을 내린 채로 다른 성유물을 눌러도 그대로 내려가 있다. 아무것도 안 뜨면 이유를 알 수 없다."""
    reading = read_screen(scrolled(path))

    assert reading.artifact is None
    assert "맨 위로" in reading.problems[0]


@pytest.mark.parametrize("path", FULL, ids=lambda p: p.name)
def test_normal_panel_is_read(path):
    assert read_screen(load_image(path)).problems == []


def test_panel_that_is_not_an_artifact_is_hidden():
    """무기의 상세 패널에는 초록색 세트 이름이 없다."""
    assert read_screen(A) is HIDDEN
    tall = A.copy()
    tall[300:960, 1309:1799] = (216, 229, 236)
    assert read_screen(tall) is HIDDEN
