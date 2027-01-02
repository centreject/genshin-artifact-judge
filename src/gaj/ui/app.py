"""판정을 게임 위에 띄우고, 잠가야 할 성유물을 목록으로 보여 주는 앱."""

import dataclasses
import json
import signal
import sys
import threading
import time
import winsound
from collections import Counter
from datetime import date
from pathlib import Path

import cv2
from PySide6.QtCore import QLibraryInfo, QSize, QStandardPaths, QTimer, QTranslator, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from gaj import good, settings
from gaj.capture.window import client_rect
from gaj.judge import LABELS, Judgement, Verdict, judge, who
from gaj.live import HIDDEN, READING, play
from gaj.parse import NAMES, SLOTS, Artifact
from gaj.presets import store, update
from gaj.recognize import Reading
from gaj.session import Session
from gaj.ui.album import Album
from gaj.ui.characters import CharacterDialog
from gaj.ui.criteria import CriteriaDialog, RulesDialog
from gaj.ui.icons import strip
from gaj.ui.overlay import Overlay
from gaj.vision.panel import Place

COLUMNS = ("할 일", "판정", "이름", "세트 · 부위", "주옵션", "부옵션", "기준")
WAITING = "원신을 기다리는 중입니다. 원신을 켜고 가방 → 성유물을 여세요."
WATCHING = "가방 → 성유물에서 하나씩 넘기면 게임 위에 판정이 뜹니다. 분해 화면에서도 됩니다."
EXPORTED = """남길 성유물 {count}개를 저장했습니다.

Genshin Optimizer에 넣는 방법
1. 설정의 데이터베이스에서 '업로드'를 누르고 이 파일을 엽니다.
2. 'Delete weapons/artifacts not in import'를 눌러 끕니다. 켜 두면 전에 넣어 둔 성유물 중 이 파일에 없는 것이 모두 지워집니다.
3. '데이터베이스 덮어쓰기'를 누릅니다."""


def ask_update(parent: QWidget, found: update.Update, old: str | None) -> bool:
    """시트에서 바뀐 점을 보여 주고 적용할지 묻는다."""
    changes = [line for line in found.report if line.startswith(("새 캐릭터", "추가", "변경", "삭제", "오류"))]
    more = f"\n… 외 {len(changes) - 15}개" if len(changes) > 15 else ""
    box = QMessageBox(parent)
    box.setWindowTitle("시트 갱신")
    box.setText(f"시트: {f'ver.{old}' if old else '없음'} → ver.{found.presets.version}")
    box.setInformativeText("\n".join(changes[:15]) + more)
    box.setDetailedText("\n".join(found.report))
    if found.failed:
        box.setText("시트에 읽지 못한 표기가 있어 쓰던 기준을 그대로 씁니다.")
        box.setStandardButtons(QMessageBox.StandardButton.Close)
    else:
        box.setStandardButtons(QMessageBox.StandardButton.Apply | QMessageBox.StandardButton.Cancel)
    return box.exec() == QMessageBox.StandardButton.Apply


