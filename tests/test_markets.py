"""Share prices, top movers, past events and top picks, without the internet."""
from datetime import date, timedelta

import pytest

from brief import config, movers, past, picks, prices, vault
from brief.prices import Prices


class Answer:
    def __init__(self, status=200, rows=None):
        self.status_code, self.rows = status, rows

    def json(self):
        return {"results": self.rows}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise prices.requests.HTTPError(str(self.status_code))


@pytest.fixture
def service(monkeypatch):
    """Stands in for the price service. Give it answers, get back the requests made."""
    monkeypatch.setattr(prices.time, "sleep", lambda seconds: None)

    def make(*answers):
        asked, queue = [], list(answers)

        def get(url, **request):
            asked.append((url, request))
            return queue.pop(0)

        monkeypatch.setattr(prices.requests, "get", get)
        return asked

    return make


def test_the_key_stays_out_of_web_addresses(service):
    asked = service(Answer(rows=[{"t": 1767070800000, "c": 10.0}]))
    assert Prices("secret").closes("XOM") == {"2025-12-30": 10.0}
    url, request = asked[0]
    assert "secret" not in url and "secret" not in str(request["params"])
    assert request["headers"]["Authorization"] == "Bearer secret"


def test_a_share_is_only_asked_for_once(service):
    asked = service(Answer(rows=[{"t": 1767070800000, "c": 10.0}]))
    share = Prices("k")
    assert share.closes("XOM") is share.closes("XOM")
    assert len(asked) == 1


def test_price_faults_give_no_prices_and_never_an_error(service, capsys):
    service(Answer(429), Answer(rows=[{"T": "A", "c": 2.0, "v": 5}]))
    assert Prices("k").market(date(2026, 12, 30)) == {"A": (2.0, 10.0)}  # the second try worked
    service(Answer(500), Answer(500))
    assert Prices("k").closes("XOM") == {}
    service(Answer(403))
    assert Prices("k").market(date(2026, 12, 31)) == {}
    asked = service(Answer(401))
    share = Prices("wrong")
    assert share.closes("XOM") == share.closes("BP") == {}
    assert len(asked) == 1 and "::warning::" in capsys.readouterr().out


class Market:
    """Prices for whole days, by date."""

    def __init__(self, days):
        self.days = days

    def market(self, day):
        return self.days.get(day.isoformat(), {})


def test_movers_leave_out_unlisted_cheap_and_barely_traded_shares(monkeypatch):
    monkeypatch.setattr(config, "movers", lambda: {"big": {"AAA": "A", "BBB": "B"}, "smaller": {"CCC": "C", "PEN": "P", "THN": "T"}})
    lots = 1e9
    before = {"AAA": (100, lots), "BBB": (100, lots), "CCC": (10, lots), "PEN": (1, lots), "THN": (10, lots), "XXX": (10, lots)}
    after = {"AAA": (103, lots), "BBB": (95, lots), "CCC": (12, lots), "PEN": (2, lots), "THN": (20, 1e6), "XXX": (50, lots)}
    today = prices.datetime.now(prices.NEW_YORK).date()
    weekdays = [d for d in (today - timedelta(days=i) for i in range(1, 9)) if d.weekday() < 5]
    # The newest weekday has no prices, as on a holiday.
    result = movers.movers(Market({weekdays[1].isoformat(): after, weekdays[2].isoformat(): before}))
    assert result["date"] == weekdays[1].isoformat()
    assert result["big"] == {"up": [{"ticker": "AAA", "name": "A", "change": 3.0}], "down": [{"ticker": "BBB", "name": "B", "change": -5.0}]}
    assert [r["ticker"] for r in result["smaller"]["up"]] == ["CCC"]
    assert movers.movers(Market({})) is None


SHARE = {"2026-03-06": 100.0, "2026-03-09": 104.0, "2026-03-10": 110.0}
FLAT = {"2026-03-06": 500.0, "2026-03-09": 505.0, "2026-03-10": 510.0}


def test_a_past_move_runs_from_before_the_news_to_the_day_after_less_the_market():
    assert past.move("2026-03-09", SHARE, FLAT) == pytest.approx(8.0)
    assert past.move("2026-03-08", SHARE, FLAT) == pytest.approx(3.0)  # a Sunday
    assert past.move("2026-03-10", SHARE, FLAT) is None  # no close after it yet
    assert past.move("2026-03-06", SHARE, FLAT) is None


STORY = {"headline": "China limits rare earth exports", "effect": "Prices may rise.", "topic": "minerals", "stocks": []}


def past_event(day, headline="China tightens rare earth export limits", topic="minerals"):
    return {"date": day, "headline": headline, "topic": topic}


def test_similar_news_close_together_counts_once():
    events = [past_event(d) for d in ("2026-03-01", "2026-03-03", "2026-03-09")]
    events += [past_event("2026-04-01", topic="oil"), past_event("2026-05-01", "Gold hits record in London")]
    assert [e["date"] for e in past.similar(STORY, events)] == ["2026-03-09", "2026-03-03"]


def test_the_ai_chooses_from_the_shortlist():
    class Chooser:
        def ask(self, material, task, schema):
            assert "Gold hits record" not in material  # shares no words with the story
            return {"kind": "export limits", "matches": [1, 1]}

    events = [past_event("2026-03-01"), past_event("2026-05-01", "Gold hits record in London")]
    assert [e["date"] for e in past.similar(STORY, events, Chooser())] == ["2026-03-01"]


