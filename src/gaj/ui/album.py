"""화면에 쓸 그림을 꺼내 준다. 아직 없는 그림은 필요해졌을 때 뒤에서 받는다."""

import contextlib
import functools
import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QPixmap

from gaj import pictures

REST = 60  # 받지 못하면 이만큼(초) 쉬었다가 다시 해 본다
TOGETHER = 8  # 한꺼번에 받는 그림 수


class Album(QObject):
    arrived = Signal()  # 없던 그림이 생겼다. 다시 그리면 된다
    _done = Signal(str, object)  # 뒤에서 도는 스레드가 화면 스레드에 넘기는 결과

    def __init__(self):
        super().__init__()
        self._index = pictures.load_index()
        self._pixmaps: dict[tuple[str, int], QPixmap] = {}
        self._asked: set[str] = set()
        self._rest_until = 0.0
        self._turns = threading.Semaphore(TOGETHER)
        self._done.connect(self._receive)

    @property
    def resting(self) -> bool:
        return time.monotonic() < self._rest_until

    def character(self, name: str) -> pictures.Portrait | None:
        portrait = self._index.character(name)
        if portrait is None:
            self._ask("목록", pictures.fetch_index)
        return portrait

    def piece(self, set_name: str, slot: str) -> QPixmap | None:
        url = self._index.piece(set_name, slot)
        if url is None:
            self._ask("목록", pictures.fetch_index)
        return url and self.pixmap(url)

    def pixmap(self, url: str, side: int = 0) -> QPixmap | None:
        """side를 주면 그 픽셀 크기로 미리 줄여 준다. 그릴 때 줄이면 픽셀을 건너뛰어 가는 선이 끊긴다."""
        if (url, side) not in self._pixmaps:
            path = pictures.saved(url)
            if path is None:
                self._ask(url, functools.partial(pictures.download, url))
                return None
            pixmap = QPixmap(str(path))
            if side and not pixmap.isNull():
                pixmap = pixmap.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self._pixmaps[url, side] = pixmap
        pixmap = self._pixmaps[url, side]
        return None if pixmap.isNull() else pixmap

    def _ask(self, what: str, work: Callable) -> None:
        """같은 것은 한 번만 받는다. 위키에 아직 없는 이름 때문에 목록을 거듭 받지 않는다."""
        if what in self._asked or self.resting:
            return
        self._asked.add(what)
        # ThreadPoolExecutor는 프로그램이 끝날 때 받던 것을 모두 기다려서, 창을 닫아도 한참 남는다.
        threading.Thread(target=self._work, args=(what, work), daemon=True).start()

    def _work(self, what: str, work: Callable) -> None:
        with self._turns:
            try:
                result = work()
            except Exception as error:  # 인터넷이 끊겼거나 위키가 바뀌었다. 그림 없이 계속한다
                result = error
        with contextlib.suppress(RuntimeError):  # 받는 사이에 창이 닫혔다
            self._done.emit(what, result)

    def _receive(self, what: str, result: object) -> None:
        if isinstance(result, Exception):
            self._asked.discard(what)
            self._rest_until = time.monotonic() + REST
            return
        if isinstance(result, pictures.Index):
            self._index = result
        self.arrived.emit()
