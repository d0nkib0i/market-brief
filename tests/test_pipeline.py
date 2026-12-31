from brief import config, publish, rank, stocks, track
from brief.collect import clean_title, parse_gkg
from brief.group import group
from brief.models import Article, Event


def article(title, outlet="reuters.com", **kw):
    return Article(title=title, url=f"https://{outlet}/x", outlet=outlet, published="2026-12-30T05:00:00Z", source="gdelt", **kw)


def gkg_row(title="Oil jumps as tanker is hit near Hormuz", url="https://example.com/a", extras=None):
    row = [""] * 27
    row[1], row[3], row[4] = "20261230100000", "www.BBC.co.uk", url
    row[7], row[9], row[13] = "ENV_OIL;ARMEDCONFLICT;", "1#Iran#IR#IR#1#2#IR;4#Tehran, Iran#IR#IR26#1#2#3", "shell plc"
    row[26] = extras if extras is not None else f"<PAGE_TITLE>{title}</PAGE_TITLE>"
    return "\t".join(row)


def test_parse_gkg_reads_the_fields_we_use():
    [a] = parse_gkg(gkg_row("Oil &amp; gas prices jump | Example News"))
    assert a.title == "Oil & gas prices jump | Example News"  # too short to trim safely
    assert a.outlet == "bbc.com"
    assert a.countries == ("IR",)
    assert "ENV_OIL" in a.themes


def test_parse_gkg_skips_rows_it_cannot_use():
    assert parse_gkg("short\trow\n" + gkg_row(extras="") + "\n" + gkg_row(url="javascript:alert(1)")) == []


def test_clean_title_drops_site_names_but_not_content():
    assert clean_title("Fed holds rates and signals two cuts - Reuters") == "Fed holds rates and signals two cuts"
    long = "Oil jumps on tanker attack - and airlines face much higher fuel bills in the new year"
    assert clean_title(long) == long


def test_copies_of_one_wire_story_count_once():
    copies = [article("Protest held outside embassy over new tariffs", f"local{i}.co.uk") for i in range(150)]
    [event] = group(copies)
    assert len(event.outlets) == 1


def test_different_write_ups_of_one_event_are_grouped():
    events = group([
        article("Google says hacker stole code from two Gemini AI models", "bbc.com"),
        article("Hacker stole Gemini AI code, Google says", "cnbc.com"),
        article("Heavy snow closes roads across northern Scotland", "sky.com"),
    ])
    assert sorted(len(e.articles) for e in events) == [1, 2]


def test_junk_is_filtered():
    assert group([
        article("3 stocks to buy before the new year begins"),
        article("Shareholder alert: law firm investigates Example Corp"),
        article("Fed raises rates by a quarter point in surprise move", "prnewswire.com"),
    ]) == []


def event(*titles, outlets=("reuters.com", "bbc.com", "cnbc.com", "ft.com"), **kw):
    return Event([article(titles[i % len(titles)], o, **kw) for i, o in enumerate(outlets)])


def test_ranking_prefers_direct_market_news():
    oil = event("Iran closes Strait of Hormuz to oil tankers")
    local = event("Village fete raises record sum for new hall")
    assert rank.rank([local, oil]) == [oil]
    assert oil.topic == "oil"


def test_ranking_needs_a_trusted_outlet():
    assert rank.rank([event("Fed cuts interest rates by half a point", outlets=("a.com", "b.com", "c.com", "d.com"))]) == []


def test_follow_ups_are_folded_into_one_story():
    main = event("US airstrikes hit Cuba naval base")
    reaction = event("China condemns US airstrikes on Cuba")
    other = event("Bank of England holds interest rates at 3.5%")
    stories = rank.pick(rank.rank([main, reaction, other]))
    assert len(stories) == 2
    assert sum(len(s.related) for s in stories) == 1


def test_everyday_words_are_not_mistaken_for_companies():
    pie = event("Apple pie recipe contest draws record crowd")
    rank.score(pie)
    assert pie.companies == []
    phone = event("Apple faces new tariffs on iPhones from China", orgs=("apple inc",))
    rank.score(phone)
    assert phone.companies == ["AAPL"]


