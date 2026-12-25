"use client";

import dynamic from "next/dynamic";

// Which day is today depends on the visitor's clock, so this renders there.
const OutfitPlanner = dynamic(
  () => import("./outfit-planner").then((module) => module.OutfitPlanner),
  { ssr: false, loading: () => <p className="text-muted">Loading…</p> },
);

export default function OutfitsPage() {
  return <OutfitPlanner />;
}
