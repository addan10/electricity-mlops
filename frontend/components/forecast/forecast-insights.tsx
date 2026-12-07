"use client";

import * as React from "react";
import {
  ArrowDown,
  ArrowUp,
  Minus,
  Moon,
  Sun,
  Sunrise,
  Sunset,
  TrendingDown,
  TrendingUp,
} from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ForecastPoint, HistoryPoint } from "@/lib/types";


type Period = "Overnight" | "Morning" | "Afternoon" | "Evening";


const PERIOD_META: Record<Period, { icon: React.ReactNode; hint: string }> = {
  Overnight: {
    icon: <Moon className="h-3.5 w-3.5" />,
    hint: "12 AM - 5 AM",
  },
  Morning: {
    icon: <Sunrise className="h-3.5 w-3.5" />,
    hint: "6 AM - 11 AM",
  },
  Afternoon: {
    icon: <Sun className="h-3.5 w-3.5" />,
    hint: "12 PM - 5 PM",
  },
  Evening: {
    icon: <Sunset className="h-3.5 w-3.5" />,
    hint: "6 PM - 11 PM",
  },
};


function periodForHour(h: number): Period {
  if (h < 6) return "Overnight";
  if (h < 12) return "Morning";
  if (h < 18) return "Afternoon";
  return "Evening";
}


function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
}


function formatTimeOnly(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    hour: "numeric",
    hour12: true,
  });
}


function formatMW(mw: number): string {
  return `${Math.round(mw).toLocaleString()} MW`;
}


function average(values: number[]): number {
  if (values.length === 0) return 0;
  return values.reduce((a, b) => a + b, 0) / values.length;
}


interface ForecastInsightsProps {
  history: HistoryPoint[];
  forecast: ForecastPoint[];
  regionName: string;
}