class MainWindow(QWidget):
    shown = Signal(object, object)  # HIDDEN, READING, Reading 중 하나와 패널의 자리
    found = Signal(object)  # 원신 창 핸들. 없으면 None
    failed = Signal(str)
    sheet_checked = Signal(object)  # Update, None(최신), Exception

    def __init__(self, presets: store.Presets | None, options: settings.Settings):
        super().__init__()
        self.setWindowTitle("성유물 판정")
        self.resize(1300, 600)
        self.presets, self.options = presets, options
        self.overlay = Overlay()
        self.album = Album()
        self.session = Session()
        self._game: int | None = None
        self._panel: Place | None = None
        self._changed_at: float | None = None
        self._last: Reading | None = None
        self._update: update.Update | None = None

        self.status, self.counts, self._speed = QLabel(WAITING), QLabel(), QLabel()
        self.problem, self.sheet_status = QLabel(), QLabel()
        self.problem.setStyleSheet("color: #c0392b; font-weight: 600")
        characters = QPushButton("보유 캐릭터")
        characters.clicked.connect(self._choose_characters)
        self.criteria_button, self.rules_button = QPushButton("판정 기준"), QPushButton("내 규칙")
        self.criteria_button.clicked.connect(lambda: self._choose(CriteriaDialog(self.options, self._compare, self)))
        self.rules_button.clicked.connect(lambda: self._choose(RulesDialog(self.options.rules, self._compare, self)))
        self.sheet_button = QPushButton()
        self.sheet_button.clicked.connect(self._open_sheet)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setIconSize(QSize(36, 36))
        self.export_button = QPushButton("내보내기", enabled=False)
        self.export_button.setToolTip("남길 성유물을 Genshin Optimizer에 넣을 파일로 저장합니다")
        self.export_button.clicked.connect(self._export)
        color = self.palette().windowText().color().name()
        self._slot_icons = {slot: strip([slot], 22, color) for slot in SLOTS}
        self._redraw = QTimer(self, singleShot=True, interval=200)  # 그림이 여러 장 잇달아 와도 한 번에 그린다
        self._redraw.timeout.connect(self._refresh)
        self.album.arrived.connect(lambda: self._redraw.isActive() or self._redraw.start())

        top = QHBoxLayout()
        top.addWidget(self.status, 1)
        for widget in (self.sheet_status, self.sheet_button, characters, self.criteria_button, self.rules_button):
            top.addWidget(widget)
        middle = QHBoxLayout()
        middle.addWidget(self.counts, 1)
        middle.addWidget(self._speed)
        middle.addWidget(self.export_button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.problem)
        layout.addLayout(middle)
        layout.addWidget(self.table)

        self.shown.connect(self.show_now)
        self.found.connect(self._set_game)
        self.failed.connect(self.problem.setText)
        self.sheet_checked.connect(self._show_sheet)
        timer = QTimer(self)
        timer.timeout.connect(self.follow_game)
        timer.start(200)
        self._show_sheet(None)
        self._judge_again()

    def closeEvent(self, event) -> None:
        QApplication.quit()

    # ---- 게임 화면

    def _set_game(self, hwnd: int | None) -> None:
        self._game = hwnd
        self.follow_game()

    def follow_game(self) -> None:
        """게임 창은 언제든 옮겨지거나 크기가 바뀔 수 있어 자주 부른다."""
        if self._game is None:
            self.status.setText(WAITING)
            return
        game = client_rect(self._game)
        width, height = game.size
        wrong = height and abs(width / height - 16 / 9) > 0.01
        self.status.setText(f"16:9 화면에서만 동작합니다. 지금은 {width}×{height}입니다." if wrong else WATCHING)
        if self._panel:
            self.overlay.follow(game, self._panel.card)

    def _judge(self, reading: Reading, options: settings.Settings | None = None) -> Judgement:
        return judge(reading, self.presets.profiles, self.presets.version, options or self.options)

    def show_now(self, now: Reading | str | None, place: Place | None) -> None:
        """지켜보는 스레드가 알려 준 것을 띄운다."""
        self._panel = place
        if now is HIDDEN or self.presets is None:
            self._changed_at = None
            self.overlay.hide()
            return
        if self._game:
            self.follow_game()
        if now is READING:
            self._changed_at = time.perf_counter()
            self.overlay.show_card(None)
            return

        judgement = self._judge(now)
        self.overlay.show_card(judgement)
        if now is self._last:  # 화면이 잠깐 흔들렸다가 같은 성유물이 다시 보인다
            return
        self._last = now
        if self._changed_at:
            self._speed.setText(f"마지막 판정까지 {time.perf_counter() - self._changed_at:.2f}초")
        if judgement.action != "OK":
            winsound.MessageBeep()
        if now.artifact and not now.problems:
            self.session.add(now.artifact, judgement)
            self._refresh()

    def _kept(self) -> list[Artifact]:
        return [a for a, j in self.session if j.verdict > Verdict.DISCARD]

    def _export(self) -> None:
        """남길 것만 저장한다. 버릴 것은 곧 분해해서 없어진다."""
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        path, _ = QFileDialog.getSaveFileName(self, "내보내기", f"{folder}/artifacts-{date.today()}.json", "GOOD (*.json)")
        if not path:
            return
        kept = self._kept()
        try:
            Path(path).write_text(json.dumps(good.export(kept), ensure_ascii=False), encoding="utf-8")
        except OSError as error:
            self.problem.setText(f"파일을 저장하지 못했습니다: {error}")
            return
        QMessageBox.information(self, "내보내기", EXPORTED.format(count=len(kept)))

    def _refresh(self) -> None:
        items = self.session.todo()
        self.export_button.setEnabled(bool(self._kept()))
        count = Counter(LABELS[j.verdict] for _, j in items)
        junk = count.pop(LABELS[Verdict.DISCARD], 0)
        kinds = " · ".join(f"{label} {n}" for label, n in count.items())
        self.counts.setText(
            f"본 성유물 {len(self.session)}개. 남길 것인데 아직 잠기지 않은 것 {count.total()}개"
            + (f" ({kinds})" if kinds else "")
            + (f". 잠금을 풀 것 {junk}개" if junk else "")
        )
        self.table.setRowCount(len(items))
        for row, (a, j) in enumerate(items):
            cells = (
                j.action,
                LABELS[j.verdict],
                f"{a.name} +{a.level}",
                f"{a.set} · {SLOTS[a.slot]['name']}",
                NAMES[a.main.key],
                ", ".join(map(str, a.subs)),
                who(j) if j.profile else ", ".join(j.reasons),
            )
            pictures = {2: self.album.piece(a.set, a.slot), 3: self._slot_icons[a.slot]}
            for column, text in enumerate(cells):
                self.table.setItem(row, column, QTableWidgetItem(QIcon(pictures.get(column) or QPixmap()), text))
        self.table.resizeColumnsToContents()
        for column in range(len(COLUMNS)):  # Windows 11 모양에서는 너비를 모자라게 계산해 글자가 `...`으로 줄어든다
            self.table.setColumnWidth(column, self.table.columnWidth(column) + 24)

    # ---- 설정과 시트

    def _judge_again(self) -> None:
        """보유 캐릭터나 판정 기준이 바뀌면 지금까지 본 것을 모두 다시 판정한다."""
        if self.presets is None:
            self.problem.setText("아직 시트를 적용하지 않았습니다. 시트를 다 받으면 오른쪽 위에서 적용해 주세요.")
            return
        missing = set(self.options.characters or []) - {p.character for p in self.presets.profiles}
        self.problem.setText(f"시트에 없는 캐릭터: {', '.join(sorted(missing))}" if missing else "")
        self.session.judge_again(lambda a: self._judge(Reading(a, [])))
        self._refresh()
        if self._last and self.overlay.isVisible():
            self.overlay.show_card(self._judge(self._last))

    def _choose_characters(self) -> None:
        if self.presets is None:
            return
        names = list(dict.fromkeys(p.character for p in self.presets.profiles))
        dialog = CharacterDialog(names, self.options.characters, self.album, self)
        if dialog.exec():
            self.change({"characters": dialog.chosen()})

    def _choose(self, dialog: CriteriaDialog | RulesDialog) -> None:
        if dialog.exec():
            self.change(dialog.changes())

    def _compare(self, changes: dict) -> str:
        """changes대로 바꾸면 지금까지 본 것 중 몇 개를 더 남기거나 버리는지."""
        if not len(self.session):
            return "게임에서 성유물을 몇 개 넘긴 뒤에 열면, 몇 개가 달라지는지 여기에 나옵니다."
        options = dataclasses.replace(self.options, **changes)
        seen = len(self.session)
        before = sum(j.verdict > Verdict.DISCARD for _, j in self.session)
        after = sum(self._judge(Reading(a, []), options).verdict > Verdict.DISCARD for a, _ in self.session)
        return f"지금까지 본 {seen}개: 남길 것 {before}개 → {after}개, 버릴 것 {seen - before}개 → {seen - after}개"

    def change(self, changes: dict) -> None:
        """설정을 바꿔 저장하고 지금까지 본 것을 모두 다시 판정한다."""
        changes = {key: value for key, value in changes.items() if value != getattr(self.options, key)}
        if not changes:
            return
        try:
            settings.save(changes, settings.PATH)
        except (ValueError, OSError) as error:
            self.problem.setText(f"설정을 저장하지 못했습니다: {error}")
            return
        self.options = dataclasses.replace(self.options, **changes)
        self._judge_again()

    def check_sheet(self) -> None:
        """시트가 바뀌었는지 뒤에서 확인한다. 바뀌었으면 새 기준으로 바꿔 보는 데까지 몇 초 걸린다."""

        def work():
            try:
                result = update.check(self.presets, self.options.constellations)
            except Exception as error:  # 인터넷이 끊겼거나 시트 형식이 바뀌었다. 쓰던 기준으로 계속한다
                result = error
            self.sheet_checked.emit(result)

        self.sheet_button.setEnabled(False)
        self.sheet_status.setText("시트 확인 중…")
        threading.Thread(target=work, daemon=True).start()

    def _show_sheet(self, result: update.Update | Exception | None) -> None:
        self._update = result if isinstance(result, update.Update) else None
        self.sheet_button.setEnabled(True)
        news = "시트가 바뀌었습니다" if self.presets else "시트 적용하기"
        self.sheet_button.setText(f"{news} (ver.{self._update.presets.version})" if self._update else "시트 확인")
        if isinstance(result, Exception):
            self.sheet_status.setText(f"시트를 확인하지 못했습니다 ({result})")
        else:
            self.sheet_status.setText(f"시트 ver.{self.presets.version}" if self.presets else "시트 없음")

    def _open_sheet(self) -> None:
        if self._update is None:
            self.check_sheet()
        elif ask_update(self, self._update, self.presets and self.presets.version) and not self._update.failed:
            found = self._update
            try:
                store.save(found.presets)
            except OSError as error:
                self.problem.setText(f"시트를 저장하지 못했습니다: {error}")
                return
            self.presets = found.presets
            self._show_sheet(None)
            self._judge_again()
            if new := [line.split(": ", 1)[1] for line in found.report if line.startswith("새 캐릭터: ")]:
                self.sheet_status.setText(f"새 캐릭터 {', '.join(new)}: 보유했다면 '보유 캐릭터'에서 켜세요")


def run() -> None:
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # 터미널에서 Ctrl+C로도 끝낼 수 있게 한다
    cv2.setNumThreads(1)  # 작은 그림을 자주 다뤄서, 여러 스레드로 나누면 빨라지지 않고 CPU만 네 배 넘게 쓴다
    app = QApplication(sys.argv)
    korean = QTranslator(app)  # 저장, 취소 같은 기본 단추
    korean.load("qtbase_ko", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    app.installTranslator(korean)
    try:
        options = settings.load(settings.PATH)
    except ValueError as error:  # 콘솔 없이 켰을 때도 이유가 보이게 한다
        QMessageBox.critical(None, "성유물 판정", str(error))
        return

    window = MainWindow(store.load(), options)
    stop = threading.Event()

    def work():
        try:
            play(window.shown.emit, window.found.emit, stop)
        except Exception as error:
            window.failed.emit(f"화면 읽기가 멈췄습니다. 앱을 다시 켜 주세요: {error!r}")
            raise

    worker = threading.Thread(target=work)
    worker.start()
    window.show()
    window.check_sheet()
    app.exec()
    stop.set()
    worker.join()
