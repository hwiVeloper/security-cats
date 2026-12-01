"""로그 점검 화면의 문구·판단 (iptrace main_window 의 validate·refresh_start_state·update_period·on_event)."""
import os
from datetime import timedelta

from seccats.cats.detective import views
from seccats.cats.detective.core import engine, ioc
from seccats.cats.detective.core.engine import Event
from seccats.cats.detective.core.models import CheckRequest, CheckResult, ServerStatus
from tests.detective.conftest import kst

NOW = kst(2026, 10, 22, 9, 30)
OWN = ["10.0.0.0/8"]


def _view(text, include_private=False, selected=1, total=1, local=(), folder=""):
    res = ioc.parse_text(text, OWN, include_private=include_private)
    return views.ioc_view(res, include_private, selected, total, list(local), folder)


def test_hint_order():  # test_gui_settings.test_start_button_explains_why_disabled
    assert _view("")["hint"] == "침해의심 IP를 입력하세요."
    assert _view("10.1.1.1\n192.168.0.5")["hint"] == (
        "IP 2개가 모두 사설·자사 대역이라 제외됨\n→ 점검하려면 '사설·자사 대역 IP도 점검'을 켜세요")
    assert _view("10.1.1.1\n192.168.0.5", include_private=True)["hint"] == ""
    assert _view("bad1")["hint"] == "점검할 IP가 없습니다. IP 형식을 확인하세요."
    assert _view("not-an-ip")["hint"] == "침해의심 IP를 입력하세요."   # IP 처럼 보이지 않는 글은 무시된다
    assert _view("203.0.113.45", selected=0, total=2)["hint"] == "대상 서버를 하나 이상 선택하세요."
    assert _view("203.0.113.45", selected=0, total=0)["hint"] == "[서버 설정] 탭에서 서버를 먼저 추가하세요."
    assert _view("203.0.113.45", selected=0, total=0, local=[("local", "x/*")], folder="x")["hint"] == ""


def test_counts_and_issues():
    v = _view("203.0.113.45\n203.0.113.45\n10.1.1.1\n203.0.113.999\n198.51.100.7")
    assert (v["count"], v["dup"], v["excluded"], v["errors"], v["error_lines"]) == (2, 1, 1, 1, [4])
    kinds = [(i["line"], i["value"], i["kind"]) for i in v["issues"]]
    assert ("3", "10.1.1.1", "excluded") in kinds and ("4", "203.0.113.999", "error") in kinds
    assert next(i for i in v["issues"] if i["kind"] == "error")["reason"] == "IP 형식 오류"


def test_error_and_warning_message():
    v = _view("bad1\n203.0.113.45\nbad2")
    assert (v["message"], v["message_level"]) == ("⚠ 1번째 줄 외 1줄: IP 형식 오류 (점검에서 빠짐)", "error")
    v = _view("203.0.0.0/12")
    assert v["message"].startswith("⚠ ") and v["message_level"] == "warn"
    assert _view("203.0.113.45")["message"] == ""


def test_period_labels_and_errors():
    assert views.period_view("today", "", "", False, NOW)["label"] == "2026-10-22 00:00 ~ 지금"
    assert views.period_view("yesterday", "", "", False, NOW)["label"] == "2026-10-21 00:00 ~ 23:59"
    assert views.period_view("7", "", "", False, NOW)["label"] == "2026-10-16 ~ 2026-10-22"
    v = views.period_view("custom", "10/01", "10/03 13:00", False, NOW)
    assert v["label"] == "2026-10-01 00:00 ~ 2026-10-03 13:00" and v["ok"]
    v = views.period_view("custom", "10/01", "10/20", False, NOW)
    assert not v["ok"] and "최대 7일" in v["error"]
    assert views.period_view("custom", "10/01", "10/20", True, NOW)["ok"]     # 로컬 폴더는 제한 없음
    v = views.period_view("custom", "10/05", "10/01", False, NOW)
    assert v["error"] == "시작이 끝보다 앞이어야 합니다"
    v = views.period_view("custom", "garbage", "10/01", False, NOW)
    assert v["error"] == "날짜 형식: 2026-10-21 13:00 (시작이 끝보다 앞이어야 함)"


