"""탐정냥 화면에 보낼 값과 문구 만들기 (iptrace gui/main_window.py 의 판단·문구를 화면과 떼어 옮김).

여기서는 계산과 문구만 하고, 그리기는 JS 가 한다. 문구는 iptrace 원본 그대로다.
"""
from __future__ import annotations

import os
from datetime import datetime

from seccats.cats.detective.core import aggregator, engine
from seccats.cats.detective.core.detector import ATTACK_TAGS, TAG_LABELS
from seccats.cats.detective.core.models import NOT_FOUND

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


# ------------------------------------------------------------------ 결과 (원본 build_result·fill_detail)

MAX_DETAIL_ROWS = 500
STATUS_FILTERS = (("all", "전체"), ("2", "2xx"), ("3", "3xx"), ("4", "4xx"), ("404", "404"),
                  ("5", "5xx"), ("500", "500"), ("atk", "공격 태그"), ("unp", "해석 실패"))


def _base(path) -> str:
    return os.path.basename(str(path).replace("\\", "/"))


def current_summaries(result, server: str, cfg: dict | None) -> list:
    """서버를 고르면 그 서버의 로그로 다시 집계한다."""
    if not server:
        return result.summaries
    recs = [r for r in result.records if r.server == server]
    threshold = int(cfg["detect"]["scan_404_threshold"]) if cfg else 20
    return aggregator.summarize(result.request.iocs, recs, threshold)


def chip_detail(s) -> str:
    # 실패 이유는 짧게 ('연결 실패: 접속 실패: ...'처럼 겹치는 말은 뺀다). 전체 이유는 점검 완료 창·엑셀에 있다
    return s.detail_text() if s.ok else f"{s.state}: {s.reason.replace('접속 실패: ', '')[:28]}"


def result_view(result, server: str, cfg: dict | None) -> dict:
    r, c = result.request, result.summary_counts()
    ok = [s for s in result.servers if s.ok]
    n = sum(s.parse_errors for s in ok)
    banner = ""
    if n:
        n_in = sum(s.unparsed_matched for s in ok)
        banner = f"⚠ 해석 실패 {n}줄: 로그 형식과 맞지 않는 줄" + (
            f" · 의심 IP가 든 {n_in}줄은 결과에 '해석 실패'로 넣었습니다 (원문 확인 필요)" if n_in
            else " · 의심 IP와 맞는 줄은 없습니다")
    rows = [{"ip": s.ioc_key, "grade": s.grade, "requests": s.requests, "c2xx": s.c2xx, "c3xx": s.c3xx,
             "c4xx": s.c4xx, "c404": s.c404, "c5xx": s.c5xx, "c500": s.c500, "verdict": s.verdict,
             "accessed": s.accessed, "ai": s.ioc_key in result.ai_notes, "matched_ips": list(s.matched_ips)}
            for s in current_summaries(result, server, cfg)]
    return {
        "header": f"{result.started:%m-%d %H:%M} 점검 · {r.start:%Y-%m-%d %H:%M} ~ {r.end:%Y-%m-%d %H:%M} · "
                  f"규칙 {result.rule_version}",
        "cards": {k: c[k] for k in ("iocs", "accessed", "with_404", "with_500", "danger")},
        "servers": [{"name": s.name, "state": s.state, "detail": chip_detail(s), "ok": s.ok,
                     "content": s.detail_text().split(" · ", 1)[-1] if s.ok else s.reason} for s in result.servers],
        "parse_banner": banner, "coverage": result.coverage_text(), "rows": rows,
        "server_names": [s.name for s in result.servers],
        "first_ip": next((s.ioc_key for s in result.summaries if s.accessed), None),
    }


def _ip_records(result, ip: str, server: str) -> list:
    return [x for x in result.records if x.ioc_key == ip and (not server or x.server == server)]


def _filter(recs: list, status: str) -> list:
    recs = sorted(recs, key=lambda x: (x.time is None, x.time))
    if status == "atk":
        return [x for x in recs if any(t in ATTACK_TAGS for t in x.tags)]
    if status == "unp":
        return [x for x in recs if x.unparsed]
    if status in ("404", "500"):
        return [x for x in recs if x.status == int(status)]
    if status in ("2", "3", "4", "5"):
        return [x for x in recs if x.status and str(x.status).startswith(status)]
    return recs


def _log_row(x) -> dict:
    code = str(x.status or "-")
    where = f"{_base(x.file)}:{x.line_no:,}"
    raw = x.raw if len(x.raw) <= 260 else x.raw[:260] + " …"   # 두 줄 안쪽 (전체는 [선택 로그 복사]·보고서)
    return {"time": x.time.strftime("%m-%d %H:%M:%S") if x.time else ("시간 모름" if x.unparsed else ""),
            "server": x.server, "where": where, "method": x.method or "-", "status": code,
            "size": f"{x.bytes:,}" if not x.unparsed else "-",
            "tags": ", ".join(TAG_LABELS.get(t, t) for t in x.tags),
            # 해석 실패 기록은 URL 칸에 원문을 보여 준다 (요청·응답을 읽지 못했으므로)
            "url": x.raw[:300] if x.unparsed else x.url,
            "line": f"{x.server} {where}  {raw}", "kind": "unp" if x.unparsed else "c" + code[0]}


