"""탐정냥 데이터 경로.

기준 폴더는 보안냥이 데이터 폴더 아래 cats\\detective (%APPDATA%\\security-cats\\cats\\detective).
그 안의 배치는 iptrace 와 같다: config/config.json, config/known_hosts, data/history.db,
rules/signatures.json, logs/audit.log. 그래서 설정에 적힌 상대 경로가 그대로 맞는다.
import 할 때는 경로만 계산하고 폴더는 만들지 않는다 (ensure_runtime_files 가 만든다).
"""
import shutil
from pathlib import Path

from seccats.paths import app_home


def base_dir() -> Path:
    return app_home() / "cats" / "detective"


def bundled_dir() -> Path:
    """프로그램에 함께 묶인 기본 파일 위치 (rules/signatures.json 이 이 아래에 있다)."""
    return Path(__file__).resolve().parent


BASE = base_dir()
CONFIG_DIR = BASE / "config"
CONFIG_FILE = CONFIG_DIR / "config.json"
KNOWN_HOSTS = CONFIG_DIR / "known_hosts"
RULES_DIR = BASE / "rules"
LOGS_DIR = BASE / "logs"
OUT_DIR = BASE / "out"


def resolve(p: str) -> Path:
    """설정에 적힌 상대 경로를 기준 폴더 기준 절대 경로로 바꾼다."""
    path = Path(p).expanduser()
    return path if path.is_absolute() else BASE / path


def _rules_version(path: Path) -> str:
    try:
        import json
        with open(path, encoding="utf-8-sig") as f:
            return str(json.load(f).get("version", ""))
    except (OSError, ValueError):
        return ""


def ensure_runtime_files() -> None:
    """기본 규칙 파일을 기준 폴더로 복사하고 필요한 폴더를 만든다.

    처음 실행이면 복사한다. 이미 있는데 프로그램에 든 규칙이 더 새 버전이면(예: 2026.10.23 -> 2026.10.26)
    지금 파일을 signatures.json.bak-<예전 버전>으로 남기고 새 규칙으로 바꾼다 (직접 고친 규칙은 백업에 있다).
    """
    for d in (CONFIG_DIR, RULES_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    src = bundled_dir() / "rules" / "signatures.json"
    dst = RULES_DIR / "signatures.json"
    if not src.exists() or src.resolve() == dst.resolve():
        return
    if not dst.exists():
        shutil.copyfile(src, dst)
        return
    old, new = _rules_version(dst), _rules_version(src)
    if new and old < new:
        shutil.copyfile(dst, RULES_DIR / f"signatures.json.bak-{old or 'old'}")
        shutil.copyfile(src, dst)
