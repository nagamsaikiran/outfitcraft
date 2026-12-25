import Link from "next/link";
import { useState } from "react";
import useSWR from "swr";
import { Choice } from "@/components/choice";
import { ItemPhoto } from "@/components/item-photo";
import { fetchJson } from "@/lib/api";
import { type Insights, INSIGHTS_URL, type ItemUse } from "@/lib/insights";
import { formatPrice, itemTitle } from "@/lib/items";
import { dayFromToday, formatDay } from "@/lib/outfits";

export function WardrobeInsights() {
  const [shown, setShown] = useState<(typeof LISTS)[number]>("Most worn");
  const { data: insights, error } = useSWR<Insights>(
    `${INSIGHTS_URL}${dayFromToday(0)}`,
    fetchJson,
  );

  if (error && !insights) return <p role="alert">{error.message}</p>;
  if (!insights) return <p className="text-muted">Loading…</p>;

  const { outfits_worn, items, items_worn, most_worn, unworn, costs } =
    insights;

  return (
    <>
      <Link href="/wardrobe" className="text-sm text-muted underline">
        Back to wardrobe
      </Link>
      <h1 className="mt-2 text-xl font-semibold tracking-tight sm:mt-4 sm:text-2xl">
        Insights
      </h1>
      <p className="mt-2 max-w-md text-muted">
        {outfits_worn === 0
          ? "Mark outfits as worn, and this page shows how you use your clothes."
          : `You have worn ${items_worn} of your ${items} items, in ${outfits_worn} ${
              outfits_worn === 1 ? "outfit" : "outfits"
            }.`}
      </p>

      <div className="mt-4 flex gap-2 sm:hidden">
        {LISTS.map((list) => (
          <Choice
            key={list}
            label={list}
            selected={shown === list}
            onSelect={() => setShown(list)}
          />
        ))}
      </div>
      <div className="mt-4 sm:mt-10 sm:grid sm:gap-x-14 sm:gap-y-12 md:grid-cols-2">
        <Ranking
          title="Most worn"
          hidden={shown !== "Most worn"}
          uses={most_worn}
          empty="Nothing worn yet."
        >
          {({ wears }) => times(wears)}
        </Ranking>
        <Ranking
          title="Cost per wear"
          hidden={shown !== "Cost per wear"}
          uses={costs}
          empty="Add a price to clothes you have worn to see this."
        >
          {({ cost_per_wear, wears, item }) => (
            <>
              <span className="text-ink">{formatPrice(cost_per_wear!)}</span>
              <br />
              {formatPrice(item.price!)}, {times(wears)}
            </>
          )}
        </Ranking>
        <Ranking
          title="Unused"
          hidden={shown !== "Unused"}
          help="Not worn for six months."
          uses={unworn}
          empty="Nothing has been left that long."
        >
          {({ last_worn }) =>
            last_worn
              ? `Last worn ${formatDay(last_worn, { month: "long", year: "numeric" })}`
              : "Never worn"
          }
        </Ranking>
      </div>
    </>
  );
}

const LISTS = ["Most worn", "Cost per wear", "Unused"] as const;
const SHORT = 5;

type RankingProps = {
  title: (typeof LISTS)[number];
  help?: string;
  /** On a phone, one list shows at a time. */
  hidden: boolean;
  uses: ItemUse[];
  empty: string;
  children: (use: ItemUse) => React.ReactNode;
};

function Ranking({ title, help, hidden, uses, empty, children }: RankingProps) {
  const [all, setAll] = useState(false);

  return (
    <section className={hidden ? "max-sm:hidden" : ""}>
      <h2 className="font-medium max-sm:sr-only">{title}</h2>
      {help && <p className="mt-1 text-sm text-muted">{help}</p>}
      {uses.length === 0 ? (
        <p className="mt-2 text-sm text-muted">{empty}</p>
      ) : (
        <ul className="mt-3 divide-y divide-line border-y border-line">
          {(all ? uses : uses.slice(0, SHORT)).map((use) => (
            <li key={use.item.id}>
              <Link
                href={`/wardrobe/item?id=${use.item.id}`}
                className="flex items-center gap-3 py-2 text-sm sm:py-3"
              >
                <span className="w-14 shrink-0">
                  <ItemPhoto item={use.item} />
                </span>
                <span className="grow font-medium">{itemTitle(use.item)}</span>
                <span className="text-right text-muted">{children(use)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {!all && uses.length > SHORT && (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="mt-3 text-sm underline"
        >
          Show all {uses.length}
        </button>
      )}
    </section>
  );
}

function times(wears: number): string {
  return wears === 1 ? "worn once" : `worn ${wears} times`;
}
