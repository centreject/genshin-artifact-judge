"""오버레이에 적히는 글과 창의 성질."""

import dataclasses
import json
import os
import subprocess
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # 테스트가 화면에 창을 띄우지 않게 한다

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPixmap, QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from test_labels import LABELS, to_artifact

from gaj import good, pictures, settings
from gaj.capture.window import Rect
from gaj.judge import Judgement, Verdict
from gaj.live import HIDDEN, READING
from gaj.parse import SLOTS, Sub
from gaj.presets import store
from gaj.presets.convert import Profile
from gaj.presets.store import Presets
from gaj.presets.update import Update
from gaj.recognize import Reading
from gaj.settings import CHOICES, Rule, Settings
from gaj.ui.album import Album
from gaj.ui.app import MainWindow
from gaj.ui.characters import CharacterDialog
from gaj.ui.criteria import CriteriaDialog, RulesDialog
from gaj.ui.icons import strip
from gaj.ui.overlay import Overlay, card
from gaj.vision.panel import BAG

PROFILE = Profile("라이덴 쇼군", "온필드 딜러 (절연4)", [], [], {}, {})
GOOD = Judgement(
    Verdict.UPGRADE, "잠금 필요", ["핵심 2개 (치명타 확률, 치명타 피해)", "보존 확률 50%"], PROFILE, "주력", 2, 3, 1.59, 0.5, 12.4, ["향릉 · 딜러"]
)


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


def until(app, done):
    """뒤에서 도는 일이 끝날 때까지 화면의 일을 처리한다."""
    end = time.monotonic() + 5
    while not done():
        assert time.monotonic() < end, "기다려도 끝나지 않는다"
        app.processEvents()


HOST = "https://act-webstatic.hoyoverse.com/"
WIKI = pictures.Index(
    {
        "마비카": pictures.Portrait(f"{HOST}mavuika.png", 5, f"{HOST}pyro.png"),
        "푸리나": pictures.Portrait(f"{HOST}furina.png", 5, f"{HOST}hydro.png"),
    },
    {"숲의기억/flower": f"{HOST}deepwood-flower.png"},
)


@pytest.fixture
def wiki(app, monkeypatch, tmp_path):
    """인터넷 대신 빨간 그림을 준다. asked에는 받은 것이 차례로 적힌다."""
    monkeypatch.setattr(pictures, "FOLDER", tmp_path / "pictures")
    asked = []

    def download(url):
        asked.append(url)
        pictures.FOLDER.mkdir(exist_ok=True)
        red = QPixmap(64, 64)
        red.fill("#ff0000")
        red.save(str(pictures._path(url)), "PNG")

    monkeypatch.setattr(pictures, "fetch_index", lambda: asked.append("목록") or WIKI)
    monkeypatch.setattr(pictures, "download", download)
    return asked


@pytest.fixture
def album(wiki):
    return Album()


def text(judgement):
    document = QTextDocument()
    document.setHtml(card(judgement))
    return document.toPlainText()


def test_card_tells_verdict_action_profile_and_reasons(app):
    shown = text(GOOD)

    for part in ("강화", "잠금 필요", "라이덴 쇼군 · 온필드 딜러 (절연4)", "외 1개", "핵심 2개", "보존 확률 50%", "유효 점수 2/3", "CV 12.4"):
        assert part in shown


def test_unreadable_artifact_shows_what_could_not_be_read(app):
    shown = text(Judgement(Verdict.HOLD, "직접 확인", ["확실히 읽지 못함: 주옵션, 레벨"]))

    assert "보류" in shown and "직접 확인" in shown and "확실히 읽지 못함: 주옵션, 레벨" in shown
    assert "유효" not in shown and "None" not in shown


def test_build_names_from_the_sheet_are_shown_as_written(app):
    profile = dataclasses.replace(PROFILE, build="딜러 <b>&(절연4)")

    assert "딜러 <b>&(절연4)" in text(dataclasses.replace(GOOD, profile=profile))


def test_clicks_and_focus_go_through_the_overlay(app):
    overlay = Overlay()

    flags = overlay.windowFlags()
    assert flags & Qt.WindowType.WindowTransparentForInput
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


