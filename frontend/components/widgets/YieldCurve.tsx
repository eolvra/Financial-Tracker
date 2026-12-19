"use client";
import { useMemo } from "react";
import { useApi } from "@/lib/api";
import Chart, { SERIES, cssVar } from "../Chart";
import { Panel } from "../Common";
import TimeSeriesChart from "../TimeSeriesChart";
import { fmtDate } from "@/lib/format";

interface Curve { label: string; target_date: string; points: { tenor: string; years: number; date: string | null; value: number | null }[] }

export default function YieldCurve() {
  const { data } = useApi<{ available: boolean; as_of: string; curves: Curve[]; source: string }>("/markets/yield-curve?compare=1y,2y");
  const traces = useMemo(
    () =>
      (data?.curves ?? []).map((c, i) => ({
        type: "scatter" as const,
        mode: "lines+markers" as const,
        name: c.label === "Latest" ? `Latest (${fmtDate(c.points.find((p) => p.date)?.date)})` : `${c.label} (${fmtDate(c.target_date)})`,
        x: c.points.map((p) => p.tenor),
        y: c.points.map((p) => p.value),
        connectgaps: false,
        line: { width: 2, color: cssVar(SERIES[i]), dash: i === 0 ? "solid" : i === 1 ? "dash" : "dot" },
        marker: { size: 8 },
        hovertemplate: "%{x}: %{y:.2f}%<extra></extra>",
      })),
    [data],
  );
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Panel title="Treasury yield curve" note={<>Constant-maturity Treasury yields ({data?.source ?? "FRED H.15"}). Maturities with no loaded data are left blank, not estimated. An inverted curve (short yields above long yields) is a recession <i>indicator</i>, not a prediction.</>}>
        {data?.available ? (
          <Chart data={traces} height={280} xType="category" yTitle="Percent" layout={{ hovermode: "closest" }} />
        ) : (
          <div className="text-sm muted h-[280px] flex items-center justify-center">Treasury yields not loaded yet.</div>
        )}
      </Panel>
      <Panel title="Curve spreads over time">
        <TimeSeriesChart keys={["spread_10y_2y", "spread_10y_3m"]} defaultRange="30y" allowTransforms={false} height={244}
          labels={{ spread_10y_2y: "10Y − 2Y", spread_10y_3m: "10Y − 3M" }} />
      </Panel>
    </div>
  );
}
