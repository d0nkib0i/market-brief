"""The two record types that move through the pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Article:
    title: str
    url: str
    outlet: str  # domain, e.g. "reuters.com"
    published: str  # ISO 8601, UTC
    source: str  # "gdelt" or "marketaux"
    themes: frozenset[str] = frozenset()
    countries: tuple[str, ...] = ()  # FIPS codes, most mentioned first
    orgs: tuple[str, ...] = ()
    symbols: tuple[str, ...] = ()  # tickers, Marketaux only
    snippet: str = ""  # text the source supplied besides the headline


@dataclass
class Event:
    """A group of articles about the same thing."""

    articles: list[Article]  # most representative first
    score: float = 0.0
    topic: str = ""  # key into config/topics.json, "" if none matched
    score_parts: dict[str, float] = field(default_factory=dict)
    countries: list[str] = field(default_factory=list)
    companies: list[str] = field(default_factory=list)  # tickers named in the news
    related: list[Event] = field(default_factory=list)  # follow-ups to the same story

    headline: str = ""  # best headline across the event and its related events

    @property
    def title(self) -> str:
        return self.headline or self.articles[0].title

    @property
    def outlets(self) -> list[str]:
        return list(dict.fromkeys(a.outlet for a in self.articles))
