"""정답 라벨이 게임에서 나올 수 있는 값인지 확인한다. 화면을 옮겨 적다 생긴 오타를 잡는다."""

import itertools
import json
from decimal import Decimal
from pathlib import Path

import pytest

SCREENS = Path(__file__).parent / "fixtures" / "screens"
LABELS = [json.loads(line) for line in (SCREENS / "labels.jsonl").read_text(encoding="utf-8").splitlines()]

# 부옵션 1회 상승량 (JUDGING.md 2.3)
ROLLS = {
    5: {
        "hp": "209.13 239 268.88 298.75",
        "atk": "13.62 15.56 17.51 19.45",
        "def": "16.2 18.52 20.83 23.15",
        "hp_": "4.08 4.66 5.25 5.83",
        "atk_": "4.08 4.66 5.25 5.83",
        "def_": "5.1 5.83 6.56 7.29",
        "em": "16.32 18.65 20.98 23.31",
        "er_": "4.53 5.18 5.83 6.48",
        "cr_": "2.72 3.11 3.5 3.89",
        "cd_": "5.44 6.22 6.99 7.77",
    },
    4: {
        "hp": "167.3 191.2 215.1 239",
        "atk": "10.89 12.45 14 15.56",
        "def": "12.96 14.82 16.67 18.52",
        "hp_": "3.26 3.73 4.2 4.66",
        "atk_": "3.26 3.73 4.2 4.66",
        "def_": "4.08 4.66 5.25 5.83",
        "em": "13.06 14.92 16.79 18.65",
        "er_": "3.63 4.14 4.66 5.18",
        "cr_": "2.18 2.49 2.8 3.11",
        "cd_": "4.35 4.97 5.6 6.22",
    },
}

# 주옵션의 +0 수치와 만강 수치. 그 사이는 레벨에 비례한다.
MAX_LEVEL = {5: 20, 4: 16}
MAINS = {
    5: {"hp": (717, 4780), "atk": (47, 311), "em": (28, 186.5), "def_": (8.7, 58.3), "phys_dmg_": (8.7, 58.3),
        "er_": (7.8, 51.8), "cr_": (4.7, 31.1), "cd_": (9.3, 62.2), "heal_": (5.4, 35.9)},
    4: {"hp": (645, 3571), "atk": (42, 232), "em": (25.2, 139.3), "def_": (7.9, 43.5), "phys_dmg_": (7.9, 43.5),
        "er_": (7.0, 38.7), "cr_": (4.2, 23.2), "cd_": (8.4, 46.4), "heal_": (4.8, 26.8)},
}  # fmt: skip
OTHER_MAIN = {5: (7.0, 46.6), 4: (6.3, 34.8)}  # hp_, atk_, 원소 피해
ELEMENTS = {f"{e}_dmg_" for e in ("fire", "water", "wind", "electric", "grass", "ice", "rock")}
SLOT_MAINS = {
    "flower": {"hp"},
    "plume": {"atk"},
    "sands": {"hp_", "atk_", "def_", "em", "er_"},
    "goblet": {"hp_", "atk_", "def_", "em", "phys_dmg_"} | ELEMENTS,
    "circlet": {"hp_", "atk_", "def_", "em", "cr_", "cd_", "heal_"},
}


def unit(key):
    return Decimal("0.1") if key.endswith("_") else Decimal(1)


def roll_counts(sub, rarity, most):
    """이 수치가 되려면 몇 번 붙어야 하는지. 반올림 경계에 걸린 합은 위아래 표시값을 모두 허용한다."""
    key, value = sub["key"], Decimal(str(sub["value"]))
    rolls = [Decimal(x) for x in ROLLS[rarity][key].split()]
    return {
        n
        for n in range(1, most + 1)
        if any(abs(sum(c) - value) <= unit(key) / 2 for c in itertools.combinations_with_replacement(rolls, n))
    }


def test_every_panel_has_exactly_one_label():
    panels = sorted(path.name for path in (SCREENS / "panels").iterdir())

    assert sorted(label["file"] for label in LABELS) == panels


@pytest.mark.parametrize("label", LABELS, ids=lambda label: label["file"])
def test_label_is_possible_in_the_game(label):
    rarity, level, main, subs = label["rarity"], label["level"], label["main"], label["subs"]
    upgrades = level // 4

    assert main["key"] in SLOT_MAINS[label["slot"]]
    low, high = MAINS[rarity].get(main["key"], OTHER_MAIN[rarity])
    assert abs(low + (high - low) * level / MAX_LEVEL[rarity] - main["value"]) < unit(main["key"])

    keys = [sub["key"] for sub in subs]
    assert len(set(keys)) == len(keys) and main["key"] not in keys

    pending = [sub for sub in subs if not sub["active"]]
    assert not pending or (rarity == 5 and upgrades == 0 and len(subs) == 4 and pending == subs[3:])

    counts = [roll_counts(sub, rarity, 1 + upgrades) for sub in subs]
    assert all(counts), [sub for sub, count in zip(subs, counts) if not count]
    # 붙은 횟수의 합은 시작 줄 수 + 강화 횟수다. 5★은 3~4줄, 4★은 2~3줄로 시작한다.
    totals = {len(subs)} if upgrades == 0 else {rarity - 2 + upgrades, rarity - 1 + upgrades}
    assert totals & {sum(combo) for combo in itertools.product(*counts)}
