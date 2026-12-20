"use client";
import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import Chart, { SERIES, cssVar } from "../Chart";
import { Panel, Segmented } from "../Common";
import HowToRead from "../HowToRead";
import StatusBadge from "../StatusBadge";
import type { Card } from "@/lib/types";
import { fmtDate } from "@/lib/format";

const CURRENCY: Record<string, string> = { AUS: "Australian dollars", BRA: "Brazilian reais", CAN: "Canadian dollars", CHN: "Chinese yuan", EMU: "euros", IND: "Indian rupees", JPN: "Japanese yen", MEX: "Mexican pesos", CHE: "Swiss francs", GBR: "British pounds" };
const COUNTRY: Record<string, string> = { AUS: "Australia", BRA: "Brazil", CAN: "Canada", CHN: "China", EMU: "Euro area", IND: "India", JPN: "Japan", MEX: "Mexico", CHE: "Switzerland", GBR: "United Kingdom" };
const DEFAULT = ["CAN", "CHN", "EMU", "JPN", "MEX", "GBR"];
const MAX = 8; // categorical palette has eight validated slots

interface Resp { basis: string; series: { key: string; name: string; geography: string; quote: string; units: string; status: any; change_pct: number | null; start_date?: string; end_date?: string; points: [string, number][]; rates?: [string, number][]; start_rate?: number }[] }

export default function FxCompare({ cards }: { cards: Card[] }) {
  const [years, setYears] = useState("10");
  const [selected, setSelected] = useState<string[]>(DEFAULT);
  // Sticky colour slots: a country keeps its colour while selected, so toggling another never repaints it.
  const [slots, setSlots] = useState<Record<string, number>>(Object.fromEntries(DEFAULT.map((g, i) => [g, i])));
  const start = useMemo(() => { const d = new Date(); d.setFullYear(d.getFullYear() - Number(years)); return d.toISOString().slice(0, 10); }, [years]);
  const { data } = useApi<Resp>(`/currency/compare?start=${start}`);
  const all = useMemo(() => [...(data?.series ?? [])].sort((a, b) => (COUNTRY[a.geography] ?? a.geography).localeCompare(COUNTRY[b.geography] ?? b.geography)), [data]);
  // Colour follows the country (fixed slot by alphabetical position among selected), never its rank.
  const shown = all.filter((s) => selected.includes(s.geography));
  const traces = shown.map((s) => ({
    type: "scatter" as const, mode: "lines" as const, name: COUNTRY[s.geography] ?? s.geography,
    x: s.points.map((p) => p[0]), y: s.points.map((p) => p[1]), connectgaps: false,
    line: { width: 2, color: cssVar(SERIES[slots[s.geography] ?? 0]) },
    customdata: s.rates ? s.points.map((p) => s.rates!.find((r) => r[0] === p[0])?.[1] ?? null) : undefined,
    hovertemplate: s.rates
      ? `%{y:.1f} · $1 = %{customdata:,.4~f} ${CURRENCY[s.geography] ?? ""}<extra>${COUNTRY[s.geography]}</extra>`
      : `%{y:.1f}<extra>${COUNTRY[s.geography]}</extra>`,
  }));
  const toggle = (g: string) => {
    if (selected.includes(g)) {
      setSelected(selected.filter((x) => x !== g));
      setSlots(({ [g]: _drop, ...rest }) => rest);
    } else if (selected.length < MAX) {
      const used = new Set(selected.map((x) => slots[x]));
      const free = [...Array(MAX).keys()].find((i) => !used.has(i)) ?? 0;
      setSelected([...selected, g]);
      setSlots({ ...slots, [g]: free });
    }
  };
  return (
    <div className="grid gap-3 lg:grid-cols-[2fr_1fr]">
      <Panel title="U.S. dollar against selected currencies"
        right={<Segmented options={[{ id: "5", label: "5Y" }, { id: "10", label: "10Y" }, { id: "20", label: "20Y" }, { id: "30", label: "30Y" }]} value={years} onChange={setYears} />}
        note={<>{data?.basis} Rates are Federal Reserve H.10 noon buying rates in New York via FRED; each currency's history starts when that series begins (e.g. euro 1999). Nominal rates only — inflation differences are not removed here (see the real effective exchange rate below). The United States is the reference currency.</>}>
        <div className="flex flex-wrap gap-1 mb-2" title={`Select up to ${MAX} countries`}>
          {all.map((s) => (
            <button key={s.geography} className="btn" aria-pressed={selected.includes(s.geography)} onClick={() => toggle(s.geography)}>{COUNTRY[s.geography] ?? s.geography}</button>
          ))}
        </div>
        {traces.some((t) => t.x.length) ? <Chart data={traces} height={300} yTitle="Index, start = 100" /> : <div className="text-sm muted h-[300px] flex items-center justify-center">Exchange-rate data not loaded yet.</div>}
        <HowToRead>
          <p>Each line tracks <b>how many units of that currency one U.S. dollar buys</b>, set to 100 at the start of the range. <b>Above 100</b>: the dollar buys more of that currency than at the start (the dollar strengthened); <b>below 100</b>: it buys less (the dollar weakened).</p>
          <p><b>Hover</b> over a line to see the actual rate on that date, e.g. &quot;96.0 · $1 = 19.84 Mexican pesos&quot;. For the full history of the rate itself, click that currency&apos;s card below.</p>
          <p>Example: a line at 120 means a dollar buys 20% more of that currency than at the start, so that country&apos;s goods got cheaper for Americans, before any difference in inflation. Pick up to {MAX} countries with the buttons.</p>
        </HowToRead>
      </Panel>
      <Panel title="Change since start of range" note="Positive = the dollar buys more of that currency (currency depreciated against USD).">
        <table className="data">
          <thead><tr><th>Country</th><th>From</th><th className="text-right">USD change</th><th>Status</th></tr></thead>
          <tbody>
            {all.map((s) => (
              <tr key={s.key}>
                <td>{COUNTRY[s.geography] ?? s.geography}</td>
                <td className="num faint">{s.start_date ? fmtDate(s.start_date) : "—"}</td>
                <td className="num text-right">{s.change_pct === null ? "—" : `${s.change_pct > 0 ? "+" : ""}${s.change_pct.toFixed(1)}%`}</td>
                <td><StatusBadge status={s.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </div>
  );
}
