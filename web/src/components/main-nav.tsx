"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

// Icons are drawn on a grid of 24 by 24.
const PAGES = [
  {
    href: "/outfits",
    label: "Outfits",
    icon: "M12 9 3.5 16.2c-1 .9-.5 2.3.8 2.3h15.4c1.3 0 1.8-1.4.8-2.3L12 9Zm0 0V7.8a2.2 2.2 0 1 0-2.2-2.2",
  },
  {
    href: "/trips",
    label: "Trips",
    icon: "M4 8h16v11H4zM9 8V5h6v3M8.5 8v11M15.5 8v11",
  },
  {
    href: "/wardrobe",
    label: "Wardrobe",
    icon: "M5 3.5h14v15.5H5zM12 3.5V19M10 10.5v2M14 10.5v2M7 19v2M17 19v2",
  },
  {
    href: "/laundry",
    label: "Laundry",
    icon: "M5 3.5h14v17H5zM8 6.5h2M16 13.5a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z",
  },
  {
    href: "/settings",
    label: "Settings",
    icon: "M4 8h8M16 8h4M4 16h4M12 16h8M16 8a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM12 16a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z",
  },
] as const;

/** Sits at the bottom of a phone, within reach, and at the top elsewhere. */
export function MainNav() {
  const pathname = usePathname();

  return (
    <nav className="fixed inset-x-0 bottom-0 z-10 flex border-t border-line bg-page pb-[env(safe-area-inset-bottom)] sm:static sm:gap-7 sm:border-0 sm:pb-0">
      {PAGES.map(({ href, label, icon }) => {
        const current = pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={current ? "page" : undefined}
            className={`flex flex-1 flex-col items-center gap-0.5 pt-2 pb-1.5 text-xs sm:-mb-px sm:flex-none sm:border-b-2 sm:pt-1 sm:pb-3 sm:text-sm ${
              current
                ? "border-ink font-medium"
                : "border-transparent text-muted"
            }`}
          >
            <svg
              viewBox="0 0 24 24"
              aria-hidden
              className="size-6 fill-none stroke-current stroke-[1.5] [stroke-linecap:round] [stroke-linejoin:round] sm:hidden"
            >
              <path d={icon} />
            </svg>
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
