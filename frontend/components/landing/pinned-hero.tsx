"use client";

import * as React from "react";
import Link from "next/link";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";

import { mailtoHref } from "./contact-info";
import { MockupChart } from "./mockup-chart";
import { usePrefersReducedMotion } from "./use-reduced-motion";

gsap.registerPlugin(ScrollTrigger, useGSAP);

const HEADLINE = ["Forecast", "every", "hour.", "Schedule", "every", "genset."];

export function PinnedHero() {
  const scope = React.useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useGSAP(
    () => {
      if (reduced) {
        gsap.set(
          "[data-word], [data-subhead], [data-cta-row], [data-mockup]",
          { opacity: 1, y: 0, scale: 1, clearProps: "transform,opacity" },
        );
        return;
      }

      const tl = gsap.timeline({
        defaults: { ease: "power3.out" },
        scrollTrigger: {
          trigger: scope.current,
          start: "top top",
          end: "+=90%",
          pin: true,
          scrub: 0.8,
          anticipatePin: 1,
        },
      });

      tl.from("[data-word]", {
        yPercent: 110,
        opacity: 0,
        stagger: 0.07,
        duration: 0.6,
      });
      tl.from("[data-subhead]", { y: 24, opacity: 0, duration: 0.5 }, "-=0.2");
      tl.from(
        "[data-cta-row] > *",
        { y: 16, opacity: 0, stagger: 0.08, duration: 0.4 },
        "-=0.2",
      );
      tl.from(
        "[data-mockup]",
        { scale: 0.92, opacity: 0, duration: 0.8 },
        "-=0.6",
      );
    },
    { scope, dependencies: [reduced] },
  );

  return (
    <section
      ref={scope}
      className="relative min-h-dvh w-full overflow-hidden bg-[color:var(--color-neutral-950)] text-[color:var(--color-neutral-50)] pt-24 pb-16"
    >
      {/* subtle grid backdrop */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-30"
        style={{
          backgroundImage:
            "radial-gradient(circle at 50% 0%, rgba(37,99,235,0.18), transparent 60%)," +
            "linear-gradient(to right, rgba(255,255,255,0.04) 1px, transparent 1px)," +
            "linear-gradient(to bottom, rgba(255,255,255,0.04) 1px, transparent 1px)",
          backgroundSize: "auto, 40px 40px, 40px 40px",
        }}
      />

      <div className="relative mx-auto max-w-7xl px-6 grid gap-10 lg:grid-cols-[1.1fr_1fr] items-center">
        <div>
          <p className="text-xs font-semibold tracking-widest uppercase text-[color:var(--color-brand-400)]">
            For private electricity operators &middot; 30-hour horizon
          </p>
          <h1 className="mt-5 text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight leading-[1.05]">
            {HEADLINE.map((w, i) => (
              <span
                key={i}
                className="inline-block overflow-hidden align-baseline mr-[0.25em]"
              >
                <span data-word className="inline-block">
                  {w}
                </span>
              </span>
            ))}
          </h1>
          <p
            data-subhead
            className="mt-6 max-w-xl text-lg text-[color:var(--color-neutral-400)]"
          >
            A 30-hour demand forecaster built for Pakistani private electricity
            operators &mdash; housing societies, campuses, industrial estates.
            Trained on US EIA Balancing-Authority data; built for
            Bahria-Town-scale generation planning.
          </p>

          <div data-cta-row className="mt-8 flex flex-wrap items-center gap-3">
            <a
              href={mailtoHref()}
              className="inline-flex items-center gap-1.5 rounded-md bg-[color:var(--color-brand-600)] hover:bg-[color:var(--color-brand-700)] active:bg-[color:var(--color-brand-800)] text-white font-medium px-5 py-3 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[color:var(--color-brand-400)] focus-visible:ring-offset-2 focus-visible:ring-offset-[color:var(--color-neutral-950)]"
            >
              Request a Pilot
              <span aria-hidden>â†’</span>
            </a>
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 rounded-md border border-[color:var(--color-neutral-700)] hover:border-[color:var(--color-neutral-500)] text-[color:var(--color-neutral-200)] font-medium px-5 py-3 text-sm transition-colors"
            >
              Open the dashboard
            </Link>
            <span className="text-xs text-[color:var(--color-neutral-500)] pl-1">
              Columbus validation: <strong className="text-[color:var(--color-neutral-300)]">2.25% MAPE @ 1 h</strong>
            </span>
          </div>
        </div>

        <div data-mockup className="w-full">
          <div className="rounded-xl border border-[color:var(--color-neutral-800)] overflow-hidden shadow-2xl shadow-[color:var(--color-brand-600)]/10">
            <MockupChart />
          </div>
          <p className="mt-3 text-xs text-[color:var(--color-neutral-500)] text-center">
            Illustrative chart &middot; real forecasts render the same shape with live quantile bands.
          </p>
        </div>
      </div>
    </section>
  );
}