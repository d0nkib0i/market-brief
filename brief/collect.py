"""Step 1. Pull the last 24 hours of articles from GDELT and Marketaux."""
from __future__ import annotations

import html
import io
import logging
import os
import re
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import requests

from .models import Article

log = logging.getLogger(__name__)

# GDELT publishes a "Global Knowledge Graph" file every 15 minutes. This is the
# Google Cloud Storage bucket behind data.gdeltproject.org, used directly
# because it supports HTTPS.
GDELT_FILES = "https://storage.googleapis.com/data.gdeltproject.org/gdeltv2"
MARKETAUX_URL = "https://api.marketaux.com/v1/news/all"
USER_AGENT = "market-brief/1.0"

# Column positions in a GKG 2.1 row.
_DATE, _OUTLET, _URL, _THEMES, _LOCATIONS, _ORGS, _EXTRAS = 1, 3, 4, 7, 9, 13, 26
# Outlets that use more than one domain, so they aren't counted or linked twice.
_SAME_OUTLET = {"bbc.co.uk": "bbc.com", "abcnews.go.com": "abcnews.com", "news.sky.com": "sky.com", "aol.co.uk": "aol.com"}
_TITLE = re.compile(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", re.S)


def collect(hours: int = 24, now: datetime | None = None) -> list[Article]:
    now = now or datetime.now(timezone.utc)
    articles = from_gdelt(hours, now)
    key = os.environ.get("MARKETAUX_API_KEY")
    if key:
        articles += from_marketaux(key, hours, now)
    else:
        log.info("MARKETAUX_API_KEY is not set, so using GDELT only")
    return articles


# --- GDELT -----------------------------------------------------------------


def from_gdelt(hours: int, now: datetime) -> list[Article]:
    end = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    stamps = [end - timedelta(minutes=15 * i) for i in range(hours * 4)]
    with ThreadPoolExecutor(8) as pool:
        batches = list(pool.map(_gdelt_file, stamps))
    missing = sum(b is None for b in batches)
    # The newest file or two is often not published yet. More than a tenth
    # missing means GDELT has a gap and the brief would be skewed.
    if missing > len(batches) // 10:
        raise RuntimeError(f"GDELT is missing {missing} of {len(batches)} files")
    articles = [a for batch in batches if batch for a in batch]
    log.info("GDELT: %d articles (%d files missing)", len(articles), missing)
    return articles


def _gdelt_file(stamp: datetime) -> list[Article] | None:
    url = f"{GDELT_FILES}/{stamp:%Y%m%d%H%M%S}.gkg.csv.zip"
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=60, headers={"User-Agent": USER_AGENT})
            if response.status_code == 404:
                return None
            response.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                text = archive.read(archive.namelist()[0]).decode("utf-8", "replace")
            return parse_gkg(text)
        except (requests.RequestException, zipfile.BadZipFile) as error:
            log.warning("GDELT %s attempt %d: %s", stamp, attempt + 1, error)
    return None


def parse_gkg(text: str) -> list[Article]:
    articles = []
    for line in text.split("\n"):
        row = line.split("\t")
        if len(row) < 27:
            continue
        title = _TITLE.search(row[_EXTRAS])
        if not title or not row[_URL].startswith("http"):
            continue
        countries = Counter()
        for place in row[_LOCATIONS].split(";"):
            parts = place.split("#")
            if len(parts) > 2 and parts[2]:
                countries[parts[2]] += 1
        articles.append(
            Article(
                title=clean_title(title[1]),
                url=row[_URL],
                outlet=_outlet(row[_OUTLET]),
                published=datetime.strptime(row[_DATE], "%Y%m%d%H%M%S").strftime("%Y-%m-%dT%H:%M:%SZ"),
                source="gdelt",
                themes=frozenset(t for t in row[_THEMES].split(";") if t),
                countries=tuple(c for c, _ in countries.most_common(6)),
                orgs=tuple(o for o in row[_ORGS].split(";") if o),
            )
        )
    return articles


def _outlet(domain: str) -> str:
    domain = domain.lower().removeprefix("www.")
    return _SAME_OUTLET.get(domain, domain)


def clean_title(raw: str) -> str:
    title = " ".join(html.unescape(html.unescape(raw)).split())
    # Drop a trailing " | Site name" or " - Site name". Only short tails go,
    # so "Oil jumps - and so do airlines' costs" keeps its second half.
    for _ in range(2):
        match = re.match(r"^(.{25,}?)\s+(?:[|»·]|[-–—])\s+([^|»·]{2,40})$", title)
        if not match or len(match[2].split()) > 5:
            break
        title = match[1]
    return title.strip()


# --- Marketaux -------------------------------------------------------------


def from_marketaux(key: str, hours: int, now: datetime) -> list[Article]:
    """Company news. The free plan returns 3 articles a page and allows 100
    requests a day, so MARKETAUX_PAGES (default 20) stays well inside it."""
    pages = int(os.environ.get("MARKETAUX_PAGES", "20"))
    after = (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M")
    articles: list[Article] = []
    for page in range(1, pages + 1):
        try:
            response = requests.get(
                MARKETAUX_URL,
                timeout=30,
                headers={"User-Agent": USER_AGENT},
                params={
                    "api_token": key,
                    "language": "en",
                    "filter_entities": "true",
                    "must_have_entities": "true",
                    "group_similar": "true",
                    "published_after": after,
                    "page": page,
                },
            )
        except requests.RequestException as error:
            # Never log the exception text: it contains the URL, and so the key.
            log.warning("Marketaux page %d failed: %s", page, type(error).__name__)
            break
        if response.status_code != 200:
            log.warning("Marketaux page %d: HTTP %d", page, response.status_code)
            break
        rows = response.json().get("data") or []
        articles += [a for a in map(_marketaux_article, rows) if a]
        if not rows:
            break
    log.info("Marketaux: %d articles", len(articles))
    return articles


def _marketaux_article(row: dict) -> Article | None:
    if not row.get("title") or not str(row.get("url", "")).startswith("http"):
        return None
    entities = row.get("entities") or []
    return Article(
        title=clean_title(row["title"]),
        url=row["url"],
        outlet=_outlet(row.get("source") or urlsplit(row["url"]).netloc),
        published=str(row.get("published_at", ""))[:19] + "Z",
        source="marketaux",
        orgs=tuple(e["name"].lower() for e in entities if e.get("name")),
        symbols=tuple(e["symbol"] for e in entities if e.get("symbol")),
        snippet=" ".join(filter(None, [row.get("description"), row.get("snippet")])),
    )
