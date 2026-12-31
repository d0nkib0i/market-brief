import type { Brief, Direction, Source, Stock, Story } from "@/lib/data";
import { longDate, minutes, monthDate, shortDate } from "@/lib/data";
import { Confidence, Movers, PastResult, Picks } from "./Markets";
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
          <nav className="glance" aria-label="Today's stories">
            <ol>
              {brief.stories.map((story) => (
                <li key={story.id}>
                  <a href={`#${story.id}`}>{story.headline}</a>
                </li>
              ))}
            </ol>
          </nav>
          {brief.picks && <Picks picks={brief.picks} date={brief.date} />}
          {brief.movers && <Movers movers={brief.movers} stories={brief.stories} />}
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
        {story.similar && story.similar.length > 0 && (
          <details className="similar">
            <summary>
              {story.similar.length} similar past {story.similar.length === 1 ? "event" : "events"}
            </summary>
            <ul>
              {story.similar.map((event) => (
                <li key={event.date + event.headline}>
                  <time dateTime={event.date}>{monthDate(event.date)}</time> {event.headline}
                </li>
              ))}
            </ul>
          </details>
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

function StockRow({ stock }: { stock: Stock }) {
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
      <span className="stock-link">
        {stock.link} {stock.past && <PastResult past={stock.past} />}
      </span>
    </li>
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
