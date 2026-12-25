"use client";

import dynamic from "next/dynamic";

// Which day is today depends on the visitor's clock, so this renders there.
const WardrobeInsights = dynamic(
  () => import("./wardrobe-insights").then((module) => module.WardrobeInsights),
  { ssr: false, loading: () => <p className="text-muted">Loading…</p> },
);

export default function InsightsPage() {
  return <WardrobeInsights />;
}
