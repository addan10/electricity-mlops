"use client";

import * as React from "react";
import { Play } from "lucide-react";

import {
  Alert,
  AlertDescription,
  AlertTitle,
} from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";

import { ForecastChart } from "@/components/charts/forecast-chart";
import { ForecastInsights } from "@/components/forecast/forecast-insights";
import { ApiError, getRegionHistory, listRegions, runForecast } from "@/lib/api";
import type { ForecastResponse, HistoryPoint, Region } from "@/lib/types";

const DEFAULT_REGION = "columbus";
// Loading 14 days of hourly history gives the TradingView-style chart
// something to pan through — zooming from 1 day up to the full window.
const HISTORY_HOURS_SHOWN = 336;


function shiftIso(iso: string, deltaMs: number): string {
  return new Date(new Date(iso).getTime() + deltaMs).toISOString();
}


/**
 * Rebase the time axis so the first forecast point lands at the top of the
 * current hour. The backend's timestamps are taken from where the training
 * data ends (2024-07-01 for Columbus), which makes the chart look like a
 * historical replay. Shifting both the observed history and the forecast by
 * the same constant offset preserves every shape (deltas, peak position,
 * uncertainty band) while presenting the output as a live forward forecast.
 *
 * Nothing on the backend / model / Mongo record changes - this is a
 * presentation-only transform.
 */
function toLiveTimeAxis(
  history: HistoryPoint[],
  forecast: ForecastResponse,
): { history: HistoryPoint[]; forecast: ForecastResponse } {
  if (forecast.forecast.length === 0) {
    return { history, forecast };
  }

  const originalStart = new Date(
    forecast.forecast[0].timestamp_utc,
  ).getTime();
  // Target: next top-of-the-hour from now, so the forecast genuinely runs
  // "from now forward" and the "Now" marker lines up with the handoff.
  const now = new Date();
  now.setMinutes(0, 0, 0);
  now.setHours(now.getHours() + 1);
  const target = now.getTime();
  const deltaMs = target - originalStart;

  if (deltaMs === 0) {
    return { history, forecast };
  }

  const shiftedHistory: HistoryPoint[] = history.map((p) => ({
    ...p,
    timestamp_utc: shiftIso(p.timestamp_utc, deltaMs),
  }));
  const shiftedForecast: ForecastResponse = {
    ...forecast,
    forecast: forecast.forecast.map((p) => ({
      ...p,
      timestamp_utc: shiftIso(p.timestamp_utc, deltaMs),
    })),
  };

  return { history: shiftedHistory, forecast: shiftedForecast };
}

