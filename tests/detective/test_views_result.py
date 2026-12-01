"""결과·이력 화면의 값과 문구 (iptrace main_window.build_result·fill_detail·show_parse_errors, history_page)."""
import os

import pytest

from seccats.cats.detective import views
from seccats.cats.detective.core import engine, history, ioc
from seccats.cats.detective.core.models import CheckRequest
from tests.detective.conftest import FIX, kst

LOG = os.path.join(FIX, "access_sample.log")


@pytest.fixture
def result(cfg):
    res = ioc.parse_text(open(os.path.join(FIX, "ioc_typed.list"), encoding="utf-8").read(), cfg["general"]["own_networks"])
    req = CheckRequest(iocs=res.entries, start=kst(2026, 7, 1), end=kst(2026, 10, 21, 23, 59, 59),
                       local_logs=[("web01", LOG), ("web02", LOG)], log_format="test_xff")
    r = engine.run_check(req, cfg)
    r.started = kst(2026, 10, 22, 9, 5)
    return r


def test_cards_and_rows(result, cfg):
    v = views.result_view(result, "", cfg)
    assert v["header"] == "10-22 09:05 점검 · 2026-07-01 00:00 ~ 2026-10-21 23:59 · 규칙 " + result.rule_version
    assert v["cards"] == {"iocs": 6, "accessed": 4, "with_404": 1, "with_500": 1, "danger": 1}
    row = next(r for r in v["rows"] if r["ip"] == "203.0.113.45")
    assert (row["grade"], row["requests"], row["c2xx"], row["accessed"], row["ai"]) == ("CRITICAL", 6, 6, True, False)
    none = next(r for r in v["rows"] if r["ip"] == "198.51.100.200")
    assert (none["accessed"], none["verdict"]) == (False, "조회 범위 내 미발견")
    assert v["server_names"] == ["web01", "web02"] and v["first_ip"] == "203.0.113.45"
    assert v["coverage"] == result.coverage_text()
    assert [s["state"] for s in v["servers"]] == ["부분 분석", "부분 분석"]
    assert v["servers"][0]["detail"].startswith("부분 분석 · 파일 1개")


def test_server_filter_resummarizes(result, cfg):
    v = views.result_view(result, "web01", cfg)
    assert next(r for r in v["rows"] if r["ip"] == "203.0.113.45")["requests"] == 3


def test_failed_server_chip_detail_is_short(result, cfg):
    from seccats.cats.detective.core.models import ServerStatus
    result.servers.append(ServerStatus("web03", ok=False, reason="접속 실패: " + "가" * 50))
    chip = views.result_view(result, "", cfg)["servers"][-1]
    assert chip["detail"] == "연결 실패: " + "가" * 28 and chip["ok"] is False and chip["content"].startswith("접속 실패")


def test_parse_banner_and_rows_mark_suspect_lines_red(result):  # test_parse_failure_warning_and_long_names
    v = views.result_view(result, "", None)
    assert v["parse_banner"].startswith("⚠ 해석 실패 2줄: 로그 형식과 맞지 않는 줄")
    p = views.parse_errors_view(result)
    assert (p["title"], p["heading"]) == ("읽지 못한 줄", "해석 실패: 로그 형식과 맞지 않는 줄")
    assert p["subtitle"] == "모두 2줄. 빨간 줄은 의심 IP가 든 줄입니다."
    assert p["rows"][0]["where"].startswith("access_sample.log:") and p["rows"][0]["server"] == "web01"
    assert p["copy_text"].count("\n") == 1


