"""Fetches the text of a story's articles, so the AI has more than headlines.

The text is only read to write a summary and check it. It is never saved or
published. Sites that disallow this in robots.txt are skipped, and nothing here
tries to get past a paywall."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cache
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
import trafilatura

from . import config
from .collect import USER_AGENT
from .models import Article, Event

log = logging.getLogger(__name__)
logging.getLogger("trafilatura").setLevel(logging.CRITICAL)

PER_STORY = 5  # articles given to the AI, and linked under the story
MAX_CHARS = 6000  # per article; news puts the facts at the top
MAX_BYTES = 3_000_000


@dataclass
class Source:
    article: Article
    text: str  # "" if only the headline is available


def sources_for(event: Event) -> list[Source]:
    """The best few articles on a story, one per outlet, with text if allowed."""
    trusted = config.outlets("trusted_outlets")
    own = {id(a) for a in event.articles}
    everything = [a for e in [event, *event.related] for a in e.articles]
    everything.sort(key=lambda a: (trusted.get(a.outlet, 999), id(a) not in own))
    chosen: dict[str, Article] = {}
    for article in everything:
        chosen.setdefault(article.outlet, article)
    # Fetch a few spares, then put the ones that came back with text first.
    candidates = list(chosen.values())[: PER_STORY * 2]
    with ThreadPoolExecutor(PER_STORY * 2) as pool:
        texts = list(pool.map(_text, candidates))
    found = [Source(a, t) for a, t in zip(candidates, texts)]
    found.sort(key=lambda s: not s.text)
    return found[:PER_STORY]


def _text(article: Article) -> str:
    if article.snippet:
        return article.snippet[:MAX_CHARS]
    try:
        if not _allowed(article.url):
            return ""
        with requests.get(article.url, timeout=15, stream=True, headers={"User-Agent": USER_AGENT}) as response:
            if response.status_code != 200 or "html" not in response.headers.get("Content-Type", ""):
                return ""
            page = response.raw.read(MAX_BYTES, decode_content=True)
        return (trafilatura.extract(page, include_comments=False, include_tables=False) or "")[:MAX_CHARS]
    except Exception as error:  # a broken page must never stop the brief
        log.debug("No text from %s: %s", article.outlet, type(error).__name__)
        return ""


def _allowed(url: str) -> bool:
    parts = urlsplit(url)
    rules = _robots(f"{parts.scheme}://{parts.netloc}")
    return rules is not None and rules.can_fetch(USER_AGENT, url)


@cache
def _robots(site: str) -> RobotFileParser | None:
    rules = RobotFileParser()
    try:
        response = requests.get(f"{site}/robots.txt", timeout=10, headers={"User-Agent": USER_AGENT})
    except requests.RequestException:
        return None
    if response.status_code >= 500 or response.status_code in (401, 403):
        return None
    rules.parse(response.text.splitlines() if response.status_code == 200 else [])
    return rules
