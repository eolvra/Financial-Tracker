"use client";
import { useState } from "react";
import { apiGet } from "@/lib/api";
import { Panel } from "../Common";
import TimeSeriesChart from "../TimeSeriesChart";
import { fmtDate } from "@/lib/format";

interface Result { amount: number; from_month: string; to_month: string; equivalent_amount: number; cumulative_price_change_pct: number; purchasing_power_change_pct: number; annualized_inflation_pct: number; index: string; note: string }

export default function PurchasingPower() {
  const [amount, setAmount] = useState("100");
  const [from, setFrom] = useState("2000-01-01");
  const [to, setTo] = useState("");
  const [index, setIndex] = useState("cpi");
  const [res, setRes] = useState<Result | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const run = () => {
    setErr(null);
    const q = new URLSearchParams({ amount, from_date: from, index });
    if (to) q.set("to_date", to);
    apiGet<Result>(`/calculators/purchasing-power?${q}`).then(setRes).catch((e) => { setRes(null); setErr(e.message); });
  };
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Panel title="Purchasing power calculator" note="Derived calculation using published monthly price-index values (no interpolation). Results describe the average urban consumer basket, not any one household.">
        <div className="flex flex-wrap gap-2 items-end text-[12px]">
          <label className="flex flex-col gap-1">Amount ($)<input className="input w-28" value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" /></label>
          <label className="flex flex-col gap-1">From month<input className="input" type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
          <label className="flex flex-col gap-1">To month (blank = latest)<input className="input" type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>
          <label className="flex flex-col gap-1">Price index
            <select className="input" value={index} onChange={(e) => setIndex(e.target.value)}>
              <option value="cpi">CPI-U (all items)</option><option value="core_cpi">Core CPI</option><option value="pce_price">PCE price index</option>
            </select>
          </label>
          <button className="btn" style={{ padding: "5px 14px" }} onClick={run}>Calculate</button>
        </div>
        {err && <div className="text-sm mt-3" style={{ color: "var(--critical-text)" }}>{err}</div>}
        {res && (
          <div className="mt-4 grid grid-cols-2 gap-3 text-[13px]">
            <div className="col-span-2 text-[15px]">
              <b className="num">${res.amount.toLocaleString()}</b> in {fmtDate(res.from_month, "m")} buys about as much as <b className="num">${res.equivalent_amount.toLocaleString(undefined, { maximumFractionDigits: 2 })}</b> in {fmtDate(res.to_month, "m")}.
            </div>
            <div><div className="faint text-[11px]">Cumulative price increase</div><div className="num">{res.cumulative_price_change_pct.toFixed(1)}%</div></div>
            <div><div className="faint text-[11px]">Change in purchasing power of a dollar</div><div className="num">{res.purchasing_power_change_pct.toFixed(1)}%</div></div>
            <div><div className="faint text-[11px]">Average annual inflation</div><div className="num">{res.annualized_inflation_pct.toFixed(2)}% per year</div></div>
            <div><div className="faint text-[11px]">Index</div><div>{res.index}</div></div>
          </div>
        )}
      </Panel>
      <Panel title="Wages vs prices" note="Average hourly earnings (nominal) and CPI-U, both rebased to 100 at the start of the range. When the wage line is above the price line, pay has outpaced prices since that date. Composition effects (e.g. 2020 job losses concentrated in low-wage jobs) can distort the average.">
        <TimeSeriesChart keys={["avg_hourly_earnings", "cpi"]} defaultTransform="index_100" defaultRange="max" allowTransforms={false} height={250}
          howTo={<>Average pay per hour and consumer prices, both starting at 100. When the wage line is <b>above</b> the price line, pay has grown faster than prices since the start, so the average worker can buy more; below means they can buy less.</>}
          labels={{ avg_hourly_earnings: "Average hourly earnings (nominal)", cpi: "Consumer prices (CPI-U)" }} />
      </Panel>
    </div>
  );
}
