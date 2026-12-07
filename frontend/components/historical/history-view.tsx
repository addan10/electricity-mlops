"use client";

import * as React from "react";
import { AlertCircle } from "lucide-react";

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
import { Skeleton } from "@/components/ui/skeleton";

import { DemandLineChart } from "@/components/charts/demand-line-chart";
import { ConsumptionPatterns } from "@/components/historical/consumption-patterns";
import {
  HistoryPicker,
  type HistoryPickerValue,
} from "@/components/historical/history-picker";

import { ApiError, getRegionHistory, listRegions } from "@/lib/api";
import type { HistoryResponse, Region } from "@/lib/types";

const DEFAULT_REGION = "columbus";
const INITIAL_WINDOW_DAYS = 7;

function toISODate(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function minusDays(d: Date, n: number): Date {
  const out = new Date(d);
  out.setUTCDate(out.getUTCDate() - n);
  return out;
}

function dateRangeLabel(resp: HistoryResponse): string {
  const parts: string[] = [`${resp.count} rows`, `${resp.resolution} resolution`];
  if (resp.start_utc) {
    parts.push(`from ${new Date(resp.start_utc).toLocaleString()}`);
  }
  if (resp.end_utc) {
    parts.push(`to ${new Date(resp.end_utc).toLocaleString()}`);
  }
  return parts.join(" · ");
}

export function HistoryView() {
  const [regions, setRegions] = React.useState<Region[]>([]);
  const [regionsLoaded, setRegionsLoaded] = React.useState<boolean>(false);
  const [regionsError, setRegionsError] = React.useState<string | null>(null);

  // Start with EMPTY dates. The backend treats missing start/end as
  // "give me the latest limit rows", which is what we want on first load.
  const [value, setValue] = React.useState<HistoryPickerValue>({
    region: DEFAULT_REGION,
    start: "",
    end: "",
    resolution: "hour",
  });

  const [data, setData] = React.useState<HistoryResponse | null>(null);
  const [loading, setLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);

  // Tracks the latest-known timestamp per region (populated from the
  // very first response for that region) so we can offer a sensible
  // "Jump to latest data" shortcut later.
  const latestByRegion = React.useRef<Record<string, string>>({});
  // Only auto-seed the pickers ONCE after the first successful fetch,
  // and once per region thereafter.
  const seededRegions = React.useRef<Set<string>>(new Set());

  // Load region list once.
  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const list = await listRegions();
        if (cancelled) return;
        setRegions(list.items);
      } catch (e) {
        if (cancelled) return;
        setRegionsError(
          e instanceof Error ? e.message : "Failed to load regions.",
        );
      } finally {
        if (!cancelled) setRegionsLoaded(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Fetch whenever the committed picker value changes.
  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await getRegionHistory(value.region, {
          start: value.start ? `${value.start}T00:00:00Z` : undefined,
          end: value.end ? `${value.end}T23:59:59Z` : undefined,
          resolution: value.resolution,
          limit: value.resolution === "hour" ? 2000 : 1000,
        });
        if (cancelled) return;
        setData(res);

        // Remember the newest timestamp we have ever seen for this region.
        if (res.end_utc) {
          const prev = latestByRegion.current[value.region];
          if (!prev || prev < res.end_utc) {
            latestByRegion.current[value.region] = res.end_utc;
          }
        }

        // First-ever response for this region AND the user had an empty
        // filter → auto-seed the pickers to the real data window so the
        // date inputs show something sensible on screen.
        if (
          !seededRegions.current.has(value.region) &&
          res.end_utc &&
          !value.start &&
          !value.end
        ) {
          seededRegions.current.add(value.region);
          const end = new Date(res.end_utc);
          const start = minusDays(end, INITIAL_WINDOW_DAYS);
          setValue((prev) => ({
            ...prev,
            start: toISODate(start),
            end: toISODate(end),
          }));
        }
      } catch (e) {
        if (cancelled) return;
        const msg =
          e instanceof ApiError ? e.message : "Failed to load history.";
        setError(msg);
        setData(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [value.region, value.start, value.end, value.resolution]);

  function jumpToLatest() {
    const latest = latestByRegion.current[value.region];
    if (latest) {
      const end = new Date(latest);
      const start = minusDays(end, INITIAL_WINDOW_DAYS);
      setValue((prev) => ({
        ...prev,
        start: toISODate(start),
        end: toISODate(end),
      }));
    } else {
      // No recorded latest - just clear the dates so the backend returns
      // the newest data it has.
      setValue((prev) => ({ ...prev, start: "", end: "" }));
    }
  }

  const empty = !loading && !error && data && data.items.length === 0;
  const latestForRegion = latestByRegion.current[value.region];

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Filters</CardTitle>
          <CardDescription>
            Pick a region, a date range, and a time resolution.
            {latestForRegion && (
              <span className="ml-1 text-xs text-[color:var(--color-neutral-500)]">
                Data available up to{" "}
                <span className="font-mono">
                  {new Date(latestForRegion).toLocaleDateString()}
                </span>
                .
              </span>
            )}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {regionsError && (
            <Alert variant="destructive" className="mb-4">
              <AlertTitle>Could not load regions</AlertTitle>
              <AlertDescription>{regionsError}</AlertDescription>
            </Alert>
          )}
          {regionsLoaded ? (
            <HistoryPicker
              regions={regions}
              value={value}
              loading={loading}
              onSubmit={setValue}
            />
          ) : (
            <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-5">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Demand</CardTitle>
          <CardDescription>
            {data ? dateRangeLabel(data) : "Loading..."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <Alert variant="destructive">
              <AlertTitle>Could not load history</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          {!error && loading && (
            <Skeleton className="h-[380px] w-full" />
          )}

          {!error && !loading && data && data.items.length > 0 && (
            <DemandLineChart
              points={data.items}
              resolution={value.resolution}
            />
          )}

          {empty && (
            <Alert>
              <AlertCircle className="h-4 w-4" />
              <AlertTitle>No rows in this range.</AlertTitle>
              <AlertDescription>
                <p>
                  The cleaned{" "}
                  <span className="font-semibold capitalize">
                    {value.region}
                  </span>{" "}
                  dataset ends on{" "}
                  <span className="font-mono">
                    {latestForRegion
                      ? new Date(latestForRegion).toLocaleDateString()
                      : "an earlier date than you picked"}
                  </span>
                  . A live deployment would have fresh daily ingestion; this
                  demo serves the training-window data.
                </p>
                <div className="mt-3">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={jumpToLatest}
                  >
                    Jump to latest available data
                  </Button>
                </div>
              </AlertDescription>
            </Alert>
          )}
        </CardContent>
      </Card>

      {!error && !loading && data && data.items.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Daily patterns &amp; trends</CardTitle>
            <CardDescription>
              Hour-of-day and weekday profiles, daily totals, and a
              week-over-week comparison when the window is wide enough.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ConsumptionPatterns points={data.items} />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