def test_us_the_country_is_not_us_the_pronoun():
    pattern = config.countries()["US"].pattern
    assert pattern.search("US sanctions Iran")
    assert not pattern.search("Tell us about your home")


def test_headlines_only_story_makes_no_prediction():
    e = event("Iran closes Strait of Hormuz to oil tankers")
    rank.score(e)
    result = publish.story(e, [], None, 1, "2026-12-30")
    assert result["mode"] == "headlines"
    assert result["confidence"] == "low"
    assert {s["direction"] for s in result["stocks"]} <= {"unclear"}


def test_company_news_only_links_companies_that_are_named():
    e = event("Hyundai and Kia agree $80 million settlement over US engine fires")
    rank.score(e)
    assert e.topic == "companies"
    assert stocks.exposed(e) == []


def test_config_is_consistent():
    sectors = {c.sector for c in config.companies().values()}
    for topic in config.topics().values():
        assert set(topic.sectors) <= sectors, topic.key
    places = {code for c in config.companies().values() for code in c.countries}
    assert places - set(config.countries()) <= {"NO"}
    for topic in config.topics().values():
        assert set(topic.smaller) <= sectors, topic.key
    big, smaller = config.movers()["big"], config.movers()["smaller"]
    assert not big.keys() & smaller.keys()
    dates = [e["date"] for e in config.calendar()]
    assert dates == sorted(dates)
    assert all(e["link"].startswith("https://") for e in config.calendar())


PRICES = {"2026-12-28": 90.0, "2026-12-29": 100.0, "2026-12-30": 103.0, "2027-01-05": 101.0, "2027-01-06": 95.0}


def prediction(direction="up"):
    return {"date": "2026-12-30", "ticker": "XOM", "direction": direction, "day": None, "week": None}


def test_track_record_counts_hits_and_misses():
    row = prediction("up")
    track.score(row, PRICES, "2027-01-08")
    assert row["day"] == {"change": 3.0, "right": True}
    assert row["week"] == {"change": -5.0, "right": False}
    row = prediction("down")
    track.score(row, PRICES, "2027-01-08")
    assert (row["day"]["right"], row["week"]["right"]) == (False, True)


def test_track_record_waits_for_the_close():
    row = prediction()
    track.score(row, PRICES, "2026-12-30")  # today's price isn't final yet
    assert row["day"] is None
    track.score(row, {}, "2027-01-08")
    assert row["day"] is None


def test_rerunning_a_day_replaces_its_predictions(private_data):
    stock = {"ticker": "XOM", "name": "ExxonMobil", "direction": "up"}
    brief = {"date": "2026-12-30", "stories": [
        {"id": "2026-12-30-1", "headline": "h", "topic": "oil", "confidence": "low",
         "stocks": [stock, stock | {"ticker": "BP", "direction": "unclear"}]}]}
    assert track.record(brief) == 1
    track.record(brief)
    assert len(track.load()) == 1


def test_steadier_picks_are_logged_once_a_month_and_checked_after_three(private_data):
    def brief(day, picks):
        return {"date": day, "stories": [], "picks": {"long_shot": [], "medium": [], "steady": picks}}

    pick = {"ticker": "XOM", "name": "ExxonMobil", "confidence": "low", "story": {"id": "2026-12-01-1", "headline": "h"}}
    track.record(brief("2026-12-02", [pick]))
    track.record(brief("2026-12-03", [pick]))
    assert [(r["date"], r["pick"]) for r in track.load()] == [("2026-12-02", "steady")]
    row = track.load()[0]
    prices = {"2026-12-01": 100.0, "2026-12-02": 99.0, "2026-12-09": 101.0, "2027-03-03": 110.0}
    track.score(row, prices, "2027-03-04")
    assert row["quarter"] == {"change": 10.0, "right": True}
    track.record(brief("2027-01-04", [pick]))
    assert len(track.load()) == 2
