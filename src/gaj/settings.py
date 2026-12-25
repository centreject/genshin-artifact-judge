"""사용자 설정 (user/settings.yaml). 파일이 없으면 기본값을 쓴다."""

import dataclasses
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from gaj.parse import SET_NAMES

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "user" / "settings.yaml"
STRICTNESS = ("보수", "중간", "과감")


@dataclass(frozen=True)
class Settings:
    characters: list[str] | None = None  # 판정에 쓸 캐릭터. None이면 시트의 모든 캐릭터
    constellations: dict[str, int] = field(default_factory=dict)  # 적지 않은 캐릭터는 0돌
    strictness: str = "보수"
    keep_4star_sets: list[str] = field(default_factory=list)  # 4★이어도 판정할 세트의 정식 이름
    allow_fallback_sets: bool = True
    offpiece_percent_goblet: bool = False


def load(path: Path = PATH) -> Settings:
    """오타가 조용히 무시되지 않도록, 모르는 항목이나 값이 있으면 오류를 낸다."""
    values = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    known = {f.name for f in dataclasses.fields(Settings)}
    if not isinstance(values or {}, dict) or (unknown := set(values or {}) - known):
        raise ValueError(f"{path.name}: 모르는 설정 {sorted(unknown) if isinstance(values, dict) else values}")
    settings = Settings(**(values or {}))
    if settings.strictness not in STRICTNESS:
        raise ValueError(f"{path.name}: strictness는 {', '.join(STRICTNESS)} 중 하나여야 합니다")
    if wrong := [name for name in settings.keep_4star_sets if name not in SET_NAMES]:
        raise ValueError(f"{path.name}: 모르는 세트 이름 {wrong}")
    return settings
