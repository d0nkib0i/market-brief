"""Closing prices of shares traded in the US, from Massive (formerly
Polygon.io). Its free key allows 5 requests a minute, goes back two years, and
adds each day's prices after midnight in New York."""
from __future__ import annotations

import logging
import os
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from .collect import USER_AGENT

log = logging.getLogger(__name__)
URL = "https://api.massive.com/v2/aggs"
PAUSE = 12.5  # seconds between requests
YEARS_BACK = timedelta(days=720)
NEW_YORK = ZoneInfo("America/New_York")


class Prices:
    def __init__(self, key: str) -> None:
        self.key = key
        self.last = float("-inf")
        self.kept: dict[str, dict[str, float]] = {}

    @classmethod
    def from_settings(cls) -> Prices | None:
        key = os.environ.get("MASSIVE_API_KEY", "").strip()
        if not key:
            log.info("MASSIVE_API_KEY is not set, so there are no top movers or past price moves")
        return cls(key) if key else None

    def market(self, day: date) -> dict[str, tuple[float, float]]:
        """Every share's close and the value traded that day, in dollars. Empty
        if the market was shut or the day isn't available yet."""
        rows = self._get(f"grouped/locale/us/market/stocks/{day}")
        return {r["T"]: (r["c"], r["c"] * r.get("v", 0)) for r in rows}

    def closes(self, symbol: str) -> dict[str, float]:
        """One share's closes by date, for about the last two years."""
        if symbol not in self.kept:
            today = datetime.now(NEW_YORK).date()
            rows = self._get(f"ticker/{symbol}/range/1/day/{today - YEARS_BACK}/{today - timedelta(days=1)}", limit=5000)
            self.kept[symbol] = {f"{datetime.fromtimestamp(r['t'] / 1000, NEW_YORK):%Y-%m-%d}": r["c"] for r in rows}
        return self.kept[symbol]

    def _get(self, path: str, **params) -> list[dict]:
        """The rows of one answer, or none if it failed. A missing price should
        never stop the brief."""
        for attempt in range(2):
            if not self.key:
                return []
            time.sleep(max(0.0, self.last + PAUSE - time.monotonic()))
            self.last = time.monotonic()
            try:
                response = requests.get(
                    f"{URL}/{path}", params=params, timeout=60,
                    headers={"Authorization": f"Bearer {self.key}", "User-Agent": USER_AGENT},
                )
                if response.status_code == 401:
                    print("::warning::MASSIVE_API_KEY was refused, so there are no top movers or past price moves")
                    self.key = ""
                    return []
                if response.status_code == 403:  # outside the free plan, such as a day that isn't over
                    log.info("Prices: a request was outside the free plan")
                    return []
                response.raise_for_status()
                return response.json().get("results") or []
            except (requests.RequestException, ValueError) as error:
                log.warning("Prices attempt %d failed: %s", attempt + 1, type(error).__name__)
                if attempt == 0:
                    time.sleep(60)  # long enough for the limit per minute to clear
        return []
