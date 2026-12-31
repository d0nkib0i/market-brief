import type { Level, Stock, Story } from "./data";

export interface Pick {
  stock: Stock;
  story: Story; // the strongest story behind it
  stories: number; // how many stories point the same way
}

const MOST = 3;
const WEIGHT: Record<Level, number> = { high: 1, medium: 0.8, low: 0.5 };
const NAMED = 1.5; // the story is about the company itself, not only its sector

/**
 * The companies most tied to a day's news, at most one per sector so that one
 * story about oil doesn't fill the list with oil companies. A company needs a
 * clear direction, and drops out if two stories point opposite ways.
 */
export function topPicks(stories: Story[]): Pick[] {
  const found = new Map<string, Pick & { score: number; best: number; mixed: boolean }>();
  for (const story of stories) {
    if (story.mode !== "ai") continue;
    for (const stock of story.stocks) {
      if (stock.direction === "unclear") continue;
      const score = story.score * WEIGHT[story.confidence] * (isNamed(stock, story) ? NAMED : 1);
      const known = found.get(stock.ticker);
      if (!known) {
        found.set(stock.ticker, { stock, story, stories: 1, score, best: score, mixed: false });
        continue;
      }
      known.mixed ||= known.stock.direction !== stock.direction;
      known.stories += 1;
      known.score += score;
      if (score > known.best) Object.assign(known, { stock, story, best: score });
    }
  }
  const sectors = new Set<string>();
  return [...found.values()]
    .filter((pick) => !pick.mixed)
    .sort((a, b) => b.score - a.score)
    .filter(({ stock }) => !sectors.has(stock.sector) && sectors.add(stock.sector))
    .slice(0, MOST)
    .map(({ stock, story, stories: count }) => ({ stock, story, stories: count }));
}

/** "Alphabet (Google)" counts as named if the story says Alphabet or Google. */
function isNamed(stock: Stock, story: Story): boolean {
  const words = new Set(`${story.headline} ${story.what_happened ?? ""}`.split(/[^\p{L}\p{N}&]+/u));
  return stock.name.split(/[()]/).some((name) => {
    const parts = name.trim().split(/\s+/).filter(Boolean);
    return parts.length > 0 && parts.every((part) => words.has(part));
  });
}
