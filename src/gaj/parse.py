"""OCR이 읽은 글자를 성유물 정보로 바꾸고, 게임에서 나올 수 있는 값인지 확인한다.

확실하지 않으면 추측하지 않고 None이나 문제 목록을 돌려준다.
"""

import difflib
import functools
import itertools
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import yaml

DATA = Path(__file__).resolve().parents[2] / "data"
STATS = yaml.safe_load((DATA / "stats.yaml").read_text(encoding="utf-8"))
SETS = yaml.safe_load((DATA / "sets.yaml").read_text(encoding="utf-8"))

NAMES: dict[str, str] = STATS["names"]
SLOTS: dict[str, dict] = STATS["slots"]
KEYS = {(name, key.endswith("_")): key for key, name in NAMES.items()}  # (화면 이름, % 여부) → 키
SUB_KEYS = list(STATS["sub_rolls"][5])
SUB_NAMES = {NAMES[key] for key in SUB_KEYS}


class Piece(NamedTuple):
    name: str
    set: str
    slot: str


PIECES = {name: Piece(name, s["name"], slot) for s in SETS for slot, name in s["pieces"].items()}
SET_NAMES = {s["name"] for s in SETS}
SLOT_KEYS = {slot["name"]: key for key, slot in SLOTS.items()}


def stat_name(key: str) -> str:
    """고정 수치와 % 수치를 구분해서 적은 옵션 이름."""
    return NAMES[key] + ("%" if key in ("hp_", "atk_", "def_") else "")


@dataclass(frozen=True)
class Stat:
    key: str
    value: float


@dataclass(frozen=True)
class Sub:
    key: str
    value: float
    active: bool  # False면 활성화 대기 줄

    def __str__(self) -> str:
        return f"{NAMES[self.key]}+{self.value}{'%' if self.key.endswith('_') else ''}{'' if self.active else ' (대기)'}"


@dataclass(frozen=True)
class Artifact:
    name: str
    set: str
    slot: str
    rarity: int
    level: int
    main: Stat
    subs: list[Sub]
    locked: bool
    starred: bool
    equipped: bool = False  # 누군가 끼고 있다


# ---- 글자 → 값


def _jamo(text: str) -> str:
    """한 글자 안의 자모 하나만 틀려도 비슷하다고 볼 수 있게 풀어 쓴다."""
    return unicodedata.normalize("NFD", re.sub(r"\W", "", text))


def closest(text: str, options: Iterable[str], cutoff: float = 0.75, margin: float = 0.1) -> str | None:
    """가장 비슷한 이름. 충분히 비슷하지 않거나 2등과 차이가 작으면 None."""
    jamo = {option: _jamo(option) for option in options}
    read = _jamo(text)
    for option, target in jamo.items():
        if read == target:
            return option
    scores = sorted(((difflib.SequenceMatcher(None, read, t, autojunk=False).ratio(), o) for o, t in jamo.items()), reverse=True)
    (best, option), (second, _) = (*scores, (0, ""))[:2]
    return option if best >= cutoff and best - second >= margin else None


def _number(digits: str, percent: str | None) -> tuple[float, bool] | None:
    """(수치, % 여부). %는 놓치기 쉬워 소수점으로도 구분한다. 게임은 % 수치를 항상 소수 1자리까지 보여 준다."""
    if "." in digits:
        return float(digits.replace(",", "")), True
    return None if percent else (int(digits.replace(",", "")), False)


# Windows OCR은 %를 0/0으로 읽기도 한다.
_VALUE = r"([\d,]+(?:\.\d)?)(%|0/0)?"


def _squeeze(text: str) -> str:
    """띄어쓰기를 없앤다. 숫자 사이의 띄어쓰기는 다른 것을 숫자로 읽은 흔적이라 남겨 두어 걸러지게 한다."""
    return re.sub(r"(?<!\d) | (?!\d)", "", text)


def parse_sub(text: str) -> Sub | None:
    m = re.fullmatch(rf"\W*(\D+?)\+{_VALUE}(\(활성화대기\))?", _squeeze(text))
    number = m and _number(m[2], m[3])
    key = number and KEYS.get((closest(m[1], SUB_NAMES), number[1]))
    return Sub(key, number[0], active=not m[4]) if key else None


def parse_slot(text: str) -> str | None:
    return SLOT_KEYS.get(closest(text, SLOT_KEYS, cutoff=0.6))


