"""오버레이에 적히는 글과 창의 성질."""

import dataclasses
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # 테스트가 화면에 창을 띄우지 않게 한다

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QApplication
from test_labels import LABELS, to_artifact

from gaj import settings
from gaj.capture.window import Rect
from gaj.judge import Judgement, Verdict
from gaj.live import HIDDEN, READING
from gaj.parse import Sub
from gaj.presets import store
from gaj.presets.convert import Profile
from gaj.presets.store import Presets
from gaj.presets.update import Update
from gaj.recognize import Reading
from gaj.settings import CHOICES, Rule, Settings
from gaj.ui.app import MainWindow
from gaj.ui.characters import CharacterDialog
from gaj.ui.criteria import CriteriaDialog, RulesDialog
from gaj.ui.overlay import Overlay, card
from gaj.vision.panel import BAG

PROFILE = Profile("라이덴 쇼군", "온필드 딜러 (절연4)", [], [], {}, {})
GOOD = Judgement(
    Verdict.UPGRADE, "잠금 필요", ["핵심 2개 (치명타 확률, 치명타 피해)", "보존 확률 50%"], PROFILE, "주력", 2, 3, 1.59, 0.5, 12.4, ["향릉 · 딜러"]
)


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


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
def window(app, monkeypatch, tmp_path):
    """사용자 PC의 실제 설정과 기준을 건드리지 않고, 시트도 받지 않는다."""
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


# ---- 보유 캐릭터


def test_owned_characters_are_checked_in_the_list(app):
    dialog = CharacterDialog(["마비카", "푸리나", "소"], ["소", "마비카"])

    assert dialog.chosen() == ["마비카", "소"]  # 시트 순서
    dialog.boxes[1].setChecked(True)
    assert dialog.chosen() == ["마비카", "푸리나", "소"]


def test_everyone_is_checked_until_the_user_chooses(app):
    assert CharacterDialog(["마비카", "푸리나"], None).chosen() == ["마비카", "푸리나"]


def test_searching_hides_the_others_but_keeps_their_checks(app):
    dialog = CharacterDialog(["마비카", "푸리나", "소"], ["소"])

    dialog.search.setText("푸리")

    assert [box.text() for box in dialog.boxes if not box.isHidden()] == ["푸리나"]
    assert dialog.chosen() == ["소"]


def test_buttons_change_only_what_the_search_shows(app):
    dialog = CharacterDialog(["마비카", "푸리나", "소"], ["소"])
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


def test_characters_missing_from_the_sheet_are_pointed_out(app):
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
