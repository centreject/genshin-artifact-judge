"""파일을 읽고 쓰는 자리."""

import runpy
import sys
from pathlib import Path

from gaj import paths, pictures, settings
from gaj.presets import store


def test_everything_is_in_the_repository_while_developing():
    root = Path(__file__).resolve().parents[1]

    assert paths.DATA == root / "data"
    assert (settings.PATH, store.FOLDER, pictures.FOLDER) == (root / "user" / "settings.yaml", root / "presets", root / "pictures")


def test_bundled_app_keeps_user_files_in_one_place_for_every_version(monkeypatch, tmp_path):
    """새 버전을 다른 폴더에 풀어도 고른 캐릭터와 설정이 이어져야 한다."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    homes = []
    for version in ("gaj 1", "gaj 2"):
        monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / version / "_internal"), raising=False)
        monkeypatch.setattr(sys, "executable", str(tmp_path / version / "gaj.exe"))
        bundled = runpy.run_path(paths.__file__)
        assert bundled["DATA"] == tmp_path / version / "_internal" / "data"
        homes.append([bundled[name] for name in ("USER", "PRESETS", "PICTURES")])

    home = tmp_path / "Local" / "genshin-artifact-judge"
    assert homes[0] == homes[1] == [home / name for name in ("user", "presets", "pictures")]
