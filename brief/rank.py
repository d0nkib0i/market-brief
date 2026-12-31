"""Step 3. Score each event on coverage, the size of the economies or companies
involved, and how directly it touches a market topic."""
from __future__ import annotations

import logging
import math
from collections import Counter

from . import config
from .group import event_words, headline_for
from .models import Event

log = logging.getLogger(__name__)

# How much each part counts. They add up to 1.
COVERAGE, SIZE, DIRECTNESS = 0.40, 0.25, 0.35
FULL_COVERAGE = 60  # independent outlets needed for full marks on coverage
MIN_OUTLETS = 3
MIN_DIRECTNESS = 0.25
COMPANY_NAMED = 0.5  # directness of any story about a company on the list
MIN_STORIES, MAX_STORIES = 5, 8
STRONG = 75  # beyond MIN_STORIES, only stories scoring this much get in
MAX_PER_TOPIC = 3


def rank(events: list[Event]) -> list[Event]:
    """Market-moving events, best first. Each needs several outlets, at least
    one of them on the trusted list."""
    trusted = set(config.outlets("trusted_outlets"))
    ranked = []
    for event in events:
        if len(event.outlets) < MIN_OUTLETS or not trusted.intersection(event.outlets):
            continue
        score(event)
        if event.score_parts["directness"] >= MIN_DIRECTNESS:
            ranked.append(event)
    ranked.sort(key=lambda e: -e.score)
    return ranked


def score(event: Event) -> None:
    coverage = min(1.0, math.log1p(len(event.outlets)) / math.log1p(FULL_COVERAGE))
    event.countries = _countries(event)
    event.companies = _companies(event)
    known = config.countries()
    size = max(
        [known[c].size for c in event.countries]
        + [config.companies()[t].size for t in event.companies]
        + [0.15]
    )
    event.topic, directness = _topic(event)
    if event.companies and directness < COMPANY_NAMED:
        event.topic, directness = event.topic or "companies", COMPANY_NAMED
    if is_wrap(event):
        directness *= 0.6
    event.score_parts = {"coverage": coverage, "size": size, "directness": directness}
    event.score = round(100 * (COVERAGE * coverage + SIZE * size + DIRECTNESS * directness), 1)


def _topic(event: Event) -> tuple[str, float]:
    """The best-matching topic and how directly the event touches it. A topic in
    the headlines counts in full. A topic GDELT only found somewhere in the
    article body counts for far less, because long articles mention everything."""
    best, best_score = "", 0.0
    n = len(event.articles)
    for topic in config.topics().values():
        in_headline = sum(bool(topic.headline.search(a.title)) for a in event.articles) / n
        in_body = sum(bool(a.themes & topic.themes) for a in event.articles) / n
        # Half the headlines naming the topic is enough for full marks.
        value = topic.weight * min(1.0, 1.7 * in_headline * (0.6 + 0.4 * in_body) + 0.2 * in_body)
        if value > best_score:
            best, best_score = topic.key, value
    return best, round(best_score, 3)


def _countries(event: Event) -> list[str]:
    named: Counter[str] = Counter()
    for article in event.articles:
        for code, country in config.countries().items():
            if country.pattern.search(article.title):
                named[code] += 1
    enough = max(1, 0.2 * len(event.articles))
    found = [code for code, count in named.most_common(4) if count >= enough]
    if found:
        return found
    # No headline names a country, so use the one most articles are mainly about,
    # if there is one.
    places = Counter(a.countries[0] for a in event.articles if a.countries)
    return [c for c, n in places.most_common(1) if c in config.countries() and n > len(event.articles) / 2]


def _companies(event: Event) -> list[str]:
    enough = max(1, 0.3 * len(event.articles))
    found = []
    for ticker, company in config.companies().items():
        hits = sum(bool(company.pattern.search(a.title)) for a in event.articles)
        tagged = sum(company.price_symbol in a.symbols or ticker in a.symbols for a in event.articles)
        if company.ambiguous and hits and not tagged:
            # "Apple" or "Shell" needs the article to be about business.
            hits = sum(
                bool(company.pattern.search(a.title)) and any(company.name.split()[0].lower() in o for o in a.orgs)
                for a in event.articles
            )
        if hits + tagged >= enough:
            found.append((hits + tagged, ticker))
    return [t for _, t in sorted(found, key=lambda x: (-x[0], x[1]))[:4]]


def is_wrap(event: Event) -> bool:
    """True for "Wall Street closes lower" and the like: reports of what markets
    did, where the brief wants the news that moved them."""
    pattern = config.headline_pattern("market_wraps")
    return sum(bool(pattern.search(a.title)) for a in event.articles) >= 0.5 * len(event.articles)


def pick(ranked: list[Event], least: int = MIN_STORIES, most: int = MAX_STORIES, per_topic: int = MAX_PER_TOPIC) -> list[Event]:
    """The day's stories, with follow-ups folded into the story they belong to.
    One big event produces many headlines ("strikes on Cuba", "UN meets over
    Cuba") and would otherwise fill the whole brief."""
    chosen: list[tuple[Event, set[str]]] = []
    used: Counter[str] = Counter()
    for event in ranked:
        words = event_words(event)
        parent = next((c for c, w in chosen if _same_story(event, words, c, w)), None)
        if parent is not None:
            parent.related.append(event)
            continue
        topic = "wrap" if is_wrap(event) else event.topic
        limit = 1 if topic == "wrap" else per_topic
        full = len(chosen) >= most or (len(chosen) >= least and event.score < STRONG)
        if not full and used[topic] < limit:
            chosen.append((event, words))
            used[topic] += 1
    stories = [event for event, _ in chosen]
    for story in stories:
        story.headline = headline_for([a for e in [story, *story.related] for a in e.articles])
    return stories


def _same_story(a: Event, a_words: set[str], b: Event, b_words: set[str]) -> bool:
    shared = a_words & b_words
    if len(shared) >= 3 or len(shared - _BROAD) >= 2:
        return True
    # On any one day, two events on the same topic in the same country are nearly
    # always angles on one story.
    return a.topic == b.topic and bool(_distinctive(a) & _distinctive(b))


# Words that turn up in many unrelated stories.
_BROAD = frozenset(
    "america china russia ukraine iran israel india uk eu trump strike war military drone missile attack oil price "
    "rate market stock share deal talk billion million president minister government country world global".split()
)


def _distinctive(event: Event) -> set[str]:
    """Countries that identify a story. The biggest powers are in too much of
    the news to do that."""
    return set(event.countries) - {"US", "EU", "UK", "CH", "RS"}


def interesting(events: list[Event], used: list[Event]) -> list[Event]:
    """Widely covered stories that markets are likely to ignore, best first."""
    taken = {id(e) for story in used for e in [story, *story.related]}
    pool = []
    for event in events:
        if id(event) in taken or len(event.outlets) < 8:
            continue
        if not event.score_parts:
            score(event)
        if event.score_parts["directness"] < MIN_DIRECTNESS and curious(event):
            pool.append(event)
    return sorted(pool, key=lambda e: -len(e.outlets))


def curious(event: Event) -> bool:
    """True for science, nature, culture and discovery. Crime, celebrity and
    sport get heavy coverage too but aren't what this slot is for."""
    n = len(event.articles)
    yes = sum(bool(config.headline_pattern("interesting_yes").search(a.title)) for a in event.articles) / n
    no = sum(bool(config.headline_pattern("interesting_no").search(a.title)) for a in event.articles) / n
    return yes >= 0.25 and no < 0.2
