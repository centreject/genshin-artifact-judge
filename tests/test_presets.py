"""준종결표 변환 규칙 (docs/JUDGING.md 3.1, 4.2, 4.3).

시트 데이터는 저장소에 넣지 않으므로, 같은 표기 방식을 쓰는 가상 캐릭터로 확인한다.
"""

import io
import zipfile

import pytest

from gaj.presets.convert import convert
from gaj.presets.sheet import Cell, read_xlsx

BASIC = {
    "G": "온필드 딜러",
    "H": "절연 4세트 [세팅 기준]",
    "L": "원충\n 공%",
    "M": "번원피\n공%",
    "N": "치확/치피",
    "O": "치확/ 치피 / 공% / 원마",
    "T": "공:1900",
}


def block(name="가상 \n캐릭터\n#밤혼", **columns):
    """캐릭터 한 명. 값은 문자열(블록 전체로 병합)이거나 (첫 행, 끝 행, 글자)의 목록이다."""
    cells = [Cell("B", 1, 12, name)]
    for column, value in {**BASIC, **columns}.items():
        rows = [(1, 12, value)] if isinstance(value, str) else value
        cells += [Cell(column, top, bottom, text) for top, bottom, text in rows]
    return cells


def profiles(constellations=None, **columns):
    result = convert(block(**columns), constellations or {})
    assert result.errors == []
    return result.profiles


def only(constellations=None, **columns):
    [profile] = profiles(constellations, **columns)
    return profile


def test_one_build():
    p = only()

    assert (p.character, p.build) == ("가상 캐릭터", "온필드 딜러 (절연4)")
    assert (p.primary_sets, p.fallback_sets) == (["절연의 기치"], [])
    assert p.mains == {"sands": ["er_", "atk_"], "goblet": ["electric_dmg_", "atk_"], "circlet": ["cr_", "cd_"]}
    assert p.weights == {"cr_": 1, "cd_": 1, "atk_": 1, "em": 0.5}


# ---- 세트 표기


@pytest.mark.parametrize(
    "text, primary, fallback",
    [
        ("그림자 4세트 *(푸리나 필수)", ["그림자 사냥꾼"], []),
        ("천암 2세트 + 감로 2세트 [세팅 기준]", ["견고한 천암", "감로빛 꽃바다"], []),
        ("창백 2세트 + 피에 물든 기사도 2세트", ["창백의 화염", "피에 물든 기사도"], []),
        ("HP 20% 2세트 중 택 2/2세트", [], ["감로빛 꽃바다", "견고한 천암"]),
        ("껍데기 2 + HP 20% 2세트 중 택 2/2세트", ["풍요로운 꿈의 껍데기"], ["감로빛 꽃바다", "견고한 천암"]),
        (
            "물원피 15% 2세트 / HP 20% 2세트 / \n 왕실 2세트 중 택 2/2세트\n (물원피 15% : 몰락, 님프)",
            [],
            ["감로빛 꽃바다", "견고한 천암", "님프의 꿈", "몰락한 마음", "옛 왕실의 의식"],
        ),
    ],
)
def test_set_notation(text, primary, fallback):
    p = only(H=text)

    assert sorted(p.primary_sets) == sorted(primary)
    assert sorted(p.fallback_sets) == fallback


def test_set_that_is_both_kinds_stays_primary():
    p = only(H=[(1, 6, "천암 4세트"), (7, 12, "HP 20% 2세트 중 택 2/2세트")])

    assert (p.primary_sets, p.fallback_sets) == (["견고한 천암"], ["감로빛 꽃바다"])


# ---- 빌드 나누기


def test_labelled_builds_take_their_own_values():
    dealer, healer = profiles(
        G=[(1, 6, "A) 온필드 딜러"), (7, 12, "B) 힐러\n청록 요원")],
        H=[(1, 4, "A) 1) 절연 4세트"), (5, 8, "A,B) 천암 4세트"), (9, 12, "B) 2) 교관 4세트")],
        L=[(1, 6, "A) 공%"), (7, 12, "B) 원충\nHP%")],
        M=[(1, 6, "A) 번원피"), (7, 12, "B) HP%")],
        N=[(1, 6, "A) 치확 / 치피"), (7, 12, "B) 치유")],
        O=[(1, 6, "A) 치확 / 치피 / 공%"), (7, 12, "B) HP% / 원충")],
        T=[(1, 6, "A) 공:2000"), (7, 12, "B) HP:30000")],
    )

    assert dealer.primary_sets == ["절연의 기치", "견고한 천암"]
    assert dealer.weights == {"cr_": 1, "cd_": 1, "atk_": 1}
    assert healer.build == "힐러 (천암4, 교관4)"
    assert healer.mains == {"sands": ["er_", "hp_"], "goblet": ["hp_"], "circlet": ["heal_"]}
    assert healer.weights == {"hp_": 1, "er_": 0.5}


