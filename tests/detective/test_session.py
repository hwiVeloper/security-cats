"""메모리에만 두는 비밀번호·키 (iptrace main_window 의 passwords / failed_pw 규칙)."""
import pytest

from seccats.cats.detective.core import config as cfgmod
from seccats.cats.detective.session import Session

FAILED = "방금 인증에 실패한 비밀번호와 같습니다.\n여러 번 틀리면 계정이 잠기므로 같은 비밀번호로는 다시 접속하지 않습니다."
ASCII = "영문·숫자·기호만 입력할 수 있습니다. 한/영 키를 확인하세요."


def test_failed_password_is_not_reused():  # test_gui_settings.test_failed_password_is_not_reused
    s = Session()
    s.set_passwords({"u@h:22": "pw1"})
    assert s.password_for("u@h:22") == "pw1"
    s.mark_failed("u@h:22", "pw1")
    assert s.password_for("u@h:22") == "" and "u@h:22" not in s.passwords
    with pytest.raises(ValueError) as e:
        s.set_passwords({"u@h:22": "pw1"})
    assert str(e.value).startswith(FAILED) and str(e.value).endswith("\n\nu@h:22")


def test_failed_password_is_forgotten_even_if_set_again_directly():
    s = Session()
    s.mark_failed("u@h:22", "pw1")
    s.passwords["u@h:22"] = "pw1"
    assert s.password_for("u@h:22") == ""


def test_empty_password_rejected():
    with pytest.raises(ValueError, match="^비밀번호를 입력하세요.$"):
        Session().set_passwords({"u@h:22": "ok", "v@h:22": ""})


def test_new_password_accepted_after_failure():
    s = Session()
    s.mark_failed("u@h:22", "pw1")
    s.set_passwords({"u@h:22": "pw2"})
    assert s.password_for("u@h:22") == "pw2"


def test_non_ascii_rejected():  # test_gui_settings.test_password_fields_take_ascii_only
    with pytest.raises(ValueError, match=ASCII):
        Session().set_passwords({"u@h:22": "비번"})
    with pytest.raises(ValueError, match=ASCII):
        Session.check_ascii("키ㅁ")
    Session.check_ascii("Bearer abc-123!")


def test_nothing_is_kept_when_one_value_fails():
    s = Session()
    with pytest.raises(ValueError):
        s.set_passwords({"a@h:22": "ok", "b@h:22": ""})
    assert s.passwords == {}


def test_password_key_changes_with_user():
    cfg = cfgmod.normalize({"ssh": {"user": "common"}})
    a = dict(cfgmod.SERVER_DEFAULTS, name="a", host="10.0.0.1")
    b = dict(a, user="me")
    assert cfgmod.password_key(cfg, a) == "common@10.0.0.1:22"
    assert cfgmod.password_key(cfg, b) == "me@10.0.0.1:22"
