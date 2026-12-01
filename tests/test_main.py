"""앱 진입점(__main__): WebView2 확인, 로딩 화면, 창 띄우기. napi 의 테스트를 옮겨 왔다."""
import sys
import threading
from pathlib import Path

import pytest

from seccats import __main__ as entry
from seccats.api import Api


def test_ui_index_path(monkeypatch, tmp_path):
    monkeypatch.delattr(sys, "frozen", raising=False)
    expected = Path(entry.__file__).parent / "ui" / "index.html"
    assert entry.ui_index_path() == expected
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert entry.ui_index_path() == tmp_path / "seccats" / "ui" / "index.html"


# ----------------------------------------------------------- WebView2


def fake_registry(values):
    def read(hive, path, name):
        return values.get((hive, path, name))
    return read


NET = ("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full", "Release")
RUNTIME = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
HKLM64 = ("HKEY_LOCAL_MACHINE",
          rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{RUNTIME}", "pv")
HKLM32 = ("HKEY_LOCAL_MACHINE", rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{RUNTIME}", "pv")
HKCU = ("HKEY_CURRENT_USER", rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{RUNTIME}", "pv")
CANARY_HKCU = ("HKEY_CURRENT_USER",
               r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{65C35B14-6C1D-4122-AC46-7148CC9D6497}",
               "pv")


@pytest.mark.parametrize("values, machine, expected", [
    ({NET: 528040, HKLM64: "131.0.2903.70"}, "AMD64", True),
    ({NET: 528040, HKCU: "120.0.1.0"}, "AMD64", True),
    ({NET: 528040, CANARY_HKCU: "133.0.1.0"}, "AMD64", True),
    ({NET: 528040, HKLM32: "131.0.2903.70"}, "x86", True),
    ({NET: 528040, HKLM32: "131.0.2903.70"}, "AMD64", False),  # pywebview도 이 경로를 안 본다
    ({NET: 528040}, "AMD64", False),
    ({NET: 528040, HKLM64: "0.0.0.0"}, "AMD64", False),
    ({NET: 528040, HKLM64: "86.0.621.9"}, "AMD64", False),
    ({NET: 528040, HKLM64: "86.0.622.0"}, "AMD64", True),
    ({NET: 528040, HKLM64: "garbage"}, "AMD64", False),
    ({NET: 394801, HKLM64: "131.0.2903.70"}, "AMD64", False),  # .NET 4.6.2 미만
    ({HKLM64: "131.0.2903.70"}, "AMD64", False),
])
def test_webview2_available(values, machine, expected):
    assert entry.webview2_available(read=fake_registry(values), machine=machine) is expected


def test_webview2_available_real_registry_does_not_raise():
    assert entry.webview2_available() in (True, False)


class FakeWebview:
    class _Handlers:
        def __init__(self):
            self.items = []

        def __iadd__(self, fn):
            self.items.append(fn)
            return self

    def __init__(self, start_error=None):
        self.start_error = start_error
        self.created = []
        self.started = []
        self.start_funcs = []

    def create_window(self, title, **kw):
        win = type("W", (), {})()
        win.events = type("E", (), {})()
        win.events.closed = self._Handlers()
        win.events.loaded = self._Handlers()
        win.events.shown = self._Handlers()
        self.created.append((title, kw, win))
        return win

    def start(self, func=None, **kw):
        self.started.append(kw)
        self.start_funcs.append(func)
        if self.start_error:
            raise self.start_error


class FakeSplash:
    """PyInstaller가 exe 안에서만 제공하는 pyi_splash 모듈 흉내."""

    def __init__(self, error=None):
        self.alive = True
        self.error = error
        self.calls = []

    def is_alive(self):
        if self.error:
            raise self.error
        return self.alive

    def update_text(self, text):
        self.calls.append(("text", text))

    def close(self):
        self.calls.append(("close",))
        self.alive = False


@pytest.fixture
def no_splash(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyi_splash", None)  # import 하면 ImportError


@pytest.fixture
def main_env(monkeypatch, tmp_path, no_splash):
    monkeypatch.setenv("SECCATS_HOME", str(tmp_path))
    boxes = []
    monkeypatch.setattr(entry, "_message_box", boxes.append)
    shutdowns = []
    real = Api._shutdown

    def spy(self):
        shutdowns.append(self)
        real(self)

    monkeypatch.setattr(Api, "_shutdown", spy)
    yield boxes, shutdowns
    from seccats import startlog
    startlog._detach()  # noqa: SLF001 — main()이 연 기록 파일을 닫는다


def test_main_without_webview2_shows_message_and_no_window(monkeypatch, main_env):
    boxes, _ = main_env
    fake = FakeWebview()
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setattr(entry, "webview2_available", lambda: False)
    with pytest.raises(SystemExit) as exc:
        entry.main()
    assert exc.value.code == 1
    assert boxes == [entry.WEBVIEW2_MISSING]
    assert entry.WEBVIEW2_MISSING == ("WebView2 런타임이 필요해요. "
                                      "https://go.microsoft.com/fwlink/p/?LinkId=2124703 "
                                      "에서 설치해 주세요")
    assert fake.created == [] and fake.started == []


def test_main_opens_window_and_shuts_down(monkeypatch, main_env):
    boxes, shutdowns = main_env
    fake = FakeWebview()
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setattr(entry, "webview2_available", lambda: True)
    entry.main()
    (title, kw, win), = fake.created
    assert title == "보안냥이"
    assert kw["url"] == str(entry.ui_index_path())
    assert isinstance(kw["js_api"], Api)
    assert (kw["width"], kw["height"], kw["min_size"]) == (1280, 820, (1000, 640))
    assert kw["background_color"] == "#FBF7F2"  # 흰 화면 대신 앱 배경색
    assert fake.started == [{"gui": "edgechromium"}]
    (start_func,) = fake.start_funcs  # 로딩 화면 시간 초과 닫기 + 로드 감시
    assert callable(start_func)
    assert win.events.loaded.items[0] == entry._close_splash
    assert len(win.events.loaded.items) == 2  # 로드 감시
    assert len(win.events.closed.items) == 2  # 스캔 취소 + 기록
    assert len(win.events.shown.items) == 1
    assert shutdowns == [kw["js_api"]]
    assert boxes == []


def test_main_start_failure_shows_generic_message(monkeypatch, main_env, capsys):
    boxes, shutdowns = main_env
    fake = FakeWebview(start_error=RuntimeError("boom detail"))
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setattr(entry, "webview2_available", lambda: True)
    with pytest.raises(SystemExit) as exc:
        entry.main()
    assert exc.value.code == 1
    assert boxes == ["보안냥이를 시작하지 못했어요: RuntimeError"]
    assert "boom detail" in capsys.readouterr().err  # traceback은 stderr로
    assert len(shutdowns) == 1


# ---------------------------------------------------------------- splash


def test_splash_is_noop_without_pyi_splash(no_splash):
    entry.splash("설정을 불러오는 중…", 78)
    entry.splash(close=True)
    entry._close_splash()


def test_splash_updates_text_and_closes(monkeypatch):
    fake = FakeSplash()
    monkeypatch.setitem(sys.modules, "pyi_splash", fake)
    entry.splash("화면을 준비하는 중…", 85.7)
    entry.splash()  # 문구가 없으면 보내지 않는다
    entry.splash(close=True)
    entry.splash("늦은 갱신", 90)  # 닫힌 뒤에는 아무 것도 하지 않는다
    entry._close_splash()
    assert fake.calls == [("text", "@85|화면을 준비하는 중…"), ("close",)]


def test_splash_swallows_errors(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyi_splash", FakeSplash(error=RuntimeError("pipe broken")))
    entry.splash("설정을 불러오는 중…", 78)
    entry.splash(close=True)


def test_close_splash_later_uses_daemon_timer(monkeypatch):
    fake = FakeSplash()
    monkeypatch.setitem(sys.modules, "pyi_splash", fake)
    started = []
    real_timer = threading.Timer

    def spy_timer(delay, fn):
        t = real_timer(delay, fn)
        started.append(t)
        return t

    monkeypatch.setattr(entry.threading, "Timer", spy_timer)
    entry._close_splash_later(0.01)
    assert entry.SPLASH_TIMEOUT == 15.0
    (t,) = started
    assert t.daemon
    t.join(5)
    assert fake.calls == [("close",)]


def test_main_reports_splash_stages(monkeypatch, main_env):
    fake_splash = FakeSplash()
    monkeypatch.setitem(sys.modules, "pyi_splash", fake_splash)
    monkeypatch.setitem(sys.modules, "webview", FakeWebview())
    monkeypatch.setattr(entry, "webview2_available", lambda: True)
    entry.main()
    assert fake_splash.calls == [("text", "@78|설정을 불러오는 중…"), ("text", "@85|화면을 준비하는 중…")]


@pytest.mark.parametrize("webview2, start_error", [(False, None), (True, RuntimeError("boom"))])
def test_main_closes_splash_before_message_box(monkeypatch, main_env, webview2, start_error):
    boxes, _ = main_env
    fake_splash = FakeSplash()
    monkeypatch.setitem(sys.modules, "pyi_splash", fake_splash)
    monkeypatch.setitem(sys.modules, "webview", FakeWebview(start_error=start_error))
    monkeypatch.setattr(entry, "webview2_available", lambda: webview2)
    monkeypatch.setattr(entry, "_message_box", lambda text: boxes.append((text, fake_splash.alive)))
    with pytest.raises(SystemExit):
        entry.main()
    assert fake_splash.calls[-1] == ("close",)
    assert [alive for _, alive in boxes] == [False]  # 안내 창이 뜰 때 로딩 화면은 이미 닫혀 있다