# ---- 기록 창


ARTIFACT = dataclasses.replace(to_artifact(LABELS[1]), locked=False)  # 숲의 기억 꽃: 공격력, 치피, 공격력%, 원충 대기
READ = Reading(ARTIFACT, [])
JUNK = Reading(dataclasses.replace(ARTIFACT, subs=[Sub("def", 21, True), Sub("def_", 5.1, True), Sub("em", 16, True), Sub("atk", 16, False)]), [])
DEALER = Profile("타이나리", "딜러 (숲기4)", ["숲의 기억"], [], {}, {"cr_": 1.0, "cd_": 1.0, "atk_": 1.0, "er_": 0.5})
HEALER = Profile("야오야오", "치유 서포터 (숲기4)", ["숲의 기억"], [], {}, {"hp_": 1.0, "hp": 0.5})


@pytest.fixture
def window(app, wiki, monkeypatch, tmp_path):
    """사용자 PC의 실제 설정과 기준을 건드리지 않고, 시트와 그림도 받지 않는다."""
    monkeypatch.setattr(settings, "PATH", tmp_path / "settings.yaml")
    monkeypatch.setattr(store, "FOLDER", tmp_path / "presets")
    beeps = []
    monkeypatch.setattr("winsound.MessageBeep", lambda *_: beeps.append(1))
    window = MainWindow(Presets("7.3", "", {}, [DEALER, HEALER]), Settings())
    window.beeps = beeps
    yield window
    window.overlay.close()


def rows(window):
    table = window.table
    return [[table.item(row, column).text() for column in range(table.columnCount())] for row in range(table.rowCount())]


def test_artifact_that_still_needs_a_lock_is_listed(window):
    window.show_now(READING, BAG)
    window.show_now(READ, BAG)

    (row,) = rows(window)
    assert row[:2] == ["잠금 필요", "강화"]
    assert ARTIFACT.name in row[2]
    assert "치명타 피해+6.2%" in " ".join(row) and "원소 충전 효율+6.5% (대기)" in " ".join(row)
    assert "타이나리" in " ".join(row)

    window.show_now(Reading(dataclasses.replace(ARTIFACT, locked=True), []), BAG)
    assert rows(window) == []


def test_listed_artifact_has_its_picture_and_slot_icon(app, window):
    """그림은 받는 대로 채워진다. 받기 전에도 글자는 모두 보인다."""
    window.show_now(READ, BAG)
    name, place = window.table.item(0, 2), window.table.item(0, 3)
    assert name.icon().isNull() and ARTIFACT.name in name.text()
    assert not place.icon().isNull() and "생명의 꽃" in place.text()

    until(app, lambda: not window.table.item(0, 2).icon().isNull())
    assert window.table.item(0, 2).icon().pixmap(8, 8).toImage().pixelColor(4, 4).name() == "#ff0000"


def test_locked_artifact_that_became_junk_is_listed(window):
    window.show_now(Reading(dataclasses.replace(ARTIFACT, locked=True), []), BAG)
    assert rows(window) == []

    window.change({"characters": ["야오야오"]})

    assert rows(window)[0][:2] == ["잠금 해제 필요", "폐기"]
    assert "잠금을 풀 것 1개" in window.counts.text()


def test_verdict_column_is_wide_enough_to_read(window):
    """Windows 11 모양의 표는 글자 너비만큼만 주면 `강화`도 `...`으로 줄여 버린다."""
    window.show_now(READ, BAG)

    text_width = window.table.fontMetrics().horizontalAdvance("강화")
    assert window.table.columnWidth(1) >= text_width + 24


def test_artifact_that_could_not_be_read_is_not_recorded(window):
    window.show_now(Reading(ARTIFACT, ["옵션이 겹침"]), BAG)
    window.show_now(Reading(None, ["확실히 읽지 못함: 주옵션"]), BAG)

    assert len(window.session) == 0
    assert "직접 확인" in window.overlay.text() and "확실히 읽지 못함: 주옵션" in window.overlay.text()


