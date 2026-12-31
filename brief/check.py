"""Step 5. Rules a draft must pass before it is published. These run in code, so
the AI can't talk its way past them. A second AI pass then checks the claims."""
from __future__ import annotations

import re

from . import config

_SCALE = {
    "k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9,
    "t": 1e12, "tn": 1e12, "trillion": 1e12,
}
# "one" and "two" are left out: they are mostly used as ordinary words.
_SPELLED = {
    w: i
    for i, w in enumerate(
        "three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
        "eighteen nineteen twenty".split(), 3)
} | {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_NUMBER = re.compile(
    r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:[\s-]?(thousand|million|billion|trillion|bn|mn|tn|k|m|b|t)\b)?",
    re.I,
)
_SPELLED_NUMBER = re.compile(rf"\b({'|'.join(_SPELLED)})\b(?:[\s-](thousand|million|billion|trillion)\b)?", re.I)
_NAMES_WITH_NUMBERS = re.compile(r"\b(S&P 500|FTSE 100|FTSE 250|Nasdaq 100|Euro Stoxx 50|Nikkei 225|CAC 40|DAX 40|G7|G20)\b", re.I)
_ADVICE = re.compile(
    r"\b(you should|investors should|we recommend|buy(ing)? (the )?(shares|stock|dip)|sell(ing)? (the )?(shares|stock)|"
    r"(good|great) time to (buy|sell)|(strong|must) buy|guaranteed|will definitely|can't lose|price target)\b", re.I)
# Short forms a source may use, and the full names a draft may then use.
_LONG_FORMS = {
    "fed": "US Federal Reserve", "ecb": "European Central Bank", "boe": "Bank of England", "boj": "Bank of Japan",
    "dc": "Washington District of Columbia", "eu": "European Union", "un": "United Nations", "opec": "OPEC+",
    "doj": "Department of Justice", "sec": "Securities and Exchange Commission", "ftc": "Federal Trade Commission",
    "imf": "International Monetary Fund", "wto": "World Trade Organization Organisation", "pm": "Prime Minister",
}
_ARTICLE_DATE = re.compile(r'date="(\d{4})-\d\d-(\d\d)"')
_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
COPY_LIMIT = 14  # consecutive words shared with a source before it counts as copying


def numbers(text: str) -> set[float]:
    """Every figure in the text as a plain value: "$1.5bn" gives 1500000000.0."""
    text = _NAMES_WITH_NUMBERS.sub(" ", text)
    found = {
        round(float(n.replace(",", "")) * _SCALE.get((scale or "").lower(), 1), 6) for n, scale in _NUMBER.findall(text)
    }
    found |= {
        float(_SPELLED[n.lower()] * _SCALE.get((scale or "").lower(), 1)) for n, scale in _SPELLED_NUMBER.findall(text)
    }
    return found


def sentences(text: str) -> list[str]:
    """Splits on full stops, but not those in "U.S." or "3.5"."""
    parts = re.split(r"(?<=[a-z0-9%)\"'”’][.!?])\s+(?=[A-Z\"'“‘£$€])", text.strip())
    return [part for part in parts if part]


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower().replace("’", "'"))


def _contains(haystack: str, quote: str) -> bool:
    return " ".join(_words(quote)) in haystack


def _copied(text: str, source_words: str) -> str | None:
    words = _words(text)
    for i in range(len(words) - COPY_LIMIT + 1):
        run = " ".join(words[i : i + COPY_LIMIT])
        if run in source_words:
            return run
    return None


def unknown_names(text: str, sources: str) -> list[str]:
    """Capitalised words inside a sentence that no source mentions."""
    known = set(_words(sources))
    for country in config.countries().values():
        if country.pattern.search(sources):  # "US" in a source allows "American"
            known |= {w for name in [country.name, *country.words] for w in _words(name)}
    for short in known & _LONG_FORMS.keys():
        known |= set(_words(_LONG_FORMS[short]))
    found = []
    for match in re.finditer(r"(?<=[a-z0-9,;:’'%] )([A-Z][\w’'-]+)", text):
        word = _words(re.sub(r"[’']s$", "", match[1]))
        if any(w not in known and w.rstrip("s") not in known for w in word):
            found.append(match[1])
    return list(dict.fromkeys(found))


def wording(texts: dict[str, str], sources: str) -> list[str]:
    """Invented figures and anything that reads as advice, in named pieces of text."""
    found = []
    # An article's date is not a figure from its text: "30 December" doesn't support "30%".
    dates = _ARTICLE_DATE.findall(sources)
    known = numbers(_ARTICLE_DATE.sub("", sources))
    for name, text in texts.items():
        for value in sorted(numbers(_without_dates(text, dates)) - known):
            found.append(f"{name}: the figure {value:g} is not in the sources")
        if match := _ADVICE.search(text):
            found.append(f'{name}: "{match[0]}" reads as financial advice')
    return found


def _without_dates(text: str, dates: list[tuple[str, str]]) -> str:
    """Drops "30 December" and "2026" when an article has that date."""
    for year, day in dates:
        day = str(int(day))
        text = re.sub(rf"\b{day}(st|nd|rd|th)? (?={_MONTH})", "", text)
        text = re.sub(rf"({_MONTH}) {day}\b(?!%)", r"\1", text)
        text = re.sub(rf"\b{year}\b", "", text)
    return text


def problems(draft: dict, sources: str) -> list[str]:
    """Everything wrong with a draft, in words the AI can act on. Empty means it passed."""
    found = []
    prose = {k: draft[k] for k in ("headline", "what_happened", "why_markets_care", "effect", "effect_why")}
    prose |= {f"stock link for {s['ticker']}": s["link"] for s in draft["stocks"]}

    prose |= {f"stock risk for {s['ticker']}": s["risk"] for s in draft["stocks"]}
    found += wording(prose, sources)

    source_words = " ".join(_words(sources))
    if not draft["evidence"]:
        found.append("evidence: give at least one exact quote from the sources")
    for quote in draft["evidence"]:
        if len(_words(quote)) < 3 or not _contains(source_words, quote):
            found.append(f'evidence: "{quote}" is not an exact quote from the sources')
    if run := _copied(draft["what_happened"], source_words):
        found.append(f'what_happened: "{run}" is copied from a source, so put it in your own words')

    if not 1 <= len(sentences(draft["what_happened"])) <= 4:
        found.append("what_happened: write 2 to 3 sentences")
    # In a Title Case Headline every word looks like a name, so skip those.
    words = draft["headline"].split()
    title_case = sum(w[:1].isupper() for w in words) > len(words) / 2
    named = draft["what_happened"] if title_case else f'{draft["headline"]}. {draft["what_happened"]}'
    for name in unknown_names(named, sources):
        found.append(f'the name "{name}" is not in the sources')
    for stock in draft["stocks"]:
        if stock["ticker"] not in config.companies():
            found.append(f"stocks: {stock['ticker']} is not on the company list")
    return found