def test_past_events_include_saved_briefs_but_not_the_last_week(private_data):
    for day in ("2026-12-10", "2026-12-28"):
        vault.write(f"briefs/{day}", {"date": day, "stories": [{"topic": "oil", "headline": f"Brief of {day}"}]})
    events = past.load("2026-12-31")
    assert past_event("2026-12-09", "Brief of 2026-12-10", "oil") in events
    assert max(e["date"] for e in events) <= "2026-12-24"
    assert {e["topic"] for e in events} <= config.topics().keys()


def test_moves_need_several_events():
    class Shares:
        def closes(self, symbol):
            start = date(2026, 1, 1)
            step = 0.0 if symbol == past.MARKET else 1.0
            return {(start + timedelta(days=i)).isoformat(): 100 + step * i for i in range(90)}

    days = ["2026-01-05", "2026-01-15", "2026-02-02", "2026-02-20"]
    story = {"similar": [past_event(d) for d in days], "stocks": [{"ticker": "MP"}, {"ticker": "EZJ"}]}
    past.add_moves(story, Shares())
    assert story["stocks"][0]["past"]["count"] == story["stocks"][0]["past"]["up"] == 4
    assert "past" not in story["stocks"][1]  # only traded in London
    story = {"similar": story["similar"][:3], "stocks": [{"ticker": "MP"}]}
    past.add_moves(story, Shares())
    assert "past" not in story["stocks"][0]


def call(ticker, direction="up", **more):
    company = config.companies()[ticker]
    return {"ticker": ticker, "name": company.name, "sector": company.sector, "direction": direction, "link": "why", "risk": "risk"} | more


def story(number, *stocks, score=80, headline="Something happened", mode="ai"):
    return {"id": f"d-{number}", "mode": mode, "score": score, "confidence": "medium", "headline": headline, "stocks": list(stocks)}


def day(*stories, on="2026-12-31"):
    return {"date": on, "stories": list(stories)}


class Lines:
    """Share prices that rise or fall steadily, with a daily wobble in percent."""

    def __init__(self, **shares):
        self.shares = shares

    def closes(self, symbol):
        growth, wobble = self.shares.get(symbol, (1.0005, 0.5))
        price, result = 100.0, {}
        for i in range(500):
            price *= growth * (1 + (wobble if i % 2 else -wobble) / 100)
            result[(date(2025, 1, 1) + timedelta(days=i)).isoformat()] = price
        return result


def tickers(groups):
    return {name: [p["ticker"] for p in group] for name, group in groups.items()}


def test_picks_are_grouped_by_size_and_by_how_much_the_price_swings():
    brief = day(story(1, call("MP"), call("XOM"), call("CCJ")), story(2, call("LMT")))
    groups = picks.choose(brief, [], Lines(LMT=(1.0005, 6)))
    assert tickers(groups) == {"long_shot": ["MP", "LMT"], "medium": ["CCJ"], "steady": ["XOM"]}
    steady = groups["steady"][0]
    assert steady["profile"]["gain"] > 0 and steady["profile"]["swing"] <= picks.CALM
    assert steady["risk"] == "risk" and steady["story"]["id"] == "d-1"


def test_a_falling_share_is_never_called_steady():
    assert tickers(picks.choose(day(story(1, call("XOM"))), [], Lines(XOM=(0.9995, 0.5)))) == {
        "long_shot": [], "medium": ["XOM"], "steady": []}


def test_nothing_is_called_steady_without_prices():
    groups = picks.choose(day(story(1, call("MP"), call("XOM"), call("EZJ"))), [], None)
    assert tickers(groups) == {"long_shot": ["MP"], "medium": ["XOM"], "steady": []}


def test_the_steadier_group_draws_on_earlier_briefs():
    earlier = [day(story(1, call("JPM")), on="2026-12-20"), day(story(1, call("JPM"), call("MP")), on="2026-12-10")]
    groups = picks.choose(day(story(1, call("CCJ"))), earlier, Lines())
    assert tickers(groups) == {"long_shot": [], "medium": ["CCJ"], "steady": ["JPM"]}
    assert groups["steady"][0]["stories"] == 2


def test_a_steadier_pick_needs_past_events_on_its_side():
    against = call("XOM", past={"count": 9, "up": 4, "middle": -0.7})
    assert not any(picks.choose(day(story(1, against)), [], Lines()).values())


def test_picks_need_a_clear_rise():
    down, vague = call("XOM", "down"), call("CCJ", "unclear")
    assert tickers(picks.choose(day(story(1, call("XOM"), score=70), story(2, down), story(3, vague)), [], Lines()))["steady"] == []
    assert not any(picks.choose(day(story(1, vague), story(2, call("MP"), mode="headlines")), [], Lines()).values())


def test_past_events_move_a_pick_up_or_down():
    agrees = call("CCJ", past={"count": 8, "up": 7, "middle": 2.0})
    differs = call("TECK", past={"count": 8, "up": 1, "middle": -2.0})
    groups = picks.choose(day(story(1, differs, score=80), story(2, agrees, score=70)), [], Lines())
    assert tickers(groups)["medium"] == ["CCJ", "TECK"]
