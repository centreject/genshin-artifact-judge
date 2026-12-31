"""시트를 받아 저장하고, 저장한 기준으로 이미지를 판정하는 흐름."""

import json

import pytest
from test_labels import LABELS, SCREENS

import gaj.__main__
from gaj import settings
from gaj.presets import __main__ as command
from gaj.presets import store, update
from gaj.presets.convert import Profile

PROFILE = Profile("가상", "딜러 (절연4)", ["절연의 기치"], [], {"sands": ["er_"], "goblet": ["atk_"], "circlet": ["cr_"]}, {"cr_": 1.0})


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    """사용자 PC의 실제 설정과 기준을 건드리지 않는다."""
    monkeypatch.setattr(store, "FOLDER", tmp_path / "presets")
    monkeypatch.setattr(settings, "PATH", tmp_path / "settings.yaml")
    return tmp_path


def fake_sheet(monkeypatch, version, cells):
    """네트워크 대신 정해 둔 시트를 돌려준다."""
    downloads = []

    def download(file_format):
        downloads.append(file_format)
        return f",,[원신 올인원 준종결표] ver.{version}\n{cells}".encode() if file_format == "csv" else b"xlsx"

    monkeypatch.setattr(update, "download", download)
    monkeypatch.setattr(update, "read_xlsx", lambda data: cells)
    return downloads


def sheet(sets="절연 4세트"):
    from test_presets import block

    return block(H=sets)


def test_presets_survive_saving():
    store.save(store.Presets("7.3", "abc", {"가상": 2}, [PROFILE]))

    assert store.load() == store.Presets("7.3", "abc", {"가상": 2}, [PROFILE])


def test_nothing_is_saved_without_apply(monkeypatch, capsys):
    fake_sheet(monkeypatch, "7.3", sheet())

    command.main([])

    assert store.load() is None
    assert "추가: 가상 캐릭터 · 온필드 딜러 (절연4)" in capsys.readouterr().out


def test_apply_saves_and_the_same_sheet_is_not_downloaded_again(monkeypatch, capsys):
    downloads = fake_sheet(monkeypatch, "7.3", sheet())
    command.main(["--apply"])
    command.main(["--apply"])

    assert store.load().version == "7.3"
    assert downloads == ["csv", "xlsx", "csv"]
    assert "최신" in capsys.readouterr().out


def test_changed_constellations_convert_again(monkeypatch, folders):
    fake_sheet(monkeypatch, "7.3", sheet("절연 4세트 *(6돌)"))
    command.main(["--apply"])
    assert store.load().profiles[0].primary_sets == []

    (folders / "settings.yaml").write_text("constellations: {가상 캐릭터: 6}", encoding="utf-8")
    command.main(["--apply"])
    assert store.load().profiles[0].primary_sets == ["절연의 기치"]


def test_old_presets_are_kept_in_history(monkeypatch, folders, capsys):
    fake_sheet(monkeypatch, "7.3", sheet())
    command.main(["--apply"])
    fake_sheet(monkeypatch, "7.4", sheet("천암 4세트"))
    command.main(["--apply"])

    assert store.load().version == "7.4"
    assert [p.name for p in (folders / "presets" / "history").iterdir()] == ["7.3.yaml"]
    out = capsys.readouterr().out
    assert "추가: 가상 캐릭터 · 온필드 딜러 (천암4)" in out and "삭제: 가상 캐릭터 · 온필드 딜러 (절연4)" in out


def test_new_characters_are_reported_so_they_can_be_checked(monkeypatch):
    fake_sheet(monkeypatch, "7.4", sheet())
    old = store.Presets("7.3", "", {}, [PROFILE])

    result = update.check(old, {})

    assert result.presets.version == "7.4" and not result.failed
    assert "새 캐릭터: 가상 캐릭터" in result.report
    assert not any(line.startswith("새 캐릭터") for line in update.check(None, {}).report)  # 처음에는 모두 새 캐릭터라 적지 않는다


def test_failed_conversion_keeps_the_current_presets(monkeypatch, capsys):
    fake_sheet(monkeypatch, "7.3", sheet())
    command.main(["--apply"])
    fake_sheet(monkeypatch, "7.4", sheet("처음 보는 4세트"))

    with pytest.raises(SystemExit):
        command.main(["--apply"])

    assert store.load().version == "7.3"
    assert "처음 보는" in capsys.readouterr().out


# ---- 설정


