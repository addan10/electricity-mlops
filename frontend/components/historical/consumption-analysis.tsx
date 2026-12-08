"use client";

import * as React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  BarChart3,
  DollarSign,
  TrendingDown,
  TrendingUp,
} from "lucide-react";

import {
  Alert,
  AlertDescription,
  AlertTitle,
} from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";

import {
  ApiError,
  getRegionHistory,
  listForecasts,
  getForecastById,
} from "@/lib/api";
import type {
  ForecastResponse,
  HistoryPoint,
  HistoryResponse,
} from "@/lib/types";

const DEFAULT_REGION = "columbus";
// Supabase schema / seed may use a different region; the selector picker
// should get driven off /regions in a later pass. For now the admin screen
// uses whatever region is active for the app.

const COST_PER_KWH = 0.16;
// Units: hourly readings land in MW (power). The dashboard shows MW
// throughout - averages for "typical" draw and the max reading as the
// peak. Cost still needs energy, so we sum the hourly MW values (which
// equals MWh because each tick covers one hour) before applying $/kWh.

type PeriodKey = "today" | "week" | "month" | "custom";

interface PeriodDef {
  key: PeriodKey;
  label: string;
  limit: number;
  days: number;
}

const PERIODS: PeriodDef[] = [
  { key: "today", label: "Today", limit: 24, days: 1 },
  { key: "week", label: "This Week", limit: 168, days: 7 },
  { key: "month", label: "This Month", limit: 720, days: 30 },
  { key: "custom", label: "Custom", limit: 720, days: 30 },
];

