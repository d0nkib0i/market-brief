import { LockButton } from "@/components/Vault";

export default function About() {
  return (
    <>
      <header className="masthead">
        <h1>About this brief</h1>
      </header>
      <div className="prose">
        <h2>How stories are chosen</h2>
        <p>
          A script reads the last 24 hours of news, removes repeats and groups articles about the same event. Each event
          is scored on how many outlets wrote their own report, how large the economies or companies involved are, and
          how directly it touches oil, critical minerals, interest rates, trade, conflict, sanctions, regulation, the economy or company
          news. Copies of one wire story count once.
        </p>
        <h2>How stories are written</h2>
        <p>
          A small open AI model writes each story using only the collected articles. Before publishing, every figure and
          name must appear in a source, and a second check looks for claims the sources don&apos;t support. A story that fails twice runs
          with the outlets&apos; own headlines instead. Mistakes can still get through, so follow the source links for
          anything that matters to you.
        </p>
        <h2>How top picks are chosen</h2>
        <p>
          Picks are companies the day&apos;s news could lift, at most two in each group. A company ranks higher when its
          story matters more, when the story is about the company itself, when several stories agree, and when its shares
          did well around similar past events. The AI suggests the companies, then judges each one a second time without
          seeing its first answer. If the two disagree, the company isn&apos;t picked. The groups come from size and price
          history:
        </p>
        <ul>
          <li>
            <strong>Long shots</strong> are worth under $10 billion, or their price swings a lot.
          </li>
          <li>
            <strong>Steadier, long term</strong> are worth over $50 billion, swing about as much as a typical big company or
            less, and are up over two years. They can come from any brief in the past month.
          </li>
          <li>
            <strong>Medium shots</strong> are everything in between.
          </li>
        </ul>
        <p>
          Nobody can know which shares will rise. The track record page keeps score of each group, so check it before you
          trust one.
        </p>
        <h2>How past events are used</h2>
        <p>
          Each story is compared with the main market news of about the last two years. The AI picks the events that were
          alike, and you can open the list under each story. The result is how the share did against the 500 biggest US
          companies, from the last close before that news to the first close after the day it broke. Some of that move may
          already have happened by the time you read a story. Fewer than four events are never used, and even ten is a
          small number.
        </p>
        <h2>Which companies can be top movers</h2>
        <p>
          About 2,300 companies whose shares trade in the US and were worth at least $1 billion in December 2026. Shares
          under $3 and those that barely traded that day are left out.
        </p>
        <h2>Who can read it</h2>
        <p>
          Only people with the password. Every brief is locked before it goes online and opened on your own device. Your
          password is never sent anywhere. Someone who copies the files can try to guess it, so keep it long.
        </p>
        <p className="lock-button">
          <LockButton />
        </p>
        <h2>What it isn&apos;t</h2>
        <p>
          This is not financial advice. The market effects are possibilities, and the linked companies are examples of
          who is exposed to the news. The track record page shows how often the expected direction was right.
        </p>
        <h2>Credits</h2>
        <p>
          World news data comes from <a href="https://www.gdeltproject.org/">the GDELT Project</a>. Company news comes
          from <a href="https://www.marketaux.com/">Marketaux</a> and share prices from{" "}
          <a href="https://massive.com/">Massive</a> and <a href="https://www.alphavantage.co/">Alpha Vantage</a>, when
          those are switched on.
        </p>
      </div>
    </>
  );
}
