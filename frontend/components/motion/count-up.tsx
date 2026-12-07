"use client";

import * as React from "react";
import { animate, useInView, useReducedMotion } from "motion/react";

interface CountUpProps {
  value: number;
  duration?: number;
  format?: (n: number) => string;
  className?: string;
}

const DEFAULT_FORMAT = (n: number) => n.toFixed(1);

/**
 * Animates a number from 0 to `value` on first in-view.
 * Reduced-motion: snaps to the final value instantly.
 */
export function CountUp({
  value,
  duration = 0.8,
  format = DEFAULT_FORMAT,
  className,
}: CountUpProps) {
  const ref = React.useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });
  const reduced = useReducedMotion();

  React.useEffect(() => {
    const el = ref.current;
    if (!el) return;

    if (reduced || !inView) {
      el.textContent = format(value);
      return;
    }

    const controls = animate(0, value, {
      duration,
      ease: "easeOut",
      onUpdate: (v) => {
        el.textContent = format(v);
      },
    });

    return () => controls.stop();
  }, [value, duration, format, inView, reduced]);

  return (
    <span ref={ref} className={className}>
      {format(value)}
    </span>
  );
}