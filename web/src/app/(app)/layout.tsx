import type { Metadata, Viewport } from "next";
import { Document } from "@/components/document";
import { SITE_NAME } from "@/lib/site";

export const metadata: Metadata = {
  title: SITE_NAME,
  // Wardrobes are private, so search engines should leave them out.
  robots: { index: false, follow: false },
};

// Lets the menu fill the bottom edge when the app is on the Home Screen.
export const viewport: Viewport = { viewportFit: "cover" };

export default function AppLayout({ children }: LayoutProps<"/">) {
  return <Document>{children}</Document>;
}
