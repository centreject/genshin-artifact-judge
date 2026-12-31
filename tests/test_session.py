"""한 번 켜 둔 동안 본 성유물의 기록."""

import dataclasses

from test_labels import LABELS, to_artifact

from gaj.judge import Judgement, Verdict
from gaj.parse import Stat, Sub
from gaj.session import Session

ONE, TWO, THREE, FOUR = (
    dataclasses.replace(a, locked=False, starred=False) for a in map(to_artifact, LABELS[:4])
)


def judged(verdict, action="잠금 필요"):
    return Judgement(verdict, action, [])


def names(session):
    return [artifact.name for artifact, _ in session.todo()]


def test_unlocked_artifacts_are_listed_with_priority_first():
    session = Session()
    session.add(ONE, judged(Verdict.HOLD))
    session.add(TWO, judged(Verdict.UPGRADE))
    session.add(THREE, judged(Verdict.KEEP, "별표 필요"))
    session.add(FOUR, judged(Verdict.PRIORITY))

    assert [j.verdict for _, j in session.todo()] == [Verdict.PRIORITY, Verdict.KEEP, Verdict.UPGRADE, Verdict.HOLD]


def test_same_verdicts_stay_in_the_order_they_were_seen():
    """가방에서 다시 찾기 쉽게 본 순서를 지킨다. 다시 봐도 순서는 그대로다."""
    session = Session()
    for artifact in (THREE, ONE, FOUR, THREE):
        session.add(artifact, judged(Verdict.UPGRADE))

    assert names(session) == [THREE.name, ONE.name, FOUR.name]


def test_locked_junk_comes_last():
    """기준이나 보유 캐릭터를 바꾸면 잠가 둔 것이 폐기로 바뀐다. 잠금을 풀 것도 알려 준다."""
    session = Session()
    session.add(dataclasses.replace(ONE, locked=True), judged(Verdict.DISCARD, "잠금 해제 필요"))
    session.add(TWO, judged(Verdict.HOLD))
    session.add(THREE, judged(Verdict.UPGRADE))

    assert names(session) == [THREE.name, TWO.name, ONE.name]


def test_locking_takes_it_off_the_list():
    session = Session()
    session.add(ONE, judged(Verdict.UPGRADE))
    session.add(dataclasses.replace(ONE, locked=True), judged(Verdict.UPGRADE, "OK"))

    assert session.todo() == []


def test_unlocking_puts_it_back():
    session = Session()
    session.add(dataclasses.replace(ONE, locked=True), judged(Verdict.UPGRADE, "OK"))
    session.add(ONE, judged(Verdict.UPGRADE))

    assert names(session) == [ONE.name]


def test_nothing_to_lock_is_not_listed():
    session = Session()
    session.add(ONE, judged(Verdict.DISCARD, "OK"))
    session.add(TWO, judged(Verdict.KEEP, "OK"))  # 누군가 끼고 있어 그대로 두는 것
    session.add(dataclasses.replace(THREE, locked=True), judged(Verdict.KEEP, "별표 필요"))  # 이미 잠겨 분해되지 않는다

    assert session.todo() == []


def grown(artifact, level, **values):
    """강화한 뒤의 모습. 활성화 대기 줄은 열리고, 적은 부옵션은 수치가 오른다."""
    subs = [Sub(s.key, values.get(s.key, s.value), active=True) for s in artifact.subs]
    return dataclasses.replace(artifact, level=level, subs=subs)


def test_enhanced_artifact_replaces_its_old_record():
    """강화하고 나면 강화 전의 성유물은 더 없다. 목록에 남겨 두면 가방에서 찾을 수 없다."""
    session = Session()
    session.add(TWO, judged(Verdict.UPGRADE))
    session.add(grown(TWO, 8, atk_=11.1), judged(Verdict.UPGRADE))

    assert len(session) == 1
    assert [a.level for a, _ in session.todo()] == [8]


def test_other_artifacts_of_the_same_piece_are_kept():
    """이름이 같아도 부옵션의 종류나 순서가 다르거나 수치가 더 낮으면 다른 성유물이다."""
    others = [
        dataclasses.replace(grown(TWO, 8), subs=grown(TWO, 8).subs[::-1]),
        grown(TWO, 8, atk=16),
        dataclasses.replace(TWO, main=Stat("em", 28)),
    ]
    session = Session()
    for artifact in (TWO, *others):
        session.add(artifact, judged(Verdict.UPGRADE))

    assert len(session) == 4


def test_same_artifact_is_counted_once_even_after_it_is_equipped():
    session = Session()
    session.add(ONE, judged(Verdict.UPGRADE))
    session.add(dataclasses.replace(ONE, equipped=not ONE.equipped, starred=True), judged(Verdict.UPGRADE))

    assert len(session) == 1


def test_changed_settings_judge_everything_seen_again():
    session = Session()
    for artifact in (ONE, TWO):
        session.add(artifact, judged(Verdict.DISCARD, "OK"))

    session.judge_again(lambda a: judged(Verdict.UPGRADE) if a is TWO else judged(Verdict.DISCARD, "OK"))

    assert names(session) == [TWO.name]
