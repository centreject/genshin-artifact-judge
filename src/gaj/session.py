"""한 번 켜 둔 동안 본 성유물의 기록 (docs/PLAN.md 3.6)."""

from collections.abc import Callable, Iterator

from gaj.judge import Judgement, Verdict
from gaj.parse import Artifact

ORDER = (Verdict.PRIORITY, Verdict.KEEP, Verdict.UPGRADE, Verdict.HOLD, Verdict.DISCARD)


def _grew_into(old: Artifact, new: Artifact) -> bool:
    """old를 강화하면 new가 될 수 있는지. 부옵션은 강화해도 순서가 그대로고 수치가 줄지 않는다."""
    return (
        (old.name, old.rarity, old.main.key) == (new.name, new.rarity, new.main.key)
        and old.level < new.level
        and len(old.subs) <= len(new.subs)
        and all(a.key == b.key and a.value <= b.value for a, b in zip(old.subs, new.subs))
    )


class Session:
    """게임 화면에는 성유물마다 붙은 번호가 없다. 보이는 옵션이 모두 같으면 같은 성유물로 본다."""

    def __init__(self):
        self._seen: dict[tuple, tuple[Artifact, Judgement]] = {}

    def __len__(self) -> int:
        return len(self._seen)

    def __iter__(self) -> Iterator[tuple[Artifact, Judgement]]:
        return iter(self._seen.values())

    def add(self, a: Artifact, judgement: Judgement) -> None:
        """다시 본 성유물은 새 상태로 바꾼다. 잠금, 별표, 장착은 바뀌어도 같은 성유물이다."""
        self._seen = {key: item for key, item in self._seen.items() if not _grew_into(item[0], a)}
        self._seen[a.name, a.rarity, a.level, a.main, *a.subs] = a, judgement

    def judge_again(self, judge: Callable[[Artifact], Judgement]) -> None:
        """설정이나 판정 기준이 바뀌었다."""
        self._seen = {key: (a, judge(a)) for key, (a, _) in self._seen.items()}

    def todo(self) -> list[tuple[Artifact, Judgement]]:
        """남겨야 하는데 아직 잠기지 않은 것, 그다음 버려도 되는데 잠겨 있는 것. 같은 판정끼리는 본 순서대로 둔다."""
        wrong = [(a, j) for a, j in self._seen.values() if (j.action in ("잠금 필요", "별표 필요") and not a.locked) or j.action == "잠금 해제 필요"]
        return sorted(wrong, key=lambda item: ORDER.index(item[1].verdict))
