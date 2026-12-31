"""Step 2. Drop junk and duplicates, then group articles about the same event."""
from __future__ import annotations

import logging
import math
import re
from collections import Counter, defaultdict

from . import config
from .models import Article, Event

log = logging.getLogger(__name__)

SIMILARITY = 0.42  # how alike two headlines must be to count as one event
_STOP = frozenset(
    """a about after against all also amid an and another any are as at be been before being between but by can
    could day days did do does down during each few first for from get gets had has have he her here him his how
    if in into is it its just last latest let like make makes many may more most much must near new next no not now
    of off on one only or other our out over own part per put report reports s said say says see set she should show
    shows so some still such t take takes than that the their them then there these they this those three through time to
    today told too two under until up update us use very was way we week were what when where which while who why
    will with year years yesterday you your news today breaking video exclusive 2026 2027""".split()
)


def usable(article: Article) -> bool:
    return (
        article.outlet not in config.outlets("blocked_outlets")
        and 25 <= len(article.title) <= 220
        and sum(c.isascii() for c in article.title) > 0.9 * len(article.title)
        and not config.headline_pattern("blocked_headlines").search(article.title)
    )


def _better(a: Article, b: Article) -> bool:
    """Of two copies of a story, prefer one that came with text, then one from
    an outlet on the trusted list."""
    trusted = config.outlets("trusted_outlets")
    return (bool(a.snippet), -trusted.get(a.outlet, 999)) > (bool(b.snippet), -trusted.get(b.outlet, 999))


def fingerprint(title: str) -> str:
    return re.sub(r"\W+", " ", title.lower()).strip()


def group(articles: list[Article]) -> list[Event]:
    """Returns one Event per story. Each article in an event is an independent
    write-up: copies of one wire story, reprinted under the same headline by a
    chain of local papers, are collapsed to one."""
    unique: dict[str, Article] = {}
    copies: Counter[str] = Counter()
    for article in articles:
        if usable(article):
            key = fingerprint(article.title)
            copies[key] += 1
            if key not in unique or _better(article, unique[key]):
                unique[key] = article
    log.info("Filter: %d articles, %d distinct headlines", len(articles), len(unique))

    keys = sorted(unique, key=lambda k: (-copies[k], k))
    tokens = {k: words_in(unique[k].title) for k in keys}
    frequency = Counter(t for ts in tokens.values() for t in ts)
    vectors = {k: word_vector(tokens[k], frequency, len(keys)) for k in keys}

    centres: list[dict[str, float]] = []  # sum of the members' vectors
    lengths: list[float] = []  # squared length of each centre
    members: list[list[str]] = []
    index: dict[str, dict[int, float]] = defaultdict(dict)  # word -> {group: weight}
    too_common = max(50, len(keys) // 100)
    for key in keys:
        vector = vectors[key]
        if len(vector) < 3:
            continue
        # Words that appear in very many headlines can't pick out an event by
        # themselves, so they count towards a match but never start one.
        dots: dict[int, float] = defaultdict(float)
        common = []
        for word, weight in vector.items():
            if frequency[word] > too_common:
                common.append(word)
                continue
            for i, centre_weight in index[word].items():
                dots[i] += weight * centre_weight
        best, best_score = -1, SIMILARITY
        for i, dot in dots.items():
            dot += sum(vector[w] * centres[i].get(w, 0.0) for w in common)
            score = dot / math.sqrt(lengths[i])
            if score > best_score:
                best, best_score = i, score
        if best < 0:
            best = len(centres)
            centres.append({})
            lengths.append(0.0)
            members.append([])
        members[best].append(key)
        centre = centres[best]
        for word, weight in vector.items():
            old = centre.get(word, 0.0)
            centre[word] = old + weight
            lengths[best] += (old + weight) ** 2 - old**2
            index[word][best] = old + weight

    events = []
    for i, group_keys in enumerate(members):
        # Lead with the headline closest to the middle of the group.
        length = math.sqrt(lengths[i])
        group_keys.sort(key=lambda k: -sum(v * centres[i][w] for w, v in vectors[k].items()) / length)
        events.append(Event([unique[k] for k in group_keys]))
    log.info("Group: %d events, %d with 3 or more write-ups", len(events), sum(len(e.articles) > 2 for e in events))
    return events


_REACTION = re.compile(r"""['‘“"].+['’”"]|!|\b(condemn|react|slam|urge|protest|call(s|ed)? for|support|denounce|oppose|defend)""", re.I)


def headline_for(articles: list[Article]) -> str:
    """The headline that best covers what all the others say, so a story leads
    with "US strikes Cuba" and not with one country's reaction to it."""
    counts = Counter(t for a in articles for t in words_in(a.title))

    def fit(article: Article) -> float:
        words = words_in(article.title)
        reaction = 0.7 if _REACTION.search(article.title) else 1.0
        return reaction * sum(counts[w] for w in words) / (len(words) + 3)

    return max(articles, key=fit).title


def event_words(event: Event, count: int = 6) -> set[str]:
    """The words that sum up an event: those in at least a third of its headlines."""
    seen = Counter(t for a in event.articles for t in words_in(a.title))
    needed = max(1, len(event.articles) / 3)
    return {w for w, n in seen.most_common(count) if n >= needed}


_ALIASES = {
    "u.s": "america", "us": "america", "american": "america", "usa": "america", "cuban": "cuba", "russian": "russia",
    "chinese": "china", "beijing": "china", "ukrainian": "ukraine", "kyiv": "ukraine", "iranian": "iran", "tehran": "iran",
    "israeli": "israel", "moscow": "russia", "kremlin": "russia", "japanese": "japan", "indian": "india", "british": "uk",
    "britain": "uk", "german": "germany", "french": "france", "venezuelan": "venezuela", "havana": "cuba", "airstrike": "strike",
    "attack": "strike", "bombing": "strike", "saudi": "saudi", "korean": "korea", "taiwanese": "taiwan", "nations": "un",
}


def words_in(title: str) -> list[str]:
    # "US" is a country but "us" is a stop word, so resolve it before lowering.
    title = re.sub(r"\b(?:US|U\.S\.?|USA)(?!\w)", " america ", title)
    title = re.sub(r"\b(?:UN|U\.N\.?)(?!\w)", " nations ", title)
    words = re.findall(r"[a-z0-9]+(?:\.[a-z0-9]+)*", re.sub(r"['’]s\b", "", title.lower()))
    result = []
    for word in words:
        if word in _STOP or len(word) < 2:
            continue
        result.append(_ALIASES.get(word) or _ALIASES.get(_stem(word)) or _stem(word))
    return list(dict.fromkeys(result))


def _stem(word: str) -> str:
    for ending, replacement in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""), ("es", "e"), ("s", "")):
        if word.endswith(ending) and len(word) - len(ending) >= 4 and not word.endswith("ss"):
            return word[: -len(ending)] + replacement
    return word


def word_vector(words: list[str], frequency: Counter, total: int) -> dict[str, float]:
    raw = {w: math.log(1 + total / frequency[w]) for w in words}
    length = math.sqrt(sum(v * v for v in raw.values())) or 1.0
    return {w: v / length for w, v in raw.items()}

