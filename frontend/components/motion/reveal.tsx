"use client";

import * as React from "react";
import { motion, useInView, useReducedMotion } from "motion/react";

interface RevealProps {
  children: React.ReactNode;
  delay?: number;
  once?: boolean;
  className?: string;
}

/**
 * IntersectionObserver-based entrance animation.
 * Fades in and slides up 12px when the block enters the viewport.
 * Respects prefers-reduced-motion by rendering children unchanged.
 */
export function Reveal({
  children,
  delay = 0,
  once = true,
  className,
}: RevealProps) {
  const ref = React.useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once, margin: "-50px" });
  const reduced = useReducedMotion();

  if (reduced) {
    return <div ref={ref} className={className}>{children}</div>;
  }

  return (
    <motion.div
      ref={ref}
      className={className}
      initial={{ opacity: 0, y: 12 }}
      animate={inView ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 }}
      transition={{ duration: 0.24, ease: "easeOut", delay }}
    >
      {children}
    </motion.div>
  );
}