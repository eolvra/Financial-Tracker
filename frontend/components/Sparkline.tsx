/* Small inline trend line for KPI cards. Axis-free by design; the card states the numbers. */
export default function Sparkline({ points, color = "var(--series-1)", height = 36 }: { points: [string, number][]; color?: string; height?: number }) {
  if (points.length < 2) return <div style={{ height }} />;
  const w = 160;
  const vals = points.map((p) => p[1]);
  const min = Math.min(...vals), max = Math.max(...vals);
  const span = max - min || 1;
  const d = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${((i / (points.length - 1)) * w).toFixed(1)},${(height - 3 - ((p[1] - min) / span) * (height - 6)).toFixed(1)}`)
    .join(" ");
  const last = points[points.length - 1];
  const lx = w, ly = height - 3 - ((last[1] - min) / span) * (height - 6);
  return (
    <svg viewBox={`0 0 ${w} ${height}`} preserveAspectRatio="none" width="100%" height={height} role="img"
      aria-label={`Trend from ${points[0][0]} to ${last[0]}`}>
      <path d={d} fill="none" stroke={color} strokeWidth={1.6} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      <circle cx={lx} cy={ly} r={2.5} fill={color} />
    </svg>
  );
}
