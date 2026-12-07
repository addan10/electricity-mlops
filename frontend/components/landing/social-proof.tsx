"use client";

import * as React from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";

import { usePrefersReducedMotion } from "./use-reduced-motion";

gsap.registerPlugin(ScrollTrigger, useGSAP);

const METRICS = [
  { value: "2.25%", label: "1-hour MAPE", sub: "Columbus validation" },
  { value: "9.52%", label: "30-hour MAPE", sub: "Columbus validation" },
  { value: "~4 s", label: "end-to-end latency", sub: "CPU inference" },
];

const NOT_CLAIMED = [
  "Not deployed to a real Pakistani operator yet - the commercial next step after a pilot NDA.",
  "Not a long-horizon forecaster - beyond 30 hours our own benchmark shows the model worse than weekly-naive.",
  "Not a weather model - future weather is historical climatology, labeled in every response.",
];

export function SocialProof() {
  const scope = React.useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useGSAP(
    () => {
      if (reduced) {
        gsap.set("[data-proof]", { opacity: 1, y: 0 });
        return;
      }
      gsap.from("[data-proof]", {
        opacity: 0,
        y: 20,
        duration: 0.6,
        ease: "power2.out",
        stagger: 0.1,
        scrollTrigger: {
          trigger: scope.current,
          start: "top 75%",
          once: true,
        },
      });
    },
    { scope, dependencies: [reduced] },
  );

  return (
    <section
      ref={scope}
      className="relative bg-[color:var(--color-neutral-950)] text-[color:var(--color-neutral-50)] py-20 lg:py-24"
    >
      <div className="mx-auto max-w-7xl px-6 grid gap-12 lg:grid-cols-[1fr_1.1fr]">
        <div data-proof>
          <p className="text-xs font-semibold tracking-widest uppercase text-[color:var(--color-brand-400)]">
            Validation
          </p>
          <h2 className="mt-4 text-3xl sm:text-4xl font-bold tracking-tight">
            Real numbers, from a real backtest.
          </h2>
          <p className="mt-4 text-[color:var(--color-neutral-400)] max-w-md">
            Every figure below comes from our own rerun on the Columbus
            cleaned dataset. The numbers are regenerable with one command:
            <code className="font-mono text-xs ml-1 px-1.5 py-0.5 rounded bg-[color:var(--color-neutral-800)] text-[color:var(--color-neutral-200)]">
              python -m backend.scripts.compute_baselines
            </code>
          </p>

          <blockquote className="mt-8 rounded-lg border-l-4 border-[color:var(--color-brand-600)] pl-4 py-2 text-sm text-[color:var(--color-neutral-300)] italic">
            &ldquo;Panel endorsed the private-operator pitch during the Phase 1
            review, Nov 2026.&rdquo;
            <footer className="mt-2 not-italic text-xs text-[color:var(--color-neutral-500)]">
              &mdash; FYP panel, university of the project owner
            </footer>
          </blockquote>
        </div>

        <div data-proof className="grid gap-4 sm:grid-cols-3">
          {METRICS.map((m) => (
            <article
              key={m.label}
              className="rounded-xl border border-[color:var(--color-neutral-800)] bg-[color:var(--color-neutral-900)]/70 p-6 flex flex-col"
            >
              <p className="font-mono text-xs text-[color:var(--color-neutral-500)]">
                {m.label}
              </p>
              <p className="mt-2 text-3xl font-bold tracking-tight">{m.value}</p>
              <p className="mt-auto text-xs text-[color:var(--color-neutral-500)] pt-4">
                {m.sub}
              </p>
            </article>
          ))}
        </div>
      </div>

      <div className="mx-auto max-w-7xl px-6 mt-16" data-proof>
        <h3 className="text-lg font-semibold tracking-tight text-[color:var(--color-neutral-200)]">
          What this product is NOT.
        </h3>
        <ul className="mt-4 grid gap-3 sm:grid-cols-3">
          {NOT_CLAIMED.map((n, i) => (
            <li
              key={i}
              className="rounded-lg border border-[color:var(--color-neutral-800)] bg-[color:var(--color-neutral-900)]/50 p-4 text-sm text-[color:var(--color-neutral-400)]"
            >
              {n}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}