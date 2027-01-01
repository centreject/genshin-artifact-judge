"""그림 주소 목록과 내려받기. 인터넷은 쓰지 않는다."""

import json

import pytest

from gaj import pictures

HOST = "https://act-webstatic.hoyoverse.com/"
PNG = b"\x89PNG fake"


def character(name, rarity="★5", element="불 원소"):
    return {
        "name": name,
        "icon_url": f"{HOST}{name}.png",
        "filter_values": {
            "character_rarity": {"values": [rarity] if rarity else []},
            "character_vision": {"value_types": [{"value": element, "icon": f"{HOST}{element}.png"}] if element else []},
        },
    }


def artifact(name):
    return {"name": name, "display_field": {field: f"{HOST}{name}-{slot}.png" for slot, field in pictures.SLOT_FIELDS.items()}}


@pytest.fixture
def wiki(monkeypatch, tmp_path):
    """위키가 주는 답. 목록은 한 번에 두 개씩 나눠 준다."""
    monkeypatch.setattr(pictures, "FOLDER", tmp_path / "pictures")
    monkeypatch.setattr(pictures, "PAGE", 2)
    entries = {
        "2": [character("호두"), character("향릉", "★4"), character("여행자(물)", element="물 원소"), character("별인형", None, None)],
        "5": [artifact("절연의 기치"), artifact("지난날의\xa0노래")],
    }
    asked = []

    def answer(url, body=None):
        asked.append(url)
        if body is None:
            return PNG
        want = json.loads(body)
        first = (want["page_num"] - 1) * want["page_size"]
        found = entries[want["menu_id"]]
        return json.dumps({"retcode": 0, "data": {"list": found[first : first + want["page_size"]], "total": str(len(found))}}).encode()

    monkeypatch.setattr(pictures, "_open", answer)
    return asked


def test_index_knows_the_names_the_app_uses(wiki):
    index = pictures.fetch_index()

    assert index.character("호두") == pictures.Portrait(f"{HOST}호두.png", 5, f"{HOST}불 원소.png")
    assert index.character("향릉").rarity == 4
    assert index.character("물 원소 여행자").url == f"{HOST}여행자(물).png"  # 시트와 위키가 다르게 적는다
    assert index.character("별인형") == pictures.Portrait(f"{HOST}별인형.png", 0, None)
    assert index.character("처음 보는 캐릭터") is None
    assert index.piece("절연의 기치", "circlet") == f"{HOST}절연의 기치-circlet.png"
    assert index.piece("지난날의 노래", "flower") is not None  # 위키의 빈칸은 종류가 다르다


def test_index_is_kept_for_the_next_time(wiki):
    assert pictures.load_index().character("호두") is None

    fetched = pictures.fetch_index()

    assert pictures.load_index() == fetched


def test_broken_index_is_fetched_again_instead_of_failing(wiki):
    pictures.fetch_index()
    (pictures.FOLDER / "index.json").write_text('{"characters": {"호두"', encoding="utf-8")

    assert pictures.load_index() == pictures.Index()


def test_picture_is_saved_and_found_by_its_address(wiki):
    url = f"{HOST}../../호두 (1).png"
    assert pictures.saved(url) is None

    pictures.download(url)

    assert pictures.saved(url).read_bytes() == PNG
    assert pictures.saved(url).parent == pictures.FOLDER  # 주소에 무엇이 있든 이 폴더 밖에 쓰지 않는다
    assert wiki == [f"{HOST}../../%ED%98%B8%EB%91%90%20%281%29.png"]  # 압축본이 아니라 원본을 받는다


@pytest.mark.parametrize("url", ["http://act-webstatic.hoyoverse.com/a.png", "https://hoyoverse.com.example.test/a.png", "file:///C:/a.png", "a.png"])
def test_pictures_come_only_from_the_official_servers(wiki, url):
    with pytest.raises(ValueError):
        pictures.download(url)
    assert wiki == []
