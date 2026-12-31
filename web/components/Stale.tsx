"use client";

import { useEffect, useState } from "react";

/** Says so when the newest brief isn't today's, for example because a run failed. */
export function Stale({ date }: { date: string }) {
  const [days, setDays] = useState(0);
  useEffect(() => {
    const now = new Date();
    const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    setDays(Math.round((today - Date.parse(`${date}T00:00:00Z`)) / 86_400_000));
  }, [date]);
  if (days < 1) return null;
  return (
    <p className="note">
      This is {days === 1 ? "yesterday's brief" : `from ${days} days ago`}. Today's isn't ready yet.
    </p>
  );
}
