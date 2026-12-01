import json
import os
import shutil
import sys
from datetime import datetime

import pytest

ROOT = os.path.dirname(os.path.abspath(__file__))

from seccats.cats.detective import paths  # noqa: E402
from seccats.cats.detective.core import config as cfgmod  # noqa: E402
from seccats.cats.detective.core import history  # noqa: E402
from seccats.cats.detective.core.engine import KST  # noqa: E402

FIX = os.path.join(ROOT, "fixtures")
XFF_FORMAT = '%h %l %u %t "%r" %s %b "%{Referer}i" "%{User-Agent}i" "%{X-Forwarded-For}i"'


@pytest.fixture(autouse=True)
def _isolate_logs(tmp_path, tmp_path_factory, monkeypatch):
    """테스트 중 감사 로그·설정·규칙이 실제 데이터 폴더(%APPDATA%)에 쌓이지 않게 한다.

    iptrace 는 프로젝트 폴더가 기준 폴더라 rules/signatures.json 이 늘 있었다. 탐정냥 기준 폴더를
    임시 폴더로 바꾸고 번들 규칙을 넣어 같은 조건을 만든다.
    """
    base = tmp_path_factory.mktemp("detective-home")  # tmp_path 밖 (tmp_path 의 내용을 세는 테스트가 있다)
    for k, v in (("BASE", base), ("CONFIG_DIR", base / "config"), ("CONFIG_FILE", base / "config" / "config.json"),
                 ("KNOWN_HOSTS", base / "config" / "known_hosts"), ("RULES_DIR", base / "rules"),
                 ("OUT_DIR", base / "out"), ("LOGS_DIR", tmp_path / "logs")):
        monkeypatch.setattr(paths, k, v)
    (base / "rules").mkdir()
    shutil.copyfile(paths.bundled_dir() / "rules" / "signatures.json", base / "rules" / "signatures.json")
    monkeypatch.setattr(history, "_db_path", lambda: tmp_path / "data" / "history.db")


@pytest.fixture
def cfg():
    c = cfgmod.normalize({
        "general": {"own_networks": ["10.0.0.0/8", "198.51.100.80/32"], "trusted_proxies": ["10.1.1.10"]},
        "detect": {"scan_404_threshold": 3},
        "log_formats": {"test_xff": XFF_FORMAT},
    })
    return c


@pytest.fixture
def cfg_file(tmp_path, cfg):
    p = tmp_path / "config.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    return str(p)


def kst(*a):
    return datetime(*a, tzinfo=KST)
