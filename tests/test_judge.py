"""판정 규칙 (docs/JUDGING.md 5장, 6장). 문서의 예시와 경계 케이스를 그대로 옮겼다."""

import dataclasses

import pytest

import gaj.judge
from gaj.judge import Verdict, judge
from gaj.parse import STATS, Artifact, Stat, Sub
from gaj.presets.convert import Profile
from gaj.recognize import Reading
from gaj.settings import Rule, Settings

DISCARD, HOLD, UPGRADE, PRIORITY, KEEP = Verdict

DEALER_SET, MASTERY_SET, NOBODY_SET = "절연의 기치", "도금된 꿈", "날아오르는 유성"
DEALER = Profile(
    "딜러", "온필드 딜러", [DEALER_SET], ["검투사의 피날레"],
    {"sands": ["atk_", "er_"], "goblet": ["fire_dmg_", "atk_"], "circlet": ["cr_", "cd_"]},
    {"cr_": 1.0, "cd_": 1.0, "atk_": 1.0, "er_": 0.5},
)  # fmt: skip
MASTERY = Profile(
    "원마형", "서포터", [MASTERY_SET, "교관"], [], {"sands": ["em"], "goblet": ["em"], "circlet": ["em"]}, {"em": 1.0}
)

SUPPORT_SET = "청록색 그림자"
SUPPORT = Profile(
    "서포터", "원마 서포터", [SUPPORT_SET], [], {"sands": ["em", "atk_"], "goblet": ["em"], "circlet": ["em"]}, {"em": 1.0, "er_": 0.5}
)  # fmt: skip

# 부옵션이 한 번 붙었을 때의 평균에 가까운 표시값
ONE = {"hp": 239, "atk": 16, "def": 19, "hp_": 4.7, "atk_": 4.7, "def_": 5.8, "em": 19, "er_": 5.2, "cr_": 3.1, "cd_": 6.2}


def piece(subs, pending=None, slot="flower", main=("hp", 717), set_name=DEALER_SET, rarity=5, level=0, **marks):
    """subs는 `"cr_ cd_ atk 53"`처럼 적는다. 수치를 적지 않으면 한 번 붙은 값이다."""
    words, lines = subs.split(), []
    for i, word in enumerate(words):
        if word in ONE:
            value = float(words[i + 1]) if words[i + 1 : i + 2] and words[i + 1] not in ONE else ONE[word]
            lines.append(Sub(word, value, True))
    lines += [Sub(pending, ONE[pending], False)] if pending else []
    marks = {"locked": False, "starred": False} | marks
    return Artifact("이름", set_name, slot, rarity, level, Stat(*main), lines, **marks)


def run(artifact, *profiles, version="7.3", **settings):
    return judge(Reading(artifact, []), list(profiles) or [DEALER, MASTERY], version, Settings(**settings))


# ---- 5.1 (+0 ~ +3)


@pytest.mark.parametrize(
    "subs, pending, want",
    [
        ("cr_ cd_ atk_ def", None, PRIORITY),
        ("atk_ er_ def hp_", None, DISCARD),  # 유효 1.5점
        ("cr_ atk_ def", "cd_", UPGRADE),
        ("cr_ atk_ def", "hp_", DISCARD),  # 꽃인데 유효 옵션이 2개
        ("cr_ cd_ def", "hp_", UPGRADE),  # 치확과 치피는 둘만 붙어도 올려 본다
        ("cr_ er_ def", "hp_", DISCARD),
        ("hp_ def_ em", "def", DISCARD),
    ],
)
def test_documented_examples(subs, pending, want):
    assert run(piece(subs, pending)).verdict == want


def test_supporting_options_alone_are_not_enough():
    helper = dataclasses.replace(DEALER, weights={"cr_": 1.0, "cd_": 1.0, "er_": 0.5, "em": 0.5, "atk": 0.5, "hp": 0.5})
    goblet = {"slot": "goblet", "main": ("fire_dmg_", 7.0)}

    assert run(piece("er_ em atk hp", **goblet), helper).verdict == DISCARD
    assert run(piece("cr_ em atk def", **goblet), helper).verdict == UPGRADE  # 핵심이 하나뿐이라 우선은 아니다


@pytest.mark.parametrize(
    "subs, want",
    [
        ("cr_ cd_ def hp_", (UPGRADE, DISCARD, DISCARD)),
        ("cr_ cd_ er_ hp_", (UPGRADE, UPGRADE, DISCARD)),
        ("cr_ cd_ atk_ hp_", (PRIORITY, UPGRADE, UPGRADE)),
    ],
)
def test_strictness_changes_the_verdict(subs, want):
    assert tuple(run(piece(subs), strictness=s).verdict for s in ("보수", "중간", "과감")) == want


