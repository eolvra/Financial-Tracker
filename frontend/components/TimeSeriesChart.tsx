"use client";
import { useMemo, useState } from "react";
import Chart, { SERIES, cssVar } from "./Chart";
import { Segmented } from "./Common";
import { API, useApi } from "@/lib/api";
import type { IndicatorMeta, Period, Point } from "@/lib/types";
import { fmtDateTime } from "@/lib/format";
import { sourceLine } from "./IndicatorCard";
import { TimeSeriesGuide } from "./HowToRead";

export const RANGES = [
  { id: "1y", label: "1Y", years: 1 },
  { id: "5y", label: "5Y", years: 5 },
  { id: "10y", label: "10Y", years: 10 },
  { id: "20y", label: "20Y", years: 20 },
  { id: "30y", label: "30Y", years: 30 },
  { id: "max", label: "Max", years: 0 },
] as const;
type RangeId = (typeof RANGES)[number]["id"];

const TRANSFORMS = [
  { id: "level", label: "Level" },
  { id: "yoy_pct", label: "YoY %" },
  { id: "yoy_diff", label: "YoY change" },
  { id: "period_pct", label: "Period %" },
  { id: "index_100", label: "Rebased=100" },
] as const;

function startFor(range: RangeId): string | null {
  const r = RANGES.find((x) => x.id === range)!;
  if (!r.years) return null;
  const d = new Date();
  d.setFullYear(d.getFullYear() - r.years);
  return d.toISOString().slice(0, 10);
}

export function useRecessions() {
  const { data } = useApi<Period[]>("/reference/periods");
  return useMemo(() => (data ?? []).filter((p) => p.kind === "recession"), [data]);
}

export function recessionShapes(periods: Period[], start: string | null): Partial<Plotly.Shape>[] {
  const fill = cssVar("--shade");
  return periods
    .filter((p) => !start || p.end >= start)
    .map((p) => ({ type: "rect", xref: "x", yref: "paper", x0: start && p.start < start ? start : p.start, x1: p.end, y0: 0, y1: 1, fillcolor: fill, line: { width: 0 }, layer: "below" }));
}

interface Props {
  keys: string[];
  defaultRange?: RangeId;
  defaultTransform?: string;
  allowTransforms?: boolean;
  height?: number;
  title?: string;
  showMeta?: boolean;
  asOf?: string | null;
  labels?: Record<string, string>;
  /** Chart-specific explanation, shown first in the "How to read" guide. */
  howTo?: React.ReactNode;
}

interface MultiResp { transform: string; transform_label: string; series: { indicator: IndicatorMeta; points: Point[]; value_type: string }[] }

export default function TimeSeriesChart({ keys, defaultRange = "10y", defaultTransform = "level", allowTransforms = true, height = 320, title, showMeta = true, asOf = null, labels, howTo }: Props) {
  const [range, setRange] = useState<RangeId>(defaultRange);
  const [transform, setTransform] = useState<string>(defaultTransform);
  const start = startFor(range);
  const qs = new URLSearchParams({ keys: keys.join(","), transform });
  if (start) qs.set("start", start);
  const single = keys.length === 1;
  const path = asOf && single
    ? `/indicators/${keys[0]}/observations?transform=${transform}${start ? `&start=${start}` : ""}&as_of=${asOf}`
    : `/series?${qs.toString()}`;
  const { data, error, loading } = useApi<any>(path);
  const recessions = useRecessions();

  const series: MultiResp["series"] = useMemo(() => {
    if (!data) return [];
    if (data.series) return data.series;
    return [{ indicator: data.indicator, points: data.points, value_type: data.value_type }];
  }, [data]);

  const traces = useMemo(
    () =>
      series.map((s, i) => ({
        type: "scatter" as const,
        mode: "lines" as const,
        name: labels?.[s.indicator.key] ?? s.indicator.name,
        x: s.points.map((p) => p[0]),
        y: s.points.map((p) => p[1]),
        connectgaps: false, // gaps in the data stay visible
        line: { width: 2, color: cssVar(SERIES[i % SERIES.length]) },
        hovertemplate: `%{y:,.4~f}<extra>${labels?.[s.indicator.key] ?? s.indicator.name}</extra>`,
      })),
    [series, labels],
  );

  const firstMeta = series[0]?.indicator;
  const transformLabel = data?.transform_label;
  const unitLabel = transform === "level" ? firstMeta?.units ?? "" : transformLabel ?? "";
  const derived = transform !== "level";
  const layout = useMemo(() => ({ shapes: recessionShapes(recessions, start) as any }), [recessions, start]);

  const csvHref = single ? `${API}/indicators/${keys[0]}/observations?format=csv&transform=${transform}${start ? `&start=${start}` : ""}${asOf ? `&as_of=${asOf}` : ""}` : null;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        {title ? <div className="text-[13px] font-medium">{title}</div> : <div />}
        <div className="flex flex-wrap gap-3 items-center">
          {allowTransforms && <Segmented options={TRANSFORMS.map((t) => ({ id: t.id, label: t.label }))} value={transform} onChange={setTransform} />}
          <Segmented options={RANGES.map((r) => ({ id: r.id, label: r.label }))} value={range} onChange={setRange} />
          {csvHref && <a className="btn" href={csvHref}>CSV</a>}
        </div>
      </div>
      {error ? (
        <div className="text-sm" style={{ color: "var(--critical-text)" }}>{error}</div>
      ) : loading && !data ? (
        <div className="text-sm muted" style={{ height }}>Loading…</div>
      ) : traces.every((t) => t.x.length === 0) ? (
        <div className="text-sm muted flex items-center justify-center" style={{ height }}>No observations in this range{firstMeta?.status === "not_loaded" ? " — data not loaded yet" : ""}.</div>
      ) : (
        <Chart data={traces} layout={layout} height={height} yTitle={unitLabel} />
      )}
      {showMeta && firstMeta && (
        <div className="text-[11px] faint mt-1 leading-relaxed">
          {series.map((s) => (
            <div key={s.indicator.key}>
              <span className="muted">{s.indicator.name}</span> · {s.indicator.units} · {s.indicator.frequency}
              {s.indicator.seasonal_adjustment ? ` · ${s.indicator.seasonal_adjustment}` : ""} · {sourceLine(s.indicator)} · updated {fmtDateTime(s.indicator.last_successful_update)}
            </div>
          ))}
          <div>
            {derived ? <><b>Derived:</b> {transformLabel}, calculated by this platform from published values. </> : null}
            {asOf ? <><b>Vintage:</b> values as published on {asOf}. </> : null}
            Shaded areas: NBER-dated U.S. recessions. Gaps are missing source observations (never filled).
          </div>
        </div>
      )}
      <TimeSeriesGuide transform={transform} units={transform === "level" ? firstMeta?.units ?? "" : ""} multi={keys.length > 1} range={range} extra={howTo}
        latest={(() => { const pts = series[0]?.points.filter((p) => p[1] !== null) ?? []; const l = pts[pts.length - 1]; return l ? { value: l[1] as number, date: l[0] } : null; })()} />
    </div>
  );
}
