import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { ItemPhoto } from "@/components/item-photo";
import { OutfitBoard } from "@/components/outfit-board";
import { DEMO_ITEMS, demoOutfits } from "@/lib/demo";
import { itemTitle } from "@/lib/items";
import { SITE_NAME } from "@/lib/site";

export const metadata: Metadata = {
  title: { absolute: `${SITE_NAME}: plan what to wear from your own clothes` },
  description:
    "Photograph your clothes and get full outfits for today, the week or a trip, matched to the weather, the occasion and what is clean.",
  alternates: { canonical: "/" },
};

const CLEANED_UP = ["flannel-shirt", "white-shirt", "trousers"];

const FEATURES = [
  {
    title: "Dressed for the day",
    text: "Head to toe, from the forecast and your office days, with how to wear it.",
  },
  {
    title: "A week without repeats",
    text: "Seven outfits planned together, with what to wash and before which day.",
  },
  {
    title: "Packed for the trip",
    text: "Say where, when and what for. You get outfits and a packing list.",
  },
  {
    title: "Ready in the morning",
    text: "The outfit of the day arrives as a notification or email when you want it.",
  },
];

export default function WelcomePage() {
  const [outfit] = demoOutfits("casual", "cold");

  return (
    <>
      <div className="grid items-center gap-8 pt-7 sm:gap-10 sm:pt-16 md:grid-cols-2 md:gap-14">
        <div>
          <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
            Know what to wear tomorrow.
          </h1>
          <p className="mt-5 max-w-md text-lg text-muted">
            Photograph your clothes once. Get full outfits from them, matched to
            the weather, the occasion and what is clean.
          </p>
          <Link
            href="/demo"
            className="mt-8 inline-block rounded-md bg-ink px-5 py-3 font-medium text-page"
          >
            Try the demo
          </Link>
          <p className="mt-4 text-sm text-muted">Accounts are by invitation.</p>
        </div>
        <OutfitBoard pieces={outfit.pieces} />
      </div>

      <section className="mt-12 sm:mt-20">
        <h2 className="text-2xl font-semibold tracking-tight">
          Your photos, cleaned up
        </h2>
        <p className="mt-2 max-w-lg text-muted">
          Hangers, wrinkles and backgrounds go. The color is matched to your
          photo.
        </p>
        <ul className="-mx-4 mt-6 flex snap-x gap-4 overflow-x-auto px-4 md:mx-0 md:grid md:grid-cols-3 md:gap-6 md:px-0">
          {DEMO_ITEMS.filter(({ id }) => CLEANED_UP.includes(id)).map(
            (item) => (
              <li
                key={item.id}
                className="grid w-[85%] shrink-0 snap-center grid-cols-2 gap-2 md:w-auto"
              >
                <Image
                  src={`/demo/${item.id}-photo.webp`}
                  alt={`${itemTitle(item)}, as photographed`}
                  width={400}
                  height={400}
                  className="aspect-square w-full rounded-lg object-cover object-top"
                />
                <ItemPhoto item={item} />
              </li>
            ),
          )}
        </ul>
      </section>

      <ul className="mt-12 grid gap-x-14 gap-y-6 sm:mt-20 sm:gap-y-8 sm:grid-cols-2">
        {FEATURES.map(({ title, text }) => (
          <li key={title}>
            <h2 className="font-medium">{title}</h2>
            <p className="mt-1 text-muted">{text}</p>
          </li>
        ))}
      </ul>
    </>
  );
}
