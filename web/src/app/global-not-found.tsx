import type { Metadata } from "next";
import { Document } from "@/components/document";
import { Logo } from "@/components/logo";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFoundPage() {
  return (
    <Document>
      <main className="mx-auto max-w-5xl px-4 py-24 sm:px-6">
        <Logo />
        <h1 className="mt-10 text-2xl font-semibold tracking-tight">
          This page does not exist.
        </h1>
        {/* This page has its own document, so the link loads a new one. */}
        {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
        <a href="/" className="mt-4 inline-block underline">
          Go to the front page
        </a>
      </main>
    </Document>
  );
}
