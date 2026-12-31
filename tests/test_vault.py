"""The brief must stay unreadable without the password, in the files and in the run log."""
import logging

import pytest

from brief import __main__ as cli
from brief import publish, rank, track, vault
from brief.articles import Source
from brief.models import Article, Event

SECRET = "Tankers hit mines in Strait of Hormuz"


def test_only_the_right_password_opens_a_file(private_data, monkeypatch):
    vault.write("briefs/2026-12-30", {"headline": SECRET})
    monkeypatch.setenv("BRIEF_PASSWORD", "  correct horse battery staple\n")  # stray spaces don't matter
    assert vault.read("briefs/2026-12-30") == {"headline": SECRET}
    assert vault.read("briefs/2026-12-29") is None
    monkeypatch.setenv("BRIEF_PASSWORD", "correct horse battery stable")
    with pytest.raises(vault.Locked, match="not the one"):
        vault.read("briefs/2026-12-30")


@pytest.mark.parametrize("password, reason", [("", "not set"), ("   ", "not set"), ("hunter2", "too short")])
def test_nothing_is_made_without_a_proper_password(private_data, monkeypatch, password, reason):
    monkeypatch.setenv("BRIEF_PASSWORD", password)
    monkeypatch.setattr(cli, "collect", lambda hours: pytest.fail("started work without a password"))
    with pytest.raises(vault.Locked, match=reason):
        cli.run(24, use_ai=False)
    assert list(private_data.iterdir()) == []


def test_a_run_leaves_nothing_readable(private_data, monkeypatch, caplog, capsys):
    article = Article(title=SECRET, url="https://reuters.com/a", outlet="reuters.com", published="2026-12-30T05:00:00Z", source="gdelt")
    events = [Event([article], topic="oil") for _ in range(rank.MIN_STORIES)]
    monkeypatch.setattr(cli, "collect", lambda hours: [])
    monkeypatch.setattr(cli, "group", lambda articles: events)
    monkeypatch.setattr(cli.rank, "pick", lambda ranked: events)
    monkeypatch.setattr(cli.rank, "interesting", lambda grouped, stories: events)
    monkeypatch.setattr(cli, "sources_for", lambda event: [Source(article, "")])
    with caplog.at_level(logging.INFO):
        cli.run(24, use_ai=False)

    saved = [p for p in private_data.rglob("*") if p.is_file()]
    assert sorted(p.name for p in saved) == sorted([f"{publish.today()}.enc", "index.enc", "lock.json", "predictions.enc"])
    for path in saved:
        content = path.read_bytes().lower()
        assert not any(word in content for word in (b"hormuz", b"tanker", b"reuters", b"battery"))
    printed = caplog.text + "".join(capsys.readouterr())
    assert "Story 1 of 5" in printed and "ormuz" not in printed

    assert vault.read("index")[0]["headlines"] == [SECRET] * 3
    assert track.load() == []
