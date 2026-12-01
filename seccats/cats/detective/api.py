"""탐정냥 pywebview js_api (pywebview.api.detective.*).

iptrace 의 tkinter 화면이 하던 일 중 판단·문구는 여기(views·forms)서, 그리기는 JS 가 한다.
오래 걸리는 일은 JobRunner 가 한 번에 하나만 돌리고, JS 는 get_job 으로 진행을 묻는다.
pywebview 는 공개 메서드·공개 속성을 모두 노출하므로 내부 상태는 _ 로 시작한다.
"""
from __future__ import annotations

import functools
import inspect
import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable

from seccats.cats.detective import dialogs as dialogmod
from seccats.cats.detective import conntest, forms, legacy, paths, views
from seccats.cats.detective.core import ai, audit, engine, history, ioc, mailer, report, report_html
from seccats.cats.detective.core.parser import EXAMPLES, FORMAT_HELP, LogParser, detect_format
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


# 보고서 저장·이메일 보내기 전에 AI 분석을 할 때 쓰는 문구 (원본 main_window SAVE_MODE·MAIL_MODE)
_MODES = {
    "save": {"act": "저장", "title": "보고서 저장", "before": "저장하기 전에", "obj": "보고서",
             "next": "끝나면 저장합니다", "none": "저장하지 않았습니다", "sub": "", "go": "저장합니다"},
    "mail": {"act": "보내기", "title": "이메일 보내기", "before": "보내기 전에", "obj": "첨부 보고서",
             "next": "끝나면 이메일 보내기 창을 엽니다", "none": "보내지 않았습니다",
             "sub": "다 받으면 이메일 보내기 창을 엽니다.", "go": "이메일 보내기 창을 엽니다"},
}


def _attach_name(name: str) -> str:
    """첨부 파일 이름: 파일 이름에 쓸 수 없는 글자를 빼고 .html 로 끝나게 (원본 EmailDialog)."""
    name = re.sub(r'[\\/:*?"<>|]', "", name or "").strip()
    if name and not name.lower().endswith(".html"):
        name += ".html"
    return name


