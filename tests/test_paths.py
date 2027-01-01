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


def test_bundled_app_reads_its_own_data_and_keeps_user_files_next_to_the_program(monkeypatch, tmp_path):
    """묶은 프로그램은 _internal을 새 버전으로 바꿔도 사용자의 파일이 남아야 한다."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_internal"), raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "gaj.exe"))

    bundled = runpy.run_path(paths.__file__)

    assert bundled["DATA"] == tmp_path / "_internal" / "data"
    assert [bundled[name] for name in ("USER", "PRESETS", "PICTURES")] == [tmp_path / name for name in ("user", "presets", "pictures")]