@pytest.mark.parametrize("slot, main", [("flower", ("hp", 717)), ("plume", ("atk", 47))])
def test_flower_and_plume_need_three_useful_options(slot, main):
    """주옵션이 부옵션 자리를 빼앗지 않아 유효 옵션이 셋 넷씩 붙기 쉽다. 시계·성배·왕관은 둘이면 된다."""
    assert run(piece("atk_ cd_ def hp_", slot=slot, main=main)).verdict == DISCARD
    assert run(piece("atk_ cd_ er_ hp_", slot=slot, main=main)).verdict == UPGRADE
    assert run(piece("cr_ cd_ def hp", slot="sands", main=("atk_", 7.0))).verdict == UPGRADE
    assert run(piece("cd_ er_ def hp", slot="circlet", main=("cr_", 4.7))).verdict == UPGRADE


@pytest.mark.parametrize("least, want", [(2, (UPGRADE, UPGRADE, PRIORITY)), (3, (DISCARD, UPGRADE, PRIORITY)), (4, (DISCARD, DISCARD, PRIORITY))])
def test_useful_options_a_flower_needs_can_be_chosen(least, want):
    flowers = piece("atk_ cd_ def hp_"), piece("atk_ cd_ er_ hp_"), piece("atk_ cd_ cr_ hp_")

    assert tuple(run(a, flower_plume_useful=least).verdict for a in flowers) == want


def test_flower_needs_every_useful_option_when_there_are_fewer_than_three():
    """유효 옵션은 캐릭터마다 다르다. 원마와 원충만 쓰는 서포터는 둘 다 붙어야 한다."""
    flower = {"set_name": SUPPORT_SET, "main": ("hp", 717)}

    assert run(piece("em def atk_ def_", **flower), SUPPORT).verdict == DISCARD
    assert run(piece("em def er_ def_", **flower), SUPPORT).verdict == UPGRADE  # 4줄이어도 2점이 안 되면 우선은 아니다


def test_flower_with_almost_no_chance_is_not_enhanced():
    """유효 옵션이 셋이어도 대부분 보조라 끝까지 올려도 남길 만해지기 어렵다."""
    healer = dataclasses.replace(DEALER, weights=DEALER.weights | {"em": 0.5})

    result = run(piece("er_ 4.5 em 16 def", "atk_"), healer)

    assert result.chance < 0.1
    assert result.verdict == DISCARD


DEFENDER = Profile(
    "방어형", "평타 강화 서포터", [SUPPORT_SET], [], {"sands": ["def_"], "goblet": ["def_"], "circlet": ["def_"]},
    {"def_": 1.0, "er_": 0.5, "cr_": 0.5},
)  # fmt: skip


@pytest.mark.parametrize(
    "subs, want",
    [
        ("def_ 16.0 def 23 atk_ 4.1 er_ 16.2", DISCARD),  # 사용자가 보존은 이상하다고 한 깃털. 유효 옵션이 둘이다
        ("def_ 35.0 def 23 atk_ 4.1 hp 239", KEEP),  # 방어력% 하나뿐이지만 다섯 번 넘게 몰렸다
        ("def_ 16.0 cr_ 3.5 atk_ 4.1 er_ 11.0", KEEP),  # 유효 옵션 셋
    ],
)
def test_finished_plume_with_few_useful_options_must_have_them_piled_up(subs, want):
    plume = piece(subs, slot="plume", main=("atk", 311), set_name=SUPPORT_SET, level=20)

    assert run(plume, DEFENDER).verdict == want


def test_piling_up_in_one_option_is_followed_to_the_end():
    """치피 하나만 유효해도 강화가 계속 치피에 붙으면 끝까지 올려 본다. 한 번만 빗나가도 그만둔다."""
    hp = STATS["main_values"][5]["hp"]

    assert run(piece("cd_ 27.2 def hp_ em", level=12, main=("hp", hp[12]))).verdict == UPGRADE
    assert run(piece("cd_ 20.2 def 37 hp_ em", level=12, main=("hp", hp[12]))).verdict == DISCARD
    assert run(piece("cd_ 38.9 def hp_ em", level=20, main=("hp", hp[20]))).verdict == KEEP


def test_common_main_with_one_useful_option_must_be_piled_up_too():
    sands = {"slot": "sands", "main": ("atk_", 46.6), "level": 20}

    assert run(piece("cd_ 38.9 def hp_ em", **sands)).verdict == KEEP
    assert run(piece("cd_ 20.2 def 60 hp_ em", **sands)).verdict == DISCARD


