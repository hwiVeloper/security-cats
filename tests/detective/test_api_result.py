"""탐정냥 API — 결과·보고서·이력·형식·연결 테스트."""
import json
import os
import time

import pytest

from seccats.cats.detective import api as apimod
from seccats.cats.detective import paths
from seccats.cats.detective.api import DetectiveApi
from seccats.cats.detective.core import config as cfgmod
from seccats.cats.detective.core import history, parser
from tests.detective.conftest import FIX, kst
from tests.detective.test_api_check import Picks, local_folder, wait
from tests.detective.test_ssh_mock import server_cfg, ssh_server  # noqa: F401 (pytest 픽스처)

NOW = kst(2026, 10, 22, 9, 30)


@pytest.fixture
def done(cfg, tmp_path):
    """로컬 폴더로 한 번 점검을 마친 API."""
    cfg["general"]["local_log_format"] = "test_xff"
    cfg["general"]["save_dir"] = str(tmp_path / "out")
    cfgmod.save(cfg, paths.CONFIG_FILE)
    picks = Picks()
    opened = []
    api = DetectiveApi(dialogs=dict(picks.dialogs(), open_path=opened.append), now=lambda: NOW)
    job = api.start_check({"iocs_text": "203.0.113.45\n198.51.100.7\n198.51.100.200", "period": "custom",
                           "start_text": "2026-07-01", "end_text": "2026-10-21", "local_folder": local_folder(tmp_path)})
    assert wait(api, job["job"])["state"] == "done"
    return api, picks, opened


def test_get_result_and_ip(done):
    api, _, _ = done
    r = api.get_result("")
    assert r["ok"] and r["cards"]["iocs"] == 3 and r["unsaved"] is True and r["first_ip"] == "203.0.113.45"
    assert r["ai_enabled"] is False and r["email_enabled"] is False
    ip = api.get_ip("198.51.100.7", "", "404")
    assert ip["ok"] and len(ip["logs"]) == 3
    assert api.get_result("nope")["ok"] is True                       # 없는 서버 이름이면 빈 표
    assert api.get_ip("192.0.2.250", "", "all") == {"ok": False, "error": "그 IP는 이번 점검에 없습니다."}


def test_no_result_yet(cfg):
    cfgmod.save(cfg, paths.CONFIG_FILE)
    api = DetectiveApi(dialogs=Picks().dialogs(), now=lambda: NOW)
    assert api.get_result("") == {"ok": False, "error": "점검 결과가 없습니다."}


def test_save_report_html_and_xlsx_logs_audit(done, tmp_path):
    api, picks, opened = done
    picks["save"] = str(tmp_path / "out" / "r.html")
    p = api.pick_report_path()
    assert p == {"ok": True, "path": picks["save"]}
    r = api.save_report(p["path"])
    assert r["ok"] and r["kind"] == "html" and os.path.exists(r["path"])
    assert api.get_state()["unsaved"] is False
    r = api.save_report(str(tmp_path / "out" / "r.xlsx"))
    assert r["kind"] == "xlsx" and os.path.exists(r["path"])
    audit = (tmp_path / "logs" / "audit.log").read_text(encoding="utf-8")
    assert audit.count('"action": "save"') == 2
    assert api.open_path(r["path"], True)["ok"] and opened == [str(tmp_path / "out")]
    picks["save"] = None
    assert api.pick_report_path() == {"ok": False, "path": None}


def test_save_report_permission_error_message(done, monkeypatch, tmp_path):
    api, _, _ = done

    def deny(*a, **k):
        raise PermissionError("locked")
    monkeypatch.setattr(apimod.report, "save", deny)
    assert api.save_report(str(tmp_path / "r.xlsx")) == {
        "ok": False, "error": "파일을 저장할 수 없습니다. 같은 파일이 엑셀에서 열려 있으면 닫고 다시 시도하세요."}


def test_copy_logs_tsv_and_reply_text(done):
    api, _, _ = done
    c = api.copy_logs("203.0.113.45", "", "all")
    assert c["ok"] and c["count"] == 3 and c["text"].startswith("203.0.113.45\t")
    assert api.copy_logs("", "", "all") == {"ok": False, "error": "먼저 IP를 고르세요."}
    assert api.reply_text()["text"]


def test_parse_errors(done):
    api, _, _ = done
    p = api.parse_errors()
    assert p["ok"] and p["rows"] and p["title"] == "읽지 못한 줄"


def test_review_save_and_delete(done):
    api, _, _ = done
    rows = api.list_history("")
    assert rows["ok"] and len(rows["rows"]) == 1
    cid = rows["rows"][0]["id"]
    assert api.get_history(cid)["title"] == "IP 3개 점검"
    assert api.save_review(cid, "조치 필요", "차단 요청") == {"ok": True, "message": "검토 내용을 저장했습니다."}
    assert history.get(cid)["review"] == "조치 필요" and history.get(cid)["memo"] == "차단 요청"
    assert api.save_review(cid, "아무거나", "")["ok"] is False
    assert api.delete_history(cid)["ok"] and api.list_history("")["rows"] == []
    assert api.get_history(cid) == {"ok": False, "error": "점검 이력을 찾을 수 없습니다."}


