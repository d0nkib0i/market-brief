"use client";

import { BriefView } from "@/components/Brief";
import { Waiting, usePrivate } from "@/components/Vault";
import type { Brief, IndexEntry } from "@/lib/data";

export default function Home() {
  const index = usePrivate<IndexEntry[]>("index");
  const brief = usePrivate<Brief>(index?.[0] ? `briefs/${index[0].date}` : null);
  return brief ? <BriefView brief={brief} latest /> : <Waiting failed={index === null || brief === null} />;
}
