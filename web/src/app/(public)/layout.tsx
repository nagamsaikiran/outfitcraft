import type { Metadata } from "next";
import Link from "next/link";
import { Analytics } from "@/components/analytics";
import { Document } from "@/components/document";
import { Logo } from "@/components/logo";
import { SITE_NAME, SITE_URL, SOURCE_URL } from "@/lib/site";

export const metadata: Metadata = {
  metadataBase: SITE_URL,
  title: { default: SITE_NAME, template: `%s | ${SITE_NAME}` },
  openGraph: { siteName: SITE_NAME, type: "website" },
  twitter: { card: "summary_large_image" },
};

/**
 * Public pages have their own root layout, so opening the app from here loads
 * a new page. That keeps analytics out of everyone's private wardrobe.
 */
export default function PublicLayout({ children }: LayoutProps<"/">) {
  return (
    <Document>
      <div className="mx-auto flex min-h-dvh max-w-5xl flex-col px-4 sm:px-6">
        <header className="flex items-center justify-between border-b border-line py-5">
          <Link href="/">
            <Logo />
          </Link>
          <nav className="flex gap-6 text-sm">
            <Link href="/demo" className="underline">
              Demo
            </Link>
            {/* The app asks for a password unless you are signed in already. */}
            <Link href="/outfits" prefetch={false} className="underline">
              Sign in
            </Link>
          </nav>
        </header>
        <main className="grow">{children}</main>
        <footer className="mt-20 flex gap-6 border-t border-line py-6 text-sm text-muted">
          <a href={SOURCE_URL} className="underline">
            Source code
          </a>
          <Link href="/privacy" className="underline">
            Privacy
          </Link>
        </footer>
      </div>
      <Analytics />
    </Document>
  );
}
