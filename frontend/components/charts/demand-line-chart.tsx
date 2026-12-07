"use client";

import * as React from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { HistoryPoint } from "@/lib/types";

interface DemandLineChartProps {
  points: HistoryPoint[];
  resolution: "hour" | "day";
}

type ChartRow = {
  time: number;
  demand_mw: number;
};

function formatTick(t: number, resolution: "hour" | "day"): string {
  const d = new Date(t);
  if (resolution === "day") {
    return d.toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
    });
  }
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
  });
}

export function DemandLineChart({
  points,
  resolution,
}: DemandLineChartProps) {
  const data: ChartRow[] = React.useMemo(
    () =>
      points.map((p) => ({
        time: new Date(p.timestamp_utc).getTime(),
        demand_mw: p.demand_mw,
      })),
    [points],
  );

  return (
    <div className="w-full h-[380px]">
      <ResponsiveContainer>
        <LineChart
          data={data}
          margin={{ top: 10, right: 16, left: 8, bottom: 8 }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="currentColor"
            strokeOpacity={0.15}
          />
          <XAxis
            dataKey="time"
            type="number"
            domain={["dataMin", "dataMax"]}
            scale="time"
            tickFormatter={(t: number) => formatTick(t, resolution)}
            stroke="currentColor"
            strokeOpacity={0.5}
            tick={{ fontSize: 11 }}
            minTickGap={40}
          />
          <YAxis
            stroke="currentColor"
            strokeOpacity={0.5}
            tick={{ fontSize: 11 }}
            tickFormatter={(v: number) => `${Math.round(v)}`}
            width={56}
            label={{
              value: "MW",
              angle: -90,
              position: "insideLeft",
              offset: 8,
              style: { fontSize: 11, fill: "currentColor", opacity: 0.6 },
            }}
          />
          <Tooltip
            contentStyle={{
              background: "var(--color-neutral-900)",
              border: "1px solid var(--color-neutral-700)",
              borderRadius: "0.5rem",
              color: "white",
              fontSize: 12,
              padding: "6px 10px",
            }}
            labelFormatter={(t: number) => new Date(t).toLocaleString()}
            formatter={(value) => [
              `${Number(value).toFixed(1)} MW`,
              "Demand",
            ]}
          />
          <Line
            type="monotone"
            dataKey="demand_mw"
            stroke="#2563eb"
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}