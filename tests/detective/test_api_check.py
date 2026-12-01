"""탐정냥 API — 상태·설정·점검 흐름 (pywebview.api.detective.*)."""
import inspect
import json
import shutil
import threading
import time
from datetime import timedelta

import pytest

from seccats.cats.detective import api as apimod
from seccats.cats.detective import paths
from seccats.cats.detective.api import DetectiveApi
from seccats.cats.detective.core import ai, aggregator, history
from seccats.cats.detective.core import config as cfgmod
from seccats.cats.detective.core.engine import Event
from seccats.cats.detective.core.models import CheckResult, ServerStatus
from tests.detective.conftest import FIX, kst

NOW = kst(2026, 10, 22, 9, 30)


class Picks(dict):
    """가짜 파일·폴더 창: 테스트가 고를 값을 넣어 둔다."""

    def dialogs(self):
        return {"pick_folder": lambda title: self.get("folder"),
                "open_file": lambda kind: self.get("file"),
                "save_file": lambda name, kind, directory: self.get("save")}


@pytest.fixture
def setup(cfg):
    cfg["general"]["local_log_format"] = "test_xff"
    cfg["servers"] = [dict(cfgmod.SERVER_DEFAULTS, name=n, host=f"10.0.0.{i}", user="me")
                      for i, n in enumerate(("web01", "web02"), 1)]
    cfgmod.save(cfg, paths.CONFIG_FILE)
    picks = Picks()
    return DetectiveApi(dialogs=picks.dialogs(), now=lambda: NOW), picks


