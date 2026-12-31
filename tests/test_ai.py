"""The AI step with a stand-in for the model, mostly on what happens when it goes wrong."""
import hashlib
from types import SimpleNamespace

import pytest

from brief import check, model, summarise
from brief.articles import Source
from brief.models import Article, Event
from brief.summarise import Writer

TEXT = (
    "Three oil tankers struck mines in the Strait of Hormuz on Tuesday, Iran's state media said. "
    "Brent crude rose 4.2% to $81.50 a barrel. Around 20 million barrels a day pass through the strait. "
    "The US Navy said it had sent two ships."
)
SOURCES = [
    Source(Article(title="Tankers hit mines in Strait of Hormuz", url="https://reuters.com/a", outlet="reuters.com",
                   published="2026-12-30T05:00:00Z", source="gdelt"), TEXT)
]
EVENT = Event([s.article for s in SOURCES], topic="oil", countries=["IR"])


def draft(**changes):
    """A draft as the checks see it."""
    return {
        "headline": "Three tankers hit mines in the Strait of Hormuz",
        "what_happened": "Iran's state media said three tankers had hit mines in the strait. Brent crude climbed 4.2% to $81.50.",
        "evidence": ["Three oil tankers struck mines in the Strait of Hormuz", "Brent crude rose 4.2% to $81.50 a barrel"],
        "why_markets_care": "About 20 million barrels of oil a day use this route.",
        "effect": "Oil may rise further.",
        "effect_why": "Shippers could avoid the route, which would tighten supply.",
        "stocks": [{"ticker": "SHEL", "direction": "up", "link": "Sells oil and gas.", "risk": "A ceasefire could reopen the route."}],
        "confidence": "high",
    } | changes


def answer(**changes):
    """The same draft as the model returns it."""
    reply = draft(**changes)
    reply["stocks"] = [{"ticker": s["ticker"], "because": s["link"], "direction": s["direction"], "risk": s["risk"]} for s in reply["stocks"]]
    sentences = check.sentences(reply.pop("what_happened"))
    reply["facts"] = [{"quote": q, "sentence": s} for q, s in zip(reply.pop("evidence"), sentences)]
    return reply


def verdict(*supported):
    return {str(i): {"sentence": "", "found": "x", "supported": s} for i, s in enumerate(supported, 1)}


OK = verdict(True, True, True)  # headline and two sentences
OBJECTION = verdict(True, False, True)
NONE_SMALLER = {"stocks": []}


def judged(profits="higher", *tickers):
    return {t: {"change": "Higher oil prices lift its income.", "profits": profits, "risk": "Oil could fall."} for t in tickers or ["SHEL"]}


def test_a_sound_draft_passes():
    assert check.problems(draft(), TEXT) == []


@pytest.mark.parametrize("changes, expected", [
    ({"what_happened": "Three tankers hit mines and nine sailors died."}, "figure 9"),
    ({"why_markets_care": "The route carries 30 million barrels a day."}, "figure 3e+07"),
    ({"effect": "Oil may rise 10%."}, "figure 10"),
    ({"evidence": ["Four oil tankers struck mines in the Strait"]}, "not an exact quote"),
    ({"evidence": []}, "at least one exact quote"),
    ({"effect": "Investors should buy shares in Shell."}, "financial advice"),
    ({"stocks": [{"ticker": "FAKE", "direction": "up", "link": "x", "risk": "y"}]}, "not on the company list"),
    ({"what_happened": TEXT}, "copied from a source"),
    ({"what_happened": "Three tankers hit mines, said Admiral Smith."}, 'name "Smith"'),
    ({"headline": "Three tankers hit mines near Qatar"}, 'name "Qatar"'),
])
def test_bad_drafts_are_rejected(changes, expected):
    assert any(expected in p for p in check.problems(draft(**changes), TEXT))


def test_names_the_sources_support_are_accepted():
    # "American" follows from "US", and a Title Case Headline is not a list of names.
    fine = draft(headline="Tankers Hit Mines Amid Gulf Tension", what_happened="Mines hit tankers. The American navy sent ships.")
    assert check.problems(fine, TEXT) == []


