"use client";

import * as React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Minus, TrendingDown, TrendingUp } from "lucide-react";

import type { HistoryPoint } from "@/lib/types";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

interface ConsumptionPatternsProps {
  points: HistoryPoint[];
}

export function ConsumptionPatterns({ points }: ConsumptionPatternsProps) {
  const { hourProfile, weekdayProfile, daily, trend } = React.useMemo(
    () => analyze(points),
    [points],
  );

  if (points.length === 0) {
    return null;
  }

  return (
    <div className="space-y-4">
      {/* Trend summary row */}
      <section className="grid gap-4 grid-cols-1 sm:grid-cols-3">
        <TrendCard
          label="Avg demand"
          value={`${Math.round(trend.avgMw).toLocaleString()} MW`}
          sub={`Across ${points.length.toLocaleString()} readings`}
          tone="neutral"
        />
        <TrendCard
          label="Peak demand"
          value={`${Math.round(trend.peakMw).toLocaleString()} MW`}
          sub={trend.peakAt ? `At ${trend.peakAt}` : ""}
          tone="warn"
        />
        <TrendCard
          label="Week-over-week"
          value={
            trend.wowPct === null
              ? "-"
              : `${trend.wowPct > 0 ? "+" : ""}${trend.wowPct.toFixed(1)}%`
          }
          sub={
            trend.wowPct === null
              ? "Need ≥ 14 days of data"
              : "Last 7 days vs. previous 7"
          }
          tone={
            trend.wowPct === null
              ? "neutral"
              : trend.wowPct > 1
                ? "warn"
                : trend.wowPct < -1
                  ? "success"
                  : "neutral"
          }
        />
      </section>

      {/* Daily consumption line */}
      <Panel
        title="Daily consumption"
        description={`Sum of hourly demand per calendar day · ${daily.length} days`}
      >
        {daily.length < 2 ? (
          <EmptyMessage>Pick a window of at least two days.</EmptyMessage>
        ) : (
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={daily}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="rgba(148,163,184,0.2)"
                />
                <XAxis
                  dataKey="day"
                  tickFormatter={(d) => d.slice(5)}
                  stroke="currentColor"
                  tick={{ fontSize: 11 }}
                />
                <YAxis
                  stroke="currentColor"
                  tick={{ fontSize: 11 }}
                  width={40}
                />
                <Tooltip
                  contentStyle={{
                    background: "var(--color-neutral-900)",
                    border: "1px solid rgba(148,163,184,0.3)",
                    borderRadius: 8,
                    color: "white",
                    fontSize: 12,
                  }}
                  formatter={(v: number) => [`${v.toLocaleString()} MWh`, "Total"]}
                />
                <Line
                  type="monotone"
                  dataKey="total"
                  stroke="#2563eb"
                  strokeWidth={2.5}
                  dot={{ r: 3, fill: "#2563eb" }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </Panel>

      <section className="grid gap-4 grid-cols-1 lg:grid-cols-2">
        <Panel
          title="Hour-of-day pattern"
          description="Average demand by hour, across every day in view"
        >
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hourProfile}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="rgba(148,163,184,0.2)"
                />
                <XAxis
                  dataKey="label"
                  stroke="currentColor"
                  tick={{ fontSize: 10 }}
                  interval={2}
                />
                <YAxis
                  stroke="currentColor"
                  tick={{ fontSize: 11 }}
                  width={40}
                />
                <Tooltip
                  contentStyle={{
                    background: "var(--color-neutral-900)",
                    border: "1px solid rgba(148,163,184,0.3)",
                    borderRadius: 8,
                    color: "white",
                    fontSize: 12,
                  }}
                  formatter={(v: number) => [`${v.toLocaleString()} MW`, "Avg"]}
                />
                <Bar
                  dataKey="avg"
                  fill="#10b981"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Day-of-week pattern"
          description="Average demand by weekday across the window"
        >
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weekdayProfile}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="rgba(148,163,184,0.2)"
                />
                <XAxis
                  dataKey="label"
                  stroke="currentColor"
                  tick={{ fontSize: 11 }}
                />
                <YAxis
                  stroke="currentColor"
                  tick={{ fontSize: 11 }}
                  width={40}
                />
                <Tooltip
                  contentStyle={{
                    background: "var(--color-neutral-900)",
                    border: "1px solid rgba(148,163,184,0.3)",
                    borderRadius: 8,
                    color: "white",
                    fontSize: 12,
                  }}
                  formatter={(v: number) => [`${v.toLocaleString()} MW`, "Avg"]}
                />
                <Bar
                  dataKey="avg"
                  fill="#f59e0b"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Pieces
// ---------------------------------------------------------------------------

function Panel({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-5">
      <h3 className="text-sm font-semibold">{title}</h3>
      {description && (
        <p className="mt-0.5 text-xs text-[color:var(--color-neutral-500)]">
          {description}
        </p>
      )}
      <div className="mt-4">{children}</div>
    </section>
  );
}

function TrendCard({
  label,
  value,
  sub,
  tone,
}: {
  label: string;
  value: string;
  sub?: string;
  tone: "success" | "warn" | "danger" | "neutral";
}) {
  const color =
    tone === "success"
      ? "border-l-[color:var(--color-success-500)]"
      : tone === "warn"
        ? "border-l-[color:var(--color-warn-500)]"
        : tone === "danger"
          ? "border-l-[color:var(--color-danger-500)]"
          : "border-l-[color:var(--color-brand-500)]";
  const Icon =
    tone === "success" ? TrendingDown : tone === "warn" ? TrendingUp : Minus;
  return (
    <div
      className={`bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] border-l-4 ${color} p-4`}
    >
      <div className="flex items-center justify-between">
        <p className="text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)]">
          {label}
        </p>
        <Icon className="h-4 w-4 text-[color:var(--color-neutral-400)]" />
      </div>
      <p className="mt-2 text-xl font-bold tabular-nums">{value}</p>
      {sub && (
        <p className="mt-1 text-xs text-[color:var(--color-neutral-500)]">
          {sub}
        </p>
      )}
    </div>
  );
}

function EmptyMessage({ children }: { children: React.ReactNode }) {
  return (
    <div className="h-32 flex items-center justify-center text-sm text-[color:var(--color-neutral-500)]">
      {children}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Pure functions. Separated out so the component body is just rendering.
// ---------------------------------------------------------------------------

function analyze(points: HistoryPoint[]) {
  // Sort chronologically to make week-over-week comparison easy.
  const sorted = [...points].sort(
    (a, b) =>
      new Date(a.timestamp_utc).getTime() -
      new Date(b.timestamp_utc).getTime(),
  );

  // Hour-of-day
  const hourSum = new Array<number>(24).fill(0);
  const hourCount = new Array<number>(24).fill(0);
  // Day-of-week
  const dowSum = new Array<number>(7).fill(0);
  const dowCount = new Array<number>(7).fill(0);
  // Daily total (one row per calendar day in UTC)
  const dailyMap = new Map<string, number>();

  let peakMw = -Infinity;
  let peakAt = "";
  let totalMw = 0;

  for (const p of sorted) {
    const d = new Date(p.timestamp_utc);
    hourSum[d.getUTCHours()] += p.demand_mw;
    hourCount[d.getUTCHours()] += 1;
    dowSum[d.getUTCDay()] += p.demand_mw;
    dowCount[d.getUTCDay()] += 1;

    const day = p.timestamp_utc.slice(0, 10);
    dailyMap.set(day, (dailyMap.get(day) ?? 0) + p.demand_mw);

    totalMw += p.demand_mw;
    if (p.demand_mw > peakMw) {
      peakMw = p.demand_mw;
      peakAt = d.toLocaleString();
    }
  }

  const hourProfile = hourSum.map((s, i) => ({
    hour: i,
    label: `${String(i).padStart(2, "0")}h`,
    avg: hourCount[i] > 0 ? Math.round(s / hourCount[i]) : 0,
  }));

  const weekdayProfile = dowSum.map((s, i) => ({
    dow: i,
    label: WEEKDAYS[i],
    avg: dowCount[i] > 0 ? Math.round(s / dowCount[i]) : 0,
  }));

  // Daily totals in ascending date order.
  const daily = Array.from(dailyMap.entries())
    .sort((a, b) => (a[0] < b[0] ? -1 : 1))
    .map(([day, total]) => ({ day, total: Math.round(total) }));

  // Week-over-week comparison: average demand of the last 7 days vs
  // the 7 days before that. null when the window is too short.
  let wowPct: number | null = null;
  if (daily.length >= 14) {
    const last7 = daily.slice(-7);
    const prev7 = daily.slice(-14, -7);
    const last7Avg = last7.reduce((a, r) => a + r.total, 0) / 7;
    const prev7Avg = prev7.reduce((a, r) => a + r.total, 0) / 7;
    if (prev7Avg > 0) {
      wowPct = ((last7Avg - prev7Avg) / prev7Avg) * 100;
    }
  }

  return {
    hourProfile,
    weekdayProfile,
    daily,
    trend: {
      avgMw: sorted.length > 0 ? totalMw / sorted.length : 0,
      peakMw: peakMw === -Infinity ? 0 : peakMw,
      peakAt,
      wowPct,
    },
  };
}