@pytest.mark.parametrize(
    "text",
    [
        "strictnes: 보수",
        "strictness: 매우",
        "keep_4star_sets: [교관님]",
        "- 보수",
        "flower_plume_useful: 5",
        "min_chance: 아주 조금",
        "rules: [{keep: true, slots: [flower]}]",
        "rules: [{keep: true, sub: [cr_]}]",
        "rules: [치확 남기기]",
    ],
)
def test_wrong_settings_are_an_error(folders, text):
    path = folders / "settings.yaml"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ValueError, match="settings.yaml"):
        settings.load(path)


def test_empty_settings_are_defaults(folders):
    path = folders / "settings.yaml"
    path.write_text("# 아직 비어 있음", encoding="utf-8")

    assert settings.load(path) == settings.load(folders / "없음.yaml") == settings.Settings()


@pytest.mark.parametrize(
    "before",
    [
        "# 내 설정\ncharacters:\n- 푸리나\n- 소\nstrictness: 중간  # 많이 버리기\n",
        "# 내 설정\ncharacters: [푸리나, 소]     # 보유\nstrictness: 중간  # 많이 버리기\n",
        "# 내 설정\nstrictness: 중간  # 많이 버리기\n",
    ],
)
def test_saving_characters_leaves_the_rest_alone(folders, before):
    path = folders / "settings.yaml"
    path.write_text(before, encoding="utf-8")

    settings.save({"characters": ["라이덴 쇼군", "소"]}, path)

    text = path.read_text(encoding="utf-8")
    assert settings.load(path) == settings.Settings(characters=["라이덴 쇼군", "소"], strictness="중간")
    assert "# 내 설정" in text and "# 많이 버리기" in text and "푸리나" not in text


def test_saving_characters_makes_the_file_when_there_is_none(folders):
    path = folders / "user" / "settings.yaml"

    settings.save({"characters": []}, path)

    assert settings.load(path).characters == []


def test_saved_criteria_and_rules_come_back_and_can_be_changed_again(folders):
    path = folders / "settings.yaml"
    path.write_text("# 내 설정\ncharacters: [소]\n", encoding="utf-8")
    rules = [settings.Rule(True, ["flower", "plume"], None, ["atk_", "cr_"]), settings.Rule(False, ["sands"], "def_", enabled=False)]

    settings.save({"strictness": "과감", "min_chance": 30, "rules": rules}, path)
    assert settings.load(path) == settings.Settings(characters=["소"], strictness="과감", min_chance=30, rules=rules)

    settings.save({"min_chance": 10, "rules": rules[1:]}, path)
    assert settings.load(path) == settings.Settings(characters=["소"], strictness="과감", rules=rules[1:])
    assert path.read_text(encoding="utf-8").startswith("# 내 설정\n")


def test_settings_that_cannot_be_edited_safely_are_not_touched(folders):
    """여러 줄에 걸친 목록처럼 바꿀 곳을 확실히 알 수 없으면 파일을 망가뜨리지 않고 멈춘다."""
    path = folders / "settings.yaml"
    before = "characters: [푸리나,\n소]\n"
    path.write_text(before, encoding="utf-8")

    with pytest.raises(ValueError, match="settings.yaml"):
        settings.save({"characters": ["소"]}, path)
    assert path.read_text(encoding="utf-8") == before


# ---- 이미지 → 판정


def test_image_to_verdict(monkeypatch, capsys):
    label = next(a for a in LABELS if a["name"] == "뇌운의 함")
    path = str(SCREENS / "panels" / label["file"])
    store.save(store.Presets("7.3", "", {}, [PROFILE]))

    gaj.__main__.main([path])
    text = capsys.readouterr().out
    gaj.__main__.main(["--json", path])
    judgement = json.loads(capsys.readouterr().out)["judgement"]

    assert text.startswith("보존") and "뇌운의 함" in text and "가상 · 딜러 (절연4)" in text
    assert (judgement["verdict"], judgement["action"]) == ("KEEP", "별표 필요")


def test_without_presets_only_the_reading_is_shown(capsys):
    gaj.__main__.main([str(SCREENS / "panels" / LABELS[0]["file"])])

    out = capsys.readouterr()
    assert LABELS[0]["name"] in out.out
    assert "gaj.presets" in out.err


def test_without_images_the_live_app_starts(monkeypatch):
    started = []
    monkeypatch.setattr("gaj.ui.app.run", lambda: started.append(1))

    gaj.__main__.main([])

    assert started == [1]


def test_misspelled_character_is_an_error(folders):
    (folders / "settings.yaml").write_text("characters: [없는 사람]", encoding="utf-8")
    store.save(store.Presets("7.3", "", {}, [PROFILE]))

    with pytest.raises(SystemExit, match="없는 사람"):
        gaj.__main__.main([str(SCREENS / "panels" / LABELS[0]["file"])])
