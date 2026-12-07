"use client";

import * as React from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";

import { usePrefersReducedMotion } from "./use-reduced-motion";

gsap.registerPlugin(ScrollTrigger, useGSAP);

export function BentoFeatures() {
  const scope = React.useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useGSAP(
    () => {
      if (reduced) {
        gsap.set("[data-bento-card]", { opacity: 1, y: 0 });
        return;
      }
      gsap.from("[data-bento-card]", {
        y: 32,
        opacity: 0,
        duration: 0.6,
        ease: "power2.out",
        stagger: 0.08,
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
      className="relative bg-[color:var(--color-neutral-950)] text-[color:var(--color-neutral-50)] py-20 lg:py-28"
    >
      <div className="mx-auto max-w-7xl px-6">
        <div className="max-w-2xl mb-12">
          <p className="text-xs font-semibold tracking-widest uppercase text-[color:var(--color-brand-400)]">
            What you get
          </p>
          <h2 className="mt-4 text-3xl sm:text-4xl font-bold tracking-tight">
            A forecasting stack, not a toy.
          </h2>
          <p className="mt-4 text-[color:var(--color-neutral-400)]">
            Every one of these is on the live system today. No placeholders,
            no "coming soon" labels on things we haven't built.
          </p>
        </div>

        <div className="grid gap-4 grid-cols-6 auto-rows-[minmax(140px,auto)]">
          {/* 30-hour horizon - large */}
          <Card className="col-span-6 lg:col-span-4 lg:row-span-2" accent>
            <Tag>Forecast horizon</Tag>
            <Stat value="30 hours" />
            <Desc>
              One API call returns 30 hourly predictions with quantile bands.
              Fixed at the horizon the model was trained for &mdash; we do not
              sell longer, because recursive chaining fails catastrophically
              (and we proved it).
            </Desc>
          </Card>

          {/* MAPE */}
          <Card className="col-span-6 sm:col-span-3 lg:col-span-2">
            <Tag>Validation accuracy</Tag>
            <Stat value="2.25%" sub="MAPE at 1 h" />
            <Desc>
              Columbus hold-out, 7,650 hours.
              Grows linearly to 9.52% at 30 h.
            </Desc>
          </Card>

          {/* Granite */}
          <Card className="col-span-6 sm:col-span-3 lg:col-span-2">
            <Tag>Model</Tag>
            <Stat value="IBM Granite TTM R3" small />
            <Desc>
              Fine-tuned TinyTimeMixer transformer. 5.7 MB checkpoint. Runs
              on CPU in &lt; 4 seconds end-to-end.
            </Desc>
          </Card>

          {/* Multi-region */}
          <Card className="col-span-6 sm:col-span-3 lg:col-span-2">
            <Tag>Scaling out</Tag>
            <Stat value="6 regions wired" small />
            <Desc>
              Add a new operator with one entry in the region registry.
              Columbus is live; five more have data ready for fine-tuning.
            </Desc>
          </Card>

          {/* Honest - large */}
          <Card className="col-span-6 lg:col-span-4" accent>
            <Tag>Built honestly</Tag>
            <Stat value="No fake numbers" small />
            <Desc>
              Weather is historical climatology, labeled in every response.
              Supply/gap views are simulated and labeled. Model version hash
              in every forecast. We corrected the earlier summary that
              claimed an 81.75% baseline MAPE when the real number is 10.88%.
            </Desc>
          </Card>
        </div>
      </div>
    </section>
  );
}

function Card({
  children,
  className = "",
  accent = false,
}: {
  children: React.ReactNode;
  className?: string;
  accent?: boolean;
}) {
  return (
    <article
      data-bento-card
      className={
        "group relative rounded-xl p-6 sm:p-7 border overflow-hidden " +
        "transition-transform duration-200 hover:-translate-y-0.5 " +
        (accent
          ? "border-[color:var(--color-brand-600)]/35 bg-[color:var(--color-brand-600)]/5 "
          : "border-[color:var(--color-neutral-800)] bg-[color:var(--color-neutral-900)]/60 ") +
        className
      }
    >
      <div className="relative flex flex-col h-full">{children}</div>
    </article>
  );
}

function Tag({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[10px] font-semibold tracking-widest uppercase text-[color:var(--color-neutral-500)]">
      {children}
    </p>
  );
}

function Stat({
  value,
  sub,
  small = false,
}: {
  value: string;
  sub?: string;
  small?: boolean;
}) {
  return (
    <div className="mt-3">
      <p
        className={
          "font-bold tracking-tight text-[color:var(--color-neutral-50)] " +
          (small ? "text-2xl" : "text-4xl lg:text-5xl")
        }
      >
        {value}
      </p>
      {sub && (
        <p className="text-sm text-[color:var(--color-neutral-400)] mt-1">
          {sub}
        </p>
      )}
    </div>
  );
}

function Desc({ children }: { children: React.ReactNode }) {
  return (
    <p className="mt-4 text-sm leading-relaxed text-[color:var(--color-neutral-400)]">
      {children}
    </p>
  );
}