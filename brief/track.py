"""Track record. Logs every predicted direction, then compares it with what the
share price did after one day and one week, misses included. The steadier picks
are also checked after three months."""
from __future__ import annotations

import logging
import os
import time
from datetime import date, timedelta

import requests

from . import config, vault
from .collect import USER_AGENT
from .prices import Prices

log = logging.getLogger(__name__)
NAME = "predictions"
PRICES_URL = "https://www.alphavantage.co/query"
DAILY_REQUESTS = 20  # the free key allows 25 a day
PAUSE = 13  # seconds between requests; the free key allows 5 a minute
GIVE_UP = 30  # days after which a missing price is no longer looked for
QUARTER = 91


def load() -> list[dict]:
    return vault.read(NAME) or []


def record(brief: dict) -> int:
    """Log today's up and down calls. Running twice in a day replaces the first run."""
    rows = [r for r in load() if r["date"] != brief["date"]]
    chosen = {(p["story"]["id"], p["ticker"]): group for group, picks in (brief.get("picks") or {}).items() for p in picks}
    month = (date.fromisoformat(brief["date"]) - timedelta(days=30)).isoformat()
    # The same steadier pick often comes back for days. Count it once a month.
    counted = {r["ticker"] for r in rows if r.get("pick") == "steady" and r["date"] > month}
    chosen = {key: group for key, group in chosen.items() if group != "steady" or key[1] not in counted}
    new = [
        {
            "date": brief["date"], "story": story["id"], "headline": story["headline"], "topic": story["topic"],
            "ticker": stock["ticker"], "name": stock["name"], "direction": stock["direction"],
            "confidence": story["confidence"], "pick": chosen.pop((story["id"], stock["ticker"]), None),
            "day": None, "week": None, "quarter": None,
        }
        for story in brief["stories"]
        for stock in story["stocks"]
        if stock["direction"] in ("up", "down")
    ]
    # What is left are steadier picks that come from an earlier brief's story.
    new += [
        {
            "date": brief["date"], "story": f"{brief['date']}-pick", "headline": p["story"]["headline"], "topic": "",
            "ticker": p["ticker"], "name": p["name"], "direction": "up", "confidence": p["confidence"], "pick": "steady",
            "day": None, "week": None, "quarter": None,
        }
        for p in (brief.get("picks") or {}).get("steady", [])
        if (p["story"]["id"], p["ticker"]) in chosen
    ]
    vault.write(NAME, rows + new)
    return len(new)


def update(today: str, shares: Prices | None = None) -> None:
    """Fill in results that are now due, from Massive's prices where there are
    any and Alpha Vantage's for the rest."""
    key = os.environ.get("ALPHAVANTAGE_API_KEY")
    rows = load()
    due = [r for r in rows if _due(r, today)]
    if not due:
        return
    if not key and not shares:
        log.info("%d results are due but there is no key for share prices", len(due))
        return
    asked = 0
    for ticker in dict.fromkeys(r["ticker"] for r in due):
        company = config.companies().get(ticker)
        if not company:
            continue
        prices = shares.closes(company.us_symbol) if shares and company.us_symbol else {}
        if not prices and key and asked < DAILY_REQUESTS:
            if asked:
                time.sleep(PAUSE)
            asked += 1
            prices = _prices(company.price_symbol, key)
        for row in due:
            if row["ticker"] == ticker:
                score(row, prices, today)
    vault.write(NAME, rows)


def _due(row: dict, today: str) -> bool:
    age = (date.fromisoformat(today) - date.fromisoformat(row["date"])).days
    if row.get("pick") == "steady" and row["quarter"] is None and QUARTER < age <= QUARTER + GIVE_UP:
        return True
    return age <= GIVE_UP and ((row["day"] is None and age >= 1) or (row["week"] is None and age >= 8))


def score(row: dict, prices: dict[str, float], today: str) -> None:
    """The brief comes out before markets open, so the starting price is the last
    close before that date. "One day" is the first close after it, "one week" is
    the first close at least seven days later, and so on."""
    published = row["date"]
    before = [d for d in prices if d < published]
    if not before:
        return
    start = prices[max(before)]
    periods = {"day": 0, "week": 7} | ({"quarter": QUARTER} if row.get("pick") == "steady" else {})
    for name, days in periods.items():
        earliest = (date.fromisoformat(published) + timedelta(days=days)).isoformat()
        after = [d for d in prices if earliest <= d < today]
        if row[name] is None and after:
            change = round(100 * (prices[min(after)] / start - 1), 2)
            row[name] = {"change": change, "right": change > 0 if row["direction"] == "up" else change < 0}


def _prices(symbol: str, key: str) -> dict[str, float]:
    """Closing prices by date for the last 100 trading days."""
    try:
        response = requests.get(
            PRICES_URL, timeout=30, headers={"User-Agent": USER_AGENT},
            params={"function": "TIME_SERIES_DAILY", "symbol": symbol, "outputsize": "compact", "apikey": key},
        )
        series = response.json().get("Time Series (Daily)")
    except (requests.RequestException, ValueError) as error:
        log.warning("Prices for %s failed: %s", symbol, type(error).__name__)
        return {}
    if not series:
        log.warning("No prices for %s (limit reached or unknown symbol)", symbol)
        return {}
    return {day: float(row["4. close"]) for day, row in series.items()}
