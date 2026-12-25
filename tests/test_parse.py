"""OCR이 읽은 글자를 성유물 정보로 바꾸고 검증하는 규칙. 잘못 읽은 예는 Windows OCR이 실제로 낸 결과다."""

import dataclasses

import pytest

from gaj.parse import Artifact, Stat, Sub, check, match_piece, parse_level, parse_main, parse_slot, parse_sub


@pytest.mark.parametrize(
    "text, want",
    [
        ("• 치명타 확률+13.2%", Sub("cr_", 13.2, True)),
        ("• HP+269", Sub("hp", 269, True)),
        ("• 원소 충전 효율+6.5% (활성화 대기)", Sub("er_", 6.5, False)),
        ("• HP+4.10/0 (활성화 대기)", Sub("hp_", 4.1, False)),  # %를 0/0으로 읽음
        (". 고격력+53", Sub("atk", 53, True)),
        ("방어력+7.3", Sub("def_", 7.3, True)),  # %가 빠져도 소수점으로 구분된다
        ("• HP+1,016", Sub("hp", 1016, True)),
        ("• 원소 마스터리+기", None),  # 21을 잘못 읽음
        ("• 공격력+53%", None),  # %인데 소수점이 없으면 어느 쪽인지 알 수 없다
        ("• HP+209 1", None),  # 옆의 무늬를 숫자로 읽어 붙였다
        ("• 원소 마스터리+2.1", None),  # 원소 마스터리는 정수로만 나온다
        ("• 치명타+3.5%", None),  # 확률인지 피해인지 알 수 없다
        ("㉨2세트: 공격력+18%", None),
        ("", None),
    ],
)
def test_parse_sub(text, want):
    assert parse_sub(text) == want


@pytest.mark.parametrize(
    "text, slot, want",
    [
        ("공격력+7.0%", "sands", Stat("atk_", 7.0)),
        ("HP+4,780", "flower", Stat("hp", 4780)),
        ("불 원소 피해 보너스+46.60/0", "goblet", Stat("fire_dmg_", 46.6)),
        ("물 원소 피해 보너스+7.0%", "goblet", Stat("water_dmg_", 7.0)),
        ("원소 마스터리+187", "circlet", Stat("em", 187)),
        ("공격력+47", "sands", None),  # 시계에는 고정 수치 공격력이 나오지 않는다
        ("원소 피해 보너스+7.0%", "goblet", None),  # 어느 원소인지 알 수 없다
        ("고것+7.0%", "sands", None),
        ("HP +盃7", "flower", None),  # 717을 잘못 읽음
        ("공겨력+311", "plume", Stat("atk", 311)),  # 후보가 하나뿐인 부위
        ("고것+311", "plume", None),
    ],
)
def test_parse_main(text, slot, want):
    assert parse_main(text, slot) == want


def test_parse_slot():
    texts = ("생명의 꽃", "죽음의", "시간의 모래", "공간의 성배", "이성의 왕관", "器의", "한손검")
    assert [parse_slot(t) for t in texts] == ["flower", "plume", "sands", "goblet", "circlet", None, None]


def test_parse_level():
    assert [parse_level(t) for t in ("+0", "+20", " + 16", "20", "+2O", "")] == [0, 20, 16, None, None, None]


@pytest.mark.parametrize(
    "name, set_name, slot, want",
    [
        ("연주자의 화살7^!", "대지를 유랑하는 악단:", "plume", ("연주자의 화살깃", "대지를 유랑하는 악단", "plume")),
        ("되운의 함", "절연의 기치:", "sands", ("뇌운의 함", "절연의 기치", "sands")),
        ("교관의 7^!털장식", "", "plume", ("교관의 깃털장식", "교관", "plume")),  # 짧은 세트 이름은 못 읽기도 한다
        ("교관의 찻잔", "교과•", "goblet", ("교관의 찻잔", "교관", "goblet")),
    ],
)
def test_match_piece(name, set_name, slot, want):
    piece = match_piece(name, set_name, slot)
    assert (piece.name, piece.set, piece.slot) == want


