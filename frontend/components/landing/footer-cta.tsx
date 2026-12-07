"use client";

import Link from "next/link";

import { CONTACT_EMAIL, mailtoHref } from "./contact-info";

export function FooterCta() {
  return (
    <section
      id="contact"
      className="relative bg-gradient-to-b from-[color:var(--color-neutral-950)] to-[color:var(--color-neutral-900)] text-[color:var(--color-neutral-50)] py-24"
    >
      <div className="mx-auto max-w-4xl px-6 text-center">
        <p className="text-xs font-semibold tracking-widest uppercase text-[color:var(--color-brand-400)]">
          Pilot program
        </p>
        <h2 className="mt-4 text-4xl sm:text-5xl font-bold tracking-tight">
          Run a four-week pilot with us.
        </h2>
        <p className="mt-6 text-lg text-[color:var(--color-neutral-400)] max-w-2xl mx-auto">
          You share 12 months of your hourly load under NDA. We fine-tune
          Granite on it. Your operations team gets live 30-hour forecasts in
          the dashboard for four weeks. No fee for the first pilot &mdash; we
          need the deployment reference.
        </p>

        <div className="mt-10 flex flex-col sm:flex-row items-center justify-center gap-3">
          <a
            href={mailtoHref()}
            className="inline-flex items-center gap-2 rounded-md bg-[color:var(--color-brand-600)] hover:bg-[color:var(--color-brand-700)] active:bg-[color:var(--color-brand-800)] text-white font-medium px-6 py-3 text-base transition-colors"
          >
            Email the team
            <span aria-hidden>â†’</span>
          </a>
          <Link
            href="/login"
            className="inline-flex items-center gap-2 rounded-md border border-[color:var(--color-neutral-700)] hover:border-[color:var(--color-neutral-500)] text-[color:var(--color-neutral-200)] font-medium px-6 py-3 text-base transition-colors"
          >
            Try the dashboard
          </Link>
        </div>

        <p className="mt-6 text-xs text-[color:var(--color-neutral-500)]">
          <a
            href={`mailto:${CONTACT_EMAIL}`}
            className="underline hover:text-[color:var(--color-neutral-300)]"
          >
            {CONTACT_EMAIL}
          </a>{" "}
          &middot; typical reply window 48 hours
        </p>
      </div>

      <div className="mx-auto max-w-7xl px-6 mt-24 pt-10 border-t border-[color:var(--color-neutral-800)] flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[color:var(--color-neutral-500)]">
        <p>FYP &middot; Electricity Demand Forecasting &middot; 2026</p>
        <p>
          Trained on US EIA Balancing Authority data &middot; weather is
          historical climatology, not a forecast &middot; supply/gap values are
          simulated.
        </p>
      </div>
    </section>
  );
}