def test_full_names_are_accepted_for_short_forms():
    named = "The dollar rose before the Federal Reserve met."
    assert check.unknown_names(named, "Dollar up as Fed meets") == []
    assert check.unknown_names(named, "Dollar up as traders wait") == ["Federal", "Reserve"]


def test_numbers_match_however_they_are_written():
    assert check.numbers("$1.5bn") == check.numbers("1.5 billion dollars") == {1.5e9}
    assert check.numbers("1,400 prisoners") == {1400}
    assert check.numbers("seven ships") == check.numbers("7 ships")
    assert check.numbers("the S&P 500 fell") == set()
    assert check.numbers("5% to 5 m") == {5, 5e6}


def test_an_article_date_does_not_support_a_figure():
    dated = '<article outlet="a.com" date="2026-12-30">\nOil rose.</article>'
    assert check.wording({"x": "Oil rose on 30 December 2026.", "y": "Oil rose on December 30."}, dated) == []
    assert len(check.wording({"x": "Oil rose 30%.", "y": "It earned $12 million."}, dated)) == 2


def test_sentences_are_not_split_inside_abbreviations_or_figures():
    assert check.sentences("The U.S. Navy left. Oil rose 3.5% to $80. It fell later.") == [
        "The U.S. Navy left.", "Oil rose 3.5% to $80.", "It fell later."]