def test_signature_info(done):
    api, _, _ = done
    assert api.signature_info("rules/signatures.json")["count"] > 0
    assert api.signature_info("nope.json")["error"].startswith("시그니처 파일을 읽을 수 없습니다: ")


def test_try_format_one_line_matches(done):  # test_gui_settings.test_format_dialog_adds_new_format
    api, _, _ = done
    key, _, fmt = parser.EXAMPLES[0]
    sample = open(os.path.join(FIX, "access_sample.log"), encoding="utf-8").readline()
    r = api.try_format('%h %l %u %t "%r" %s %b "%{Referer}i" "%{User-Agent}i" "%{X-Forwarded-For}i"', sample)
    assert r["ok"] and r["line"].startswith("✔ 1/1줄 일치 · 예: IP=") and r["level"] == "ok"
    assert api.try_format("%t %s", sample)["line"].startswith("형식 오류: ")   # IP 칸이 없음
    assert api.try_format("%h", "")["line"] == "샘플 줄을 넣으세요."
    assert api.format_help()["examples"][0]["name"] == key


def test_auto_format_no_match_message(done):
    api, _, _ = done
    assert api.auto_format("이건 로그가 아닙니다", {})["error"] == (
        "✖ 맞는 기본 형식이 없습니다. [예시 넣기]에서 비슷한 형식을 고른 뒤 고쳐 보세요.")
    line = open(os.path.join(FIX, "access_sample.log"), encoding="utf-8").readline()
    r = api.auto_format(line, {})
    assert r["ok"] and "%h" in r["pattern"] and r["line"].startswith(("✔", "△"))


def test_connection_test_auth_failure_marks_password(done, monkeypatch):
    api, _, _ = done
    cfg = cfgmod.load(paths.CONFIG_FILE)
    cfg["servers"] = [dict(cfgmod.SERVER_DEFAULTS, name="web01", host="10.0.0.1", user="me")]
    cfgmod.save(cfg, paths.CONFIG_FILE)
    api.set_passwords({"me@10.0.0.1:22": "bad"})

    def fake(on_event, cancel, on_unknown_host, servers, main, cfg=None):
        pw = main.pw_for(servers[0], cfg)
        main.mark_auth_failed(servers[0], pw, cfg)
        return [{"name": "web01", "host": "10.0.0.1", "ok": False, "auth_failed": True,
                 "text": "✖ 인증 실패 · 새 비밀번호를 입력할 때까지 이 계정으로 다시 접속하지 않습니다"}]
    monkeypatch.setattr(apimod.conntest, "run_connection_test", fake)
    st = wait(api, api.start_connection_test(["web01"])["job"])
    assert st["state"] == "done" and st["value"][0]["ok"] is False and st["value"][0]["auth_failed"]
    assert [i["key"] for i in api.missing_passwords(["web01"])["items"]] == ["me@10.0.0.1:22"]


def test_connection_test_needs_host_and_user(done):
    api, _, _ = done
    draft = api.get_state()["config"]
    draft["servers"] = [dict(cfgmod.SERVER_DEFAULTS, name="new", host="", user="")]
    assert api.start_connection_test(["new"], draft) == {"ok": False, "error": "SSH 주소와 계정을 먼저 입력하세요."}


def test_ssh_check_end_to_end_through_api(cfg, ssh_server, tmp_path):  # noqa: F811
    """가짜 SSH 서버로 점검 전체 흐름: 호스트 키 질문 → 진행 → 결과 → 보고서 → 이력 (스펙 9절 4단계 완료 기준)."""
    port, commands = ssh_server
    cfg["ssh"].update(user="logviewer", known_hosts=str(tmp_path / "known_hosts"))
    cfg["servers"] = [server_cfg(port)]
    cfgmod.save(cfg, paths.CONFIG_FILE)
    picks = Picks()
    api = DetectiveApi(dialogs=picks.dialogs(), now=lambda: NOW)
    assert [i["key"] for i in api.missing_passwords(["web01"])["items"]] == [f"logviewer@127.0.0.1:{port}"]
    api.set_passwords({f"logviewer@127.0.0.1:{port}": "pw"})
    job = api.start_check({"iocs_text": "203.0.113.45\n198.51.100.7", "period": "custom", "start_text": "2026-09-30",
                           "end_text": "2026-10-06", "servers": ["web01"], "local_folder": ""})["job"]
    prompt = None
    for _ in range(1000):
        st = api.get_job(job)
        if st["prompt"] or st["state"] != "running":
            prompt = st["prompt"]
            break
        time.sleep(0.01)
    assert prompt and prompt["server"] == "web01" and prompt["fingerprint"].startswith("SHA256:")
    api.answer_hostkey(job, prompt["id"], True)
    st = wait(api, job, timeout=30)
    assert st["state"] == "done" and st["value"]["failed"] == [], st
    assert (tmp_path / "known_hosts").exists()
    res = api.get_result("")
    assert next(r for r in res["rows"] if r["ip"] == "203.0.113.45")["grade"] == "CRITICAL"
    saved = api.save_report(str(tmp_path / "r.html"))
    assert saved["ok"] and "203.0.113.45" in open(saved["path"], encoding="utf-8").read()
    assert len(api.list_history("")["rows"]) == 1
    assert json.loads((tmp_path / "logs" / "audit.log").read_text(encoding="utf-8").splitlines()[0])["action"] == "check"
