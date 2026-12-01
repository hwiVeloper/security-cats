"""예전 iptrace 데이터 가져오기: 탐정냥이 비어 있을 때만, 복사만 (원본 그대로)."""
import json
import sqlite3

import pytest

from seccats.cats.detective import legacy
from seccats.cats.detective.core import ai, history
from seccats.cats.detective.core.config import ConfigError


def _iptrace(root, servers=1, rules="2026.10.26", key_saved=""):
    (root / "config").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "rules").mkdir()
    cfg = {"servers": [{"name": f"web{i:02d}", "host": f"10.0.0.{i}"} for i in range(1, servers + 1)],
           "ai": {"key_saved": key_saved}, "email": {"token_saved": ""}}
    (root / "config" / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    (root / "config" / "known_hosts").write_text("[10.0.0.1]:22 ssh-ed25519 AAAA\n", encoding="utf-8")
    con = sqlite3.connect(root / "data" / "history.db")
    con.executescript(history.SCHEMA)
    con.execute("INSERT INTO checks (started, iocs) VALUES ('2026-11-01T10:00:00', '[\"203.0.113.45\"]')")
    con.commit()
    con.close()
    (root / "rules" / "signatures.json").write_text(json.dumps({"version": rules, "src": 1}), encoding="utf-8")
    return root


def _base(root, servers=0, checks=0, rules="2026.10.23"):
    (root / "config").mkdir(parents=True)
    (root / "rules").mkdir()
    cfg = {"servers": [{"name": "mine", "host": "10.9.9.9"}] * servers}
    (root / "config" / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    (root / "rules" / "signatures.json").write_text(json.dumps({"version": rules, "mine": 1}), encoding="utf-8")
    if checks:
        (root / "data").mkdir()
        con = sqlite3.connect(root / "data" / "history.db")
        con.executescript(history.SCHEMA)
        con.execute("INSERT INTO checks (started) VALUES ('2026-11-02T10:00:00')")
        con.commit()
        con.close()
    return root


def _snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_import_copies_and_keeps_source(tmp_path):
    src = _iptrace(tmp_path / "iptrace")
    before = _snapshot(src)
    base = _base(tmp_path / "base")
    out = legacy.import_iptrace(src, base)
    assert out["copied"] == ["config/config.json", "config/known_hosts", "data/history.db"]
    assert _snapshot(src) == before                         # 원본 그대로
    for rel in ("config/config.json", "config/known_hosts", "data/history.db"):
        assert (base / rel).read_bytes() == before[rel]
    assert not list(base.rglob("*.part"))


@pytest.mark.parametrize("servers,checks", [(1, 0), (0, 1)])
def test_import_refuses_when_not_empty(tmp_path, servers, checks):
    src = _iptrace(tmp_path / "iptrace")
    base = _base(tmp_path / "base", servers=servers, checks=checks)
    before = _snapshot(base)
    with pytest.raises(ConfigError, match="이미 서버나 점검 이력이 있어서"):
        legacy.import_iptrace(src, base)
    assert _snapshot(base) == before


def test_import_into_fresh_base_without_files(tmp_path):
    src = _iptrace(tmp_path / "iptrace")
    base = tmp_path / "base"
    out = legacy.import_iptrace(src, base)
    assert out["copied"] == ["config/config.json", "config/known_hosts", "data/history.db"]
    assert out["replaced_rules"] is True                     # 지금 규칙이 없으면 가져온 규칙을 쓴다


def test_newer_rules_replace_with_backup(tmp_path):
    src = _iptrace(tmp_path / "iptrace", rules="2026.10.26")
    base = _base(tmp_path / "base", rules="2026.10.23")
    assert legacy.import_iptrace(src, base)["replaced_rules"] is True
    assert json.loads((base / "rules" / "signatures.json").read_text(encoding="utf-8"))["src"] == 1
    assert json.loads((base / "rules" / "signatures.json.bak-2026.10.23").read_text(encoding="utf-8"))["mine"] == 1


def test_older_rules_kept(tmp_path):
    src = _iptrace(tmp_path / "iptrace", rules="2026.10.01")
    base = _base(tmp_path / "base", rules="2026.10.23")
    assert legacy.import_iptrace(src, base)["replaced_rules"] is False
    assert json.loads((base / "rules" / "signatures.json").read_text(encoding="utf-8"))["mine"] == 1


def test_not_an_iptrace_folder(tmp_path):
    (tmp_path / "x").mkdir()
    with pytest.raises(ConfigError, match="iptrace 폴더가 아니에요"):
        legacy.import_iptrace(tmp_path / "x", _base(tmp_path / "base"))


def test_unreadable_secrets_note(tmp_path, monkeypatch):
    def fail(blob):
        raise OSError("다른 PC")
    monkeypatch.setattr(ai, "unprotect", fail)
    src = _iptrace(tmp_path / "iptrace", key_saved="QUJD")
    out = legacy.import_iptrace(src, _base(tmp_path / "base"))
    assert out["secrets_note"] == "AI 키·메일 토큰은 이 PC 에서 풀 수 없어요. 설정에서 다시 입력해 주세요."


def test_no_secrets_no_note(tmp_path):
    out = legacy.import_iptrace(_iptrace(tmp_path / "iptrace"), _base(tmp_path / "base"))
    assert out["secrets_note"] == ""
