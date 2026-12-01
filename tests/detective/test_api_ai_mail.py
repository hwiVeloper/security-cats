"""탐정냥 API — AI 분석과 메일 (test_gui_settings 의 ai_button_* / email_tab_* 규칙을 옮김)."""
import base64
import inspect
import json
from datetime import datetime

import pytest
from openpyxl import load_workbook

from seccats.cats.detective import api as apimod
from seccats.cats.detective import paths
from seccats.cats.detective.api import DetectiveApi
from seccats.cats.detective.core import ai, mailer
from seccats.cats.detective.core import config as cfgmod
from tests.detective.conftest import kst
from tests.detective.test_api_check import Picks, local_folder, wait

NOW = kst(2026, 10, 22, 9, 30)
IPS = "203.0.113.45\n198.51.100.7\n198.51.100.200"


def _api(cfg, tmp_path, **ai_over):
    cfg["general"]["local_log_format"] = "test_xff"
    cfg["ai"].update({"enabled": True, "api": "openai", "url": "https://ai.foo.bar/v1", "model": "m1", **ai_over})
    cfg["email"].update(enabled=True, url="https://internal.mailapi.com", sender="sec@foo.bar;보안팀",
                        to="security@foo.bar", service_seq="S1", title_prefix="[IPtrace]")
    cfgmod.save(cfg, paths.CONFIG_FILE)
    api = DetectiveApi(dialogs=Picks().dialogs(), now=lambda: NOW)
    job = api.start_check({"iocs_text": IPS, "period": "custom", "start_text": "2026-07-01", "end_text": "2026-10-21",
                           "local_folder": local_folder(tmp_path)})
    assert wait(api, job["job"])["state"] == "done"
    return api


@pytest.fixture
def calls(monkeypatch):
    """ai.analyze 를 가짜로: 보낸 IP 를 적고 의견을 돌려준다. fail 에 넣은 IP 는 실패."""
    log = {"sent": [], "fail": {}}

    def fake(cfg_ai, key, summary, records):
        log["sent"].append((summary.ioc_key, key))
        if summary.ioc_key in log["fail"]:
            raise ai.AiError(log["fail"][summary.ioc_key])
        return ai.AiNote(ioc_key=summary.ioc_key, text=f"{summary.ioc_key} 의견", model="m1", time=datetime(2026, 10, 22),
                         lines_total=len(records), lines_sent=len(records), groups_sent=1, prompt="보낸 글")
    monkeypatch.setattr(apimod.ai, "analyze", fake)
    return log