@pytest.mark.parametrize("level, main, want", [(0, 28, UPGRADE), (12, 121, UPGRADE), (20, 187, KEEP)])
def test_rare_main_is_enough_when_subs_hardly_matter(level, main, want):
    """청록 원마 왕관처럼 구하기 어려운 주옵션은 부옵션이 나빠도 남긴다. 흔한 주옵션은 아니다."""
    junk = {"subs": "hp def atk def_", "set_name": SUPPORT_SET, "level": level}

    assert run(piece(slot="circlet", main=("em", main), **junk), SUPPORT).verdict == want
    assert run(piece(slot="sands", main=("atk_", 7.0), **junk), SUPPORT).verdict == DISCARD


def test_best_possible_piece_passes_at_any_strictness():
    assert run(piece("cr_ cd_ atk_ er_"), strictness="과감").verdict >= UPGRADE


def test_priority_goes_to_nearly_certain_pieces():
    """4줄 시작인지보다 끝까지 올렸을 때 남을 확률이 중요하다. 3줄 시작이어도 핵심이 셋이면 먼저 올린다."""
    assert run(piece("cr_ cd_ def hp_")).verdict == UPGRADE
    assert run(piece("cr_ cd_ def", "atk_")).verdict == UPGRADE
    assert run(piece("cr_ 3.9 cd_ 7.8 def", "atk_")).verdict == PRIORITY


def test_main_stat_must_be_wanted():
    good = {"slot": "sands", "subs": "cr_ cd_ hp def"}

    assert run(piece(main=("atk_", 7.0), **good)).verdict == UPGRADE
    assert run(piece(main=("hp_", 7.0), **good)).verdict == DISCARD


def test_matching_main_is_enough_when_no_sub_can_help():
    """원마만 쓰는 프로필의 원마 성배는 유효한 부옵션이 붙을 수 없다."""
    result = run(piece("cr_ cd_ hp def", slot="goblet", main=("em", 28), set_name=MASTERY_SET), MASTERY)

    assert result.verdict == UPGRADE


def test_fallback_set_is_capped_at_upgrade():
    perfect = piece("cr_ cd_ atk_ def", set_name="검투사의 피날레")
    only_two_piece = dataclasses.replace(DEALER, primary_sets=[])

    assert run(perfect, only_two_piece).verdict == UPGRADE
    assert run(perfect, only_two_piece).route == "대체"
    assert run(perfect, only_two_piece, allow_fallback_sets=False).route == "오프피스"


def test_two_piece_sets_are_ignored_for_characters_with_a_recommended_set():
    """`공격력 18% 2세트`는 열두 세트나 되는데 캐릭터는 그중 한 벌만 쓴다. 4세트가 있으면 그것만 본다."""
    fair = piece("cr_ cd_ def hp_", set_name="검투사의 피날레")

    assert run(fair, dataclasses.replace(DEALER, primary_sets=[])).verdict == UPGRADE
    assert run(fair, DEALER).verdict == DISCARD


# ---- 6장 오프피스


def test_good_offpiece_is_kept_even_if_its_own_set_user_dislikes_it():
    result = run(piece("cr_ cd_ atk_ def", set_name=MASTERY_SET))

    assert (result.verdict, result.route, result.profile.character) == (UPGRADE, "오프피스", "딜러")


@pytest.mark.parametrize(
    "artifact, want",
    [
        (piece("cr_ cd_ er_ hp_", set_name=NOBODY_SET), DISCARD),  # 꽃은 핵심 3개
        (piece("cr_ cd_ atk_ hp", slot="sands", main=("er_", 7.8), set_name=NOBODY_SET), PRIORITY),  # 귀한 주옵션
        (piece("cr_ cd_ def", "hp", slot="sands", main=("er_", 7.8), set_name=NOBODY_SET), UPGRADE),
        (piece("cr_ def_ def hp", slot="sands", main=("er_", 7.8), set_name=NOBODY_SET), DISCARD),  # 핵심 1개
        (piece("cr_ cd_ er_ hp", slot="sands", main=("atk_", 7.0), set_name=NOBODY_SET), DISCARD),  # 흔한 주옵션
        (piece("cr_ cd_ def hp", slot="goblet", main=("fire_dmg_", 7.0), set_name=NOBODY_SET), UPGRADE),
        (piece("cr_ cd_ atk_ hp", slot="goblet", main=("ice_dmg_", 7.0), set_name=NOBODY_SET), DISCARD),  # 쓸 캐릭터가 없다
        (piece("cr_ cd_ er_ hp", slot="goblet", main=("atk_", 7.0), set_name=NOBODY_SET), DISCARD),
    ],
)
def test_offpiece(artifact, want):
    assert run(artifact).verdict == want


