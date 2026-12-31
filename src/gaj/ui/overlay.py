"""게임 위에 판정을 띄우는 창. 클릭은 그대로 게임으로 지나간다."""

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from gaj.capture.window import Rect, put_on_top
from gaj.images import Box
from gaj.judge import LABELS, Judgement, Verdict, numbers, who

DESIGN_HEIGHT = 1440  # 아래의 글자 크기는 이 높이의 화면 기준이다

BADGES = {  # 판정: (표시, 바탕색)
    Verdict.KEEP: ("🔒", "#2a9d5c"),
    Verdict.PRIORITY: ("⬆⬆", "#e07a10"),
    Verdict.UPGRADE: ("⬆", "#3b82d0"),
    Verdict.HOLD: ("❓", "#8e63cf"),
    Verdict.DISCARD: ("🗑", "#6f7782"),
}


def card(judgement: Judgement, scale: float = 1) -> str:
    def line(text: str, size: int, color: str, weight: int = 400) -> str:
        return f"<div style='font-size:{round(size * scale)}px; color:{color}; font-weight:{weight}'>{html.escape(text)}</div>"

    icon, color = BADGES[judgement.verdict]
    done = judgement.action == "OK"
    parts = [
        "<table width='100%' cellspacing='0' cellpadding='0'><tr>"
        f"<td style='font-size:{round(36 * scale)}px; font-weight:800'>"
        f"<span style='background-color:{color}'>&nbsp;{icon} {LABELS[judgement.verdict]}&nbsp;</span></td>"
        f"<td align='right' style='font-size:{round(34 * scale)}px; font-weight:800; color:{'#9fe3bd' if done else '#ffd95a'}'>"
        f"{'✔' if done else '👉'} {judgement.action}</td></tr></table>"
    ]
    if judgement.profile:
        parts.append(line(who(judgement), 23, "#ffffff", 600))
    parts.append(line(" · ".join(judgement.reasons), 22, "#d5dae2"))
    if judgement.profile:
        parts.append(line(numbers(judgement), 20, "#9aa3b0"))
    return "".join(parts)


class Overlay(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool  # 작업 표시줄에 나오지 않게 한다
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        # 최상위 창에는 스타일시트의 배경이 그려지지 않아 투명한 창 안에 라벨을 넣는다.
        self._label = QLabel(self)
        self._label.setTextFormat(Qt.TextFormat.RichText)
        self._label.setWordWrap(True)
        self._label.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._unit = 0.0
        # 그림 글자의 글꼴은 처음 그릴 때 0.4초쯤 걸려 불러온다. 첫 판정이 늦지 않게 미리 한 번 그린다.
        self._label.setText("".join(icon for icon, _ in BADGES.values()) + "👉✔")
        self.grab()

    def resizeEvent(self, event) -> None:
        self._label.resize(event.size())

    def follow(self, game: Rect, box: Box) -> None:
        """게임 창 안의 box 자리에 놓는다. 창이 옮겨지거나 다른 창이 위로 올라올 수 있어 자주 부른다."""
        width, height = game.size
        left, top, right, bottom = box
        put_on_top(
            int(self.winId()),
            Rect(
                game.left + round(left * width),
                game.top + round(top * height),
                game.left + round(right * width),
                game.top + round(bottom * height),
            ),
        )
        # 1440p 기준 1px이 Qt 좌표로 몇인지. 창 모드의 크기와 Windows 화면 배율을 함께 반영한다.
        unit = height / DESIGN_HEIGHT / self.devicePixelRatioF()
        if unit != self._unit:
            self._unit = unit
            self._label.setStyleSheet(
                "background: rgba(24, 28, 38, 240); font-family: 'Malgun Gothic';"
                f"border-radius: {round(12 * unit)}px; padding: {round(8 * unit)}px {round(18 * unit)}px;"
            )

    def show_card(self, judgement: Judgement | None) -> None:
        """None이면 빈 카드를 띄운다. 새 성유물을 아직 읽는 중이라는 뜻이다."""
        self._label.setText(card(judgement, self._unit) if judgement else "")
        self.show()
        self.repaint()  # 소리나 목록보다 먼저 화면에 나오게 바로 그린다

    def text(self) -> str:
        return self._label.text()
