"use client";
import { useMemo } from "react";
import { useApi } from "@/lib/api";
import Chart, { SERIES, cssVar } from "../Chart";
import { Panel } from "../Common";
import TimeSeriesChart from "../TimeSeriesChart";
import HowToRead from "../HowToRead";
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
        <HowToRead>
          <p><b>This is not a time chart.</b> The x-axis is <b>how long the loan lasts</b> (maturity), from 1 month to 30 years; the y-axis is the <b>interest rate</b> (yield, % per year) the U.S. government pays to borrow for that long.</p>
          <p>Each line is the whole curve on one date: today (solid), one year ago (dashed) and two years ago (dotted). A line that moved up means borrowing got more expensive at those maturities.</p>
          <p><b>Normal shape:</b> rising to the right, because lenders usually want more for tying money up longer. <b>Inverted:</b> short maturities above long ones; markets expect rates to fall, and historically this has often come before recessions, but not on a fixed schedule.</p>
        </HowToRead>
      </Panel>
      <Panel title="Curve spreads over time">
        <TimeSeriesChart keys={["spread_10y_2y", "spread_10y_3m"]} defaultRange="30y" allowTransforms={false} height={244}
          labels={{ spread_10y_2y: "10Y − 2Y", spread_10y_3m: "10Y − 3M" }}
          howTo={<>Each line is the 10-year yield minus a shorter yield, in percentage points. Above 0 = normal curve; <b>below 0 = inverted</b>. Shaded bands show that inversions have usually come months to a couple of years before recessions, and that the timing varies.</>} />
      </Panel>
    </div>
  );
}
