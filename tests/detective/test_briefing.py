"""탐정냥 브리핑: 점검 이력의 검토 상태로 '확인할 것'을 만든다 (스펙 6절)."""
import json

from seccats.cats.detective.briefing import detective_briefing
from seccats.cats.detective.core import history
from seccats.contract import CatContext


def _check(started="2026-11-19T14:05:00", review="검토 전", memo="", danger=0, iocs=("203.0.113.45",)) -> int:
    counts = {"iocs": len(iocs), "accessed": 1, "danger": danger}
    with history.connect() as con:
        cid = con.execute(
            "INSERT INTO checks (started, iocs, servers, counts, results, review, memo) VALUES (?,?,?,?,?,?,?)",
            (started, json.dumps(list(iocs)), "[]", json.dumps(counts), "[]", review, memo)).lastrowid
    return cid


def _ctx(tmp_path):
    # conftest 가 history._db_path 를 tmp_path/data/history.db 로 바꾼다 = 탐정냥 데이터 폴더가 tmp_path
    return CatContext(data_dir=tmp_path, servers=[])


def test_no_db_means_no_items_and_no_file(tmp_path):
    assert detective_briefing(_ctx(tmp_path)) == []
    assert not (tmp_path / "data" / "history.db").exists()


def test_action_needed_review_is_action_with_memo(tmp_path):
    _check(review="조치 필요", memo="방화벽 차단 요청함\n두 번째 줄")
    [item] = detective_briefing(_ctx(tmp_path))
    assert (item.cat, item.level, item.title, item.detail) == (
        "detective", "action", "조치가 필요한 점검이에요", "방화벽 차단 요청함")


def test_action_needed_without_memo_shows_ip_count(tmp_path):
    _check(review="조치 필요", iocs=("203.0.113.45", "198.51.100.7"))
    [item] = detective_briefing(_ctx(tmp_path))
    assert item.detail == "IP 2개 점검"


def test_unreviewed_danger_is_action(tmp_path):
    _check(danger=2, iocs=("203.0.113.45", "198.51.100.7", "192.0.2.10"))
    [item] = detective_briefing(_ctx(tmp_path))
    assert (item.level, item.title, item.detail) == ("action", "위험 IP 2개가 나왔어요", "검토 전 · IP 3개 점검")


def test_other_unreviewed_grouped_as_one_review(tmp_path):
    _check(started="2026-11-18T09:00:00")
    _check(started="2026-11-19T09:00:00")
    [item] = detective_briefing(_ctx(tmp_path))
    assert (item.level, item.title, item.detail, item.source, item.target) == (
        "review", "검토 전 점검 2건", "점검 이력에서 확인 완료로 바꿔 주세요", "점검 이력", "history")


def test_confirmed_checks_disappear(tmp_path):
    cid = _check(danger=1)
    assert detective_briefing(_ctx(tmp_path))
    history.update_review(cid, "확인 완료", "")
    assert detective_briefing(_ctx(tmp_path)) == []


def test_source_and_target(tmp_path):
    _check()
    _check()
    cid = _check(review="조치 필요")
    items = detective_briefing(_ctx(tmp_path))
    act = next(i for i in items if i.level == "action")
    assert (act.source, act.target) == ("11/19 14:05 점검", f"history/{cid}")


def test_latest_first(tmp_path):
    a = _check(started="2026-11-18T09:00:00", review="조치 필요")
    b = _check(started="2026-11-19T09:00:00", review="조치 필요")
    assert [i.target for i in detective_briefing(_ctx(tmp_path))] == [f"history/{b}", f"history/{a}"]


def test_broken_db_gives_no_items(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "history.db").write_bytes(b"not a database")
    assert detective_briefing(_ctx(tmp_path)) == []


def test_registered_cat_uses_detective_briefing():
    from seccats.cats import CATS
    assert next(c for c in CATS if c.id == "detective").briefing is detective_briefing
