"""시트가 바뀌었는지 확인하고, 바뀌었으면 새 판정 기준으로 바꿔 본다. 저장은 부른 쪽에서 한다."""

import hashlib
import re
from typing import NamedTuple

from gaj.presets.convert import Conversion, Profile, convert
from gaj.presets.sheet import download, read_xlsx
from gaj.presets.store import Presets


class Update(NamedTuple):
    presets: Presets
    report: list[str]  # 바뀐 점과 오류
    failed: bool  # 오류가 있어 쓰면 안 된다


def _report(conversion: Conversion, old: list[Profile]) -> list[str]:
    profiles = conversion.profiles
    before, after = ({(p.character, p.build): p for p in ps} for ps in (old, profiles))
    known = {p.character for p in old}
    sections = {
        "새 캐릭터": [name for name in dict.fromkeys(p.character for p in profiles) if known and name not in known],
        "추가": [" · ".join(k) for k in after if k not in before],
        "변경": [" · ".join(k) for k in after if k in before and after[k] != before[k]],
        "삭제": [" · ".join(k) for k in before if k not in after],
        "돌파 조건으로 제외": conversion.excluded,
        "순서 때문에 핵심으로 올림": conversion.promoted,
        "주의": conversion.warnings,
        "오류": conversion.errors,
    }
    return [
        f"캐릭터 {len({p.character for p in profiles})}명, 프로필 {len(profiles)}개",
        *(f"{title}: {line}" for title, lines in sections.items() for line in lines),
    ]


def check(current: Presets | None, constellations: dict[str, int]) -> Update | None:
    """쓰던 기준이 이미 최신이면 None."""
    csv = download("csv")
    digest = hashlib.sha256(csv).hexdigest()
    version = re.search(r"ver\.?\s*(\d+(?:\.\d+)*)", csv.decode("utf-8"))
    if version is None:
        raise ValueError("시트에서 버전을 찾지 못했습니다. 시트 형식이 바뀌었을 수 있습니다.")
    if current and (current.digest, current.constellations) == (digest, constellations):
        return None
    conversion = convert(read_xlsx(download("xlsx")), constellations)
    presets = Presets(version[1], digest, constellations, conversion.profiles)
    return Update(presets, _report(conversion, current.profiles if current else []), bool(conversion.errors))