def test_label_inside_a_cell_lasts_until_the_next_label():
    a, b = profiles(
        G=[(1, 6, "A) 물리 딜러"), (7, 12, "B) 얼음 딜러")],
        M="공% [세팅 기준]\n A) 물리피증\n B) 얼원피",
        O="치확 / 치피 / 공% / B) 원마 / A,C) 원충",
    )

    assert (a.mains["goblet"], b.mains["goblet"]) == (["atk_", "phys_dmg_"], ["atk_", "ice_dmg_"])
    assert ("er_" in a.weights, "em" in a.weights) == (True, False)
    assert ("er_" in b.weights, "em" in b.weights) == (False, True)


def test_first_build_without_a_label():
    dealer, shield = profiles(
        G=[(1, 6, "온필드 딜러"), (7, 12, "A) 보호막 서포터")],
        H=[(1, 6, "절연 4세트"), (7, 12, "A) 천암 4세트")],
    )

    assert (dealer.primary_sets, shield.primary_sets) == (["절연의 기치"], ["견고한 천암"])
    assert dealer.mains == shield.mains  # 라벨 없이 전체에 병합된 칸은 모두에 적용된다


def test_variants_share_a_role():
    attack, mastery = profiles(
        L="원충",
        M=[(1, 6, "가) 공%"), (7, 12, "나) 원마")],
        O=[(1, 6, "가) 치확 / 치피 / 공%"), (7, 12, "나) 원마 / 원충")],
        T=[(1, 6, "가) 공:1700"), (7, 12, "나) 원마:600")],
    )

    assert (attack.mains["goblet"], mastery.mains["goblet"]) == (["atk_"], ["em"])
    assert (attack.weights["cr_"], mastery.weights) == (1, {"em": 1, "er_": 0.5})
    assert attack.build == "온필드 딜러 (절연4, 공% 성배)"
    assert mastery.build == "온필드 딜러 (절연4, 원마 성배)"


def test_labels_are_ignored_when_the_role_has_none():
    assert only(H="A,B) 메아리숲 4세트 [세팅 기준]").primary_sets == ["메아리숲의 야화"]


# ---- 조건


def test_constellation_conditions():
    columns = {
        "H": [(1, 6, "천암 4세트"), (7, 12, "교관 4세트 *(6돌)")],
        "N": "HP%\n치유 *(4돌 이후)",
        "O": "HP% / 원충 *(6돌)",
        "T": "HP:30000",
    }
    base, full = only(**columns), only({"가상 캐릭터": 6}, **columns)

    assert (base.primary_sets, base.mains["circlet"], base.weights) == (["견고한 천암"], ["hp_"], {"hp_": 1})
    assert full.primary_sets == ["견고한 천암", "교관"]
    assert (full.mains["circlet"], full.weights) == (["hp_", "heal_"], {"hp_": 1, "er_": 0.5})


def test_build_that_needs_constellations_is_left_out():
    G = [(1, 6, "온필드 딜러"), (7, 12, "A) 방깎 서포터 *(2돌 이후)")]

    assert [p.build for p in profiles(G=G)] == ["온필드 딜러 (절연4)"]
    assert len(profiles({"가상 캐릭터": 2}, G=G)) == 2
    assert convert(block(G=G), {}).excluded == ["가상 캐릭터: 방깎 서포터 (2돌 이후)"]


def test_role_line_that_needs_constellations_is_skipped():
    assert only(G="파티 힐러 *(6돌)\n서포터").build == "서포터 (절연4)"


# ---- 가중치 (JUDGING.md 4.3의 예시)


