"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { ItemDetails } from "./item-details";

export default function ItemPage() {
  return (
    <Suspense fallback={<p className="text-muted">Loading…</p>}>
      <ItemFromAddress />
    </Suspense>
  );
}

// The website is made of plain files, so the id is a part of the address that
// only the browser reads.
function ItemFromAddress() {
  return <ItemDetails id={useSearchParams().get("id") ?? "missing"} />;
}
