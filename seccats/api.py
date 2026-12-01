"""화면(JS)이 부르는 API.

pywebview 는 공개 메서드·공개 속성을 window.pywebview.api.* 로 노출하므로, 내부 상태는 모두 _ 로 시작한다.
고양이별 API 는 하위 객체로 붙인다 (냅냥: pywebview.api.sleepy.*).
"""
from __future__ import annotations

import functools
import inspect
import os
from collections.abc import Callable
from dataclasses import asdict
from datetime import date
from pathlib import Path

from seccats import APP_NAME, __version__, paths
from seccats.contract import CatContext, CatInfo, collect_briefing, home_summary
from seccats.servers import Server, ServerError, load_servers, remove_server, save_servers, upsert_server

_WEEKDAYS = "월화수목금토일"


class _UserError(Exception):
    """사용자에게 그대로 보여 줄 한국어 메시지."""


def _safe(method):
    """예외를 {"ok": False, "error": ...}로 바꾼다. 시그니처는 pywebview 가 읽으므로 유지한다."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except (_UserError, ServerError) as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"처리 중 오류가 발생했어요 ({type(e).__name__})"}
    wrapper.__signature__ = inspect.signature(method)
    return wrapper


def _server_from(data: dict) -> Server:
    port = data.get("port", 22)
    if isinstance(port, str):
        try:
            port = int(port.strip())
        except ValueError:
            raise _UserError("포트는 1~65535 사이의 숫자여야 해요.") from None
    return Server(name=str(data.get("name") or ""), host=str(data.get("host") or ""),
                  user=str(data.get("user") or ""), port=port, auth=str(data.get("auth") or "password"),
                  key_file=(str(data["key_file"]) if data.get("key_file") else None))


class Api:
    def __init__(self, config_path: Path | None = None, cats: list[CatInfo] | None = None,
                 today: Callable[[], date] = date.today,
                 open_folder: Callable[[Path], None] | None = None, sleepy: object | None = None,
                 detective: object | None = None) -> None:
        if cats is None:
            from seccats.cats import CATS
            cats = CATS
        if sleepy is None:
            from seccats.cats.sleepy.api import Api as SleepyApi
            sleepy = SleepyApi()
        if detective is None:
            from seccats.cats.detective.api import DetectiveApi
            detective = DetectiveApi()
        # 공개 속성은 고양이 API 뿐. pywebview 가 하위 객체의 메서드를 pywebview.api.<고양이>.* 로 노출한다.
        self.sleepy = sleepy
        self.detective = detective
        self._config_path = Path(config_path) if config_path else paths.config_path()
        self._cats = list(cats)
        self._today = today
        self._open_folder = open_folder or os.startfile

    def _servers(self) -> list[Server]:
        return load_servers(self._config_path)

    def _server_list(self, servers: list[Server]) -> dict:
        return {"ok": True, "servers": [asdict(s) for s in servers]}

    # ------------------------------------------------------------------ app

    @_safe
    def app_info(self) -> dict:
        return {"ok": True, "name": APP_NAME, "version": __version__,
                "data_dir": str(paths.app_dir()), "log_file": str(paths.log_path())}

    @_safe
    def open_data_folder(self) -> dict:
        self._open_folder(paths.app_dir())
        return {"ok": True}

    # ----------------------------------------------------------------- home

    @_safe
    def get_home(self) -> dict:
        config_error = None
        try:
            servers = self._servers()
        except ServerError as e:  # 설정이 깨져도 홈은 뜬다
            servers, config_error = [], str(e)
        data = collect_briefing(self._cats, lambda c: CatContext(paths.cat_dir(c.id), servers))
        d = self._today()
        out = {
            "ok": True,
            "today": f"{d.month}월 {d.day}일 {_WEEKDAYS[d.weekday()]}요일",
            "summary": home_summary(data.items, self._cats),
            "items": [asdict(i) for i in data.items],
            "badges": data.badges,
            "cats": [{"id": c.id, "name": c.name, "role": c.role, "legacy": c.legacy} for c in self._cats],
        }
        if config_error:
            out["config_error"] = config_error
        return out

    # -------------------------------------------------------------- servers

    @_safe
    def list_servers(self) -> dict:
        return self._server_list(self._servers())

    @_safe
    def save_server(self, server: dict, original_name: str | None = None) -> dict:
        servers = upsert_server(self._servers(), _server_from(server or {}), original_name or None)
        save_servers(self._config_path, servers)
        return self._server_list(servers)

    @_safe
    def delete_server(self, name: str) -> dict:
        servers = remove_server(self._servers(), name)
        save_servers(self._config_path, servers)
        return self._server_list(servers)

    def _shutdown(self) -> None:
        """창이 닫힐 때 __main__ 이 부른다. 고양이들의 진행 중인 작업(스캔 등)을 멈춘다."""
        self.sleepy._shutdown()
        self.detective._shutdown()
