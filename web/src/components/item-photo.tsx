import { type Item, itemTitle } from "@/lib/items";

export function ItemPhoto({ item }: { item: Item }) {
  return (
    <div className="aspect-square w-full overflow-hidden rounded-lg bg-backdrop">
      <ItemPicture item={item} />
    </div>
  );
}

/** The clothing alone, with a soft shadow and without a backdrop. */
export function ItemPicture({ item }: { item: Item }) {
  return (
    // Photos are private and already sized, so they skip Next's image service.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={item.photo_url}
      alt={itemTitle(item)}
      loading="lazy"
      className={
        item.photo === "original"
          ? "size-full rounded-lg object-cover"
          : "size-full object-contain drop-shadow-[0_6px_8px_rgb(40_34_24/0.22)]"
      }
    />
  );
}
