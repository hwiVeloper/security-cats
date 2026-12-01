import dataclasses

from seccats.cats import CATS
from seccats.cats.sleepy.briefing import sleepy_briefing
from seccats.cats.sleepy.config import save_config
from seccats.cats.sleepy.models import ApiResult, AppConfig, Note, Reliability, Status
from seccats.cats.sleepy.store import save_result
from seccats.contract import CatContext
from tests.sleepy.test_api import app_config
from tests.sleepy.test_store import make_result

SVC = "라운드페이 API"


def setup(tmp_path, result=None, services=None, notes=None):
    """메모는 napi 처럼 설정(서비스의 notes)에 두고, 브리핑이 결과에 덧입힌다."""
    data = tmp_path / "sleepy"
    data.mkdir()
    cfg = app_config()
    if services is not None:
        cfg = AppConfig(services=[dataclasses.replace(cfg.services[0], name=n, notes=dict(notes or {}))
                                  for n in services])
    save_config(cfg, data / "config.yaml")
    if result is not None:
        save_result(result, data / "results")
    return CatContext(data_dir=data, servers=[])


def with_apis(*extra, reliability=Reliability("ok", 400, [])):
    r = make_result(SVC)
    return dataclasses.replace(r, apis=[*r.apis, *extra], reliability=reliability)


def api(path, status, note=None):
    return ApiResult("GET", path, status, 3, "20261101", "20261110", {"2xx": 3}, {"WAS-01": 3}, True, note=note)


def test_sleeptalk_without_note_is_warn(tmp_path):
    r = with_apis(api("/t1", Status.SLEEPTALK), api("/t2", Status.SLEEPTALK), api("/t3", Status.SLEEPTALK))
    ctx = setup(tmp_path, r, [SVC], notes={"GET /t3": Note("유지", "홍", "2026-11-01")})
    items = [i for i in sleepy_briefing(ctx) if i.title.startswith("잠꼬대")]
    assert [(i.level, i.title, i.detail) for i in items] == [
        ("warn", "잠꼬대 2개", "deprecated 인데 아직 호출되는 API가 있어요")]


def test_ghost_is_warn(tmp_path):
    items = sleepy_briefing(setup(tmp_path, with_apis(), [SVC]))  # make_result 에 유령 1개
    assert [(i.level, i.title, i.detail) for i in items] == [
        ("warn", "유령 1개", "명세에 없는데 호출되는 API가 있어요")]


def test_low_reliability_is_review_with_first_reason(tmp_path):
    r = with_apis(reliability=Reliability("low", 40, ["WAS-02 스캔 실패: x", "둘째"]))
    items = sleepy_briefing(setup(tmp_path, r, [SVC]))
    assert ("review", "결과를 그대로 믿기 어려워요", "WAS-02 스캔 실패: x") in [(i.level, i.title, i.detail) for i in items]

def test_low_reliability_without_reason(tmp_path):
    r = with_apis(reliability=Reliability("low", 40, []))
    items = sleepy_briefing(setup(tmp_path, r, [SVC]))
    assert ("review", "결과를 그대로 믿기 어려워요", "수집이 다 되지 않았어요") in [(i.level, i.title, i.detail) for i in items]


def test_source_and_target(tmp_path):
    item = sleepy_briefing(setup(tmp_path, with_apis(), [SVC]))[0]
    assert item.cat == "sleepy"
    assert item.source == "라운드페이 API · 11/19 스캔"
    assert item.target == "service/라운드페이 API"


def test_service_without_result_is_skipped(tmp_path):
    assert sleepy_briefing(setup(tmp_path, None, [SVC, "다른 API"])) == []


def test_broken_result_file_is_skipped(tmp_path):
    ctx = setup(tmp_path, with_apis(), [SVC, "깨진 API"])
    (ctx.data_dir / "results" / "깨진 API.json").write_text("{not json", encoding="utf-8")
    assert [i.title for i in sleepy_briefing(ctx)] == ["유령 1개"]


def test_legacy_offer_when_no_config(tmp_path, monkeypatch):
    src = tmp_path / "napi"
    src.mkdir()
    (src / "napi-config.yaml").write_text("services: []\n", encoding="utf-8")
    monkeypatch.setenv("NAPI_HOME", str(src))
    data = tmp_path / "sleepy"
    data.mkdir()
    items = sleepy_briefing(CatContext(data_dir=data, servers=[]))
    assert [(i.level, i.title, i.detail, i.source, i.target) for i in items] == [
        ("review", "예전 napi 설정이 있어요", "냅냥으로 가져올 수 있어요", "napi", "import")]


def test_no_config_no_legacy_is_quiet(tmp_path, monkeypatch):
    monkeypatch.setenv("NAPI_HOME", str(tmp_path / "없음"))
    data = tmp_path / "sleepy"
    data.mkdir()
    assert sleepy_briefing(CatContext(data_dir=data, servers=[])) == []


def test_registered_cat_uses_sleepy_briefing():
    assert CATS[0].id == "sleepy" and CATS[0].briefing is sleepy_briefing
