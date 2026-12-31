"use client";

import { Waiting, usePrivate } from "@/components/Vault";
import { GROUPS } from "@/components/Markets";
import type { Prediction } from "@/lib/data";
import { percent, shortDate } from "@/lib/data";

type Period = "day" | "week" | "quarter";
const ENOUGH = 30; // results needed before a percentage means much

export default function TrackRecord() {
  const saved = usePrivate<Prediction[]>("predictions");
  if (!saved) return <Waiting failed={saved === null} />;
  const all = saved.toReversed();
  return (
    <>
      <header className="masthead">
        <h1>Track record</h1>
        <p className="lede">
          Every time the brief says a share price may rise or fall, it is logged here and checked against what happened.
          Misses stay on the list.
        </p>
      </header>
      {all.length === 0 ? (
        <p>Nothing to check yet. Results appear the day after the first brief that includes a direction.</p>
      ) : (
        <>
          <dl className="totals">
            <Total label="Right after one day" rows={all} period="day" />
            <Total label="Right after one week" rows={all} period="week" />
          </dl>
          <p className="quiet">
            Guessing would be right about half the time. Shares also move for reasons that have nothing to do with the
            story.
          </p>
          <h2>Top picks</h2>
          <dl className="totals">
            {GROUPS.map(({ key, title }) => (
              <Total
                key={key}
                label={`${title}, ${key === "steady" ? "after three months" : "after one week"}`}
                rows={all.filter((row) => row.pick === key)}
                period={key === "steady" ? "quarter" : "week"}
              />
            ))}
          </dl>
          <p className="quiet">
            Over three months, big companies&apos; shares rise more often than they fall anyway, so the steadier picks need
            to do much better than half to mean anything.
          </p>
          <h2>Everything so far</h2>
          <table>
            <thead>
              <tr>
                <th className="date">Date</th>
                <th>Company and story</th>
                <th>Expected</th>
                <th>One day</th>
                <th>One week</th>
              </tr>
            </thead>
            <tbody>
              {all.slice(0, 200).map((row) => (
                <tr key={row.story + row.ticker}>
                  <td className="date">{shortDate(row.date)}</td>
                  <td>
                    <strong>{row.name}</strong>
                    <br />
                    <span className="quiet">
                      <span className="phone-date">{shortDate(row.date)}. </span>
                      {row.headline}
                    </span>
                  </td>
                  <td>{row.direction === "up" ? "Rise" : "Fall"}</td>
                  <Outcome row={row} period="day" />
                  <Outcome row={row} period="week" />
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </>
  );
}

function Total({ label, rows, period }: { label: string; rows: Prediction[]; period: Period }) {
  const done = rows.filter((r) => r[period]);
  const right = done.filter((r) => r[period]!.right).length;
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        {right} of {done.length}
        {done.length >= ENOUGH && <span className="quiet"> ({Math.round((100 * right) / done.length)}%)</span>}
      </dd>
    </div>
  );
}

function Outcome({ row, period }: { row: Prediction; period: Period }) {
  const result = row[period];
  if (!result) return <td className="quiet">Not yet</td>;
  return (
    <td>
      {percent(result.change)}
      <br />
      <span className={result.right ? "right" : "wrong"}>{result.right ? "Right" : "Wrong"}</span>
    </td>
  );
}