@pytest.mark.parametrize("slot, main", [("flower", ("hp", 717)), ("plume", ("atk", 47))])
def test_crit_and_attack_flower_is_kept_whatever_its_set_is(slot, main):
    """공·치확·치피가 붙은 꽃과 깃털은 아무도 안 쓰는 세트의 3줄 시작이어도 올려 본다."""
    result = run(piece("cr_ cd_ def", "atk_", slot=slot, main=main, set_name=NOBODY_SET))

    assert (result.verdict, result.route) == (UPGRADE, "오프피스")


OFFPIECE_CHOICES = ("안 남김", "4줄 시작", "치확+치피", "핵심 3개")  # 뒤로 갈수록 많이 남긴다


@pytest.mark.parametrize(
    "subs, pending, kept_from",
    [
        ("cr_ cd_ atk_ def", None, "4줄 시작"),
        ("cr_ em atk_ def", None, "4줄 시작"),
        ("cr_ cd_ def", "atk_", "치확+치피"),
        ("cr_ em atk_", "def", "핵심 3개"),
        ("cr_ cd_ def", "hp_", None),  # 핵심이 둘뿐이다
        ("cr_ cd_ er_", "hp_", None),
    ],
)
def test_which_flowers_of_other_sets_are_kept_can_be_chosen(subs, pending, kept_from):
    dealer = dataclasses.replace(DEALER, weights=DEALER.weights | {"em": 1.0})
    flower = piece(subs, pending, set_name=NOBODY_SET)

    kept = [c for c in OFFPIECE_CHOICES if run(flower, dealer, flower_plume_offpiece=c).verdict >= UPGRADE]

    assert kept == (list(OFFPIECE_CHOICES[OFFPIECE_CHOICES.index(kept_from) :]) if kept_from else [])


def test_strictness_does_not_narrow_the_chosen_offpieces():
    """엄격도는 보존 확률로만 영향을 준다. 고른 범위를 다시 좁히면 왜 버리는지 알기 어렵다."""
    flower = piece("cr_ cd_ atk_ def", set_name=NOBODY_SET)

    assert run(flower, strictness="중간").verdict == UPGRADE


def test_enhanced_offpieces_are_judged_by_their_result():
    """강화 전 기준을 `안 남김`으로 골라도, 이미 잘 붙은 것은 버리지 않는다."""
    great = piece("cr_ 10.1 cd_ 21.0 atk_ 9.3 hp_", level=20, main=("hp", 4780), set_name=NOBODY_SET)

    assert run(great, flower_plume_offpiece="안 남김").verdict == KEEP


def test_healing_circlet_is_not_an_offpiece():
    """치유 왕관도 쓰는 딜러가 있다고 해서 세트가 다른 치유 왕관까지 남기지 않는다."""
    dealer = dataclasses.replace(DEALER, mains=DEALER.mains | {"circlet": ["cr_", "cd_", "heal_"]})
    circlet = {"slot": "circlet", "main": ("heal_", 5.4)}

    assert run(piece("cr_ cd_ atk_ def", **circlet), dealer).verdict == PRIORITY
    assert run(piece("cr_ cd_ atk_ def", set_name=NOBODY_SET, **circlet), dealer).verdict == DISCARD


def test_offpiece_must_carry_crit():
    """물 성배에 원충과 HP%만 붙은 것은 세트까지 다르면 쓸 일이 없다."""
    dealer = dataclasses.replace(DEALER, weights=DEALER.weights | {"er_": 1.0})
    goblet = {"slot": "goblet", "main": ("fire_dmg_", 7.0)}

    assert run(piece("atk_ er_ def hp", **goblet), dealer).verdict == UPGRADE
    assert run(piece("atk_ er_ def hp", set_name=NOBODY_SET, **goblet), dealer).verdict == DISCARD


def test_percent_goblet_can_be_allowed_as_offpiece():
    goblet = piece("cr_ cd_ er_ hp", slot="goblet", main=("atk_", 7.0), set_name=NOBODY_SET)

    assert run(goblet, offpiece_percent_goblet=True).verdict == UPGRADE


# ---- 5.3 강화된 성유물


