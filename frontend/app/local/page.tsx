"use client";
/* Local housing: states and metro areas. Pick up to four places of one level and compare
   them with the U.S.; rankings below. Every figure is a stored, published value except the
   two ratios, which are derived from two ACS estimates and labelled as such. */
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { apiGet, useApi } from "@/lib/api";
import Chart, { SERIES, cssVar } from "@/components/Chart";
import { ErrorBox, Loading, PageHeader, Panel, Segmented } from "@/components/Common";
import StatusBadge from "@/components/StatusBadge";
import { fmtDate, fmtNum } from "@/lib/format";
import type { Status } from "@/lib/types";

type Level = "state" | "metro";
type Metric = "hpi" | "hpi_at" | "home_value" | "rent" | "income";
interface Place { code: string; name: string; level: string; metrics: string[] }
interface Block {
  key: string; name: string; label: string; units: string; units_short: string; frequency: string; status: Status; source: string | null;
  description: string | null; limitations: string | null; notes: string | null;
  latest: number | null; latest_date: string | null; change_1y_pct: number | null; change_5y_pct: number | null;
  points: [string, number | null][];
  us: { key: string; latest: number | null; latest_date: string | null; change_1y_pct: number | null; change_5y_pct: number | null; points: [string, number | null][] } | null;
}
interface Derived { label: string; units: string; derived: true; note: string; latest: number | null; latest_date: string | null; us_latest: number | null; points: [string, number | null][]; us_points: [string, number | null][] }
interface Detail { code: string; name: string; level: string; metrics: Partial<Record<Metric, Block>>; derived: Record<string, Derived>; notes: string[] }
interface RankRow { code: string; name: string; level: string; latest: number | null; latest_date: string; change_1y_pct: number | null; change_5y_pct: number | null; status: Status }
interface Rankings { metric: string; label: string; level: string; rows: RankRow[]; basis: string; note?: string; us: { latest: number | null; latest_date: string; change_1y_pct: number | null; change_5y_pct: number | null } | null }

