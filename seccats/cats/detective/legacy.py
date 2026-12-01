"""예전 iptrace 데이터 가져오기 (스펙 8절).

iptrace 는 데이터를 exe 옆 폴더에 두었다. 사용자가 고른 그 폴더에서 설정·호스트 키·점검 이력·규칙을 복사한다.
- 원본은 건드리지 않는다(복사만).
- 탐정냥이 비어 있을 때만(서버 0대, 점검 이력 0건) 가져온다. 탐정냥은 처음 열 때 기본 설정 파일을 만들기 때문에
  "있는 파일은 건너뜀"으로는 설정을 가져올 수 없어서, 비어 있으면 바꿔 넣고 아니면 아무것도 쓰지 않는다.
- 규칙 파일은 가져온 쪽이 더 새 버전일 때만 바꾸고, 지금 파일은 백업한다(ensure_runtime_files 와 같은 비교).
- Windows 계정으로 암호화한 AI 키·메일 토큰은 다른 PC·계정에서는 풀리지 않으므로 다시 입력하라고 알린다.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
from pathlib import Path

from seccats.cats.detective import paths
from seccats.cats.detective.core import ai
from seccats.cats.detective.core.config import ConfigError

_FILES = ("config/config.json", "config/known_hosts", "data/history.db")
_SECRETS_NOTE = "AI 키·메일 토큰은 이 PC 에서 풀 수 없어요. 설정에서 다시 입력해 주세요."


def _server_count(cfg_file: Path) -> int:
    if not cfg_file.is_file():
        return 0
    try:
        return len(json.loads(cfg_file.read_text(encoding="utf-8-sig")).get("servers") or [])
    except (OSError, ValueError, AttributeError):
        return 1   # 읽지 못하는 설정은 비어 있다고 보지 않는다 (덮어쓰지 않게)


def _check_count(db: Path) -> int:
    if not db.is_file():
        return 0
    try:
        con = sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)
        try:
            return con.execute("SELECT COUNT(*) FROM checks").fetchone()[0]
        finally:
            con.close()
    except sqlite3.Error:
        return 1


def _copy(a: Path, b: Path) -> None:
    b.parent.mkdir(parents=True, exist_ok=True)
    part = b.with_name(b.name + ".part")  # 다 쓴 뒤에 바꿔 넣어서, 도중에 실패해도 반쪽 파일이 남지 않게
    try:
        shutil.copyfile(a, part)
        os.replace(part, b)
    finally:
        part.unlink(missing_ok=True)


def _secrets_note(cfg_file: Path) -> str:
    try:
        cfg = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return ""
    blobs = [(cfg.get("ai") or {}).get("key_saved"), (cfg.get("email") or {}).get("token_saved")]
    for blob in filter(None, blobs):
        try:
            ai.unprotect(blob)
        except Exception:  # noqa: BLE001 - 다른 PC·계정, 깨진 값 모두 "다시 입력"으로 안내
            return _SECRETS_NOTE
    return ""


def import_iptrace(src: Path, base: Path) -> dict:
    src, base = Path(src), Path(base)
    if not (src / "config" / "config.json").is_file():
        raise ConfigError(f"iptrace 폴더가 아니에요: {src} (config\\config.json 이 없어요)")
    if _server_count(base / "config" / "config.json") or _check_count(base / "data" / "history.db"):
        raise ConfigError("탐정냥에 이미 서버나 점검 이력이 있어서 가져오지 않았어요")
    copied = []
    for rel in _FILES:
        if (src / rel).is_file():
            _copy(src / rel, base / rel)
            copied.append(rel)
    replaced = False
    new_rules, cur_rules = src / "rules" / "signatures.json", base / "rules" / "signatures.json"
    if new_rules.is_file():
        old, new = paths._rules_version(cur_rules), paths._rules_version(new_rules)
        if not cur_rules.exists() or (new and old < new):
            if cur_rules.exists():
                _copy(cur_rules, cur_rules.with_name(f"signatures.json.bak-{old or 'old'}"))
            _copy(new_rules, cur_rules)
            replaced = True
    return {"copied": copied, "replaced_rules": replaced, "secrets_note": _secrets_note(base / "config" / "config.json")}
