"""Links stories to companies from config/companies.json without using AI. Used
when a story is published as headlines only."""
from __future__ import annotations

from . import config
from .models import Event


def exposed(event: Event, count: int = 3) -> list[dict]:
    """Companies named in the news, then companies in the affected sectors that
    do business in the countries involved."""
    known = config.companies()
    chosen = [_row(known[t], "Named in the reports.") for t in event.companies]
    topic = config.topics()[event.topic]
    places = event.countries[:2]  # the main ones
    options = []
    for company in known.values():
        shared = [c for c in places if c in company.countries]
        if company.sector in topic.sectors and shared and company.ticker not in event.companies:
            options.append((topic.sectors.index(company.sector), -len(shared), -company.size, company, shared))
    options.sort(key=lambda o: o[:3])
    sectors_used = set()
    for *_, company, shared in options:
        if company.sector not in sectors_used:  # one per sector, for variety
            sectors_used.add(company.sector)
            where = " and ".join(config.countries()[c].name for c in shared)
            chosen.append(_row(company, f"{company.sector}. Does business in: {where}."))
    return chosen[:count]


def _row(company: config.Company, link: str) -> dict:
    return {"ticker": company.ticker, "name": company.name, "sector": company.sector, "direction": "unclear", "link": link}
