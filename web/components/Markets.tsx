import Link from "next/link";
import type { Brief, Group, Level, Move, Past, Pick, Story } from "@/lib/data";
import { longDate, percent } from "@/lib/data";

export const GROUPS: { key: Group; title: string; about: string }[] = [
  { key: "long_shot", title: "Long shots", about: "Small or jumpy companies. These can double, and they can halve." },
  { key: "medium", title: "Medium shots", about: "Established companies whose shares still swing a fair bit." },
  {
    key: "steady",
    title: "Steadier, long term",
    about: "Big companies whose shares swing less and have risen over the past two years. That doesn't mean they will again.",
  },
];

export function Picks({ picks, date }: { picks: Record<Group, Pick[]>; date: string }) {
  return (
    <section className="picks" aria-labelledby="top-picks">
      <h2 id="top-picks">Top picks</h2>
      <p className="quiet">Companies this news could lift, by how risky they are. Ideas to look into, not advice to buy.</p>
      {GROUPS.map(({ key, title, about }) => (
        <section key={key} className="effect" aria-label={title}>
          <h3>{title}</h3>
          <p className="quiet">{about}</p>
          {picks[key].length === 0 ? (
            <p>None today.</p>
          ) : (
            <ul className="stocks">
              {picks[key].map((pick) => (
                <PickRow key={pick.ticker} pick={pick} date={date} />
              ))}
            </ul>
          )}
        </section>
      ))}
    </section>
  );
}

function PickRow({ pick, date }: { pick: Pick; date: string }) {
  const { story, profile } = pick;
  return (
    <li className="pick">
      <span className="stock-name">
        {pick.name} <span className="ticker">{pick.ticker}</span>
      </span>
      <Confidence level={pick.confidence} />
      <div>
        {pick.does && <p>{pick.name} {pick.does}.</p>}
        <p>
          <strong>Why it&apos;s here.</strong> {pick.link} {pick.past && <PastResult past={pick.past} />}
        </p>
        {pick.risk && (
          <p>
            <strong>What could go wrong.</strong> {pick.risk}
          </p>
        )}
        {profile && (
          <p>
            <strong>Past {profile.years >= 1.8 ? "two years" : `${profile.years} years`}.</strong> {percent(profile.gain, 0)}{" "}
            overall. The worst fall along the way was {Math.abs(profile.worst)}%.
          </p>
        )}
        <p>
          {story.date === date ? (
            <a href={`#${story.id}`}>{story.headline}</a>
          ) : (
            <Link href={`/brief/?date=${story.date}#${story.id}`}>{story.headline}</Link>
          )}
          {pick.stories > 1 && ` and ${pick.stories - 1} more`}
        </p>
      </div>
    </li>
  );
}

export function Confidence({ level }: { level: Level }) {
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

export function PastResult({ past }: { past: Past }) {
  return (
    <>
      Around {past.count} similar past events, it beat the US market {past.up} {past.up === 1 ? "time" : "times"} (middle
      result {percent(past.middle)}).
    </>
  );
}

export function Movers({ movers, stories }: { movers: NonNullable<Brief["movers"]>; stories: Story[] }) {
  const sizes = [
    { title: "Big companies", range: "worth over $50 billion", moves: movers.big },
    { title: "Smaller companies", range: "worth $1 billion to $50 billion", moves: movers.smaller },
  ];
  return (
    <section className="effect movers" aria-labelledby="top-movers">
      <h2 id="top-movers">Top movers</h2>
      <p className="quiet">The biggest share price moves in the US on {longDate(movers.date)}.</p>
      {sizes.map(({ title, range, moves }) => (
        <div key={title}>
          <h3>
            {title} <span className="quiet">{range}</span>
          </h3>
          <ul>
            {[...moves.up, ...moves.down.toReversed()].map((move) => (
              <MoveRow key={move.ticker} move={move} story={storyAbout(move, stories)} />
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}

function MoveRow({ move, story }: { move: Move; story?: Story }) {
  return (
    <li>
      <span className="stock-name">
        {move.name} <span className="ticker">{move.ticker}</span>
      </span>
      <span className={`direction ${move.change > 0 ? "up" : "down"}`}>{percent(move.change)}</span>
      {story && (
        <a className="stock-link" href={`#${story.id}`}>
          {story.headline}
        </a>
      )}
    </li>
  );
}

/** Tickers alone won't do: IAG is British Airways' owner in London and a gold miner in New York. */
function storyAbout(move: Move, stories: Story[]): Story | undefined {
  return stories.find((story) => story.stocks.some((s) => s.ticker === move.ticker && s.name === move.name));
}
