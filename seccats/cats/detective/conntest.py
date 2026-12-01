"""연결 테스트 (iptrace gui/settings_page.run_connection_test 를 화면과 떼어 옮김).

서버마다 접속 → 로그 폴더 → 파일 목록 → 형식 확인(앞 5줄만 받음).
`main` 은 pw_for(server, cfg) / mark_auth_failed(server, pw, cfg) 를 가진 객체.
"""
from . import paths
from .core import config as cfgmod
from .core.collector import AuthFailed, AuthGuard, CollectError, SshSource
from .core.parser import LogFormatError, LogParser, detect_format, resolve_format

SAMPLE_LINES = 5


def run_connection_test(on_event, cancel, on_unknown_host, servers, main, cfg=None):
    """(작업 스레드) 서버마다 접속 → 로그 폴더 → 파일 목록 → 형식 확인(앞 5줄만 받음)."""
    cfg = cfg or main.cfg
    known = str(paths.resolve(cfg["ssh"]["known_hosts"]))
    rows = []
    guard = AuthGuard()
    for s in servers:
        row = {"name": s["name"], "host": s["host"], "ok": False, "text": "", "detect": [], "fmt_ok": None}
        pw = main.pw_for(s, cfg)
        src = SshSource(s, cfgmod.effective_ssh(cfg, s), pw, known, on_unknown_host, guard=guard)
        try:
            src.connect()
            src.check()
            # 로그 경로마다: 파일 개수, 가장 최근 파일 앞 5줄로 그 경로의 형식이 맞는지
            row["paths"] = []
            total = 0
            for path, fmt_name in src.logs:
                files = src.list_files_for(path, fmt_name)
                total += len(files)
                pr = {"path": path, "format": fmt_name, "files": len(files), "fmt_ok": None, "detect": []}
                if files:
                    sample = src.sample_lines(files[-1], SAMPLE_LINES)
                    p = LogParser(resolve_format(cfg, fmt_name))
                    pr["fmt_ok"] = (sum(1 for x in sample if p.match(x)), len(sample))
                    pr["detect"] = detect_format(sample, cfg)
                row["paths"].append(pr)
            bad = [x for x in row["paths"] if x["fmt_ok"] and x["fmt_ok"][0] < x["fmt_ok"][1]]
            row["ok"] = True
            row["text"] = "   ".join(["✔ 접속", "✔ 로그 폴더", f"✔ 파일 {total}개"]
                                     + ([f"✖ 형식 안 맞는 경로 {len(bad)}개"] if bad else []))
        except (CollectError, LogFormatError) as e:
            row["text"] = f"✖ {e}"
            if isinstance(e, AuthFailed):
                # 틀린 비밀번호는 다시 쓰지 않는다 (여러 번 틀리면 계정이 잠김)
                main.mark_auth_failed(s, pw, cfg)
                row["auth_failed"] = True
                row["text"] += " · 새 비밀번호를 입력할 때까지 이 계정으로 다시 접속하지 않습니다"
        finally:
            src.close()
        rows.append(row)
    return rows
