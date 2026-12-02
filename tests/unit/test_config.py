import pytest

from py_mixxx import _config as config


@pytest.fixture
def settings(tmp_path):
    directory = tmp_path / "Mixxx"
    directory.mkdir()
    (directory / "mixxx.cfg").touch()
    return directory.resolve()


def test_default_directory(monkeypatch, settings):
    monkeypatch.setenv("LOCALAPPDATA", str(settings.parent))
    assert config.check_directory() == settings


def test_expands_environment_variables(monkeypatch, settings):
    monkeypatch.setenv("PY_MIXXX_TEST", str(settings.parent))
    assert config.check_directory(r"%PY_MIXXX_TEST%\Mixxx") == settings


def test_not_a_settings_directory(tmp_path):
    with pytest.raises(ValueError, match="no mixxx.cfg"):
        config.check_directory(tmp_path)
