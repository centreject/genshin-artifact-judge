"""준종결표를 받아 판정 기준으로 바꾸고, 바뀐 점을 보여 준다.

    python -m gaj.presets           바뀐 점만 확인
    python -m gaj.presets --apply   저장까지
"""

import argparse
import sys

from gaj import settings
from gaj.presets import store, update


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="gaj.presets", description="준종결표를 판정 기준으로 바꾼다")
    parser.add_argument("--apply", action="store_true", help="변환한 기준을 저장한다")
    apply = parser.parse_args(argv).apply

    current = store.load()
    try:
        found = update.check(current, settings.load(settings.PATH).constellations)
    except ValueError as error:
        sys.exit(str(error))
    if found is None:
        print(f"이미 최신입니다 (ver.{current.version})")
        return

    print(f"ver.{current.version if current else '없음'} → ver.{found.presets.version}")
    print(*found.report, sep="\n")
    if found.failed:
        sys.exit("오류가 있어 쓰던 기준을 그대로 둡니다.")
    if apply:
        store.save(found.presets)
        print("저장했습니다.")
    else:
        print("저장하려면 --apply를 붙여 다시 실행하세요.")


if __name__ == "__main__":
    main()