@pytest.mark.parametrize(
    "level, subs, want",
    [
        (4, "cr_ 6.2 cd_ atk_ hp_", UPGRADE),
        (4, "cr_ cd_ hp_ 9.3 def", UPGRADE),  # 한 번 빗나간 것은 더 본다
        (8, "cr_ cd_ hp_ 9.3 def 37", DISCARD),  # 두 번 연속 빗나감
        (19, "cr_ 10.1 cd_ 14.0 atk_ 9.3 hp_", UPGRADE),
        (20, "cr_ 10.1 cd_ 14.0 atk_ 9.3 hp_", KEEP),
        (20, "cr_ cd_ hp_ 18.7 def 60", DISCARD),
    ],
)
def test_enhanced_pieces(level, subs, want):
    main = ("hp", STATS["main_values"][5]["hp"][level])
    assert run(piece(subs, level=level, main=main)).verdict == want


def test_chance_of_the_last_upgrade():
    """보존 기준은 5.0 × 0.85 = 4.25. 치확 10.1(2.60)과 치피 7.0(0.90)이면 0.75가 모자란다.

    네 줄 중 두 줄에 붙고, 그중 0.8 이상인 상승 단계 셋이어야 한다: 2/4 × 3/4.
    """
    result = run(piece("cr_ 10.1 cd_ 7.0 def 60 hp_", level=16, main=("hp", 3967)))

    assert (result.verdict, result.chance) == (UPGRADE, pytest.approx(3 / 8))


def test_chance_to_give_up_can_be_chosen():
    """확률 38%인 꽃. 40%도 안 되면 그만두기로 하면 버린다."""
    flower = piece("cr_ 10.1 cd_ 7.0 def 60 hp_", level=16, main=("hp", 3967))

    assert run(flower, min_chance=30).verdict == UPGRADE
    assert run(flower, min_chance=40).verdict == DISCARD


def test_unlucky_but_good_lines_wait_for_rebuilding():
    """핵심 옵션이 셋인데 강화만 망한 귀한 주옵션은 재구축 후보다. 재구축 재료가 한정이라 흔한 것은 대상이 아니다."""
    unlucky = "cr_ 3.1 cd_ 6.2 atk_ 4.7 def 111"
    sands = piece(unlucky, slot="sands", main=("er_", 51.8), level=20)
    three_line_start = dataclasses.replace(sands, subs=[*sands.subs[:3], Sub("def", 93, True)])
    dealer = dataclasses.replace(DEALER, weights=DEALER.weights | {"er_": 1.0})

    assert run(sands).verdict == HOLD
    assert run(three_line_start).verdict == DISCARD
    assert run(piece("cr_ 3.1 cd_ 6.2 er_ 5.2 def 111", slot="sands", main=("atk_", 46.6), level=20), dealer).verdict == DISCARD


def test_common_offpiece_needs_more_when_enhanced():
    subs = "cr_ 7.4 cd_ 12.4 atk_ 4.7 def 60"
    goblet = {"slot": "goblet", "main": ("fire_dmg_", 46.6)}

    assert run(piece(subs, main=("hp", 4780), level=20)).verdict == KEEP
    assert run(piece(subs, main=("hp", 4780), level=20, set_name=NOBODY_SET)).verdict == DISCARD
    assert run(piece(subs, level=20, set_name=NOBODY_SET, **goblet)).verdict == KEEP  # 원소 성배는 세트가 달라도 쓴다


def test_how_much_better_enhanced_offpieces_must_be_can_be_chosen():
    flower = piece("cr_ 7.4 cd_ 12.4 atk_ 4.7 def 60", main=("hp", 4780), level=20, set_name=NOBODY_SET)

    assert [run(flower, offpiece_extra=n).verdict for n in (0, 1, 2)] == [KEEP, DISCARD, DISCARD]


def test_enhanced_piece_with_a_common_main_can_be_an_offpiece():
    """딜러가 끼고 있는 다른 세트의 공격력 시계. 강화 전이라면 세트가 다른 공격력 시계는 남기지 않는다."""
    result = run(piece("hp cd_ 24.1 def_ 11.7 cr_ 6.2", slot="sands", main=("atk_", 46.6), level=20, set_name=NOBODY_SET))

    assert (result.verdict, result.route) == (KEEP, "오프피스")


# ---- 5.4 4★


def test_four_star_is_discarded_unless_its_set_is_kept():
    hat = piece("er_ 3.6 cr_ 2.5", slot="circlet", main=("em", 25), set_name="교관", rarity=4)

    assert run(hat).verdict == DISCARD
    assert run(hat, keep_4star_sets=["교관"]).verdict == UPGRADE  # 원마만 쓰는 프로필이라 주옵션만 맞으면 된다


