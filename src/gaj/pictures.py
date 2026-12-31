"""캐릭터와 성유물 그림. HoYoLAB 공식 위키에서 받아 이 PC에만 둔다. 저작권 때문에 저장소에는 넣지 않는다.

공개된 규격이 있는 API가 아니라서 위키가 바뀌면 그림을 못 받을 수 있다. 그래도 이름만으로 모든 기능이 동작해야 한다.
"""

import dataclasses
import hashlib
import json
import re
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote, urlsplit

FOLDER = Path(__file__).resolve().parents[2] / "pictures"
WIKI = "https://wiki.hoyolab.com/"
LIST = "https://sg-wiki-api.hoyolab.com/hoyowiki/genshin/wapi/get_entry_page_list"
CHARACTERS, ARTIFACTS = "2", "5"  # 위키 메뉴 번호
PAGE = 50  # 한 번에 받을 수 있는 가장 많은 개수
HOSTS = (".hoyoverse.com", ".hoyolab.com")
SMALLER = "?x-oss-process=image/resize,w_256/format,webp"  # 모르는 서버는 원본을 준다
LIMIT = 5_000_000  # 목록이나 그림 하나의 최대 크기
SLOT_FIELDS = {
    "flower": "flower_of_life_icon_url",
    "plume": "plume_of_death_icon_url",
    "sands": "sands_of_eon_icon_url",
    "goblet": "goblet_of_eonothem_icon_url",
    "circlet": "circlet_of_logos_icon_url",
}


class Portrait(NamedTuple):
    url: str
    rarity: int  # 모르면 0
    element: str | None  # 원소 그림의 주소


def _key(name: str) -> str:
    """시트는 `불 원소 여행자`, 위키는 `여행자(불)`이라고 적는다. 빈칸은 종류와 자리가 다를 때가 있다."""
    return "".join(re.sub(r"^(.+) 원소 여행자$", r"여행자(\1)", name).split())


@dataclass(frozen=True)
class Index:
    """이름으로 그림 주소를 찾는다."""

    characters: dict[str, Portrait] = field(default_factory=dict)
    pieces: dict[str, str] = field(default_factory=dict)  # `세트/부위`

    def character(self, name: str) -> Portrait | None:
        return self.characters.get(_key(name))

    def piece(self, set_name: str, slot: str) -> str | None:
        return self.pieces.get(f"{_key(set_name)}/{slot}")


def _open(url: str, body: bytes | None = None) -> bytes:
    """위키의 목록은 위키 페이지에서 왔다는 표시(Referer)가 없으면 거절한다."""
    headers = {"Content-Type": "application/json", "x-rpc-language": "ko-kr", "Referer": WIKI}
    with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=15) as response:
        return response.read(LIMIT)


def _entries(menu: str) -> list[dict]:
    found = []
    while True:
        want = {"filters": [], "menu_id": menu, "page_num": len(found) // PAGE + 1, "page_size": PAGE, "use_es": True}
        data = json.loads(_open(LIST, json.dumps(want).encode()))["data"]
        found += data["list"]
        if len(data["list"]) < PAGE or len(found) >= int(data["total"]):
            return found


def _portrait(entry: dict) -> Portrait:
    filters = entry["filter_values"]
    rarity = "".join(filters.get("character_rarity", {}).get("values", []))
    element = filters.get("character_vision", {}).get("value_types", [])
    return Portrait(entry["icon_url"], int(re.sub(r"\D", "", rarity) or 0), element[0]["icon"] if element else None)


def fetch_index() -> Index:
    characters = {_key(entry["name"]): _portrait(entry) for entry in _entries(CHARACTERS)}
    pieces = {
        f"{_key(entry['name'])}/{slot}": url
        for entry in _entries(ARTIFACTS)
        for slot, name in SLOT_FIELDS.items()
        if (url := entry["display_field"].get(name))
    }
    index = Index(characters, pieces)
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "index.json").write_text(json.dumps(dataclasses.asdict(index), ensure_ascii=False), encoding="utf-8")
    return index


def load_index() -> Index:
    """받아 둔 목록. 없거나 망가졌으면 빈 목록이다."""
    try:
        data = json.loads((FOLDER / "index.json").read_text(encoding="utf-8"))
        return Index({name: Portrait(*values) for name, values in data["characters"].items()}, data["pieces"])
    except (OSError, ValueError, KeyError, TypeError):
        return Index()


def _path(url: str) -> Path:
    return FOLDER / hashlib.sha256(url.encode()).hexdigest()[:20]


def saved(url: str) -> Path | None:
    path = _path(url)
    return path if path.exists() else None


def download(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or not (parts.hostname or "").endswith(HOSTS):
        raise ValueError(f"공식 서버가 아닌 주소: {url}")
    data = _open(quote(url, safe=":/?=&%,") + (SMALLER if not parts.query else ""))
    FOLDER.mkdir(parents=True, exist_ok=True)
    part = _path(url).with_suffix(".part")  # 받다가 끊긴 것을 다 받은 것으로 알지 않게 한다
    part.write_bytes(data)
    part.replace(_path(url))
