"use client";

import * as React from "react";
import {
  createChart,
  createSeriesMarkers,
  ColorType,
  CrosshairMode,
  LineSeries,
  AreaSeries,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type UTCTimestamp,
  type SeriesMarker,
  type MouseEventParams,
  type Time,
} from "lightweight-charts";

import { Button } from "@/components/ui/button";
import type { ForecastPoint, HistoryPoint } from "@/lib/types";


interface ForecastChartProps {
  history: HistoryPoint[];
  forecast: ForecastPoint[];
}


type Theme = "light" | "dark";


function readTheme(): Theme {
  if (typeof window === "undefined") return "light";
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}


const COLORS = {
  light: {
    bg: "transparent",
    text: "#334155",          // slate-700
    grid: "rgba(100,116,139,0.12)",
    observedLine: "#475569",  // slate-600
    observedTop: "rgba(71,85,105,0.30)",
    observedBottom: "rgba(71,85,105,0)",
    forecastLine: "#2563eb",  // blue-600
    forecastTop: "rgba(37,99,235,0.28)",
    forecastBottom: "rgba(37,99,235,0)",
    band: "rgba(96,165,250,0.18)",
    peak: "#f59e0b",
    low: "#10b981",
    now: "#f59e0b",
  },
  dark: {
    bg: "transparent",
    text: "#cbd5e1",          // slate-300
    grid: "rgba(148,163,184,0.12)",
    observedLine: "#cbd5e1",  // slate-300
    observedTop: "rgba(203,213,225,0.25)",
    observedBottom: "rgba(203,213,225,0)",
    forecastLine: "#60a5fa",  // blue-400
    forecastTop: "rgba(96,165,250,0.30)",
    forecastBottom: "rgba(96,165,250,0)",
    band: "rgba(96,165,250,0.18)",
    peak: "#f59e0b",
    low: "#34d399",
    now: "#f59e0b",
  },
} as const;


function formatDateTime(t: number): string {
  return new Date(t * 1000).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
}


