"""게임 화면을 지켜보다가 성유물이 바뀌면 다시 읽는다."""

import threading
import time
from collections.abc import Callable, Iterable, Iterator

import numpy as np

from gaj.capture.change import SettleDetector
from gaj.capture.window import WgcGrabber, find_window, is_foreground, is_open
from gaj.images import region
from gaj.recognize import NO_PANEL, Reading, recognize, warm_up
from gaj.vision.panel import Place, find_place, is_scrolled

HIDDEN = None  # 띄울 것이 없다
READING = "reading"  # 앞 성유물의 판정을 지웠고, 새 성유물은 아직 읽지 못했다

# 원신은 글자를 한 프레임에 모두 바꾸지만, 자물쇠 그림은 0.05초쯤 뒤에 따라 바뀐다. 0.06초 동안 그대로여야 읽는다.
POLL_SECONDS = 0.015
STILL = 5


def read_screen(frame: np.ndarray) -> Reading | None:
    """화면에 보이는 성유물. 무기처럼 바탕색만 같은 패널이면 HIDDEN."""
    reading = recognize(frame)
    if NO_PANEL not in reading.problems:
        return reading
    return Reading(None, ["상세 패널을 맨 위로 올려 주세요 (마우스 휠)"]) if is_scrolled(frame) else HIDDEN


def watch[T](
    frames: Iterable[np.ndarray | None], read: Callable[[np.ndarray], T], still: int = STILL
) -> Iterator[tuple[T | str | None, Place | None]]:
    """오버레이에 보여 줄 것이 바뀔 때마다 (보여 줄 것, 패널의 자리)를 내놓는다.

    보여 줄 것은 HIDDEN, READING, read의 결과 중 하나다. 앞 성유물의 판정을 새 성유물의 것으로 착각하지 않도록,
    패널이 바뀌면 바로 READING을 내놓는다. read가 HIDDEN을 돌려주면 성유물이 아닌 패널이다.
    """
    detector = SettleDetector(still, remember_all=False)
    shown = shown_at = result = HIDDEN
    for frame in frames:
        place = None if frame is None else find_place(frame)
        if place is None:
            now = HIDDEN
        elif detector.update(region(frame, place.watch)):
            now = result = read(frame)
        elif detector.showing_last:
            now = result
        else:
            now = HIDDEN if shown is HIDDEN else READING
        if now is not shown or (now is not HIDDEN and place != shown_at):
            shown, shown_at = now, place
            yield now, place


def _frames(hwnd: int, grabber: WgcGrabber, stop: threading.Event) -> Iterator[np.ndarray | None]:
    while is_open(hwnd) and not stop.is_set():
        time.sleep(POLL_SECONDS)  # stop.wait는 16ms 단위로만 깨어나 느리다
        if not is_foreground(hwnd):
            yield None
            continue
        try:
            yield grabber.grab()
        except (ValueError, OSError):  # 창 크기를 바꾸는 중이거나 방금 닫혔다
            continue


def play(show: Callable, found: Callable[[int | None], None], stop: threading.Event) -> None:
    """원신 창을 찾아 지켜보며, 오버레이에 보여 줄 것이 바뀌면 show로 알린다. 게임을 껐다 켜도 이어진다."""
    warm_up()
    while not stop.is_set():
        try:
            hwnd = find_window()
        except LookupError:
            stop.wait(1)
            continue
        found(hwnd)
        grabber = WgcGrabber(hwnd)
        try:
            for now, place in watch(_frames(hwnd, grabber, stop), read_screen):
                show(now, place)
        finally:
            grabber.close()
        show(HIDDEN, None)
        found(None)
