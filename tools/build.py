"""Python이 없는 PC에서도 켤 수 있는 배포용 zip을 만든다.

    python tools/build.py       dist/genshin-artifact-judge.zip

시트 데이터, 그림, 사용자 설정은 넣지 않는다. 받은 사람의 앱이 직접 받거나 만든다.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
APP = BUILD / "gaj"  # 만들 때마다 지운다. 켜 볼 때는 zip을 다른 곳에 풀어서 켠다
SCREENS = ROOT / "tests" / "fixtures" / "screens"


def bundle() -> None:
    # PyInstaller는 DLL을 PATH에서도 찾는다. 그대로 두면 Git 같은 다른 프로그램의 DLL이 섞여 들어온다.
    os.environ["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
    libraries = [re.match(r"[\w.-]+", line)[0] for line in metadata.requires("genshin-artifact-judge") if "extra ==" not in line]
    PyInstaller.__main__.run(
        [
            str(ROOT / "src" / "gaj" / "__main__.py"),
            "--name=gaj",
            "--windowed",
            "--noconfirm",
            "--clean",
            f"--distpath={BUILD}",
            f"--workpath={BUILD / 'work'}",
            f"--specpath={BUILD / 'work'}",
            f"--paths={ROOT / 'src'}",
            f"--add-data={ROOT / 'data'}:data",
            "--copy-metadata=pyinstaller",
            *(f"--recursive-copy-metadata={name}" for name in libraries),  # 라이선스가 들어 있다
        ]
    )
    for unused in ("cv2/opencv_videoio_ffmpeg*.dll", "PySide6/opengl32sw.dll"):  # 동영상과 3D 그래픽. 합쳐서 60MB쯤 된다
        for path in (APP / "_internal").glob(unused):
            path.unlink()
    shutil.copytree(ROOT / "licenses", APP / "licenses")
    shutil.copy(ROOT / "LICENSE", APP / "licenses" / "LICENSE.txt")
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", APP / "licenses" / "Python.txt")


def check() -> None:
    """묶은 프로그램이 이미지를 읽는지, 넣지 않을 것이 들어가지 않았는지 확인한다."""
    label = json.loads((SCREENS / "labels.jsonl").read_text(encoding="utf-8").splitlines()[0])
    command = [APP / "gaj.exe", "--json", SCREENS / "panels" / label["file"]]
    # 묶은 프로그램은 PYTHONUTF8과 상관없이 언제나 Windows 기본 인코딩으로 쓴다
    read = subprocess.run(command, capture_output=True, encoding="mbcs", timeout=60)
    if read.returncode or json.loads(read.stdout)["artifact"]["name"] != label["name"]:
        sys.exit(f"묶은 프로그램이 이미지를 읽지 못했습니다: {read}")
    if extra := {path.name for path in APP.iterdir()} - {"gaj.exe", "_internal", "licenses"}:
        sys.exit(f"zip에 넣으면 안 되는 것이 있습니다: {extra}")


if __name__ == "__main__":
    bundle()
    check()
    made = Path(shutil.make_archive(ROOT / "dist" / "genshin-artifact-judge", "zip", BUILD, "gaj"))
    print(f"{made} ({made.stat().st_size / 1e6:.0f}MB)")
