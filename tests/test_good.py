"""Genshin Optimizer가 읽는 GOOD 형식으로 바꾸기. 이름은 그쪽 소스(libs/gi/consts/src/artifact.ts)에서 옮겼다."""

import dataclasses

import pytest
from test_labels import LABELS, to_artifact

from gaj import good
from gaj.parse import SLOTS, SUB_KEYS

ARTIFACT = to_artifact(LABELS[1])  # 숲의 기억 꽃 +0


def exported(**changes) -> dict:
    return good.export([dataclasses.replace(ARTIFACT, **changes)])["artifacts"][0]


def test_file_says_what_it_is():
    file = good.export([ARTIFACT, ARTIFACT])

    assert (file["format"], file["version"], file["source"]) == ("GOOD", 3, "genshin-artifact-judge")
    assert len(file["artifacts"]) == 2


def test_everything_on_the_screen_is_written():
    assert exported(locked=True, starred=False) == {
        "setKey": "DeepwoodMemories",
        "slotKey": "flower",
        "rarity": 5,
        "level": 0,
        "mainStatKey": "hp",
        "location": "",  # 누가 끼고 있는지는 읽지 않는다
        "lock": True,
        "astralMark": False,
        "substats": [{"key": "atk", "value": 18}, {"key": "critDMG_", "value": 6.2}, {"key": "atk_", "value": 5.3}],
        "unactivatedSubstats": [{"key": "enerRech_", "value": 6.5}],
    }


def test_every_stat_has_the_name_genshin_optimizer_uses():
    ours = {key for slot in SLOTS.values() for key in slot["mains"]} | set(SUB_KEYS)

    assert {good.stat_key(key) for key in ours} == {
        *("hp", "hp_", "atk", "atk_", "def", "def_", "eleMas", "enerRech_", "critRate_", "critDMG_", "heal_", "physical_dmg_"),
        *("anemo_dmg_", "geo_dmg_", "electro_dmg_", "hydro_dmg_", "pyro_dmg_", "cryo_dmg_", "dendro_dmg_"),
    }


@pytest.mark.parametrize(
    "name, key",
    [
        ("바람이 시작되는 날", "ADayCarvedFromRisingWinds"),
        ("추억의 시메나와", "ShimenawasReminiscence"),
        ("황금 극단", "GoldenTroupe"),
    ],
)
def test_sets_have_the_name_genshin_optimizer_uses(name, key):
    assert exported(set=name)["setKey"] == key