def test_sound_only_when_there_is_something_to_do(window):
    window.show_now(JUNK, BAG)
    assert window.beeps == []

    window.show_now(READ, BAG)
    window.show_now(READING, BAG)
    window.show_now(READ, BAG)  # 화면이 잠깐 흔들렸다가 같은 성유물이 다시 보이는 경우
    assert window.beeps == [1]


def test_overlay_is_empty_while_reading_and_hidden_without_a_panel(window):
    window.show_now(READ, BAG)
    assert window.overlay.isVisible() and "잠금 필요" in window.overlay.text()

    window.show_now(READING, BAG)
    assert window.overlay.isVisible() and window.overlay.text() == ""

    window.show_now(HIDDEN, None)
    assert not window.overlay.isVisible()


def test_unsupported_screen_shape_is_explained(window, monkeypatch):
    """16:9가 아니면 패널을 찾지 못한다. 아무것도 안 뜨는 이유를 알려 준다."""
    monkeypatch.setattr("gaj.ui.app.client_rect", lambda _: Rect(0, 0, 3440, 1440))
    window.found.emit(1)
    assert "3440×1440" in window.status.text()

    monkeypatch.setattr("gaj.ui.app.client_rect", lambda _: Rect(0, 0, 1920, 1080))
    window.follow_game()
    assert "넘기면" in window.status.text()

    window.found.emit(None)
    assert "기다리는 중" in window.status.text()


# ---- 내보내기


@pytest.fixture
def told(monkeypatch):
    """저장한 뒤 안내 창에 적힌 글."""
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda _parent, _title, text: shown.append(text))
    return shown


def choose_file(monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(path), ""))


def test_export_writes_only_what_is_worth_keeping(window, monkeypatch, tmp_path, told):
    choose_file(monkeypatch, tmp_path / "out.json")
    window.show_now(READ, BAG)
    window.show_now(JUNK, BAG)

    window.export_button.click()

    assert json.loads((tmp_path / "out.json").read_text(encoding="utf-8")) == good.export([ARTIFACT])
    assert "1개" in told[0]


def test_export_warns_that_the_import_deletes_what_is_missing(window, monkeypatch, tmp_path, told):
    """Genshin Optimizer는 파일에 없는 성유물을 지우는 것이 기본이다. 본 것만 내보내므로 그대로 두면 나머지를 잃는다."""
    choose_file(monkeypatch, tmp_path / "out.json")
    window.show_now(READ, BAG)

    window.export_button.click()

    assert "Delete weapons/artifacts not in import" in told[0]


def test_export_can_be_cancelled(window, monkeypatch, told):
    choose_file(monkeypatch, "")
    window.show_now(READ, BAG)

    window.export_button.click()

    assert told == [] and window.problem.text() == ""


def test_export_that_cannot_be_written_is_explained(window, monkeypatch, tmp_path, told):
    choose_file(monkeypatch, tmp_path / "없는 폴더" / "out.json")
    window.show_now(READ, BAG)

    window.export_button.click()

    assert told == [] and "저장하지 못했습니다" in window.problem.text()


def test_there_is_nothing_to_export_until_something_is_worth_keeping(window):
    assert not window.export_button.isEnabled()

    window.show_now(JUNK, BAG)
    assert not window.export_button.isEnabled()

    window.show_now(READ, BAG)
    assert window.export_button.isEnabled()


# ---- 그림


def test_picture_is_fetched_once_when_it_is_needed(app, album, wiki):
    """처음에는 없다고 하고 뒤에서 받는다."""
    arrived = []
    album.arrived.connect(lambda: arrived.append(1))
    assert wiki == [] and album.piece("숲의 기억", "flower") is None

    until(app, lambda: album.piece("숲의 기억", "flower") and len(arrived) == 2)
    assert album.piece("숲의 기억", "flower").toImage().pixelColor(5, 5).name() == "#ff0000"
    assert wiki == ["목록", f"{HOST}deepwood-flower.png"]


def test_unknown_names_do_not_ask_again_and_again(app, album, wiki):
    assert album.character("처음 보는 사람") is None
    until(app, lambda: album.character("마비카"))

    assert album.character("처음 보는 사람") is None and album.piece("없는 세트", "flower") is None
    assert wiki == ["목록"]


