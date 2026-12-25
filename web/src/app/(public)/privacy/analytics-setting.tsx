"use client";

import { Choice } from "@/components/choice";
import { chooseAnalytics, useAnalyticsChoice } from "@/lib/analytics-choice";

export function AnalyticsSetting() {
  const choice = useAnalyticsChoice();

  return (
    <div className="mt-4 flex gap-2">
      <Choice
        label="Allow analytics"
        selected={choice === "allowed"}
        onSelect={() => chooseAnalytics("allowed")}
      />
      <Choice
        label="No analytics"
        selected={choice !== undefined && choice !== "allowed"}
        onSelect={() => chooseAnalytics("refused")}
      />
    </div>
  );
}
