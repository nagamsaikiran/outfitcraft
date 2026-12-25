"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { TripPlanner } from "./trip-planner";

export default function TripPage() {
  return (
    <Suspense fallback={<p className="text-muted">Loading…</p>}>
      <TripFromAddress />
    </Suspense>
  );
}

// The website is made of plain files, so the id is a part of the address that
// only the browser reads.
function TripFromAddress() {
  return <TripPlanner id={useSearchParams().get("id") ?? "missing"} />;
}