def test_no_internet_means_no_pictures_and_no_hammering(app, album, monkeypatch):
    tries = []
    monkeypatch.setattr(pictures, "fetch_index", lambda: tries.append(1) or pictures.download("인터넷 없음"))
    monkeypatch.setattr(pictures, "download", lambda url: (_ for _ in ()).throw(OSError(url)))

    assert album.character("마비카") is None
    until(app, lambda: album.resting)
    for _ in range(5):
        assert album.character("마비카") is None and album.piece("숲의 기억", "flower") is None
    assert tries == [1]


def test_closing_the_app_does_not_wait_for_a_slow_server(tmp_path):
    """그림을 받는 중에 창을 닫아도 프로그램이 바로 끝나야 한다. 뒤에 남은 스레드까지 보려고 따로 켠다."""
    run_app = f"""
import time
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from gaj import live, pictures, settings
from gaj.presets import store, update
from gaj.ui import app

folder = Path({str(tmp_path)!r})
settings.PATH, store.FOLDER, pictures.FOLDER = folder / "settings.yaml", folder, folder
live.find_window = update.check = lambda *_: None
pictures.fetch_index = lambda: time.sleep(60)

class Window(app.MainWindow):
    def __init__(self, *args):
        super().__init__(*args)
        self.album.character("마비카")
        QTimer.singleShot(300, QApplication.quit)

app.MainWindow = Window
app.run()
"""
    subprocess.run([sys.executable, "-c", run_app], check=True, timeout=20)


def test_every_slot_has_its_own_icon(app):
    icons = [strip([slot], 32, "#ffffff").toImage() for slot in SLOTS]

    for i, icon in enumerate(icons):
        inked = sum(icon.pixelColor(x, y).alpha() > 128 for x in range(icon.width()) for y in range(icon.height()))
        assert inked > icon.width() * icon.height() * 0.1
        assert all(icon != other for other in icons[:i])
    assert strip(["flower"], 20, "#ffffff", others=True).width() == strip(list(SLOTS), 20, "#ffffff").width()  # 자리를 맞춘다


# ---- 보유 캐릭터