export function ForecastChart({ history, forecast }: ForecastChartProps) {
  const containerRef = React.useRef<HTMLDivElement | null>(null);
  const chartRef = React.useRef<IChartApi | null>(null);
  const observedRef = React.useRef<ISeriesApi<"Area"> | null>(null);
  const forecastRef = React.useRef<ISeriesApi<"Area"> | null>(null);
  const bandHiRef = React.useRef<ISeriesApi<"Line"> | null>(null);
  const bandLoRef = React.useRef<ISeriesApi<"Line"> | null>(null);
  const markersRef = React.useRef<ISeriesMarkersPluginApi<Time> | null>(null);

  const [theme, setTheme] = React.useState<Theme>(readTheme);
  const [hover, setHover] = React.useState<{
    time: number;
    observed: number | null;
    forecast: number | null;
  } | null>(null);

  // Wall-clock "Now" marker position (x pixel + current time label).
  // Re-ticks every 30s so the line drifts forward in real time, and
  // re-anchors on pan/zoom so the marker stays locked to its timestamp.
  const [nowOverlay, setNowOverlay] = React.useState<{
    x: number;
    label: string;
  } | null>(null);
  const [nowTick, setNowTick] = React.useState<number>(() =>
    Math.floor(Date.now() / 1000),
  );
  React.useEffect(() => {
    const i = window.setInterval(() => {
      setNowTick(Math.floor(Date.now() / 1000));
    }, 30_000);
    return () => window.clearInterval(i);
  }, []);

  // Watch for dark-mode toggle on the <html> element.
  React.useEffect(() => {
    if (typeof window === "undefined") return;
    const obs = new MutationObserver(() => setTheme(readTheme()));
    obs.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["class"],
    });
    return () => obs.disconnect();
  }, []);

  // Build the chart once per theme change (so theme colours actually apply).
  React.useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const palette = COLORS[theme];

    const chart = createChart(el, {
      width: el.clientWidth,
      height: 460,
      layout: {
        background: { type: ColorType.Solid, color: palette.bg },
        textColor: palette.text,
        fontFamily:
          'ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif',
        fontSize: 11,
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: palette.grid, style: LineStyle.Dotted },
        horzLines: { color: palette.grid, style: LineStyle.Dotted },
      },
      rightPriceScale: {
        borderVisible: false,
        scaleMargins: { top: 0.15, bottom: 0.1 },
      },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 4,
        barSpacing: 10,
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          color: palette.text,
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: palette.forecastLine,
        },
        horzLine: {
          color: palette.text,
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: palette.forecastLine,
        },
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: false,
      },
      handleScale: {
        mouseWheel: true,
        pinch: true,
        axisPressedMouseMove: { time: true, price: true },
      },
      autoSize: false,
    });

    // Observed series (area with gradient)
    const observed = chart.addSeries(AreaSeries, {
      lineColor: palette.observedLine,
      topColor: palette.observedTop,
      bottomColor: palette.observedBottom,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
      title: "Observed",
    });

    // Forecast series (area with gradient, dashed line)
    const forecastS = chart.addSeries(AreaSeries, {
      lineColor: palette.forecastLine,
      topColor: palette.forecastTop,
      bottomColor: palette.forecastBottom,
      lineWidth: 2,
      lineStyle: LineStyle.Dashed,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Forecast",
    });

    // Optional quantile band (q10 / q90) as two thin lines bracketing forecast
    const bandHi = chart.addSeries(LineSeries, {
      color: palette.band,
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
      title: "q90",
    });
    const bandLo = chart.addSeries(LineSeries, {
      color: palette.band,
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
      title: "q10",
    });

    chartRef.current = chart;
    observedRef.current = observed;
    forecastRef.current = forecastS;
    bandHiRef.current = bandHi;
    bandLoRef.current = bandLo;
    markersRef.current = createSeriesMarkers(forecastS, []);

    // Follow the crosshair so we can render a custom tooltip card.
    const onCross = (param: MouseEventParams<Time>) => {
      if (!param.time || !param.point) {
        setHover(null);
        return;
      }
      const o = param.seriesData.get(observed) as
        | { value: number }
        | undefined;
      const f = param.seriesData.get(forecastS) as
        | { value: number }
        | undefined;
      setHover({
        time: param.time as number,
        observed: o?.value ?? null,
        forecast: f?.value ?? null,
      });
    };
    chart.subscribeCrosshairMove(onCross);

    // Responsive width + keep the "Now" overlay anchored during pan/zoom.
    const recomputeNow = () => {
      const ts = chartRef.current?.timeScale();
      if (!ts) {
        setNowOverlay(null);
        return;
      }
      const nowSec = Math.floor(Date.now() / 1000) as UTCTimestamp;
      const x = ts.timeToCoordinate(nowSec);
      if (x === null) {
        setNowOverlay(null);
        return;
      }
      setNowOverlay({
        x: x as number,
        label: new Date().toLocaleString(undefined, {
          weekday: "short",
          month: "short",
          day: "numeric",
          hour: "numeric",
          minute: "2-digit",
          hour12: true,
        }),
      });
    };
    const ro = new ResizeObserver(() => {
      if (!chartRef.current || !containerRef.current) return;
      chartRef.current.applyOptions({ width: containerRef.current.clientWidth });
      recomputeNow();
    });
    ro.observe(el);
    chart.timeScale().subscribeVisibleLogicalRangeChange(recomputeNow);
    // Run once after the chart has a chance to layout.
    requestAnimationFrame(recomputeNow);

    return () => {
      ro.disconnect();
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(recomputeNow);
      chart.unsubscribeCrosshairMove(onCross);
      chart.remove();
      chartRef.current = null;
      observedRef.current = null;
      forecastRef.current = null;
      bandHiRef.current = null;
      bandLoRef.current = null;
      markersRef.current = null;
    };
  }, [theme]);

  // Push data whenever history/forecast change.
  React.useEffect(() => {
    if (!chartRef.current || !observedRef.current || !forecastRef.current)
      return;

    const toSec = (iso: string): UTCTimestamp =>
      Math.floor(new Date(iso).getTime() / 1000) as UTCTimestamp;

    // De-dup + sort history
    const histSorted = [...history]
      .map((p) => ({ time: toSec(p.timestamp_utc), value: p.demand_mw }))
      .sort((a, b) => (a.time as number) - (b.time as number));
    const histDedup: typeof histSorted = [];
    let lastT = -1;
    for (const r of histSorted) {
      if ((r.time as number) === lastT) continue;
      histDedup.push(r);
      lastT = r.time as number;
    }

    const fcSorted = [...forecast]
      .map((p) => ({
        time: toSec(p.timestamp_utc),
        value: p.predicted_demand_mw,
        q10: p.quantiles?.q10 ?? null,
        q90: p.quantiles?.q90 ?? null,
      }))
      .sort((a, b) => (a.time as number) - (b.time as number));

    // Join forecast to observed by prepending the last observed point to the
    // forecast series — avoids a visual gap at the handoff.
    const lastHist = histDedup[histDedup.length - 1];
    const fcSeries =
      lastHist && fcSorted.length > 0
        ? [{ time: lastHist.time, value: lastHist.value }, ...fcSorted]
        : fcSorted;

    observedRef.current.setData(histDedup);
    forecastRef.current.setData(
      fcSeries.map((p) => ({ time: p.time, value: p.value })),
    );

    const hi = fcSorted
      .filter((p) => p.q90 !== null)
      .map((p) => ({ time: p.time, value: p.q90 as number }));
    const lo = fcSorted
      .filter((p) => p.q10 !== null)
      .map((p) => ({ time: p.time, value: p.q10 as number }));
    bandHiRef.current?.setData(hi);
    bandLoRef.current?.setData(lo);

    // Peak / trough / forecast-start markers on the forecast series
    const markers: SeriesMarker<Time>[] = [];
    if (fcSorted.length > 0) {
      let peakI = 0;
      let lowI = 0;
      for (let i = 1; i < fcSorted.length; i++) {
        if (fcSorted[i].value > fcSorted[peakI].value) peakI = i;
        if (fcSorted[i].value < fcSorted[lowI].value) lowI = i;
      }
      markers.push({
        time: fcSorted[0].time,
        position: "aboveBar",
        color: COLORS[theme].now,
        shape: "arrowDown",
        text: "Forecast starts",
      });
      markers.push({
        time: fcSorted[peakI].time,
        position: "aboveBar",
        color: COLORS[theme].peak,
        shape: "circle",
        text: `Peak ${Math.round(fcSorted[peakI].value).toLocaleString()} MW`,
      });
      markers.push({
        time: fcSorted[lowI].time,
        position: "belowBar",
        color: COLORS[theme].low,
        shape: "circle",
        text: `Low ${Math.round(fcSorted[lowI].value).toLocaleString()} MW`,
      });

      // Default view: 1 day of context before the forecast + the 30-hour
      // horizon. Operators planning tomorrow's load want the near window,
      // not a 14-day overview.
      if (forecast.length > 0) {
        const forecastStartSec = Math.floor(
          new Date(forecast[0].timestamp_utc).getTime() / 1000,
        );
        const from = (forecastStartSec - 24 * 3600) as UTCTimestamp;
        const to = (forecastStartSec + 30 * 3600) as UTCTimestamp;
        chartRef.current.timeScale().setVisibleRange({ from, to });
      } else {
        chartRef.current.timeScale().fitContent();
      }
    }

    markersRef.current?.setMarkers(markers);
  }, [history, forecast, theme]);

  // Recompute the "Now" overlay whenever the clock ticks, data changes, or
  // theme toggles. Pan/zoom updates are handled inside the mount effect.
  React.useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const nowSec = Math.floor(Date.now() / 1000) as UTCTimestamp;
    const x = chart.timeScale().timeToCoordinate(nowSec);
    if (x === null) {
      setNowOverlay(null);
      return;
    }
    setNowOverlay({
      x: x as number,
      label: new Date().toLocaleString(undefined, {
        weekday: "short",
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        hour12: true,
      }),
    });
  }, [nowTick, history, forecast, theme]);

  function zoomTo(hours: number) {
    const chart = chartRef.current;
    if (!chart || forecast.length === 0) return;
    const forecastStart = Math.floor(
      new Date(forecast[0].timestamp_utc).getTime() / 1000,
    );
    const from = (forecastStart - hours * 3600) as UTCTimestamp;
    const to = (forecastStart + 30 * 3600) as UTCTimestamp;
    chart.timeScale().setVisibleRange({ from, to });
  }

  function resetView() {
    chartRef.current?.timeScale().fitContent();
  }

  return (
    <div className="w-full">
      {/* Zoom controls + hover readout */}
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <span className="text-xs text-[color:var(--color-neutral-500)] mr-1">
          Zoom:
        </span>
        <Button size="sm" variant="outline" onClick={() => zoomTo(24)}>
          1 day
        </Button>
        <Button size="sm" variant="outline" onClick={() => zoomTo(72)}>
          3 days
        </Button>
        <Button size="sm" variant="ghost" onClick={resetView}>
          Reset
        </Button>

        <div className="ml-auto text-xs text-[color:var(--color-neutral-500)]">
          Drag to pan &middot; scroll to zoom &middot; pinch on touchscreens
        </div>
      </div>

      {/* Floating tooltip card driven by the crosshair */}
      {hover && (
        <div className="mb-2 flex flex-wrap items-center gap-3 text-xs rounded-md border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] px-3 py-1.5 bg-[color:var(--color-neutral-50)] dark:bg-[color:var(--color-neutral-900)]">
          <span className="font-medium">{formatDateTime(hover.time)}</span>
          {hover.observed !== null && (
            <span>
              Observed{" "}
              <span className="font-semibold">
                {Math.round(hover.observed).toLocaleString()} MW
              </span>
            </span>
          )}
          {hover.forecast !== null && (
            <span>
              Forecast{" "}
              <span className="font-semibold text-blue-600 dark:text-blue-400">
                {Math.round(hover.forecast).toLocaleString()} MW
              </span>
            </span>
          )}
        </div>
      )}

      <div className="relative w-full">
        <div
          ref={containerRef}
          className="w-full h-[460px] rounded-md bg-white/60 dark:bg-black/20"
        />

        {/* "Now" vertical marker — red dashed line + floating label,
            re-anchored on pan/zoom and re-ticked every 30 seconds. */}
        {nowOverlay && (
          <div
            className="pointer-events-none absolute top-0 bottom-0"
            style={{
              left: nowOverlay.x,
              width: 0,
            }}
          >
            <div
              className="absolute inset-y-0 border-l-2 border-dashed"
              style={{ borderColor: "#ef4444" }}
            />
            <div
              className="absolute -translate-x-1/2 top-1 whitespace-nowrap rounded px-2 py-0.5 text-[10px] font-semibold text-white shadow"
              style={{ background: "#ef4444" }}
            >
              Now &middot; {nowOverlay.label}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
