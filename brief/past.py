"""Finds earlier news like today's, and what each linked company's shares did
around it.

config/past_events.jsonl lists the main market news of 2025 and 2026, one event
a line (see history.py). Newer events come from the saved briefs."""
from __future__ import annotations

import json
import logging
import statistics
from collections import Counter
from datetime import date, timedelta

from . import config, publish
from .group import word_vector, words_in
from .model import Model
from .prices import YEARS_BACK, Prices

log = logging.getLogger(__name__)
MARKET = "SPY"  # a fund that follows the 500 biggest US companies
SHORTLIST = 30  # events the AI chooses from
MIN_EVENTS = 4  # fewer than this says nothing about a share
SETTLED = 7  # days before an event counts as past, so today's story isn't compared with itself
SPACING = 5  # days; news of the same kind closer together than this is one event
CLOSE_MATCH = 0.3  # how alike the words must be when there is no AI to choose

CHOOSER = """Above is a news story from today, then a numbered list of older news.

- kind: what sort of event today's story is, in 3 to 8 words, such as "new US tariff on a metal", "attack on oil tankers", \
"ceasefire in a war" or "company settles a lawsuit".
- matches: the numbers of the older news that is that same kind of event. The same thing must have happened: a tariff matches \
a tariff, not a trade deal, and an attack matches an attack, not a threat, a prisoner swap or a ceasefire. It can be in another \
country or at another company if it would matter to the same industries. Sharing a name or a place is not enough.

Most of the list won't match. Leave matches empty if nothing does."""


def load(today: str) -> list[dict]:
    """Every event old enough to compare with and recent enough to have prices."""
    lines = (config.CONFIG / "past_events.jsonl").read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    first, last = _shift(today, -(YEARS_BACK.days - 7)), _shift(today, -SETTLED)
    for brief in publish.saved(first, today):
        news_day = _shift(brief["date"], -1)  # a brief covers the day before it
        events += [{"date": news_day, "topic": s["topic"], "headline": s["headline"]} for s in brief["stories"]]
    return [e for e in events if first <= e["date"] <= last]


def similar(story: dict, events: list[dict], model: Model | None = None) -> list[dict]:
    """Past events like this story, newest first."""
    options = shortlist(story, events)
    if not options:
        return []
    if model:
        listing = "\n".join(f"{i}. {e['headline']}" for i, e in enumerate(options, 1))
        shape = {"type": "object", "required": ["kind", "matches"], "properties": {
            "kind": {"type": "string"}, "matches": {"type": "array", "maxItems": 12, "items": {"type": "integer", "enum": list(range(1, len(options) + 1))}}}}
        today = f"{story['headline']}\n{story.get('what_happened', '')}\n{story['effect']}"
        answer = model.ask(f"<today>\n{today}\n</today>\n\n<older_news>\n{listing}\n</older_news>", CHOOSER, shape)
        chosen = [options[i - 1] for i in dict.fromkeys(answer["matches"])] if answer else []
    else:
        chosen = [e for e in options if e["likeness"] >= CLOSE_MATCH]
    kept: list[dict] = []
    for event in sorted(chosen, key=lambda e: e["date"], reverse=True):
        if not kept or _days(event["date"], kept[-1]["date"]) >= SPACING:
            kept.append({"date": event["date"], "headline": event["headline"]})
    return kept


def shortlist(story: dict, events: list[dict]) -> list[dict]:
    """The events on the same topic whose headlines are most like the story's."""
    pool = [(e, words_in(e["headline"])) for e in events if e["topic"] == story["topic"]]
    frequency = Counter(w for _, words in pool for w in words)
    mine = words_in(f"{story['headline']} {story.get('what_happened', '')}")
    for word in mine:
        frequency[word] += 1
    target = word_vector(mine, frequency, len(pool) + 1)
    scored = []
    for event, words in pool:
        likeness = sum(v * target.get(w, 0.0) for w, v in word_vector(words, frequency, len(pool) + 1).items())
        if likeness > 0:
            scored.append(event | {"likeness": likeness})
    scored.sort(key=lambda e: -e["likeness"])
    return scored[:SHORTLIST]


def add_moves(story: dict, prices: Prices) -> None:
    """Gives each linked company a "past": how often it beat the US market
    around those events, and the middle result."""
    if len(story["similar"]) < MIN_EVENTS:
        return
    known = config.companies()
    for stock in story["stocks"]:
        symbol = known[stock["ticker"]].us_symbol
        if not symbol:
            continue
        market = prices.closes(MARKET)
        share = prices.closes(symbol)
        moves = [m for e in story["similar"] if (m := move(e["date"], share, market)) is not None]
        if len(moves) >= MIN_EVENTS:
            stock["past"] = {"count": len(moves), "up": sum(m > 0 for m in moves), "middle": round(statistics.median(moves), 1)}


def move(day: str, share: dict[str, float], market: dict[str, float]) -> float | None:
    """How far a share beat or trailed the market, in percentage points, from the
    last close before the news to the first close after that day."""
    dates = share.keys() & market.keys()
    before, after = [d for d in dates if d < day], [d for d in dates if d > day]
    if not before or not after:
        return None
    start, end = max(before), min(after)
    if _days(end, start) > 7:  # a gap in the prices
        return None
    return 100 * (share[end] / share[start] - market[end] / market[start])


def _shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def _days(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
