/** Pictures to swipe through on a phone, and a grid on wider screens. */
export function Gallery({ children }: { children: React.ReactNode }) {
  return (
    <ul className="-mx-4 flex snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 pb-2 sm:mx-0 sm:grid sm:grid-cols-3 sm:gap-x-5 sm:gap-y-8 sm:overflow-visible sm:px-0 lg:grid-cols-4">
      {children}
    </ul>
  );
}

export function GalleryItem({ children }: { children: React.ReactNode }) {
  return (
    <li className="w-[72%] max-w-72 shrink-0 snap-start text-sm sm:w-auto sm:max-w-none">
      {children}
    </li>
  );
}