export function ConsumptionAnalysis() {
  const [period, setPeriod] = React.useState<PeriodKey>("today");
  const [customStart, setCustomStart] = React.useState<string>("");
  const [customEnd, setCustomEnd] = React.useState<string>("");

  const [actual, setActual] = React.useState<HistoryResponse | null>(null);
  const [prevPeriod, setPrevPeriod] = React.useState<HistoryResponse | null>(
    null,
  );
  const [forecast, setForecast] = React.useState<ForecastResponse | null>(null);
  const [daily, setDaily] = React.useState<HistoryResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const currentDef =
    PERIODS.find((p) => p.key === period) ?? PERIODS[0];

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const hourlyParams: Parameters<typeof getRegionHistory>[1] = {
          resolution: "hour",
        };
        if (period === "custom" && customStart && customEnd) {
          hourlyParams.start = customStart;
          hourlyParams.end = customEnd;
        } else {
          hourlyParams.limit = currentDef.limit;
        }

        const [actualRes, prevRes, dailyRes, forecastListRes] =
          await Promise.all([
            getRegionHistory(DEFAULT_REGION, hourlyParams),
            // Previous equivalent window at hourly resolution, used only
            // to compute the +/- vs prev period figure.
            getRegionHistory(DEFAULT_REGION, {
              resolution: "hour",
              limit: currentDef.limit * 2,
            }),
            // Enough daily rows to show 6 monthly bars + YoY comparison.
            getRegionHistory(DEFAULT_REGION, {
              resolution: "day",
              limit: 420,
            }),
            // Latest forecast payload for the predicted line on the
            // Daily Consumption Pattern chart.
            listForecasts({ region: DEFAULT_REGION, limit: 1 }).catch(
              () => null,
            ),
          ]);

        if (cancelled) return;
        setActual(actualRes);
        setPrevPeriod(prevRes);
        setDaily(dailyRes);

        const forecastId = forecastListRes?.items?.[0]?.id;
        if (forecastId) {
          try {
            const full = await getForecastById(forecastId);
            if (!cancelled) setForecast(full);
          } catch {
            // Predicted line is optional; the chart still renders without it.
          }
        } else {
          setForecast(null);
        }
      } catch (e) {
        if (!cancelled) {
          setError(
            e instanceof ApiError
              ? e.message
              : "Could not load consumption data.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [period, customStart, customEnd, currentDef.limit]);

  if (loading && !actual) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24 w-full" />
        <div className="grid gap-4 sm:grid-cols-3">
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <Alert variant="destructive">
        <AlertTitle>Could not load consumption analysis</AlertTitle>
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }

  const stats = computeStats(actual, prevPeriod, currentDef);
  const dailySeries = buildDailyChartSeries(daily, forecast);
  const todBuckets = computeTimeOfDay(actual);
  const monthly = computeMonthlyBars(daily);
  const yoy = computeYearOverYear(daily);

  return (
    <div className="space-y-6">
      {/* Period selector */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
            Pick a window. Cost is estimated at ${COST_PER_KWH.toFixed(2)}/kWh.
          </p>
        </div>
        <div className="inline-flex rounded-md border border-[color:var(--color-neutral-200)] bg-white p-1 text-sm dark:border-[color:var(--color-neutral-800)] dark:bg-[color:var(--color-neutral-900)]">
          {PERIODS.map((p) => (
            <button
              key={p.key}
              onClick={() => setPeriod(p.key)}
              className={
                p.key === period
                  ? "rounded-md bg-[color:var(--color-success-500)]/15 px-3 py-1.5 font-medium text-[color:var(--color-success-500)]"
                  : "rounded-md px-3 py-1.5 text-[color:var(--color-neutral-600)] hover:bg-[color:var(--color-neutral-100)] dark:text-[color:var(--color-neutral-400)] dark:hover:bg-[color:var(--color-neutral-800)]"
              }
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {period === "custom" && (
        <Card>
          <CardContent className="flex flex-wrap items-end gap-3 pt-5">
            <div className="space-y-1">
              <label className="text-xs font-medium text-[color:var(--color-neutral-500)]">
                Start (UTC)
              </label>
              <Input
                type="date"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[color:var(--color-neutral-500)]">
                End (UTC)
              </label>
              <Input
                type="date"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
              />
            </div>
            <p className="text-xs text-[color:var(--color-neutral-500)]">
              Leave both empty to fall back to the last 30 days.
            </p>
          </CardContent>
        </Card>
      )}

      {/* KPI row */}
      <div className="grid gap-4 md:grid-cols-3">
        <KpiTile
          label="Peak Demand"
          value={formatMW(stats.peakMw)}
          icon={<Activity className="h-4 w-4" />}
          sub={
            stats.deltaPct === null
              ? "no prior period to compare"
              : `${stats.deltaPct > 0 ? "+" : ""}${stats.deltaPct.toFixed(
                  1,
                )}% avg vs prev period`
          }
          subTone={
            stats.deltaPct === null
              ? "muted"
              : stats.deltaPct > 0.5
                ? "warn"
                : stats.deltaPct < -0.5
                  ? "good"
                  : "muted"
          }
        />
        <KpiTile
          label="Average Demand"
          value={formatMW(stats.avgMw)}
          icon={<BarChart3 className="h-4 w-4" />}
          sub="mean power across the window"
          subTone="muted"
        />
        <KpiTile
          label="Estimated Cost"
          value={formatUsd(stats.estCostUsd)}
          icon={<DollarSign className="h-4 w-4" />}
          sub={`based on $${COST_PER_KWH.toFixed(2)}/kWh`}
          subTone="muted"
        />
      </div>

      {/* Daily consumption pattern */}
      <Card>
        <CardHeader>
          <CardTitle>Daily Consumption Pattern</CardTitle>
          <CardDescription>
            Mean demand per day over the last {DAILY_TREND_DAYS} days, with
            the most recent published forecast extending past the final
            observation. This window is fixed so the trend stays readable
            regardless of the period picked above.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {dailySeries.length < 2 ? (
            <p className="py-12 text-center text-sm text-[color:var(--color-neutral-500)]">
              Not enough daily history yet for a trend line.
            </p>
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={dailySeries}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="rgba(148,163,184,0.2)"
                  />
                  <XAxis
                    dataKey="day"
                    tickFormatter={(d) => (typeof d === "string" ? d.slice(5) : "")}
                    stroke="currentColor"
                    tick={{ fontSize: 11 }}
                  />
                  <YAxis
                    stroke="currentColor"
                    tick={{ fontSize: 11 }}
                    width={60}
                    label={{
                      value: "MW",
                      angle: -90,
                      position: "insideLeft",
                      offset: 10,
                      style: { fontSize: 11, fill: "currentColor" },
                    }}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "rgba(15,23,42,0.95)",
                      border: "none",
                      borderRadius: 6,
                      color: "#fff",
                      fontSize: 12,
                    }}
                    formatter={(value: number, name: string) => [
                      `${formatMW(value)} (avg)`,
                      name,
                    ]}
                  />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line
                    type="monotone"
                    dataKey="actual"
                    name="Actual Consumption"
                    stroke="rgb(75, 85, 99)"
                    strokeWidth={2}
                    dot={{ r: 2.5 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="predicted"
                    name="Predicted Consumption"
                    stroke="var(--color-success-500)"
                    strokeWidth={2}
                    strokeDasharray="5 5"
                    dot={{ r: 2.5 }}
                    connectNulls
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Time of day breakdown */}
      <Card>
        <CardHeader>
          <CardTitle>Consumption Breakdown by Time of Day</CardTitle>
          <CardDescription>
            Share of total energy used in each window of the day across the
            selected period.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-3">
          {todBuckets.map((b) => (
            <TodBar
              key={b.label}
              label={b.label}
              pct={b.pct}
              mw={b.mw}
              tone={b.tone}
            />
          ))}
        </CardContent>
      </Card>

      {/* Historical comparison */}
      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>Monthly Average Demand (last 6 months)</CardTitle>
            <CardDescription>
              Mean power draw per month, rolled up from daily readings.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {monthly.length === 0 ? (
              <p className="py-12 text-center text-sm text-[color:var(--color-neutral-500)]">
                Not enough history for a monthly roll-up yet.
              </p>
            ) : (
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={monthly}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="rgba(148,163,184,0.2)"
                    />
                    <XAxis
                      dataKey="monthLabel"
                      stroke="currentColor"
                      tick={{ fontSize: 11 }}
                    />
                    <YAxis
                      stroke="currentColor"
                      tick={{ fontSize: 11 }}
                      width={60}
                      label={{
                        value: "MW",
                        angle: -90,
                        position: "insideLeft",
                        offset: 10,
                        style: { fontSize: 11, fill: "currentColor" },
                      }}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "rgba(15,23,42,0.95)",
                        border: "none",
                        borderRadius: 6,
                        color: "#fff",
                        fontSize: 12,
                      }}
                      formatter={(v: number) => [`${formatMW(v)} (avg)`, "Mean"]}
                    />
                    <Bar
                      dataKey="mw"
                      fill="var(--color-success-500)"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Year over Year</CardTitle>
            <CardDescription>
              This month against the same calendar month last year.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {yoy ? (
              <YoyPanel yoy={yoy} />
            ) : (
              <p className="py-8 text-center text-sm text-[color:var(--color-neutral-500)]">
                Need at least 13 months of history to compare.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

// -------------------------------------------------------------- UI bits --

function KpiTile({
  label,
  value,
  icon,
  sub,
  subTone = "muted",
}: {
  label: string;
  value: string;
  icon: React.ReactNode;
  sub: string;
  subTone?: "good" | "warn" | "muted";
}) {
  const subColor =
    subTone === "good"
      ? "text-[color:var(--color-success-500)]"
      : subTone === "warn"
        ? "text-[color:var(--color-warn-500)]"
        : "text-[color:var(--color-neutral-500)]";
  return (
    <div className="flex items-start justify-between rounded-lg border border-[color:var(--color-neutral-200)] bg-white p-5 shadow-sm dark:border-[color:var(--color-neutral-800)] dark:bg-[color:var(--color-neutral-900)]">
      <div>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          {label}
        </p>
        <p className="mt-2 text-3xl font-bold tracking-tight leading-none">
          {value}
        </p>
        <p className={`mt-3 text-xs ${subColor}`}>{sub}</p>
      </div>
      <span className="inline-flex h-9 w-9 items-center justify-center rounded-md bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)]">
        {icon}
      </span>
    </div>
  );
}

function TodBar({
  label,
  pct,
  mw,
  tone,
}: {
  label: string;
  pct: number;
  mw: number;
  tone: "warn" | "neutral" | "success";
}) {
  const barColor =
    tone === "warn"
      ? "bg-[color:var(--color-warn-500)]"
      : tone === "success"
        ? "bg-[color:var(--color-success-500)]"
        : "bg-[color:var(--color-neutral-400)]";
  const textColor =
    tone === "warn"
      ? "text-[color:var(--color-warn-500)]"
      : tone === "success"
        ? "text-[color:var(--color-success-500)]"
        : "text-[color:var(--color-neutral-700)] dark:text-[color:var(--color-neutral-300)]";
  return (
    <div className="rounded-md border border-[color:var(--color-neutral-200)] p-4 dark:border-[color:var(--color-neutral-800)]">
      <p className="text-xs font-medium text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        {label}
      </p>
      <p className={`mt-1 text-2xl font-bold ${textColor}`}>
        {pct.toFixed(0)}%
      </p>
      <div className="mt-3 h-1.5 rounded-full bg-[color:var(--color-neutral-100)] dark:bg-[color:var(--color-neutral-800)]">
        <div
          className={`h-full rounded-full ${barColor}`}
          style={{ width: `${Math.min(100, pct)}%` }}
        />
      </div>
      <p className="mt-2 text-xs text-[color:var(--color-neutral-500)]">
        avg {formatMW(mw)}
      </p>
    </div>
  );
}

function YoyPanel({ yoy }: { yoy: YearOverYear }) {
  const deltaPct = yoy.deltaPct;
  const reduction = deltaPct < 0;
  const Icon = reduction ? TrendingDown : TrendingUp;
  const color = reduction
    ? "text-[color:var(--color-success-500)]"
    : "text-[color:var(--color-warn-500)]";
  const diffMw = Math.abs(yoy.currentMw - yoy.priorMw);
  return (
    <div className="space-y-3">
      <div className="flex items-baseline justify-between">
        <span className="text-xs text-[color:var(--color-neutral-500)]">
          This month (avg)
        </span>
        <span className="text-lg font-semibold">
          {formatMW(yoy.currentMw)}
        </span>
      </div>
      <div className="flex items-baseline justify-between">
        <span className="text-xs text-[color:var(--color-neutral-500)]">
          Last year (avg)
        </span>
        <span className="text-lg">{formatMW(yoy.priorMw)}</span>
      </div>
      <div className="rounded-md bg-[color:var(--color-neutral-100)] p-3 dark:bg-[color:var(--color-neutral-800)]">
        <p className={`flex items-center gap-1.5 text-sm font-semibold ${color}`}>
          <Icon className="h-4 w-4" />
          {Math.abs(deltaPct).toFixed(1)}% {reduction ? "Reduction" : "Increase"}
        </p>
        <p className="mt-1 text-xs text-[color:var(--color-neutral-500)]">
          Average demand is{" "}
          {reduction ? "down" : "up"} about {formatMW(diffMw)} vs. the same
          month last year.
        </p>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- math --

interface Stats {
  avgMw: number;
  peakMw: number;
  estCostUsd: number;
  deltaPct: number | null;
}

interface TodBucket {
  label: string;
  pct: number;
  mw: number;
  tone: "warn" | "neutral" | "success";
}

interface YearOverYear {
  currentMw: number;
  priorMw: number;
  deltaPct: number;
}

function sumMW(points: HistoryPoint[]): number {
  let s = 0;
  for (const p of points) s += p.demand_mw;
  return s;
}

function avgMW(points: HistoryPoint[]): number {
  if (points.length === 0) return 0;
  return sumMW(points) / points.length;
}

function peakMW(points: HistoryPoint[]): number {
  let peak = 0;
  for (const p of points) if (p.demand_mw > peak) peak = p.demand_mw;
  return peak;
}

function computeStats(
  actual: HistoryResponse | null,
  prev: HistoryResponse | null,
  def: PeriodDef,
): Stats {
  const avgMw = actual ? avgMW(actual.items) : 0;
  const peakMw = actual ? peakMW(actual.items) : 0;

  // Cost is $/kWh so we still need energy. Each hourly reading in MW
  // integrated over 1 hour = MWh.
  const totalMwh = actual ? sumMW(actual.items) : 0;
  const estCostUsd = totalMwh * 1000 * COST_PER_KWH;

  // "vs prev period" compares average MW: rows [limit .. 2*limit) of
  // prevPeriod form the older equivalent window.
  let deltaPct: number | null = null;
  if (prev && prev.items.length >= def.limit * 2) {
    const priorSlice = prev.items.slice(0, def.limit);
    const priorAvg = avgMW(priorSlice);
    if (priorAvg > 0) {
      deltaPct = ((avgMw - priorAvg) / priorAvg) * 100;
    }
  }

  return { avgMw, peakMw, estCostUsd, deltaPct };
}

const DAILY_TREND_DAYS = 30;

function buildDailyChartSeries(
  daily: HistoryResponse | null,
  forecast: ForecastResponse | null,
  windowDays: number = DAILY_TREND_DAYS,
): Array<{ day: string; actual: number | null; predicted: number | null }> {
  type Agg = { actualSum: number; actualN: number; predSum: number; predN: number };
  const blank = (): Agg => ({ actualSum: 0, actualN: 0, predSum: 0, predN: 0 });
  const byDay = new Map<string, Agg>();

  // Actuals come from the DAY-resolution response, not the period-scoped
  // hourly one. Picking "Today" used to leave this chart with a single
  // point, which renders as an empty box.
  if (daily) {
    for (const p of daily.items) {
      const day = p.timestamp_utc.slice(0, 10);
      const row = byDay.get(day) ?? blank();
      row.actualSum += p.demand_mw;
      row.actualN += 1;
      byDay.set(day, row);
    }
  }

  // Keep only the trailing window so the line stays legible; a 400-day
  // series squeezed into this card is an unreadable smear.
  const actualDays = Array.from(byDay.keys()).sort();
  const kept = new Set(actualDays.slice(-windowDays));
  for (const day of actualDays) {
    if (!kept.has(day)) byDay.delete(day);
  }

  // The forecast tail extends past the last observed day, so add its
  // days even though they have no actual.
  if (forecast) {
    for (const f of forecast.forecast ?? []) {
      const day = f.timestamp_utc.slice(0, 10);
      const row = byDay.get(day) ?? blank();
      row.predSum += f.predicted_demand_mw;
      row.predN += 1;
      byDay.set(day, row);
    }
  }

  const days = Array.from(byDay.keys()).sort();
  return days.map((day) => {
    const row = byDay.get(day)!;
    return {
      day,
      actual: row.actualN > 0 ? +(row.actualSum / row.actualN).toFixed(2) : null,
      predicted: row.predN > 0 ? +(row.predSum / row.predN).toFixed(2) : null,
    };
  });
}

function computeTimeOfDay(actual: HistoryResponse | null): TodBucket[] {
  const base: TodBucket[] = [
    { label: "Morning (6AM-12PM)", pct: 0, mw: 0, tone: "warn" },
    { label: "Afternoon (12PM-6PM)", pct: 0, mw: 0, tone: "neutral" },
    { label: "Evening (6PM-12AM)", pct: 0, mw: 0, tone: "success" },
  ];
  if (!actual || actual.items.length === 0) return base;

  const bucket = (sum = 0, n = 0) => ({ sum, n });
  const bins = { morning: bucket(), afternoon: bucket(), evening: bucket(), other: bucket() };

  for (const p of actual.items) {
    const h = new Date(p.timestamp_utc).getUTCHours();
    const target =
      h >= 6 && h < 12
        ? bins.morning
        : h >= 12 && h < 18
          ? bins.afternoon
          : h >= 18 && h < 24
            ? bins.evening
            : bins.other;
    target.sum += p.demand_mw;
    target.n += 1;
  }

  // Share-of-total uses energy (sum), so a window with more hours in it
  // carries proportionally more weight - matches what the original design
  // showed (Morning 32%, Afternoon 28%, Evening 35%).
  const totalSum =
    bins.morning.sum + bins.afternoon.sum + bins.evening.sum + bins.other.sum;
  if (totalSum <= 0) return base;

  const toAvg = (b: { sum: number; n: number }) => (b.n > 0 ? b.sum / b.n : 0);

  base[0].mw = toAvg(bins.morning);
  base[0].pct = (bins.morning.sum / totalSum) * 100;
  base[1].mw = toAvg(bins.afternoon);
  base[1].pct = (bins.afternoon.sum / totalSum) * 100;
  base[2].mw = toAvg(bins.evening);
  base[2].pct = (bins.evening.sum / totalSum) * 100;
  return base;
}

interface MonthlyRow {
  monthLabel: string; // e.g. "Oct"
  monthKey: string; // e.g. "2024-10"
  mw: number;
}

function computeMonthlyBars(daily: HistoryResponse | null): MonthlyRow[] {
  if (!daily || daily.items.length === 0) return [];

  const byMonth = new Map<string, { sum: number; n: number }>();
  for (const p of daily.items) {
    const key = p.timestamp_utc.slice(0, 7); // YYYY-MM
    const row = byMonth.get(key) ?? { sum: 0, n: 0 };
    row.sum += p.demand_mw;
    row.n += 1;
    byMonth.set(key, row);
  }

  const monthLabels = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];

  const sorted = Array.from(byMonth.keys()).sort();
  const last6 = sorted.slice(-6);

  return last6.map((key) => {
    const monthIdx = Number(key.slice(5, 7)) - 1;
    const row = byMonth.get(key)!;
    const avg = row.n > 0 ? row.sum / row.n : 0;
    return {
      monthKey: key,
      monthLabel: monthLabels[monthIdx] ?? key,
      mw: +avg.toFixed(2),
    };
  });
}

function computeYearOverYear(
  daily: HistoryResponse | null,
): YearOverYear | null {
  if (!daily || daily.items.length === 0) return null;

  const byMonth = new Map<string, { sum: number; n: number }>();
  for (const p of daily.items) {
    const key = p.timestamp_utc.slice(0, 7);
    const row = byMonth.get(key) ?? { sum: 0, n: 0 };
    row.sum += p.demand_mw;
    row.n += 1;
    byMonth.set(key, row);
  }

  const sortedKeys = Array.from(byMonth.keys()).sort();
  if (sortedKeys.length === 0) return null;
  const latestKey = sortedKeys[sortedKeys.length - 1];

  // Year-ago key: same month, year - 1.
  const [yStr, mStr] = latestKey.split("-");
  const priorYear = Number(yStr) - 1;
  const priorKey = `${priorYear}-${mStr}`;
  const prior = byMonth.get(priorKey);
  if (!prior || prior.n === 0) return null;

  const current = byMonth.get(latestKey)!;
  const currentMw = current.sum / current.n;
  const priorMw = prior.sum / prior.n;
  if (priorMw === 0) return null;
  const deltaPct = ((currentMw - priorMw) / priorMw) * 100;
  return { currentMw, priorMw, deltaPct };
}

// -------------------------------------------------------- formatters --

function formatMW(mw: number): string {
  if (!Number.isFinite(mw)) return "0 MW";
  if (Math.abs(mw) >= 1000) {
    return `${(mw / 1000).toFixed(2)} GW`;
  }
  return `${mw.toFixed(2)} MW`;
}

function formatUsd(v: number): string {
  if (!Number.isFinite(v)) return "$0";
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(2)}M`;
  if (v >= 1_000) return `$${(v / 1_000).toFixed(2)}k`;
  return `$${v.toFixed(2)}`;
}
