import pytest

from seccats import paths


def test_app_dir_uses_seccats_home(tmp_path, monkeypatch):
    monkeypatch.setenv("SECCATS_HOME", str(tmp_path / "home"))
    assert paths.app_dir() == tmp_path / "home" and (tmp_path / "home").is_dir()
    assert paths.config_path() == tmp_path / "home" / "security-cats.yaml"
    assert paths.log_path() == tmp_path / "home" / "security-cats.log"


def test_app_dir_defaults_to_appdata(tmp_path, monkeypatch):
    monkeypatch.delenv("SECCATS_HOME", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert paths.app_dir() == tmp_path / "security-cats"


def test_cat_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("SECCATS_HOME", str(tmp_path))
    assert paths.cat_dir("sleepy") == tmp_path / "cats" / "sleepy" and (tmp_path / "cats" / "sleepy").is_dir()
    with pytest.raises(ValueError):
        paths.cat_dir("../x")


def test_app_home_does_not_create_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("SECCATS_HOME", str(tmp_path / "home"))
    assert paths.app_home() == tmp_path / "home"
    assert not (tmp_path / "home").exists()
    monkeypatch.delenv("SECCATS_HOME")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert paths.app_home() == tmp_path / "security-cats"
