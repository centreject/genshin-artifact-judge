"""성유물 부위 아이콘. 게임 그림을 쓰지 않고 직접 그렸다."""

from collections.abc import Collection

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PAPER, INK = "#e9e5dc", "#3b4255"  # 게임의 종이색 바탕과 그 위의 글자. 고른 것과 이름 칸에 쓴다

_PETAL = "M0 -5C-7.5 -9 -9.5 -17 0 -24C9.5 -17 7.5 -9 0 -5Z"
_SHAPES = {  # 64×64 안에 그린 것. 겹치는 자리는 뚫린다(evenodd)
    "flower": "<g transform='translate(26 27) rotate(-12)'>"
    + "".join(f"<path transform='rotate({angle})' d='{_PETAL}'/>" for angle in range(0, 360, 72))
    + "<circle r='3.2'/></g>"
    "<path d='M47 47C48 40 54 37 62 38C61 46 55 50 47 47Z'/><path d='M34 46C39 55 47 60 57 60L57 56.5C49 56 42 52 37 45Z'/>",
    "plume": "<path d='M58 4C36 7 18 21 14 45L41 21L17 47C19 48 22 48 25 47L33 36L31 45C36 43 40 40 43 36L38 36L48 30"
    "C52 24 55 18 55 12L49 14Z'/><path d='M14 47L5 59L8 61L18 49Z'/>",
    "sands": "<path d='M11 5H53V11H11ZM11 53H53V59H11Z'/>"
    "<path d='M15 13H49V18C49 26 41 29 38 32C41 35 49 38 49 46V51H15V46C15 38 23 35 26 32C23 29 15 26 15 18Z"
    "M20 16V18C20 24 28 27 31 32C28 37 20 40 20 46V48H44V46C44 40 36 37 33 32C36 27 44 24 44 18V16Z'/>"
    "<path d='M24 21H40C38 25 34 27 32 30C30 27 26 25 24 21ZM22 47C23 42 29 41 32 36C35 41 41 42 42 47Z'/>",
    "goblet": "<path d='M9 7H55V13H9Z'/>"
    "<path d='M13 16H51C51 31 45 39 35 41V49L43 53V58H21V53L29 49V41C19 39 13 31 13 16Z"
    "M32 18L34.4 24.6L41 27L34.4 29.4L32 36L29.6 29.4L23 27L29.6 24.6Z'/>",
    "circlet": "<path d='M4 21L15 29L20 13L27 24L32 4L37 24L44 13L49 29L60 21L53 49C40 45 24 45 11 49Z"
    "M32 26L34.2 32.8L41 35L34.2 37.2L32 44L29.8 37.2L23 35L29.8 32.8Z'/><path d='M12 53C25 49 39 49 52 53L51 59C39 55 25 55 13 59Z'/>",
}


def strip(slots: Collection[str], size: int, color: str, others: bool = False) -> QPixmap:
    """부위 아이콘을 게임 순서대로 한 줄로 그린다. others면 slots에 없는 부위도 흐리게 함께 그린다."""
    shown = [slot for slot in _SHAPES if slot in slots or others]
    step = round(size * 1.25)
    ratio = QGuiApplication.instance().devicePixelRatio()
    pixmap = QPixmap(round((step * len(shown) - (step - size)) * ratio), round(size * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    for i, slot in enumerate(shown):
        painter.setOpacity(1 if slot in slots else 0.2)
        svg = f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64' fill='{color}' fill-rule='evenodd'>{_SHAPES[slot]}</svg>"
        QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(i * step, 0, size, size))
    painter.end()
    return pixmap