def ip_view(result, ip: str, server: str, status: str, cfg: dict | None) -> dict:
    s = next((x for x in current_summaries(result, server, cfg) if x.ioc_key == ip), None)
    if s is None:
        raise KeyError(ip)
    servers_text = ""
    if s.server_counts:
        # 서버가 많으면 건수가 많은 2대만 쓰고 나머지는 'N대 더' (전체는 아래 로그 표의 서버 칸)
        top = sorted(s.server_counts.items(), key=lambda kv: -kv[1])
        servers_text = ", ".join(f"{k} {v}건" for k, v in top[:2]) + (f" 외 {len(top) - 2}대" if len(top) > 2 else "")
    head = {"ip": s.ioc_key, "grade": s.grade, "accessed": s.accessed, "servers_text": servers_text,
            "seen_text": f"관찰 {s.first_seen:%m-%d %H:%M:%S} ~ {s.last_seen:%m-%d %H:%M:%S}" if s.first_seen else "",
            "found_text": ("발견 IP " + ", ".join(s.matched_ips[:3]) + (" …" if len(s.matched_ips) > 3 else ""))
            if s.is_range and s.matched_ips else ""}
    out = {"head": head, "verdict": "확인 근거: " + s.verdict, "accessed": s.accessed, "note": "",
           "status_counts": {}, "logs": [], "more": 0, "more_text": "", "ai": s.ioc_key in result.ai_notes}
    if not s.accessed:
        out["note"] = f"{NOT_FOUND}. 분석하지 못한 서버·구간은 위 '분석 범위'를 확인하세요."
        return out
    recs = _ip_records(result, ip, server)
    counts = {"all": len(recs)}
    for k in ("2", "3", "4", "5"):
        counts[k] = sum(1 for x in recs if x.status and str(x.status).startswith(k))
    counts["404"] = sum(1 for x in recs if x.status == 404)
    counts["500"] = sum(1 for x in recs if x.status == 500)
    counts["atk"] = sum(1 for x in recs if any(t in ATTACK_TAGS for t in x.tags))
    counts["unp"] = sum(1 for x in recs if x.unparsed)
    rows = _filter(recs, status or "all")
    more = max(0, len(rows) - MAX_DETAIL_ROWS)
    out.update(status_counts=counts, logs=[_log_row(x) for x in rows[:MAX_DETAIL_ROWS]], more=more,
               more_text=f"{more}줄 더 있음 (전체는 보고서)" if more else "")
    return out


def copy_logs_text(result, ip: str, server: str, status: str) -> tuple[str, int]:
    rows = _filter(_ip_records(result, ip, server), status or "all")
    text = "\n".join("\t".join([x.ioc_key, x.time.strftime("%Y-%m-%d %H:%M:%S") if x.time else "", x.server,
                                x.method, x.url, str(x.status or ""), str(x.bytes), f"{_base(x.file)}:{x.line_no}"])
                     for x in rows)
    return text, len(rows)


def parse_errors_view(result) -> dict:
    rows, texts = [], []
    for x in result.servers:
        for f, ln, text, has_ip in x.parse_error_lines:
            rows.append({"server": x.name, "where": f"{_base(f)}:{ln}", "raw": text[:300], "red": bool(has_ip)})
            texts.append(text)
    total = sum(x.parse_errors for x in result.servers)
    sub = (f"모두 {total}줄 중 {len(rows)}줄 (서버마다 최대 50줄). 빨간 줄은 의심 IP가 든 줄입니다."
           if total > len(rows) else f"모두 {total}줄. 빨간 줄은 의심 IP가 든 줄입니다.")
    note = ("로그 형식과 맞지 않아 읽지 못한 줄입니다. 의심 IP가 든 줄이면 결과에서 빠진 기록일 수 있습니다.\n"
            "형식을 맞추려면 [원문 복사] 후 [서버 설정] > 그 서버 > [형식 편집]의 샘플 칸에 붙여넣고 [자동 확인]·[시험]을 누르세요. "
            "스택트레이스나 잘린 줄처럼 원래 IP 기록이 아닌 줄이면 무시해도 됩니다.")
    return {"title": "읽지 못한 줄", "heading": "해석 실패: 로그 형식과 맞지 않는 줄", "subtitle": sub, "note": note,
            "rows": rows, "copy_text": "\n".join(texts)}


# ------------------------------------------------------------------ 연결 테스트 (원본 settings_page.render_test)


