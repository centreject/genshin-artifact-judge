"""보유한 캐릭터를 고르는 창."""

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

COLUMNS = 6


class CharacterDialog(QDialog):
    def __init__(self, names: list[str], owned: list[str] | None, parent: QWidget | None = None):
        """owned가 None이면 아직 고른 적이 없어 모두 켜 둔다."""
        super().__init__(parent)
        self.setWindowTitle("보유 캐릭터")
        self.resize(1000, 720)
        self.search = QLineEdit(placeholderText="이름으로 찾기")
        self.search.textChanged.connect(self._arrange)
        self._count = QLabel()
        self.boxes = [QCheckBox(name) for name in names]
        for box in self.boxes:
            box.setChecked(owned is None or box.text() in owned)
            box.toggled.connect(self._show_count)

        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self._count)
        self.all_on, self.all_off = QPushButton("모두 켜기", autoDefault=False), QPushButton("모두 끄기", autoDefault=False)
        self.all_on.clicked.connect(lambda: self._check_shown(True))
        self.all_off.clicked.connect(lambda: self._check_shown(False))
        top.addWidget(self.all_on)
        top.addWidget(self.all_off)
        inside = QWidget()
        self._grid = QGridLayout(inside)
        area = QScrollArea(widgetResizable=True)
        area.setWidget(inside)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("켜 둔 캐릭터가 쓸 수 있는 성유물만 남길 것으로 판정합니다."))
        layout.addLayout(top)
        layout.addWidget(area)
        layout.addWidget(buttons)
        self._arrange()
        self._show_count()

    def _arrange(self) -> None:
        """찾는 이름이 든 것만 앞에서부터 채운다."""
        wanted = self.search.text().replace(" ", "")
        shown = 0
        for box in self.boxes:
            match = wanted in box.text().replace(" ", "")
            if match:
                self._grid.addWidget(box, shown // COLUMNS, shown % COLUMNS)  # 이미 있던 것은 자리만 옮긴다
                shown += 1
            elif box.parent():
                self._grid.removeWidget(box)
            box.setVisible(match)
        self._grid.setRowStretch(len(self.boxes), 1)

    def _check_shown(self, checked: bool) -> None:
        """이름으로 찾는 중이면 보이는 것만 바꾼다."""
        for box in self.boxes:
            if not box.isHidden():
                box.setChecked(checked)

    def _show_count(self) -> None:
        self._count.setText(f"{len(self.chosen())} / {len(self.boxes)}명")

    def chosen(self) -> list[str]:
        return [box.text() for box in self.boxes if box.isChecked()]
