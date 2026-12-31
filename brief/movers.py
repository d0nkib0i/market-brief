"""The biggest share price moves of the last trading day, for big companies and
for smaller ones. Tiny companies and penny stocks are left out: config/movers.json
lists only companies worth at least $1 billion."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from . import config
from .prices import NEW_YORK, Prices

log = logging.getLogger(__name__)
EACH_WAY = 3
MIN_PRICE = 3  # dollars
MIN_TRADED = 20_000_000  # dollars in the day; below this a price can jump on a few trades


def movers(prices: Prices) -> dict | None:
    """The last trading day's top risers and fallers."""
    latest, now = _last_open(prices, datetime.now(NEW_YORK).date())
    _, before = _last_open(prices, latest) if latest else (None, {})
    if not before:
        log.warning("No prices for the last two trading days, so there are no top movers")
        return None
    return {"date": latest.isoformat()} | {size: _top(names, now, before) for size, names in config.movers().items()}


def _top(names: dict[str, str], now: dict, before: dict) -> dict[str, list[dict]]:
    rows = [
        {"ticker": ticker, "name": name, "change": round(100 * (now[ticker][0] / before[ticker][0] - 1), 1)}
        for ticker, name in names.items()
        if ticker in now and ticker in before
        and min(now[ticker][0], before[ticker][0]) >= MIN_PRICE and now[ticker][1] >= MIN_TRADED
    ]
    rows.sort(key=lambda r: r["change"])
    log.info("Prices: %d of %d companies", len(rows), len(names))
    return {
        "up": [r for r in reversed(rows[-EACH_WAY:]) if r["change"] > 0],
        "down": [r for r in rows[:EACH_WAY] if r["change"] < 0],
    }


def _last_open(prices: Prices, before: date) -> tuple[date | None, dict]:
    """The last day before this one with prices. Looks back far enough for a
    weekend next to a holiday."""
    for back in range(1, 7):
        day = before - timedelta(days=back)
        if day.weekday() < 5 and (found := prices.market(day)):
            return day, found
    return None, {}
