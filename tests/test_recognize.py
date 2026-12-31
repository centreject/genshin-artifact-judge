"""실제 화면으로 인식기 전체를 확인한다. 기준은 docs/PLAN.md 8장의 P1 완료 기준(D39)이다."""

import dataclasses
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import pytest
from test_labels import LABELS, SCREENS, to_artifact

from gaj.__main__ import main
from gaj.images import load_image, save_png
from gaj.ocr.windows import read_lines
from gaj.recognize import recognize


# 1은 실제 2560x1440 화면이고, 나머지는 그 화면을 늘이고 줄인 1920x1080, 1280x720, 3840x2160 흉내다.
@pytest.mark.parametrize("scale", [1, 0.75, 0.5, 1.5])
def test_accuracy(scale):
    def read(label):
        panel = load_image(SCREENS / "panels" / label["file"])
        return recognize(cv2.resize(panel, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA))

    with ThreadPoolExecutor(4) as pool:
        readings = list(pool.map(read, LABELS))

    held = [(label["name"], r.problems) for label, r in zip(LABELS, readings) if r.problems]
    wrong = [label for label, r in zip(LABELS, readings) if not r.problems and r.artifact != to_artifact(label)]
    assert wrong == []  # 잘못 읽었는데 검증을 통과한 것
    assert len(held) <= 0.1 * len(LABELS), held
    if scale == 1:
        assert held == []  # 실제 화면은 모두 읽어야 한다. 새 화면을 추가하다 깨지면 이유를 보고 기준을 정한다.


@pytest.mark.parametrize("path", sorted((SCREENS / "full_masked").iterdir()), ids=lambda p: p.name)
def test_full_screen_reads_the_same_as_its_panel(path):
    assert recognize(load_image(path)) == recognize(load_image(SCREENS / "panels" / path.name))


def test_readings_that_disagree_are_not_trusted():
    """같은 줄이 배율에 따라 다르게 읽히면, 둘 다 가능한 값이어도 어느 쪽인지 고르지 않는다."""
    label = next(label for label in LABELS if {"key": "cr_", "value": 3.5, "active": True} in label["subs"])
    calls = []

    def unstable(img):
        calls.append(img.shape)
        change = ("3.5%", "3.9%") if img.shape[1] > 700 else ("", "")  # 큰 쪽만 다르게 읽힌다
        return [(y, x, text.replace(*change)) for y, x, text in read_lines(img)]

    reading = recognize(load_image(SCREENS / "panels" / label["file"]), read=unstable)

    assert len(calls) == 2
    assert any("부옵션" in problem for problem in reading.problems)


def test_both_sizes_are_read_at_the_same_time():
    """한 번 읽는 데 40ms쯤 걸린다. 차례로 읽으면 판정이 그만큼 늦게 뜬다."""
    together = threading.Barrier(2, timeout=5)

    def read(img):
        together.wait()  # 혼자 불리면 5초 뒤에 오류가 난다
        return read_lines(img)

    assert recognize(load_image(SCREENS / "panels" / LABELS[0]["file"]), read=read).problems == []


def test_missing_pending_mark_is_noticed_by_its_faint_color():
    """`(활성화 대기)`를 놓치면 3줄 시작이 4줄 시작으로 바뀌어 판정이 달라진다."""
    label = next(label for label in LABELS if not label["subs"][-1]["active"])

    def forgetful(img):
        return [(y, x, text.replace("(활성화 대기)", "")) for y, x, text in read_lines(img)]

    reading = recognize(load_image(SCREENS / "panels" / label["file"]), read=forgetful)

    assert any("활성화" in problem for problem in reading.problems)


def test_screen_without_a_panel_is_a_problem():
    reading = recognize(np.zeros((1080, 1920, 3), np.uint8))

    assert reading.artifact is None
    assert reading.problems


def test_command_line_prints_one_json_line_per_image(tmp_path, capsys):
    label = LABELS[0]
    empty = tmp_path / "빈 화면.png"
    save_png(empty, np.zeros((90, 160, 3), np.uint8))

    main(["--json", str(SCREENS / "panels" / label["file"]), str(empty)])

    first, second = (json.loads(line) for line in capsys.readouterr().out.splitlines())
    assert first["file"] == label["file"]
    assert (first["artifact"], first["problems"]) == (dataclasses.asdict(to_artifact(label)), [])
    assert second["file"] == "빈 화면.png" and second["artifact"] is None and second["problems"]
