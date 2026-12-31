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
}

export interface Story {
  id: string;
  mode: "ai" | "headlines";
  topic: string;
  topic_label: string;
  score: number; // how much the news matters, 0 to 100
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
  day: Result | null;
  week: Result | null;
}

/** One line of the archive, newest first. */
export interface IndexEntry {
  date: string;
  headlines: string[];
}

export function longDate(date: string): string {
  return format(date, { weekday: "long", day: "numeric", month: "long" });
}

export function shortDate(date: string): string {
  return format(date, { weekday: "short", day: "numeric", month: "short" });
}

function format(date: string, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat("en-GB", { ...options, timeZone: "UTC" }).format(new Date(`${date}T00:00:00Z`));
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
