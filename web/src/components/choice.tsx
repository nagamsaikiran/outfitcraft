type ChoiceProps = {
  label: string;
  selected: boolean;
  onSelect: () => void;
};

export function Choice({ label, selected, onSelect }: ChoiceProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={`shrink-0 rounded-md border px-3 py-2 text-sm first-letter:uppercase ${
        selected ? "border-ink bg-ink text-page" : "border-line bg-tile"
      }`}
    >
      {label}
    </button>
  );
}
