import type { Outfit } from "@/lib/outfits";

export function OutfitNotes({ outfit }: { outfit: Outfit }) {
  return (
    <div className="space-y-6 sm:space-y-7">
      <Notes title="How to wear it" notes={outfit.styling} />
      <Notes title="Don't forget" notes={outfit.also} />
      <Notes title="Why this outfit" notes={outfit.reasons} />
      {outfit.weather && outfit.place && <WeatherSource />}
    </div>
  );
}

export function WeatherSource() {
  return (
    <p className="text-sm text-muted">
      <a href="https://open-meteo.com" className="underline">
        Weather by Open-Meteo
      </a>
    </p>
  );
}

function Notes({ title, notes }: { title: string; notes: string[] }) {
  if (notes.length === 0) return null;
  return (
    <section>
      <h2 className="text-sm font-medium">{title}</h2>
      <ul className="mt-2 space-y-1.5 text-muted">
        {notes.map((note) => (
          <li key={note}>{note}</li>
        ))}
      </ul>
    </section>
  );
}
