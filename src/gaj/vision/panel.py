"""화면에서 성유물 상세 패널을 찾아 표준 크기로 맞추고, 아이콘으로 표시되는 정보를 읽는다.

패널 아래쪽은 언제나 같은 색 바탕이라 그 색이 가장 크게 이어진 곳을 찾으면 된다. 해상도나 위치를 미리
알 필요가 없다. 찾은 패널은 2560x1440 화면에서의 크기로 맞추므로, 아래 좌표는 모두 그 크기 기준이다.
"""

import cv2
import numpy as np

PAPER = np.array((216, 229, 236))  # 글 바탕색(BGR)
WIDTH = 654  # 글 바탕의 너비
TOP = 379  # 패널 맨 위에서 글 바탕까지의 높이 (성유물 이름, 부위, 주옵션, 별)
HEIGHT = TOP + 360  # 글 바탕에서는 레벨, 부옵션 4줄, 세트 이름까지만 쓴다
STRIP = 60  # 글 바탕 바로 아래. 누가 끼고 있으면 `OOO 장착 중`이라는 노란 띠가 붙는다

HEADER_COLORS = {5: (50, 105, 188), 4: (224, 86, 162)}  # 등급별 이름 칸 색(BGR)
STRIP_COLOR = (187, 231, 255)


def find_panel(img: np.ndarray) -> np.ndarray | None:
    """표준 크기로 맞춘 패널 윗부분과 그 밑에 이어 붙인 장착 표시 자리. 패널이 없으면 None."""
    mask = cv2.inRange(img, PAPER - 6, PAPER + 6)
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
    if len(stats) < 2:
        return None
    x, y, w, h, area = (int(v) for v in stats[1 + stats[1:, cv2.CC_STAT_AREA].argmax()])
    scale = w / WIDTH
    top, bottom = round(y - TOP * scale), round(y + (HEIGHT - TOP) * scale)
    # 글 바탕은 정사각형에 가깝고 거의 꽉 차 있다. 같은 색의 버튼은 납작하다.
    if h < 0.9 * w or area < 0.5 * w * h or top < -2 or bottom > img.shape[0]:
        return None
    interpolation = cv2.INTER_AREA if scale > 1 else cv2.INTER_CUBIC
    panel = cv2.resize(img[max(top, 0) : bottom, x : x + w], (WIDTH, HEIGHT), interpolation=interpolation)
    below = img[y + h : y + h + round(STRIP * scale), x : x + w]
    strip = cv2.resize(below, (WIDTH, STRIP), interpolation=interpolation) if len(below) else np.zeros_like(panel[:STRIP])
    return np.vstack([panel, strip])


def _is_on(icon: np.ndarray) -> bool | None:
    """잠금과 별표는 켜지면 바탕이 어두워진다. 실제 화면에서 켜짐은 134~143, 꺼짐은 213~217이었다."""
    brightness = icon.mean()
    return True if 120 < brightness < 155 else False if 205 < brightness < 225 else None


def read_icons(panel: np.ndarray) -> tuple[int | None, bool | None, bool | None, bool]:
    """(등급, 잠금, 별표, 장착). 분명하지 않은 것은 None."""
    row = cv2.cvtColor(panel[318:360, 30:270], cv2.COLOR_BGR2HSV)
    _, _, stats, _ = cv2.connectedComponentsWithStats(cv2.inRange(row, (20, 170, 235), (30, 255, 255)), connectivity=4)
    stars = int((stats[1:, cv2.CC_STAT_AREA] > 200).sum())
    header = np.median(panel[8:70, 200:640].reshape(-1, 3), axis=0)
    # 별 개수와 이름 칸 색이 같은 등급을 가리켜야 한다. 3★ 이하의 색은 아직 확인하지 못해,
    # 4★·5★ 색이 아닐 때만 별 개수를 믿는다.
    by_color = next((r for r, color in HEADER_COLORS.items() if np.abs(header - color).max() < 30), None)
    rarity = stars if stars == by_color or (by_color is None and 1 <= stars <= 3) else None
    strip = np.median(panel[HEIGHT + 10 :, WIDTH - 60 : WIDTH - 20].reshape(-1, 3), axis=0)  # 글자가 없는 오른쪽 끝
    equipped = bool(np.abs(strip - STRIP_COLOR).max() < 12)
    return rarity, _is_on(panel[400:460, 487:549]), _is_on(panel[398:460, 561:627]), equipped
