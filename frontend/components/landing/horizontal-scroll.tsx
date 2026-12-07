"use client";

import * as React from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";

import { usePrefersReducedMotion } from "./use-reduced-motion";

gsap.registerPlugin(ScrollTrigger, useGSAP);

const STEPS = [
  {
    n: "01",
    title: "Sign the NDA",
    body: "A simple two-page mutual NDA. We cannot touch operator-level load data without it, and we will not ask you to share anything until it is signed.",
  },
  {
    n: "02",
    title: "Share your hourly load",
    body: "CSV in our schema: one row per hour, demand in MW, optional weather. We'll give you a template. Minimum useful window: 12 months. More is better.",
  },
  {
    n: "03",
    title: "Fine-tune on your data",
    body: "We fine-tune the Granite TTM checkpoint on your operator's load. Takes hours on CPU; we handle it. You get a region-specific model that respects your diurnal + weekly patterns.",
  },
  {
    n: "04",
    title: "Deploy to your region",
    body: "One entry added to the backend's region registry. Your region appears in the UI with 'ready' status and its own model-version hash. No application code changes.",
  },
  {
    n: "05",
    title: "Operators log in",
    body: "Your generation team logs in, browses history, runs 30-hour forecasts, and reads the quantile bands. Admin role is seeded by us; they add their own user accounts.",
  },
];

export function HorizontalScroll() {
  const scope = React.useRef<HTMLDivElement>(null);
  const track = React.useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useGSAP(
    () => {
      if (reduced || !track.current) {
        gsap.set(track.current, { x: 0 });
        return;
      }

      const el = track.current;
      const amount = el.scrollWidth - el.clientWidth;
      if (amount <= 0) return;

      gsap.to(el, {
        x: -amount,
        ease: "none",
        scrollTrigger: {
          trigger: scope.current,
          start: "top top",
          end: () => `+=${amount}`,
          pin: true,
          scrub: 0.5,
          anticipatePin: 1,
          invalidateOnRefresh: true,
        },
      });
    },
    { scope, dependencies: [reduced] },
  );

  return (
    <section
      ref={scope}
      className="relative bg-[color:var(--color-neutral-950)] text-[color:var(--color-neutral-50)] py-20 lg:py-24 overflow-hidden"
    >
      <div className="mx-auto max-w-7xl px-6 mb-10">
        <p className="text-xs font-semibold tracking-widest uppercase text-[color:var(--color-brand-400)]">
          Deployment path
        </p>
        <h2 className="mt-4 text-3xl sm:text-4xl font-bold tracking-tight max-w-xl">
          From NDA to live forecasts in five steps.
        </h2>
        <p className="mt-4 text-[color:var(--color-neutral-400)] max-w-2xl">
          Scroll to walk the pilot. Each step is something we can actually do
          the week you're ready.
        </p>
      </div>

      <div className="relative">
        <div
          ref={track}
          className="flex gap-6 px-6 lg:px-12 will-change-transform"
          style={{ width: "max-content" }}
        >
          {STEPS.map((s, i) => (
            <article
              key={s.n}
              className="w-[82vw] sm:w-[48vw] lg:w-[380px] shrink-0 rounded-xl border border-[color:var(--color-neutral-800)] bg-[color:var(--color-neutral-900)]/70 p-7"
            >
              <p className="font-mono text-xs text-[color:var(--color-brand-400)]">
                STEP {s.n}
              </p>
              <h3 className="mt-3 text-2xl font-semibold tracking-tight">
                {s.title}
              </h3>
              <p className="mt-4 text-sm leading-relaxed text-[color:var(--color-neutral-400)]">
                {s.body}
              </p>
              <p className="mt-6 text-[10px] font-semibold tracking-widest uppercase text-[color:var(--color-neutral-600)]">
                {i + 1} / {STEPS.length}
              </p>
            </article>
          ))}
        </div>

        {!reduced && (
          <p className="mt-6 text-center text-xs text-[color:var(--color-neutral-500)]">
            Scroll &darr; to advance
          </p>
        )}
      </div>
    </section>
  );
}