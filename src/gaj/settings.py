"""사용자 설정 (user/settings.yaml). 파일이 없으면 기본값을 쓴다."""

import dataclasses
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from gaj.parse import SET_NAMES, SLOTS, SUB_KEYS, Artifact, stat_name

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "user" / "settings.yaml"
CHOICES = {  # 고를 수 있는 값. 뜻은 docs/JUDGING.md
    "strictness": ("보수", "중간", "과감"),
    "flower_plume_useful": (2, 3, 4),
    "flower_plume_offpiece": ("안 남김", "4줄 시작", "치확+치피", "핵심 3개"),
    "offpiece_extra": (0, 1, 2),
    "min_chance": (5, 10, 20, 30, 40, 50),
}


@dataclass(frozen=True)
class Rule:
    """사용자가 직접 정한 규칙. 비워 둔 조건은 보지 않는다."""

    keep: bool  # 항상 남김. 아니면 항상 폐기
    slots: list[str] = field(default_factory=list)
    main: str | None = None
    subs: list[str] = field(default_factory=list)  # 모두 붙어 있어야 한다
    enabled: bool = True

    def __post_init__(self):
        """어떤 성유물에도 맞지 않거나 너무 많이 맞는 규칙은 만들 수 없다."""
        if not self.main and not self.subs:
            raise ValueError("주옵션이나 부옵션을 하나 이상 고르세요")
        if len(self.subs) > 4:
            raise ValueError("부옵션은 네 개까지만 붙습니다")
        if unknown := (set(self.slots) - set(SLOTS)) | (set(self.subs) - set(SUB_KEYS)):
            raise ValueError(f"모르는 부위나 옵션 {', '.join(map(str, unknown))}")
        if len(set(self.subs)) < len(self.subs) or not any(map(self._possible, self.slots or SLOTS)):
            raise ValueError("그 부위에는 이런 옵션 조합이 나오지 않습니다")

    def _possible(self, slot: str) -> bool:
        """주옵션과 같은 부옵션은 붙지 않는다."""
        mains = [self.main] if self.main else SLOTS[slot]["mains"]
        return any(main in SLOTS[slot]["mains"] and main not in self.subs for main in mains)

    def matches(self, a: Artifact) -> bool:
        return (
            self.enabled
            and a.rarity == 5
            and (not self.slots or a.slot in self.slots)
            and self.main in (None, a.main.key)
            and set(self.subs) <= {sub.key for sub in a.subs}
        )

    def __str__(self) -> str:
        slots = "·".join(SLOTS[slot]["name"].split()[-1] for slot in self.slots) or "모든 부위"
        main = [f"주옵션 {stat_name(self.main)}"] if self.main else []
        subs = [" + ".join(map(stat_name, self.subs))] if self.subs else []
        return f"{slots}에 {', '.join(main + subs)}"


@dataclass(frozen=True)
class Settings:
    characters: list[str] | None = None  # 판정에 쓸 캐릭터. None이면 시트의 모든 캐릭터
    constellations: dict[str, int] = field(default_factory=dict)  # 적지 않은 캐릭터는 0돌
    strictness: str = "보수"
    flower_plume_useful: int = 3  # 꽃·깃털에 적어도 붙어야 하는 유효 옵션 수
    flower_plume_offpiece: str = "치확+치피"  # 세트가 안 맞는 꽃·깃털 중 강화 전에 남길 것
    offpiece_extra: int = 1  # 세트가 안 맞고 주옵션이 흔한 것은 보존하는 데 필요한 RV를 이만큼 높인다
    min_chance: int = 10  # 보존 기준에 닿을 확률(%)이 이보다 낮으면 더 올리지 않는다
    keep_4star_sets: list[str] = field(default_factory=list)  # 4★이어도 판정할 세트의 정식 이름
    allow_fallback_sets: bool = True
    offpiece_percent_goblet: bool = False
    rules: list[Rule] = field(default_factory=list)  # 시트의 기준보다 앞선다


def load(path: Path = PATH) -> Settings:
    """오타가 조용히 무시되지 않도록, 모르는 항목이나 값이 있으면 오류를 낸다."""
    values = (yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None) or {}
    known = {f.name for f in dataclasses.fields(Settings)}
    if not isinstance(values, dict) or (unknown := set(values) - known):
        raise ValueError(f"{path.name}: 모르는 설정 {sorted(unknown) if isinstance(values, dict) else values}")
    try:
        settings = Settings(**values | {"rules": [Rule(**rule) for rule in values.get("rules") or []]})
    except (TypeError, ValueError) as error:
        raise ValueError(f"{path.name}: rules를 읽을 수 없습니다: {error}") from error
    for key, choices in CHOICES.items():
        if getattr(settings, key) not in choices:
            raise ValueError(f"{path.name}: {key}는 {', '.join(map(str, choices))} 중 하나여야 합니다")
    if wrong := [name for name in settings.keep_4star_sets if name not in SET_NAMES]:
        raise ValueError(f"{path.name}: 모르는 세트 이름 {wrong}")
    return settings


def save(changes: dict, path: Path = PATH) -> None:
    """changes에 든 항목만 바꾸고, 직접 적은 다른 설정과 주석은 그대로 둔다."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    values = {k: [dataclasses.asdict(rule) for rule in v] if k == "rules" else v for k, v in changes.items()}
    # 목록은 `characters: [가, 나]` 한 줄이거나, 다음 줄부터 `- 가`로 이어진다.
    rest = re.sub(rf"^(?:{'|'.join(values)}):.*\n?(?:[ \t-].*\n?)*", "", text, flags=re.MULTILINE)
    new = rest.rstrip() + "\n" * bool(rest.strip()) + yaml.safe_dump(values, allow_unicode=True, sort_keys=False)
    try:
        safe = yaml.safe_load(new) == (yaml.safe_load(text) or {}) | values
    except yaml.YAMLError:
        safe = False
    if not safe:
        raise ValueError(f"{path.name}: {', '.join(values)}를 자동으로 바꿀 수 없습니다. 파일에서 직접 고쳐 주세요")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
