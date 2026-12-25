"""성유물 판정 (docs/JUDGING.md 5장, 6장)."""

import dataclasses
import itertools
from collections import Counter
from dataclasses import dataclass, field
from enum import IntEnum
from functools import lru_cache

from gaj.parse import NAMES, SETS, STATS, Artifact, roll_counts
from gaj.presets.convert import Profile
from gaj.recognize import Reading
from gaj.settings import Settings


class Verdict(IntEnum):
    """값이 클수록 좋은 판정이다."""

    DISCARD = 0
    HOLD = 1
    UPGRADE = 2
    PRIORITY = 3
    KEEP = 4


SUB_KEYS = list(STATS["sub_rolls"][5])
ADDED = {s["name"]: s["added_version"] for s in SETS if "added_version" in s}
COMMON_MAINS = {"hp", "atk", "hp_", "atk_", "def_"}  # 그 밖의 주옵션은 나올 확률이 10% 이하라 귀하다
ROUTES = ("주력", "대체", "오프피스")  # 판정과 보존 확률이 같으면 앞의 것을 고른다

TIERS = (0.7, 0.8, 0.9, 1.0)  # 4단계 상승량 ÷ 최대 상승량
AVERAGE_ROLL = 0.85
STEP = {"보수": 0, "중간": 0.5, "과감": 1.0}  # E 기준에 더한다. E는 0.5 단위로만 변해서 곱하면 효과가 없다.
FACTOR = {"보수": 0.85, "중간": 1.0, "과감": 1.15}  # RV 기준에 곱한다

KEEP_RV = {5: 5.0, 4: 3.75}  # 최고 레벨에서 보존하는 가중 RV
OFFPIECE_EXTRA = 1.0  # 주옵션이 흔한 오프피스는 이만큼 더 좋아야 한다
MIN_CHANCE = 0.1  # 보존 기준에 닿을 확률이 이보다 낮으면 더 올리지 않는다
SURE_CHANCE = 0.9  # 이보다 높으면 먼저 올린다


@dataclass(frozen=True)
class Judgement:
    verdict: Verdict
    action: str
    reasons: list[str]
    profile: Profile | None = None
    route: str = ""
    score: float = 0  # 유효 점수 E
    score_max: float = 0  # 그 부위에서 가능한 최대 E
    rv: float = 0  # 가중 RV
    chance: float = 0  # 최고 레벨까지 올렸을 때 보존 기준에 닿을 확률
    cv: float = 0
    others: list[str] = field(default_factory=list)  # 같은 판정이 나온 다른 프로필


@dataclass(frozen=True)
class _Fit:
    """성유물 하나를 프로필 하나로 평가한 결과."""

    profile: Profile
    route: str
    score: float
    score_max: float
    cores: int  # 붙은 핵심 옵션 수
    cores_max: int
    useful: int  # 붙은 유효 옵션 수 (핵심과 보조)
    useful_max: int
    rv: float
    need: float  # 보존에 필요한 가중 RV. 0이면 주옵션만 맞으면 된다.
    chance: float

    def reaches(self, base: float, settings: Settings) -> bool:
        """유효 점수가 기준(base)에 닿는가. 유효 옵션이 적은 프로필은 기준을 낮추고, 최고 조합은 언제나 통과한다."""
        return self.score >= min(self.score_max, AVERAGE_ROLL * _scale(self.score_max) * base + STEP[settings.strictness]) - 1e-9


def _scale(score_max: float) -> float:
    """유효 옵션이 적은 프로필의 기준을 낮추는 계수. 3.5는 공·치확·치피 딜러 꽃의 최대 점수다."""
    return min(1, score_max / 3.5)


def _top_level(a: Artifact) -> int:
    return len(STATS["main_values"][a.rarity][a.main.key]) - 1


@lru_cache(maxsize=None)
def _gains(weights: tuple[float, ...], pool: tuple[float, ...], left: int) -> dict[float, float]:
    """left번 더 강화했을 때 늘어나는 가중 RV와 그 확률.

    강화는 네 줄 중 하나에 고르게 붙는다. 줄이 넷이 안 되면 pool의 옵션 중 하나가 먼저 새 줄로 붙는다.
    """
    if left == 0:
        return {0: 1}
    if len(weights) < 4:
        steps = [(w, tuple(sorted((*weights, w))), pool[:i] + pool[i + 1 :]) for i, w in enumerate(pool)]
    else:
        steps = [(w, weights, ()) for w in weights]
    result = Counter()
    for weight, *after in steps:
        for tier in TIERS:
            for gain, chance in _gains(*after, left - 1).items():
                result[round(weight * tier + gain, 3)] += chance / len(steps) / len(TIERS)
    return result


