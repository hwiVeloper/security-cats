import inspect
from datetime import date

import pytest

from seccats.api import Api
from seccats.contract import BriefItem, CatInfo
from seccats.servers import Server, save_servers


def fake_cats():
    def brief_a(ctx):
        return [BriefItem("a", "review", "검토 전 1건", "d", "s")]

    def brief_b(ctx):
        return [BriefItem("b", "action", "조치 필요", "d", "s", target="x")]

    return [CatInfo("a", "가냥", "역할 가", "a.exe", brief_a), CatInfo("b", "나냥", "역할 나", "b.exe", brief_b)]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("SECCATS_HOME", str(tmp_path))
    return tmp_path


def make(home, **kw):
    opened = []
    api = Api(config_path=home / "security-cats.yaml", cats=kw.pop("cats", fake_cats()),
              today=lambda: date(2026, 11, 26), open_folder=opened.append, **kw)
    return api, opened


def test_public_methods(home):
    api, _ = make(home)
    names = [n for n in dir(api) if not n.startswith("_")]
    methods = sorted(n for n in names if inspect.ismethod(getattr(api, n)))
    others = sorted(n for n in names if not inspect.ismethod(getattr(api, n)))
    assert methods == ["app_info", "delete_server", "get_home", "list_servers", "open_data_folder", "save_server"]
    assert others == ["detective", "sleepy"]  # pywebview 가 pywebview.api.<고양이>.* 로 노출한다


def test_sleepy_is_exposed_as_object(home):
    from seccats.cats.sleepy.api import Api as SleepyApi
    api, _ = make(home)
    assert isinstance(api.sleepy, SleepyApi)
    assert not callable(api.sleepy) and hasattr(api.sleepy, "__module__")
    assert inspect.ismethod(api.sleepy.get_state)


def test_detective_is_exposed_as_object(home):
    from seccats.cats.detective.api import DetectiveApi
    api, _ = make(home)
    assert isinstance(api.detective, DetectiveApi)
    assert not callable(api.detective) and inspect.ismethod(api.detective.get_state)


def test_shutdown_calls_cats(home):
    calls = []

    class Fake:
        def __init__(self, name):
            self.name = name

        def _shutdown(self):
            calls.append(self.name)

    api, _ = make(home, sleepy=Fake("sleepy"), detective=Fake("detective"))
    api._shutdown()
    assert calls == ["sleepy", "detective"]


# pywebview 는 Python 매개변수 이름으로 JS 함수를 만든다. JS 전역과 같은 이름이면 호출이 깨진다 (napi 에서 옮김).
_JS_UNSAFE = {"window", "document", "pywebview", "arguments", "Promise", "Array", "Math", "JSON", "Object",
              "String", "undefined", "eval", "self", "globalThis", "navigator", "location", "console"}


def test_js_safe_param_names():
    bad = {n: hit for n in dir(Api) if not n.startswith("_")
           for hit in [[p for p in inspect.getfullargspec(getattr(Api, n)).args[1:] if p in _JS_UNSAFE]] if hit}
    assert bad == {}


def test_app_info(home):
    api, _ = make(home)
    info = api.app_info()
    assert info == {"ok": True, "name": "보안냥이", "version": "0.1.0",
                    "data_dir": str(home), "log_file": str(home / "security-cats.log")}


def test_get_home_with_fake_cats(home):
    api, _ = make(home)
    h = api.get_home()
    assert h["ok"] is True and h["today"] == "11월 26일 목요일"
    assert [i["level"] for i in h["items"]] == ["action", "review"]
    assert h["items"][0] == {"cat": "b", "level": "action", "title": "조치 필요", "detail": "d",
                             "source": "s", "target": "x"}
    assert h["summary"] == "확인할 게 2건 있어요. 가장 급한 것부터 볼게요: 나냥 · 조치 필요"
    assert h["badges"]["b"] == {"action": 1, "warn": 0, "review": 0}
    assert h["cats"] == [{"id": "a", "name": "가냥", "role": "역할 가", "legacy": "a.exe"},
                         {"id": "b", "name": "나냥", "role": "역할 나", "legacy": "b.exe"}]
    assert "config_error" not in h


def test_get_home_survives_broken_config(home):
    (home / "security-cats.yaml").write_text("servers: [\n", encoding="utf-8")
    api, _ = make(home)
    h = api.get_home()
    assert h["ok"] is True and h["config_error"].startswith("설정 파일을 읽지 못했어요")
    assert len(h["items"]) == 2


def test_save_list_delete_server(home):
    api, _ = make(home)
    assert api.list_servers() == {"ok": True, "servers": []}
    r = api.save_server({"name": "WAS-01", "host": "10.0.0.11", "port": "22", "user": "app",
                         "auth": "password", "key_file": ""})
    assert r["ok"] is True and r["servers"] == [{"name": "WAS-01", "host": "10.0.0.11", "port": 22,
                                                  "user": "app", "auth": "password", "key_file": None}]
    r = api.save_server({"name": "WAS-02", "host": "10.0.0.11", "port": 2222, "user": "app",
                         "auth": "key", "key_file": "C:/k"}, "WAS-01")
    assert [s["name"] for s in r["servers"]] == ["WAS-02"]
    assert api.list_servers()["servers"][0]["port"] == 2222
    assert api.delete_server("WAS-02") == {"ok": True, "servers": []}


def test_save_server_reports_validation(home):
    api, _ = make(home)
    assert api.save_server({"name": "WAS-01", "host": "", "user": "app"}) == \
        {"ok": False, "error": "호스트를 넣어 주세요."}
    assert api.save_server({"name": "WAS-01", "host": "10.0.0.1", "user": "app", "port": "스물둘"}) == \
        {"ok": False, "error": "포트는 1~65535 사이의 숫자여야 해요."}


def test_save_server_refuses_broken_config(home):
    (home / "security-cats.yaml").write_text("servers: [\n", encoding="utf-8")
    api, _ = make(home)
    r = api.save_server({"name": "WAS-01", "host": "10.0.0.1", "user": "app"})
    assert r["ok"] is False and r["error"].startswith("설정 파일을 읽지 못했어요")
    assert (home / "security-cats.yaml").read_text(encoding="utf-8") == "servers: [\n"  # 덮어쓰지 않는다


def test_unexpected_error_is_generic(home, monkeypatch):
    import seccats.api as mod

    def boom(path):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(mod, "load_servers", boom)
    api, _ = make(home)
    assert api.list_servers() == {"ok": False, "error": "처리 중 오류가 발생했어요 (RuntimeError)"}


def test_open_data_folder_calls_opener(home):
    api, opened = make(home)
    assert api.open_data_folder() == {"ok": True}
    assert opened == [home]


def test_uses_saved_servers_in_cat_context(home):
    save_servers(home / "security-cats.yaml", [Server("WAS-01", "10.0.0.11", "app")])
    seen = []

    def brief(ctx):
        seen.append((ctx.servers, ctx.data_dir))
        return []

    api, _ = make(home, cats=[CatInfo("a", "가냥", "r", "a.exe", brief)])
    api.get_home()
    assert seen == [([Server("WAS-01", "10.0.0.11", "app")], home / "cats" / "a")]


def test_shutdown_is_safe(home):
    api, _ = make(home)
    api._shutdown()


def test_get_home_survives_unreadable_config(home):
    (home / "security-cats.yaml").mkdir()
    api, _ = make(home)
    h = api.get_home()
    assert h["ok"] is True and h["config_error"].startswith("설정 파일을 읽지 못했어요")
    assert len(h["items"]) == 2
