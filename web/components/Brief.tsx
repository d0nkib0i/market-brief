import type { ReactNode } from "react";
import type { Brief, Direction, Level, Source, Stock, Story } from "@/lib/data";
import { longDate, minutes, shortDate } from "@/lib/data";
import { topPicks } from "@/lib/picks";
import { Stale } from "./Stale";

export function BriefView({ brief, latest = false }: { brief: Brief; latest?: boolean }) {
  return (
    <>
      <header className="masthead">
        <h1>{longDate(brief.date)}</h1>
        <p className="lede">
          {brief.stories.length} stories, about {minutes(brief)} minutes
        </p>
        {latest && <Stale date={brief.date} />}
        {brief.note && <p className="note">{brief.note}</p>}
      </header>

      <div className="columns">
        <div>
          <TopPicks stories={brief.stories} />
          <nav className="glance" aria-label="Today's stories">
            <ol>
              {brief.stories.map((story) => (
                <li key={story.id}>
                  <a href={`#${story.id}`}>{story.headline}</a>
                </li>
              ))}
            </ol>
          </nav>
          {brief.stories.map((story, i) => (
            <StoryView key={story.id} story={story} number={i + 1} />
          ))}
        </div>

        <aside>
          {brief.interesting && (
            <section className="aside-block">
              <h2>Also interesting</h2>
              <p className="aside-headline">{brief.interesting.headline}</p>
              <p className="quiet">Markets will probably ignore this one.</p>
              <Sources sources={brief.interesting.sources} />
            </section>
          )}
          {brief.watch_next.length > 0 && (
            <section className="aside-block">
              <h2>What to watch next</h2>
              <ul className="watch">
                {brief.watch_next.map((event) => (
                  <li key={event.date + event.name}>
                    <time dateTime={event.date}>{shortDate(event.date)}</time>
                    <a href={event.link}>{event.name}</a>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </aside>
      </div>
    </>
  );
}

function TopPicks({ stories }: { stories: Story[] }) {
  const picks = topPicks(stories);
  return (
    <section className="effect picks" aria-labelledby="top-picks">
      <h2 id="top-picks">Top picks</h2>
      {picks.length === 0 ? (
        <p>No company stood out. None of these stories points clearly up or down for one.</p>
      ) : (
        <>
          <p className="quiet">The companies most tied to this day&apos;s news. Not a suggestion to buy or sell.</p>
          <ul className="stocks">
            {picks.map(({ stock, story, stories: count }) => (
              <StockRow key={stock.ticker} stock={stock}>
                <span className="pick-story">
                  <a href={`#${story.id}`}>{story.headline}</a>
                  {count > 1 && ` and ${count - 1} more`}
                </span>
                <Confidence level={story.confidence} />
              </StockRow>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function StoryView({ story, number }: { story: Story; number: number }) {
  return (
    <article id={story.id} className="story">
      <p className="kicker">
        <span className="number">{number}</span>
        {story.topic_label}
        <span className="quiet"> · {story.outlets} outlets</span>
      </p>
      <h2>{story.headline}</h2>

      {story.mode === "ai" ? (
        <>
          <p>{story.what_happened}</p>
          <p>
            <strong>Why markets care.</strong> {story.why_markets_care}
          </p>
        </>
      ) : (
        <ul className="headlines">
          {story.sources.map((source) => (
            <li key={source.url}>
              <a href={source.url}>{source.title}</a> <span className="quiet">{source.outlet}</span>
            </li>
          ))}
        </ul>
      )}

      <section className="effect" aria-label="Market effect">
        <div className="effect-top">
          <h3>{story.mode === "ai" ? "Possible market effect" : "How news like this can affect markets"}</h3>
          {story.mode === "ai" && <Confidence level={story.confidence} />}
        </div>
        <p>
          {story.effect} {story.effect_why}
        </p>
        {story.stocks.length > 0 && (
          <ul className="stocks">
            {story.stocks.map((stock) => (
              <StockRow key={stock.ticker} stock={stock} />
            ))}
          </ul>
        )}
        <p className="tags">{[...story.sectors, ...story.regions].join(" · ")}</p>
      </section>

      {story.mode === "ai" && <Sources sources={story.sources} />}
    </article>
  );
}

const ARROWS: Record<Direction, [string, string]> = {
  up: ["▲", "may rise"],
  down: ["▼", "may fall"],
  unclear: ["", "exposed"],
};

function StockRow({ stock, children }: { stock: Stock; children?: ReactNode }) {
  const [arrow, words] = ARROWS[stock.direction];
  return (
    <li>
      <span className="stock-name">
        {stock.name} <span className="ticker">{stock.ticker}</span>
      </span>
      <span className={`direction ${stock.direction}`}>
        {arrow && <span aria-hidden="true">{arrow} </span>}
        {words}
      </span>
      <span className="stock-link">{stock.link}</span>
      {children}
    </li>
  );
}

function Confidence({ level }: { level: Level }) {
  const filled = { low: 1, medium: 2, high: 3 }[level];
  return (
    <span className="confidence">
      <span className="bars" aria-hidden="true">
        {[1, 2, 3].map((n) => (
          <i key={n} className={n <= filled ? "on" : ""} />
        ))}
      </span>
      {level[0].toUpperCase() + level.slice(1)} confidence
    </span>
  );
}

function Sources({ sources }: { sources: Source[] }) {
  return (
    <p className="sources">
      Sources:{" "}
      {sources.map((source, i) => (
        <span key={source.url}>
          {i > 0 && ", "}
          <a href={source.url} title={source.title}>
            {source.outlet}
          </a>
        </span>
      ))}
    </p>
  );
}