def _measure(a: Artifact, profile: Profile, route: str, settings: Settings) -> _Fit:
    pool = {key: profile.weights.get(key, 0) for key in SUB_KEYS if key != a.main.key}
    weights = [pool[sub.key] for sub in a.subs]
    score_max = sum(sorted(pool.values())[-4:])
    rv = sum(w * sub.value / STATS["sub_rolls"][a.rarity][sub.key][-1] for w, sub in zip(weights, a.subs))

    common = a.main.key in COMMON_MAINS
    need = (KEEP_RV[a.rarity] + OFFPIECE_EXTRA * (common and route == "오프피스")) * _scale(score_max) * FACTOR[settings.strictness]
    if not common and route != "오프피스" and (score_max <= 1 or a.rarity == 4):
        need = 0

    left = _top_level(a) // 4 - a.level // 4 - sum(not sub.active for sub in a.subs)
    new = sorted(w for key, w in pool.items() if key not in {sub.key for sub in a.subs}) if len(weights) < 4 else ()
    gains = _gains(tuple(sorted(weights)), tuple(new), left)
    return _Fit(
        profile,
        route,
        score=sum(weights),
        score_max=score_max,
        cores=weights.count(1),
        cores_max=min(4, list(pool.values()).count(1)),
        useful=sum(w > 0 for w in weights),
        useful_max=min(4, sum(w > 0 for w in pool.values())),
        rv=rv,
        need=need,
        chance=sum(p for gain, p in gains.items() if rv + gain >= need - 1e-9),
    )


def _works_as_offpiece(a: Artifact, fit: _Fit, settings: Settings) -> bool:
    """6장: 세트를 무시해도 쓸 만한가."""
    crit = any(fit.profile.weights.get(sub.key) == 1 for sub in a.subs if sub.key in ("cr_", "cd_"))
    if fit.cores < 2 or not crit:
        return False
    if a.main.key not in COMMON_MAINS or a.level >= 4:
        return True
    if a.slot in ("flower", "plume"):
        return all(sub.active for sub in a.subs) and fit.cores >= 3 and fit.reaches(3.0, settings)
    return a.slot == "goblet" and settings.offpiece_percent_goblet


def _verdict(a: Artifact, fit: _Fit, settings: Settings) -> Verdict:
    good = Verdict.KEEP if a.level == _top_level(a) else Verdict.UPGRADE
    rare = a.main.key not in COMMON_MAINS
    if not fit.need:
        return good
    if a.rarity == 4 and a.level < 4:
        return good if fit.score else Verdict.DISCARD
    if a.rarity == 5 and not rare and fit.useful < min(2, fit.useful_max):
        return Verdict.DISCARD

    if a.level < 4:
        if not fit.reaches(2.0, settings) or fit.cores < min(1, fit.cores_max):
            return Verdict.DISCARD
        sure = fit.chance >= SURE_CHANCE and fit.score >= 2 and fit.route != "대체"
        return Verdict.PRIORITY if sure else Verdict.UPGRADE

    if fit.chance >= MIN_CHANCE:
        return good
    # 4줄로 시작해 핵심 옵션이 셋인데 강화만 망한 것은 깨달음의 가루로 다시 강화해 볼 만하다.
    rolls = {sum(c) for c in itertools.product(*(roll_counts(s.key, s.value, a.rarity, 6) for s in a.subs))}
    rebuildable = good == Verdict.KEEP and a.rarity == 5 and rare and fit.cores >= 3 and 9 in rolls
    return Verdict.HOLD if rebuildable else Verdict.DISCARD


def _action(a: Artifact, verdict: Verdict) -> str:
    """지금 게임에 표시된 상태를 판정에 맞추려면 할 일."""
    if verdict == Verdict.KEEP:
        return "OK" if a.starred else "별표 필요"
    if verdict == Verdict.DISCARD:
        return "잠금 해제 필요" if a.locked else "OK"
    return "OK" if a.locked else "잠금 필요"


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in text.split("."))


