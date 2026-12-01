from pathlib import Path

from seccats.cats import CATS
from seccats.contract import BriefItem, CatContext, CatInfo, collect_briefing, home_summary


def cat(cid, name, items=None, error=None):
    def briefing(ctx):
        if error:
            raise error
        return [BriefItem(cat=cid, **it) for it in (items or [])]
    return CatInfo(cid, name, "역할", "old.exe", briefing)


def ctx_for(c):
    return CatContext(data_dir=Path("."), servers=[])


def it(level, title):
    return dict(level=level, title=title, detail="d", source="s")


def test_sorts_by_level_then_cat_order():
    a = cat("a", "가냥", [it("review", "a-review"), it("warn", "a-warn")])
    b = cat("b", "나냥", [it("action", "b-action"), it("warn", "b-warn")])
    home = collect_briefing([a, b], ctx_for)
    assert [i.title for i in home.items] == ["b-action", "a-warn", "b-warn", "a-review"]


def test_badges_count_per_level_and_include_quiet_cats():
    a = cat("a", "가냥", [it("warn", "1"), it("warn", "2"), it("review", "3")])
    quiet = cat("q", "조용냥")
    home = collect_briefing([a, quiet], ctx_for)
    assert home.badges == {"a": {"action": 0, "warn": 2, "review": 1},
                           "q": {"action": 0, "warn": 0, "review": 0}}


def test_failing_cat_becomes_review_item():
    a = cat("a", "가냥", error=RuntimeError("boom"))
    b = cat("b", "나냥", [it("warn", "b-warn")])
    home = collect_briefing([a, b], ctx_for)
    assert [(i.cat, i.level, i.title) for i in home.items] == [
        ("b", "warn", "b-warn"), ("a", "review", "브리핑을 읽지 못했어요")]
    failed = home.items[1]
    assert failed.detail == "RuntimeError" and failed.source == "가냥"


def test_unknown_level_becomes_review():
    home = collect_briefing([cat("a", "가냥", [it("urgent", "x")])], ctx_for)
    assert home.items[0].level == "review"


def test_home_summary_texts():
    a = cat("a", "탐정냥")
    assert home_summary([], [a]) == "지금은 확인할 게 없어요. 고양이들이 조용히 지키고 있어요."
    items = [BriefItem("a", "action", "조치 필요", "d", "s"), BriefItem("a", "review", "검토 전 2건", "d", "s")]
    assert home_summary(items, [a]) == "확인할 게 2건 있어요. 가장 급한 것부터 볼게요: 탐정냥 · 조치 필요"


def test_registered_cats(tmp_path, monkeypatch):
    monkeypatch.setenv("NAPI_HOME", str(tmp_path / "no-napi"))  # 이 PC 의 실제 예전 napi 데이터를 보지 않게
    assert [c.id for c in CATS] == ["sleepy", "detective"]
    assert [c.name for c in CATS] == ["냅냥", "탐정냥"]
    assert [c.legacy for c in CATS] == ["napi.exe", "iptrace.exe"]
    assert [c.briefing(CatContext(tmp_path, [])) for c in CATS] == [[], []]


def test_cat_returning_bad_items_becomes_review_item():
    bad = CatInfo("a", "가냥", "역할", "old.exe", lambda ctx: [{"level": "warn"}])
    b = cat("b", "나냥", [it("warn", "b-warn")])
    home = collect_briefing([bad, b], ctx_for)
    assert [(i.cat, i.title) for i in home.items] == [("b", "b-warn"), ("a", "브리핑을 읽지 못했어요")]
    assert home.items[1].detail == "TypeError"
