import numpy as np
import pytest

from gaj.capture.window import Rect, crop_client, find_window


def test_title_bar_and_borders_are_cut_off():
    frame = np.zeros((800, 1300, 3), np.uint8)
    frame[32, 1] = 255  # 제목 줄 32px, 테두리 1px 안쪽의 첫 픽셀

    got = crop_client(frame, Rect(100, 100, 1400, 900), Rect(101, 132, 1399, 899))

    assert got.shape[:2] == (767, 1298)
    assert got[0, 0].tolist() == [255, 255, 255]


def test_borderless_window_is_kept_whole():
    frame = np.zeros((1440, 2560, 3), np.uint8)
    whole = Rect(0, 0, 2560, 1440)

    assert crop_client(frame, whole, whole).shape == (1440, 2560, 3)


def test_frame_from_before_a_resize_is_an_error():
    old_frame = np.zeros((1080, 1920, 3), np.uint8)
    whole = Rect(0, 0, 2560, 1440)

    with pytest.raises(ValueError, match="1920x1080"):
        crop_client(old_frame, whole, whole)


def test_missing_window_is_an_error():
    with pytest.raises(LookupError, match="이런 제목의 창은 없음"):
        find_window("이런 제목의 창은 없음")
