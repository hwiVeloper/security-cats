import pytest

from seccats import servers as sv
from seccats.servers import Server, ServerError


def test_load_missing_file_is_empty(tmp_path):
    assert sv.load_servers(tmp_path / "x.yaml") == []


def test_save_and_load_roundtrip(tmp_path):
    p = tmp_path / "c.yaml"
    items = [Server("웹 서버", "10.0.0.1", "app"),
             Server("WEB-01", "10.0.0.2", "web", port=2222, auth="key", key_file="C:/keys/id_ed25519")]
    sv.save_servers(p, items)
    assert sv.load_servers(p) == items
    text = p.read_text(encoding="utf-8")
    assert "웹 서버" in text
    assert text.count("key_file") == 1


def test_load_broken_yaml_raises(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("servers: [\n", encoding="utf-8")
    with pytest.raises(ServerError) as e:
        sv.load_servers(p)
    assert str(e.value).startswith("설정 파일을 읽지 못했어요")


def test_load_wrong_shape_raises(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("servers:\n  - name: a\n", encoding="utf-8")
    with pytest.raises(ServerError) as e:
        sv.load_servers(p)
    assert str(e.value).startswith("설정 파일을 읽지 못했어요")


OK = dict(name="WAS-01", host="10.0.0.1", user="app")


@pytest.mark.parametrize("changes, message", [
    (dict(name=""), "서버 이름을 넣어 주세요."),
    (dict(name="가" * 41), "서버 이름은 40자까지 쓸 수 있어요."),
    (dict(host=""), "호스트를 넣어 주세요."),
    (dict(host="10.0.0.1 "), "호스트에는 주소만 넣어 주세요 (예: 10.0.0.1, was01.example). 계정은 계정 칸에 넣어요."),
    (dict(host="ssh://10.0.0.1"), "호스트에는 주소만 넣어 주세요 (예: 10.0.0.1, was01.example). 계정은 계정 칸에 넣어요."),
    (dict(host="app@10.0.0.1"), "호스트에는 주소만 넣어 주세요 (예: 10.0.0.1, was01.example). 계정은 계정 칸에 넣어요."),
    (dict(host="10.0.0.1/24"), "호스트에는 주소만 넣어 주세요 (예: 10.0.0.1, was01.example). 계정은 계정 칸에 넣어요."),
    (dict(port=0), "포트는 1~65535 사이의 숫자여야 해요."),
    (dict(port=65536), "포트는 1~65535 사이의 숫자여야 해요."),
    (dict(port="22"), "포트는 1~65535 사이의 숫자여야 해요."),
    (dict(user=""), "계정을 넣어 주세요."),
    (dict(auth="otp"), "인증 방식을 알 수 없어요: otp"),
    (dict(auth="key", key_file=""), "키 파일을 골라 주세요."),
])
def test_validate_messages(changes, message):
    assert sv.validate_server(Server(**{**OK, **changes}), []) == [message]


def test_valid_server_has_no_messages():
    assert sv.validate_server(Server(**OK), []) == []


def test_duplicate_name_ignores_case_and_spaces():
    others = [Server("WAS-01", "10.0.0.1", "app")]
    assert sv.validate_server(Server(" was-01 ", "10.0.0.2", "app"), others) == \
        ["같은 이름의 서버가 이미 있어요:  was-01 "]


def test_upsert_add_rename_and_clear_key_file():
    base = [Server("WAS-01", "10.0.0.1", "app", auth="key", key_file="k"), Server("WEB-01", "10.0.0.2", "web")]
    added = sv.upsert_server(base, Server("  WAS-02 ", "10.0.0.3", "app"), None)
    assert [s.name for s in added] == ["WAS-01", "WEB-01", "WAS-02"]
    assert [s.name for s in base] == ["WAS-01", "WEB-01"]  # 원본은 그대로
    renamed = sv.upsert_server(base, Server("WAS-09", "10.0.0.1", "app", auth="password", key_file="k"), "WAS-01")
    assert [s.name for s in renamed] == ["WAS-09", "WEB-01"]
    assert renamed[0].key_file is None
    same = sv.upsert_server(base, Server("WAS-01", "10.0.0.5", "app"), "WAS-01")  # 자기 자신과는 중복 아님
    assert same[0].host == "10.0.0.5"


def test_upsert_rejects_with_all_messages():
    with pytest.raises(ServerError) as e:
        sv.upsert_server([], Server("", "", ""), None)
    assert str(e.value) == "서버 이름을 넣어 주세요.\n호스트를 넣어 주세요.\n계정을 넣어 주세요."


def test_save_failure_keeps_old_file(tmp_path, monkeypatch):
    p = tmp_path / "c.yaml"
    sv.save_servers(p, [Server("WAS-01", "10.0.0.1", "app")])
    before = p.read_bytes()

    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(sv.yaml, "safe_dump", boom)
    with pytest.raises(OSError):
        sv.save_servers(p, [])
    assert p.read_bytes() == before
    assert not (tmp_path / "c.yaml.part").exists()


def test_remove_unknown_raises():
    with pytest.raises(ServerError) as e:
        sv.remove_server([Server("WAS-01", "10.0.0.1", "app")], "없음")
    assert str(e.value) == "서버를 찾을 수 없어요: 없음"
    assert sv.remove_server([Server("WAS-01", "10.0.0.1", "app")], "WAS-01") == []


def test_unreadable_config_file_is_server_error(tmp_path):
    p = tmp_path / "c.yaml"
    p.mkdir()  # 파일 자리에 폴더 (잠김·권한 오류와 같은 OSError)
    with pytest.raises(ServerError) as e:
        sv.load_servers(p)
    assert str(e.value).startswith("설정 파일을 읽지 못했어요")


@pytest.mark.parametrize("host", ["10.0.0.1:22", "was　01", "\\was01", "was\t01"])
def test_more_host_mistakes_are_blocked(host):
    assert sv.validate_server(Server(**{**OK, "host": host}), []) == [
        "호스트에는 주소만 넣어 주세요 (예: 10.0.0.1, was01.example). 계정은 계정 칸에 넣어요."]


def test_ipv6_host_is_allowed():
    assert sv.validate_server(Server(**{**OK, "host": "fe80::1"}), []) == []