const MAX = 4;
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(1)}%`);
const usd = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `$${Math.round(v).toLocaleString("en-US")}`);

/** Rebase each series to 100 at the first date all of them (and the U.S.) have data. */
function rebase(series: { name: string; points: [string, number | null][] }[], startYear: number) {
  const valid = series.map((s) => s.points.filter((p) => p[1] !== null && p[0] >= `${startYear}`));
  const starts = valid.map((v) => (v.length ? v[0][0] : null));
  if (!starts.length || starts.some((s) => !s)) return { base: null as string | null, out: series.map(() => [] as [string, number][]) };
  const base = starts.reduce((a, b) => (a! > b! ? a : b))!;
  const out = valid.map((v) => {
    const b = v.find((p) => p[0] >= base);
    return b ? v.filter((p) => p[0] >= base).map((p) => [p[0], ((p[1] as number) / (b[1] as number)) * 100] as [string, number]) : [];
  });
  return { base, out };
}

export default function LocalHousing() {
  const [level, setLevel] = useState<Level>("state");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [slots, setSlots] = useState<Record<string, number>>({});
  const [details, setDetails] = useState<Record<string, Detail>>({});
  const [years, setYears] = useState("10");
  const [rankMetric, setRankMetric] = useState<Metric>("hpi");
  const { data: places, error } = useApi<Place[]>(`/locations?level=${level}`);
  const hpiMetric: Metric = level === "state" ? "hpi" : "hpi_at";
  const { data: ranks } = useApi<Rankings>(`/locations/rankings?metric=${rankMetric === "hpi" || rankMetric === "hpi_at" ? hpiMetric : rankMetric}&level=${level}`);

  useEffect(() => { setSelected([]); setSlots({}); setRankMetric(level === "state" ? "hpi" : "hpi_at"); }, [level]);
  useEffect(() => {
    selected.filter((c) => !details[c]).forEach((c) => apiGet<Detail>(`/locations/${c}`).then((d) => setDetails((x) => ({ ...x, [c]: d }))).catch(() => {}));
  }, [selected, details]);

  const toggle = (code: string) => {
    if (selected.includes(code)) {
      setSelected(selected.filter((x) => x !== code));
      setSlots(({ [code]: _drop, ...rest }) => rest);
    } else if (selected.length < MAX) {
      const used = new Set(selected.map((x) => slots[x]));
      const free = [...Array(MAX).keys()].find((i) => !used.has(i)) ?? 0;
      setSelected([...selected, code]);
      setSlots({ ...slots, [code]: free });
    }
  };

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (places ?? []).filter((p) => !q || p.name.toLowerCase().includes(q) || p.code.toLowerCase().includes(q)).slice(0, 60);
  }, [places, query]);

  const chosen = selected.map((c) => details[c]).filter(Boolean) as Detail[];
  const hpiSeries = chosen.map((d) => ({ d, b: d.metrics[hpiMetric] })).filter((x) => x.b);
  const usHpi = hpiSeries[0]?.b?.us;
  const startYear = new Date().getFullYear() - Number(years);
  const { base, out } = rebase([...hpiSeries.map((x) => ({ name: x.d.name, points: x.b!.points })), ...(usHpi ? [{ name: "United States", points: usHpi.points }] : [])], startYear);
  const traces = [
    ...hpiSeries.map((x, i) => ({
      type: "scatter" as const, mode: "lines" as const, name: x.d.name, connectgaps: false,
      x: out[i].map((p) => p[0]), y: out[i].map((p) => p[1]),
      line: { width: 2, color: cssVar(SERIES[slots[x.d.code] ?? 0]) }, hovertemplate: `%{y:.1f}<extra>${x.d.name}</extra>`,
    })),
    ...(usHpi ? [{
      type: "scatter" as const, mode: "lines" as const, name: "United States", connectgaps: false,
      x: out[out.length - 1].map((p) => p[0]), y: out[out.length - 1].map((p) => p[1]),
      line: { width: 2, dash: "dot", color: cssVar("--text-muted") }, hovertemplate: "%{y:.1f}<extra>United States</extra>",
    }] : []),
  ];

  if (error) return <ErrorBox error={error} />;
  const empty = places && places.length === 0;
  return (
    <div className="flex flex-col gap-4">
      <PageHeader title="Local housing" subtitle="Home prices, rents and incomes by state and metro area, compared with the United States. Official sources only: FHFA house price indexes and Census American Community Survey estimates."
        right={<Link className="link text-[12px]" href="/housing">← National housing dashboard</Link>} />
      {empty && (
        <div className="rounded-lg border p-3 text-sm" style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}>
          <b>No local data loaded yet.</b> The worker loads it on first start and every morning; or run <code>docker compose exec backend python -m app.cli refresh-local</code>. Census data needs <code>CENSUS_API_KEY</code>.
        </div>
      )}
      <div className="grid gap-3 lg:grid-cols-[1fr_2fr]">
        <Panel title="Choose places to compare" right={<Segmented options={[{ id: "state", label: "States" }, { id: "metro", label: "Metro areas" }]} value={level} onChange={(v) => setLevel(v as Level)} />}
          note={`Select up to ${MAX}. Comparisons stay within one level because states and metros use different FHFA indexes.`}>
          <input className="w-full mb-2 px-2 py-1 rounded border text-[13px]" style={{ background: "var(--surface-2)", borderColor: "var(--border)" }}
            placeholder={level === "state" ? "Search states…" : "Search metro areas (e.g. Austin, Phoenix)…"} value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search places" />
          {!places ? <Loading what="places" /> : (
            <div className="flex flex-wrap gap-1 max-h-[260px] overflow-auto">
              {matches.map((p) => (
                <button key={p.code} className="btn" aria-pressed={selected.includes(p.code)} onClick={() => toggle(p.code)}
                  title={p.level === "metro_division" ? "FHFA metropolitan division" : p.code}>
                  {p.name}{p.level === "metro_division" ? " (division)" : ""}
                </button>
              ))}
              {places.length > matches.length && <div className="text-[11px] faint w-full mt-1">Showing {matches.length} of {places.length}. Type to narrow the list.</div>}
            </div>
          )}
        </Panel>
        <Panel title="Home price change, rebased" right={<Segmented options={[{ id: "5", label: "5Y" }, { id: "10", label: "10Y" }, { id: "20", label: "20Y" }]} value={years} onChange={setYears} />}
          note={<>{level === "state" ? "FHFA purchase-only index (seasonally adjusted)." : "FHFA all-transactions index (includes refinance appraisals; not seasonally adjusted)."} Each line = 100 at {base ? fmtDate(base) : "the common start"}; index levels are not comparable between places, changes are. Dotted line: United States.</>}>
          {selected.length === 0 ? <div className="text-sm muted h-[300px] flex items-center justify-center">Pick a place, or click one in the rankings below.</div>
            : traces.some((t) => t.x.length) ? <Chart data={traces} height={300} yTitle={`Index, ${base ? base.slice(0, 4) : "start"} = 100`} />
            : <div className="text-sm muted h-[300px] flex items-center justify-center">{chosen.length < selected.length ? "Loading…" : "No FHFA index for this selection (FHFA publishes the largest metros only by division)."}</div>}
        </Panel>
      </div>

      {chosen.length > 0 && (
        <Panel title="Side by side" note={<>ACS values are survey estimates in each year's dollars (latest year shown); 2020 is missing because the Census Bureau did not publish standard 1-year estimates for it. <b>Price-to-income</b> and <b>rent-to-income</b> are derived by the platform from two ACS estimates for the same place and year.</>}>
          <div className="overflow-auto">
            <table className="data">
              <thead><tr><th></th>{chosen.map((d) => <th key={d.code}><span className="inline-block w-2 h-2 rounded-full mr-1" style={{ background: cssVar(SERIES[slots[d.code] ?? 0]) }} />{d.name}</th>)}<th>United States</th></tr></thead>
              <tbody>
                {([
                  [hpiMetric, "Home prices, 1-year change", (b: Block) => pct(b.change_1y_pct), (b: Block) => pct(b.us?.change_1y_pct)],
                  [hpiMetric, "Home prices, 5-year change", (b: Block) => pct(b.change_5y_pct), (b: Block) => pct(b.us?.change_5y_pct)],
                  ["home_value", "Median home value", (b: Block) => usd(b.latest), (b: Block) => usd(b.us?.latest)],
                  ["rent", "Median gross rent (monthly)", (b: Block) => usd(b.latest), (b: Block) => usd(b.us?.latest)],
                  ["income", "Median household income", (b: Block) => usd(b.latest), (b: Block) => usd(b.us?.latest)],
                ] as [Metric, string, (b: Block) => string, (b: Block) => string][]).map(([m, label, val, usVal]) => {
                  const first = chosen.find((d) => d.metrics[m]);
                  return (
                    <tr key={label}>
                      <td>{label}{first?.metrics[m]?.latest_date && <span className="faint text-[11px]"> · {fmtDate(first.metrics[m]!.latest_date, m.startsWith("hpi") ? "q" : "a")}</span>}</td>
                      {chosen.map((d) => <td key={d.code} className="num">{d.metrics[m] ? val(d.metrics[m]!) : "—"}</td>)}
                      <td className="num faint">{first?.metrics[m] ? usVal(first.metrics[m]!) : "—"}</td>
                    </tr>
                  );
                })}
                <tr>
                  <td>Price-to-income <span className="faint text-[11px]">(derived)</span></td>
                  {chosen.map((d) => <td key={d.code} className="num">{d.derived.price_to_income ? `${fmtNum(d.derived.price_to_income.latest, null, 1)}×` : "—"}</td>)}
                  <td className="num faint">{chosen[0]?.derived.price_to_income?.us_latest != null ? `${fmtNum(chosen[0].derived.price_to_income.us_latest, null, 1)}×` : "—"}</td>
                </tr>
                <tr>
                  <td>Rent-to-income <span className="faint text-[11px]">(derived)</span></td>
                  {chosen.map((d) => <td key={d.code} className="num">{d.derived.rent_to_income ? `${fmtNum(d.derived.rent_to_income.latest, null, 1)}%` : "—"}</td>)}
                  <td className="num faint">{chosen[0]?.derived.rent_to_income?.us_latest != null ? `${fmtNum(chosen[0].derived.rent_to_income.us_latest, null, 1)}%` : "—"}</td>
                </tr>
                <tr>
                  <td>Data status</td>
                  {chosen.map((d) => <td key={d.code}>{d.metrics[hpiMetric] ? <StatusBadge status={d.metrics[hpiMetric]!.status} /> : "—"}</td>)}
                  <td />
                </tr>
              </tbody>
            </table>
          </div>
        </Panel>
      )}

      <Panel title={`Rankings: ${level === "state" ? "states" : "metro areas"}`}
        right={<Segmented options={[{ id: hpiMetric, label: "Home prices" }, { id: "home_value", label: "Home value" }, { id: "rent", label: "Rent" }, { id: "income", label: "Income" }]} value={rankMetric} onChange={(v) => setRankMetric(v as Metric)} />}
        note={<>{ranks?.basis} {ranks?.us && <>United States: {pct(ranks.us.change_1y_pct)} over 1 year, {pct(ranks.us.change_5y_pct)} over 5 years.</>} Click a row to add it to the comparison.</>}>
        {!ranks ? <Loading what="rankings" /> : ranks.rows.length === 0 ? <div className="text-sm muted">{ranks.note ?? "No data loaded for this level yet."}</div> : (
          <div className="max-h-[480px] overflow-auto">
            <table className="data">
              <thead><tr><th>#</th><th>{level === "state" ? "State" : "Metro area"}</th><th className="text-right">Latest</th><th>As of</th><th className="text-right">1-year change</th><th className="text-right">5-year change</th><th>Status</th></tr></thead>
              <tbody>{ranks.rows.map((r, i) => (
                <tr key={r.code} className="cursor-pointer" onClick={() => toggle(r.code)} style={{ background: selected.includes(r.code) ? "var(--surface-2)" : undefined }}>
                  <td className="num faint">{i + 1}</td>
                  <td>{r.name}{r.level === "metro_division" ? <span className="faint"> (division)</span> : null}</td>
                  <td className="num text-right">{rankMetric.startsWith("hpi") ? fmtNum(r.latest, null, 1) : usd(r.latest)}</td>
                  <td className="num faint">{fmtDate(r.latest_date, rankMetric.startsWith("hpi") ? "q" : "a")}</td>
                  <td className="num text-right">{pct(r.change_1y_pct)}</td>
                  <td className="num text-right">{pct(r.change_5y_pct)}</td>
                  <td><StatusBadge status={r.status} /></td>
                </tr>))}</tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
