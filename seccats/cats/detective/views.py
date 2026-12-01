"""탐정냥 화면에 보낼 값과 문구 만들기 (iptrace gui/main_window.py 의 판단·문구를 화면과 떼어 옮김).

여기서는 계산과 문구만 하고, 그리기는 JS 가 한다. 문구는 iptrace 원본 그대로다.
"""
from __future__ import annotations

import os
from datetime import datetime

from seccats.cats.detective.core import engine

# ------------------------------------------------------------------ 입력 (IP·기간·로컬 폴더)


def local_sources(folder: str) -> list[tuple[str, str]]:
    """로컬 폴더: 하위 폴더 이름을 서버 이름으로 쓴다. 하위 폴더가 없으면 'local' 하나."""
    if not folder or not os.path.isdir(folder):
        return []
    subs = sorted(d for d in os.listdir(folder) if os.path.isdir(os.path.join(folder, d)))
    if subs:
        return [(d, os.path.join(folder, d, "*")) for d in subs]
    return [("local", os.path.join(folder, "*"))]


def ioc_view(res, include_private: bool, selected: int, total_servers: int, local: list, local_folder: str) -> dict:
    lines = res.error_lines
    if lines:
        more = f" 외 {len(lines) - 1}줄" if len(lines) > 1 else ""
        message, level = f"⚠ {lines[0]}번째 줄{more}: IP 형식 오류 (점검에서 빠짐)", "error"
    elif res.warnings:
        message, level = "⚠ " + res.warnings[0], "warn"
    else:
        message, level = "", ""
    if not res.entries:
        if res.excluded and not include_private:
            hint = f"IP {len(res.excluded)}개가 모두 사설·자사 대역이라 제외됨\n→ 점검하려면 '사설·자사 대역 IP도 점검'을 켜세요"
        elif res.errors:
            hint = "점검할 IP가 없습니다. IP 형식을 확인하세요."
        else:
            hint = "침해의심 IP를 입력하세요."
    elif not (selected or local):
        hint = ("[서버 설정] 탭에서 서버를 먼저 추가하세요." if not total_servers and not local_folder
                else "대상 서버를 하나 이상 선택하세요.")
    else:
        hint = ""
    issues = [{"line": str(ln), "value": v, "reason": why, "kind": "excluded"} for ln, v, why in res.excluded]
    issues += [{"line": str(ln), "value": tok, "reason": "IP 형식 오류", "kind": "error"} for ln, _, tok in res.errors]
    issues += [{"line": "", "value": w, "reason": "경고", "kind": "warning"} for w in res.warnings]
    return {"count": len(res.entries), "dup": res.duplicates, "excluded": len(res.excluded), "errors": len(lines),
            "error_lines": lines, "message": message, "message_level": level, "issues": issues, "hint": hint}


def period_range(kind: str, start_text: str, end_text: str, local: bool, now: datetime):
    limit = not local        # 서버를 읽을 때만 최대 7일 (로컬 폴더는 서버 부하가 없다)
    if kind == "custom":
        return engine.period_range("custom", now=now, start=engine.parse_when(start_text, now=now),
                                   end=engine.parse_when(end_text, end=True, now=now), limit=limit)
    return engine.period_range(kind, now=now, limit=limit)


def period_view(kind: str, start_text: str, end_text: str, local: bool, now: datetime) -> dict:
    try:
        s, e = period_range(kind, start_text, end_text, local, now)
    except ValueError as ex:
        msg = str(ex) if "최대" in str(ex) or "앞이어야" in str(ex) else "날짜 형식: 2026-10-21 13:00 (시작이 끝보다 앞이어야 함)"
        return {"ok": False, "error": msg}
    label = (f"{s:%Y-%m-%d} 00:00 ~ 지금" if kind == "today" else f"{s:%Y-%m-%d} 00:00 ~ 23:59" if kind == "yesterday"
             else f"{s:%Y-%m-%d %H:%M} ~ {e:%Y-%m-%d %H:%M}" if kind == "custom" else f"{s:%Y-%m-%d} ~ {e:%Y-%m-%d}")
    return {"ok": True, "label": label, "start": f"{s:%Y-%m-%d %H:%M}", "end": f"{e:%Y-%m-%d %H:%M}"}


def custom_prefill(prev_kind: str | None, now: datetime) -> dict:
    """[직접]을 누르면 보고 있던 기간(시작 00:00 ~ 그날 23:59)으로 채워, 고칠 곳만 고치게 한다."""
    if prev_kind in (None, "", "custom"):
        return {"start_text": None, "end_text": None}
    try:
        s, e = engine.period_range(prev_kind, now=now)
    except ValueError:
        return {"start_text": None, "end_text": None}
    return {"start_text": s.strftime("%Y-%m-%d %H:%M"), "end_text": e.strftime("%Y-%m-%d") + " 23:59"}


def tidy_when(text: str, end: bool, now: datetime) -> str:
    """짧게 쓴 날짜(10/21, 1021, 어제 …)를 2026-10-21 00:00 모양으로 고친다. 못 읽으면 그대로 둔다."""
    try:
        return engine.parse_when(text, end=end, now=now).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return text


# ------------------------------------------------------------------ 진행 (점검 중)


def new_progress(names: list[str], meta: str) -> dict:
    return {"meta": meta, "servers": {n: {"pct": 0, "text": "대기", "state": "wait", "matched": 0} for n in names}}


def progress(e, state: dict) -> None:
    """engine Event 하나를 서버별 진행에 반영한다 (원본 on_event)."""
    p = state["servers"].setdefault(e.server, {"pct": 0, "text": "", "state": "run", "matched": 0})
    if e.kind == "server_started":
        p.update(state="run", text=f"파일 {e.files}개 확인 중")
    elif e.kind == "file_progress":
        p.update(pct=min(99, int(e.file_index - 1) * 100 // max(1, e.files)) if e.files else 0, state="run",
                 text=f"{e.file_name} ({e.file_index}/{e.files})", matched=e.matched)
    elif e.kind == "server_done":
        msg = e.message[len(e.server):].strip() if e.message.startswith(e.server) else e.message.split(": ", 1)[-1]
        p.update(pct=100, state="done", text=msg, matched=e.matched)
    elif e.kind == "server_failed":
        p.update(pct=100, state="fail", text=f"실패: {e.message}")


def check_progress(state: dict, elapsed: int) -> dict:
    servers = state.get("servers", {})
    vals = [100 if p["state"] in ("done", "fail") else p["pct"] for p in servers.values()]
    total = int(sum(vals) / max(1, len(vals)))
    remain = int(elapsed * (100 - total) / total) if 3 < total < 100 else None
    return {"meta": state.get("meta", ""), "total_pct": total, "remaining_sec": remain,
            "servers": [{"name": n, "pct": p["pct"], "text": p["text"], "state": p["state"]} for n, p in servers.items()],
            "matched_lines": sum(p.get("matched", 0) for p in servers.values())}


def done_view(result) -> dict:
    """점검 완료 대화상자 (원본 DoneDialog)."""
    c = result.summary_counts()
    took = (result.finished - result.started) if result.finished else None
    ok = [s for s in result.servers if s.ok]
    return {"ip_count": c["iocs"], "duration": str(took).split(".")[0] if took else "",
            "accessed": c["accessed"], "with_404": c["with_404"], "with_500": c["with_500"], "danger": c["danger"],
            "failed": [{"name": s.name, "reason": s.reason} for s in result.failed_servers],
            "parse_lines": sum(s.parse_errors for s in ok), "parse_in_result": sum(s.unparsed_matched for s in ok)}