def _reasons(a: Artifact, fit: _Fit, verdict: Verdict) -> list[str]:
    cores = [NAMES[s.key] + ("%" if s.key in ("hp_", "atk_", "def_") else "") for s in a.subs if fit.profile.weights.get(s.key) == 1]
    lines = "4줄 시작" if all(s.active for s in a.subs) else "3줄 시작"
    rare = "" if a.main.key in COMMON_MAINS else "귀한 "
    growing = a.level < _top_level(a) and (a.level >= 4 or verdict != Verdict.DISCARD)
    return [
        *([f"{rare}주옵션 {NAMES[a.main.key]}"] if a.slot not in ("flower", "plume") else []),
        f"핵심 {len(cores)}개" + (f" ({', '.join(cores)})" if cores else ""),
        *([lines] if a.level < 4 and a.rarity == 5 else []),
        *(["오프피스"] if fit.route == "오프피스" else []),
        *([f"보존 확률 {fit.chance:.0%}"] if growing and fit.need else []),
        *(["재구축 후보"] if verdict == Verdict.HOLD else []),
    ]


def judge(reading: Reading, profiles: list[Profile], sheet_version: str, settings: Settings) -> Judgement:
    """profiles는 시트의 모든 프로필이다. 사용자가 고른 캐릭터로 거르는 것은 여기서 한다."""
    result = _judge(reading, profiles, sheet_version, settings)
    if result.verdict == Verdict.DISCARD and reading.artifact.equipped:
        reasons = [*result.reasons, "장착 중 (더 좋은 것이 새로 나오면 교체)"]
        return dataclasses.replace(result, verdict=Verdict.KEEP, action="OK", reasons=reasons)
    return result


def _judge(reading: Reading, profiles: list[Profile], sheet_version: str, settings: Settings) -> Judgement:
    a = reading.artifact
    if reading.problems or a is None:
        return Judgement(Verdict.HOLD, "직접 확인", reading.problems)
    if a.rarity < 4 or (a.rarity == 4 and a.set not in settings.keep_4star_sets):
        return Judgement(Verdict.DISCARD, _action(a, Verdict.DISCARD), [f"판정하지 않는 {a.rarity}★"])
    used = any(a.set in p.primary_sets + p.fallback_sets for p in profiles)
    if not used and _version(ADDED.get(a.set, "0")) > _version(sheet_version):
        return Judgement(Verdict.HOLD, _action(a, Verdict.HOLD), ["시트에 아직 없는 새 세트"])

    fits = []
    for profile in profiles:
        if settings.characters is not None and profile.character not in settings.characters:
            continue
        if a.slot not in ("flower", "plume") and a.main.key not in profile.mains[a.slot]:
            continue
        if a.set in profile.primary_sets:
            fits.append(_measure(a, profile, "주력", settings))
        elif a.set in profile.fallback_sets and settings.allow_fallback_sets:
            fits.append(_measure(a, profile, "대체", settings))
        if a.rarity == 5 and _works_as_offpiece(a, offpiece := _measure(a, profile, "오프피스", settings), settings):
            fits.append(offpiece)
    if not fits:
        return Judgement(Verdict.DISCARD, _action(a, Verdict.DISCARD), ["맞는 캐릭터 없음"])

    def rank(pair: tuple[Verdict, _Fit]):
        verdict, fit = pair
        return verdict, round(fit.chance, 3), -ROUTES.index(fit.route), fit.rv / fit.need if fit.need else 0

    judged = sorted(((_verdict(a, fit, settings), fit) for fit in fits), key=rank, reverse=True)
    verdict, best = judged[0]
    others = [f"{f.profile.character} · {f.profile.build}" for v, f in judged[1:] if v == verdict and f.route == best.route]
    crit = {sub.key: sub.value for sub in a.subs}
    return Judgement(
        verdict,
        _action(a, verdict),
        _reasons(a, best, verdict),
        best.profile,
        best.route,
        best.score,
        best.score_max,
        best.rv,
        best.chance,
        crit.get("cr_", 0) * 2 + crit.get("cd_", 0),
        list(dict.fromkeys(others)),
    )
