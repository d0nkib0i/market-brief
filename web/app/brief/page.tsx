"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";
import { BriefView } from "@/components/Brief";
import { Waiting, usePrivate } from "@/components/Vault";
import type { Brief } from "@/lib/data";

/** An older brief: /brief/?date=2026-12-30 */
function Dated() {
  const date = useSearchParams().get("date") ?? "";
  const valid = /^\d{4}-\d{2}-\d{2}$/.test(date);
  const brief = usePrivate<Brief>(valid ? `briefs/${date}` : null);
  useEffect(() => {
    // The story a link points to isn't on the page until the brief is unlocked.
    if (brief && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, [brief]);
  return brief ? <BriefView brief={brief} /> : <Waiting failed={!valid || brief === null} />;
}

export default function Page() {
  return (
    <Suspense fallback={<Waiting failed={false} />}>
      <Dated />
    </Suspense>
  );
}