def middle(card):
    """초상 가운데의 색."""
    return card.grab().toImage().pixelColor(card.width() // 2, card.height() // 3)


def test_portrait_fades_into_the_window_when_not_owned(app, album):
    dialog = CharacterDialog(["마비카", "소"], ["마비카"], album)
    card, unknown = dialog.boxes
    before = middle(card)
    until(app, lambda: album.character("마비카") and album.pixmap(album.character("마비카").url))

    window = dialog.palette().color(QPalette.ColorRole.Window)
    contrast = lambda: sum(abs(a - b) for a, b in zip(middle(card).getRgb()[:3], window.getRgb()[:3]))
    assert middle(card).name() == "#ff0000" != before.name()
    clear = contrast()
    card.click()
    assert not card.isChecked() and contrast() < clear * 0.6
    unknown.click()  # 위키에 아직 없는 캐릭터도 이름으로 고를 수 있다
    assert dialog.chosen() == ["소"] and not unknown.grab().isNull()


def test_portrait_is_shrunk_without_skipping_pixels(app, album, monkeypatch):
    """그릴 때 대충 줄이면 픽셀을 건너뛰어 가는 선이 끊긴다. 한 줄 걸러 검은 그림은 고른 회색으로 보여야 한다."""
    stripes = QPixmap(256, 256)
    stripes.fill("white")
    painter = QPainter(stripes)
    for x in range(0, 256, 2):
        painter.fillRect(x, 0, 1, 256, QColor("black"))
    painter.end()
    pictures.FOLDER.mkdir()
    for portrait in WIKI.characters.values():
        stripes.save(str(pictures._path(portrait.url)), "PNG")
    monkeypatch.setattr(pictures, "load_index", lambda: WIKI)

    (card,) = CharacterDialog(["마비카"], ["마비카"], Album()).boxes
    image = card.grab().toImage()

    middle = range(image.width() // 4, image.width() * 3 // 4)
    shades = [image.pixelColor(x, image.height() // 3).lightness() for x in middle]
    assert 80 < min(shades) and max(shades) < 175


def luminance(color):
    """WCAG의 밝기. 대비 = (밝은 쪽 + 0.05) ÷ (어두운 쪽 + 0.05)"""
    parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in color.getRgbF()[:3]]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


@pytest.mark.parametrize("background, ink", [("#f3f3f3", "#1a1a1a"), ("#1e1e1e", "#ffffff")])
@pytest.mark.parametrize("owned", [[], ["마비카"]])
def test_name_can_be_read_even_when_not_owned(app, album, background, ink, owned):
    """흐린 카드에서도 이름을 보고 찾아 켤 수 있어야 한다."""
    palette = QPalette(app.palette())
    palette.setColor(QPalette.ColorRole.Window, background)
    palette.setColor(QPalette.ColorRole.WindowText, ink)
    dialog = CharacterDialog(["마비카"], owned, album)
    dialog.setPalette(palette)

    image = dialog.boxes[0].grab().toImage()
    name = [luminance(image.pixelColor(x, y)) for x in range(10, image.width() - 10) for y in range(int(image.height() * 0.83), image.height() - 4)]

    assert (max(name) + 0.05) / (min(name) + 0.05) >= 4.5


def test_whole_card_can_be_clicked(app, album):
    dialog = CharacterDialog(["마비카"], [], album)
    (card,) = dialog.boxes

    for spot in (QPoint(3, 3), QPoint(card.width() - 3, card.height() - 3)):
        before = card.isChecked()
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=spot)
        assert card.isChecked() != before


def test_cards_fill_the_width_of_the_window(app, album):
    dialog = CharacterDialog([f"캐릭터 {i}" for i in range(30)], [], album)

    def first_row():
        app.processEvents()
        return sum(box.y() == dialog.boxes[0].y() for box in dialog.boxes)

    dialog.resize(1300, 600)
    dialog.show()
    assert first_row() == 7  # 처음 열 때부터 맞아야 한다
    dialog.resize(700, 600)
    assert first_row() == 4
    dialog.close()


def test_owned_characters_are_checked_in_the_list(app, album):
    dialog = CharacterDialog(["마비카", "푸리나", "소"], ["소", "마비카"], album)

    assert dialog.chosen() == ["마비카", "소"]  # 시트 순서
    dialog.boxes[1].setChecked(True)
    assert dialog.chosen() == ["마비카", "푸리나", "소"]


def test_everyone_is_checked_until_the_user_chooses(app, album):
    assert CharacterDialog(["마비카", "푸리나"], None, album).chosen() == ["마비카", "푸리나"]


def test_searching_hides_the_others_but_keeps_their_checks(app, album):
    dialog = CharacterDialog(["마비카", "푸리나", "소"], ["소"], album)

    dialog.search.setText("푸리")

    assert [box.text() for box in dialog.boxes if not box.isHidden()] == ["푸리나"]
    assert dialog.chosen() == ["소"]


def test_buttons_change_only_what_the_search_shows(app, album):
    dialog = CharacterDialog(["마비카", "푸리나", "소"], ["소"], album)
    dialog.search.setText("푸리")

    dialog.all_on.click()

    assert dialog.chosen() == ["푸리나", "소"]


def test_changing_owned_characters_judges_again_and_is_saved(window):
    window.show_now(READ, BAG)
    assert len(rows(window)) == 1

    window.change({"characters": ["야오야오"]})

    assert rows(window) == []
    assert "폐기" in window.overlay.text()
    assert settings.load(settings.PATH).characters == ["야오야오"]


def test_characters_missing_from_the_sheet_are_pointed_out(app, wiki):
    window = MainWindow(Presets("7.3", "", {}, [DEALER]), Settings(characters=["타이나리", "없는 사람"]))

    assert "없는 사람" in window.problem.text()


# ---- 판정 기준


def pick(box, value):
    box.setCurrentIndex(box.findData(value))


def test_criteria_window_starts_from_the_settings_in_use(app):
    options = Settings(strictness="중간", min_chance=30)

    dialog = CriteriaDialog(options, lambda _: "")

    assert dialog.changes() == {key: getattr(options, key) for key in CHOICES}


def test_saving_the_criteria_window_judges_everything_again(window, monkeypatch):
    """본 것 가운데 몇 개가 달라지는지 저장하기 전에 보여 준다."""
    window.show_now(READ, BAG)

    def choose_four(dialog):
        assert "남길 것 1개 → 1개" in dialog.effect.text()
        pick(dialog.boxes["flower_plume_useful"], 4)
        assert "남길 것 1개 → 0개" in dialog.effect.text() and "버릴 것 0개 → 1개" in dialog.effect.text()
        return True

    monkeypatch.setattr(CriteriaDialog, "exec", choose_four)
    window.criteria_button.click()

    assert rows(window) == [] and "폐기" in window.overlay.text()
    assert settings.load(settings.PATH) == Settings(flower_plume_useful=4)


def test_closing_the_criteria_window_without_saving_changes_nothing(window, monkeypatch):
    window.show_now(READ, BAG)
    monkeypatch.setattr(CriteriaDialog, "exec", lambda dialog: pick(dialog.boxes["flower_plume_useful"], 4))

    window.criteria_button.click()

    assert len(rows(window)) == 1 and not settings.PATH.exists()


def test_criteria_can_go_back_to_the_defaults(app):
    dialog = CriteriaDialog(Settings(strictness="과감", flower_plume_offpiece="안 남김"), lambda _: "")

    dialog.defaults.click()

    assert dialog.changes() == {key: getattr(Settings(), key) for key in CHOICES}


# ---- 내 규칙


CRIT_FLOWER = Rule(True, ["flower", "plume"], None, ["atk_", "cr_", "cd_"])
NO_DEFENSE = Rule(False, ["sands"], "def_")


def test_rule_made_in_the_window_is_used_at_once(window, monkeypatch):
    window.change({"characters": ["야오야오"]})
    window.show_now(READ, BAG)
    assert "폐기" in window.overlay.text()

    def make(dialog):
        dialog.slots["flower"].setChecked(True)
        dialog.subs["atk_"].setChecked(True)
        dialog.subs["cd_"].setChecked(True)
        dialog.add.click()
        assert "남길 것 0개 → 1개" in dialog.effect.text()
        return True

    monkeypatch.setattr(RulesDialog, "exec", make)
    window.rules_button.click()

    assert "내 규칙: 꽃에 공격력% + 치명타 피해" in window.overlay.text()
    assert rows(window)[0][:2] == ["잠금 필요", "강화"]
    assert settings.load(settings.PATH).rules == [Rule(True, ["flower"], None, ["atk_", "cd_"])]


def test_slots_are_shown_with_icons_and_names(app):
    dialog = RulesDialog([CRIT_FLOWER, NO_DEFENSE], lambda _: "")

    assert [(button.text(), button.icon().isNull()) for button in dialog.slots.values()] == [
        (name, False) for name in ("꽃", "깃털", "모래", "성배", "왕관")
    ]
    icons = [dialog.list.item(row).icon() for row in range(2)]
    assert not any(icon.isNull() for icon in icons) and icons[0].availableSizes() == icons[1].availableSizes()


def test_rules_can_be_switched_off_and_removed(app):
    dialog = RulesDialog([CRIT_FLOWER, NO_DEFENSE], lambda _: "")
    assert dialog.chosen() == [CRIT_FLOWER, NO_DEFENSE]
    assert "항상 폐기" in dialog.list.item(1).text() and "모래에 주옵션 방어력%" in dialog.list.item(1).text()

    dialog.list.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert dialog.chosen() == [dataclasses.replace(CRIT_FLOWER, enabled=False), NO_DEFENSE]

    dialog.list.setCurrentRow(0)
    dialog.remove.click()
    assert dialog.chosen() == [NO_DEFENSE]


def test_rule_that_cannot_match_is_refused_with_a_reason(app):
    dialog = RulesDialog([], lambda _: "")
    dialog.slots["flower"].setChecked(True)

    dialog.add.click()

    assert dialog.chosen() == [] and "하나 이상 고르세요" in dialog.problem.text()
    dialog.subs["cr_"].setChecked(True)
    dialog.add.click()
    assert dialog.chosen() == [Rule(True, ["flower"], None, ["cr_"])] and dialog.problem.text() == ""


def test_main_stats_follow_the_chosen_slots(app):
    dialog = RulesDialog([], lambda _: "")
    mains = lambda: [dialog.main.itemText(i) for i in range(dialog.main.count())]

    dialog.slots["circlet"].setChecked(True)
    assert mains() == ["상관없음", "HP%", "공격력%", "방어력%", "원소 마스터리", "치명타 확률", "치명타 피해", "치유 보너스"]
    pick(dialog.main, "cr_")
    dialog.slots["sands"].setChecked(True)
    assert dialog.main.currentData() == "cr_" and "원소 충전 효율" in mains()  # 고른 것은 그대로 둔다

    dialog.slots["circlet"].setChecked(False)
    assert dialog.main.currentData() is None


def test_rule_that_was_not_added_yet_is_not_lost_on_save(app):
    """고르기만 하고 `규칙 추가`를 누르지 않은 채 저장해도 규칙이 된다. 만들 수 없는 규칙이면 창을 닫지 않는다."""
    dialog = RulesDialog([], lambda _: "")
    dialog.slots["sands"].setChecked(True)
    dialog.accept()
    assert dialog.result() != RulesDialog.DialogCode.Accepted and "하나 이상 고르세요" in dialog.problem.text()

    pick(dialog.main, "def_")
    pick(dialog.keep, False)
    dialog.accept()
    assert dialog.result() == RulesDialog.DialogCode.Accepted and dialog.chosen() == [NO_DEFENSE]


# ---- 시트 갱신


def test_new_sheet_is_used_only_after_the_user_applies_it(window, monkeypatch):
    window.show_now(READ, BAG)
    found = Update(Presets("7.4", "new", {}, [HEALER]), ["새 캐릭터: 아무개", "삭제: 타이나리 · 딜러 (숲기4)"], failed=False)

    window.sheet_checked.emit(found)
    assert "7.4" in window.sheet_button.text()
    assert window.presets.version == "7.3" and store.load() is None

    asked = []
    monkeypatch.setattr("gaj.ui.app.ask_update", lambda parent, update, old: asked.append((update, old)) or True)
    window.sheet_button.click()

    assert asked == [(found, "7.3")]
    assert window.presets.version == store.load().version == "7.4"
    assert "폐기" in window.overlay.text()
    assert "7.4" not in window.sheet_button.text()


def test_declined_or_failed_sheet_changes_nothing(window, monkeypatch):
    monkeypatch.setattr("gaj.ui.app.ask_update", lambda *_: False)

    window.sheet_checked.emit(Update(Presets("7.4", "new", {}, [HEALER]), ["오류: 모르는 세트"], failed=True))
    window.sheet_button.click()

    assert window.presets.version == "7.3" and store.load() is None
    assert "7.4" in window.sheet_button.text()  # 나중에 다시 볼 수 있다


def test_sheet_that_cannot_be_reached_is_only_mentioned(window):
    window.sheet_checked.emit(OSError("연결 안 됨"))

    assert "확인하지 못했습니다" in window.sheet_status.text()
    assert window.sheet_button.isEnabled()


def test_without_presets_nothing_is_judged_until_the_sheet_is_applied(window, monkeypatch):
    """처음 켰을 때."""
    first = MainWindow(None, Settings())
    first.show_now(READ, BAG)
    assert not first.overlay.isVisible() and len(first.session) == 0

    first.sheet_checked.emit(Update(Presets("7.4", "new", {}, [DEALER]), ["추가: 타이나리 · 딜러 (숲기4)"], failed=False))
    assert "바뀌었습니다" not in first.sheet_button.text() and "7.4" in first.sheet_button.text()
    monkeypatch.setattr("gaj.ui.app.ask_update", lambda *_: True)
    first.sheet_button.click()
    first.show_now(READ, BAG)

    assert "잠금 필요" in first.overlay.text() and first.problem.text() == ""
    first.overlay.close()
