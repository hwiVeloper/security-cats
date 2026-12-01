"""예전 napi 데이터 가져오기. 복사만 하고 원본은 건드리지 않으며, 냅냥 쪽에 이미 있는 파일은 덮어쓰지 않는다."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from seccats.cats.sleepy.config import ConfigError

_CONFIG_SRC = "napi-config.yaml"
_CONFIG_DST = "config.yaml"


def legacy_dir() -> Path:
    """예전 napi 데이터 폴더: NAPI_HOME 이 있으면 그 폴더, 없으면 %APPDATA%\\napi."""
    home = os.environ.get("NAPI_HOME")
    if home:
        return Path(home)
    appdata = os.environ.get("APPDATA")
    return (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "napi"


def legacy_status(data_dir: Path, src: Path | None = None) -> dict:
    src = Path(src) if src is not None else legacy_dir()
    available = (src / _CONFIG_SRC).is_file() and not (Path(data_dir) / _CONFIG_DST).exists()
    return {"available": available, "path": str(src)}


def _pairs(src: Path, dst: Path):
    yield src / _CONFIG_SRC, dst / _CONFIG_DST
    yield src / "known_hosts", dst / "known_hosts"
    results = src / "results"
    if results.is_dir():
        for f in sorted(results.glob("*.json")):
            yield f, dst / "results" / f.name


def import_legacy(data_dir: Path, src: Path | None = None) -> dict:
    src = Path(src) if src is not None else legacy_dir()
    dst = Path(data_dir)
    if not (src / _CONFIG_SRC).is_file():
        raise ConfigError(f"예전 napi 설정을 찾지 못했어요: {src}")
    copied = skipped = 0
    for a, b in _pairs(src, dst):
        if not a.is_file():
            continue
        if b.exists():
            skipped += 1
            continue
        b.parent.mkdir(parents=True, exist_ok=True)
        part = b.with_name(b.name + ".part")  # 다 쓴 뒤에 바꿔 넣어서, 도중에 실패해도 반쪽 파일이 남지 않게
        try:
            shutil.copyfile(a, part)
            os.replace(part, b)
        finally:
            part.unlink(missing_ok=True)
        copied += 1
    return {"copied": copied, "skipped": skipped}