class FakeModel:
    """Returns the queued answers in order. An exception in the queue is raised."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def ask(self, material, task, schema):
        self.requests.append((material, task, schema))
        reply = self.answers.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def writer(monkeypatch):
    def make(*answers):
        monkeypatch.setattr(summarise, "Model", lambda: FakeModel(*answers))
        return Writer()

    return make


def test_a_draft_that_passes_is_published(writer):
    result = writer(answer(), OK, NONE_SMALLER, judged()).write(EVENT, SOURCES)
    assert result["stocks"] == [{"ticker": "SHEL", "name": "Shell", "sector": "Oil & gas", "direction": "up",
                                 "link": "Higher oil prices lift its income.", "risk": "Oil could fall."}]
    assert result["what_happened"] == draft()["what_happened"]
    assert result["confidence"] == "medium"  # one source can't support "high"
    assert "evidence" not in result


def test_missing_full_stops_are_added(writer):
    result = writer(answer(headline="Tankers hit mines.", effect="Oil may rise"), OK, NONE_SMALLER, judged()).write(EVENT, SOURCES)
    assert (result["headline"], result["effect"]) == ("Tankers hit mines", "Oil may rise.")


def test_a_rejected_draft_is_rewritten_with_the_reasons(writer):
    w = writer(answer(effect="Oil may rise 10%."), answer(), OBJECTION)
    assert w.write(EVENT, SOURCES) is None  # the second draft failed the AI check
    assert "the figure 10 is not in the sources" in w.model.requests[1][1]
    assert writer(answer(), OBJECTION, answer(), OK, NONE_SMALLER, judged()).write(EVENT, SOURCES)


def test_a_draft_that_could_not_be_checked_is_never_published(writer):
    assert writer(answer(), None, answer(), None).write(EVENT, SOURCES) is None


def test_a_failed_request_falls_back_to_headlines(writer):
    assert writer(None).write(EVENT, SOURCES) is None


def test_the_model_can_only_pick_companies_that_fit_the_story(writer):
    w = writer(answer(), OK, NONE_SMALLER, judged())
    w.write(EVENT, SOURCES)
    offered = w.model.requests[0][2]["properties"]["stocks"]["items"]["properties"]["ticker"]["enum"]
    assert "SHEL" in offered and len(offered) <= summarise.OPTIONS


def test_smaller_companies_are_added_unless_their_wording_fails(writer):
    good = {"ticker": "FRO", "because": "Tanker owners earn more when routes are longer", "risk": "The strait could reopen."}
    bad = {"ticker": "APA", "because": "It could earn 30% more.", "risk": "Oil could fall."}
    result = writer(answer(), OK, {"stocks": [good, bad]}, judged("higher", "SHEL", "FRO")).write(EVENT, SOURCES)
    assert [(s["ticker"], s["direction"]) for s in result["stocks"]] == [("SHEL", "up"), ("FRO", "up")]
    # A failed request costs the smaller companies, not the story.
    for fault in (None, model.Unavailable("time limit reached")):
        assert len(writer(answer(), OK, fault, judged()).write(EVENT, SOURCES)["stocks"]) == 1


@pytest.mark.parametrize("verdict, direction", [
    (judged("higher"), "up"), (judged("lower"), "unclear"), (judged("unclear"), "unclear"),
    (None, "unclear"), (model.Unavailable("time limit reached"), "unclear"),
])
def test_a_direction_needs_two_answers_that_agree(writer, verdict, direction):
    result = writer(answer(), OK, NONE_SMALLER, verdict).write(EVENT, SOURCES)
    assert result["stocks"][0]["direction"] == direction


def test_companies_described_the_same_way_go_by_majority(writer):
    arms = [{"ticker": t, "direction": "up", "link": "x", "risk": "y"} for t in ("LMT", "RTX", "NOC")]
    split = judged("unclear", "LMT", "NOC") | judged("higher", "RTX")
    result = writer(answer(stocks=arms), OK, NONE_SMALLER, split).write(EVENT, SOURCES)
    assert [s["direction"] for s in result["stocks"]] == ["unclear"] * 3
    split = judged("higher", "LMT", "NOC") | judged("unclear", "RTX")
    result = writer(answer(stocks=arms), OK, NONE_SMALLER, split).write(EVENT, SOURCES)
    assert [s["direction"] for s in result["stocks"]] == ["up", "unclear", "up"]


def test_only_smaller_companies_are_offered_as_smaller():
    offered = summarise.smaller_companies_for(EVENT, {"FRO"})
    assert offered and all(c.value < 50 and c.does for c in offered)
    assert "FRO" not in {c.ticker for c in offered}


def test_the_interesting_pick_can_be_none(writer):
    assert writer({"number": 0}).choose([EVENT]) is None
    assert writer({"number": 1}).choose([EVENT]) is EVENT
    assert writer(None).choose([EVENT]) is None


def fake_llama(content='{"a": 1}', finish="stop", error=None):
    def reply(**request):
        if error:
            raise error
        return {"choices": [{"message": {"content": content}, "finish_reason": finish}], "usage": {}}

    m = object.__new__(model.Model)
    m.llama, m.deadline = SimpleNamespace(create_chat_completion=reply), float("inf")
    return m


@pytest.mark.parametrize("setup, expected", [
    ({}, {"a": 1}),
    ({"finish": "length"}, None),
    ({"content": '{"a": '}, None),
    ({"error": ValueError("Requested tokens exceed context window")}, None),
])
def test_bad_model_output_is_dropped(setup, expected):
    assert fake_llama(**setup).ask("", "", {}) == expected


def test_a_slow_machine_stops_using_ai_in_time():
    m = fake_llama()
    m.deadline = 0
    with pytest.raises(model.Unavailable, match="time limit"):
        m.ask("", "", {})


@pytest.mark.parametrize("body, works", [(b"the real model", True), (b"something else", False)])
def test_only_the_expected_model_file_is_used(tmp_path, monkeypatch, body, works):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def raise_for_status(self): pass
        def json(self): return {"token": "t"}
        def iter_content(self, _): yield body

    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    monkeypatch.setattr(model, "SHA256", hashlib.sha256(b"the real model").hexdigest())
    monkeypatch.setattr(model.requests, "get", lambda *a, **k: Response())
    if works:
        assert model.download().read_bytes() == body
    else:
        with pytest.raises(model.Unavailable):
            model.download()
        assert list(tmp_path.iterdir()) == []