def test_ip_detail_head_and_status_counts(result, cfg):
    v = views.ip_view(result, "198.51.100.7", "", "all", cfg)
    assert v["head"]["grade"] == "MEDIUM" and v["head"]["servers_text"] == "web01 5건, web02 5건"
    assert v["head"]["seen_text"].startswith("관찰 ")
    assert v["status_counts"]["all"] == 10 and v["status_counts"]["404"] == 6 and v["status_counts"]["500"] == 2
    assert v["verdict"].startswith("확인 근거: ")
    v404 = views.ip_view(result, "198.51.100.7", "", "404", cfg)
    assert len(v404["logs"]) == 6 and all(x["status"] == "404" for x in v404["logs"])
    row = v404["logs"][0]
    assert row["kind"] == "c4" and row["where"].startswith("access_sample.log:") and row["line"].startswith("web01 ")
    none = views.ip_view(result, "198.51.100.200", "", "all", cfg)
    assert none["accessed"] is False and none["logs"] == []
    assert none["note"] == "조회 범위 내 미발견. 분석하지 못한 서버·구간은 위 '분석 범위'를 확인하세요."


def test_status_filter_counts_and_unparsed_kind(result, cfg):
    v = views.ip_view(result, "203.0.113.45", "", "all", cfg)
    assert v["status_counts"]["atk"] >= 1 and "unp" in v["status_counts"]
    assert all(x["kind"] in ("c2", "c3", "c4", "c5", "unp") for x in v["logs"])


def test_ip_logs_capped_at_500(cfg, tmp_path):
    log = tmp_path / "big.log"
    log.write_text("".join(f'203.0.113.45 - - [21/Oct/2026:10:00:00 +0900] "GET /a?i={i} HTTP/1.1" 200 10 "-" "ua" "-"\n'
                           for i in range(620)), encoding="utf-8")
    req = CheckRequest(iocs=ioc.parse_text("203.0.113.45").entries, start=kst(2026, 10, 1), end=kst(2026, 10, 31),
                       local_logs=[("web01", str(log))], log_format="test_xff")
    v = views.ip_view(engine.run_check(req, cfg), "203.0.113.45", "", "all", cfg)
    assert len(v["logs"]) == 500 and v["more"] == 120 and v["more_text"] == "120줄 더 있음 (전체는 보고서)"


def test_copy_logs_tsv(result, cfg):
    text, n = views.copy_logs_text(result, "203.0.113.45", "web01", "all")
    assert n == 3 and text.count("\n") == 2
    cols = text.splitlines()[0].split("\t")
    assert cols[0] == "203.0.113.45" and cols[2] == "web01" and cols[-1].startswith("access_sample.log:")


def test_history_info_line_with_ip_search(result):
    history.save_result(result, "tester")
    checks = history.list_checks("203.0.113.45")
    v = views.history_rows(checks, "203.0.113.45", history.ip_history("203.0.113.45"))
    assert v["info"].startswith("203.0.113.45: 점검 대상 1회 (최초 ") and " · 로그 발견 1회: " in v["info"]
    assert v["rows"][0]["result_text"] == "발견 4 · 위험 1" and v["rows"][0]["review"] == "검토 전"
    v = views.history_rows(history.list_checks(), "", None)
    assert v["info"] == "점검 1건 (최근 순)"
    assert views.history_rows(history.list_checks("192.0.2.250"), "192.0.2.250",
                              history.ip_history("192.0.2.250"))["info"] == "192.0.2.250: 점검 대상 0회 · 로그 발견 없음"


def test_history_detail_lines(result):
    cid = history.save_result(result, "tester")
    d = views.history_detail(history.get(cid))
    assert d["title"] == "IP 6개 점검" and d["review"] == "검토 전"
    assert d["sub"].startswith("2026-10-22 09:05:00 · 실행자 tester · 프로그램 v")
    rows = dict(d["rows"])
    assert rows["조회 IP"].startswith("203.0.113.45") and rows["분석 버전"].startswith("규칙 ")
    assert rows["결과 요약"] == "로그 발견 4개 · 조회 범위 내 미발견 2개 · 404 있음 1 · 500 있음 1 · 위험 1"
    ev = next(e for e in d["evidence"] if e["ip"] == "203.0.113.45")
    assert ev["where"].startswith("access_sample.log:") and " 외 " in ev["where"]
    assert ev["line"].startswith("203.0.113.45: ") and "원본 위치: web01 access_sample.log:" in ev["line"]
    assert d["chips"]["summary"] == "" and [c["name"] for c in d["chips"]["servers"]] == ["web01", "web02"]
