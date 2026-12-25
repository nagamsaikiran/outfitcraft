"use client";

import { useRouter, useSearchParams } from "next/navigation";
import useSWR from "swr";
import { Choice } from "@/components/choice";
import { fetchJson } from "@/lib/api";
import { dayFromToday, type Outfit, WEEKS_URL } from "@/lib/outfits";
import { DayOutfit } from "./day-outfit";
import { Favorites } from "./favorites";
import { WeekOverview } from "./week-overview";

export function OutfitPlanner() {
  const router = useRouter();
  const show = useSearchParams().get("show") ?? "today";
  const today = dayFromToday(0);
  const tomorrow = dayFromToday(1);
  const { data: week, error } = useSWR<Outfit[]>(
    `${WEEKS_URL}${today}`,
    fetchJson,
  );

  const day = { today, tomorrow }[show] ?? show;
  const outfit = week?.find((outfit) => outfit.day === day);

  let content;
  if (show === "favorites") {
    content = <Favorites today={today} tomorrow={tomorrow} />;
  } else if (week) {
    content = outfit ? (
      <DayOutfit key={day} outfit={outfit} today={today} />
    ) : (
      <WeekOverview week={week} />
    );
  } else if (error) {
    content = (
      <p role="alert" className="mt-8">
        Your outfits could not be loaded. {error.message}
      </p>
    );
  } else {
    content = <p className="mt-8 text-muted">Choosing outfits…</p>;
  }

  return (
    <>
      <div className="flex gap-1.5 sm:gap-2">
        <Choice
          label="Today"
          selected={day === today}
          onSelect={() => router.push("/outfits")}
        />
        <Choice
          label="Tomorrow"
          selected={day === tomorrow}
          onSelect={() => router.push("/outfits?show=tomorrow")}
        />
        <Choice
          label="Week"
          selected={show !== "favorites" && day !== today && day !== tomorrow}
          onSelect={() => router.push("/outfits?show=week")}
        />
        <Choice
          label="Favorites"
          selected={show === "favorites"}
          onSelect={() => router.push("/outfits?show=favorites")}
        />
      </div>
      {content}
    </>
  );
}
