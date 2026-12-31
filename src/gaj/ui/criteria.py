"""판정 기준과 내 규칙을 바꾸는 창. 저장하기 전에 몇 개가 달라지는지 보여 준다."""

import dataclasses
from collections.abc import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from gaj.parse import SLOTS, SUB_KEYS, stat_name
from gaj.settings import CHOICES, Rule, Settings
from gaj.ui.icons import INK, PAPER, strip

ITEMS = {  # 설정: (이름, 설명, CHOICES의 값마다 보여 줄 말)
    "strictness": (
        "전체 엄격도",
        "올릴수록 남기는 데 필요한 유효 옵션이 늘어납니다.",
        ["보수 (많이 남김)", "중간", "과감 (많이 버림)"],
    ),
    "flower_plume_useful": (
        "꽃·깃털에 필요한 유효 옵션",
        "치명타 확률과 치명타 피해가 둘 다 있으면 2개여도 봅니다.",
        ["2개 이상", "3개 이상", "4개"],
    ),
    "flower_plume_offpiece": (
        "공용으로 남길 꽃·깃털",
        "세트가 맞는 캐릭터가 없을 때, 강화하기 전의 기준입니다. 이미 강화한 것은 결과를 보고 판정합니다.\n"
        "핵심 옵션은 치명타 확률, 치명타 피해와 캐릭터가 쓰는 공격력%, HP%, 방어력%, 원소 마스터리입니다.",
        [
            "안 남김",
            "핵심 옵션 3개, 4줄 시작만",
            "핵심 옵션 3개, 3줄 시작은 치확과 치피가 둘 다 있을 때만",
            "핵심 옵션 3개면 모두",
        ],
    ),
    "offpiece_extra": (
        "강화한 공용 성유물",
        "세트가 맞는 캐릭터가 없으면 유효 옵션이 이만큼 더 붙어야 보존합니다.\n"
        "꽃, 깃털과 주옵션이 HP%, 공격력%, 방어력%인 것에만 적용합니다.",
        ["세트가 맞을 때와 같게", "1번 더", "2번 더"],
    ),
    "min_chance": (
        "강화를 그만둘 확률",
        "끝까지 올렸을 때 보존할 만해질 확률이 이보다 낮으면 폐기합니다.",
        [f"{percent}% 미만" for percent in CHOICES["min_chance"]],
    ),
}


def _note(text: str) -> QLabel:
    """자동 줄바꿈을 켜면 창이 높이를 잘못 계산해 글이 잘린다. 길면 직접 나눈다."""
    label = QLabel(text)
    label.setStyleSheet("color: gray")
    return label


def _slot_label(slots: list[str], text: str) -> QWidget:
    label, picture = QWidget(), QLabel()
    picture.setPixmap(strip(slots, 18, label.palette().windowText().color().name()))
    row = QHBoxLayout(label)
    row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(picture)
    row.addWidget(QLabel(text))
    return label


def _slot_button(slot: str) -> QToolButton:
    """게임의 부위 탭처럼, 고르면 종이색 바탕에 진한 그림이 된다."""
    button = QToolButton(text=SLOTS[slot]["name"].split()[-1], checkable=True)
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    button.setIconSize(QSize(28, 28))
    button.setFixedSize(68, 62)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    icon = QIcon(strip([slot], 28, button.palette().windowText().color().name()))
    icon.addPixmap(strip([slot], 28, INK), QIcon.Mode.Normal, QIcon.State.On)
    button.setIcon(icon)
    button.setStyleSheet(
        "QToolButton { border: 2px solid transparent; border-radius: 10px; }"
        "QToolButton:hover { background: rgba(127, 127, 127, 50); }"
        f"QToolButton:checked {{ background: {PAPER}; color: {INK}; }}"
        "QToolButton:focus { border-color: palette(highlight); }"
    )
    return button


class _TrialDialog(QDialog):
    """compare는 바꿀 설정을 받아 무엇이 달라지는지 글로 알려 준다."""

    def __init__(self, title: str, compare: Callable[[dict], str], parent: QWidget | None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._compare = compare
        self.effect = QLabel()
        self.effect.setStyleSheet("font-weight: 600")
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    def changes(self) -> dict:
        raise NotImplementedError

    def _show_effect(self) -> None:
        self.effect.setText(self._compare(self.changes()))


class CriteriaDialog(_TrialDialog):
    def __init__(self, options: Settings, compare: Callable[[dict], str], parent: QWidget | None = None):
        super().__init__("판정 기준", compare, parent)
        self.boxes = {}
        form = QFormLayout()
        for key, (name, note, texts) in ITEMS.items():
            box = self.boxes[key] = QComboBox()
            for value, text in zip(CHOICES[key], texts, strict=True):
                box.addItem(text, value)
            cell = QVBoxLayout()
            cell.addWidget(box)
            cell.addWidget(_note(note))
            form.addRow(_slot_label(["flower", "plume"], name) if key.startswith("flower_plume") else QLabel(name), cell)
        self._set(options)
        for box in self.boxes.values():
            box.currentIndexChanged.connect(self._show_effect)
        self.defaults = self.buttons.addButton("기본값으로", QDialogButtonBox.ButtonRole.ResetRole)
        self.defaults.clicked.connect(lambda: self._set(Settings()))

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.effect)
        layout.addWidget(self.buttons)
        self._show_effect()

    def _set(self, options: Settings) -> None:
        for key, box in self.boxes.items():
            box.setCurrentIndex(CHOICES[key].index(getattr(options, key)))

    def changes(self) -> dict:
        return {key: box.currentData() for key, box in self.boxes.items()}


