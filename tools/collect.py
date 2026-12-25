r"""상세 패널이 바뀌고 멈출 때마다 원본 화면을 raw/screens/에 저장한다 (P0 데이터 수집).

    .venv\Scripts\python tools\collect.py

가방 → 성유물 화면에서 성유물을 하나씩 클릭한다. 알림음이 나면 저장된 것이니 다음 성유물로 넘어간다.
원신 창이 맨 앞에 있고 상세 패널이 보일 때만 저장한다. 끝내려면 이 창에서 Ctrl+C를 누른다.
"""

import argparse
import time
import winsound
from datetime import datetime

import cv2
import numpy as np

from export_fixtures import RAW
from gaj.capture.change import SettleDetector
from gaj.capture.window import WgcGrabber, find_window, is_foreground, is_open
from gaj.images import region, save_png

# 상세 패널 안쪽만 본다. 바깥 배경이 움직여도 멈춘 것으로 판단하기 위해서다.
WATCH_BOX = (0.685, 0.115, 0.935, 0.885)
POLL_SECONDS = 0.1

# 글자가 없는 패널 왼쪽 여백과 그 바탕색(BGR). 원신 7.2의 저장본 57장에서 모두 정확히 이 색이었다.
PAPER_BOX = (0.684, 0.40, 0.692, 0.82)
PAPER = np.array((216, 229, 236))


def shows_panel(frame: np.ndarray) -> bool:
    return bool(cv2.inRange(region(frame, PAPER_BOX), PAPER - 8, PAPER + 8).all())


def main() -> None:
    parser = argparse.ArgumentParser(description="성유물을 넘길 때마다 원본 화면을 저장한다")
    parser.add_argument("--window", metavar="제목", help="원신 대신 이 제목의 창을 찍는다")
    hwnd = find_window(parser.parse_args().window)
    grabber = WgcGrabber(hwnd)
    detector = SettleDetector()
    saved = 0
    print("성유물을 하나씩 클릭하세요. 알림음이 나면 저장된 것입니다. 끝내려면 Ctrl+C.")
    try:
        while is_open(hwnd):
            time.sleep(POLL_SECONDS)
            if not is_foreground(hwnd):
                continue
            try:
                frame = grabber.grab()
            except ValueError as error:  # 해상도나 창 크기를 바꾸는 중
                print(error)
                continue
            if frame is None or not shows_panel(frame) or not detector.update(region(frame, WATCH_BOX)):
                continue
            height, width = frame.shape[:2]
            path = RAW / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{width}x{height}.png"
            save_png(path, frame)
            saved += 1
            winsound.MessageBeep()
            print(f"{saved:3}  {path.name}")
    except KeyboardInterrupt:
        pass
    finally:
        grabber.close()
        print(f"{saved}장 저장: {RAW}")


if __name__ == "__main__":
    main()
