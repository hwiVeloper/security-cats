"""설정 초안 다루기 (iptrace settings_page 의 collect·add_server·add_account 규칙)."""
import copy
import json

import pytest

from seccats.cats.detective import forms
from seccats.cats.detective.core import ai
from seccats.cats.detective.core import config as cfgmod
from seccats.cats.detective.session import Session


def _draft(**servers):
    cfg = cfgmod.normalize({})
    cfg["servers"] = [dict(copy.deepcopy(cfgmod.SERVER_DEFAULTS), **s) for s in servers.get("servers", [])]
    return cfg


def test_coerce_numbers_keeps_bad_strings():  # test_gui_settings.test_general_page_saves_load_limits
    d = _draft(servers=[{"name": "web01", "host": "10.0.0.1", "port": "2222"}])
    d["detect"]["scan_404_threshold"] = "30"
    d["ssh"].update(max_lines_per_file="5000", server_timeout="300", workers="abc", connect_timeout=" 15 ")
    d["ai"]["max_lines"], d["email"]["timeout"] = "40", "x"
    out = forms.coerce_numbers(d)
    assert out["detect"]["scan_404_threshold"] == 30
    assert (out["ssh"]["max_lines_per_file"], out["ssh"]["server_timeout"], out["ssh"]["connect_timeout"]) == (5000, 300, 15)
    assert out["ssh"]["workers"] == "abc" and out["email"]["timeout"] == "x"   # 검증이 알려 준다
    assert out["ai"]["max_lines"] == 40 and out["servers"][0]["port"] == 2222
    assert any("workers" in e for e in cfgmod.validate(out))


def test_new_server_name_webNN():
    d = _draft(servers=[{"name": "web01"}])
    server, index, message = forms.new_server(d, None)
    assert (server["name"], index, message) == ("web02", 1, "")
    assert server["log_paths"] == cfgmod.SERVER_DEFAULTS["log_paths"]
    d = _draft(servers=[{"name": "web02"}])
    assert forms.new_server(d, None)[0]["name"] == "web03"


def test_add_account_keeps_full_name():  # test_gui_settings.test_add_account_keeps_full_name
    d = _draft(servers=[{"name": "M-web01-api", "host": "10.0.0.5", "user": "me"}, {"name": "other"}])
    server, index, message = forms.new_server(d, "M-web01-api")
    assert (server["name"], server["host"], server["user"], index) == ("M-web01-api-2", "10.0.0.5", "", 1)
    assert message == "'M-web01-api-2'을 추가했습니다. 필요하면 이름을 바꾸고, 계정·로그 경로를 입력한 뒤 [저장]하세요."
    d["servers"].insert(1, server)
    assert forms.new_server(d, "M-web01-api-2")[0]["name"] == "M-web01-api-3"


def test_add_account_without_servers_adds_server():
    assert forms.new_server(_draft(), "nope")[0]["name"] == "web01"


def test_apply_secrets_protects_ai_key_and_mail_token():
    d = _draft(servers=[{"name": "web01", "host": "10.0.0.1", "user": "me"}])
    s = Session()
    forms.apply_secrets(d, {"ai_key": "k-123", "ai_save": True, "mail_token": "t-456", "mail_save": True,
                            "passwords": {}}, s)
    assert s.ai_key == "k-123" and s.mail_token == "t-456"
    assert "k-123" not in json.dumps(d) and "t-456" not in json.dumps(d)
    assert ai.unprotect(d["ai"]["key_saved"]) == "k-123"
    assert ai.unprotect(d["email"]["token_saved"]) == "t-456"
    forms.apply_secrets(d, {"ai_key": "", "ai_save": True}, s)      # 이미 저장돼 있으면 그대로
    assert ai.unprotect(d["ai"]["key_saved"]) == "k-123"
    forms.apply_secrets(d, {"ai_save": False, "mail_save": False}, s)
    assert d["ai"]["key_saved"] == "" and d["email"]["token_saved"] == ""
    assert s.ai_key == "k-123"                                         # 메모리에는 남는다


def test_server_password_only_in_memory():
    d = _draft(servers=[{"name": "web01", "host": "10.0.0.1", "user": "me"}])
    s = Session()
    forms.apply_secrets(d, {"passwords": {"web01": "pw-secret"}}, s)
    assert s.password_for("me@10.0.0.1:22") == "pw-secret"
    assert "pw-secret" not in json.dumps(d)


def test_secrets_must_be_ascii():
    with pytest.raises(ValueError, match="영문·숫자·기호만"):
        forms.apply_secrets(_draft(), {"ai_key": "키"}, Session())