@pytest.mark.parametrize(
    "artifact, want",
    [
        (piece("em 15 hp_ 3.7", set_name="교관", rarity=4, main=("hp", 645)), UPGRADE),
        (piece("def 15 hp_ 3.7", slot="plume", set_name="교관", rarity=4, main=("atk", 42)), DISCARD),  # 유효 부옵션 없음
        (piece("def 15 hp 191", slot="sands", set_name="교관", rarity=4, main=("em", 25)), UPGRADE),  # 희귀 주옵션
        (piece("def 15 hp 191", slot="sands", set_name="교관", rarity=4, main=("atk_", 6.3)), DISCARD),  # 안 맞는 주옵션
        (piece("em 71 hp_ 3.7 def 15 atk 12", set_name="교관", rarity=4, level=16, main=("hp", 3571)), KEEP),
        (piece("em 15 hp_ 14.9 def 15 atk 12", set_name="교관", rarity=4, level=16, main=("hp", 3571)), DISCARD),
        (piece("def 74 hp 191 cr_ 2.5 atk 12", slot="sands", set_name="교관", rarity=4, level=16, main=("em", 139)), KEEP),
    ],
)
def test_four_star_exception_sets(artifact, want):
    helper = dataclasses.replace(MASTERY, weights={"em": 1.0, "cr_": 0.5})

    assert run(artifact, helper, keep_4star_sets=["교관"]).verdict == want


def test_chance_counts_a_line_that_is_still_empty():
    """4★ 2줄 시작의 +4. 다음 강화에는 남은 옵션 6종 중 하나가 새로 붙는다.

    기준은 3.75 × 0.85 × (1.5 ÷ 3.5) = 1.366. 원마가 새로 붙고(1/6) 남은 두 번 중 한 번 더 붙거나(7/16),
    치확이 새로 붙어(1/6) 두 번 모두 붙고(1/16) 세 번의 상승 단계 합이 2.8 이상(10/64)이어야 한다.
    """
    helper = dataclasses.replace(MASTERY, weights={"em": 1.0, "cr_": 0.5})
    result = run(piece("def atk hp_ 3.7", set_name="교관", rarity=4, level=4, main=("hp", 1377)), helper, keep_4star_sets=["교관"])

    assert (result.verdict, result.chance) == (DISCARD, pytest.approx(7 / 96 + 10 / 6144))


@pytest.mark.parametrize("rarity", [1, 2, 3])
def test_low_rarity_is_discarded(rarity):
    assert run(piece("em", set_name="교관", rarity=rarity), keep_4star_sets=["교관"]).verdict == DISCARD


# ---- 보류해야 하는 것


def test_unreadable_screen_is_held():
    result = judge(Reading(None, ["확실히 읽지 못함: 주옵션"]), [DEALER], "7.3", Settings())

    assert (result.verdict, result.action) == (HOLD, "직접 확인")
    assert "주옵션" in result.reasons[0]


def test_set_newer_than_the_sheet_is_held(monkeypatch):
    monkeypatch.setitem(gaj.judge.ADDED, NOBODY_SET, "7.4")
    junk = piece("hp_ def_ em def", set_name=NOBODY_SET)

    assert run(junk, version="7.3").verdict == HOLD
    assert run(junk, version="7.4").verdict == DISCARD
    assert run(junk, version="7.10").verdict == DISCARD  # 7.10은 7.4보다 새 버전이다


def test_new_set_with_a_known_two_piece_effect_is_still_held(monkeypatch):
    """2세트 효과가 같아 대체 후보로 펼쳐졌을 뿐, 시트가 그 세트를 평가한 것은 아니다."""
    monkeypatch.setitem(gaj.judge.ADDED, NOBODY_SET, "7.4")
    dealer = dataclasses.replace(DEALER, fallback_sets=[NOBODY_SET])

    assert run(piece("hp_ def_ em def", set_name=NOBODY_SET), dealer).verdict == HOLD


# ---- 사용자 설정과 결과


def test_only_chosen_characters_are_used():
    dealer_piece = piece("cr_ cd_ atk_ def")

    assert run(dealer_piece, characters=["딜러"]).verdict == PRIORITY
    assert run(dealer_piece, characters=["원마형"]).verdict == DISCARD


@pytest.mark.parametrize(
    "subs, marks, action",
    [
        ("cr_ cd_ atk_ def", {}, "잠금 필요"),
        ("cr_ cd_ atk_ def", {"locked": True}, "OK"),
        ("cr_ cd_ atk_ def", {"locked": True, "starred": True}, "OK"),  # 사용자가 이미 확정한 것은 건드리지 않는다
        ("hp_ def_ em def", {}, "OK"),
        ("hp_ def_ em def", {"locked": True}, "잠금 해제 필요"),
    ],
)
def test_action_compares_with_the_current_mark(subs, marks, action):
    assert run(piece(subs, **marks)).action == action


