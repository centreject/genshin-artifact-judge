"""준종결표의 칸을 캐릭터 프로필로 바꾼다 (docs/JUDGING.md 3.1, 4.2, 4.3).

사전에 없는 표기는 추측하지 않고 오류로 남긴다. 오류가 하나라도 있으면 결과를 쓰지 않는다.
"""

import itertools
import re
from dataclasses import dataclass, field
from typing import NamedTuple

import yaml

from gaj.parse import SETS, SLOTS
from gaj.paths import DATA
from gaj.presets.sheet import Cell

ALIASES: dict[str, str] = yaml.safe_load((DATA / "set_aliases.yaml").read_text(encoding="utf-8"))

OPTIONS = {
    "HP": "hp", "HP%": "hp_", "공": "atk", "공%": "atk_", "방": "def", "방%": "def_",
    "원마": "em", "원충": "er_", "원충%": "er_", "치확": "cr_", "치피": "cd_", "치유": "heal_",
    "불원피": "fire_dmg_", "물원피": "water_dmg_", "바람원피": "wind_dmg_", "바람원소피해": "wind_dmg_",
    "번원피": "electric_dmg_", "풀원피": "grass_dmg_", "얼원피": "ice_dmg_", "얼음원피": "ice_dmg_",
    "바위원피": "rock_dmg_", "물리피증": "phys_dmg_",
}  # fmt: skip
SCALE = {"공": "atk_", "HP": "hp_", "방": "def_", "원마": "em"}  # T열의 유효 스탯 → 그 스탯을 올리는 부옵션
MAIN_COLUMNS = {"sands": "L", "goblet": "M", "circlet": "N"}
VARIANTS = frozenset("가나다라")  # 같은 역할 안에서 옵션만 다른 세팅. A), B)는 역할이 다른 빌드다.

_LABEL = re.compile(r"\s*(?:([A-Z가나다라](?:\s*,\s*[A-Z가나다라])*)\)\s*)?(?:\d\)\s*)?")
_CONDITION = re.compile(r"\*\s*\(([^)]*)\)")
_OPTION_SEPARATOR = r"[\n/]"


@dataclass
class Profile:
    character: str
    build: str
    primary_sets: list[str]
    fallback_sets: list[str]
    mains: dict[str, list[str]]  # 시계·성배·왕관
    weights: dict[str, float]


@dataclass
class Conversion:
    profiles: list[Profile] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)  # 돌파 조건이 안 맞아 뺀 것
    promoted: list[str] = field(default_factory=list)  # 순서 때문에 핵심으로 올린 부옵션


class Item(NamedTuple):
    labels: frozenset[str]
    top: int
    bottom: int
    text: str
    conditions: list[str]


class Build(NamedTuple):
    role: str
    letter: str | None
    variant: str | None
    top: int
    bottom: int


def _items(cells: list[Cell], column: str, separator: str | None = None) -> list[Item]:
    """칸을 값 하나씩으로 나눈다. `A)` 같은 라벨은 같은 칸에서 다음 라벨이 나올 때까지 이어진다."""
    items = []
    for cell in cells:
        if cell.column != column:
            continue
        labels = frozenset()
        text = _CONDITION.sub(lambda m: m[0].replace("/", "·"), cell.text)  # `원마 *(증발/융해)`는 한 값이다
        for part in re.split(separator, text) if separator else [text]:
            label = _LABEL.match(part)
            if label[1]:
                labels = frozenset(re.findall(r"\w", label[1]))
            rest = part[label.end() :]
            text = " ".join(re.sub(r"\[[^\]]*\]", "", _CONDITION.sub("", rest)).split())
            if text:
                items.append(Item(labels, cell.top, cell.bottom, text, _CONDITION.findall(rest)))
    return items


def _unlocked(item: Item, constellation: int) -> bool:
    needed = [int(m[1]) for c in item.conditions if (m := re.search(r"(\d)\s*돌", c))]
    return all(n <= constellation for n in needed)