@pytest.mark.parametrize(
    "subs, scale, want",
    [
        ("HP% / HP / 원마 / 원충", "HP:70647", {"hp_": 1, "hp": 0.5, "em": 0.5, "er_": 0.5}),
        ("치확 / 치피 / 방% / 원충 / 원마", "방:2400", {"cr_": 1, "cd_": 1, "def_": 1, "er_": 0.5, "em": 0.5}),
        ("치확 / 치피 / 원충 / 공%", "공:1900", {"cr_": 1, "cd_": 1, "er_": 1, "atk_": 1}),  # 순서 승격
        ("치확 / 치피 / 원마 / 공%", "공:1600 원마:200", {"cr_": 1, "cd_": 1, "em": 1, "atk_": 1}),  # 복합 계수
        ("HP% / 원충 / 치확 *(페보)", "HP:30000", {"hp_": 1, "er_": 0.5, "cr_": 0.5}),
        ("치확 *(페보) / 원충 / 공%", "공:1900", {"cr_": 0.5, "er_": 1, "atk_": 1}),  # 조건이 붙으면 승격하지 않는다
        ("치확 / 치피 / 공% / 원마 *(증발/융해)", "공:1900", {"cr_": 1, "cd_": 1, "atk_": 1, "em": 0.5}),
        ("원충 / 치확 *(페보)", "공:1900", {"er_": 0.5, "cr_": 0.5}),  # 주 스탯이 목록에 없으면 승격하지 않는다
    ],
)
def test_weights(subs, scale, want):
    assert only(O=subs, T=scale).weights == want


def test_promotion_is_reported():
    assert convert(block(O="치확 / 치피 / 원충 / 공%"), {}).promoted == ["가상 캐릭터 · 온필드 딜러 (절연4): 원충"]


@pytest.mark.parametrize(
    "subs, goblet, want",
    [
        ("원충 / 치확 / 치피 / 공%", "번원피", {"er_": 1, "cr_": 1, "cd_": 1, "atk_": 1}),  # 부옵션에서
        ("원충 / 치확 *(페보)", "방%", {"er_": 0.5, "cr_": 0.5}),  # 주옵션에서. 부옵션 목록에 방%가 없어 승격은 없다
    ],
)
def test_missing_scale_stat_is_taken_from_the_options(subs, goblet, want):
    result = convert(block(O=subs, M=goblet, T="-"), {})

    assert result.profiles[0].weights == want
    assert result.warnings and "유효 스탯" in result.warnings[0]


# ---- 실패는 숨기지 않는다


@pytest.mark.parametrize(
    "column, text", [("H", "새로운 4세트"), ("H", "공 99% 2세트 중 택 2/2세트"), ("O", "치확 / 행운"), ("L", "불원피")]
)
def test_unknown_notation_is_an_error(column, text):
    errors = convert(block(**{column: text}), {}).errors

    assert len(errors) == 1 and "가상 캐릭터" in errors[0]


@pytest.mark.parametrize("column", ["G", "H", "L", "O"])
def test_missing_column_is_an_error(column):
    """병합 범위를 잘못 읽으면 칸이 비어 보인다."""
    cells = [c for c in block() if c.column != column]

    errors = convert(cells, {}).errors
    assert len(errors) == 1 and f"{column}열" in errors[0]


def test_empty_sheet_is_an_error():
    assert convert([Cell("A", 1, 1, "캐릭터")], {}).errors


# ---- XLSX 읽기


def test_read_xlsx():
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(
            "xl/sharedStrings.xml",
            f"<sst {main}><si><t>가상\r\n#밤혼</t></si><si><r><t>치확 </t></r><r><t>/ 치피</t></r></si></sst>",
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet {main}><sheetData><row r="13"><c r="B13" t="s"><v>0</v></c><c r="O13" t="s"><v>1</v></c>'
            '<c r="S13"><v>140</v></c><c r="T13" s="5"/></row></sheetData>'
            '<mergeCells count="2"><mergeCell ref="B13:B24"/><mergeCell ref="O13:P24"/></mergeCells></worksheet>',
        )

    assert read_xlsx(buffer.getvalue()) == [
        Cell("B", 13, 24, "가상\n#밤혼"),
        Cell("O", 13, 24, "치확 / 치피"),
        Cell("S", 13, 13, "140"),
    ]
