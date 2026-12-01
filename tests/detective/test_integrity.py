"""doctor의 소스 파일 버전 확인 (손으로 옮기다 빠지거나 섞인 파일 찾기)."""
import os
import shutil
import subprocess
import sys

from seccats.cats.detective import manifest
from seccats.cats.detective.core import integrity


def test_manifest_is_up_to_date():
    """소스를 고쳤으면 'python tools/make_detective_manifest.py'로 배포본 목록을 다시 만들어야 한다."""
    files, names = integrity.build_manifest()
    assert files == manifest.FILES, "tools/make_detective_manifest.py를 다시 실행하세요"
    assert names == manifest.NAMES, "tools/make_detective_manifest.py를 다시 실행하세요"
    assert "reply_text" in manifest.NAMES["seccats.cats.detective.core.report"]


def test_hash_ignores_line_endings_and_trailing_spaces():
    a = b"def f():\n    return 1\n"
    assert integrity.text_hash(a) == integrity.text_hash(b"\xef\xbb\xbfdef f():  \r\n    return 1\r\n\r\n")
    assert integrity.text_hash(a) != integrity.text_hash(b"def f():\n    return 2\n")


def _doctor(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, "-m", "iptrace", "-c", str(root / "c.json"), "doctor"], cwd=root, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=180)
    return p.returncode, p.stdout
