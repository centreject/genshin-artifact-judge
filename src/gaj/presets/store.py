"""변환한 프로필을 사용자 PC에 저장하고 읽는다. 시트 데이터라서 저장소에는 커밋하지 않는다."""

import dataclasses
from dataclasses import dataclass
from pathlib import Path

import yaml

from gaj.presets.convert import Profile

FOLDER = Path(__file__).resolve().parents[3] / "presets"


@dataclass(frozen=True)
class Presets:
    version: str  # 시트 버전
    digest: str  # 시트가 바뀌었는지 확인하는 해시
    constellations: dict[str, int]  # 변환할 때 쓴 돌파 설정. 바뀌면 다시 변환해야 한다.
    profiles: list[Profile]


def load() -> Presets | None:
    path = FOLDER / "profiles.yaml"
    if not path.exists():
        return None
    data = yaml.load(path.read_text(encoding="utf-8"), getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    return Presets(**data | {"profiles": [Profile(**p) for p in data["profiles"]]})


def save(presets: Presets) -> None:
    """쓰던 기준은 history/에 남겨 되돌릴 수 있게 한다."""
    path = FOLDER / "profiles.yaml"
    if old := load():
        (FOLDER / "history").mkdir(exist_ok=True)
        path.replace(FOLDER / "history" / f"{old.version}.yaml")
    FOLDER.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(dataclasses.asdict(presets), allow_unicode=True, sort_keys=False, width=1000)
    path.write_text(text, encoding="utf-8")
