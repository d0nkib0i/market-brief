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
          how directly it touches oil, interest rates, trade, conflict, sanctions, regulation, the economy or company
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
          Up to three companies a day, each from a different sector. A company ranks higher when its story matters more,
          when the story is about the company itself, and when several stories point the same way. They are the
          strongest links to the news, not the best shares to own.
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
          <a href="https://www.alphavantage.co/">Alpha Vantage</a>, when those are switched on.
        </p>
      </div>
    </>
  );
}