def _applies(item: Item, build: Build, lettered: bool) -> bool:
    letters, variants = item.labels - VARIANTS, item.labels & VARIANTS
    if variants and build.variant and build.variant not in variants:
        return False
    if letters and lettered:
        return build.letter in letters
    return item.top <= build.bottom and build.top <= item.bottom


def _named_set(name: str) -> str:
    if name not in ALIASES:
        raise ValueError(f"모르는 세트 이름 '{name}'")
    return ALIASES[name]


def _sets(text: str) -> tuple[list[str], list[str], str]:
    """(주력 세트, 대체 세트, 짧은 이름). 효과로만 적힌 2세트는 그 효과를 가진 모든 세트로 펼친다."""
    text = re.sub(r"\([^)]*\)", "", text).strip()
    if m := re.fullmatch(r"(.+?)\s*4세트", text):
        return [_named_set(m[1])], [], f"{m[1]}4"
    any_two = "중 택" in text  # 나열한 것 가운데 아무 두 가지
    parts = [re.sub(r"\s+2(세트)?$", "", p.strip()) for p in re.split(r"[+/]", re.sub(r"중 택.*", "", text)) if p.strip()]
    if not any_two and len(parts) != 2:
        raise ValueError(f"모르는 세트 표기 '{text}'")
    primary, fallback = [], []
    for part in parts:
        if m := re.fullmatch(r"(\S+) (\d+)(?:%|pt)", part):
            key = SCALE.get(m[1]) or OPTIONS.get(m[1])
            matches = [s["name"] for s in SETS if s.get("bonus2") == {key: int(m[2])} and s["max_rarity"] == 5]
            if not matches:
                raise ValueError(f"해당하는 세트가 없는 효과 '{part}'")
            fallback += matches
        elif any_two and "+" not in text:
            fallback.append(_named_set(part))
        else:
            primary.append(_named_set(part))
    return primary, fallback, "2+2" if any_two else "+".join(f"{p}2" for p in parts)


def _option(item: Item) -> str:
    key = OPTIONS.get(item.text.replace(" ", ""))
    if key is None:
        raise ValueError(f"모르는 옵션 '{item.text}'")
    return key


