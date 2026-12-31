"""화면이 바뀌고 멈춘 순간을 찾는다."""

import cv2
import numpy as np

VIEW_WIDTH = 320  # 비교용으로 줄인 너비(px). 해상도가 달라도 같은 기준으로 비교한다.
CHANGED_LEVEL = 16  # 밝기(0~255)가 이보다 많이 달라야 바뀐 픽셀로 센다.
CHANGED_PIXELS = 4  # 바뀐 픽셀이 이만큼 있으면 다른 화면이다. 숫자 한 글자 차이도 잡아야 한다.


def _same(a: np.ndarray, b: np.ndarray) -> bool:
    return np.count_nonzero(cv2.absdiff(a, b) > CHANGED_LEVEL) < CHANGED_PIXELS


class SettleDetector:
    """새 화면이 나타나 멈추면 한 번만 True를 돌려준다.

    remember_all이면 전에 알린 화면으로 돌아가도 알리지 않는다. 아니면 바로 앞에 알린 화면만 기억한다.
    """

    def __init__(self, still: int = 3, remember_all: bool = True):
        self._still = still  # 연속으로 몇 번 같아야 멈춘 것으로 볼지
        self._remember_all = remember_all
        self._size = None
        self.showing_last = False  # 마지막으로 알린 화면이 지금도 보이는지

    def update(self, image: np.ndarray) -> bool:
        if image.shape != self._size:  # 해상도가 바뀌면 같은 성유물도 새 화면으로 본다
            self._size, self._anchor, self._count, self._seen = image.shape, None, 0, []
        height, width = image.shape[:2]
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        view = cv2.resize(gray, (VIEW_WIDTH, VIEW_WIDTH * height // width), interpolation=cv2.INTER_AREA)

        # 직전 화면이 아니라 멈추기 시작한 화면과 비교해야 천천히 바뀌는 화면을 멈춘 것으로 착각하지 않는다.
        if self._anchor is None or not _same(view, self._anchor):
            self._anchor, self._count = view, 0
        self._count += 1

        fires = self._count == self._still and not any(_same(view, seen) for seen in self._seen)
        if fires:
            self._seen = [*self._seen, view] if self._remember_all else [view]
        self.showing_last = bool(self._seen) and _same(view, self._seen[-1])
        return fires