@pytest.mark.parametrize(
    "name, set_name, slot",
    [
        ("교관의 찻잔", "대지를 유랑하는 악단:", "goblet"),  # 이름과 세트가 서로 다르다
        ("교관의 찻잔", "교관:", "plume"),  # 이름과 부위가 서로 다르다
        ("교관의", "교관:", "goblet"),  # 다섯 부위 중 무엇인지 이름으로 알 수 없다
        ("천공의 검", "", "sands"),
        ("", "", "flower"),
    ],
)
def test_unclear_piece_is_not_guessed(name, set_name, slot):
    assert match_piece(name, set_name, slot) is None


GOOD = Artifact(
    name="뇌운의 함", set="절연의 기치", slot="sands", rarity=5, level=20, main=Stat("er_", 51.8),
    subs=[Sub("atk", 53, True), Sub("hp_", 9.3, True), Sub("cd_", 7.8, True), Sub("atk_", 8.7, True)],
    locked=False, starred=False,
)  # fmt: skip
FRESH = Artifact(
    name="미궁의 유객", set="숲의 기억", slot="flower", rarity=5, level=0, main=Stat("hp", 717),
    subs=[Sub("atk", 18, True), Sub("cd_", 6.2, True), Sub("atk_", 5.3, True), Sub("er_", 6.5, False)],
    locked=False, starred=False,
)  # fmt: skip


def test_possible_artifacts_have_no_problem():
    assert check(GOOD) == []
    assert check(FRESH) == []


@pytest.mark.parametrize(
    "base, change, reason",
    [
        (GOOD, {"main": Stat("er_", 51.3)}, "주옵션"),
        (GOOD, {"level": 16}, "주옵션"),  # 레벨을 잘못 읽으면 주옵션 수치와 어긋난다
        (GOOD, {"main": Stat("cr_", 31.1)}, "주옵션"),  # 시계에 없는 주옵션
        (GOOD, {"subs": [Sub("atk", 52, True), *GOOD.subs[1:]]}, "공격력"),  # 나올 수 없는 수치
        (GOOD, {"subs": [Sub("atk", 14, True), *GOOD.subs[1:]]}, "횟수"),  # 혼자서는 가능하지만 합이 모자란다
        (GOOD, {"subs": [Sub("er_", 5.2, True), *GOOD.subs[1:]]}, "겹"),  # 주옵션과 같은 부옵션
        (GOOD, {"subs": GOOD.subs[:3]}, "줄"),
        (GOOD, {"subs": [*GOOD.subs[:3], Sub("atk_", 4.7, False)]}, "활성화 대기"),  # +20에는 대기 줄이 없다
        (FRESH, {"subs": FRESH.subs[:3]}, "4번째"),
        (FRESH, {"subs": [FRESH.subs[0], FRESH.subs[0], *FRESH.subs[2:]]}, "겹"),
        (FRESH, {"rarity": 3}, "줄"),  # 3★은 1~2줄로 시작한다
    ],
)
def test_impossible_artifacts_are_caught(base, change, reason):
    problems = check(dataclasses.replace(base, **change))
    assert any(reason in p for p in problems), problems


def test_three_star_is_also_checked():
    """3★ 이하는 등급만으로 폐기하지만, 읽지 못한 것으로 처리하면 보류가 되므로 같은 방법으로 확인한다."""
    flower = Artifact(
        name="교관의 브로치", set="교관", slot="flower", rarity=3, level=0, main=Stat("hp", 430),
        subs=[Sub("cr_", 2.1, True)], locked=False, starred=False,
    )  # fmt: skip
    assert check(flower) == []
    assert check(dataclasses.replace(flower, main=Stat("hp", 717)))


def test_rounding_boundary_accepts_both_displays():
    """치확 3.89가 다섯 번 붙으면 19.45. 게임은 19.4로 보여 준다고 알려져 있지만 19.5도 막지 않는다."""
    rest = [Sub("atk", 14, True), Sub("def", 16, True), Sub("hp", 209, True)]
    for shown in (19.4, 19.5):
        assert check(dataclasses.replace(GOOD, subs=[Sub("cr_", shown, True), *rest])) == []


def test_four_star_uses_its_own_table():
    hat = Artifact(
        name="교관의 모자", set="교관", slot="circlet", rarity=4, level=0, main=Stat("em", 25),
        subs=[Sub("def_", 5.3, True), Sub("er_", 3.6, True), Sub("cr_", 2.5, True)], locked=True, starred=False,
    )  # fmt: skip
    assert check(hat) == []
