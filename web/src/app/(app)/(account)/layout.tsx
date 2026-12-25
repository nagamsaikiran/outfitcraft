import { Logo } from "@/components/logo";

export default function AccountLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="mx-auto max-w-sm px-4 pt-6 pb-10 sm:pt-24">
      {/* The front page has its own document, so the link loads a new one. */}
      {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
      <a href="/" className="inline-block">
        <Logo />
      </a>
      <main className="pt-10">{children}</main>
    </div>
  );
}
