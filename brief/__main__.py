"""Command line. `python -m brief` makes today's brief; see --help for the rest."""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timedelta, timezone

from . import history, movers, past, picks, prices, publish, rank, track, vault
from .articles import sources_for
from .collect import collect
from .group import group
from .model import NAME, Unavailable
from .summarise import Writer

log = logging.getLogger("brief")


def events(hours: int) -> None:
    """Stages 1 and 2 only: print the ranked events and save nothing."""
    ranked = rank.rank(group(collect(hours)))
    for event in ranked[:40]:
        print(f"{event.score:5.1f}  {event.topic:<10} {len(event.outlets):>3} outlets  {event.title}")


def run(hours: int, use_ai: bool) -> None:
    vault.check()  # before an hour of work, not after
    grouped = group(collect(hours))
    stories = rank.pick(rank.rank(grouped))
    if len(stories) < rank.MIN_STORIES:
        raise RuntimeError(f"only {len(stories)} stories found, so no brief was published")
    curious = rank.interesting(grouped, stories)[:15]

    writer = None
    note = None if use_ai else "AI summaries were turned off for this run."
    extra = curious[0] if curious else None
    if use_ai:
        try:
            writer = Writer()
            extra = writer.choose(curious) or extra
        except Unavailable as error:
            writer, note = None, _off(error)

    today = publish.today()
    finished = []
    for number, event in enumerate(stories, 1):
        sources, draft = sources_for(event), None
        if writer:
            try:
                draft = writer.write(event, sources)
            except Unavailable as error:
                writer, note = None, _off(error)
        finished.append(publish.story(event, sources, draft, number, today))
        # The run log of a public repository is public, so it must not name stories.
        log.info("Story %d of %d: %s", number, len(stories), finished[-1]["mode"])
        log.debug("  %s", finished[-1]["headline"])

    brief = {
        "date": today,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": NAME if any(s["mode"] == "ai" for s in finished) else None,
        "note": note,
        "stories": finished,
        "interesting": extra and {
            "headline": extra.title,
            "outlets": len(extra.outlets),
            "sources": [{"outlet": s.article.outlet, "title": s.article.title, "url": s.article.url} for s in sources_for(extra)[:3]],
        },
        "watch_next": publish.watch_next(today),
        "picks": None,
        "movers": None,
    }
    shares = prices.Prices.from_settings()
    try:
        _extras(brief, writer, shares)
    except Exception as error:  # these are additions, so a fault here must not lose the brief
        log.debug("Extras failed", exc_info=True)
        print(f"::warning::Brief published without some of its picks or movers: {type(error).__name__}", file=sys.stderr)
    track.update(today, shares)
    publish.save(brief)
    log.info("Saved the brief for %s and %d predictions", today, track.record(brief))


def _extras(brief: dict, writer: Writer | None, shares: prices.Prices | None) -> None:
    """Past events, top movers and top picks."""
    today = brief["date"]
    events, model = past.load(today), writer and writer.model
    for story in brief["stories"]:
        if story["mode"] != "ai":
            continue
        try:
            story["similar"] = past.similar(story, events, model)
        except Unavailable:
            model = None
            story["similar"] = past.similar(story, events)
        if shares:
            past.add_moves(story, shares)
    if shares:
        brief["movers"] = movers.movers(shares)
    month = (date.fromisoformat(today) - timedelta(days=picks.MONTH)).isoformat()
    brief["picks"] = picks.choose(brief, publish.saved(month, today), shares)
    log.info("Picks: %s", {group: len(chosen) for group, chosen in brief["picks"].items()})


def _off(error: Exception) -> str:
    # "::warning::" makes this show on the GitHub Actions run page.
    print(f"::warning::Brief published without AI summaries: {error}", file=sys.stderr)
    return "AI summaries weren't available today, so stories show the outlets' own headlines."


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m brief", description=__doc__)
    parser.add_argument("command", nargs="?", default="run", choices=["run", "events", "track", "history"],
                        help="run: make today's brief. events: print the ranked list only. track: fill in due results. "
                             "history: rebuild the list of past events (about half an hour).")
    parser.add_argument("--hours", type=int, default=24, help="how far back to look (default 24)")
    parser.add_argument("--no-ai", action="store_true", help="publish headlines only")
    parser.add_argument("-v", "--verbose", action="store_true", help="also log headlines; don't use this where the log is public")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.verbose:
        log.setLevel(logging.DEBUG)  # only this package: other libraries would log keys
    try:
        if args.command == "events":
            events(args.hours)
        elif args.command == "track":
            track.update(publish.today(), prices.Prices.from_settings())
        elif args.command == "history":
            yesterday = date.fromisoformat(publish.today()) - timedelta(days=1)
            history.build(yesterday - prices.YEARS_BACK, yesterday)
        else:
            run(args.hours, use_ai=not args.no_ai)
    except vault.Locked as error:
        sys.exit(f"::error::{error}")


if __name__ == "__main__":
    main()
