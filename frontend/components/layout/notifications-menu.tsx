"use client";

import * as React from "react";
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  Clock,
  Database,
  PlayCircle,
} from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";

import {
  ApiError,
  adminSystem,
  listForecasts,
} from "@/lib/api";
import type { ForecastSummary, SystemInfoResponse } from "@/lib/types";
import { useAuth } from "@/components/auth/auth-provider";

const EMAIL_ALERTS_KEY = "eforecast.notifications.emailAlerts";

interface HealthLine {
  label: string;
  ok: boolean;
  detail: string;
}

export function NotificationsMenu() {
  const { user } = useAuth();
  const [open, setOpen] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [forecasts, setForecasts] = React.useState<ForecastSummary[]>([]);
  const [health, setHealth] = React.useState<SystemInfoResponse | null>(null);
  const [emailAlerts, setEmailAlerts] = React.useState(false);
  const [lastSeenAt, setLastSeenAt] = React.useState<string | null>(null);

  React.useEffect(() => {
    try {
      const stored = localStorage.getItem(EMAIL_ALERTS_KEY);
      if (stored === "1") setEmailAlerts(true);
      setLastSeenAt(localStorage.getItem("eforecast.notifications.lastSeen"));
    } catch {
      // private browsing: fall back to default
    }
  }, []);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // Pull only the newest 5 forecast runs the user can see.
      const [f, s] = await Promise.all([
        listForecasts({ limit: 5 }).catch(() => null),
        user?.role === "admin"
          ? adminSystem().catch(() => null)
          : Promise.resolve(null),
      ]);
      if (f) setForecasts(f.items);
      if (s) setHealth(s);
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message
          : "Notifications are temporarily unavailable.",
      );
    } finally {
      setLoading(false);
    }
  }, [user?.role]);

  React.useEffect(() => {
    if (open) {
      void load();
    }
  }, [open, load]);

  function toggleEmailAlerts() {
    setEmailAlerts((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(EMAIL_ALERTS_KEY, next ? "1" : "0");
      } catch {
        // ignored
      }
      return next;
    });
  }

  function markAllRead() {
    const now = new Date().toISOString();
    setLastSeenAt(now);
    try {
      localStorage.setItem("eforecast.notifications.lastSeen", now);
    } catch {
      // ignored
    }
  }

  // Count unread forecast events relative to the last "mark all read" click.
  const unreadCount = React.useMemo(() => {
    if (!lastSeenAt) return forecasts.length;
    const t = new Date(lastSeenAt).getTime();
    return forecasts.filter((f) => new Date(f.created_at).getTime() > t).length;
  }, [forecasts, lastSeenAt]);

  const healthLines: HealthLine[] = React.useMemo(() => {
    if (!health) return [];
    return [
      {
        label: "Forecast model",
        ok: health.model_loaded,
        detail: health.model_loaded ? "loaded" : "not loaded",
      },
      {
        label: "Database",
        ok: health.mongo_connected,
        detail: health.mongo_connected ? "connected" : "offline",
      },
      {
        label: "Data files",
        ok: health.data_reachable,
        detail: health.data_reachable ? "reachable" : "missing",
      },
    ];
  }, [health]);

  const healthAlerts = healthLines.filter((h) => !h.ok);

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label="Notifications"
          className="relative h-9 w-9 inline-flex items-center justify-center rounded-md text-[color:var(--color-neutral-600)] hover:bg-[color:var(--color-neutral-100)] dark:text-[color:var(--color-neutral-400)] dark:hover:bg-[color:var(--color-neutral-800)]"
        >
          <Bell className="h-5 w-5" aria-hidden />
          {(unreadCount > 0 || healthAlerts.length > 0) && (
            <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[color:var(--color-danger-500)] ring-2 ring-white dark:ring-[color:var(--color-neutral-900)]" />
          )}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        sideOffset={8}
        className="w-80 p-0 overflow-hidden"
      >
        <div className="px-4 py-3 border-b border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
          <div className="flex items-center justify-between">
            <p className="text-sm font-semibold">Notifications</p>
            <button
              type="button"
              onClick={markAllRead}
              className="text-xs text-[color:var(--color-brand-500)] hover:underline"
            >
              Mark all read
            </button>
          </div>
          <p className="mt-0.5 text-xs text-[color:var(--color-neutral-500)]">
            Recent runs and system health.
          </p>
        </div>

        <div className="max-h-96 overflow-y-auto divide-y divide-[color:var(--color-neutral-200)] dark:divide-[color:var(--color-neutral-800)]">
          {loading && (
            <div className="p-3 space-y-2">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-4 w-2/3" />
            </div>
          )}

          {!loading && error && (
            <div className="p-4 text-sm text-[color:var(--color-neutral-500)]">
              {error}
            </div>
          )}

          {!loading && !error && healthAlerts.length > 0 && (
            <div className="p-3 space-y-2">
              {healthAlerts.map((h) => (
                <NotificationRow
                  key={h.label}
                  icon={AlertTriangle}
                  tone="danger"
                  title={`${h.label} · ${h.detail}`}
                  subtitle="System readiness problem"
                />
              ))}
            </div>
          )}

          {!loading && !error && health && healthAlerts.length === 0 && (
            <div className="p-3">
              <NotificationRow
                icon={CheckCircle2}
                tone="success"
                title="All systems healthy"
                subtitle={`Model loaded · DB ${health.mongo_connected ? "connected" : "offline"}`}
              />
            </div>
          )}

          {!loading && !error && forecasts.length > 0 && (
            <div className="p-3 space-y-2">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-[color:var(--color-neutral-500)] px-1">
                Recent forecast runs
              </p>
              {forecasts.map((f) => (
                <NotificationRow
                  key={f.id}
                  icon={PlayCircle}
                  tone="brand"
                  title={`Forecast for ${cap(f.region)} · ${f.horizon_hours}h`}
                  subtitle={new Date(f.created_at).toLocaleString()}
                  highlight={
                    !!lastSeenAt &&
                    new Date(f.created_at).getTime() >
                      new Date(lastSeenAt).getTime()
                  }
                />
              ))}
            </div>
          )}

          {!loading && !error && forecasts.length === 0 && !healthAlerts.length && (
            <div className="p-4 text-center text-xs text-[color:var(--color-neutral-500)]">
              <Clock className="h-5 w-5 mx-auto mb-2 opacity-50" />
              No activity yet. Run a forecast to see it listed here.
            </div>
          )}
        </div>

        <div className="border-t border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-3 space-y-3">
          <label className="flex items-start gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={emailAlerts}
              onChange={toggleEmailAlerts}
              className="mt-0.5 h-4 w-4 accent-[color:var(--color-brand-500)]"
            />
            <span className="text-xs text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
              Email me when a forecast run flags a high-demand peak. Preference
              stored locally - the sender is wired in the next backend task.
            </span>
          </label>
          <div className="flex items-center justify-between text-[10px] text-[color:var(--color-neutral-500)]">
            <span className="inline-flex items-center gap-1">
              <Database className="h-3 w-3" />
              Live from the API
            </span>
            {lastSeenAt && (
              <span>Last cleared {new Date(lastSeenAt).toLocaleTimeString()}</span>
            )}
          </div>
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function NotificationRow({
  icon: Icon,
  tone,
  title,
  subtitle,
  highlight,
}: {
  icon: React.ComponentType<{ className?: string }>;
  tone: "brand" | "success" | "danger";
  title: string;
  subtitle: string;
  highlight?: boolean;
}) {
  const toneClass =
    tone === "success"
      ? "text-[color:var(--color-success-500)] bg-[color:var(--color-success-500)]/10"
      : tone === "danger"
        ? "text-[color:var(--color-danger-500)] bg-[color:var(--color-danger-500)]/10"
        : "text-[color:var(--color-brand-500)] bg-[color:var(--color-brand-500)]/10";
  return (
    <div
      className={`flex items-start gap-3 p-2 rounded-md ${highlight ? "bg-[color:var(--color-neutral-50)] dark:bg-[color:var(--color-neutral-800)]/60" : ""}`}
    >
      <span
        className={`shrink-0 h-8 w-8 inline-flex items-center justify-center rounded-md ${toneClass}`}
      >
        <Icon className="h-4 w-4" />
      </span>
      <div className="min-w-0">
        <p className="text-sm font-medium truncate">{title}</p>
        <p className="mt-0.5 text-xs text-[color:var(--color-neutral-500)] truncate">
          {subtitle}
        </p>
      </div>
    </div>
  );
}

function cap(s: string): string {
  return s.length === 0 ? s : s.charAt(0).toUpperCase() + s.slice(1);
}
