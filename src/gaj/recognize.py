"""화면 이미지에서 성유물 정보를 읽는다."""

from collections.abc import Callable
from dataclasses import dataclass

import cv2
import numpy as np

from gaj.ocr.windows import read_lines
from gaj.parse import Artifact, check, match_piece, parse_level, parse_main, parse_slot, parse_sub
from gaj.vision.page import ROW, compose, text_rows
from gaj.vision.panel import find_panel, read_icons

# OCR은 글자 크기에 따라 다르게 틀린다. 두 크기로 읽어 한쪽만 읽으면 그 값을 쓰고, 서로 다르면 믿지 않는다.
SCALES = (1.3, 1.0)

# 이미지에서 읽은 줄마다 (세로 중심, 왼쪽 끝, 글자)를 돌려주는 OCR 엔진
OcrEngine = Callable[[np.ndarray], list[tuple[float, float, str]]]


@dataclass(frozen=True)
class Reading:
    artifact: Artifact | None  # 읽지 못한 항목이 있으면 None
    problems: list[str]  # 비어 있을 때만 믿을 수 있다. 하나라도 있으면 보류한다.


def _read_rows(page: np.ndarray, scale: float, read: OcrEngine) -> list[str]:
    page_scaled = cv2.resize(page, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) if scale != 1 else page
    texts = [""] * (len(page) // ROW)
    for y, _, text in sorted(read(page_scaled), key=lambda line: line[1]):
        texts[min(int(y / scale) // ROW, len(texts) - 1)] += f" {text}"
    return [text.strip() for text in texts]


def _parse(texts: list[str]) -> list:
    name, slot_name, main, level, *subs, set_name = texts
    slot = parse_slot(slot_name)
    return [
        match_piece(name, set_name, slot) if slot else None,
        parse_main(main, slot) if slot else None,
        parse_level(level),
        *(parse_sub(sub) for sub in subs),
    ]


def recognize(img: np.ndarray, read: OcrEngine = read_lines) -> Reading:
    """전체 화면이나 상세 패널이 들어 있는 이미지에서 성유물 하나를 읽는다."""
    panel = find_panel(img)
    rows = text_rows(panel) if panel is not None else None
    if rows is None:
        return Reading(None, ["성유물 상세 패널을 찾지 못함"])

    icons = dict(zip(("등급", "잠금", "별표", "장착"), read_icons(panel)))
    page = compose(rows)
    passes = zip(*(_parse(_read_rows(page, scale, read)) for scale in SCALES))
    labels = ["성유물 이름", "주옵션", "레벨", *(f"부옵션 {i + 1}" for i in range(len(rows) - 5))]
    seen = {label: {value for value in values if value is not None} for label, values in zip(labels, passes)}

    unclear = [label for label, value in icons.items() if value is None]
    unclear += [label for label, values in seen.items() if len(values) != 1]
    if unclear:
        return Reading(None, [f"확실히 읽지 못함: {', '.join(unclear)}"])

    piece, main, level, *subs = (values.pop() for values in seen.values())
    # 활성화 대기 줄은 흐린 글자다. 문구를 놓치면 3줄 시작이 4줄 시작으로 바뀌므로 색으로도 확인한다.
    # 가장 진한 곳의 밝기는 활성 줄이 0, 대기 줄이 99 이상이었다.
    if any(sub.active != (row.min() < 50) for sub, row in zip(subs, rows[4:-1])):
        return Reading(None, ["활성화 대기 줄인지 분명하지 않음"])
    artifact = Artifact(*piece, icons["등급"], level, main, subs, icons["잠금"], icons["별표"], icons["장착"])
    return Reading(artifact, check(artifact))
