"""원신 창을 찾아 화면을 읽는다.

창 제목·위치 조회와 화면 캡처만 한다. 게임 프로세스를 열거나 입력을 보내지 않는다.
"""

import ctypes
from ctypes import wintypes
from typing import NamedTuple

import cv2
import numpy as np

GAME_CLASS = "UnityWndClass"
GAME_TITLES = {"원신", "Genshin Impact", "原神"}

# ctypes.windll은 다른 라이브러리와 공유되므로 따로 불러와서 형식을 지정한다.
user32 = ctypes.WinDLL("user32")
dwmapi = ctypes.WinDLL("dwmapi")
_ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [_ENUM_PROC, wintypes.LPARAM]
user32.GetWindowTextW.argtypes = user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.IsWindow.argtypes = user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
user32.GetAwarenessFromDpiAwarenessContext.argtypes = [ctypes.c_void_p]
dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
dwmapi.DwmGetWindowAttribute.restype = ctypes.HRESULT  # 실패하면 OSError


class Rect(NamedTuple):
    """화면 좌표(실제 픽셀)."""

    left: int
    top: int
    right: int
    bottom: int

    @property
    def size(self) -> tuple[int, int]:
        return self.right - self.left, self.bottom - self.top


def _use_physical_pixels() -> None:
    """화면 배율(125% 등)과 관계없이 좌표를 실제 픽셀로 받는다."""
    user32.SetProcessDpiAwarenessContext(-4)  # PER_MONITOR_AWARE_V2. 이미 설정돼 있으면 실패한다.
    if user32.GetAwarenessFromDpiAwarenessContext(user32.GetThreadDpiAwarenessContext()) != 2:
        raise RuntimeError("DPI 인식을 켜지 못해 캡처 좌표가 어긋납니다")


def _visible_windows() -> list[tuple[int, str, str]]:
    found = []

    @_ENUM_PROC
    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            title, class_name = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, title, 256)
            user32.GetClassNameW(hwnd, class_name, 256)
            found.append((hwnd, title.value, class_name.value))
        return True

    user32.EnumWindows(visit, 0)
    return found


def find_window(title: str | None = None) -> int:
    """창 핸들을 돌려준다. 제목을 주지 않으면 원신 창을 찾는다."""
    _use_physical_pixels()
    windows = _visible_windows()
    for hwnd, text, class_name in windows:
        if text == title if title else class_name == GAME_CLASS and text in GAME_TITLES:
            return hwnd
    unity = [text for _, text, class_name in windows if class_name == GAME_CLASS]
    raise LookupError(f"창을 찾지 못했습니다: {title or '원신'} (열려 있는 Unity 창: {unity or '없음'})")


def is_open(hwnd: int) -> bool:
    return bool(user32.IsWindow(hwnd))


def is_foreground(hwnd: int) -> bool:
    return user32.GetForegroundWindow() == hwnd


def client_rect(hwnd: int) -> Rect:
    """제목 줄과 테두리를 뺀 게임 화면 영역."""
    size, origin = wintypes.RECT(), wintypes.POINT()
    user32.GetClientRect(hwnd, size)
    user32.ClientToScreen(hwnd, origin)
    return Rect(origin.x, origin.y, origin.x + size.right, origin.y + size.bottom)


def put_on_top(hwnd: int, rect: Rect) -> None:
    """우리 창을 이 자리에 놓고 항상 맨 위에 둔다. 게임에서 입력을 빼앗지 않는다."""
    user32.SetWindowPos(hwnd, -1, rect.left, rect.top, *rect.size, 0x0010)  # HWND_TOPMOST, SWP_NOACTIVATE


def _frame_rect(hwnd: int) -> Rect:
    """제목 줄과 테두리를 포함해 눈에 보이는 창 영역. WGC 프레임의 크기와 같다."""
    rect = wintypes.RECT()
    dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))  # DWMWA_EXTENDED_FRAME_BOUNDS
    return Rect(rect.left, rect.top, rect.right, rect.bottom)


def crop_client(frame: np.ndarray, frame_rect: Rect, client: Rect) -> np.ndarray:
    height, width = frame.shape[:2]
    if (width, height) != frame_rect.size:  # 창 크기가 방금 바뀌었으면 자를 위치를 알 수 없다
        raise ValueError(f"프레임 크기 {width}x{height}가 창 크기 {frame_rect.size}와 다릅니다")
    left, top = client.left - frame_rect.left, client.top - frame_rect.top
    client_width, client_height = client.size
    return frame[top : top + client_height, left : left + client_width]


class WgcGrabber:
    """Windows Graphics Capture로 창 하나만 읽는다. 다른 창에 가려져 있어도 게임 화면만 찍힌다."""

    def __init__(self, hwnd: int):
        from windows_capture import WindowsCapture

        self._hwnd = hwnd
        self._frame = None
        capture = WindowsCapture(cursor_capture=False, draw_border=False, window_hwnd=hwnd)

        @capture.event
        def on_frame_arrived(frame, _control):
            self._frame = frame.frame_buffer  # 버퍼는 프레임마다 따로라 계속 들고 있어도 된다

        @capture.event
        def on_closed():
            self._frame = None

        self._control = capture.start_free_threaded()

    def grab(self) -> np.ndarray | None:
        """가장 최근 화면. 프레임이 올 때마다 색을 바꾸면 CPU 코어 하나를 다 쓰므로 부를 때만 바꾼다."""
        frame = self._frame
        if frame is None:
            return None
        return cv2.cvtColor(crop_client(frame, _frame_rect(self._hwnd), client_rect(self._hwnd)), cv2.COLOR_BGRA2BGR)

    def close(self) -> None:
        self._control.stop()
