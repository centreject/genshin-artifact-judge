"""패널의 글자를 OCR이 읽기 좋은 흰 바탕의 검은 글자로 바꾼다."""

import cv2
import numpy as np

from gaj.vision.panel import PAPER, TOP

SUBS_TOP = TOP + 93  # 부옵션 첫 줄의 위쪽 끝
LINE = 52  # 부옵션 한 줄의 높이
ROW = 72  # OCR에 넣을 때 한 줄에 주는 높이


def _header_ink(darkest: np.ndarray) -> np.ndarray:
    """그러데이션 바탕의 밝은 글자. 주변보다 얼마나 밝은지로 뽑아 흐린 주옵션 이름도 또렷하게 만든다."""
    brighter = cv2.morphologyEx(darkest[: TOP - 4], cv2.MORPH_TOPHAT, np.ones((25, 25), np.uint8))
    return 255 - cv2.convertScaleAbs(brighter, alpha=3)


def _paper_ink(darkest: np.ndarray) -> np.ndarray:
    """글 바탕의 글자. 흐린 활성화 대기 줄도 읽히도록 바탕과의 차이를 두 배로 키운다."""
    return 255 - cv2.convertScaleAbs(cv2.subtract(np.full_like(darkest, PAPER.min()), darkest), alpha=2)


def _main_row(ink: np.ndarray) -> np.ndarray:
    """주옵션 이름과 수치를 부옵션과 같은 `이름+수치` 한 줄로 만든다.

    따로 두면 OCR이 '공격력'을 '고것'으로, 717을 한자로 읽는다. 더하기를 그려 넣으면 둘 다 제대로 읽는다.
    크기 0.58과 간격 6은 저장한 화면 85장을 세 해상도로 읽어 틀린 것이 없던 값이다.
    """
    name, value = ink[194:242, 34:330], ink[236:302, 34:240]
    columns = np.flatnonzero((name < 128).any(axis=0))
    name = name[:, : columns[-1] + 6] if len(columns) else name[:, :1]
    value = cv2.resize(value, None, fx=0.58, fy=0.58, interpolation=cv2.INTER_AREA)
    space = (len(name) - len(value)) // 2
    value = cv2.copyMakeBorder(value, space, len(name) - len(value) - space, 0, 0, cv2.BORDER_CONSTANT, value=255)
    plus = np.full((len(name), 32), 255, np.uint8)
    middle = len(name) // 2
    plus[middle - 2 : middle + 2, 10:28] = plus[middle - 9 : middle + 9, 17:21] = 0
    return np.hstack([name, plus, value])


def text_rows(panel: np.ndarray) -> list[np.ndarray] | None:
    """[이름, 부위, 주옵션, 레벨, 부옵션 여러 줄, 세트 이름] 순서의 줄 그림. 세트 이름을 못 찾으면 None."""
    blue, green, red = cv2.split(panel)
    darkest = cv2.min(cv2.min(blue, green), red)  # 흰 글자는 밝게, 색 있는 글자는 어둡게 남는다
    header, paper = _header_ink(darkest), _paper_ink(darkest)
    lines = [slice(SUBS_TOP + LINE * i, SUBS_TOP + LINE * (i + 1)) for i in range(5)]
    # 부옵션 줄 수는 성유물마다 다르다. 바로 아래의 세트 이름만 초록색이라 그 줄로 끝을 찾는다.
    is_green = cv2.subtract(green, cv2.max(blue, red)) > 40
    last = next((i for i, line in enumerate(lines) if np.count_nonzero(is_green[line]) > 200), None)
    if last is None:
        return None
    return [
        header[8:66, 28:625],
        header[82:128, 28:330],
        _main_row(header),
        paper[TOP + 26 : TOP + 76, 30:125],
        *(paper[line, 34:620] for line in lines[: last + 1]),
    ]


def compose(rows: list[np.ndarray]) -> np.ndarray:
    """줄마다 같은 높이를 주고 한 장으로 쌓는다. 읽은 글자의 높이로 몇 번째 줄인지 알 수 있다."""
    page = np.full((ROW * len(rows), 660), 255, np.uint8)
    for i, row in enumerate(rows):
        top = ROW * i + (ROW - len(row)) // 2
        page[top : top + len(row), 25 : 25 + row.shape[1]] = row
    return cv2.cvtColor(page, cv2.COLOR_GRAY2BGR)
