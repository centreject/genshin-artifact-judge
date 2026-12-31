"""성유물을 읽고 판정한다.

    python -m gaj                             게임 위에 판정을 띄우는 앱
    python -m gaj [--json] 화면.png [...]     이미지에서 읽기
"""

import argparse
import dataclasses
import json
import sys
from pathlib import Path

from gaj import settings
from gaj.images import load_image
from gaj.judge import LABELS, Judgement, judge, numbers, who
from gaj.parse import NAMES, SLOTS
from gaj.presets import store
from gaj.recognize import Reading, recognize


def describe(reading: Reading, judgement: Judgement | None) -> str:
    """판정 | 성유물 | 기준이 된 캐릭터 | 이유 | 할 일"""
    a = reading.artifact
    parts = [LABELS[judgement.verdict]] if judgement else []
    if a:
        subs = ", ".join(map(str, a.subs))
        parts.append(f"{a.name} ({a.set}, {SLOTS[a.slot]['name']}, {NAMES[a.main.key]}, +{a.level}) {subs}")
    if judgement and judgement.profile:
        parts += [who(judgement), numbers(judgement)]
    parts.append(", ".join(judgement.reasons if judgement else reading.problems))
    parts.append(judgement.action if judgement else "")
    return " | ".join(part for part in parts if part)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="gaj", description="성유물 상세 화면을 읽고 판정한다")
    parser.add_argument("images", nargs="*", type=Path, metavar="이미지", help="없으면 게임 위에 판정을 띄우는 앱을 켠다")
    parser.add_argument("--json", action="store_true", help="한 줄에 하나씩 JSON으로 출력한다")
    args = parser.parse_args(argv)
    if not args.images:
        from gaj.ui import app  # 이미지만 읽을 때는 화면 라이브러리가 필요 없다

        return app.run()

    options, presets = settings.load(settings.PATH), store.load()
    if presets is None:
        print("판정 기준이 없어 읽은 내용만 보여 줍니다. python -m gaj.presets --apply로 받으세요.", file=sys.stderr)
    elif unknown := set(options.characters or []) - {p.character for p in presets.profiles}:
        sys.exit(f"settings.yaml: 시트에 없는 캐릭터 {', '.join(sorted(unknown))}")

    for path in args.images:
        reading = recognize(load_image(path))
        judgement = judge(reading, presets.profiles, presets.version, options) if presets else None
        if args.json:
            verdict = judgement and dataclasses.asdict(judgement) | {"verdict": judgement.verdict.name}
            line = {"file": path.name, **dataclasses.asdict(reading), "judgement": verdict}
            print(json.dumps(line, ensure_ascii=False))
        else:
            print(describe(reading, judgement))


if __name__ == "__main__":
    main()
