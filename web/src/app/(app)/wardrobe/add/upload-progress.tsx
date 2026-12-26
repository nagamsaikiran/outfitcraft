import Link from "next/link";
import useSWR from "swr";
import { ItemPhoto } from "@/components/item-photo";
import { fetchJson, ITEMS_URL } from "@/lib/api";
import { type Item, itemTitle } from "@/lib/items";
import {
  type Progress,
  readyTime,
  removePhoto,
  retryPhoto,
  UPLOADS_URL,
} from "@/lib/uploads";

type UploadProgressProps = { progress: Progress; onChange: () => void };

/** What the server is doing with the photos, and the clothes it has found. */
export function UploadProgress({ progress, onChange }: UploadProgressProps) {
  const { data: items = [] } = useSWR<Item[]>(ITEMS_URL, fetchJson);
  const added = items
    .filter((item) => progress.items.includes(item.id))
    .sort((a, b) => Number(b.needs_check) - Number(a.needs_check));
  const toCheck = added.filter((item) => item.needs_check).length;

  return (
    <section className="mt-6 border-t border-line pt-5">
      <h2 role="status" className="font-medium">
        {progress.ready_at
          ? `Ready around ${readyTime(new Date(progress.ready_at), new Date())}`
          : "Everything is ready"}
      </h2>
      {progress.ready_at && (
        <>
          <p className="mt-1 text-sm text-muted">
            {progress.is_paused
              ? "Today's free pictures are used up, so the rest follows tomorrow."
              : "You can close the app. This goes on without you."}
          </p>
          <dl className="mt-4 space-y-3 text-sm">
            <Bar
              label="Photos read"
              done={progress.photos_read}
              total={progress.photos}
            />
            {progress.pictures > 0 && (
              <Bar
                label="Shop pictures made"
                done={progress.pictures_made}
                total={progress.pictures}
              />
            )}
          </dl>
        </>
      )}

      {added.length > 0 && (
        <>
          <p className="mt-5 text-sm">
            {added.length} new {added.length === 1 ? "item" : "items"}
            {toCheck > 0 && `, ${toCheck} to check`}
          </p>
          <ul className="-mx-4 mt-2 flex gap-3 overflow-x-auto px-4 pb-1 sm:mx-0 sm:px-0">
            {added.map((item) => (
              <li key={item.id} className="w-24 shrink-0">
                <Link
                  href={`/wardrobe/item?id=${item.id}`}
                  className="block text-xs"
                >
                  <ItemPhoto item={item} />
                  <p className="mt-1.5 truncate font-medium">
                    {itemTitle(item)}
                  </p>
                  {item.needs_check && <p className="text-muted">To check</p>}
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}

      {progress.failed.length > 0 && (
        <ul className="mt-5 space-y-3 text-sm">
          {progress.failed.map(({ id, reason }) => (
            <li key={id} className="flex items-center gap-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={`${UPLOADS_URL}/${id}/photo`}
                alt="A photo that could not be used"
                className="size-14 shrink-0 rounded-lg bg-backdrop object-cover"
              />
              <p className="grow">{reason}</p>
              <button
                type="button"
                className="underline"
                onClick={() => retryPhoto(id).finally(onChange)}
              >
                Retry
              </button>
              <button
                type="button"
                className="underline"
                onClick={() => removePhoto(id).finally(onChange)}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Bar(props: { label: string; done: number; total: number }) {
  const { label, done, total } = props;
  return (
    <div>
      <div className="flex justify-between">
        <dt>{label}</dt>
        <dd className="text-muted">
          {done} of {total}
        </dd>
      </div>
      <div aria-hidden className="mt-1.5 h-1.5 rounded-full bg-line">
        <div
          className="h-full rounded-full bg-ink"
          style={{ width: `${(100 * done) / total}%` }}
        />
      </div>
    </div>
  );
}
