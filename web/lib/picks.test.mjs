import assert from "node:assert/strict";
import { test } from "node:test";
import { topPicks } from "./picks.ts";

const stock = (ticker, sector, direction = "up", name = ticker) => ({ ticker, name, sector, direction, link: "" });
const story = (score, stocks, more = {}) => ({
  id: `s${score}`, mode: "ai", score, confidence: "low", headline: "Something happened", what_happened: "", stocks, ...more,
});
const names = (stories) => topPicks(stories).map((p) => p.stock.ticker);

test("one company per sector, three at most, strongest first", () => {
  assert.deepEqual(names([
    story(90, [stock("XOM", "Oil"), stock("SHEL", "Oil")]),
    story(80, [stock("LMT", "Defence")]),
    story(70, [stock("JPM", "Banks")]),
    story(60, [stock("WMT", "Retail")]),
  ]), ["XOM", "LMT", "JPM"]);
});

test("a company the story is about beats one in an affected sector", () => {
  const about = story(80, [stock("GOOGL", "Technology", "down", "Alphabet (Google)")], { headline: "Google's AI code stolen" });
  assert.deepEqual(names([story(90, [stock("XOM", "Oil")]), about]), ["GOOGL", "XOM"]);
});

test("two stories that agree count for more, and two that disagree count for nothing", () => {
  const agree = [story(90, [stock("XOM", "Oil")]), story(70, [stock("LMT", "Defence")]), story(60, [stock("LMT", "Defence")])];
  assert.deepEqual(names(agree), ["LMT", "XOM"]);
  assert.equal(topPicks(agree)[0].stories, 2);
  assert.equal(topPicks(agree)[0].story.score, 70);
  assert.deepEqual(names([story(90, [stock("XOM", "Oil")]), story(70, [stock("XOM", "Oil", "down")])]), []);
});

test("stories without a clear direction give no picks", () => {
  assert.deepEqual(names([story(90, [stock("XOM", "Oil", "unclear")]), story(80, [stock("LMT", "Defence")], { mode: "headlines" })]), []);
});
