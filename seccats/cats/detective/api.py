"""탐정냥 pywebview js_api (pywebview.api.detective.*).

iptrace 의 tkinter 화면이 하던 일 중 판단·문구는 여기(views·forms)서, 그리기는 JS 가 한다.
오래 걸리는 일은 JobRunner 가 한 번에 하나만 돌리고, JS 는 get_job 으로 진행을 묻는다.
pywebview 는 공개 메서드·공개 속성을 모두 노출하므로 내부 상태는 _ 로 시작한다.
"""
from __future__ import annotations

import functools
import inspect
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable

from seccats.cats.detective import dialogs as dialogmod
from seccats.cats.detective import forms, legacy, paths, views
from seccats.cats.detective.core import audit, engine, history, ioc
from seccats.cats.detective.core import config as cfgmod
from seccats.cats.detective.core.detector import Signatures
from seccats.cats.detective.core.engine import KST
from seccats.cats.detective.core.models import CheckRequest
from seccats.cats.detective.jobs import Busy, JobRunner
from seccats.cats.detective.session import Session


class _UserError(Exception):
    """화면에 그대로 보여 줄 문구."""


def _safe(method):
    """예외를 {"ok": False, "error": ...}로 바꾼다. 시그니처는 pywebview 가 읽으므로 유지한다."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except (_UserError, Busy, ValueError, OSError) as e:   # ConfigError·EncryptedFileError 는 ValueError
            return {"ok": False, "error": str(e)}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"처리 중 오류가 발생했습니다 ({type(e).__name__})"}
    wrapper.__signature__ = inspect.signature(method)
    return wrapper


def _server(cfg: dict, name: str) -> dict:
    try:
        return cfgmod.server_by_name(cfg, name)
    except KeyError:
        raise _UserError(f"설정에 없는 서버: {name}") from None


class DetectiveApi:
    def __init__(self, config_path: Path | None = None, runner: JobRunner | None = None,
                 session: Session | None = None, dialogs: dict | None = None,
                 now: Callable[[], datetime] | None = None) -> None:
        self._config_path = Path(config_path) if config_path else None   # None 이면 paths.CONFIG_FILE
        self._runner = runner or JobRunner()
        self._session = session or Session()
        self._dialogs = dict(dialogmod.DEFAULT, **(dialogs or {}))
        self._now = now or (lambda: datetime.now(KST))
        self._lock = threading.RLock()
        self._ready_done = False
        self._result = None            # 마지막 점검 결과 (CheckResult)
        self._ioc_res = None           # 그 점검의 IP 입력 해석 결과 (보고서의 경고 시트)
        self._unsaved = False          # 결과를 보고서로 저장하지 않음
        self._local_folder = ""        # 마지막 점검의 로컬 폴더 (다시 점검용)

    # ---------------------------------------------------------------- helpers

    def _ready(self) -> None:
        """처음 쓸 때 규칙 파일·폴더를 준비한다 (만들 때 하지 않아서, 탐정냥을 안 쓰면 아무것도 만들지 않는다)."""
        if not self._ready_done:
            paths.ensure_runtime_files()
            self._ready_done = True

    def _cfg(self) -> dict:
        self._ready()
        return cfgmod.load(self._config_path)

    def _cfg_path(self) -> Path:
        return self._config_path or paths.CONFIG_FILE

    def _missing(self, cfg: dict, servers: list[dict]) -> list[dict]:
        need, seen = [], set()
        for s in servers:
            ssh = cfgmod.effective_ssh(cfg, s)
            key = cfgmod.password_key(cfg, s)
            if ssh["auth"] == "key" or self._session.password_for(key) or key in seen:
                continue
            seen.add(key)
            need.append({"key": key, "label": f"{s['name']} · 계정 {ssh.get('user') or '(없음)'}"})
        return need

    # ---------------------------------------------------------------- 상태·설정

    @_safe
    def get_state(self) -> dict:
        cfg = self._cfg()
        shown = dict(cfg, ai=dict(cfg["ai"], key_saved=bool(cfg["ai"].get("key_saved"))),
                     email=dict(cfg["email"], token_saved=bool(cfg["email"].get("token_saved"))))
        try:
            sig = Signatures.load(paths.resolve(cfg["detect"]["signature_file"]))
            rules = {"count": sig.rule_count, "version": sig.version}
        except (OSError, ValueError) as e:
            rules = {"error": f"시그니처 파일을 읽을 수 없습니다: {e}"}
        from seccats import __version__
        return {"ok": True, "version": __version__, "config": shown,
                "servers": [{"name": s["name"], "host": s["host"], "port": s["port"],
                             "user": cfgmod.effective_ssh(cfg, s).get("user", ""),
                             "auth": cfgmod.effective_ssh(cfg, s).get("auth", "")} for s in cfg["servers"]],
                "has_ai_key": bool(self._session.ai_key or cfg["ai"].get("key_saved")),
                "has_mail_token": bool(self._session.mail_token or cfg["email"].get("token_saved")),
                "rules": rules, "busy": self._runner.busy(), "has_result": self._result is not None,
                "unsaved": self._unsaved, "data_dir": str(paths.BASE)}

    @_safe
    def save_config(self, draft: dict, secrets: dict) -> dict:
        current = self._cfg()
        cfg = forms.coerce_numbers(draft)
        # get_state 는 저장된 키·토큰을 true/false 로만 보낸다 → 저장된 값으로 되돌린다
        cfg["ai"]["key_saved"] = current["ai"].get("key_saved", "") if cfg["ai"].get("key_saved") else ""
        cfg["email"]["token_saved"] = current["email"].get("token_saved", "") if cfg["email"].get("token_saved") else ""
        for s in cfg.get("servers", []):
            logs = [(x.get("path", "").strip(), (x.get("format") or "").strip() or s.get("format", "webtob_combined"))
                    for x in s.get("logs", []) if x.get("path", "").strip()]
            cfgmod.set_server_logs(s, logs)
        errs = cfgmod.validate(cfg)
        a = cfg["ai"]
        if a.get("enabled") and a.get("api") == "anthropic" and not str(a.get("model", "")).strip():
            from seccats.cats.detective.core.ai import NEED_MODEL
            errs.append("AI 분석: " + NEED_MODEL)
        if errs:
            return {"ok": False, "error": "저장하지 못했습니다.", "errors": errs[:10]}
        forms.apply_secrets(cfg, secrets or {}, self._session)
        cfgmod.save(cfg, self._cfg_path())
        return {"ok": True, "message": "저장했습니다. [로그 점검] 탭에서 서버를 고를 수 있습니다."}

    @_safe
    def new_server(self, draft: dict, after: str | None = None) -> dict:
        server, index, message = forms.new_server(draft, after)
        return {"ok": True, "server": server, "index": index, "message": message}

    @_safe
    def pick_folder(self, title: str) -> dict:
        p = self._dialogs["pick_folder"](title)
        return {"ok": True, "path": p} if p else {"ok": False, "path": None}

    @_safe
    def pick_key_file(self) -> dict:
        p = self._dialogs["open_file"]("key")
        return {"ok": True, "path": p} if p else {"ok": False, "path": None}

    @_safe
    def pick_signature_file(self) -> dict:
        p = self._dialogs["open_file"]("rules")
        return {"ok": True, "path": p} if p else {"ok": False, "path": None}

    @_safe
    def import_iptrace(self) -> dict:
        p = self._dialogs["pick_folder"]("iptrace 폴더 선택 (iptrace.exe 가 있던 폴더)")
        if not p:
            return {"ok": False, "path": None}
        if self._runner.busy():
            raise Busy()
        return {"ok": True, **legacy.import_iptrace(Path(p), paths.BASE)}

    # ---------------------------------------------------------------- 점검 입력

    @_safe
    def parse_iocs(self, text: str, include_private: bool, selected: int, local: str) -> dict:
        cfg = self._cfg()
        res = ioc.parse_text(text or "", cfg["general"]["own_networks"], include_private=bool(include_private))
        return {"ok": True, **views.ioc_view(res, bool(include_private), int(selected or 0), len(cfg["servers"]),
                                             views.local_sources(local), local)}

    @_safe
    def read_ioc_file(self) -> dict:
        p = self._dialogs["open_file"]("ioc")
        if not p:
            return {"ok": False, "path": None}
        return {"ok": True, "text": ioc.read_file(p)}

    @_safe
    def period(self, kind: str, start_text: str, end_text: str, local: str) -> dict:
        return views.period_view(kind, start_text or "", end_text or "", bool(local), self._now())

    @_safe
    def custom_prefill(self, prev_kind: str) -> dict:
        return {"ok": True, **views.custom_prefill(prev_kind, self._now())}

    @_safe
    def tidy_when(self, text: str, end: bool) -> dict:
        return {"ok": True, "text": views.tidy_when(text or "", bool(end), self._now())}

    @_safe
    def local_folder(self) -> dict:
        p = self._dialogs["pick_folder"]("이미 받아 둔 로그 폴더 선택 (하위 폴더 이름 = 서버 이름)")
        if not p:
            return {"ok": False, "path": None}
        return {"ok": True, "path": p, "sources": [n for n, _ in views.local_sources(p)]}

    @_safe
    def missing_passwords(self, names: list, draft: dict | None = None) -> dict:
        cfg = forms.coerce_numbers(draft) if draft else self._cfg()
        return {"ok": True, "items": self._missing(cfg, [_server(cfg, n) for n in names or []])}

    @_safe
    def set_passwords(self, values: dict) -> dict:
        self._session.set_passwords(dict(values or {}))
        return {"ok": True}

    # ---------------------------------------------------------------- 점검

    @_safe
    def start_check(self, form: dict) -> dict:
        if self._runner.busy():
            raise Busy()
        cfg = self._cfg()
        retry = form.get("retry")
        if retry is not None:
            old = self._result
            if old is None:
                raise _UserError("다시 점검할 결과가 없습니다.")
            start, end, iocs, res = old.request.start, old.request.end, old.request.iocs, None
            folder = self._local_folder
            if folder:
                local, servers = [x for x in views.local_sources(folder) if x[0] in set(retry)], []
            else:
                local, servers = [], [_server(cfg, n) for n in retry]
        else:
            res = ioc.parse_text(form.get("iocs_text") or "", cfg["general"]["own_networks"],
                                 include_private=bool(form.get("include_private")))
            if not res.entries:
                raise _UserError("점검할 IP가 없습니다.")
            folder = form.get("local_folder") or ""
            start, end = views.period_range(form.get("period") or "7", form.get("start_text") or "",
                                            form.get("end_text") or "", bool(folder), self._now())
            iocs = res.entries
            local = views.local_sources(folder)
            servers = [] if folder else [_server(cfg, n) for n in form.get("servers") or []]
        if self._missing(cfg, servers):
            raise _UserError("비밀번호를 입력하세요.")
        keys = {s["name"]: cfgmod.password_key(cfg, s) for s in servers}
        passwords = {name: self._session.password_for(k) for name, k in keys.items()}
        req = CheckRequest(iocs=iocs, start=start, end=end, servers=servers, local_logs=local,
                           log_format=cfg["general"].get("local_log_format", "webtob_combined"), passwords=passwords)
        names = [s["name"] for s in servers] + [n for n, _ in local]
        meta = f"IP {len(iocs)}개 · {start:%Y-%m-%d %H:%M} ~ {end:%Y-%m-%d %H:%M} · 서버 {len(names)}대"

        def run(job):
            job.set_progress(**views.new_progress(names, meta))

            def on_event(e):
                with job.lock:
                    views.progress(e, job.progress)
                if e.kind == "server_failed" and "인증 실패" in e.message and e.server in keys:
                    # 틀린 비밀번호는 다시 쓰지 않는다 (여러 번 틀리면 계정이 잠김)
                    self._session.mark_failed(keys[e.server], passwords.get(e.server, ""))
            result = engine.run_check(req, cfg, on_event, job.cancel, on_unknown_host=job.ask_host)
            return self._finish_check(result, cfg, retry is not None, res, folder)
        return {"ok": True, "job": self._runner.start("check", run)}

    def _finish_check(self, result, cfg, retrying: bool, res, folder: str) -> dict:
        with self._lock:
            if retrying and self._result is not None:
                result.history_id = self._result.history_id
                result = engine.merge_retry(self._result, result, cfg)
            else:
                self._ioc_res, self._local_folder = res, folder
            self._result = result
            value = views.done_view(result)
            try:
                history.save_result(result, audit._user())
            except Exception as e:  # noqa: BLE001 - 이력 저장 실패가 결과 표시를 막지 않게 한다
                value["history_error"] = f"점검 이력을 저장하지 못했습니다: {e}"
            self._unsaved = True
        return value

    @_safe
    def get_job(self, job: str) -> dict:
        try:
            st = self._runner.status(job)
        except KeyError:
            raise _UserError("작업을 찾을 수 없습니다.") from None
        if st["kind"] == "check" and st["progress"]:
            st["progress"] = views.check_progress(st["progress"], st["elapsed_sec"])
        return {"ok": True, **st}

    @_safe
    def answer_hostkey(self, job: str, prompt_id: str, trust: bool) -> dict:
        try:
            self._runner.answer(job, prompt_id, bool(trust))
        except KeyError:
            raise _UserError("확인할 호스트 키가 없습니다.") from None
        return {"ok": True}

    @_safe
    def cancel_job(self, job: str) -> dict:
        try:
            self._runner.cancel(job)
        except KeyError:
            raise _UserError("작업을 찾을 수 없습니다.") from None
        return {"ok": True}

    def _shutdown(self) -> None:
        """창이 닫힐 때 본체가 부른다. 진행 중인 작업을 멈추고 걸린 질문을 거절한다."""
        self._runner.shutdown()
