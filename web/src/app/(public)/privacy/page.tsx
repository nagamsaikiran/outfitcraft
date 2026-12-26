import type { Metadata } from "next";
import { SITE_NAME, SOURCE_URL } from "@/lib/site";
import { AnalyticsSetting } from "./analytics-setting";

export const metadata: Metadata = {
  title: "Privacy",
  description: `What ${SITE_NAME} stores, and who else handles it.`,
  alternates: { canonical: "/privacy" },
};

export default function PrivacyPage() {
  return (
    <article className="max-w-xl space-y-10 pt-12">
      <h1 className="text-3xl font-semibold tracking-tight">Privacy</h1>

      <Section title="Visiting the public pages">
        <p>
          The front page, the demo and this page work without cookies. If you
          allow it, Google Analytics and Microsoft Clarity use cookies to count
          visits and show how these pages are used. Clarity records clicks,
          scrolling and movement on them. Neither runs inside the app, where
          people keep their clothes.
        </p>
        <AnalyticsSetting />
      </Section>

      <Section title="Using the app">
        <p>
          Your clothes, photos, outfits, trips and settings are visible only to
          you. Deleting an item also deletes its photos. The morning message
          links to a picture of that day&apos;s outfit, which anyone with the
          link can open for about a week.
        </p>
        <p>
          Signing in sets one cookie, which keeps you signed in for up to 60
          days. If the owner removes your account, your clothes, photos and
          everything else in it are deleted.
        </p>
        <p>These services receive only what they need for their part:</p>
        <ul className="list-disc space-y-1.5 pl-5">
          <li>Render runs the app.</li>
          <li>Neon stores your account and the details of your clothes.</li>
          <li>
            Open-Meteo gets the places you choose, for the forecast, and what
            you type when you search for a small place.
          </li>
          <li>
            Cloudflare stores your photos, with the photo of yourself if you add
            one to try clothes on. Its AI models get photos of clothes, to fill
            in their details and turn them into shop-style pictures, the photo
            of yourself when you try on an outfit, and the sentence you write to
            describe a trip. It also keeps the picture of the morning message
            for a week.
          </li>
          <li>
            Brevo gets your email address, to send your invitation and password
            links. If you ask for the morning email, it also gets the outfit of
            the day. If you ask for an email about new photos, it gets how many
            were added. It records when links in its emails are opened.
          </li>
          <li>
            Your browser&apos;s notification service delivers notifications,
            which are encrypted on the way.
          </li>
        </ul>
      </Section>

      <Section title="Questions">
        <p>
          Ask on the{" "}
          <a href={`${SOURCE_URL}/issues`} className="underline">
            project page
          </a>
          . It is public, so leave out personal details.
        </p>
      </Section>
    </article>
  );
}

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="space-y-3 text-muted">
      <h2 className="font-medium text-ink">{title}</h2>
      {children}
    </section>
  );
}
