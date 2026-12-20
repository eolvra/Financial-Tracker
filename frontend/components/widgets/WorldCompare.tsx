"use client";
/* Purchasing power across countries (World Bank, every economy). Countries are listed
   alphabetically and none is featured; the United States is only the reference line/row.
   "Cost of living vs U.S." and "$100 buys" are derived by the platform and labelled so. */
import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import Chart, { SERIES, cssVar } from "../Chart";
import { Loading, Panel, Segmented } from "../Common";
import HowToRead from "../HowToRead";

type Metric = "gdp_pc_ppp" | "consumer_price_level" | "inflation" | "price_level";
interface Val { value: number; year: number }
interface Row { code: string; name: string; latest: Record<string, Val | null>; dollar_100_buys: Val | null }
interface Table { rows: Row[]; notes: string[]; note?: string; derived?: Record<string, string> }
interface SeriesResp { metric: string; label: string; units: string; derived: boolean; description: string | null; limitations: string | null; series: { code: string; name: string; points: [string, number][] }[] }

const MAX = 8;
const METRIC_OPTS: { id: Metric; label: string }[] = [
  { id: "gdp_pc_ppp", label: "GDP per person (PPP)" },
  { id: "consumer_price_level", label: "Cost of living vs U.S." },
  { id: "inflation", label: "Inflation" },
  { id: "price_level", label: "Price level (whole economy)" },
];
const n0 = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 0 });
const yr = (v: Val | null | undefined) => (v ? <span className="faint text-[10px]"> {v.year}</span> : null);
type SortKey = "name" | "gdp" | "col" | "buys" | "infl" | "fx";

function HowTo({ metric }: { metric: Metric }) {
  if (metric === "gdp_pc_ppp") return (
    <HowToRead>
      <p><b>The y-axis</b> is the value of everything a country produces in a year, divided by its population, in <b>international dollars</b>: a currency that buys the same amount in every country as a U.S. dollar buys in the U.S. That removes price differences, so 30,000 in one country buys roughly what $30,000 buys in the U.S.</p>
      <p><b>Reading it:</b> a country at half the U.S. line produces about half as much per person, after adjusting for prices. A rising line means output per person grew (it is not adjusted for inflation over time, so all lines drift up).</p>
      <p><b>Not wages:</b> GDP includes company profits, government and investment, so it is a broad measure of living standards, not take-home pay.</p>
    </HowToRead>
  );
  if (metric === "consumer_price_level") return (
    <HowToRead>
      <p><b>The y-axis</b> compares what the typical household basket costs there with the U.S., after exchanging dollars at the market rate. <b>1.0 = same as the U.S.</b> (the dotted line); <b>0.5 = half the price</b> (your dollar goes twice as far); <b>1.2 = 20% more expensive</b>.</p>
      <p><b>Reading it:</b> when a line falls, that country got cheaper for someone holding dollars, usually because its currency weakened or its prices rose more slowly than U.S. prices.</p>
      <p><b>Derived</b> by the platform from two World Bank series for the same year. It is a national average: big cities cost more than the average, rural areas less.</p>
    </HowToRead>
  );
  if (metric === "inflation") return (
    <HowToRead>
      <p><b>The y-axis</b> is how much consumer prices rose during each year, in percent. 3 means prices were 3% higher than a year earlier; below 0 means prices fell.</p>
      <p><b>Reading it:</b> compare the lines with the dotted U.S. line. A country above it saw its prices rise faster than U.S. prices that year. Very high readings (hyperinflation) can squeeze the scale; hide a country by clicking its name in the legend.</p>
    </HowToRead>
  );
  return (
    <HowToRead>
      <p><b>The y-axis</b> is the price level ratio (derived by the platform from the World Bank&apos;s PPP factor for GDP and the exchange rate): how expensive the whole economy is (including government and investment goods) at market exchange rates. <b>1.0 = U.S. prices</b>; 0.6 = 40% cheaper; 1.3 = 30% more expensive.</p>
      <p>For what households buy, use <b>Cost of living vs U.S.</b> instead; this broader measure is the one economists use to compare economies.</p>
    </HowToRead>
  );
}

