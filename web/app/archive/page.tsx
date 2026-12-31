"use client";

import Link from "next/link";
import { Waiting, usePrivate } from "@/components/Vault";
import type { IndexEntry } from "@/lib/data";
import { longDate } from "@/lib/data";

export default function Archive() {
  const index = usePrivate<IndexEntry[]>("index");
  if (!index) return <Waiting failed={index === null} />;
  return (
    <>
      <header className="masthead">
        <h1>Archive</h1>
      </header>
      <ul className="archive">
        {index.map(({ date, headlines }) => (
          <li key={date}>
            <Link href={`/brief/?date=${date}`}>{longDate(date)}</Link>
            <p>{headlines.join(" · ")}</p>
          </li>
        ))}
      </ul>
    </>
  );
}
