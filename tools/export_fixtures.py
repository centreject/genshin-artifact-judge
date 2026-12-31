r"""raw/screens/의 원본에서 커밋할 테스트 이미지를 만든다 (P0).

    .venv\Scripts\python tools\export_fixtures.py [--full 파일이름 ...]

모든 원본에서 상세 패널을 잘라 panels/에 넣는다. --full로 고른 것은 UID를 가린 전체 화면도 full_masked/에 넣는다.
쓰지 않을 원본은 실행하기 전에 raw/screens/ 밖으로 옮긴다. 패널마다 labels.jsonl에 정답 라벨이 한 줄씩 있어야 한다.
"""

import argparse
from pathlib import Path

import numpy as np

from gaj.images import load_image, region, save_png
from gaj.vision.panel import SALVAGE, find_place

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw" / "screens"
FIXTURES = ROOT / "tests" / "fixtures" / "screens"

# 16:9 화면에서의 자리(비율). 원신 7.2의 2560x1440 화면에서 쟀다.
# 패널은 가방 화면에서 (1744, 160)~(2400, 1280), 분해 화면에서 (1795, 160)~(2499, 1153)이고,
# UID 글자는 (2240, 1408)~(2478, 1429)이다. 모두 여유를 두었다.
# 데이터 수집에만 쓴다. P1의 인식기는 패널 위치를 직접 찾는다.
PANEL_BOX = (0.675, 0.10, 0.945, 0.90)
SALVAGE_BOX = (0.695, 0.10, 0.983, 0.80)
UID_BOX = (0.82, 0.955, 1.0, 1.0)


def uid_is_hidden(img: np.ndarray) -> bool:
    return not region(img, UID_BOX).any()


def export(raw: Path, out: Path, full: bool) -> None:
    img = load_image(raw)
    height, width = img.shape[:2]
    if abs(width / height - 16 / 9) > 0.01:
        raise ValueError(f"16:9 화면이 아닙니다: {raw.name} ({width}x{height})")
    box = SALVAGE_BOX if find_place(img) == SALVAGE else PANEL_BOX
    save_png(out / "panels" / raw.name, region(img, box), compression=9)
    if full:
        region(img, UID_BOX)[:] = 0
        save_png(out / "full_masked" / raw.name, img, compression=9)


def main() -> None:
    parser = argparse.ArgumentParser(description="원본 화면에서 패널 크롭과 UID를 가린 전체 화면을 만든다")
    parser.add_argument("--full", nargs="+", default=[], metavar="파일이름", help="전체 화면도 남길 원본")
    chosen = set(parser.parse_args().full)
    raws = sorted(RAW.glob("*.png"))
    if missing := chosen - {raw.name for raw in raws}:
        parser.error(f"raw/screens/에 없는 파일: {', '.join(sorted(missing))}")
    for raw in raws:
        export(raw, FIXTURES, full=raw.name in chosen)
    print(f"패널 {len(raws)}장, 전체 화면 {len(chosen)}장 저장: {FIXTURES}")


if __name__ == "__main__":
    main()
