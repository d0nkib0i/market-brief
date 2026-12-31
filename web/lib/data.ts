// What brief/publish.py and brief/track.py save, and how the site words it.

export type Direction = "up" | "down" | "unclear";
export type Level = "high" | "medium" | "low";

export interface Source {
  outlet: string;
  title: string;
  url: string;
}

export interface Stock {
  ticker: string;
  name: string;
  sector: string;
  direction: Direction;
  link: string;
  risk?: string;
  past?: Past;
}

/** What a share did around earlier news like this, compared with the US market. */
export interface Past {
  count: number;
  up: number; // times it beat the market
  middle: number; // the middle result, in percentage points
}

export type Group = "long_shot" | "medium" | "steady";

export interface Pick {
  ticker: string;
  name: string;
  does: string;
  link: string;
  risk?: string;
  past?: Past;
  confidence: Level;
  stories: number;
  story: { date: string; id: string; headline: string };
  profile: { gain: number; worst: number; years: number } | null;
}

export interface Move {
  ticker: string;
  name: string;
  change: number;
}

interface Moves {
  up: Move[];
  down: Move[];
}

export interface Story {
  id: string;
  mode: "ai" | "headlines";
  topic: string;
  topic_label: string;
  outlets: number;
  headline: string;
  what_happened?: string;
  why_markets_care?: string;
  effect: string;
  effect_why?: string;
  sectors: string[];
  regions: string[];
  stocks: Stock[];
  confidence: Level;
  sources: Source[];
  similar?: { date: string; headline: string }[]; // past events
}

export interface CalendarEntry {
  date: string;
  kind: "rates" | "opec" | "election";
  name: string;
  link: string;
}

export interface Brief {
  date: string;
  generated_at: string;
  note: string | null;
  stories: Story[];
  interesting: { headline: string; outlets: number; sources: Source[] } | null;
  watch_next: CalendarEntry[];
  picks?: Record<Group, Pick[]> | null; // briefs before January 2027 don't have these
  movers?: { date: string; big: Moves; smaller: Moves } | null;
}

interface Result {
  change: number;
  right: boolean;
}

export interface Prediction {
  date: string;
  story: string;
  headline: string;
  ticker: string;
  name: string;
  direction: "up" | "down";
  confidence: Level;
  pick?: Group | null;
  day: Result | null;
  week: Result | null;
  quarter?: Result | null; // steadier picks only
}

/** One line of the archive, newest first. */
export interface IndexEntry {
  date: string;
  headlines: string[];
}

export function longDate(date: string): string {
  return format(date, { weekday: "long", day: "numeric", month: "long" });
}

export function monthDate(date: string): string {
  return format(date, { day: "numeric", month: "short", year: "numeric" });
}

export function shortDate(date: string): string {
  return format(date, { weekday: "short", day: "numeric", month: "short" });
}

function format(date: string, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat("en-GB", { ...options, timeZone: "UTC" }).format(new Date(`${date}T00:00:00Z`));
}

/** "+3.1%" or "−2.0%" */
export function percent(value: number, digits = 1): string {
  return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(digits)}%`;
}

/** Reading time in minutes at 220 words a minute. */
export function minutes(brief: Brief): number {
  const text = brief.stories
    .flatMap((s) => [
      s.headline,
      s.what_happened ?? s.sources.map((x) => x.title).join(" "),
      s.why_markets_care ?? "",
      s.effect,
      s.effect_why ?? "",
      ...s.stocks.map((x) => `${x.name} ${x.link}`),
    ])
    .join(" ");
  return Math.max(1, Math.round(text.split(/\s+/).length / 220));
}
