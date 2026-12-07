"use client";

/**
 * Pure SVG "fake demand forecast" chart used in the hero mockup.
 * No external deps, scales cleanly, works in both color schemes.
 * Not real data - just a visual representation of history + forecast +
 * uncertainty band, so the panel immediately understands what the
 * product shows.
 */
export function MockupChart() {
  const W = 640;
  const H = 360;
  const PAD = 48;

  // Generate a smooth-ish historical series (48 h) + forecast (24 h).
  const points: Array<{ x: number; y: number }> = [];
  const total = 72;
  for (let i = 0; i < total; i++) {
    const base = 55 + 18 * Math.sin((i / 24) * Math.PI * 2 - Math.PI / 2);
    const noise = (Math.sin(i * 1.7) + Math.cos(i * 0.9)) * 2.2;
    points.push({ x: i, y: base + noise });
  }

  const splitIdx = 48;
  const xScale = (x: number) =>
    PAD + ((W - PAD * 2) * x) / (total - 1);
  const yScale = (y: number) => {
    const min = 20;
    const max = 90;
    return H - PAD - ((H - PAD * 2) * (y - min)) / (max - min);
  };

  const pathFrom = (pts: Array<{ x: number; y: number }>) =>
    pts
      .map(
        (p, i) =>
          `${i === 0 ? "M" : "L"}${xScale(p.x).toFixed(1)} ${yScale(p.y).toFixed(1)}`,
      )
      .join(" ");

  const hist = points.slice(0, splitIdx + 1);
  const fc = points.slice(splitIdx);
  const bandUpper = fc.map((p) => ({ x: p.x, y: p.y + 6 }));
  const bandLower = fc.map((p) => ({ x: p.x, y: p.y - 6 }));

  const bandPath =
    `M${xScale(bandUpper[0].x).toFixed(1)} ${yScale(bandUpper[0].y).toFixed(1)} ` +
    bandUpper
      .slice(1)
      .map((p) => `L${xScale(p.x).toFixed(1)} ${yScale(p.y).toFixed(1)}`)
      .join(" ") +
    bandLower
      .slice()
      .reverse()
      .map((p) => `L${xScale(p.x).toFixed(1)} ${yScale(p.y).toFixed(1)}`)
      .join(" ") +
    " Z";

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label="Illustrative forecast chart"
      className="w-full h-auto"
    >
      <defs>
        <linearGradient id="chart-bg" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--color-neutral-900)" stopOpacity="0.9" />
          <stop offset="100%" stopColor="var(--color-neutral-950)" stopOpacity="1" />
        </linearGradient>
        <linearGradient id="hist-grad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#e5e5e5" />
          <stop offset="100%" stopColor="#a1a1aa" />
        </linearGradient>
      </defs>

      <rect x="0" y="0" width={W} height={H} rx="12" fill="url(#chart-bg)" />

      {/* grid */}
      {[0.25, 0.5, 0.75].map((r) => (
        <line
          key={r}
          x1={PAD}
          x2={W - PAD}
          y1={PAD + (H - PAD * 2) * r}
          y2={PAD + (H - PAD * 2) * r}
          stroke="#2a2a2e"
          strokeDasharray="3 4"
        />
      ))}

      {/* uncertainty band */}
      <path d={bandPath} fill="#2563eb" fillOpacity="0.18" />

      {/* historical */}
      <path
        d={pathFrom(hist)}
        fill="none"
        stroke="url(#hist-grad)"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* forecast */}
      <path
        d={pathFrom(fc)}
        fill="none"
        stroke="#3b82f6"
        strokeWidth="2.2"
        strokeDasharray="5 4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* "now" divider */}
      <line
        x1={xScale(splitIdx)}
        x2={xScale(splitIdx)}
        y1={PAD}
        y2={H - PAD}
        stroke="#f59e0b"
        strokeDasharray="4 4"
        strokeWidth="1.3"
      />
      <text
        x={xScale(splitIdx) + 6}
        y={PAD + 12}
        fontSize="10"
        fill="#f59e0b"
        fontFamily="Inter, system-ui, sans-serif"
      >
        now
      </text>

      {/* axis labels */}
      <text x={PAD} y={H - 12} fontSize="10" fill="#71717a">
        -48 h
      </text>
      <text x={xScale(splitIdx) - 8} y={H - 12} fontSize="10" fill="#71717a">
        0
      </text>
      <text x={W - PAD - 24} y={H - 12} fontSize="10" fill="#71717a">
        +24 h
      </text>
      <text x={8} y={PAD + 4} fontSize="10" fill="#71717a">
        MW
      </text>
    </svg>
  );
}