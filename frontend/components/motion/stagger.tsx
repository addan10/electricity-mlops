"use client";

import * as React from "react";
import { motion, useReducedMotion } from "motion/react";

interface StaggerProps {
  children: React.ReactNode;
  className?: string;
  stagger?: number; // seconds between children
  delay?: number;   // seconds before the first child starts
}

/**
 * Stagger-reveals direct children. Each child is wrapped in a motion.div so
 * variants work without the consumer having to use motion.* directly.
 * Respects prefers-reduced-motion.
 */
export function Stagger({
  children,
  className,
  stagger = 0.04,
  delay = 0,
}: StaggerProps) {
  const reduced = useReducedMotion();
  const items = React.Children.toArray(children);

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial="hidden"
      animate="visible"
      variants={{
        hidden: {},
        visible: {
          transition: { staggerChildren: stagger, delayChildren: delay },
        },
      }}
    >
      {items.map((child, i) => (
        <motion.div
          key={i}
          variants={{
            hidden: { opacity: 0, y: 8 },
            visible: {
              opacity: 1,
              y: 0,
              transition: { duration: 0.2, ease: "easeOut" },
            },
          }}
        >
          {child}
        </motion.div>
      ))}
    </motion.div>
  );
}