def wait(api, job, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        st = api.get_job(job)
        assert st["ok"], st
        if st["state"] != "running":
            return st
        time.sleep(0.02)
    raise AssertionError(api.get_job(job))


def local_folder(tmp_path):
    d = tmp_path / "local" / "web-a"
    d.mkdir(parents=True)
    shutil.copyfile(f"{FIX}/access_sample.log", d / "access.log")
    return str(tmp_path / "local")


def test_get_state_hides_saved_secrets(setup):
    api, _ = setup
    cfg = cfgmod.load(paths.CONFIG_FILE)
    cfg["ai"]["key_saved"] = ai.protect("k-1")
    cfgmod.save(cfg, paths.CONFIG_FILE)
    st = api.get_state()
    assert st["ok"] and st["config"]["ai"]["key_saved"] is True and st["config"]["email"]["token_saved"] is False
    assert [s["name"] for s in st["servers"]] == ["web01", "web02"]
    assert st["rules"]["count"] > 0 and st["busy"] is None and st["has_result"] is False
    assert "k-1" not in json.dumps(st)


def test_save_config_validation_errors(setup):
    api, _ = setup
    draft = api.get_state()["config"]
    draft["email"].update(enabled=True, to="", sender="sec@foo.bar", service_seq="S1")
    r = api.save_config(draft, {})
    assert not r["ok"] and r["error"] == "저장하지 못했습니다." and any("기본 받는 사람을 넣으세요" in e for e in r["errors"])
    draft = api.get_state()["config"]
    draft["ai"].update(enabled=True, api="anthropic", model="", url="https://ai.foo.bar/v1")
    assert any("모델 이름" in e for e in api.save_config(draft, {})["errors"])
    draft["ai"].update(model="m", url="ftp://x")
    assert any("http://" in e for e in api.save_config(draft, {})["errors"])
    assert cfgmod.load(paths.CONFIG_FILE)["ai"]["enabled"] is False       # 아무것도 저장 안 됨


def test_save_config_round_trip_servers_and_logs(setup):
    # test_gui_settings.test_add_servers_and_save / test_log_paths_with_their_own_formats
    api, _ = setup
    draft = api.get_state()["config"]
    new = api.new_server(draft, "web01")
    assert new["ok"] and new["server"]["name"] == "web01-2"
    srv = dict(new["server"], user="other", logs=[{"path": "/data/webserver/APP/log/a*.log", "format": "webtob_error"},
                                                  {"path": "  ", "format": "webtob_combined"}])
    draft["servers"].insert(new["index"], srv)
    draft["ssh"]["workers"] = "3"
    r = api.save_config(draft, {"passwords": {"web01-2": "pw"}})
    assert r == {"ok": True, "message": "저장했습니다. [로그 점검] 탭에서 서버를 고를 수 있습니다."}
    saved = cfgmod.load(paths.CONFIG_FILE)
    s = cfgmod.server_by_name(saved, "web01-2")
    assert s["logs"] == [{"path": "/data/webserver/APP/log/a*.log", "format": "webtob_error"}]
    assert s["log_paths"] == ["/data/webserver/APP/log/a*.log"] and s["format"] == "webtob_error"
    assert saved["ssh"]["workers"] == 3 and "pw" not in paths.CONFIG_FILE.read_text(encoding="utf-8")
    assert api.missing_passwords(["web01-2"])["items"] == []                # 비밀번호는 메모리에


def test_save_config_keeps_saved_key_when_not_changed(setup):
    api, _ = setup
    draft = api.get_state()["config"]
    assert api.save_config(draft, {"ai_key": "k-9", "ai_save": True})["ok"]
    draft = api.get_state()["config"]                                       # key_saved 는 true 로 온다
    assert api.save_config(draft, {"ai_save": True})["ok"]
    assert ai.unprotect(cfgmod.load(paths.CONFIG_FILE)["ai"]["key_saved"]) == "k-9"


def test_parse_iocs_and_period(setup):
    api, _ = setup
    v = api.parse_iocs("203.0.113.45\n10.1.1.1", False, 2, "")
    assert v["ok"] and v["count"] == 1 and v["excluded"] == 1 and v["hint"] == ""
    assert api.period("7", "", "", "")["label"] == "2026-10-16 ~ 2026-10-22"
    assert api.custom_prefill("7")["start_text"] == "2026-10-16 00:00"
    assert api.tidy_when("어제", False)["text"] == "2026-10-21 00:00"


def test_missing_and_set_passwords(setup):
    api, _ = setup
    items = api.missing_passwords(["web01", "web02"])["items"]
    assert items == [{"key": "me@10.0.0.1:22", "label": "web01 · 계정 me"},
                     {"key": "me@10.0.0.2:22", "label": "web02 · 계정 me"}]
    assert api.set_passwords({"me@10.0.0.1:22": ""}) == {"ok": False, "error": "비밀번호를 입력하세요."}
    assert api.set_passwords({"me@10.0.0.1:22": "pw"})["ok"]
    assert [i["key"] for i in api.missing_passwords(["web01", "web02"])["items"]] == ["me@10.0.0.2:22"]


def test_local_folder_check_end_to_end(setup, tmp_path):
    api, picks = setup
    picks["folder"] = local_folder(tmp_path)
    lf = api.local_folder()
    assert lf["sources"] == ["web-a"]
    job = api.start_check({"iocs_text": "203.0.113.45\n198.51.100.7", "include_private": False, "period": "custom",
                           "start_text": "2026-07-01", "end_text": "2026-10-21", "servers": [],
                           "local_folder": lf["path"], "retry": None})
    assert job["ok"], job
    st = wait(api, job["job"])
    assert st["state"] == "done", st
    v = st["value"]
    assert (v["ip_count"], v["accessed"]) == (2, 2) and v["failed"] == [] and v["parse_lines"] == 1
    assert st["progress"]["servers"][0]["state"] == "done" and st["progress"]["total_pct"] == 100
    assert len(history.list_checks()) == 1
    s = api.get_state()
    assert s["has_result"] and s["unsaved"] and s["busy"] is None


def test_start_check_errors(setup):
    api, _ = setup
    form = {"iocs_text": "", "period": "7", "servers": ["web01"], "local_folder": "", "retry": None}
    assert api.start_check(form) == {"ok": False, "error": "점검할 IP가 없습니다."}
    form["iocs_text"] = "203.0.113.45"
    assert api.start_check(dict(form, period="9"))["error"].startswith("조회 기간은 최대 7일입니다")
    assert api.start_check(form) == {"ok": False, "error": "비밀번호를 입력하세요."}   # 대화상자를 거치지 않음
    assert api.start_check(dict(form, servers=["nope"]))["error"] == "설정에 없는 서버: nope"


def _fake_result(req, statuses):
    r = CheckResult(request=req, started=NOW, finished=NOW + timedelta(seconds=5), servers=statuses)
    r.summaries = aggregator.summarize(req.iocs, [], 20)
    return r


def test_auth_failure_forgets_password(setup, monkeypatch):
    api, _ = setup
    api.set_passwords({"me@10.0.0.1:22": "wrong"})

    def fake_run(req, cfg, on_event=None, cancel=None, on_unknown_host=None):
        on_event(Event("server_failed", server="web01", message="인증 실패: 비밀번호가 틀렸습니다"))
        return _fake_result(req, [ServerStatus("web01", ok=False, reason="인증 실패")])
    monkeypatch.setattr(apimod.engine, "run_check", fake_run)
    job = api.start_check({"iocs_text": "203.0.113.45", "period": "7", "servers": ["web01"], "local_folder": ""})
    assert wait(api, job["job"])["state"] == "done"
    assert [i["key"] for i in api.missing_passwords(["web01"])["items"]] == ["me@10.0.0.1:22"]
    assert "방금 인증에 실패한" in api.set_passwords({"me@10.0.0.1:22": "wrong"})["error"]


def test_retry_merges_into_same_history_row(setup, monkeypatch):
    api, _ = setup
    api.set_passwords({"me@10.0.0.1:22": "pw", "me@10.0.0.2:22": "pw"})
    calls = []

    def fake_run(req, cfg, on_event=None, cancel=None, on_unknown_host=None):
        calls.append([s["name"] for s in req.servers])
        if len(calls) == 1:
            return _fake_result(req, [ServerStatus("web01", ok=False, reason="접속 실패: 시간 초과"), ServerStatus("web02")])
        return _fake_result(req, [ServerStatus("web01")])
    monkeypatch.setattr(apimod.engine, "run_check", fake_run)
    form = {"iocs_text": "203.0.113.45", "period": "7", "servers": ["web01", "web02"], "local_folder": ""}
    assert wait(api, api.start_check(form)["job"])["value"]["failed"][0]["name"] == "web01"
    st = wait(api, api.start_check(dict(form, iocs_text="", retry=["web01"]))["job"])
    assert st["state"] == "done" and st["value"]["failed"] == []
    assert calls == [["web01", "web02"], ["web01"]]
    rows = history.list_checks()
    assert len(rows) == 1 and all(s["state"] == "완료" for s in rows[0]["servers"])


def test_hostkey_prompt_through_api(setup, monkeypatch):
    api, _ = setup
    api.set_passwords({"me@10.0.0.1:22": "pw"})

    def fake_run(req, cfg, on_event=None, cancel=None, on_unknown_host=None):
        ok = on_unknown_host("web01", "10.0.0.1", "ssh-ed25519", "SHA256:abc")
        return _fake_result(req, [ServerStatus("web01", ok=ok, reason="" if ok else "호스트 키 거절")])
    monkeypatch.setattr(apimod.engine, "run_check", fake_run)
    job = api.start_check({"iocs_text": "203.0.113.45", "period": "7", "servers": ["web01"], "local_folder": ""})["job"]
    for _ in range(500):
        p = api.get_job(job)["prompt"]
        if p:
            break
        time.sleep(0.01)
    assert p["server"] == "web01"
    assert api.answer_hostkey(job, p["id"], True)["ok"]
    assert wait(api, job)["value"]["failed"] == []


def test_check_while_busy_is_refused(setup, monkeypatch):
    api, _ = setup
    api.set_passwords({"me@10.0.0.1:22": "pw"})
    gate = threading.Event()

    def fake_run(req, cfg, on_event=None, cancel=None, on_unknown_host=None):
        gate.wait(5)
        return _fake_result(req, [ServerStatus("web01")])
    monkeypatch.setattr(apimod.engine, "run_check", fake_run)
    form = {"iocs_text": "203.0.113.45", "period": "7", "servers": ["web01"], "local_folder": ""}
    job = api.start_check(form)["job"]
    assert api.start_check(form) == {"ok": False, "error": "진행 중인 작업이 끝나면 할 수 있습니다."}
    assert api.get_state()["busy"] == "check"
    gate.set()
    wait(api, job)


def test_cancel_check(setup, monkeypatch):
    api, _ = setup
    api.set_passwords({"me@10.0.0.1:22": "pw"})

    def fake_run(req, cfg, on_event=None, cancel=None, on_unknown_host=None):
        while not cancel.is_set():
            time.sleep(0.01)
        raise apimod.engine.Cancelled()
    monkeypatch.setattr(apimod.engine, "run_check", fake_run)
    job = api.start_check({"iocs_text": "203.0.113.45", "period": "7", "servers": ["web01"], "local_folder": ""})["job"]
    assert api.cancel_job(job)["ok"]
    assert wait(api, job)["state"] == "cancelled"
    assert history.list_checks() == [] and api.get_state()["has_result"] is False


def test_import_iptrace_uses_picked_folder(setup, tmp_path):
    api, picks = setup
    src = tmp_path / "old"
    (src / "config").mkdir(parents=True)
    (src / "config" / "config.json").write_text(json.dumps({"servers": [{"name": "x", "host": "10.0.0.9"}]}),
                                                encoding="utf-8")
    cfg = cfgmod.load(paths.CONFIG_FILE)
    cfg["servers"] = []
    cfgmod.save(cfg, paths.CONFIG_FILE)
    picks["folder"] = str(src)
    r = api.import_iptrace()
    assert r["ok"] and r["copied"] == ["config/config.json"]
    assert [s["name"] for s in api.get_state()["servers"]] == ["x"]
    picks["folder"] = None
    assert api.import_iptrace() == {"ok": False, "path": None}


def test_check_methods_exist(setup):
    api, _ = setup
    names = {n for n in dir(api) if not n.startswith("_") and inspect.ismethod(getattr(api, n))}
    assert {"get_state", "save_config", "new_server", "pick_folder", "pick_key_file", "pick_signature_file",
            "parse_iocs", "read_ioc_file", "period", "custom_prefill", "tidy_when", "local_folder",
            "missing_passwords", "set_passwords", "start_check", "get_job", "answer_hostkey", "cancel_job",
            "import_iptrace"} <= names
    assert not [n for n in dir(api) if not n.startswith("_") and not inspect.ismethod(getattr(api, n))]


def test_save_config_trims_text_fields(setup):
    """iptrace 설정 화면(collect)처럼 글 칸 앞뒤 빈칸을 지운다. 붙여 넣은 '10.0.0.5 ' 로 접속이 깨지지 않게."""
    api, _ = setup
    draft = api.get_state()["config"]
    draft["servers"][0].update(name=" web01 ", host=" 10.0.0.5 ", user=" me ")
    draft["ssh"]["user"] = " common "
    draft["ai"].update(url=" https://ai.foo.bar/v1 ", key_prefix="Bearer ")
    draft["email"].update(sender=" sec@foo.bar ", title_prefix=" [IPtrace] ")
    assert api.save_config(draft, {})["ok"]
    saved = cfgmod.load(paths.CONFIG_FILE)
    s = saved["servers"][0]
    assert (s["name"], s["host"], s["user"], saved["ssh"]["user"]) == ("web01", "10.0.0.5", "me", "common")
    assert saved["ai"]["url"] == "https://ai.foo.bar/v1" and saved["ai"]["key_prefix"] == "Bearer "   # 앞 글자는 그대로
    assert (saved["email"]["sender"], saved["email"]["title_prefix"]) == ("sec@foo.bar", "[IPtrace]")
    assert api.missing_passwords(["web01"])["items"][0]["key"] == "me@10.0.0.5:22"


def test_spaces_only_server_name_is_rejected(setup):
    api, _ = setup
    draft = api.get_state()["config"]
    draft["servers"][0]["name"] = "   "
    r = api.save_config(draft, {})
    assert not r["ok"] and any("이름이 비어 있습니다" in e for e in r["errors"])
