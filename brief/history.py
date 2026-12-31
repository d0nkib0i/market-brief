"""Builds config/past_events.jsonl, the list of older market news that today's
stories are compared with. It only needs running again if the topics change."""
from __future__ import annotations

import json
import logging
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from . import config
from .collect import gdelt_file
from .group import group
from .rank import pick, rank

log = logging.getLogger(__name__)
HOURS = range(1, 24, 3)  # one 15-minute file from every three hours is enough for the big stories
ENOUGH = 1500  # articles; a day with fewer is a gap in the archive
MIN_SCORE = 55
PER_DAY, PER_TOPIC = 12, 5


def build(start: date, end: date) -> None:
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    path = config.CONFIG / "past_events.jsonl"
    found, gaps = [], 0
    with ProcessPoolExecutor() as pool:
        for number, events in enumerate(pool.map(_day, days), 1):
            gaps += events is None
            found += events or []
            if number % 50 == 0:
                log.info("%d of %d days, %d events", number, len(days), len(found))
    path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in found), encoding="utf-8")
    log.info("Saved %d events; %d days are missing from the archive", len(found), gaps)


def _day(day: date) -> list[dict] | None:
    logging.getLogger("brief.group").setLevel(logging.WARNING)  # two lines a day is too many
    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    with ThreadPoolExecutor(4) as pool:
        batches = list(pool.map(gdelt_file, [midnight + timedelta(hours=h) for h in HOURS]))
    articles = [a for batch in batches if batch for a in batch]
    if len(articles) < ENOUGH:
        return None
    ranked = [e for e in rank(group(articles)) if e.score >= MIN_SCORE]
    return [
        {"date": day.isoformat(), "topic": e.topic, "headline": e.title}
        for e in pick(ranked, least=PER_DAY, most=PER_DAY, per_topic=PER_TOPIC)
    ]
