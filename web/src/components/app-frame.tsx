import Link from "next/link";
import { Logo } from "./logo";
import { MainNav } from "./main-nav";

export function AppFrame({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-5xl px-4 pb-[calc(5rem+env(safe-area-inset-bottom))] sm:px-6 sm:pb-16">
      <header className="sm:flex sm:items-baseline sm:justify-between sm:gap-8 sm:border-b sm:border-line sm:pt-5">
        <Link href="/outfits" className="inline-block pt-2.5 sm:pt-0">
          <Logo />
        </Link>
        <MainNav />
      </header>
      <main className="pt-2.5 sm:pt-8">{children}</main>
    </div>
  );
}
