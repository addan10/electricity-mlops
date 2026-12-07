import * as React from "react";
import { cn } from "@/lib/utils";

type Accent = "success" | "warn" | "danger" | "brand";

const ACCENT: Record<Accent, string> = {
  success: "border-l-[color:var(--color-success-500)]",
  warn: "border-l-[color:var(--color-warn-500)]",
  danger: "border-l-[color:var(--color-danger-500)]",
  brand: "border-l-[color:var(--color-brand-500)]",
};

interface KpiCardProps {
  label: string;
  value: React.ReactNode;
  unit?: string;
  sub?: React.ReactNode;
  accent?: Accent;
  trend?: "up" | "down" | "flat";
  trendLabel?: string;
}

export function KpiCard({
  label,
  value,
  unit,
  sub,
  accent = "brand",
  trend,
  trendLabel,
}: KpiCardProps) {
  const trendColor =
    trend === "up"
      ? "text-[color:var(--color-danger-500)]"
      : trend === "down"
        ? "text-[color:var(--color-success-500)]"
        : "text-[color:var(--color-neutral-500)]";
  const arrow = trend === "up" ? "â†‘" : trend === "down" ? "â†“" : "â†’";

  return (
    <div
      className={cn(
        "bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] border-l-4 p-5 shadow-sm",
        ACCENT[accent],
      )}
    >
      <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        {label}
      </p>
      <p className="mt-2 text-3xl sm:text-[2rem] font-bold tracking-tight leading-none">
        {value}
        {unit && (
          <span className="ml-1.5 text-base font-semibold text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
            {unit}
          </span>
        )}
      </p>
      {(sub || trend) && (
        <p className={cn("mt-3 text-xs", trend ? trendColor : "text-[color:var(--color-neutral-500)]")}>
          {trend && <span className="mr-1">{arrow}</span>}
          {trendLabel ?? sub}
        </p>
      )}
    </div>
  );
}