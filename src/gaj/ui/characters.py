"""보유한 캐릭터를 고르는 창."""

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap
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

from gaj.ui.album import Album
from gaj.ui.icons import INK, PAPER

WIDTH, NAME = 152, 38  # 카드의 너비와 이름 칸의 높이. 초상은 정사각형이다
GAP = 10
ELEMENT = 24
OWNED = "#2a9d5c"
RARITIES = {  # 게임의 등급 바탕색 (위, 가운데, 아래)
    5: ("#695453", "#a1704e", "#e4ab52"),
    4: ("#595482", "#7866a0", "#b785c9"),
}
UNKNOWN = ("#4a5160", "#5b6373", "#737c8c")  # 그림을 아직 못 받아 등급을 모른다


class Card(QCheckBox):
    """초상과 이름이 적힌 카드. 보유한 캐릭터는 또렷하게, 아닌 캐릭터는 흐리게 그린다."""

    def __init__(self, name: str, album: Album):
        super().__init__(name)
        self._album = album
        self.setFixedSize(WIDTH, WIDTH + NAME)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def hitButton(self, spot) -> bool:
        return self.rect().contains(spot)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        whole = QPainterPath()
        whole.addRoundedRect(QRectF(self.rect()), 8, 8)
        painter.setClipPath(whole)
        painter.fillRect(self.rect(), QColor(PAPER))
        self._paint_portrait(painter)
        if self.isChecked():
            self._paint_check(painter)
        else:
            fog = self.palette().color(QPalette.ColorRole.Window)
            fog.setAlpha(160)
            painter.fillRect(QRectF(0, WIDTH, WIDTH, NAME), fog)
            fog.setAlpha(110 if self.underMouse() else 160)
            painter.fillRect(QRectF(0, 0, WIDTH, WIDTH), fog)
        self._paint_name(painter)
        if self.hasFocus() or self.underMouse():
            edge = self.palette().color(QPalette.ColorRole.Highlight if self.hasFocus() else QPalette.ColorRole.WindowText)
            painter.setPen(QPen(edge, 2))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 7, 7)

    def _paint_portrait(self, painter: QPainter) -> None:
        portrait = self._album.character(self.text())
        area = QPainterPath(QPointF(0, 0))  # 게임처럼 오른쪽 아래만 크게 둥글다
        area.lineTo(WIDTH, 0)
        area.lineTo(WIDTH, WIDTH - 20)
        area.quadTo(WIDTH, WIDTH, WIDTH - 20, WIDTH)
        area.lineTo(0, WIDTH)
        back = QLinearGradient(0, 0, 0, WIDTH)
        for at, color in zip((0, 0.45, 1), RARITIES.get(portrait.rarity, UNKNOWN) if portrait else UNKNOWN):
            back.setColorAt(at, QColor(color))
        painter.fillPath(area, back)
        if portrait and (picture := self._picture(portrait.url, WIDTH)):
            painter.save()
            painter.setClipPath(area, Qt.ClipOperation.IntersectClip)
            painter.drawPixmap(0, 0, picture)
            painter.restore()
        if portrait and portrait.element and (element := self._picture(portrait.element, ELEMENT)):
            painter.drawPixmap(5, 5, element)

    def _picture(self, url: str, side: int) -> QPixmap | None:
        """화면의 실제 픽셀 수에 맞춘 그림. Windows 화면 배율이 125%면 152가 190픽셀이다."""
        ratio = self.devicePixelRatioF()
        if picture := self._album.pixmap(url, round(side * ratio)):
            picture.setDevicePixelRatio(ratio)
        return picture

    def _paint_name(self, painter: QPainter) -> None:
        font = QFont(self.font())
        font.setPixelSize(15)
        font.setBold(True)
        room = WIDTH - 8
        width = QFontMetricsF(font).horizontalAdvance(self.text())
        if width > room:  # 긴 이름은 잘라 내지 않고 줄여서 다 보여 준다
            font.setPixelSize(int(15 * room / width))
        painter.setFont(font)
        painter.setPen(QColor(INK) if self.isChecked() else self.palette().color(QPalette.ColorRole.WindowText))
        painter.drawText(QRectF(0, WIDTH, WIDTH, NAME), Qt.AlignmentFlag.AlignCenter, self.text())

    def _paint_check(self, painter: QPainter) -> None:
        painter.setPen(QPen(QColor("white"), 1.5))
        painter.setBrush(QColor(OWNED))
        painter.drawEllipse(QRectF(WIDTH - 26, 5, 20, 20))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("white"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPolyline([QPointF(WIDTH - 20.5, 15.5), QPointF(WIDTH - 17, 19), QPointF(WIDTH - 11, 11.5)])


class CharacterDialog(QDialog):
    def __init__(self, names: list[str], owned: list[str] | None, album: Album, parent: QWidget | None = None):
        """owned가 None이면 아직 고른 적이 없어 모두 켜 둔다."""
        super().__init__(parent)
        self.setWindowTitle("보유 캐릭터")
        self.resize(1060, 800)
        self.search = QLineEdit(placeholderText="이름으로 찾기")
        self.search.textChanged.connect(self._arrange)
        self._count = QLabel()
        self.boxes = [Card(name, album) for name in names]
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
        self._grid.setSpacing(GAP)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self._area = QScrollArea(widgetResizable=True, verticalScrollBarPolicy=Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self._area.setWidget(inside)
        self._area.viewport().installEventFilter(self)
        album.arrived.connect(inside.update)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("켜 둔 캐릭터가 쓸 수 있는 성유물만 남길 것으로 판정합니다."))
        layout.addLayout(top)
        layout.addWidget(self._area)
        layout.addWidget(buttons)
        self._arrange()
        self._show_count()

    def eventFilter(self, viewport, event) -> bool:
        if event.type() == QEvent.Type.Resize:
            self._arrange()
        return False

    def _arrange(self) -> None:
        """찾는 이름이 든 것만 앞에서부터, 창의 너비에 맞게 채운다."""
        wanted = self.search.text().replace(" ", "")
        margins = self._grid.contentsMargins()
        room = self._area.viewport().width() - margins.left() - margins.right()
        columns = max(1, (room + GAP) // (WIDTH + GAP))
        shown = 0
        for box in self.boxes:
            match = wanted in box.text().replace(" ", "")
            if match:
                self._grid.addWidget(box, shown // columns, shown % columns)  # 이미 있던 것은 자리만 옮긴다
                shown += 1
            elif box.parent():
                self._grid.removeWidget(box)
            box.setVisible(match)

    def _check_shown(self, checked: bool) -> None:
        """이름으로 찾는 중이면 보이는 것만 바꾼다."""
        for box in self.boxes:
            if not box.isHidden():
                box.setChecked(checked)

    def _show_count(self) -> None:
        self._count.setText(f"{len(self.chosen())} / {len(self.boxes)}명")

    def chosen(self) -> list[str]:
        return [box.text() for box in self.boxes if box.isChecked()]
