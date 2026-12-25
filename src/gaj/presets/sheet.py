"""준종결표(공개 Google 시트)를 받아 칸 목록으로 읽는다."""

import io
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from typing import NamedTuple

# 올인원 준종결표 탭. XLSX는 그림 때문에 13MB라서, 바뀌었는지는 74KB인 CSV로 확인한다.
URL = (
    "https://docs.google.com/spreadsheets/d/1sjVkeR8s41wW0oTtBHC1at9riOxWqyXPcbJscYI8fdE"
    "/export?gid=1110572553&format="
)
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class Cell(NamedTuple):
    column: str
    top: int
    bottom: int  # 세로로 병합된 칸이면 마지막 행
    text: str


def download(file_format: str) -> bytes:
    with urllib.request.urlopen(URL + file_format, timeout=60) as response:
        return response.read()


def _text(element: ET.Element) -> str:
    """서식이 섞인 글자는 여러 조각으로 나뉘어 있다."""
    return "".join(t.text or "" for t in element.iter(f"{_NS}t")).replace("\r", "")


def read_xlsx(data: bytes) -> list[Cell]:
    """첫 탭의 비어 있지 않은 칸. CSV에는 없는 병합 범위가 필요해서 XLSX를 읽는다."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        strings = [_text(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    bottoms = {}
    for merge in sheet.iter(f"{_NS}mergeCell"):
        start, end = merge.get("ref").split(":")
        bottoms[start] = int(re.sub(r"\D", "", end))
    cells = []
    for c in sheet.iter(f"{_NS}c"):
        value = c.findtext(f"{_NS}v")
        if value is not None:
            column, row = re.fullmatch(r"([A-Z]+)(\d+)", c.get("r")).groups()
            text = strings[int(value)] if c.get("t") == "s" else value
            cells.append(Cell(column, int(row), bottoms.get(c.get("r"), int(row)), text))
    return cells
