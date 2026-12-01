"""탐정냥 작업 실행기: 한 번에 하나, 진행·취소·호스트 키 질문 (iptrace gui/worker.py 를 대신함)."""
import threading
import time

import pytest

from seccats.cats.detective.core.engine import Cancelled
from seccats.cats.detective.jobs import Busy, JobRunner


def _wait(runner, job, states=("done", "error", "cancelled"), timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        st = runner.status(job)
        if st["state"] in states:
            return st
        time.sleep(0.01)
    raise AssertionError(f"작업이 끝나지 않음: {runner.status(job)}")


def _wait_prompt(runner, job, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        st = runner.status(job)
        if st["prompt"]:
            return st["prompt"]
        time.sleep(0.01)
    raise AssertionError("질문이 오지 않음")


def test_job_runs_and_returns_value():
    r = JobRunner()

    def fn(job):
        job.set_progress(step=1)
        return {"answer": 42}
    job = r.start("check", fn)
    st = _wait(r, job)
    assert (st["kind"], st["state"], st["value"], st["error"]) == ("check", "done", {"answer": 42}, None)
    assert st["progress"] == {"step": 1} and st["elapsed_sec"] >= 0
    assert r.busy() is None


def test_second_job_is_refused():
    r = JobRunner()
    gate = threading.Event()
    job = r.start("check", lambda j: gate.wait(5))
    assert r.busy() == "check"
    with pytest.raises(Busy, match="진행 중인 작업이 끝나면 할 수 있습니다."):
        r.start("ai", lambda j: None)
    gate.set()
    _wait(r, job)
    r.start("ai", lambda j: None)   # 끝난 뒤에는 된다


def test_cancel_marks_cancelled():
    r = JobRunner()

    def fn(job):
        while not job.cancel.is_set():
            time.sleep(0.01)
        raise Cancelled()
    job = r.start("check", fn)
    r.cancel(job)
    assert _wait(r, job)["state"] == "cancelled"


def test_error_is_reported():
    r = JobRunner()

    def fn(job):
        raise ValueError("조회 기간은 최대 7일입니다")
    st = _wait(r, r.start("check", fn))
    assert (st["state"], st["error"]) == ("error", "조회 기간은 최대 7일입니다")


def test_prompt_round_trip():
    r = JobRunner()
    job = r.start("check", lambda j: j.ask_host("web02", "10.0.0.2", "ssh-ed25519", "SHA256:abc"))
    p = _wait_prompt(r, job)
    assert (p["server"], p["host"], p["key_type"], p["fingerprint"]) == ("web02", "10.0.0.2", "ssh-ed25519", "SHA256:abc")
    r.answer(job, p["id"], True)
    st = _wait(r, job)
    assert st["value"] is True and st["prompt"] is None


def test_prompt_rejected_answer():
    r = JobRunner()
    job = r.start("check", lambda j: j.ask_host("web02", "10.0.0.2", "ssh-ed25519", "SHA256:abc"))
    r.answer(job, _wait_prompt(r, job)["id"], False)
    assert _wait(r, job)["value"] is False


def test_prompt_times_out_as_rejected():
    r = JobRunner(hostkey_timeout=0.05)
    st = _wait(r, r.start("check", lambda j: j.ask_host("web02", "10.0.0.2", "ssh-ed25519", "SHA256:abc")))
    assert st["value"] is False and st["prompt"] is None


def test_shutdown_rejects_prompt_and_cancels():
    r = JobRunner()
    seen = {}

    def fn(job):
        seen["answer"] = job.ask_host("web02", "10.0.0.2", "ssh-ed25519", "SHA256:abc")
        seen["cancelled"] = job.cancel.is_set()
    job = r.start("check", fn)
    _wait_prompt(r, job)
    r.shutdown()
    _wait(r, job)
    assert seen == {"answer": False, "cancelled": True}


def test_unknown_job_raises():
    with pytest.raises(KeyError):
        JobRunner().status("nope")
