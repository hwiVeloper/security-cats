import pytest

from seccats.cats.sleepy import legacy
from seccats.cats.sleepy.config import ConfigError


def make_src(tmp_path):
    src = tmp_path / "napi"
    (src / "results").mkdir(parents=True)
    (src / "napi-config.yaml").write_text("services: []\n", encoding="utf-8")
    (src / "known_hosts").write_text("[10.0.0.1]:22 ssh-ed25519 AAAA\n", encoding="utf-8")
    (src / "results" / "주문 API.json").write_text('{"service": "주문 API"}', encoding="utf-8")
    (src / "napi.log").write_text("log", encoding="utf-8")
    return src


def test_status_available_only_without_target_config(tmp_path):
    src = make_src(tmp_path)
    dst = tmp_path / "sleepy"
    dst.mkdir()
    assert legacy.legacy_status(dst, src) == {"available": True, "path": str(src)}
    (dst / "config.yaml").write_text("services: []\n", encoding="utf-8")
    assert legacy.legacy_status(dst, src)["available"] is False
    assert legacy.legacy_status(dst, tmp_path / "없음")["available"] is False


def test_import_copies_and_keeps_source(tmp_path):
    src = make_src(tmp_path)
    before = {p.relative_to(src): p.read_bytes() for p in src.rglob("*") if p.is_file()}
    dst = tmp_path / "sleepy"
    assert legacy.import_legacy(dst, src) == {"copied": 3, "skipped": 0}
    assert (dst / "config.yaml").read_text(encoding="utf-8") == "services: []\n"
    assert (dst / "known_hosts").exists()
    assert (dst / "results" / "주문 API.json").exists()
    after = {p.relative_to(src): p.read_bytes() for p in src.rglob("*") if p.is_file()}
    assert after == before  # 원본은 그대로


def test_import_never_overwrites(tmp_path):
    src = make_src(tmp_path)
    dst = tmp_path / "sleepy"
    dst.mkdir()
    (dst / "config.yaml").write_text("services: [mine]\n", encoding="utf-8")
    assert legacy.import_legacy(dst, src) == {"copied": 2, "skipped": 1}
    assert (dst / "config.yaml").read_text(encoding="utf-8") == "services: [mine]\n"


def test_import_ignores_logs(tmp_path):
    src = make_src(tmp_path)
    dst = tmp_path / "sleepy"
    legacy.import_legacy(dst, src)
    assert not list(dst.rglob("napi.log*"))


def test_import_without_source_raises(tmp_path):
    with pytest.raises(ConfigError) as e:
        legacy.import_legacy(tmp_path / "sleepy", tmp_path / "없음")
    assert str(e.value) == f"예전 napi 설정을 찾지 못했어요: {tmp_path / '없음'}"


def test_legacy_dir_uses_napi_home(tmp_path, monkeypatch):
    monkeypatch.setenv("NAPI_HOME", str(tmp_path / "home"))
    assert legacy.legacy_dir() == tmp_path / "home"
    monkeypatch.delenv("NAPI_HOME")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert legacy.legacy_dir() == tmp_path / "napi"


def test_import_is_atomic_per_file(tmp_path, monkeypatch):
    src = make_src(tmp_path)
    dst = tmp_path / "sleepy"
    real = legacy.shutil.copyfile

    def broken(a, b, *args, **kw):
        real(a, b)
        if str(a).endswith("napi-config.yaml"):
            raise OSError("disk full")  # 쓰다가 실패

    monkeypatch.setattr(legacy.shutil, "copyfile", broken)
    with pytest.raises(OSError):
        legacy.import_legacy(dst, src)
    assert not (dst / "config.yaml").exists()  # 반쯤 쓴 파일이 남지 않는다
    assert not list(dst.rglob("*.part"))
    assert legacy.legacy_status(dst, src)["available"] is True  # 다시 가져올 수 있다
