"""Windows 내장 OCR(한국어)로 글자를 읽는다."""

import threading

import cv2
import numpy as np
from winrt.windows.globalization import Language
from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter

# 엔진은 처음 읽을 때 느려서 재사용한다. 엔진 하나로 동시에 두 장을 읽을 수 없어 스레드마다 따로 둔다.
_threads = threading.local()


def _engine() -> OcrEngine:
    if not hasattr(_threads, "engine"):
        engine = OcrEngine.try_create_from_language(Language("ko"))
        if engine is None:
            raise RuntimeError("Windows 한국어 OCR이 없습니다. 설정 → 시간 및 언어에서 한국어 언어 팩을 설치하세요.")
        _threads.engine = engine
    return _threads.engine


def read_lines(img: np.ndarray) -> list[tuple[float, float, str]]:
    """BGR 이미지에서 읽은 줄마다 (세로 중심, 왼쪽 끝, 글자)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    writer = DataWriter()
    writer.write_bytes(gray.tobytes())
    height, width = gray.shape
    bitmap = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.GRAY8, width, height)
    lines = []
    for line in _engine().recognize_async(bitmap).get().lines:
        boxes = [word.bounding_rect for word in line.words]
        top, bottom = min(b.y for b in boxes), max(b.y + b.height for b in boxes)
        lines.append(((top + bottom) / 2, min(b.x for b in boxes), line.text))
    return lines
