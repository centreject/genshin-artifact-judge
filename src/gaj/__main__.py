"""이미지에서 성유물을 읽어 한 줄에 하나씩 JSON으로 출력한다.

    python -m gaj 화면.png [화면2.png ...]
"""

import argparse
import dataclasses
import json
from pathlib import Path

from gaj.images import load_image
from gaj.recognize import recognize


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="gaj", description="성유물 상세 화면을 읽어 JSON으로 출력한다")
    parser.add_argument("images", nargs="+", type=Path, metavar="이미지")
    for path in parser.parse_args(argv).images:
        reading = recognize(load_image(path))
        print(json.dumps({"file": path.name, **dataclasses.asdict(reading)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
