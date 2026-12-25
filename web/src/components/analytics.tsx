"use client";

import Link from "next/link";
import Script from "next/script";
import { chooseAnalytics, useAnalyticsChoice } from "@/lib/analytics-choice";

const GOOGLE_ID = process.env.NEXT_PUBLIC_GOOGLE_ANALYTICS_ID;
const CLARITY_ID = process.env.NEXT_PUBLIC_CLARITY_ID;

/** Loads Google Analytics and Microsoft Clarity once a visitor agrees. */
export function Analytics() {
  const choice = useAnalyticsChoice();

  if (!GOOGLE_ID && !CLARITY_ID) return null;
  if (choice === "not asked") return <Question />;
  if (choice !== "allowed") return null;

  return (
    <>
      {GOOGLE_ID && (
        <>
          <Script
            src={`https://www.googletagmanager.com/gtag/js?id=${GOOGLE_ID}`}
          />
          <Script id="google-analytics">
            {`window.dataLayer = window.dataLayer || [];
function gtag(){dataLayer.push(arguments);}
gtag("js", new Date());
gtag("config", "${GOOGLE_ID}");`}
          </Script>
        </>
      )}
      {CLARITY_ID && (
        <>
          <Script id="microsoft-clarity">
            {`window.clarity = window.clarity || function(){(clarity.q = clarity.q || []).push(arguments);};
clarity("consentv2", { ad_Storage: "denied", analytics_Storage: "granted" });`}
          </Script>
          <Script src={`https://www.clarity.ms/tag/${CLARITY_ID}`} />
        </>
      )}
    </>
  );
}

function Question() {
  return (
    <section
      aria-label="Analytics"
      className="fixed inset-x-4 bottom-4 z-10 mx-auto max-w-md rounded-lg border border-line bg-tile p-4 text-sm shadow-sm"
    >
      <p>
        May this site use analytics cookies to see how visitors use its public
        pages?{" "}
        <Link href="/privacy" className="underline">
          Privacy
        </Link>
      </p>
      <div className="mt-3 flex gap-2">
        <Answer label="Allow" onChoose={() => chooseAnalytics("allowed")} />
        <Answer
          label="No, thanks"
          onChoose={() => chooseAnalytics("refused")}
        />
      </div>
    </section>
  );
}

function Answer({ label, onChoose }: { label: string; onChoose: () => void }) {
  return (
    <button
      type="button"
      onClick={onChoose}
      className="rounded-md border border-line px-4 py-2 font-medium"
    >
      {label}
    </button>
  );
}