def test_kept_piece_needs_a_star():
    keep = {"subs": "cr_ 10.1 cd_ 14.0 atk_ 9.3 hp_", "level": 20, "main": ("hp", 4780)}

    assert run(piece(**keep, locked=True)).action == "별표 필요"
    assert run(piece(**keep, locked=True, starred=True)).action == "OK"


@pytest.mark.parametrize("set_name, rarity", [(DEALER_SET, 5), (NOBODY_SET, 5), ("유배자", 4)])
def test_piece_in_use_is_not_thrown_away(set_name, rarity):
    """판정이 나빠도 누가 끼고 있으면 더 좋은 것이 새로 나올 때까지 쓴다. 확정한 것은 아니라 별표는 권하지 않는다."""
    junk = {"subs": "def atk_ em def_", "set_name": set_name, "rarity": rarity, "main": ("hp", 717), "locked": True}

    assert (run(piece(**junk)).verdict, run(piece(**junk)).action) == (DISCARD, "잠금 해제 필요")
    result = run(piece(**junk, equipped=True))
    assert (result.verdict, result.action) == (KEEP, "OK")
    assert "교체" in result.reasons[-1]


def test_good_piece_in_use_is_judged_as_usual():
    assert run(piece("cr_ cd_ atk_ def", equipped=True)).verdict == PRIORITY


def test_reasons_name_every_useful_option():
    """핵심만 적으면 유효 옵션이 하나뿐인 것처럼 보인다."""
    kept = run(piece("cr_ def cd_ er_"))
    short = run(piece("cr_ def hp_ er_"))
    piled = run(piece("cd_ 38.9 def hp_ em", level=20, main=("hp", 4780)))

    assert "유효 3개 (치명타 확률, 치명타 피해, 원소 충전 효율)" in kept.reasons
    assert "유효 2개 (치명타 확률, 원소 충전 효율)" in short.reasons and "유효 3개 필요" in short.reasons
    assert "유효 1개 (치명타 피해)" in piled.reasons and "한 옵션에 몰림" in piled.reasons


def test_numbers_in_the_result():
    result = run(piece("cr_ 3.9 cd_ 7.8 atk_ 5.8 er_ 6.5"))

    assert (result.score, result.score_max) == (3.5, 3.5)
    assert result.cv == pytest.approx(15.6)
    assert result.rv == pytest.approx(3.5, abs=0.02)
    assert result.profile is DEALER


# ---- 폐기 이유


@pytest.mark.parametrize(
    "artifact, reasons",
    [
        (piece("cr_ atk_ def hp_", set_name=NOBODY_SET), ["이 세트를 쓰는 캐릭터 없음", "공용으로 쓰기에는 옵션 부족"]),
        (piece("cr_ def hp hp_", slot="goblet", main=("fire_dmg_", 7.0), set_name=NOBODY_SET), ["이 세트를 쓰는 캐릭터 없음", "공용으로 쓰기에는 옵션 부족"]),
        (piece("cr_ cd_ atk_ hp", slot="goblet", main=("ice_dmg_", 7.0)), ["이 주옵션을 쓰는 캐릭터 없음"]),
    ],
)
def test_reason_when_nobody_wants_it(artifact, reasons):
    assert run(artifact).reasons == reasons


def test_finished_piece_tells_what_it_needed():
    """`+20`에서 버릴 때는 얼마가 모자란지 보여 준다. 유효 옵션 수가 모자라면 그것을 말한다."""
    done = {"level": 20, "main": ("hp", 4780)}

    unlucky = run(piece("cr_ 7.4 cd_ 12.4 atk_ 4.7 def 60", set_name=NOBODY_SET, **done))
    assert unlucky.reasons == ["유효 3개 (치명타 확률, 치명타 피해, 공격력%)", "오프피스", "RV 5.1 필요"]
    assert "RV 4.25 필요" in run(piece("cr_ cd_ atk_ def 111", **done)).reasons
    few = run(piece("cd_ 20.2 def 60 hp_ em", **done))
    assert few.reasons == ["유효 1개 (치명타 피해)", "유효 3개 필요"]
    assert not any("필요" in reason for reason in run(piece("cr_ 10.1 cd_ 14.0 atk_ 9.3 hp_", **done)).reasons)


# ---- 사용자가 정한 규칙


CRIT_FLOWER = Rule(True, ["flower", "plume"], None, ["atk_", "cr_", "cd_"])
NO_DEFENSE = Rule(False, ["sands"], "def_")


