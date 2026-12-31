import pytest

from brief import config, vault


@pytest.fixture(autouse=True)
def no_keys(monkeypatch):
    for name in ("MARKETAUX_API_KEY", "ALPHAVANTAGE_API_KEY", "MASSIVE_API_KEY"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def private_data(tmp_path, monkeypatch):
    """An empty data folder and a password to lock it with."""
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(vault, "ITERATIONS", 1000)  # the real number is slow on purpose
    monkeypatch.setenv("BRIEF_PASSWORD", "correct horse battery staple")
    return tmp_path
