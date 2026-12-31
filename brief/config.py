"""Loads the JSON files in config/ and compiles their patterns."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
DATA = ROOT / "data"


def _load(name: str):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Topic:
    key: str
    label: str
    weight: float
    headline: re.Pattern
    themes: frozenset[str]
    sectors: tuple[str, ...]
    smaller: tuple[str, ...]  # more sectors to look in for smaller companies
    effect: str


@dataclass(frozen=True)
class Company:
    ticker: str
    name: str
    sector: str
    countries: tuple[str, ...]
    size: float
    price_symbol: str
    pattern: re.Pattern
    ambiguous: bool  # the name is also an everyday word, such as Apple or Shell
    us_symbol: str | None  # None if it isn't traded in the US
    value: float | None  # in billions of dollars, December 2026
    does: str  # what it does, for the less well-known ones


@dataclass(frozen=True)
class Country:
    code: str
    name: str
    size: float
    pattern: re.Pattern
    words: tuple[str, ...]


def _words(words: list[str], flags: int = 0) -> re.Pattern:
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, words)) + r")(?!\w)", flags)


@cache
def topics() -> dict[str, Topic]:
    return {
        key: Topic(
            key,
            t["label"],
            t["weight"],
            re.compile(rf"(?<!\w)(?:{t['headline']})(?!\w)", re.I),
            frozenset(t["themes"]),
            tuple(t["sectors"]),
            tuple(t["smaller"]),
            t["effect"],
        )
        for key, t in _load("topics.json").items()
    }


@cache
def companies() -> dict[str, Company]:
    return {
        c["ticker"]: Company(
            c["ticker"], c["name"], c["sector"], tuple(c["countries"]), c["size"], c["price_symbol"],
            _words(c["aliases"]), c.get("ambiguous", False),
            c.get("us_symbol") or (None if c["price_symbol"].endswith(".LON") else c["price_symbol"]),
            c.get("value"), c.get("does", ""),
        )
        for c in _load("companies.json")
    }


@cache
def countries() -> dict[str, Country]:
    # "us" would match the pronoun, so headlines are matched with their case
    # kept: "US" counts and "us" does not.
    result = {}
    for code, c in _load("countries.json").items():
        if code.startswith("_"):
            continue
        cased = [w.upper() if len(w.replace(".", "")) <= 3 else w.title() for w in c["words"]]
        result[code] = Country(code, c["name"], c["size"], _words(cased), tuple(c["words"]))
    return result


@cache
def outlets(name: str) -> dict[str, int]:
    """An outlet list from filters.json, mapped to its position in the list."""
    return {outlet: i for i, outlet in enumerate(_load("filters.json")[name])}


@cache
def headline_pattern(name: str) -> re.Pattern:
    """A pattern list from filters.json as one case-insensitive pattern."""
    parts = "|".join(_load("filters.json")[name])
    start = "" if name == "blocked_headlines" else r"(?<!\w)"
    return re.compile(f"{start}(?:{parts})", re.I)


@cache
def movers() -> dict[str, dict[str, str]]:
    """The companies that top movers are picked from, as {"big": {ticker: name}, "smaller": ...}."""
    return _load("movers.json")


def calendar() -> list[dict]:
    return _load("calendar.json")