def test_custom_prefill_and_tidy():  # test_gui_settings.test_custom_period_prefill_tidy_and_calendar
    assert views.custom_prefill("7", NOW) == {"start_text": "2026-10-16 00:00", "end_text": "2026-10-22 23:59"}
    assert views.custom_prefill("custom", NOW) == {"start_text": None, "end_text": None}
    assert views.tidy_when("어제", False, NOW) == "2026-10-21 00:00"
    assert views.tidy_when("1021", True, NOW) == "2026-10-21 23:59"
    assert views.tidy_when("garbage", False, NOW) == "garbage"
    s, e = views.period_range("custom", "2026-10-16 00:00", "2026-10-22 23:59", False, NOW)
    assert e.second == 59 and e - s < timedelta(days=7)


def test_local_sources(tmp_path):
    assert views.local_sources(str(tmp_path / "none")) == []
    assert views.local_sources(str(tmp_path)) == [("local", os.path.join(str(tmp_path), "*"))]
    (tmp_path / "web-b").mkdir()
    (tmp_path / "web-a").mkdir()
    assert [n for n, _ in views.local_sources(str(tmp_path))] == ["web-a", "web-b"]


def test_progress_text_does_not_repeat_server_name():  # test_gui_settings.test_progress_text_does_not_repeat_server_name
    st = views.new_progress(["M-web01-api", "web02"], "IP 2개 · …")
    views.progress(Event("server_started", server="M-web01-api", files=4), st)
    assert st["servers"]["M-web01-api"]["text"] == "파일 4개 확인 중"
    views.progress(Event("file_progress", server="M-web01-api", files=4, file_index=3, file_name="a.log", matched=7), st)
    assert st["servers"]["M-web01-api"] == {"pct": 50, "text": "a.log (3/4)", "state": "run", "matched": 7}
    views.progress(Event("server_done", server="M-web01-api", message="M-web01-api 완료 · 파일 4개 · 매칭 7줄",
                         matched=7), st)
    assert st["servers"]["M-web01-api"]["text"] == "완료 · 파일 4개 · 매칭 7줄"
    views.progress(Event("server_failed", server="web02", message="접속 실패: 시간 초과"), st)
    v = views.check_progress(st, elapsed=30)
    assert v["total_pct"] == 100 and v["matched_lines"] == 7
    assert [s["state"] for s in v["servers"]] == ["done", "fail"] and v["servers"][1]["text"] == "실패: 접속 실패: 시간 초과"


def test_remaining_time_only_between_3_and_100():
    st = views.new_progress(["a", "b"], "")
    assert views.check_progress(st, 10)["remaining_sec"] is None
    views.progress(Event("file_progress", server="a", files=2, file_index=2, file_name="x"), st)
    v = views.check_progress(st, 10)
    assert v["total_pct"] == 25 and v["remaining_sec"] == 30


def test_done_view_counts_failed_and_parse_lines():
    req = CheckRequest(iocs=ioc.parse_text("203.0.113.45").entries, start=NOW - timedelta(days=1), end=NOW)
    r = CheckResult(request=req, started=NOW, finished=NOW + timedelta(seconds=75),
                    servers=[ServerStatus("web01", parse_errors=3, unparsed_matched=1),
                             ServerStatus("web02", ok=False, reason="접속 실패: 시간 초과")])
    r.summaries = engine.aggregator.summarize(req.iocs, [], 20)
    v = views.done_view(r)
    assert (v["ip_count"], v["duration"], v["parse_lines"], v["parse_in_result"]) == (1, "0:01:15", 3, 1)
    assert v["failed"] == [{"name": "web02", "reason": "접속 실패: 시간 초과"}]
