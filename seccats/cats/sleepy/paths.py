"""냅냥 설정·결과 파일 경로. 데이터는 본체의 고양이 폴더(%APPDATA%\\security-cats\\cats\\sleepy)에 둔다."""
from __future__ import annotations

from pathlib import Path

from seccats.paths import cat_dir


def config_path() -> Path:
    return cat_dir("sleepy") / "config.yaml"


def known_hosts_path() -> Path:
    return cat_dir("sleepy") / "known_hosts"


def results_dir() -> Path:
    d = cat_dir("sleepy") / "results"
    d.mkdir(parents=True, exist_ok=True)
    return d