export function ForecastInsights({
  history,
  forecast,
  regionName,
}: ForecastInsightsProps) {
  const analysis = React.useMemo(() => {
    const values = forecast.map((p) => p.predicted_demand_mw);
    const avg = average(values);
    const peakIdx = values.indexOf(Math.max(...values));
    const lowIdx = values.indexOf(Math.min(...values));

    // Last 24 observed hours vs forecast avg
    const recent = history.slice(-24).map((p) => p.demand_mw);
    const recentAvg = average(recent);
    const pctChange =
      recentAvg > 0 ? ((avg - recentAvg) / recentAvg) * 100 : 0;

    // Bucket forecast by period-of-day
    const buckets: Record<Period, number[]> = {
      Overnight: [],
      Morning: [],
      Afternoon: [],
      Evening: [],
    };
    forecast.forEach((p) => {
      const hour = new Date(p.timestamp_utc).getHours();
      buckets[periodForHour(hour)].push(p.predicted_demand_mw);
    });

    return {
      avg,
      peak: forecast[peakIdx],
      low: forecast[lowIdx],
      peakVal: values[peakIdx],
      lowVal: values[lowIdx],
      recentAvg,
      pctChange,
      buckets,
    };
  }, [forecast, history]);

  // Hour-by-hour table rows with delta and relative-size bar
  const tableRows = React.useMemo(() => {
    const values = forecast.map((p) => p.predicted_demand_mw);
    const maxV = Math.max(...values);
    const minV = Math.min(...values);
    const range = Math.max(1, maxV - minV);
    return forecast.map((p, i) => {
      const hour = new Date(p.timestamp_utc).getHours();
      const period = periodForHour(hour);
      const prev = i === 0 ? null : forecast[i - 1].predicted_demand_mw;
      const delta = prev === null ? null : p.predicted_demand_mw - prev;
      const pct = (p.predicted_demand_mw - minV) / range; // 0..1
      return {
        iso: p.timestamp_utc,
        value: p.predicted_demand_mw,
        period,
        delta,
        pct,
        isPeak: p.predicted_demand_mw === maxV,
        isLow: p.predicted_demand_mw === minV,
      };
    });
  }, [forecast]);

  const trendIcon =
    Math.abs(analysis.pctChange) < 0.5 ? (
      <Minus className="h-4 w-4 text-neutral-500" />
    ) : analysis.pctChange > 0 ? (
      <TrendingUp className="h-4 w-4 text-amber-500" />
    ) : (
      <TrendingDown className="h-4 w-4 text-emerald-500" />
    );
  const trendText =
    Math.abs(analysis.pctChange) < 0.5
      ? "about the same"
      : analysis.pctChange > 0
      ? `${analysis.pctChange.toFixed(1)}% higher`
      : `${Math.abs(analysis.pctChange).toFixed(1)}% lower`;

  const regionTitle = regionName.charAt(0).toUpperCase() + regionName.slice(1);

  return (
    <div className="space-y-6">
      {/* ---- Plain-English explanation ---- */}
      <Card>
        <CardHeader>
          <CardTitle>What this forecast means</CardTitle>
          <CardDescription>
            A plain-English read of the next 30 hours for {regionTitle}.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid gap-3 grid-cols-2 lg:grid-cols-4">
            <StatTile
              label="Peak demand"
              value={formatMW(analysis.peakVal)}
              sub={formatDateTime(analysis.peak.timestamp_utc)}
              accent="amber"
              icon={<ArrowUp className="h-4 w-4" />}
            />
            <StatTile
              label="Lowest demand"
              value={formatMW(analysis.lowVal)}
              sub={formatDateTime(analysis.low.timestamp_utc)}
              accent="emerald"
              icon={<ArrowDown className="h-4 w-4" />}
            />
            <StatTile
              label="30-hour average"
              value={formatMW(analysis.avg)}
              sub="Across the whole forecast window"
              accent="blue"
            />
            <StatTile
              label="Vs. last 24 hours"
              value={trendText}
              sub={`Observed avg ${formatMW(analysis.recentAvg)}`}
              accent="neutral"
              icon={trendIcon}
            />
          </div>

          <p className="text-sm leading-relaxed text-[color:var(--color-neutral-700)] dark:text-[color:var(--color-neutral-300)]">
            For {regionTitle} over the next 30 hours, electricity demand is
            expected to <strong>peak at {formatMW(analysis.peakVal)}</strong>{" "}
            around {formatDateTime(analysis.peak.timestamp_utc)} and dip
            lowest to <strong>{formatMW(analysis.lowVal)}</strong> around{" "}
            {formatDateTime(analysis.low.timestamp_utc)}. On average, the
            grid will carry <strong>{formatMW(analysis.avg)}</strong> each
            hour - {trendText} than the last observed day.
          </p>

          {/* Period-of-day summary */}
          <div className="grid gap-3 grid-cols-2 lg:grid-cols-4">
            {(Object.keys(PERIOD_META) as Period[]).map((p) => {
              const b = analysis.buckets[p];
              const meta = PERIOD_META[p];
              return (
                <div
                  key={p}
                  className="rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-3"
                >
                  <div className="flex items-center gap-2 text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)]">
                    {meta.icon}
                    <span>{p}</span>
                  </div>
                  <div className="mt-1 text-lg font-semibold">
                    {b.length > 0 ? formatMW(average(b)) : "-"}
                  </div>
                  <div className="text-xs text-[color:var(--color-neutral-500)]">
                    {meta.hint}
                    {b.length > 0 ? ` - ${b.length} hr window` : ""}
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* ---- Hour-by-hour table ---- */}
      <Card>
        <CardHeader>
          <CardTitle>Hour by hour</CardTitle>
          <CardDescription>
            Every forecast point with change from the previous hour and a
            visual load bar. Peak and lowest hours are highlighted.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)] border-b border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
                  <th className="py-2 px-4 font-medium">Time</th>
                  <th className="py-2 px-3 font-medium">Period</th>
                  <th className="py-2 px-3 font-medium text-right">Demand</th>
                  <th className="py-2 px-3 font-medium text-right">Change</th>
                  <th className="py-2 px-4 font-medium w-[30%]">Load</th>
                </tr>
              </thead>
              <tbody>
                {tableRows.map((r) => {
                  const meta = PERIOD_META[r.period];
                  const deltaColor =
                    r.delta === null
                      ? ""
                      : r.delta > 0
                      ? "text-amber-600 dark:text-amber-400"
                      : r.delta < 0
                      ? "text-emerald-600 dark:text-emerald-400"
                      : "text-[color:var(--color-neutral-500)]";
                  const rowHighlight = r.isPeak
                    ? "bg-amber-500/5"
                    : r.isLow
                    ? "bg-emerald-500/5"
                    : "";
                  return (
                    <tr
                      key={r.iso}
                      className={`border-b border-[color:var(--color-neutral-100)] dark:border-[color:var(--color-neutral-900)] ${rowHighlight}`}
                    >
                      <td className="py-2 px-4">
                        <div className="font-medium">
                          {formatTimeOnly(r.iso)}
                        </div>
                        <div className="text-xs text-[color:var(--color-neutral-500)]">
                          {new Date(r.iso).toLocaleDateString(undefined, {
                            weekday: "short",
                            month: "short",
                            day: "numeric",
                          })}
                        </div>
                      </td>
                      <td className="py-2 px-3">
                        <span className="inline-flex items-center gap-1.5 text-xs text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                          {meta.icon}
                          {r.period}
                        </span>
                      </td>
                      <td className="py-2 px-3 text-right tabular-nums">
                        <span className="font-semibold">
                          {formatMW(r.value)}
                        </span>
                        {r.isPeak && (
                          <span className="ml-2 inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-600 dark:text-amber-400">
                            Peak
                          </span>
                        )}
                        {r.isLow && (
                          <span className="ml-2 inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                            Low
                          </span>
                        )}
                      </td>
                      <td
                        className={`py-2 px-3 text-right tabular-nums ${deltaColor}`}
                      >
                        {r.delta === null
                          ? "-"
                          : `${r.delta >= 0 ? "+" : ""}${Math.round(
                              r.delta,
                            ).toLocaleString()} MW`}
                      </td>
                      <td className="py-2 px-4">
                        <div className="h-2 w-full rounded-full bg-[color:var(--color-neutral-100)] dark:bg-[color:var(--color-neutral-800)] overflow-hidden">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-sky-500 to-blue-600"
                            style={{
                              width: `${Math.max(5, r.pct * 100)}%`,
                            }}
                          />
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}


type Accent = "amber" | "emerald" | "blue" | "neutral";


function StatTile({
  label,
  value,
  sub,
  accent,
  icon,
}: {
  label: string;
  value: string;
  sub: string;
  accent: Accent;
  icon?: React.ReactNode;
}) {
  const ring =
    accent === "amber"
      ? "border-l-4 border-l-amber-500"
      : accent === "emerald"
      ? "border-l-4 border-l-emerald-500"
      : accent === "blue"
      ? "border-l-4 border-l-blue-500"
      : "border-l-4 border-l-[color:var(--color-neutral-300)] dark:border-l-[color:var(--color-neutral-700)]";
  return (
    <div
      className={`rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-4 ${ring} bg-white dark:bg-[color:var(--color-neutral-950)]`}
    >
      <div className="flex items-center gap-2 text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)]">
        {icon}
        <span>{label}</span>
      </div>
      <div className="mt-1 text-xl font-semibold">{value}</div>
      <div className="mt-0.5 text-xs text-[color:var(--color-neutral-500)]">
        {sub}
      </div>
    </div>
  );
}
