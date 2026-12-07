"use client";

import * as React from "react";
import {
  Activity,
  BarChart3,
  Clock,
  FileText,
  TrendingUp,
  User as UserIcon,
  Users as UsersIcon,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";

import {
  ApiError,
  adminAnalytics,
  type AdminAnalyticsResponse,
} from "@/lib/api";

export function AdminAnalytics() {
  const [data, setData] = React.useState<AdminAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const r = await adminAnalytics();
        if (!cancelled) setData(r);
      } catch (e) {
        if (!cancelled) {
          setError(
            e instanceof ApiError ? e.message : "Could not load analytics.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <Alert variant="destructive">
        <AlertTitle>Could not load analytics</AlertTitle>
        <AlertDescription>
          {error ?? "Analytics are temporarily unavailable."}
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <div className="space-y-6">
      {/* Headline numbers */}
      <section className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <HeadlineCard
          icon={UsersIcon}
          label="Users"
          value={data.totals.users}
          hint={`${data.totals.active_users} active · ${data.totals.admins} admin${data.totals.admins === 1 ? "" : "s"}`}
          accent="brand"
        />
        <HeadlineCard
          icon={Activity}
          label="Active sessions"
          value={data.totals.sessions_active}
          hint="not revoked, not expired"
          accent="success"
        />
        <HeadlineCard
          icon={FileText}
          label="Forecasts (total)"
          value={data.totals.forecasts_total}
          hint={`${data.totals.forecasts_last_24h} in last 24h`}
          accent="brand"
        />
        <HeadlineCard
          icon={TrendingUp}
          label="Last 7 days"
          value={data.totals.forecasts_last_7d}
          hint="forecast runs"
          accent="warn"
        />
      </section>

      {/* Time series + region mix */}
      <section className="grid gap-4 grid-cols-1 lg:grid-cols-5">
        <Panel className="lg:col-span-3" title="Forecast activity (last 14 days)">
          <TimeSeriesChart
            points={data.forecasts_last_14_days}
          />
        </Panel>
        <Panel className="lg:col-span-2" title="Forecasts by region">
          <RegionBarChart points={data.forecasts_by_region} />
        </Panel>
      </section>

      {/* Users by status + Recent events */}
      <section className="grid gap-4 grid-cols-1 lg:grid-cols-5">
        <Panel className="lg:col-span-2" title="Users by status">
          <StatusList items={data.users_by_status} total={data.totals.users} />
        </Panel>
        <Panel className="lg:col-span-3" title="Recent activity">
          <RecentEvents items={data.recent_events} />
        </Panel>
      </section>

      {/* Customer activity */}
      <Panel title="Customer activity">
        <CustomerActivityTable items={data.customer_activity} />
      </Panel>

      <p className="text-xs text-[color:var(--color-neutral-500)]">
        Generated {new Date(data.generated_at).toLocaleString()}
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Pieces
// ---------------------------------------------------------------------------

function HeadlineCard({
  icon: Icon,
  label,
  value,
  hint,
  accent,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: number;
  hint: string;
  accent: "brand" | "success" | "warn";
}) {
  const ACCENT: Record<string, string> = {
    brand:
      "border-l-[color:var(--color-brand-500)] text-[color:var(--color-brand-500)]",
    success:
      "border-l-[color:var(--color-success-500)] text-[color:var(--color-success-500)]",
    warn:
      "border-l-[color:var(--color-warn-500)] text-[color:var(--color-warn-500)]",
  };
  const [border, iconColor] = ACCENT[accent].split(" ");
  return (
    <div
      className={`bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] border-l-4 ${border} p-5`}
    >
      <div className="flex items-center justify-between">
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          {label}
        </p>
        <Icon className={`h-5 w-5 ${iconColor}`} />
      </div>
      <p className="mt-2 text-3xl font-bold tracking-tight leading-none tabular-nums">
        {value.toLocaleString()}
      </p>
      <p className="mt-2 text-xs text-[color:var(--color-neutral-500)]">
        {hint}
      </p>
    </div>
  );
}

function Panel({
  title,
  children,
  className,
}: {
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-5 ${className ?? ""}`}
    >
      <h3 className="text-sm font-semibold text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        {title}
      </h3>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function TimeSeriesChart({
  points,
}: {
  points: Array<{ day: string; count: number }>;
}) {
  if (points.length === 0) {
    return <EmptyChart label="No forecast activity in the last 14 days." />;
  }
  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={points}>
          <defs>
            <linearGradient id="fillCount" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#2563eb" stopOpacity={0.5} />
              <stop offset="95%" stopColor="#2563eb" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
          <XAxis
            dataKey="day"
            tickFormatter={(d) => d.slice(5)}
            stroke="currentColor"
            tick={{ fontSize: 11 }}
          />
          <YAxis
            allowDecimals={false}
            stroke="currentColor"
            tick={{ fontSize: 11 }}
            width={30}
          />
          <Tooltip
            contentStyle={{
              background: "var(--color-neutral-900)",
              border: "1px solid rgba(148,163,184,0.3)",
              borderRadius: 8,
              color: "white",
              fontSize: 12,
            }}
          />
          <Area
            type="monotone"
            dataKey="count"
            stroke="#2563eb"
            strokeWidth={2}
            fill="url(#fillCount)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function RegionBarChart({
  points,
}: {
  points: Array<{ region: string; count: number }>;
}) {
  if (points.length === 0) {
    return <EmptyChart label="No forecasts have been saved yet." />;
  }
  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={points} layout="vertical" margin={{ left: 10 }}>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="rgba(148,163,184,0.2)"
            horizontal={false}
          />
          <XAxis
            type="number"
            allowDecimals={false}
            stroke="currentColor"
            tick={{ fontSize: 11 }}
          />
          <YAxis
            dataKey="region"
            type="category"
            stroke="currentColor"
            tick={{ fontSize: 11 }}
            width={80}
          />
          <Tooltip
            contentStyle={{
              background: "var(--color-neutral-900)",
              border: "1px solid rgba(148,163,184,0.3)",
              borderRadius: 8,
              color: "white",
              fontSize: 12,
            }}
          />
          <Bar dataKey="count" fill="#10b981" radius={[0, 4, 4, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function StatusList({
  items,
  total,
}: {
  items: Array<{ status: string; count: number }>;
  total: number;
}) {
  if (items.length === 0 || total === 0) {
    return (
      <EmptyChart label="No users registered yet." icon={UsersIcon} compact />
    );
  }
  const colors: Record<string, string> = {
    active: "bg-[color:var(--color-success-500)]",
    inactive: "bg-[color:var(--color-neutral-400)]",
    suspended: "bg-[color:var(--color-danger-500)]",
    unknown: "bg-[color:var(--color-neutral-500)]",
  };
  return (
    <ul className="space-y-3">
      {items.map((it) => {
        const pct = total > 0 ? Math.round((it.count / total) * 100) : 0;
        return (
          <li key={it.status}>
            <div className="flex items-center justify-between text-sm">
              <span className="capitalize">{it.status}</span>
              <span className="tabular-nums text-[color:var(--color-neutral-500)]">
                {it.count} ({pct}%)
              </span>
            </div>
            <div className="mt-1 h-2 rounded-full bg-[color:var(--color-neutral-100)] dark:bg-[color:var(--color-neutral-800)] overflow-hidden">
              <div
                className={`h-full ${colors[it.status] ?? colors.unknown} transition-all`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function RecentEvents({
  items,
}: {
  items: AdminAnalyticsResponse["recent_events"];
}) {
  if (items.length === 0) {
    return (
      <EmptyChart label="No events in the last window." icon={Clock} compact />
    );
  }
  return (
    <ul className="divide-y divide-[color:var(--color-neutral-200)] dark:divide-[color:var(--color-neutral-800)]">
      {items.map((e, i) => (
        <li key={`${e.timestamp}-${i}`} className="py-3 text-sm">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="truncate">{e.message}</p>
              {e.user_email && (
                <p className="mt-0.5 text-xs text-[color:var(--color-neutral-500)] truncate">
                  {e.user_email}
                </p>
              )}
            </div>
            <time className="shrink-0 text-xs text-[color:var(--color-neutral-500)] tabular-nums">
              {new Date(e.timestamp).toLocaleString()}
            </time>
          </div>
        </li>
      ))}
    </ul>
  );
}

function EmptyChart({
  label,
  icon: Icon = BarChart3,
  compact = false,
}: {
  label: string;
  icon?: React.ComponentType<{ className?: string }>;
  compact?: boolean;
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center text-center text-sm text-[color:var(--color-neutral-500)] ${compact ? "py-6" : "h-64"}`}
    >
      <Icon className="h-6 w-6 opacity-50" />
      <p className="mt-2">{label}</p>
    </div>
  );
}

function CustomerActivityTable({
  items,
}: {
  items: AdminAnalyticsResponse["customer_activity"];
}) {
  if (!items || items.length === 0) {
    return (
      <EmptyChart
        label="No customer runs recorded yet."
        icon={UserIcon}
        compact
      />
    );
  }
  const maxCount = Math.max(...items.map((i) => i.forecast_count), 1);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)] border-b border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
            <th className="py-2 pr-4">Customer</th>
            <th className="py-2 pr-4">Forecasts</th>
            <th className="py-2 pr-4">Regions used</th>
            <th className="py-2 pr-4">Last run</th>
            <th className="py-2">Share of runs</th>
          </tr>
        </thead>
        <tbody>
          {items.map((row) => {
            const pct = (row.forecast_count / maxCount) * 100;
            return (
              <tr
                key={row.user_id}
                className="border-b border-[color:var(--color-neutral-100)] dark:border-[color:var(--color-neutral-800)] last:border-0"
              >
                <td className="py-3 pr-4 font-medium truncate max-w-[220px]">
                  {row.user_email}
                </td>
                <td className="py-3 pr-4 tabular-nums">
                  {row.forecast_count.toLocaleString()}
                </td>
                <td className="py-3 pr-4 text-xs capitalize text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                  {row.regions.length === 0
                    ? "-"
                    : row.regions.slice(0, 4).join(", ") +
                      (row.regions.length > 4 ? ` +${row.regions.length - 4}` : "")}
                </td>
                <td className="py-3 pr-4 text-xs text-[color:var(--color-neutral-500)] tabular-nums">
                  {row.last_run_at
                    ? new Date(row.last_run_at).toLocaleString()
                    : "-"}
                </td>
                <td className="py-3 w-48">
                  <div className="h-2 rounded-full bg-[color:var(--color-neutral-100)] dark:bg-[color:var(--color-neutral-800)] overflow-hidden">
                    <div
                      className="h-full bg-[color:var(--color-brand-500)]"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
