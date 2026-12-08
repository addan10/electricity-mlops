"use client";

import * as React from "react";
import {
  Download,
  FileSpreadsheet,
  FileText,
  RefreshCw,
  Users,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { toast } from "@/components/ui/toast";
import { useAuth } from "@/components/auth/auth-provider";

import {
  ApiError,
  downloadForecastExport,
  getForecastById,
  listForecasts,
  listRegions,
} from "@/lib/api";
import type {
  ForecastResponse,
  ForecastSummary,
  Region,
} from "@/lib/types";

export default function ReportsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [regions, setRegions] = React.useState<Region[]>([]);
  const [regionFilter, setRegionFilter] = React.useState<string>("all");
  const [customerFilter, setCustomerFilter] = React.useState<string>("all");
  const [rows, setRows] = React.useState<ForecastSummary[] | null>(null);
  const [loading, setLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);
  const [downloadingId, setDownloadingId] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const r = await listForecasts(
        regionFilter === "all" ? { limit: 100 } : { region: regionFilter, limit: 100 },
      );
      setRows(r.items);
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message
          : "Could not load forecast history.",
      );
      setRows([]);
    } finally {
      setLoading(false);
    }
  }, [regionFilter]);

  React.useEffect(() => {
    (async () => {
      try {
        const r = await listRegions();
        setRegions(r.items);
      } catch {
        // The filter stays as "all" if regions don't load; not fatal.
      }
    })();
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  // Per-customer rollup. Only meaningful for admins, whose listing spans
  // every user; a normal user's list is already just their own runs.
  const customers = React.useMemo(() => {
    if (!rows) return [];
    const byEmail = new Map<
      string,
      { email: string; count: number; regions: Set<string>; last: string }
    >();
    for (const r of rows) {
      const email = r.user_email ?? "unattributed";
      const entry =
        byEmail.get(email) ??
        { email, count: 0, regions: new Set<string>(), last: r.created_at };
      entry.count += 1;
      if (r.region) entry.regions.add(r.region);
      if (r.created_at > entry.last) entry.last = r.created_at;
      byEmail.set(email, entry);
    }
    return Array.from(byEmail.values()).sort((a, b) => b.count - a.count);
  }, [rows]);

  const visibleRows = React.useMemo(() => {
    if (!rows) return rows;
    if (customerFilter === "all") return rows;
    return rows.filter(
      (r) => (r.user_email ?? "unattributed") === customerFilter,
    );
  }, [rows, customerFilter]);

  async function downloadReport(row: ForecastSummary, fmt: "xlsx" | "csv") {
    setDownloadingId(`${row.id}:${fmt}`);
    try {
      const stamp = row.created_at.replace(/[:.]/g, "-").slice(0, 19);
      const filename = `forecast_${row.region}_${stamp}.${fmt}`;
      // Prefer the server-generated export (Excel-formatted, 2-sheet).
      // Fallback to client-side CSV only if the server endpoint fails.
      try {
        await downloadForecastExport(row.id, fmt, filename);
      } catch (serverErr) {
        if (fmt === "csv") {
          const forecast = await getForecastById(row.id);
          const csv = toCsv(forecast);
          const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = filename;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(url);
        } else {
          throw serverErr;
        }
      }
      toast.success(`${fmt.toUpperCase()} downloaded.`);
    } catch (e) {
      toast.error(
        e instanceof ApiError
          ? e.message
          : `Could not download the ${fmt.toUpperCase()}.`,
      );
    } finally {
      setDownloadingId(null);
    }
  }

  return (
    <div className="space-y-6">
      {/* Admin-only: who has been running forecasts. */}
      {isAdmin && !loading && !error && customers.length > 0 && (
        <section className="bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-6">
          <div className="flex items-center gap-2">
            <Users className="h-4 w-4 text-[color:var(--color-success-500)]" />
            <h2 className="text-lg font-semibold">Forecasts by customer</h2>
          </div>
          <p className="mt-1 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
            Every run below is attributed to the account that triggered it.
            Click a card to filter the table.
          </p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {customers.map((c) => {
              const active = customerFilter === c.email;
              return (
                <button
                  key={c.email}
                  onClick={() =>
                    setCustomerFilter(active ? "all" : c.email)
                  }
                  className={
                    active
                      ? "text-left rounded-md border-2 border-[color:var(--color-success-500)] bg-[color:var(--color-success-500)]/5 p-4"
                      : "text-left rounded-md border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-4 hover:border-[color:var(--color-success-500)]/50"
                  }
                >
                  <p className="truncate font-medium" title={c.email}>
                    {c.email}
                  </p>
                  <p className="mt-2 text-2xl font-bold leading-none">
                    {c.count}
                    <span className="ml-1.5 text-sm font-medium text-[color:var(--color-neutral-500)]">
                      {c.count === 1 ? "forecast" : "forecasts"}
                    </span>
                  </p>
                  <p className="mt-2 text-xs text-[color:var(--color-neutral-500)]">
                    {Array.from(c.regions).join(", ") || "no region"}
                  </p>
                  <p className="mt-1 text-xs text-[color:var(--color-neutral-500)]">
                    last {fmt(c.last)}
                  </p>
                </button>
              );
            })}
          </div>
          {customerFilter !== "all" && (
            <Button
              variant="outline"
              className="mt-4 h-8 text-xs"
              onClick={() => setCustomerFilter("all")}
            >
              Clear customer filter
            </Button>
          )}
        </section>
      )}

      <section className="bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-6">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h2 className="text-lg font-semibold">
              {isAdmin ? "All saved forecasts" : "Saved forecasts"}
            </h2>
            <p className="mt-1 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
              Every run of <code>/forecast</code> is stored. Download any
              past run as an Excel workbook (.xlsx) or CSV - one row per
              predicted hour, including the nine quantile bands and a
              second sheet with full run metadata.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <label className="sr-only" htmlFor="region-filter">
              Region
            </label>
            <select
              id="region-filter"
              value={regionFilter}
              onChange={(e) => setRegionFilter(e.target.value)}
              className="h-9 px-3 rounded-md border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] bg-white dark:bg-[color:var(--color-neutral-950)] text-sm"
            >
              <option value="all">All regions</option>
              {regions.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
            <Button
              type="button"
              variant="outline"
              onClick={load}
              disabled={loading}
              className="h-9"
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
              />
              <span className="sr-only">Refresh</span>
            </Button>
          </div>
        </div>

        <div className="mt-6">
          {loading && (
            <p className="text-sm text-[color:var(--color-neutral-500)]">
              Loading history...
            </p>
          )}

          {!loading && error && (
            <Alert variant="warn">
              <AlertTitle>Could not load forecasts</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          {!loading && !error && (visibleRows === null || visibleRows.length === 0) && (
            <EmptyState />
          )}

          {!loading && !error && visibleRows && visibleRows.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)] border-b border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
                    {isAdmin && <th className="py-2 pr-4">Customer</th>}
                    <th className="py-2 pr-4">Region</th>
                    <th className="py-2 pr-4">Run at</th>
                    <th className="py-2 pr-4">Horizon</th>
                    <th className="py-2 pr-4">First hour</th>
                    <th className="py-2 pr-4">Model</th>
                    <th className="py-2 text-right">Export</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleRows.map((row) => (
                    <tr
                      key={row.id}
                      className="border-b border-[color:var(--color-neutral-100)] dark:border-[color:var(--color-neutral-800)] last:border-0"
                    >
                      {isAdmin && (
                        <td className="py-3 pr-4">
                          <div className="flex items-center gap-2">
                            <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[color:var(--color-neutral-200)] text-xs font-semibold text-[color:var(--color-neutral-700)] dark:bg-[color:var(--color-neutral-800)] dark:text-[color:var(--color-neutral-200)]">
                              {(row.user_email ?? "?").charAt(0).toLowerCase()}
                            </span>
                            <span
                              className="max-w-[180px] truncate"
                              title={row.user_email ?? "unattributed"}
                            >
                              {row.user_email ?? (
                                <span className="text-[color:var(--color-neutral-500)] italic">
                                  unattributed
                                </span>
                              )}
                            </span>
                          </div>
                        </td>
                      )}
                      <td className="py-3 pr-4 font-medium capitalize">
                        {row.region}
                      </td>
                      <td className="py-3 pr-4 text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                        {fmt(row.created_at)}
                      </td>
                      <td className="py-3 pr-4">{row.horizon_hours}h</td>
                      <td className="py-3 pr-4 text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                        {row.first_timestamp_utc ? fmt(row.first_timestamp_utc) : "-"}
                      </td>
                      <td className="py-3 pr-4 font-mono text-xs text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                        {row.model_version}
                      </td>
                      <td className="py-3 text-right">
                        <div className="inline-flex gap-1.5">
                          <Button
                            type="button"
                            variant="outline"
                            disabled={downloadingId === `${row.id}:xlsx`}
                            onClick={() => downloadReport(row, "xlsx")}
                            className="h-8 px-3 text-xs inline-flex items-center gap-1.5"
                            title="Download as Excel (.xlsx)"
                          >
                            <FileSpreadsheet className="h-3.5 w-3.5" />
                            {downloadingId === `${row.id}:xlsx` ? "..." : "Excel"}
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            disabled={downloadingId === `${row.id}:csv`}
                            onClick={() => downloadReport(row, "csv")}
                            className="h-8 px-3 text-xs inline-flex items-center gap-1.5"
                            title="Download as CSV"
                          >
                            <Download className="h-3.5 w-3.5" />
                            {downloadingId === `${row.id}:csv` ? "..." : "CSV"}
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function toCsv(f: ForecastResponse): string {
  const rows: string[] = [];
  // Header. Always include the quantile columns; empty cells are easier
  // for spreadsheet software to handle than a shifting schema.
  const header = [
    "timestamp_utc",
    "predicted_demand_mw",
    "q10", "q20", "q30", "q40", "q50", "q60", "q70", "q80", "q90",
  ];
  rows.push(header.join(","));

  for (const p of f.forecast) {
    const q = p.quantiles;
    rows.push(
      [
        csvCell(p.timestamp_utc),
        csvCell(p.predicted_demand_mw),
        csvCell(q?.q10), csvCell(q?.q20), csvCell(q?.q30),
        csvCell(q?.q40), csvCell(q?.q50), csvCell(q?.q60),
        csvCell(q?.q70), csvCell(q?.q80), csvCell(q?.q90),
      ].join(","),
    );
  }

  // Trailing newline so most editors show the last row cleanly.
  return rows.join("\n") + "\n";
}

function csvCell(v: unknown): string {
  if (v === null || v === undefined) return "";
  const s = String(v);
  // RFC 4180: quote on comma, quote or newline.
  if (/[",\n]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

function EmptyState() {
  return (
    <div className="text-center py-10">
      <div className="mx-auto w-12 h-12 rounded-full bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)] inline-flex items-center justify-center">
        <FileText className="h-6 w-6" />
      </div>
      <h3 className="mt-4 text-base font-semibold">
        No forecasts saved yet
      </h3>
      <p className="mt-1 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        Run a forecast from the Predictions page - it is stored
        automatically and will show up here.
      </p>
    </div>
  );
}
