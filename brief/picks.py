"""Chooses the day's top picks: companies the news could lift, in three groups
from riskiest to steadiest.

The groups come from size and past prices, not from the AI. No group means a
share will rise, and track.py keeps score of each one."""
from __future__ import annotations

import math
import statistics

from . import config
from .prices import Prices

EACH = 2  # picks per group, from different sectors
WEIGHT = {"high": 1.0, "medium": 0.8, "low": 0.5}
NAMED = 1.5  # the story is about the company itself, not only its sector
OLDER = 0.5  # how much a story from an earlier brief counts for the steadier group
MONTH = 30  # days of briefs the steadier group draws on

BIG = 50  # billion dollars
SMALL = 10
CALM = 35  # percent a year; about what a typical big US company's shares swing
JUMPY = 65
CHECKED = 8  # steadier candidates to fetch prices for


def choose(brief: dict, earlier: list[dict], prices: Prices | None) -> dict[str, list[dict]]:
    today = _calls([brief])
    month = _calls([brief, *earlier])
    known = config.companies()
    profiles = {t: _profile(known[t], prices) for t in today}

    big = [t for t in _best_first(month) if (known[t].value or 0) >= BIG and t not in profiles][:CHECKED]
    profiles |= {t: _profile(known[t], prices) for t in big}

    groups: dict[str, list[dict]] = {"long_shot": [], "medium": [], "steady": []}
    for ticker in _best_first(month):
        past = month[ticker]["stock"].get("past")
        if past and past["up"] * 2 < past["count"]:
            continue  # news like this has mostly not helped it
        if (profile := profiles.get(ticker)) and _group(known[ticker], profile) == "steady":
            _add(groups["steady"], month[ticker], profile)
    for ticker in _best_first(today):
        profile = profiles[ticker]
        group = _group(known[ticker], profile)
        if group in ("long_shot", "medium"):
            _add(groups[group], today[ticker], profile)
    return groups


def _calls(briefs: list[dict]) -> dict[str, dict]:
    """Every company the stories say may rise, with its strongest story. The
    first brief is today's. A "may fall" counts against it."""
    found: dict[str, dict] = {}
    for number, brief in enumerate(briefs):
        for story in brief["stories"]:
            if story["mode"] != "ai":
                continue
            for stock in story["stocks"]:
                if stock["direction"] == "unclear" or stock["ticker"] not in config.companies():
                    continue
                score = _score(story, stock) * (OLDER if number else 1)
                call = found.setdefault(stock["ticker"], {"score": 0.0, "best": 0.0, "stories": 0, "stock": None})
                if stock["direction"] == "down":
                    call["score"] -= score
                    continue
                call["score"] += score
                call["stories"] += 1
                if score > call["best"]:
                    call |= {"best": score, "stock": stock, "confidence": story["confidence"],
                             "story": {"date": brief["date"], "id": story["id"], "headline": story["headline"]}}
    return {t: c for t, c in found.items() if c["score"] > 0 and c["stock"]}


def _score(story: dict, stock: dict) -> float:
    text = f"{story['headline']} {story.get('what_happened', '')}"
    named = NAMED if config.companies()[stock["ticker"]].pattern.search(text) else 1
    return story["score"] * WEIGHT[story["confidence"]] * named * _history(stock)


def _history(stock: dict) -> float:
    """From 0.5 to 1.5: how well past events back up the direction. A few events
    prove little, so the result stays near 1 until there are many."""
    past = stock.get("past")
    if not past:
        return 1.0
    agree = past["up"] if stock["direction"] == "up" else past["count"] - past["up"]
    return 0.5 + (agree + 2) / (past["count"] + 4)


def _best_first(calls: dict[str, dict]) -> list[str]:
    return sorted(calls, key=lambda t: -calls[t]["score"])


def _profile(company: config.Company, prices: Prices | None) -> dict | None:
    """Two years of the share price in three numbers, in percent."""
    closes = prices.closes(company.us_symbol) if prices and company.us_symbol else {}
    days = [closes[d] for d in sorted(closes)]
    if len(days) < 250:  # under a year is too little to judge
        return None
    daily = [math.log(b / a) for a, b in zip(days[-251:], days[-250:])]
    peak, worst = days[0], 0.0
    for price in days:
        peak = max(peak, price)
        worst = min(worst, price / peak - 1)
    return {
        "swing": round(100 * statistics.stdev(daily) * math.sqrt(252)),
        "gain": round(100 * (days[-1] / days[0] - 1)),
        "worst": round(100 * worst),
        "years": round(len(days) / 252, 1),
    }


def _group(company: config.Company, profile: dict | None) -> str | None:
    if company.value is None and not profile:
        return None  # nothing to judge the risk by
    value = company.value or BIG  # the unlisted ones are large European companies
    if value < SMALL or (profile and profile["swing"] >= JUMPY):
        return "long_shot"
    if profile and value >= BIG and profile["swing"] <= CALM and profile["gain"] > 0:
        return "steady"
    return "medium"


def _add(group: list[dict], call: dict, profile: dict | None) -> None:
    stock = call["stock"]
    if len(group) >= EACH or any(p["sector"] == stock["sector"] for p in group):
        return
    group.append({
        **{k: stock[k] for k in ("ticker", "name", "sector", "link", "risk", "past") if k in stock},
        "does": config.companies()[stock["ticker"]].does,
        "confidence": call["confidence"], "stories": call["stories"], "story": call["story"], "profile": profile,
    })