def test_ai_needs_key_then_confirms_host_once(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    p = api.ai_prepare("203.0.113.45", False)
    assert p["ok"] and p["need_key"] is True and p["note"] is None
    assert api.set_ai_key("키") == {"ok": False, "error": "영문·숫자·기호만 입력할 수 있습니다. 한/영 키를 확인하세요."}
    assert api.set_ai_key("k-1")["ok"]
    p = api.ai_prepare("203.0.113.45", False)
    assert p["need_key"] is False and p["confirm"]["host"] == "ai.foo.bar"
    assert p["confirm"]["text"].startswith("203.0.113.45의 로그 ") and "주소: ai.foo.bar" in p["confirm"]["text"]
    api.confirm_ai_host("ai.foo.bar")
    assert api.ai_prepare("198.51.100.7", False)["confirm"] is None        # 이번 실행 동안 다시 묻지 않음


def test_ai_anthropic_without_model_is_refused(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path, api="anthropic", model="")
    assert "모델" in api.ai_prepare("203.0.113.45", False)["error"]


def test_ai_note_stored_and_not_resent(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    api.set_ai_key("k-1")
    st = wait(api, api.start_ai(["203.0.113.45"], "")["job"])
    assert st["state"] == "done" and st["value"]["received"] == 1 and calls["sent"] == [("203.0.113.45", "k-1")]
    p = api.ai_prepare("203.0.113.45", False)
    assert p["note"]["answer"] == "203.0.113.45 의견" and p["confirm"] is None
    n = api.ai_note("203.0.113.45")
    assert n["title"] == "AI 분석 · 203.0.113.45" and n["prompt"] == "보낸 글"
    assert n["sub"].startswith("참고용 분석입니다. 위험도는 규칙 판정(CRITICAL)을 따르세요.")
    assert next(r for r in api.get_result("")["rows"] if r["ip"] == "203.0.113.45")["ai"] is True
    assert api.ai_prepare("203.0.113.45", True)["note"] is None             # [다시 분석]


def test_ai_pending_only_unanalyzed_ips(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    api.set_ai_key("k-1")
    wait(api, api.start_ai(["203.0.113.45"], "")["job"])
    p = api.ai_pending("save")
    assert (p["count"], p["preview"], p["analyzed"]) == (1, ["198.51.100.7"], 1)
    assert p["message"].startswith("AI 분석을 아직 하지 않은 IP가 1개 있습니다.\n198.51.100.7\n\n저장하기 전에 AI로 분석해서 보고서에 넣을까요?")
    assert p["message"].endswith("[예] 분석한 뒤 저장    [아니요] AI 분석 없이 저장    [취소] 저장 안 함")
    assert p["mode"]["act"] == "저장"
    assert api.ai_pending("mail")["mode"]["obj"] == "첨부 보고서"


def test_ai_off_means_nothing_pending(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    c = cfgmod.load(paths.CONFIG_FILE)
    c["ai"]["enabled"] = False
    cfgmod.save(c, paths.CONFIG_FILE)
    assert api.ai_pending("save")["count"] == 0


def test_ai_stop_keeps_received(cfg, tmp_path, calls, monkeypatch):
    api = _api(cfg, tmp_path)
    api.set_ai_key("k-1")
    job_ref = {}

    orig = apimod.ai.analyze

    def stop_after_first(cfg_ai, key, summary, records):
        note = orig(cfg_ai, key, summary, records)
        api.cancel_job(job_ref["job"])
        return note
    monkeypatch.setattr(apimod.ai, "analyze", stop_after_first)
    job_ref["job"] = api.start_ai(["203.0.113.45", "198.51.100.7"], "save")["job"]
    v = wait(api, job_ref["job"])["value"]
    assert (v["received"], v["stopped"], v["kind"]) == (1, True, "stopped")
    assert v["message"].startswith("AI 분석을 중지했습니다. 2개 중 1개를 받았습니다. 받지 못한 1개 IP는 AI 내용 없이 저장합니다.")


def test_ai_failure_reports_timeout_hint(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    api.set_ai_key("k-1")
    calls["fail"]["198.51.100.7"] = "응답 시간 초과 (120초)"
    v = wait(api, api.start_ai(["203.0.113.45", "198.51.100.7"], "mail")["job"])["value"]
    assert v["kind"] == "retry" and v["missed"] == ["198.51.100.7"] and v["timeout_hint"] is True
    assert "시간 제한을 늘리세요" in v["message"] and "[아니요] 그 IP는 AI 내용 없이 보내기" in v["message"]
    assert v["none_text"] == "보내지 않았습니다. 받은 AI 분석은 남아 있습니다."


def test_ai_two_failures_first_stop(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    api.set_ai_key("k-1")
    calls["fail"].update({"203.0.113.45": "401", "198.51.100.7": "401"})
    v = wait(api, api.start_ai(["203.0.113.45", "198.51.100.7", "198.51.100.200"], "save")["job"])["value"]
    assert len(calls["sent"]) == 2 and v["received"] == 0


def test_ai_audit_has_no_content(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    api.set_ai_key("k-1")
    wait(api, api.start_ai(["203.0.113.45"], "")["job"])
    entries = [json.loads(x) for x in (tmp_path / "logs" / "audit.log").read_text(encoding="utf-8").splitlines()]
    e = next(x for x in entries if x["action"] == "ai")
    assert e["ioc"] == "203.0.113.45" and e["host"] == "ai.foo.bar" and e["ok"] is True
    assert "의견" not in json.dumps(e, ensure_ascii=False)


def test_xlsx_has_ai_sheet_after_analysis(cfg, tmp_path, calls):
    api = _api(cfg, tmp_path)
    api.set_ai_key("k-1")
    wait(api, api.start_ai(["203.0.113.45"], "")["job"])
    r = api.save_report(str(tmp_path / "r.xlsx"))
    assert "AI 분석" in load_workbook(r["path"]).sheetnames


def test_email_draft_title_and_attach_prefix(cfg, tmp_path):
    api = _api(cfg, tmp_path)
    d = api.email_draft()
    assert d["ok"] and d["to"] == "security@foo.bar" and d["title"].startswith("[IPtrace] 침해의심 IP 점검 결과 [")
    assert d["attach_name"].startswith("[IPtrace]점검결과_") and d["attach_name"].endswith(".html")
    assert d["attach_error"] == "" and d["attach_size"].endswith(("KB", "MB"))
    assert d["note"] == "AI 분석을 받지 않은 IP 2개는 AI 내용 없이 첨부됩니다."


def test_email_preview_has_attach_name(cfg, tmp_path):
    api = _api(cfg, tmp_path)
    t = api.email_preview("전할 말", "결과.html", True)["text"]
    assert "결과.html" in t and "■ 로그가 발견된 IP" in t and "전할 말" in t


@pytest.fixture
def sent(monkeypatch):
    got = []

    def fake_send(em, token, body):
        got.append((em, token, body))
        return mailer.MailResult(ord_no=body["ordNo"], res_code="0", status="O", tr_no="TR-9")
    monkeypatch.setattr(apimod.mailer, "send", fake_send)
    return got


def test_send_email_headers_html_and_masking(cfg, tmp_path, sent):
    api = _api(cfg, tmp_path)
    assert api.need_mail_token() == {"ok": True, "need": True}
    api.set_mail_token("t-1")
    form = {"to": "a@foo.bar; b@foo.bar", "cc": "", "title": "점검 결과 010-1234-5678", "memo": "확인 부탁",
            "attach": True, "attach_name": "결과:보고서"}
    st = wait(api, api.send_email(form)["job"])
    assert st["state"] == "done", st
    v = st["value"]
    assert (v["n_to"], v["attached"], v["tr_no"]) == (2, True, "TR-9")
    assert v["toast"] == "이메일을 보냈습니다 (받는 사람 2명, 보고서 첨부)."
    em, token, body = sent[0]
    assert token == "t-1"
    h = {k.lower(): v for k, v in mailer._headers(em, token).items()}
    assert h["authorization"] == "t-1" and h["appserviceseq"] == "S1" and h["apiversion"] == "1.0"
    assert "<table" in json.dumps(body, ensure_ascii=False) and "010-1234-5678" not in json.dumps(body, ensure_ascii=False)
    f = body["fileList"][0]
    assert f["fileName"] == "결과보고서.html" and base64.b64decode(f["fileData"]).startswith(b"<!doctype html")


def test_send_email_requires_to_and_title(cfg, tmp_path, sent):
    api = _api(cfg, tmp_path)
    api.set_mail_token("t-1")
    assert api.send_email({"to": "", "title": "x"})["error"] == "받는 사람을 넣으세요."
    assert api.send_email({"to": "a@foo.bar", "title": " "})["error"] == "제목을 넣으세요."


def test_send_email_audit_has_no_addresses(cfg, tmp_path, sent):
    api = _api(cfg, tmp_path)
    api.set_mail_token("t-1")
    wait(api, api.send_email({"to": "a@foo.bar", "cc": "c@foo.bar", "title": "t", "memo": "", "attach": False,
                              "attach_name": ""})["job"])
    e = [json.loads(x) for x in (tmp_path / "logs" / "audit.log").read_text(encoding="utf-8").splitlines()][-1]
    assert e["action"] == "email" and (e["to"], e["cc"], e["attached"], e["tr_no"]) == (1, 1, False, "TR-9")
    assert "foo.bar" not in json.dumps({k: v for k, v in e.items() if k != "host"})


def test_test_mail_uses_given_sender_and_to(cfg, tmp_path, sent):
    api = _api(cfg, tmp_path)
    draft = api.get_state()["config"]["email"]
    assert api.send_test_mail(draft, "", "", "t-1")["error"] == "발신자, 받는 사람을(를) 넣으세요."
    st = wait(api, api.send_test_mail(draft, "me@foo.bar;나", "you@foo.bar", "t-1")["job"])
    assert st["value"]["ok"] and st["value"]["line"].startswith("보냈습니다 (")
    em, token, body = sent[-1]
    assert (body["msgFrom"], body["msgTo"], body["title"]) == ("me@foo.bar;나", "you@foo.bar", "[IPtrace] 시험 메일")


def test_test_ai_connection_line(cfg, tmp_path, monkeypatch):
    api = _api(cfg, tmp_path)
    monkeypatch.setattr(apimod.ai, "test_connection", lambda a, k: f"연결 성공 (0.1초) · 키 {k}")
    draft = api.get_state()["config"]["ai"]
    v = wait(api, api.test_ai(draft, "k-2")["job"])["value"]
    assert v == {"ok": True, "line": "연결 성공 (0.1초) · 키 k-2"}

    def boom(a, k):
        raise ai.AiError("401 Unauthorized")
    monkeypatch.setattr(apimod.ai, "test_connection", boom)
    v = wait(api, api.test_ai(draft, "k-2")["job"])["value"]
    assert v == {"ok": False, "line": "연결 실패: 401 Unauthorized"}


CONTRACT = {
    # 상태·설정
    "get_state", "save_config", "new_server", "signature_info", "format_help", "try_format", "auto_format",
    "pick_folder", "pick_key_file", "pick_signature_file",
    # 점검
    "parse_iocs", "read_ioc_file", "period", "custom_prefill", "tidy_when", "local_folder", "missing_passwords",
    "set_passwords", "start_check", "get_job", "answer_hostkey", "cancel_job",
    # 결과·보고서
    "get_result", "get_ip", "parse_errors", "copy_logs", "reply_text", "pick_report_path", "save_report", "open_path",
    "start_connection_test",
    # AI·메일
    "ai_prepare", "set_ai_key", "confirm_ai_host", "ai_note", "ai_pending", "start_ai", "test_ai",
    "email_draft", "email_preview", "need_mail_token", "set_mail_token", "send_email", "send_test_mail",
    # 이력·가져오기
    "list_history", "get_history", "save_review", "delete_history", "import_iptrace",
}


def test_public_methods_match_contract(cfg):
    cfgmod.save(cfg, paths.CONFIG_FILE)
    api = DetectiveApi(dialogs=Picks().dialogs())
    names = {n for n in dir(api) if not n.startswith("_")}
    assert names == CONTRACT
    assert all(inspect.ismethod(getattr(api, n)) for n in names)
