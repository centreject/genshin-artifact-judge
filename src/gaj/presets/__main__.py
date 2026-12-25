"""준종결표를 받아 판정 기준으로 바꾸고, 바뀐 점을 보여 준다.

    python -m gaj.presets           바뀐 점만 확인
    python -m gaj.presets --apply   저장까지
"""

import argparse
import hashlib
import re
import sys

from gaj import settings
from gaj.presets import store
from gaj.presets.convert import Conversion, Profile, convert
from gaj.presets.sheet import download, read_xlsx


def _report(conversion: Conversion, old: list[Profile]) -> None:
    profiles = conversion.profiles
    print(f"캐릭터 {len({p.character for p in profiles})}명, 프로필 {len(profiles)}개")
    before, after = ({(p.character, p.build): p for p in ps} for ps in (old, profiles))
    sections = {
        "추가": [" · ".join(k) for k in after if k not in before],
        "변경": [" · ".join(k) for k in after if k in before and after[k] != before[k]],
        "삭제": [" · ".join(k) for k in before if k not in after],
        "돌파 조건으로 제외": conversion.excluded,
        "순서 때문에 핵심으로 올림": conversion.promoted,
        "주의": conversion.warnings,
        "오류": conversion.errors,
    }
    for title, lines in sections.items():
        for line in lines:
            print(f"{title}: {line}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="gaj.presets", description="준종결표를 판정 기준으로 바꾼다")
    parser.add_argument("--apply", action="store_true", help="변환한 기준을 저장한다")
    apply = parser.parse_args(argv).apply

    constellations = settings.load(settings.PATH).constellations
    current = store.load()
    csv = download("csv")
    digest = hashlib.sha256(csv).hexdigest()
    version = re.search(r"ver\.?\s*(\d+(?:\.\d+)*)", csv.decode("utf-8"))
    if version is None:
        sys.exit("시트에서 버전을 찾지 못했습니다. 시트 형식이 바뀌었을 수 있습니다.")
    if current and (current.digest, current.constellations) == (digest, constellations):
        print(f"이미 최신입니다 (ver.{current.version})")
        return

    print(f"ver.{current.version if current else '없음'} → ver.{version[1]}")
    conversion = convert(read_xlsx(download("xlsx")), constellations)
    _report(conversion, current.profiles if current else [])
    if conversion.errors:
        sys.exit("오류가 있어 쓰던 기준을 그대로 둡니다.")
    if apply:
        store.save(store.Presets(version[1], digest, constellations, conversion.profiles))
        print("저장했습니다.")
    else:
        print("저장하려면 --apply를 붙여 다시 실행하세요.")


if __name__ == "__main__":
    main()
