"use client";

import * as React from "react";

/**
 * Returns true when the user has `prefers-reduced-motion: reduce` set.
 * Every GSAP timeline in the landing checks this and bypasses animation
 * (rendering content in its final state) when true.
 */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = React.useState<boolean>(false);

  React.useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  return reduced;
}