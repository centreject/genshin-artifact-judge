"""파일을 읽고 쓰는 자리.

개발할 때는 모두 저장소 폴더다. PyInstaller로 묶은 프로그램은 함께 묶은 파일을 _internal에서 읽고, 사용자의 파일은 실행 파일 옆에 둔다.
"""

import sys
from pathlib import Path

if getattr(sys, "frozen", False):  # PyInstaller가 켜 둔다
    _bundle, _home = Path(sys._MEIPASS), Path(sys.executable).parent
else:
    _bundle = _home = Path(__file__).resolve().parents[2]

DATA = _bundle / "data"  # 게임 기준 데이터. 읽기만 한다

# 여기부터는 이 PC에만 두는 것. 저장소에도 배포하는 zip에도 넣지 않는다
USER = _home / "user"
PRESETS = _home / "presets"
PICTURES = _home / "pictures"
