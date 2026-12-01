"""탐정냥 작업 실행기 (iptrace gui/worker.py 를 대신함).

점검·연결 테스트·AI 분석·메일은 iptrace 처럼 한 번에 하나만 돈다. 작업 함수는 데몬 스레드에서 돌고,
화면(JS)은 status() 로 진행·질문·결과를 묻는다. 처음 보는 호스트 키는 작업 스레드가 질문을 걸어 두고
answer() 가 올 때까지(최대 hostkey_timeout 초) 기다린다. 답이 없으면 거절(그 서버만 실패).
"""
from __future__ import annotations

import copy
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from seccats.cats.detective.core.engine import Cancelled

HOSTKEY_TIMEOUT_SEC = 300.0   # 냅냥과 같은 5분


class Busy(Exception):
    def __init__(self) -> None:
        super().__init__("진행 중인 작업이 끝나면 할 수 있습니다.")


@dataclass
class _Prompt:
    id: str
    server: str
    host: str
    key_type: str
    fingerprint: str
    event: threading.Event = field(default_factory=threading.Event)
    trust: bool = False


class Job:
    def __init__(self, kind: str, hostkey_timeout: float) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.kind = kind
        self.cancel = threading.Event()
        self.lock = threading.Lock()
        self.progress: dict = {}
        self.state = "running"
        self.value: Any = None
        self.error: str | None = None
        self.started = time.monotonic()
        self.finished: float | None = None
        self._prompts: list[_Prompt] = []
        self._hostkey_timeout = hostkey_timeout

    def set_progress(self, **values) -> None:
        with self.lock:
            self.progress.update(values)

    def ask_host(self, server: str, host: str, key_type: str, fingerprint: str) -> bool:
        """작업 스레드에서 불린다 (engine 의 on_unknown_host). 신뢰하면 True."""
        p = _Prompt(uuid.uuid4().hex[:12], server, host, key_type, fingerprint)
        with self.lock:
            if self.cancel.is_set():
                return False
            self._prompts.append(p)
        answered = p.event.wait(self._hostkey_timeout)
        with self.lock:
            if p in self._prompts:
                self._prompts.remove(p)
        return p.trust if answered else False

    def answer(self, prompt_id: str, trust: bool) -> None:
        with self.lock:
            match = [p for p in self._prompts if p.id == prompt_id]
            if not match:
                raise KeyError(prompt_id)
            self._prompts.remove(match[0])
        match[0].trust = bool(trust)
        match[0].event.set()

    def reject_all(self) -> None:
        with self.lock:
            pending, self._prompts = self._prompts, []
        for p in pending:
            p.event.set()

    def status(self) -> dict:
        with self.lock:
            p = self._prompts[0] if self._prompts else None
            end = self.finished if self.finished is not None else time.monotonic()
            return {
                "kind": self.kind, "state": self.state, "elapsed_sec": int(end - self.started),
                "prompt": {"id": p.id, "server": p.server, "host": p.host, "key_type": p.key_type,
                           "fingerprint": p.fingerprint} if p else None,
                "progress": copy.deepcopy(self.progress), "value": self.value, "error": self.error,
            }


class JobRunner:
    def __init__(self, hostkey_timeout: float = HOSTKEY_TIMEOUT_SEC) -> None:
        self._hostkey_timeout = hostkey_timeout
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._current: Job | None = None

    def busy(self) -> str | None:
        with self._lock:
            return self._current.kind if self._current else None

    def start(self, kind: str, fn: Callable[[Job], Any]) -> str:
        with self._lock:
            if self._current is not None:
                raise Busy()
            job = Job(kind, self._hostkey_timeout)
            self._jobs[job.id] = job
            self._current = job
        threading.Thread(target=self._run, args=(job, fn), daemon=True, name=f"detective-{kind}").start()
        return job.id

    def _run(self, job: Job, fn: Callable[[Job], Any]) -> None:
        state, value, error = "done", None, None
        try:
            value = fn(job)
        except Cancelled:
            state = "cancelled"
        except Exception as e:  # noqa: BLE001 - 작업 오류는 화면에 문구로 보여 준다
            state, error = "error", str(e) or type(e).__name__
        finally:
            job.reject_all()
            with job.lock:
                job.state, job.value, job.error = state, value, error
                job.finished = time.monotonic()
            with self._lock:
                if self._current is job:
                    self._current = None

    def job(self, job_id: str) -> Job:
        with self._lock:
            return self._jobs[job_id]

    def status(self, job_id: str) -> dict:
        return self.job(job_id).status()

    def answer(self, job_id: str, prompt_id: str, trust: bool) -> None:
        self.job(job_id).answer(prompt_id, trust)

    def cancel(self, job_id: str) -> None:
        job = self.job(job_id)
        job.cancel.set()
        job.reject_all()

    def shutdown(self) -> None:
        """창이 닫힐 때: 진행 중인 작업을 취소하고 걸린 질문을 모두 거절한다."""
        with self._lock:
            job = self._current
        if job is not None:
            job.cancel.set()
            job.reject_all()