class RulesDialog(_TrialDialog):
    def __init__(self, rules: list[Rule], compare: Callable[[dict], str], parent: QWidget | None = None):
        super().__init__("내 규칙", compare, parent)
        self.resize(720, 560)
        self.list = QListWidget()
        self.list.setIconSize(strip(SLOTS, 20, INK).deviceIndependentSize().toSize())
        for rule in rules:
            self._list(rule)
        self.list.itemChanged.connect(self._show_effect)
        self.remove = QPushButton("고른 규칙 지우기", autoDefault=False)
        self.remove.clicked.connect(self._remove)

        self.slots = {slot: _slot_button(slot) for slot in SLOTS}
        self.main = QComboBox()
        self.subs = {key: QCheckBox(stat_name(key)) for key in SUB_KEYS}
        self.keep = QComboBox()
        self.keep.addItem("항상 남김", True)
        self.keep.addItem("항상 폐기", False)
        self.add = QPushButton("규칙 추가", autoDefault=False)
        self.add.clicked.connect(self._add)
        self.problem = QLabel()
        self.problem.setStyleSheet("color: #c0392b; font-weight: 600")
        slots, subs, last = QHBoxLayout(), QGridLayout(), QHBoxLayout()
        for box in self.slots.values():
            box.toggled.connect(self._show_mains)
            slots.addWidget(box)
        slots.addStretch(1)
        for i, box in enumerate(self.subs.values()):
            subs.addWidget(box, i // 5, i % 5)
        last.addWidget(self.keep)
        last.addWidget(self.add)
        last.addWidget(self.problem, 1)
        editor = QGroupBox("새 규칙")
        form = QFormLayout(editor)
        form.addRow("부위", slots)
        form.addRow("", _note("고르지 않으면 모든 부위입니다."))
        form.addRow("주옵션", self.main)
        form.addRow("부옵션", subs)
        form.addRow("", _note("고른 것이 모두 붙어 있어야 합니다. 활성화 대기 줄도 셉니다."))
        form.addRow("판정", last)

        layout = QVBoxLayout(self)
        layout.addWidget(_note("5★에 적용하고 시트의 기준보다 먼저 봅니다. 남기는 규칙과 버리는 규칙에 모두 맞으면 남깁니다."))
        layout.addWidget(self.list, 1)
        layout.addWidget(self.remove, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addWidget(editor)
        layout.addWidget(self.effect)
        layout.addWidget(self.buttons)
        self._show_mains()
        self._show_effect()

    def _list(self, rule: Rule) -> None:
        picture = strip(rule.slots or SLOTS, 20, self.palette().windowText().color().name(), others=True)
        item = QListWidgetItem(QIcon(picture), f"{'항상 남김' if rule.keep else '항상 폐기'}: {rule}")
        item.setData(Qt.ItemDataRole.UserRole, rule)
        item.setCheckState(Qt.CheckState.Checked if rule.enabled else Qt.CheckState.Unchecked)
        self.list.addItem(item)

    def _remove(self) -> None:
        self.list.takeItem(self.list.currentRow())
        self._show_effect()

    def _chosen_slots(self) -> list[str]:
        return [key for key, box in self.slots.items() if box.isChecked()]

    def _show_mains(self) -> None:
        """고른 부위에서 나올 수 있는 주옵션만 보여 준다. 꽃과 깃털은 하나뿐이라 고를 것이 없다."""
        wanted = self.main.currentData()
        choices = [SLOTS[slot]["mains"] for slot in self._chosen_slots() or SLOTS]
        self.main.clear()
        self.main.addItem("상관없음", None)
        for key in dict.fromkeys(key for mains in choices if len(mains) > 1 for key in mains):
            self.main.addItem(stat_name(key), key)
        self.main.setCurrentIndex(max(0, self.main.findData(wanted)))

    def _add(self) -> bool:
        subs = [key for key, box in self.subs.items() if box.isChecked()]
        try:
            rule = Rule(self.keep.currentData(), self._chosen_slots(), self.main.currentData(), subs)
        except ValueError as error:
            self.problem.setText(str(error))
            return False
        self.problem.clear()
        self._list(rule)
        for box in (*self.slots.values(), *self.subs.values()):
            box.setChecked(False)
        self.main.setCurrentIndex(0)
        self._show_effect()
        return True

    def accept(self) -> None:
        """고르기만 하고 아직 추가하지 않은 규칙도 함께 저장한다."""
        boxes = (*self.slots.values(), *self.subs.values())
        started = self.main.currentData() or any(box.isChecked() for box in boxes)
        if not started or self._add():
            super().accept()

    def chosen(self) -> list[Rule]:
        items = [self.list.item(row) for row in range(self.list.count())]
        return [
            dataclasses.replace(item.data(Qt.ItemDataRole.UserRole), enabled=item.checkState() == Qt.CheckState.Checked)
            for item in items
        ]

    def changes(self) -> dict:
        return {"rules": self.chosen()}
