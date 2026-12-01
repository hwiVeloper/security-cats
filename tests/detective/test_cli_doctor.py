"""security-cats-cli 의 doctor·이름 (iptrace CLI 에서 옮김)."""
import os
import shutil
import subprocess
import sys

from seccats.cats.detective import cli, paths
from seccats.cats.detective.core import integrity


def test_doctor_runs_without_config(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(paths, "BASE", tmp_path)
    monkeypatch.setattr(paths, "RULES_DIR", tmp_path / "rules")
    code = cli.main(["-c", str(tmp_path / "c.json"), "doctor"])
    out = capsys.readouterr().out
    assert "실행 환경 점검" in out and "화면(WebView2)" in out and "공격 규칙 파일" in out
    assert "tkinter" not in out
    assert code in (cli.EXIT_NONE, cli.EXIT_ERROR)


def test_cli_prog_name(capsys):
    try:
        cli.main(["--help"])
    except SystemExit:
        pass
    assert "usage: security-cats-cli" in capsys.readouterr().out


def _doctor(root):
    # 하위 프로세스에는 monkeypatch 가 닿지 않는다. 데이터 폴더를 임시 폴더로 (실제 %APPDATA% 를 건드리지 않게)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", SECCATS_HOME=str(root / "home"))
    p = subprocess.run([sys.executable, "-m", "seccats.cli", "-c", str(root / "c.json"), "doctor"], cwd=root, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=180)
    return p.returncode, p.stdout


def test_doctor_finds_half_copied_file(tmp_path):
    """report.py를 중간까지만 옮긴 경우(실제 사례: reply_text 없음)를 찾아내고, 줄바꿈만 바뀐 파일은 같다고 본다."""
    root = integrity.ROOT
    shutil.copytree(root / "seccats", tmp_path / "seccats", ignore=shutil.ignore_patterns("__pycache__"))
    pkg = tmp_path / "seccats" / "cats" / "detective"
    rep = pkg / "core" / "report.py"
    lines = rep.read_text(encoding="utf-8").splitlines(keepends=True)
    cut = next(i for i, ln in enumerate(lines) if ln.startswith("def reply_text"))
    rep.write_text("".join(lines[:cut]), encoding="utf-8")         # reply_text 앞에서 잘림
    cli_file = pkg / "cli.py"
    lf = cli_file.read_bytes().replace(b"\r\n", b"\n")
    cli_file.write_bytes(lf if lf != cli_file.read_bytes() else lf.replace(b"\n", b"\r\n"))  # 줄바꿈만 바뀜 -> 문제 아님

    code, out = _doctor(tmp_path)
    assert code == 2, out
    assert (tmp_path / "home" / "cats" / "detective" / "rules" / "signatures.json").exists()
    ver = next(x for x in out.splitlines() if "소스 파일 버전" in x)
    assert ver.startswith("  [주의]") and "seccats/cats/detective/core/report.py" in ver and "cli.py" not in ver
    mod = next(x for x in out.splitlines() if "모듈 내용" in x)
    assert mod.startswith("  [문제]") and "seccats.cats.detective.core.report" in mod and "reply_text" in mod

    (pkg / "manifest.py").unlink()                # 배포본 목록을 안 옮긴 경우
    code, out = _doctor(tmp_path)
    assert "[주의] 소스 파일 버전: 배포본 목록(seccats/cats/detective/manifest.py)이 없어" in out
