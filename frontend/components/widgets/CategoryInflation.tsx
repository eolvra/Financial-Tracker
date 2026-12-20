"use client";
import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import Chart, { cssVar } from "../Chart";
import { Panel, Segmented } from "../Common";
import TimeSeriesChart from "../TimeSeriesChart";
import HowToRead from "../HowToRead";

interface Row { key: string; name: string; available: boolean; yoy_pct?: number | null; cumulative_pct?: number | null; annualized_pct?: number | null; cumulative_from?: string | null; latest_date?: string }

export default function CategoryInflation() {
  const [years, setYears] = useState("10");
  const { data } = useApi<{ categories: Row[]; note: string }>(`/inflation/categories?years=${years}`);
  const rows = useMemo(() => (data?.categories ?? []).filter((r) => r.available && r.cumulative_pct !== null && r.cumulative_pct !== undefined)
    .sort((a, b) => (a.cumulative_pct ?? 0) - (b.cumulative_pct ?? 0)), [data]);
  const missing = (data?.categories ?? []).filter((r) => !r.available || r.cumulative_pct === null);
  const label = (n: string) => n.replace("CPI - ", "").replace("Consumer Price Index for All Urban Consumers (CPI-U)", "All items (CPI-U)").replace("CPI less Food and Energy (Core CPI)", "Core CPI");
  const trace = [{
    type: "bar" as const, orientation: "h" as const,
    x: rows.map((r) => r.cumulative_pct), y: rows.map((r) => label(r.name)),
    marker: { color: rows.map((r) => (r.key === "cpi" || r.key === "core_cpi") ? cssVar("--series-2") : cssVar("--series-1")) },
    text: rows.map((r) => `${(r.cumulative_pct ?? 0).toFixed(1)}%`), textposition: "outside" as const, cliponaxis: false,
    customdata: rows.map((r) => [r.annualized_pct, r.yoy_pct]),
    hovertemplate: "%{y}<br>Cumulative: %{x:.1f}%<br>Average per year: %{customdata[0]:.2f}%<br>Latest 12 months: %{customdata[1]:.2f}%<extra></extra>",
  }];
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Panel title={`Cumulative price increase by category, last ${years} years`}
        right={<Segmented options={["5", "10", "20", "30"].map((y) => ({ id: y, label: `${y}Y` }))} value={years} onChange={setYears} />}
        note={<>{data?.note} Orange bars are the all-items and core benchmarks. {missing.length ? `Not shown (insufficient history or not loaded): ${missing.map((m) => label(m.name)).join(", ")}.` : ""}</>}>
        {rows.length ? <Chart data={trace} height={Math.max(220, rows.length * 26 + 40)} xType="linear" layout={{ hovermode: "closest", margin: { l: 170, r: 50, t: 10, b: 30 }, xaxis: { ticksuffix: "%" } as any, yaxis: { type: "category" } as any }} />
          : <div className="text-sm muted">CPI category data not loaded yet.</div>}
        <HowToRead>
          <p>Each bar is one spending category. Its length is how much <b>prices in that category rose in total</b> over the chosen period (5Y–30Y): 50% means something that cost $100 at the start now costs about $150.</p>
          <p>Bars are sorted from smallest to largest increase. The orange bars (all items and core) are the benchmarks: categories to their right rose faster than prices overall. Hover a bar for the average yearly rate and the last 12 months.</p>
        </HowToRead>
      </Panel>
      <Panel title="Headline vs core inflation (year-over-year)" note="Year-over-year % change derived from the CPI-U and PCE price index levels. Annual inflation rate ≠ cumulative price increase: prices do not fall when inflation slows (disinflation); they fall only when inflation is negative (deflation).">
        <TimeSeriesChart keys={["cpi", "core_cpi", "pce_price", "core_pce_price"]} defaultTransform="yoy_pct" defaultRange="30y" allowTransforms={false} height={260}
          howTo={<>The inflation rate: how much prices rose over the previous 12 months. <b>Headline</b> includes everything; <b>core</b> leaves out food and energy, which jump around, so it shows the underlying trend. CPI and PCE are two different price measures; the Fed&apos;s 2% target refers to PCE.</>}
          labels={{ cpi: "CPI", core_cpi: "Core CPI", pce_price: "PCE", core_pce_price: "Core PCE" }} />
      </Panel>
    </div>
  );
}
