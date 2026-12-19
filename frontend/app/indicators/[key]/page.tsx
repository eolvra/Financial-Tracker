"use client";
import { useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useApi } from "@/lib/api";
import type { Card, Period } from "@/lib/types";
import { ErrorBox, Loading, Panel } from "@/components/Common";
import StatusBadge, { ListingBadge } from "@/components/StatusBadge";
import TimeSeriesChart from "@/components/TimeSeriesChart";
import Chart, { SERIES, cssVar } from "@/components/Chart";
import { fmtBig, fmtChange, fmtDate, fmtDateTime, fmtNum, ordinal } from "@/lib/format";
import { sourceLine } from "@/components/IndicatorCard";

interface Issue { id: number; check: string; severity: string; observation_date: string | null; detail: string; created_at: string }
interface Cycles { basis: string; series: { id: string; label: string; kind: string; anchor: string; points: [number, number][] }[]; unavailable?: { label: string }[] }

function CycleCompare({ k, defaultIds }: { k: string; defaultIds: string[] }) {
  const { data: periods } = useApi<Period[]>("/reference/periods");
  const [ids, setIds] = useState<string[]>(defaultIds);
  const { data } = useApi<Cycles>(`/analytics/cycles?key=${k}&periods=${ids.join(",")}&months_before=12&months_after=36`);
  const traces = (data?.series ?? []).map((s) => ({
    type: "scatter" as const, mode: "lines" as const, name: s.label,
    x: s.points.map((p) => p[0]), y: s.points.map((p) => p[1]),
    line: { width: s.id === "latest" ? 3 : 2, color: s.id === "latest" ? cssVar("--text-primary") : cssVar(SERIES[(periods ?? []).findIndex((p) => p.id === s.id) % SERIES.length]) },
    hovertemplate: `Month %{x}: %{y:.2f}<extra>${s.label}</extra>`,
  }));
  return (
    <Panel title="Compare with past cycles" note={<>Month 0 = first month of each period ({data?.basis}). Recessions are NBER-dated (peak month to trough month); market episodes are S&P 500 peak-to-trough drawdowns and are not recessions. “Latest” is aligned so its most recent month is month 0; it does not imply a new episode has begun. {data?.unavailable?.length ? `No data for: ${data.unavailable.map((u) => u.label).join(", ")}.` : ""}</>}>
      <div className="flex flex-wrap gap-1 mb-2">
        {(periods ?? []).map((p) => (
          <button key={p.id} className="btn" aria-pressed={ids.includes(p.id)}
            onClick={() => setIds((cur) => cur.includes(p.id) ? cur.filter((x) => x !== p.id) : cur.length >= 6 ? cur : [...cur, p.id])}>{p.label}</button>
        ))}
      </div>
      {traces.length ? <Chart data={traces} height={280} xType="linear" layout={{ xaxis: { title: { text: "Months from start of period" } } as any }} /> : <div className="muted text-sm">No data for the selected periods.</div>}
    </Panel>
  );
}

