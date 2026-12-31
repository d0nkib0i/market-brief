import pytest

from brief import config, vault


@pytest.fixture
def private_data(tmp_path, monkeypatch):
    """An empty data folder and a password to lock it with."""
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(vault, "ITERATIONS", 1000)  # the real number is slow on purpose
    monkeypatch.setenv("BRIEF_PASSWORD", "correct horse battery staple")
    return tmp_path