def _convert_block(cells: list[Cell], constellations: dict[str, int], out: Conversion) -> None:
    title = next(c.text for c in cells if c.column == "B")
    name = " ".join(" ".join(line for line in title.split("\n") if not line.strip().startswith("#")).split())
    constellation = constellations.get(name, 0)
    if missing := [column for column in "GHLMNO" if not any(c.column == column for c in cells)]:
        out.errors.append(f"{name}: {', '.join(missing)}열이 비어 있음")
        return

    def usable(column: str, build: Build, separator: str | None = _OPTION_SEPARATOR) -> list[Item]:
        items = [i for i in _items(cells, column, separator) if _applies(i, build, lettered)]
        for item in items:
            if not _unlocked(item, constellation):
                out.excluded.append(f"{name}: {item.text} ({', '.join(item.conditions)})")
        return [i for i in items if _unlocked(i, constellation)]

    def read(build: Build, column: str, item: Item, parse):
        """못 읽은 값은 어디에 있는지 남기고 None을 돌려준다."""
        try:
            return parse(item)
        except ValueError as error:
            out.errors.append(f"{name} {column}{item.top}: {error}")

    roles = [list(lines) for _, lines in itertools.groupby(_items(cells, "G", "\n"), key=lambda i: i.top)]
    letters = [next(iter(lines[0].labels - VARIANTS), None) for lines in roles]
    lettered = any(letters)
    builds = []
    for lines, letter in zip(roles, letters):
        role = next((i.text for i in lines if _unlocked(i, constellation)), None)
        if role is None:
            out.excluded.append(f"{name}: {lines[0].text} ({', '.join(lines[0].conditions)})")
            continue
        build = Build(role, letter, None, lines[0].top, lines[0].bottom)
        labels = {v for c in "LMNOT" for i in _items(cells, c, _OPTION_SEPARATOR) if _applies(i, build, lettered) for v in i.labels}
        builds += [build._replace(variant=v) for v in sorted(labels & VARIANTS)] or [build]

    named = []
    for build in builds:
        sets = [s for i in usable("H", build, None) if (s := read(build, "H", i, lambda i: _sets(i.text)))]
        primary = list(dict.fromkeys(s for p, _, _ in sets for s in p))
        fallback = [s for s in dict.fromkeys(s for _, f, _ in sets for s in f) if s not in primary]

        mains = {}
        for slot, column in MAIN_COLUMNS.items():
            keys = {k: None for i in usable(column, build) if (k := read(build, column, i, _option))}
            mains[slot] = list(keys)
            if wrong := [k for k in keys if k not in SLOTS[slot]["mains"]]:
                out.errors.append(f"{name} {column}열: {SLOTS[slot]['name']}에 없는 주옵션 {wrong}")

        subs = [(k, i) for i in usable("O", build) if (k := read(build, "O", i, _option))]
        scale = {SCALE[s] for i in usable("T", build, "\n") for s in re.findall(r"(공|HP|방|원마)\s*:", i.text)}
        label = f"{name} · {build.role} ({', '.join(short for _, _, short in sets)})"
        if not scale:
            candidates = [k for k, i in subs if not i.conditions] + [k for keys in mains.values() for k in keys]
            scale = set(next(([k] for k in candidates if k in SCALE.values()), []))
            out.warnings.append(f"{label}: 유효 스탯이 비어 있어 옵션에서 가져옴 {sorted(scale)}")
        named.append((label.split(" · ", 1)[1], primary, fallback, mains, _weights(subs, scale, label, out)))

    for title, primary, fallback, mains, weights in named:
        if [n[0] for n in named].count(title) > 1:  # 역할과 세트가 같으면 성배 주옵션으로 구분한다
            goblet = next((k for k, v in OPTIONS.items() if [v] == mains["goblet"][:1]), "")
            title = f"{title[:-1]}, {goblet} 성배)"
        out.profiles.append(Profile(name, title, primary, fallback, mains, weights))


def _weights(subs: list[tuple[str, Item]], scale: set[str], label: str, out: Conversion) -> dict[str, float]:
    """핵심 1, 보조 0.5. 주 스탯보다 앞에 적힌 옵션은 작성자가 더 중요하게 본 것이라 핵심으로 올린다."""
    first_scale = next((n for n, (key, i) in enumerate(subs) if key in scale and not i.conditions), 0)
    weights = {}
    for n, (key, item) in enumerate(subs):
        conditional = any("돌" not in c for c in item.conditions)
        core = not conditional and (key in scale | {"cr_", "cd_"} or n < first_scale)
        if core and key not in scale | {"cr_", "cd_"}:
            out.promoted.append(f"{label}: {item.text}")
        weights[key] = max(weights.get(key, 0), 1.0 if core else 0.5)
    return weights


def convert(cells: list[Cell], constellations: dict[str, int]) -> Conversion:
    """constellations는 캐릭터별 보유 돌파 수. 적지 않은 캐릭터는 명함(0돌)으로 본다."""
    out = Conversion()
    starts = [c.top for c in cells if c.column == "B"]
    if not starts:
        out.errors.append("시트에서 캐릭터를 찾지 못함")
    for start, end in zip(starts, [*starts[1:], float("inf")]):
        _convert_block([c for c in cells if start <= c.top < end], constellations, out)
    for lines in (out.errors, out.warnings, out.excluded, out.promoted):
        lines[:] = dict.fromkeys(lines)  # 여러 빌드에 걸친 칸은 같은 내용이 되풀이된다
    names = [(p.character, p.build) for p in out.profiles]
    out.errors += [f"빌드 이름이 겹침: {' · '.join(n)}" for n in dict.fromkeys(names) if names.count(n) > 1]
    return out