export default function IndicatorPage() {
  const { key } = useParams<{ key: string }>();
  const { data: c, error } = useApi<Card>(`/indicators/${key}`);
  const { data: issues } = useApi<Issue[]>(`/quality/issues?key=${key}`);
  const [asOf, setAsOf] = useState<string>("");
  const [showTable, setShowTable] = useState(false);
  const { data: obs } = useApi<{ points: [string, number | null][] }>(showTable ? `/indicators/${key}/observations` : null);
  const recent = useMemo(() => (obs?.points ?? []).slice(-60).reverse(), [obs]);

  if (error) return <ErrorBox error={error} />;
  if (!c) return <Loading what="indicator" />;
  const s = c.summary;
  const basis = s.change_basis === "percentage points" ? "pp" : "pct";
  const meta: [string, React.ReactNode][] = [
    ["Indicator", c.name],
    ["Original publisher", c.publisher ?? "— (read on next refresh)"],
    ["Release", c.release_name ?? "—"],
    ["Distributed by", `${c.source.name} (${c.source.organization})`],
    ["Series identifier", c.series_id ?? "—"],
    ["Source URL", c.source_url ? <a className="link" href={c.source_url} target="_blank" rel="noreferrer">{c.source_url}</a> : "—"],
    ["Units", c.units],
    ["Frequency", c.frequency],
    ["Seasonal adjustment", c.seasonal_adjustment ?? "—"],
    ["Data category", c.listing === "commercial" ? "Commercial listing data (not official statistics)" : c.listing === "model" ? "Model output published by the source" : "Official statistics / market data"],
    ["Observation range", `${fmtDate(c.first_observation_date)} – ${fmtDate(c.last_observation_date)}`],
    ["Source last updated", fmtDateTime(c.source_last_updated)],
    ["Last retrieval", fmtDateTime(c.last_retrieved_at)],
    ["Last successful update", fmtDateTime(c.last_successful_update)],
    ["Revision status", c.last_revision_at ? `Revised by source, detected ${fmtDateTime(c.last_revision_at)}` : c.track_vintages ? "Full ALFRED vintage history stored" : "Revisions tracked from first load onward"],
    ["Quality status", <span key="q"><StatusBadge status={c.status} /> <span className="muted">{c.status_notes}</span></span>],
  ];
  return (
    <div className="flex flex-col gap-4">
      <div>
        <div className="text-[11px] faint mb-1">{c.dashboards.map((d) => <Link key={d} className="link mr-2" href={`/${d}`}>{d}</Link>)}</div>
        <div className="flex items-center gap-3 flex-wrap">
          <h1 className="text-xl font-semibold tracking-tight">{c.name}</h1>
          <StatusBadge status={c.status} title={c.status_notes} />
          <ListingBadge listing={c.listing} />
        </div>
        <div className="text-[12px] faint mt-1">{sourceLine(c)} · {c.units} · {c.frequency}</div>
      </div>

      {!c.available ? (
        <Panel title="Unavailable"><div className="text-sm muted">{c.unavailable_reason}</div></Panel>
      ) : !s.available ? (
        <Panel title="No data yet"><div className="text-sm muted">{c.last_error ? `Last attempt failed: ${c.last_error}` : "This indicator has not been loaded. Run a refresh."}</div></Panel>
      ) : (
        <>
          <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))" }}>
            <div className="card p-3"><div className="text-[11px] faint">Latest ({fmtDate(s.latest_date, c.frequency_code)})</div><div className="text-2xl font-semibold num">{fmtBig(s.latest, c.units_short)}</div></div>
            {Object.entries(s.changes ?? {}).map(([k, ch]) => (
              <div key={k} className="card p-3" title={`From ${fmtNum(ch.from_value)} on ${ch.from_date}`}>
                <div className="text-[11px] faint">Change {k === "prev" ? "vs prior period" : `over ${k}`}</div>
                <div className="text-lg num">{basis === "pp" ? fmtChange(ch.abs, "pp") : fmtChange(ch.pct, "pct")}</div>
                <div className="text-[10.5px] faint">since {fmtDate(ch.from_date, c.frequency_code)}</div>
              </div>
            ))}
          </div>
          {s.interpretation && <div className="card p-3 text-[13px]"><b>Historical context: </b>{s.interpretation} <span className="faint">(Rule-based description of the data; not a forecast.)</span></div>}
          <Panel title="History" right={c.track_vintages ? (
            <label className="text-[12px] flex items-center gap-2 muted">As published on <input type="date" className="input" value={asOf} onChange={(e) => setAsOf(e.target.value)} />{asOf && <button className="btn" onClick={() => setAsOf("")}>Latest</button>}</label>
          ) : undefined}>
            <TimeSeriesChart keys={[c.key]} defaultRange="20y" height={360} asOf={asOf || null} />
          </Panel>
          <div className="grid gap-3 lg:grid-cols-2">
            <Panel title={s.percentile_basis === "yoy" ? "12-month change vs history" : "Current reading vs history"} note={<>Percentile = share of observations in the window below the latest value. Classification: ≥90 very high, ≥75 high, 25–75 normal, ≤25 low, ≤10 very low.{s.percentile_basis === "yoy" ? " This series trends upward over time, so the table ranks its year-over-year % change (derived) rather than its level." : ""}</>}>
              {s.percentile_basis === "yoy" && s.yoy && (
                <>
                  <div className="text-[12px] muted mb-1">Latest 12-month change: <b className="num">{s.yoy.latest.toFixed(2)}%</b> ({fmtDate(s.yoy.date, c.frequency_code)})</div>
                  <table className="data mb-3">
                    <thead><tr><th>Window</th><th>Mean</th><th>Median</th><th>Min</th><th>Max</th><th>Percentile</th><th>Reading</th></tr></thead>
                    <tbody>
                      {Object.entries(s.yoy.history).map(([w, h]) => (
                        <tr key={w}>
                          <td>{w === "full" ? `All (since ${h.start.slice(0, 4)})` : `Last ${w.replace("y", " years")}`}</td>
                          <td className="num">{fmtNum(h.mean)}%</td><td className="num">{fmtNum(h.median)}%</td>
                          <td className="num" title={h.min_date}>{fmtNum(h.min)}%</td><td className="num" title={h.max_date}>{fmtNum(h.max)}%</td>
                          <td className="num">{h.percentile === null ? "—" : ordinal(h.percentile)}</td><td>{h.classification}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="text-[11px] faint mb-1">Level of the series:</div>
                </>
              )}
              <table className="data">
                <thead><tr><th>Window</th><th>Mean</th><th>Median</th><th>Min</th><th>Max</th><th>Percentile</th><th>Reading</th></tr></thead>
                <tbody>
                  {Object.entries(s.history ?? {}).map(([w, h]) => (
                    <tr key={w}>
                      <td>{w === "full" ? `All (since ${h.start.slice(0, 4)})` : `Last ${w.replace("y", " years")}`}</td>
                      <td className="num">{fmtNum(h.mean)}</td><td className="num">{fmtNum(h.median)}</td>
                      <td className="num" title={h.min_date}>{fmtNum(h.min)}</td><td className="num" title={h.max_date}>{fmtNum(h.max)}</td>
                      <td className="num">{h.percentile === null ? "—" : ordinal(h.percentile)}</td><td>{h.classification}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {s.trend_3m && <div className="text-[12px] muted mt-2">3-month trend: <b>{s.trend_3m.direction}</b> ({s.trend_3m.move_basis === "percent" ? `${fmtNum(s.trend_3m.move ?? s.trend_3m.change)}%` : fmtNum(s.trend_3m.change)} vs a typical 3-month move of {fmtNum(s.trend_3m.typical_3m_move)}{s.trend_3m.move_basis === "percent" ? "%" : ""}). <span className="faint">{s.trend_3m.rule}</span></div>}
            </Panel>
            <Panel title="About this indicator">
              <dl className="text-[12.5px] leading-relaxed flex flex-col gap-2">
                {c.description && <div><dt className="font-medium">What it measures</dt><dd className="muted">{c.description}</dd></div>}
                {c.why_it_matters && <div><dt className="font-medium">Why it matters</dt><dd className="muted">{c.why_it_matters}</dd></div>}
                {c.limitations && <div><dt className="font-medium">Limitations</dt><dd className="muted">{c.limitations}</dd></div>}
                {!c.description && !c.why_it_matters && <div className="faint">No catalog description yet. Source notes are below.</div>}
              </dl>
            </Panel>
          </div>
          <CycleCompare k={c.key} defaultIds={["rec_2001", "rec_2007", "rec_2020"]} />
        </>
      )}

      <div className="grid gap-3 lg:grid-cols-2">
        <Panel title="Source and audit metadata">
          <table className="data"><tbody>{meta.map(([k, v]) => <tr key={k}><td className="faint w-44">{k}</td><td>{v}</td></tr>)}</tbody></table>
        </Panel>
        <Panel title="Data-quality findings (latest run)">
          {(issues ?? []).length === 0 ? <div className="text-sm muted">No open findings.</div> : (
            <ul className="text-[12px] flex flex-col gap-2">
              {issues!.map((i) => <li key={i.id}><span className="uppercase text-[10px] mr-1" style={{ color: i.severity === "error" ? "var(--critical-text)" : "var(--text-secondary)" }}>{i.severity} · {i.check.replace("_", " ")}</span> {i.detail}</li>)}
            </ul>
          )}
        </Panel>
      </div>
      {s.available && (
        <Panel title="Observations" right={<button className="btn" onClick={() => setShowTable((v) => !v)}>{showTable ? "Hide" : "Show latest 60"}</button>}>
          {showTable && (
            <table className="data"><thead><tr><th>Date</th><th className="text-right">Value ({c.units_short || c.units})</th></tr></thead>
              <tbody>{recent.map(([d, v]) => <tr key={d}><td className="num">{d}</td><td className="num text-right">{v === null ? <span className="faint">missing in source</span> : fmtNum(v, undefined, 4)}</td></tr>)}</tbody>
            </table>
          )}
        </Panel>
      )}
    </div>
  );
}