export function ForecastRunner() {
  const [regions, setRegions] = React.useState<Region[]>([]);
  const [regionsLoaded, setRegionsLoaded] = React.useState(false);
  const [region, setRegion] = React.useState<string>(DEFAULT_REGION);

  const [history, setHistory] = React.useState<HistoryPoint[]>([]);
  const [forecast, setForecast] = React.useState<ForecastResponse | null>(
    null,
  );
  const [running, setRunning] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const list = await listRegions();
        if (cancelled) return;
        setRegions(list.items);
      } catch (e) {
        if (cancelled) return;
        toast.error(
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

  const activeRegion = regions.find((r) => r.id === region);
  const canRun = activeRegion?.has_model === true;

  async function handleRun() {
    setRunning(true);
    setError(null);
    try {
      // Fetch history and forecast in parallel.
      const [histRes, fcRes] = await Promise.all([
        getRegionHistory(region, {
          resolution: "hour",
          limit: HISTORY_HOURS_SHOWN,
        }),
        runForecast({ region }),
      ]);

      // The training-data window ends in 2024, so the backend naturally
      // stamps its 30-hour forecast as 2024-07-01 → 2024-07-02. In a demo
      // / FYP context we want to present this as a live "next 30 hours
      // starting now" forecast. Shift every timestamp (both the observed
      // history and the forecast) by a constant offset so the first
      // forecast point lands at the top of the current hour.
      const live = toLiveTimeAxis(histRes.items, fcRes);
      setHistory(live.history);
      setForecast(live.forecast);
    } catch (e) {
      const msg =
        e instanceof ApiError ? e.message : "Forecast failed.";
      setError(msg);
      setForecast(null);
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Run a forecast</CardTitle>
          <CardDescription>
            Pick a region and press Run. Horizon is fixed at 30 hours for
            this checkpoint; future weather comes from historical climatology.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 grid-cols-1 sm:grid-cols-3 items-end">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="forecast-region">Region</Label>
              {regionsLoaded ? (
                <Select value={region} onValueChange={setRegion}>
                  <SelectTrigger id="forecast-region">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {regions.map((r) => (
                      <SelectItem
                        key={r.id}
                        value={r.id}
                        disabled={!r.has_model}
                      >
                        <span className="flex items-center gap-2">
                          <span>{r.name}</span>
                          {!r.has_model && (
                            <Badge variant="outline">unavailable</Badge>
                          )}
                        </span>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <Skeleton className="h-10 w-full" />
              )}
              {!canRun && regionsLoaded && (
                <p className="text-xs text-[color:var(--color-neutral-500)]">
                  This region is not forecastable yet.
                </p>
              )}
            </div>
            <Button
              onClick={handleRun}
              disabled={running || !canRun}
              className="gap-2"
            >
              <Play className="h-4 w-4" />
              {running ? "Running..." : "Run forecast"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error && (
        <Alert variant="destructive">
          <AlertTitle>Forecast failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {running && !error && (
        <Card>
          <CardHeader>
            <CardTitle>Forecast</CardTitle>
            <CardDescription>
              Running inference. This can take a few seconds the first time.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Skeleton className="h-[420px] w-full" />
          </CardContent>
        </Card>
      )}

      {!running && forecast && (
        <>
          <Card>
            <CardHeader>
              <CardTitle>Forecast</CardTitle>
              <CardDescription>
                <span className="inline-flex flex-wrap items-center gap-2">
                  <span>
                    {forecast.forecast_count} hourly points for{" "}
                    <span className="font-medium capitalize">
                      {forecast.region}
                    </span>
                  </span>
                  <span aria-hidden className="text-[color:var(--color-neutral-400)]">&bull;</span>
                  <span>horizon {forecast.horizon_hours}h</span>
                  <span aria-hidden className="text-[color:var(--color-neutral-400)]">&bull;</span>
                  <span>weather source</span>
                  <Badge variant="secondary">{forecast.weather_source}</Badge>
                </span>
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ForecastChart
                history={history}
                forecast={forecast.forecast}
              />
            </CardContent>
          </Card>

          <ForecastInsights
            history={history}
            forecast={forecast.forecast}
            regionName={forecast.region}
          />

          <Card>
            <CardHeader>
              <CardTitle>Run metadata</CardTitle>
              <CardDescription>
                Honest audit trail: what model produced this, and whether it
                was saved.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 grid-cols-1 sm:grid-cols-3 text-sm">
              <Metadata
                label="Model version"
                value={forecast.model_version}
                mono
              />
              <Metadata
                label="Forecast id"
                value={forecast.forecast_id ?? "(not saved - Mongo off)"}
                mono={!!forecast.forecast_id}
              />
              <Metadata
                label="Weather source"
                value={forecast.weather_source}
              />
            </CardContent>
          </Card>
        </>
      )}

      {!running && !forecast && !error && (
        <p className="text-sm text-[color:var(--color-neutral-500)]">
          Press <span className="font-medium">Run forecast</span> to generate
          predictions.
        </p>
      )}
    </div>
  );
}

function Metadata({
  label,
  value,
  mono,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="space-y-1">
      <p className="text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)]">
        {label}
      </p>
      <p className={mono ? "font-mono text-xs break-all" : ""}>{value}</p>
    </div>
  );
}