def conn_rows(rows: list) -> list:
    out = []
    for r in rows:
        paths = []
        for pr in r.get("paths") or []:
            short = pr["path"] if len(pr["path"]) <= 42 else "…" + pr["path"][-41:]
            files = "" if pr.get("files") is None else f"파일 {pr['files']}개"
            fmt_ok = pr.get("fmt_ok")
            if fmt_ok:
                ok, total = fmt_ok
                good = bool(total) and ok == total
                fmt_txt = f"{'✔' if good else '✖'} {pr['format']} {ok}/{total}줄 일치"
            else:
                good, fmt_txt = pr.get("files") != 0, ("파일 없음 (기간·경로 확인)" if pr.get("files") == 0 else "")
            best = pr["detect"][0] if pr.get("detect") else None
            rec = None
            if fmt_ok and best and fmt_ok[0] < fmt_ok[1] and best[2] > fmt_ok[0]:
                rec = {"name": best[0], "pattern": best[1], "matched": best[2], "total": best[3]}
            paths.append({"path": pr["path"], "short": short, "good": good,
                          "line": "  ".join(x for x in (files, fmt_txt) if x), "recommend": rec})
        out.append({"name": r["name"], "host": r.get("host", ""), "ok": bool(r.get("ok")), "text": r.get("text", ""),
                    "auth_failed": bool(r.get("auth_failed")), "paths": paths})
    return out


# ------------------------------------------------------------------ 점검 이력 (원본 history_page)


def _dt(s, with_sec: bool = False) -> str:
    if not s:
        return ""
    return s.replace("T", " ")[: 19 if with_sec else 16].split("+")[0]


def history_rows(checks: list, q: str, ip_history: dict | None) -> dict:
    rows = []
    for r in checks:
        c = r["counts"] or {}
        res = f"발견 {c.get('accessed', 0)}" + (f" · 위험 {c['danger']}" if c.get("danger") else "")
        srv_fail = sum(1 for s in r["servers"] if s["state"] not in ("완료", "부분 분석"))
        if srv_fail:
            res += f" · 미확인 {srv_fail}"
        rows.append({"id": r["id"], "started": _dt(r["started"]), "ip_text": str(len(r["iocs"])),
                     "result_text": res, "review": r["review"]})
    if q and ip_history is not None:
        ih = ip_history
        hits = ", ".join(f"{_dt(c['started'])[:10]}" for c, _ in ih["hits"][:3])
        info = (f"{q}: 점검 대상 {ih['count']}회" + (f" (최초 {_dt(ih['first'])[:10]})" if ih["first"] else "")
                + (f" · 로그 발견 {len(ih['hits'])}회: {hits}" if ih["hits"] else " · 로그 발견 없음"))
    else:
        info = f"점검 {len(rows)}건 (최근 순)"
    return {"info": info, "rows": rows}


def history_detail(rec: dict) -> dict:
    c = rec["counts"] or {}
    ips = rec["iocs"]
    rows = [("조사 기간", f"{_dt(rec['period_start'])} ~ {_dt(rec['period_end'])}"),
            ("조회 IP", ", ".join(ips[:8]) + (f" 외 {len(ips) - 8}개" if len(ips) > 8 else "")),
            ("결과 요약", f"로그 발견 {c.get('accessed', 0)}개 · 조회 범위 내 미발견 {c.get('not_accessed', 0)}개 · "
                          f"404 있음 {c.get('with_404', 0)} · 500 있음 {c.get('with_500', 0)} · 위험 {c.get('danger', 0)}"),
            ("분석 범위", rec["coverage"] or ""),
            ("분석 버전", f"규칙 {rec['rule_version'] or '-'}")]
    servers = rec["servers"]
    summary, shown = "", servers
    if len(servers) > 3:
        # 서버가 많으면 한 줄 요약 + 완료가 아닌 서버만 따로
        counts = {}
        for s in servers:
            counts[s["state"]] = counts.get(s["state"], 0) + 1
        summary = f"서버 {len(servers)}대 · " + " · ".join(f"{k} {v}" for k, v in counts.items())
        shown = [s for s in servers if s["state"] != "완료"]
    evidence = []
    for r in rec["results"]:
        ev = r["evidence"]
        where = f"{_base(ev[0][1])}:{ev[0][2]}" if ev else ""
        if len(ev) > 1:
            where += f" 외 {len(ev) - 1}"
        locs = ", ".join(f"{sv} {_base(f)}:{ln}" for sv, f, ln, _ in ev)
        evidence.append({"grade": r["grade"] if r["requests"] else "-", "ip": r["ip"], "requests": r["requests"],
                         "c404_500": f"{r['c404']} / {r['c500']}", "verdict": r["verdict"],
                         "server": ev[0][0] if ev else "", "where": where,
                         "line": f"{r['ip']}: {r['verdict']}" + (f"  ·  원본 위치: {locs}" if locs else "")})
    return {"id": rec["id"], "title": f"IP {len(ips)}개 점검", "review": rec["review"],
            "sub": f"{_dt(rec['started'], True)} · 실행자 {rec['user'] or '-'} · 프로그램 v{rec['app_version']}",
            "rows": rows, "chips": {"summary": summary,
                                    "servers": [{"name": s["name"], "state": s["state"]} for s in shown]},
            "evidence": evidence,
            "reviewed_at": f"마지막 검토 {_dt(rec['reviewed_at'])}" if rec.get("reviewed_at") else "",
            "memo": rec["memo"] or "", "iocs": ips}
