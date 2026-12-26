"use client";

import { useCallback, useRef, useState } from "react";

type SlidesProps = {
  /** One name for each slide, for its button. */
  names: string[];
  /** The number of the slide to start with. */
  start: number;
  onShow: (slide: number) => void;
  /** False inside a gallery, which moves by swiping itself. */
  canSwipe: boolean;
  children: React.ReactNode[];
};

/** Pictures side by side, to swipe between or to pick with the dots. */
export function Slides({
  names,
  start,
  onShow,
  canSwipe,
  children,
}: SlidesProps) {
  const [shown, setShown] = useState(start);
  const first = useRef(start);
  const row = useRef<HTMLDivElement>(null);
  const setRow = useCallback((element: HTMLDivElement | null) => {
    row.current = element;
    if (element) element.scrollLeft = first.current * element.clientWidth;
  }, []);

  return (
    <>
      <div
        ref={setRow}
        onScroll={({ currentTarget: { scrollLeft, clientWidth } }) => {
          const slide = Math.round(scrollLeft / clientWidth);
          if (slide === shown) return;
          setShown(slide);
          onShow(slide);
        }}
        className={`flex min-w-0 snap-x snap-mandatory [scrollbar-width:none] ${
          canSwipe ? "overflow-x-auto" : "overflow-x-hidden"
        }`}
      >
        {children.map((slide, index) => (
          <div
            key={names[index]}
            className="w-full shrink-0 snap-start snap-always"
          >
            {slide}
          </div>
        ))}
      </div>
      <div className="absolute bottom-1 left-1/2 flex -translate-x-1/2">
        {names.map((name, index) => (
          <button
            key={name}
            type="button"
            aria-label={name}
            aria-current={index === shown}
            onClick={() =>
              row.current?.scrollTo({
                left: index * row.current.clientWidth,
                behavior: "smooth",
              })
            }
            className="group p-2"
          >
            <span className="block size-2 rounded-full border border-ink/50 group-aria-current:bg-ink" />
          </button>
        ))}
      </div>
    </>
  );
}
