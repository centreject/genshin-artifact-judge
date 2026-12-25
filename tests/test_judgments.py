"""사용자가 직접 판단한 성유물과 엔진의 판정을 비교한다 (docs/JUDGING.md 9장).

시트 데이터는 저장소에 넣지 않으므로, 시트의 실제 프로필 대신 같은 성격의 역할을 직접 적어 비교한다.
`engine`이 있는 줄은 일부러 답과 다르게 판정하는 것이다.
"""

import json
from pathlib import Path

import pytest
from test_labels import LABELS, to_artifact

from gaj.__main__ import LABELS as VERDICTS
from gaj.judge import judge
from gaj.presets.convert import Profile
from gaj.recognize import Reading
from gaj.settings import Settings

FOLDER = Path(__file__).parent / "fixtures" / "judgments"
SAMPLES = [json.loads(line) for path in sorted(FOLDER.iterdir()) for line in path.read_text(encoding="utf-8").splitlines()]
ARTIFACTS = {label["file"]: to_artifact(label) for label in LABELS}

MASTERY = {"sands": ["em"], "goblet": ["em"], "circlet": ["em"]}
CRIT = {"cr_": 1.0, "cd_": 1.0}
ROLES = {
    # 역할: (주력 세트, 대체 세트, 주옵션, 가중치)
    "공격력 딜러": (
        ["검투사의 피날레", "조화로운 공상의 단편", "대지를 유랑하는 악단"],
        ["추억의 시메나와"],
        {"sands": ["atk_"], "goblet": ["atk_", "ice_dmg_"], "circlet": ["cr_", "cd_"]},
        CRIT | {"atk_": 1.0, "em": 0.5, "er_": 0.5},
    ),
    "체력 딜러": (
        ["불타오르는 화염의 마녀"],
        [],
        {"sands": ["hp_", "em"], "goblet": ["fire_dmg_", "water_dmg_"], "circlet": ["cr_", "cd_"]},
        CRIT | {"hp_": 1.0, "em": 1.0},
    ),
    "원충 딜러": (
        ["절연의 기치"],
        [],
        {"sands": ["er_"], "goblet": ["water_dmg_"], "circlet": ["cr_", "cd_"]},
        CRIT | {"er_": 1.0, "atk_": 1.0},
    ),
    "원충 서포터": (["절연의 기치"], [], {"sands": ["er_"], "goblet": ["hp_"], "circlet": ["cr_"]}, {"er_": 1.0, "cr_": 0.5}),
    "원마 서포터": (["청록색 그림자", "도금된 꿈"], [], MASTERY, {"em": 1.0, "er_": 0.5}),
    "반암 서포터": (["유구한 반암"], [], MASTERY, {"em": 1.0, "er_": 0.5}),
    "낙공 서포터": (
        [],
        ["추억의 시메나와"],
        {"sands": ["atk_"], "goblet": ["atk_"], "circlet": ["atk_"]},
        {"atk_": 1.0, "atk": 0.5, "er_": 0.5},
    ),
    "숲기 서포터": (
        ["숲의 기억"],
        [],
        {"sands": ["atk_"], "goblet": ["grass_dmg_"], "circlet": ["cr_", "cd_"]},
        CRIT | {"atk_": 1.0, "er_": 1.0, "em": 0.5},
    ),
}


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: f"{sample['role']}-{ARTIFACTS[sample['file']].name}")
def test_engine_agrees_with_the_user(sample):
    profile = Profile(sample["role"], "", *ROLES[sample["role"]])

    result = judge(Reading(ARTIFACTS[sample["file"]], []), [profile], "7.3", Settings())

    assert VERDICTS[result.verdict] == sample.get("engine", sample["answer"]), result.reasons