def _ai_outcome(jobs, got: list, errs: list, stopped: bool, m: dict) -> dict:
    """AI 일괄 분석이 끝난 뒤 보여 줄 문구 (원본 _ai_then.done)."""
    total = len(jobs)
    missed = [s.ioc_key for s, _ in jobs if s.ioc_key not in got]
    why = "\n\n" + "\n".join(f"{k}: {e}" for k, e in errs[:3]) if errs else ""
    slow = any("시간 초과" in e for _, e in errs)
    kind, msg = "", ""
    if missed and stopped:
        kind = "stopped"
        msg = (f"AI 분석을 중지했습니다. {total}개 중 {len(got)}개를 받았습니다. "
               f"받지 못한 {len(missed)}개 IP는 AI 내용 없이 {m['go']}." + why)
    elif missed:
        kind = "retry"
        msg = (f"AI 분석 {total}개 중 {len(got)}개를 받았습니다. 받지 못한 IP가 {len(missed)}개 있습니다." + why
               + ("\n\nAI 서버가 바쁘거나 그 요청에 처음 답할 때는 느릴 수 있어, 다시 시도하면 될 때가 많습니다. "
                  "자주 그러면 [서버 설정] > AI 분석에서 시간 제한을 늘리세요." if slow else "")
               + f"\n\n[예] 받지 못한 IP 다시 시도    [아니요] 그 IP는 AI 내용 없이 {m['act']}    "
                 f"[취소] {m['act']} 안 함 (받은 분석은 남습니다)")
    return {"received": len(got), "total": total, "got": got, "missed": missed,
            "failed": [{"ip": k, "error": e} for k, e in errs], "stopped": stopped, "timeout_hint": slow,
            "kind": kind, "message": msg, "none_text": f"{m['none']}. 받은 AI 분석은 남아 있습니다."}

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

    # ---------------------------------------------------------------- 결과·보고서

    def _need_result(self):
        if self._result is None:
            raise _UserError("점검 결과가 없습니다.")
        return self._result

    @_safe
    def get_result(self, server: str) -> dict:
        with self._lock:
            result = self._need_result()
            cfg = self._cfg()
            v = views.result_view(result, server or "", cfg)
        return {"ok": True, **v, "unsaved": self._unsaved, "ai_enabled": bool(cfg["ai"].get("enabled")),
                "email_enabled": bool(cfg["email"].get("enabled"))}

    @_safe
    def get_ip(self, ip: str, server: str, status: str) -> dict:
        with self._lock:
            result = self._need_result()
            try:
                return {"ok": True, **views.ip_view(result, ip, server or "", status or "all", self._cfg())}
            except KeyError:
                raise _UserError("그 IP는 이번 점검에 없습니다.") from None

    @_safe
    def parse_errors(self) -> dict:
        with self._lock:
            return {"ok": True, **views.parse_errors_view(self._need_result())}

    @_safe
    def copy_logs(self, ip: str, server: str, status: str) -> dict:
        if not ip:
            raise _UserError("먼저 IP를 고르세요.")
        with self._lock:
            text, n = views.copy_logs_text(self._need_result(), ip, server or "", status or "all")
        return {"ok": True, "text": text, "count": n}

    @_safe
    def reply_text(self) -> dict:
        with self._lock:
            return {"ok": True, "text": report.reply_text(self._need_result())}

    @_safe
    def pick_report_path(self) -> dict:
        """[보고서 저장...]: 파일 이름을 먼저 고른다 (그다음 AI 분석, 그다음 save_report — iptrace 와 같은 순서)."""
        result = self._need_result()
        folder = paths.resolve(self._cfg()["general"].get("save_dir") or "out")
        folder.mkdir(parents=True, exist_ok=True)
        p = self._dialogs["save_file"](report.default_filename(result), "report", str(folder))
        return {"ok": True, "path": p} if p else {"ok": False, "path": None}

    @_safe
    def save_report(self, path: str) -> dict:
        if self._runner.busy():
            raise _UserError("AI 분석이 끝나면 저장할 수 있습니다.")
        cfg = self._cfg()
        note = ""
        if str(path).lower().endswith(".xlsx") and not report.has_xlsx():
            note = ("엑셀 저장 모듈(openpyxl)이 설치되지 않아 CSV 파일(엑셀에서 열림)로 저장합니다.\n"
                    f"저장 폴더: {os.path.splitext(path)[0]}_csv")
        with self._lock:
            result = self._need_result()
            try:
                kind, saved = report.save(result, path, mask=cfg["report"].get("mask_query", False),
                                          ioc_result=self._ioc_res)
            except PermissionError:
                raise _UserError("파일을 저장할 수 없습니다. 같은 파일이 엑셀에서 열려 있으면 닫고 다시 시도하세요.") from None
            shown = os.path.dirname(saved[0]) if kind == "csv" else saved
            result.saved_path = shown
            audit.log_save(shown)
            self._unsaved = False
        return {"ok": True, "kind": kind, "path": saved[0] if kind == "csv" else saved, "shown": shown, "note": note}

    @_safe
    def open_path(self, path: str, folder: bool) -> dict:
        self._dialogs["open_path"](os.path.dirname(path) if folder else path)
        return {"ok": True}

    # ---------------------------------------------------------------- 연결 테스트

    @_safe
    def start_connection_test(self, names: list, draft: dict | None = None, passwords: dict | None = None) -> dict:
        if self._runner.busy():
            raise Busy()
        cfg = forms.coerce_numbers(draft) if draft else self._cfg()
        servers = [_server(cfg, n) for n in names or []]
        if not servers:
            raise _UserError("연결 테스트할 서버를 고르세요 (로컬 폴더 모드에서는 필요 없습니다).")
        for s in servers:
            if not s.get("host") or not cfgmod.effective_ssh(cfg, s).get("user"):
                raise _UserError("SSH 주소와 계정을 먼저 입력하세요.")
        if passwords:
            forms.apply_secrets(cfg, {"passwords": passwords}, self._session)
        if self._missing(cfg, servers):
            raise _UserError("비밀번호를 입력하세요.")
        session = self._session

        class _Main:   # conntest 가 쓰는 비밀번호 창구 (iptrace 의 MainWindow.pw_for / mark_auth_failed)
            @staticmethod
            def pw_for(server, c=None):
                return session.password_for(cfgmod.password_key(c or cfg, server))

            @staticmethod
            def mark_auth_failed(server, pw, c=None):
                session.mark_failed(cfgmod.password_key(c or cfg, server), pw or "")

        def run(job):
            rows = conntest.run_connection_test(None, job.cancel, job.ask_host, servers, _Main, cfg)
            return views.conn_rows(rows)
        return {"ok": True, "job": self._runner.start("connection_test", run)}

    # ---------------------------------------------------------------- 점검 이력

    @_safe
    def list_history(self, q: str) -> dict:
        self._ready()
        q = (q or "").strip()
        return {"ok": True, **views.history_rows(history.list_checks(q), q, history.ip_history(q) if q else None)}

    @_safe
    def get_history(self, check_id: int) -> dict:
        self._ready()
        rec = history.get(int(check_id))
        if rec is None:
            raise _UserError("점검 이력을 찾을 수 없습니다.")
        return {"ok": True, **views.history_detail(rec), "review_states": list(history.REVIEW_STATES)}

    @_safe
    def save_review(self, check_id: int, review: str, memo: str) -> dict:
        self._ready()
        if review not in history.REVIEW_STATES:
            raise _UserError(f"검토 상태가 올바르지 않습니다: {review}")
        history.update_review(int(check_id), review, memo or "")
        return {"ok": True, "message": "검토 내용을 저장했습니다."}

    @_safe
    def delete_history(self, check_id: int) -> dict:
        self._ready()
        history.delete(int(check_id))
        return {"ok": True}

    # ---------------------------------------------------------------- 판정 기준·로그 형식

    @_safe
    def signature_info(self, path: str) -> dict:
        self._ready()
        try:
            sig = Signatures.load(paths.resolve(path or "rules/signatures.json"))
        except (OSError, ValueError) as e:
            return {"ok": True, "error": f"시그니처 파일을 읽을 수 없습니다: {e}"}
        return {"ok": True, "count": sig.rule_count, "version": sig.version,
                "text": f"● 규칙 {sig.rule_count}개 사용 중 · 버전 {sig.version}"}

    @_safe
    def format_help(self) -> dict:
        return {"ok": True, "help": [{"token": t, "text": d} for t, d in FORMAT_HELP],
                "examples": [{"name": k, "label": lb, "pattern": f} for k, lb, f in EXAMPLES]}

    @_safe
    def try_format(self, pattern: str, sample: str) -> dict:
        """형식 편집 창의 [시험] (원본 FormatDialog.test 문구)."""
        try:
            p = LogParser(pattern or "")
        except Exception as e:  # noqa: BLE001
            return {"ok": True, "line": f"형식 오류: {e}", "level": "fail"}
        lines = [x for x in (sample or "").splitlines() if x.strip()]
        if not lines:
            return {"ok": True, "line": "샘플 줄을 넣으세요.", "level": "warn"}
        got_all = [p.parse(x) for x in lines]
        r = next((x for x in got_all if x), None)
        n = sum(1 for x in got_all if x)
        if not r:
            return {"ok": True, "line": f"✖ 이 형식으로 샘플 줄을 읽지 못했습니다 (0/{len(lines)}줄).", "level": "fail"}
        # 읽은 값만 보여 준다 (웹 로그가 아니면 요청·응답 칸이 없다)
        got = [f"IP={r.remote_ip}", f"시간={r.time:%Y-%m-%d %H:%M:%S}" if r.time else "",
               f"{r.method} {r.url[:50]}".strip(), f"응답={r.status}" if r.status is not None else "",
               f"크기={r.bytes}" if r.bytes else "", f"UA={r.user_agent[:30]}" if r.user_agent else "",
               f"XFF={', '.join(r.xff)}" if r.xff else ""]
        text = f"{'✔' if n == len(lines) else '△'} {n}/{len(lines)}줄 일치 · 예: " + "  ".join(x for x in got if x)
        warn = n != len(lines)
        if r.time is None:
            text += "\n△ 시간을 읽지 못했습니다. 기간 필터가 적용되지 않으니 %t 또는 %{...}t를 확인하세요."
            warn = True
        if not r.method and r.status is None:
            text += "\n· 요청·응답 코드가 없는 로그입니다 (웹 로그가 아니면 정상). 404·500·공격 판정은 하지 않습니다."
        return {"ok": True, "line": text, "level": "warn" if warn else "ok"}

    @_safe
    def auto_format(self, sample: str, formats: dict) -> dict:
        """형식 편집 창의 [자동 확인] (원본 FormatDialog.auto)."""
        lines = [x for x in (sample or "").splitlines() if x.strip()]
        if not lines:
            raise _UserError("샘플 줄을 넣으세요.")
        best = detect_format(lines, {"log_formats": dict(formats or {})})[0]
        if not best[2]:
            raise _UserError("✖ 맞는 기본 형식이 없습니다. [예시 넣기]에서 비슷한 형식을 고른 뒤 고쳐 보세요.")
        tried = self.try_format(best[1], sample)
        return {"ok": True, "name": best[0], "pattern": best[1], "is_new": best[0] not in (formats or {}),
                "line": tried["line"], "level": tried["level"]}

    # ---------------------------------------------------------------- AI 분석

    def _summary(self, result, ip: str):
        s = next((x for x in result.summaries if x.ioc_key == ip), None)
        if s is None:
            raise _UserError("그 IP는 이번 점검에 없습니다.")
        return s

    def _ai_key(self, aicfg: dict) -> str:
        """이번 실행에서 입력한 키, 없으면 [키 저장]으로 암호화해 둔 키."""
        if not self._session.ai_key and aicfg.get("key_saved"):
            try:
                self._session.ai_key = ai.unprotect(aicfg["key_saved"])
            except (OSError, ValueError, AttributeError):
                raise _UserError("저장된 API 키를 풀지 못했습니다. [서버 설정] > AI 분석에서 키를 다시 입력하세요.") from None
        return self._session.ai_key

    def _ai_url(self, aicfg: dict) -> str:
        try:
            url = ai.endpoint(aicfg)
            if aicfg.get("api") == "anthropic" and not (aicfg.get("model") or "").strip():
                raise ai.AiError(ai.NEED_MODEL)
        except ai.AiError as e:
            raise _UserError(str(e)) from None
        return url

    def _note_view(self, result, ip: str) -> dict:
        note = result.ai_notes[ip]
        s = next((x for x in result.summaries if x.ioc_key == ip), None)
        grade = s.grade if s else "-"
        sub = (f"참고용 분석입니다. 위험도는 규칙 판정({grade})을 따르세요.  ·  모델 {note.model or '기본'}  ·  "
               f"{note.lines_sent}/{note.lines_total}줄 보냄  ·  민감값 {'가림' if note.masked else '안 가림'}  ·  "
               f"{note.elapsed:.0f}초  ·  {note.time:%m-%d %H:%M}" if note.time else "")
        return {"title": f"AI 분석 · {ip}", "sub": sub, "answer": note.text, "prompt": note.prompt, "grade": grade}

    @_safe
    def ai_prepare(self, ip: str, force: bool) -> dict:
        """[AI 분석]: 받은 분석이 있으면 그것을, 없으면 키가 필요한지·보내기 확인이 필요한지 알려 준다 (원본 run_ai)."""
        with self._lock:
            result = self._need_result()
            if ip in result.ai_notes and not force:
                return {"ok": True, "note": self._note_view(result, ip), "need_key": False, "confirm": None}
            s = self._summary(result, ip)
            recs = [r for r in result.records if r.ioc_key == ip]
        aicfg = dict(self._cfg()["ai"])
        url = self._ai_url(aicfg)
        key = self._ai_key(aicfg)
        host = url.split("/")[2]
        confirm = None
        if host not in self._session.ai_hosts:
            p = ai.build_prompt(s, recs, int(aicfg.get("max_lines") or 60), bool(aicfg.get("mask", True)))
            confirm = {"host": host, "lines": p.lines_sent, "groups": p.groups_sent, "masked": p.masked,
                       "text": f"{ip}의 로그 {p.lines_sent}줄(같은 요청은 묶어 {p.groups_sent}줄)과 규칙 판정을 AI 서버로 보냅니다.\n\n"
                               f"주소: {host}\n민감값 가림: {'켜짐' if p.masked else '꺼짐'}\n\n"
                               "보낼까요? (이번 실행 동안 이 주소는 다시 묻지 않습니다)"}
        return {"ok": True, "note": None, "need_key": not key and bool((aicfg.get("key_header") or "").strip()),
                "key_label": f"AI API 키 · {url}", "confirm": confirm, "timeout": aicfg.get("timeout")}

    @_safe
    def set_ai_key(self, key: str) -> dict:
        Session.check_ascii(key or "")
        self._session.ai_key = (key or "").strip()
        return {"ok": True}

    @_safe
    def confirm_ai_host(self, host: str) -> dict:
        self._session.ai_hosts.add(host)
        return {"ok": True}

    @_safe
    def ai_note(self, ip: str) -> dict:
        with self._lock:
            result = self._need_result()
            if ip not in result.ai_notes:
                raise _UserError("AI 분석을 아직 받지 않았습니다.")
            return {"ok": True, **self._note_view(result, ip)}

    @_safe
    def ai_pending(self, mode: str) -> dict:
        """보고서 저장·이메일 전에 AI 분석을 아직 받지 않은 IP (원본 _ai_before 의 질문 문구)."""
        m = _MODES.get(mode, _MODES["save"])
        cfg = self._cfg()
        aicfg = cfg["ai"]
        with self._lock:
            result = self._need_result()
            todo = [s.ioc_key for s in result.summaries if s.accessed and s.ioc_key not in result.ai_notes] \
                if aicfg.get("enabled") else []
            done_n = len(result.ai_notes)
        if not todo:
            return {"ok": True, "count": 0, "preview": [], "analyzed": done_n, "mode": m, "message": "", "ips": []}
        try:
            host = ai.endpoint(aicfg).split("/")[2]
        except ai.AiError:
            host = "(주소 설정 확인 필요)"
        names = ", ".join(todo[:5]) + (f" 외 {len(todo) - 5}개" if len(todo) > 5 else "")
        act = m["act"]
        msg = (f"AI 분석을 아직 하지 않은 IP가 {len(todo)}개 있습니다.\n{names}\n\n"
               f"{m['before']} AI로 분석해서 {m['obj']}에 넣을까요?"
               + (f" (이미 분석한 {done_n}개는 받은 결과를 그대로 넣습니다)" if done_n else "") + "\n\n"
               f"주소: {host}\n보내는 로그: IP마다 최대 {aicfg.get('max_lines')}줄 · "
               f"민감값 가림 {'켜짐' if aicfg.get('mask', True) else '꺼짐'}\n\n"
               f"[예] 분석한 뒤 {act}    [아니요] AI 분석 없이 {act}    [취소] {act} 안 함")
        return {"ok": True, "count": len(todo), "preview": todo[:5], "ips": todo, "analyzed": done_n, "host": host,
                "max_lines": aicfg.get("max_lines"), "masked": bool(aicfg.get("mask", True)), "mode": m,
                "message": msg, "timeout": aicfg.get("timeout")}

    @_safe
    def start_ai(self, ips: list, mode: str) -> dict:
        """IP 들을 차례로 AI 에 보낸다 (원본 run_ai·_ai_then). 받은 의견은 결과에 넣고, 실패한 IP 는 건너뛴다."""
        if self._runner.busy():
            raise Busy()
        m = _MODES.get(mode or "", _MODES["save"])
        aicfg = dict(self._cfg()["ai"])
        url = self._ai_url(aicfg)
        key = self._ai_key(aicfg)
        if not key and (aicfg.get("key_header") or "").strip():
            raise _UserError("AI API 키를 입력하세요.")
        with self._lock:
            result = self._need_result()
            jobs = [(self._summary(result, ip), [r for r in result.records if r.ioc_key == ip]) for ip in ips or []]
        self._session.ai_hosts.add(url.split("/")[2])     # 확인 창에서 이미 물었다
        masked = bool(aicfg.get("mask", True))

        def run(job):
            got, errs = [], []
            for i, (s, rs) in enumerate(jobs, 1):
                if job.cancel.is_set():
                    break
                job.set_progress(index=i, total=len(jobs), ip=s.ioc_key)
                try:
                    note = ai.analyze(aicfg, key, s, rs)
                except Exception as e:  # noqa: BLE001 - 한 IP가 실패해도 나머지는 계속 보낸다
                    err = str(e) if isinstance(e, ai.AiError) else f"{type(e).__name__}: {e}"
                    errs.append((s.ioc_key, err))
                    audit.log_ai(s.ioc_key, url, 0, masked, False, err)
                    if len(errs) >= 2 and not got:             # 처음부터 연달아 실패하면 설정 문제로 보고 멈춘다
                        break
                    continue
                with self._lock:
                    result.ai_notes[s.ioc_key] = note
                audit.log_ai(s.ioc_key, url, note.lines_sent, note.masked, True)
                got.append(s.ioc_key)
            return _ai_outcome(jobs, got, errs, job.cancel.is_set(), m)
        return {"ok": True, "job": self._runner.start("ai", run)}

    @_safe
    def test_ai(self, ai_draft: dict, key: str) -> dict:
        """[AI 분석] 설정의 연결 테스트 (저장 전 값으로)."""
        if self._runner.busy():
            raise Busy()
        aicfg = forms.coerce_numbers({"ai": dict(ai_draft or {})})["ai"]
        key = (key or "").strip()
        Session.check_ascii(key)
        if not key:
            saved = self._cfg()["ai"]
            key = self._ai_key(dict(aicfg, key_saved=saved.get("key_saved", "")) if aicfg.get("key_saved") is True
                               else aicfg)

        def run(job):
            try:
                return {"ok": True, "line": ai.test_connection(aicfg, key)}
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "line": f"연결 실패: {e}"}
        return {"ok": True, "job": self._runner.start("ai_test", run)}

    # ---------------------------------------------------------------- 이메일

    def _mail_token(self, em: dict) -> str:
        """이번 실행에서 입력한 토큰, 없으면 [토큰 저장]으로 암호화해 둔 토큰."""
        if not self._session.mail_token and em.get("token_saved"):
            try:
                self._session.mail_token = ai.unprotect(em["token_saved"])
            except (OSError, ValueError, AttributeError):
                raise _UserError("저장된 인증 토큰을 풀지 못했습니다. [서버 설정] > 이메일에서 토큰을 다시 입력하세요.") from None
        return self._session.mail_token

    def _attachment(self, result, em: dict) -> tuple[bytes, str]:
        try:
            html = report_html.build_html(result, mask=bool(em.get("mask_report", True)),
                                          ioc_result=self._ioc_res).encode("utf-8")
            err = "" if len(html) <= mailer.MAX_FILE else (
                f"보고서가 10MB를 넘어 첨부할 수 없습니다 ({len(html) / 1e6:.1f}MB). [보고서 저장]으로 저장해 따로 전달하세요.")
        except Exception as e:  # noqa: BLE001 - 첨부만 빠지고 본문은 보낼 수 있게
            html, err = b"", f"보고서를 만들지 못했습니다: {type(e).__name__}: {e}"
        return html, err

    @_safe
    def email_draft(self) -> dict:
        em = dict(self._cfg()["email"])
        aicfg = self._cfg()["ai"]
        with self._lock:
            result = self._need_result()
            html, err = self._attachment(result, em)
            pending = [s for s in result.summaries if s.accessed and s.ioc_key not in result.ai_notes] \
                if aicfg.get("enabled") else []
            title = report.email_title(result, em.get("title_prefix", ""))
            name = report.attachment_filename(result, em.get("title_prefix", ""))   # 첨부 파일 이름에도 제목 앞말
        size = f"{len(html) / 1024:.0f}KB" if len(html) < 1024 * 1024 else f"{len(html) / 1e6:.1f}MB"
        return {"ok": True, "to": em.get("to", ""), "cc": em.get("cc", ""), "title": title, "memo": report.MEMO,
                "attach_name": name, "attach_size": size, "attach_error": err, "pending_ai": len(pending),
                "note": f"AI 분석을 받지 않은 IP {len(pending)}개는 AI 내용 없이 첨부됩니다." if pending else ""}

    @_safe
    def email_preview(self, memo: str, attach_name: str, attach: bool) -> dict:
        with self._lock:
            return {"ok": True, "text": report.email_text(self._need_result(), memo or "",
                                                          (attach_name or "") if attach else "")}

    @_safe
    def need_mail_token(self) -> dict:
        em = self._cfg()["email"]
        return {"ok": True, "need": not self._mail_token(em) and bool((em.get("token_header") or "").strip())}

    @_safe
    def set_mail_token(self, token: str) -> dict:
        Session.check_ascii(token or "")
        self._session.mail_token = (token or "").strip()
        return {"ok": True}

    @_safe
    def send_email(self, form: dict) -> dict:
        """[이메일 보내기]의 [보내기] (원본 _email_compose 뒷부분)."""
        if self._runner.busy():
            raise _UserError("진행 중인 작업이 끝나면 보낼 수 있습니다.")
        if not (form.get("to") or "").strip():
            raise _UserError("받는 사람을 넣으세요.")
        if not (form.get("title") or "").strip():
            raise _UserError("제목을 넣으세요.")
        em = dict(self._cfg()["email"])
        attach = bool(form.get("attach"))
        with self._lock:
            result = self._need_result()
            name = _attach_name(form.get("attach_name") or "") or report.attachment_filename(
                result, em.get("title_prefix", ""))
            html, err = self._attachment(result, em) if attach else (b"", "")
            if attach and err:
                raise _UserError(err)
            # 본문은 요약 카드·IP 표가 든 HTML (규격상 text/html 허용). 전할 말만 사용자가 고친다
            body = report.email_html(result, form.get("memo") or "", name if attach else "")
        token = self._mail_token(em)
        if not token and (em.get("token_header") or "").strip():
            raise _UserError("메일 발송 API 인증 토큰을 입력하세요.")
        try:
            url = mailer.endpoint(em)
            to, cc = mailer.split_addrs(form.get("to") or ""), mailer.split_addrs(form.get("cc") or "")
            req = mailer.build_request(em, to, cc, form["title"], body, [(name, html)] if attach else [],
                                       content_type="text/html")
        except mailer.MailError as e:
            raise _UserError(str(e)) from None

        def run(job):
            try:
                r = mailer.send(em, token, req)
            except Exception as e:  # noqa: BLE001
                audit.log_email(url, req.get("ordNo", ""), len(to), len(cc), attach, False, error=str(e))
                raise _UserError(f"이메일을 보내지 못했습니다.\n\n{e}" if isinstance(e, mailer.MailError)
                                 else f"이메일 보내는 중 오류: {type(e).__name__}: {e}") from None
            audit.log_email(url, r.ord_no, len(to), len(cc), attach, True, r.tr_no)
            return {"n_to": len(to), "n_cc": len(cc), "attached": attach, "status": r.status, "tr_no": r.tr_no,
                    "ord_no": r.ord_no,
                    "toast": f"이메일을 보냈습니다 (받는 사람 {len(to)}명{', 보고서 첨부' if attach else ''}).",
                    "info": f"이메일을 보냈습니다.\n\n받는 사람: {', '.join(to)}" + (f"\n참조: {', '.join(cc)}" if cc else "")
                            + f"\n첨부: {name if attach else '없음'}\n처리 상태: {r.status or '-'} · "
                              f"거래번호: {r.tr_no or '-'} · 주문번호: {r.ord_no}"}
        return {"ok": True, "job": self._runner.start("mail", run)}

    @_safe
    def send_test_mail(self, email_draft: dict, sender: str, to: str, token: str) -> dict:
        """[이메일] 설정의 [시험 메일 보내기] (원본 settings_page.test_mail)."""
        if self._runner.busy():
            raise Busy()
        missing = [n for n, v in (("발신자", sender), ("받는 사람", to)) if not (v or "").strip()]
        if missing:
            raise _UserError(f"{', '.join(missing)}을(를) 넣으세요.")
        em = forms.coerce_numbers({"email": dict(email_draft or {})})["email"]
        if em.get("token_saved") is True:
            em["token_saved"] = self._cfg()["email"].get("token_saved", "")
        token = (token or "").strip()
        Session.check_ascii(token)
        try:
            url = mailer.endpoint(em)
            token = token or self._mail_token(em)
            to_list = mailer.split_addrs(to)
            body = mailer.build_request(dict(em, sender=sender.strip()), to_list, [],
                                        f"{em.get('title_prefix', '')} 시험 메일".strip(),
                                        "IPtrace 메일 발송 설정 확인용 시험 메일입니다.")
        except mailer.MailError as e:
            raise _UserError(str(e)) from None

        def run(job):
            try:
                r = mailer.send(em, token, body)
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "line": f"보내기 실패: {e}"}
            audit.log_email(url, r.ord_no, len(to_list), 0, False, True, r.tr_no)
            return {"ok": True, "line": f"보냈습니다 ({r.elapsed:.1f}초, 받는 사람 {len(to_list)}명) · 처리 상태 "
                                        f"{r.status or '-'} · 거래번호 {r.tr_no or '-'}. 받은편지함을 확인하세요."}
        return {"ok": True, "job": self._runner.start("mail_test", run)}

    def _shutdown(self) -> None:
        """창이 닫힐 때 본체가 부른다. 진행 중인 작업을 멈추고 걸린 질문을 거절한다."""
        self._runner.shutdown()