export default function WorldCompare() {
  const { data: table } = useApi<Table>("/world/table");
  const [metric, setMetric] = useState<Metric>("gdp_pc_ppp");
  const [selected, setSelected] = useState<string[]>([]);
  const [slots, setSlots] = useState<Record<string, number>>({});
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "name", dir: 1 });
  const codes = selected.join(",");
  const { data: ser } = useApi<SeriesResp>(selected.length ? `/world/series?metric=${metric}&codes=${codes}` : `/world/series?metric=${metric}&codes=US`);

  const toggle = (code: string) => {
    if (code === "US") return;
    if (selected.includes(code)) {
      setSelected(selected.filter((c) => c !== code));
      setSlots(({ [code]: _d, ...rest }) => rest);
    } else if (selected.length < MAX) {
      const used = new Set(selected.map((c) => slots[c]));
      const free = [...Array(MAX).keys()].find((i) => !used.has(i)) ?? 0;
      setSelected([...selected, code]);
      setSlots({ ...slots, [code]: free });
    }
  };

  const rows = table?.rows ?? [];
  const us = rows.find((r) => r.code === "US");
  const others = rows.filter((r) => r.code !== "US");
  const q = query.trim().toLowerCase();
  const sortVal = (r: Row): number | string | null => {
    switch (sort.key) {
      case "gdp": return r.latest.gdp_pc_ppp?.value ?? null;
      case "col": return r.latest.consumer_price_level?.value ?? null;
      case "buys": return r.dollar_100_buys?.value ?? null;
      case "infl": return r.latest.inflation?.value ?? null;
      case "fx": return r.latest.fx_avg?.value ?? null;
      default: return r.name.toLowerCase();
    }
  };
  const shownRows = useMemo(() => others.filter((r) => !q || r.name.toLowerCase().includes(q) || r.code.toLowerCase().includes(q))
    .sort((a, b) => {
      const va = sortVal(a), vb = sortVal(b);
      if (va === null) return 1;
      if (vb === null) return -1;
      return (va < vb ? -1 : va > vb ? 1 : 0) * sort.dir;
    }), [others, q, sort]); // eslint-disable-line react-hooks/exhaustive-deps

  const traces = (ser?.series ?? []).map((s) => {
    const isUS = s.code === "US";
    return {
      type: "scatter" as const, mode: "lines+markers" as const, name: isUS ? "United States" : s.name, connectgaps: false,
      x: s.points.map((p) => p[0]), y: s.points.map((p) => p[1]), marker: { size: 4 },
      line: { width: 2, ...(isUS ? { dash: "dot", color: cssVar("--text-muted") } : { color: cssVar(SERIES[slots[s.code] ?? 0]) }) },
      hovertemplate: `%{x|%Y}: %{y:,.${metric === "gdp_pc_ppp" ? 0 : 2}f}<extra>${isUS ? "United States" : s.name}</extra>`,
    };
  });

  const th = (key: SortKey, label: React.ReactNode, right = true) => (
    <th className={`${right ? "text-right" : ""} cursor-pointer select-none`} onClick={() => setSort((s) => ({ key, dir: s.key === key ? (-s.dir as 1 | -1) : key === "name" ? 1 : -1 }))}
      aria-sort={sort.key === key ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
      {label}{sort.key === key ? (sort.dir === 1 ? " ▲" : " ▼") : ""}
    </th>
  );

  if (!table) return <Loading what="country data" />;
  if (!rows.length) return <div className="card p-4 text-sm muted">{table.note ?? "No country data loaded yet."}</div>;

  return (
    <div className="flex flex-col gap-3">
      <Panel title="Compare countries" right={<Segmented options={METRIC_OPTS} value={metric} onChange={(v) => setMetric(v as Metric)} />}
        note={<>{ser?.description ?? (metric === "price_level" ? table.derived?.price_level : table.derived?.consumer_price_level)} {ser?.limitations} Source: World Bank, World Development Indicators (annual). Dotted line: United States.</>}>
        <div className="flex flex-wrap gap-1 mb-2 items-center">
          {selected.map((c) => {
            const r = rows.find((x) => x.code === c);
            return <button key={c} className="btn" aria-pressed onClick={() => toggle(c)} title="Remove">
              <span className="inline-block w-2 h-2 rounded-full mr-1" style={{ background: cssVar(SERIES[slots[c] ?? 0]) }} />{r?.name ?? c} ×
            </button>;
          })}
          <span className="text-[11px] faint">{selected.length ? `${selected.length} of ${MAX}. ` : ""}Click countries in the table below to add them (up to {MAX}).</span>
        </div>
        {traces.some((t) => t.x.length) ? <Chart data={traces} height={300} yTitle={ser?.units} /> : <div className="text-sm muted h-[300px] flex items-center justify-center">{ser ? "No data for this selection." : "Loading…"}</div>}
        <HowTo metric={metric} />
      </Panel>

      <Panel title="Every country at a glance" note={<>
        <b>Cost of living vs U.S.</b>: {table.derived?.consumer_price_level} <b>$100 buys</b>: {table.derived?.dollar_100_buys} Each figure is the latest year available for that country (shown in grey).
        <ul className="list-disc ml-4 mt-1">{table.notes.map((n) => <li key={n}>{n}</li>)}</ul></>}>
        <input className="w-full mb-2 px-2 py-1 rounded border text-[13px]" style={{ background: "var(--surface-2)", borderColor: "var(--border)" }}
          placeholder="Search countries…" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search countries" />
        <div className="max-h-[460px] overflow-auto">
          <table className="data">
            <thead><tr>
              {th("name", "Country", false)}
              {th("gdp", "GDP per person (PPP, intl $)")}
              {th("col", <>Cost of living vs U.S. <span className="faint">(derived)</span></>)}
              {th("buys", <>$100 buys <span className="faint">(derived)</span></>)}
              {th("infl", "Inflation")}
              {th("fx", "Local currency per US$")}
            </tr></thead>
            <tbody>
              {us && (
                <tr style={{ background: "var(--surface-2)" }}>
                  <td>United States <span className="faint text-[11px]">(reference)</span></td>
                  <td className="num text-right">{us.latest.gdp_pc_ppp ? n0(us.latest.gdp_pc_ppp.value) : "—"}{yr(us.latest.gdp_pc_ppp)}</td>
                  <td className="num text-right">100%</td>
                  <td className="num text-right">$100</td>
                  <td className="num text-right">{us.latest.inflation ? `${us.latest.inflation.value.toFixed(1)}%` : "—"}{yr(us.latest.inflation)}</td>
                  <td className="num text-right">1</td>
                </tr>
              )}
              {shownRows.map((r) => (
                <tr key={r.code} className="cursor-pointer" onClick={() => toggle(r.code)} style={{ background: selected.includes(r.code) ? "var(--surface-2)" : undefined }}>
                  <td>{selected.includes(r.code) && <span className="inline-block w-2 h-2 rounded-full mr-1" style={{ background: cssVar(SERIES[slots[r.code] ?? 0]) }} />}{r.name}</td>
                  <td className="num text-right">{r.latest.gdp_pc_ppp ? n0(r.latest.gdp_pc_ppp.value) : "—"}{yr(r.latest.gdp_pc_ppp)}</td>
                  <td className="num text-right">{r.latest.consumer_price_level ? `${n0(r.latest.consumer_price_level.value * 100)}%` : "—"}{yr(r.latest.consumer_price_level)}</td>
                  <td className="num text-right">{r.dollar_100_buys ? `$${n0(r.dollar_100_buys.value)}` : "—"}</td>
                  <td className="num text-right">{r.latest.inflation ? `${r.latest.inflation.value.toFixed(1)}%` : "—"}{yr(r.latest.inflation)}</td>
                  <td className="num text-right">{r.latest.fx_avg ? r.latest.fx_avg.value.toLocaleString("en-US", { maximumSignificantDigits: 4 }) : "—"}{yr(r.latest.fx_avg)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <HowToRead title="How to read this table">
          <p><b>GDP per person (PPP):</b> output per person, adjusted for price differences so countries compare fairly. Higher = richer on average.</p>
          <p><b>Cost of living vs U.S.:</b> what the typical household basket costs there compared with the U.S., at market exchange rates. 50% = half the U.S. price.</p>
          <p><b>$100 buys:</b> exchange $100 there and it buys about this much in U.S. terms. Example: 50% cost of living means $100 buys about $200 worth of what it would buy at home.</p>
          <p><b>Inflation:</b> how much that country&apos;s consumer prices rose in the latest year. <b>Local currency per US$:</b> the year&apos;s average official exchange rate.</p>
          <p>Click a column header to sort, and click a country to add it to the chart above.</p>
        </HowToRead>
      </Panel>
    </div>
  );
}