def test_rule_keeps_what_the_sheet_would_throw_away():
    """활성화 대기 줄도 붙은 것으로 본다."""
    flower = piece("cr_ cd_ def", "atk_", set_name=NOBODY_SET)
    assert run(flower, MASTERY).verdict == DISCARD

    result = run(flower, MASTERY, rules=[CRIT_FLOWER])

    assert (result.verdict, result.action, result.profile) == (UPGRADE, "잠금 필요", None)
    assert result.reasons == ["내 규칙: 꽃·깃털에 공격력% + 치명타 확률 + 치명타 피해"]


def test_finished_piece_that_matches_a_rule_is_kept_for_good():
    flower = piece("cr_ cd_ def 111 atk_", level=20, main=("hp", 4780), set_name=NOBODY_SET)

    assert run(flower, rules=[CRIT_FLOWER]).verdict == KEEP
    assert run(flower, rules=[CRIT_FLOWER]).action == "별표 필요"


def test_rule_throws_away_what_the_sheet_would_keep():
    keeper = dataclasses.replace(DEALER, mains=DEALER.mains | {"sands": ["def_"]})
    sands = piece("cr_ cd_ atk_ hp", slot="sands", main=("def_", 8.7), locked=True)
    assert run(sands, keeper).verdict == PRIORITY

    result = run(sands, keeper, rules=[NO_DEFENSE])

    assert (result.verdict, result.action) == (DISCARD, "잠금 해제 필요")
    assert result.reasons == ["내 규칙: 모래에 주옵션 방어력%"]


def test_rule_to_keep_does_not_hide_a_better_verdict():
    """시트 기준으로도 남길 것이면 누구에게 좋은지 그대로 보여 준다."""
    result = run(piece("cr_ cd_ atk_ def"), rules=[CRIT_FLOWER])

    assert (result.verdict, result.profile.character) == (PRIORITY, "딜러")


@pytest.mark.parametrize(
    "rule, want",
    [
        (Rule(True, [], None, ["cr_"]), UPGRADE),  # 부위를 고르지 않으면 모든 부위
        (Rule(True, ["goblet"], None, ["cr_"]), DISCARD),
        (Rule(True, ["flower"], None, ["cr_", "er_"]), DISCARD),  # 고른 부옵션이 모두 있어야 한다
        (Rule(True, ["flower"], None, ["cr_"], enabled=False), DISCARD),
    ],
)
def test_rule_applies_only_when_every_condition_matches(rule, want):
    assert run(piece("cr_ def hp_ em", set_name=NOBODY_SET), rules=[rule]).verdict == want


def test_keeping_wins_when_rules_disagree():
    flower = piece("cr_ cd_ atk_ def", set_name=NOBODY_SET)
    throw = Rule(False, ["flower"], None, ["def"])

    assert run(flower, rules=[throw]).verdict == DISCARD
    assert run(flower, rules=[throw, CRIT_FLOWER]).verdict == run(flower, rules=[CRIT_FLOWER, throw]).verdict == UPGRADE


def test_rules_leave_uncertain_low_and_worn_pieces_alone():
    unread = judge(Reading(piece("cr_ cd_ atk_ def"), ["옵션이 겹침"]), [DEALER], "7.3", Settings(rules=[CRIT_FLOWER]))
    four_star = piece("cr_ 2.5 cd_ 5.0 atk_ 3.7", rarity=4, main=("hp", 645))
    worn = piece("cr_ cd_ atk_ def", equipped=True)

    assert unread.verdict == HOLD
    assert run(four_star, rules=[CRIT_FLOWER]).verdict == DISCARD
    assert run(worn, rules=[Rule(False, [], None, ["def"])]).verdict == KEEP


@pytest.mark.parametrize(
    "wrong",
    [
        {"slots": ["flower"]},  # 옵션을 하나도 고르지 않으면 그 부위가 모두 해당된다
        {"slots": ["꽃"], "subs": ["cr_"]},
        {"slots": ["sands"], "main": "cr_"},
        {"slots": ["flower"], "subs": ["hp"]},
        {"subs": ["heal_"]},
        {"main": "cr_", "subs": ["cr_"]},  # 주옵션과 같은 부옵션은 붙지 않는다
        {"subs": ["cr_", "cd_", "atk_", "hp_", "em"]},  # 부옵션은 네 줄까지
        {"subs": ["cr_", "cr_"]},
    ],
)
def test_rule_that_can_never_match_is_an_error(wrong):
    with pytest.raises(ValueError):
        Rule(True, **wrong)