def parse_main(text: str, slot: str) -> Stat | None:
    """화면에서는 이름과 수치가 두 줄이지만, vision.page가 부옵션처럼 `이름+수치`로 붙여 준다."""
    m = re.fullmatch(rf"(\D+?)\+{_VALUE}", _squeeze(text))
    number = m and _number(m[2], m[3])
    mains = SLOTS[slot]["mains"]
    key = number and KEYS.get((closest(m[1], {NAMES[k] for k in mains}), number[1]))
    return Stat(key, number[0]) if key in mains else None


def parse_level(text: str) -> int | None:
    m = re.fullmatch(r"\+(\d{1,2})", _squeeze(text))
    return int(m[1]) if m else None


def match_piece(name: str, set_name: str, slot: str) -> Piece | None:
    """성유물 이름만으로 세트와 부위가 정해진다. 따로 읽은 세트 이름이나 부위와 어긋나면 믿지 않는다."""
    piece = PIECES.get(closest(name, PIECES))
    if piece is None or piece.slot != slot:
        return None
    # 짧은 세트 이름은 못 읽을 때가 있어, 다른 세트로 분명히 읽혔을 때만 거부한다.
    return piece if closest(set_name, SET_NAMES) in (piece.set, None) else None


# ---- 검증 (docs/JUDGING.md 2.3)


def _shows(exact: float, shown: float, key: str) -> bool:
    """실제 값이 화면에 이렇게 보일 수 있는지. 반올림 경계에 걸리면 위아래 표시값을 모두 허용한다."""
    return abs(round(exact * 100) - round(shown * 100)) <= (5 if key.endswith("_") else 50)


@functools.cache
def roll_counts(key: str, shown: float, rarity: int, most: int) -> frozenset[int]:
    """이 수치가 되려면 몇 번 붙어야 하는지 가능한 횟수를 모두 구한다."""
    rolls = STATS["sub_rolls"][rarity][key]
    return frozenset(
        n
        for n in range(1, most + 1)
        if any(_shows(sum(c), shown, key) for c in itertools.combinations_with_replacement(rolls, n))
    )


def check(a: Artifact) -> list[str]:
    """게임에서 나올 수 없는 점을 모두 찾는다. 하나라도 있으면 잘못 읽은 것이므로 판정하지 않는다."""
    problems = []

    levels = STATS["main_values"][a.rarity].get(a.main.key, [])
    if a.main.key not in SLOTS[a.slot]["mains"]:
        problems.append(f"{SLOTS[a.slot]['name']}에 없는 주옵션: {NAMES[a.main.key]}")
    elif a.level >= len(levels) or not _shows(levels[a.level], a.main.value, a.main.key):
        problems.append(f"주옵션 수치가 레벨과 맞지 않음: {a.main.value}, +{a.level}")

    keys = [a.main.key, *(sub.key for sub in a.subs)]
    if len(set(keys)) < len(keys):
        problems.append("옵션이 겹침")

    upgrades = a.level // 4
    active = [sub for sub in a.subs if sub.active]
    pending = [sub for sub in a.subs if not sub.active]
    if pending and (a.rarity != 5 or upgrades or len(active) != 3 or a.subs[3:] != pending):
        problems.append("활성화 대기 줄이 나올 수 없는 성유물")
    if a.rarity == 5 and not upgrades and len(a.subs) == 3:
        problems.append("4번째 줄 미확인")
    # 5★은 3~4줄, 4★은 2~3줄, 3★은 1~2줄로 시작하고, 강화마다 새 줄이 붙거나(4줄까지) 기존 줄이 오른다.
    starts = [s for s in (a.rarity - 2, a.rarity - 1) if min(4, s + upgrades) == len(active)]
    if not starts:
        problems.append(f"+{a.level}인데 부옵션이 {len(active)}줄")

    counts = [roll_counts(sub.key, sub.value, a.rarity, 1 + upgrades) for sub in a.subs]
    impossible = [f"{NAMES[sub.key]} {sub.value}" for sub, count in zip(a.subs, counts) if not count]
    if impossible:
        problems.append(f"나올 수 없는 부옵션 수치: {', '.join(impossible)}")
    elif starts:
        totals = {sum(c) for c in itertools.product(*counts[: len(active)])}
        if not totals & {s + upgrades for s in starts}:
            problems.append(f"부옵션이 붙은 횟수의 합이 +{a.level}과 맞지 않음")
    return problems
