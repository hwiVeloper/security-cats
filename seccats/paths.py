"""데이터 폴더와 파일 경로. 기본은 %APPDATA%\\security-cats, 환경 변수 SECCATS_HOME 이 있으면 그 폴더."""
from __future__ import annotations

import os
import re
from pathlib import Path

from seccats import APP_ID

_CAT_ID = re.compile(r"^[a-z][a-z0-9_]*$")


def app_home() -> Path:
    """데이터 폴더 위치. 만들지는 않는다 (import 때 계산해 두는 경로용)."""
    home = os.environ.get("SECCATS_HOME")
    if home:
        return Path(home)
    appdata = os.environ.get("APPDATA")
    return (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / APP_ID


def app_dir() -> Path:
    d = app_home()
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return app_dir() / f"{APP_ID}.yaml"


def log_path() -> Path:
    return app_dir() / f"{APP_ID}.log"


def cat_dir(cat_id: str) -> Path:
    """고양이 전용 데이터 폴더. 다른 고양이 폴더나 바깥 경로를 가리키지 못하게 id 모양을 검사한다."""
    if not _CAT_ID.match(cat_id):
        raise ValueError(f"고양이 id 가 올바르지 않아요: {cat_id!r}")
    d = app_dir() / "cats" / cat_id
    d.mkdir(parents=True, exist_ok=True)
    return d
