"""정답 라벨이 게임에서 나올 수 있는 값인지 확인한다. 화면을 옮겨 적다 생긴 오타를 잡는다."""

import json
from pathlib import Path

import pytest

from gaj.parse import PIECES, Artifact, Stat, Sub, check

SCREENS = Path(__file__).parent / "fixtures" / "screens"
LABELS = [json.loads(line) for line in (SCREENS / "labels.jsonl").read_text(encoding="utf-8").splitlines()]


def to_artifact(label):
    rest = {key: value for key, value in label.items() if key not in ("file", "main", "subs")}
    return Artifact(main=Stat(**label["main"]), subs=[Sub(**sub) for sub in label["subs"]], **rest)


def test_every_panel_has_exactly_one_label():
    panels = sorted(path.name for path in (SCREENS / "panels").iterdir())

    assert sorted(label["file"] for label in LABELS) == panels


@pytest.mark.parametrize("label", LABELS, ids=lambda label: label["file"])
def test_label_is_possible_in_the_game(label):
    artifact = to_artifact(label)

    assert check(artifact) == []
    assert PIECES[artifact.name] == (artifact.name, artifact.set, artifact.slot)
