"""Step 6. Assemble the brief and save it, locked, for the website."""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import config, stocks, vault
from .articles import Source
from .models import Event

log = logging.getLogger(__name__)
WATCH_DAYS = 35


def today() -> str:
    return datetime.now(ZoneInfo(os.environ.get("BRIEF_TIMEZONE", "Europe/London"))).strftime("%Y-%m-%d")


def outlet_count(event: Event) -> int:
    return len({o for e in [event, *event.related] for o in e.outlets})


def _links(sources: list[Source]) -> list[dict]:
    return [{"outlet": s.article.outlet, "title": s.article.title, "url": s.article.url} for s in sources]


def story(event: Event, sources: list[Source], draft: dict | None, number: int, date: str) -> dict:
    """One story. Without a draft that passed the checks, it carries only the
    outlets' own headlines and a general note on this type of news."""
    topic = config.topics()[event.topic]
    linked = draft["stocks"] if draft else stocks.exposed(event)
    names = config.countries()
    base = {
        "id": f"{date}-{number}",
        "topic": topic.key,
        "topic_label": topic.label,
        "score": event.score,
        "outlets": outlet_count(event),
        "sectors": list(topic.sectors) or sorted({s["sector"] for s in linked}),
        "regions": [names[c].name for c in event.countries[:3]],
        "sources": _links(sources),
    }
    if draft:
        return base | {"mode": "ai"} | draft
    return base | {
        "mode": "headlines",
        "headline": event.title,
        "effect": topic.effect,
        "stocks": linked,
        "confidence": "low",
    }


def watch_next(date: str) -> list[dict]:
    end = (datetime.fromisoformat(date) + timedelta(days=WATCH_DAYS)).strftime("%Y-%m-%d")
    calendar = config.calendar()
    if calendar[-1]["date"] <= end:
        log.warning("config/calendar.json runs out on %s, so add newer dates", calendar[-1]["date"])
    return [e for e in calendar if date <= e["date"] <= end]


def saved(first: str, before: str) -> list[dict]:
    """The briefs from the first date up to, but not including, the second. Newest first."""
    dates = sorted((p.stem for p in (config.DATA / "briefs").glob("*.enc")), reverse=True)
    return [vault.read(f"briefs/{d}") for d in dates if first <= d < before]


def save(brief: dict) -> None:
    """The brief itself, plus its line in the index that the archive page shows."""
    vault.write(f"briefs/{brief['date']}", brief)
    index = [row for row in vault.read("index") or [] if row["date"] != brief["date"]]
    index.append({"date": brief["date"], "headlines": [s["headline"] for s in brief["stories"][:3]]})
    vault.write("index", sorted(index, key=lambda row: row["date"], reverse=True))
