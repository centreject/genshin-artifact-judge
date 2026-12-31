import cv2
import numpy as np

from gaj.capture.change import SettleDetector


def panel(*lines):
    """1080p 상세 패널과 비슷한 크기의 그림. 글자 크기도 게임 화면과 비슷하게 둔다."""
    img = np.full((800, 420, 3), (216, 229, 236), np.uint8)
    for i, line in enumerate(lines):
        cv2.putText(img, line, (20, 300 + 40 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 70, 60), 2)
    return img


A = panel("CRIT Rate+3.5%", "ATK+19")
B = panel("CRIT Rate+3.9%", "ATK+19")


def feed(detector, *screens):
    return [detector.update(screen) for screen in screens]


def test_fires_once_when_the_screen_stays_still():
    assert feed(SettleDetector(still=3), A, A, A, A, A) == [False, False, True, False, False]


def test_one_changed_digit_is_a_new_screen():
    detector = SettleDetector(still=3)
    feed(detector, A, A, A)

    assert feed(detector, B, B, B) == [False, False, True]


def test_moving_screen_never_fires():
    assert not any(feed(SettleDetector(still=3), A, B, A, B, A, B, A))


def test_slow_fade_does_not_fire_until_it_ends():
    fade = [np.full_like(A, level) for level in range(0, 200, 10)]
    detector = SettleDetector(still=3)

    assert not any(feed(detector, *fade))
    assert any(feed(detector, fade[-1], fade[-1]))


def test_going_back_to_a_saved_screen_does_not_fire_again():
    detector = SettleDetector(still=3)
    feed(detector, A, A, A, B, B, B)

    assert not any(feed(detector, A, A, A, A))


def test_same_artifact_at_a_new_resolution_is_a_new_screen():
    detector = SettleDetector(still=3)
    feed(detector, A, A, A)
    bigger = cv2.resize(A, None, fx=4 / 3, fy=4 / 3)

    assert feed(detector, bigger, bigger, bigger) == [False, False, True]


def test_live_view_fires_again_after_looking_at_another_screen():
    """실시간 판정에서는 앞의 성유물로 돌아가도 다시 판정해야 한다."""
    detector = SettleDetector(still=2, remember_all=False)

    assert feed(detector, A, A, B, B, A, A) == [False, True, False, True, False, True]


def test_knows_whether_the_last_reported_screen_is_still_showing():
    detector = SettleDetector(still=2, remember_all=False)
    showing = []
    for screen in (A, A, B, A, B, B):
        detector.update(screen)
        showing.append(detector.showing_last)

    assert showing == [False, True, False, True, False, True]
