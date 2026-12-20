"use client";
/* Personal decision tools (Phase 5). Every result is a hypothetical calculation from the
   numbers on screen. Market inputs (rates, inflation, growth) are pre-filled from the latest
   loaded data and say where they came from; personal inputs start as example numbers the
   user replaces. Nothing here is a forecast or advice. */
import { useEffect, useMemo, useState } from "react";
import { apiGet } from "@/lib/api";
import Chart, { SERIES, cssVar } from "../Chart";
import { Panel } from "../Common";
import HowToRead from "../HowToRead";

export interface DefaultVal { value: number; as_of: string; from?: string; source: string; kind: string }
export type Defaults = Record<string, DefaultVal>;

export const usd = (v: number) => `${v < 0 ? "−" : ""}$${Math.abs(v).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
const pct = (v: number, d = 2) => `${v.toFixed(d)}%`;
const day = (s: string) => new Date(s + "T00:00:00").toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });

interface FieldSpec { label: string; init: string; from?: string[]; hint?: string; required?: boolean }

/** Form state where market fields fill themselves from /calculators/defaults until the user edits them. */
function useForm<K extends string>(spec: Record<K, FieldSpec>, defaults: Defaults | null) {
  const [vals, setVals] = useState<Record<K, string>>(() => Object.fromEntries(Object.entries(spec).map(([k, s]) => [k, (s as FieldSpec).init])) as Record<K, string>);
  const [touched, setTouched] = useState<Set<K>>(new Set());
  const used = useMemo(() => {
    const out: Partial<Record<K, { key: string; d: DefaultVal }>> = {};
    if (!defaults) return out;
    for (const k of Object.keys(spec) as K[]) {
      const key = spec[k].from?.find((c) => defaults[c]);
      if (key) out[k] = { key, d: defaults[key] };
    }
    return out;
  }, [defaults, spec]);
  useEffect(() => {
    setVals((v) => {
      const n = { ...v };
      for (const k of Object.keys(used) as K[]) if (!touched.has(k)) n[k] = String(used[k]!.d.value);
      return n;
    });
  }, [used]); // eslint-disable-line react-hooks/exhaustive-deps
  const set = (k: K, v: string) => { setVals((o) => ({ ...o, [k]: v })); setTouched((t) => new Set(t).add(k)); };
  const missing = (Object.keys(spec) as K[]).filter((k) => spec[k].required && vals[k].trim() === "").map((k) => spec[k].label);
  const query = () => new URLSearchParams(Object.entries(vals).filter(([, v]) => (v as string).trim() !== "") as [string, string][]);
  const field = (k: K, width = "w-28") => {
    const s = spec[k];
    const u = used[k];
    const fromData = u && !touched.has(k) && vals[k] === String(u.d.value);
    return (
      <label key={k} className="flex flex-col gap-0.5 text-[12px]" title={u ? `${u.d.source}, ${u.d.from ? `${day(u.d.from)} to ` : ""}${day(u.d.as_of)}` : s.hint}>
        <span>{s.label}{s.required && <span className="faint"> *</span>}</span>
        <input className={`input ${width}`} value={vals[k]} onChange={(e) => set(k, e.target.value)} inputMode="decimal" placeholder={s.required ? "required" : undefined} />
        <span className="text-[10.5px] faint leading-tight max-w-[10rem]">
          {u ? (fromData ? <>From data: {u.d.source.split(" (")[0]}, {day(u.d.as_of)}</> : <button type="button" className="underline" onClick={() => { setVals((o) => ({ ...o, [k]: String(u.d.value) })); setTouched((t) => { const n = new Set(t); n.delete(k); return n; }); }}>Use latest data ({u.d.value})</button>) : s.hint ?? "Your number"}
        </span>
      </label>
    );
  };
  return { vals, field, missing, query };
}

function useCalc<T>() {
  const [res, setRes] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const run = (path: string, missing: string[]) => {
    if (missing.length) { setErr(`Enter: ${missing.join(", ")}`); setRes(null); return; }
    apiGet<T>(path).then((r) => { setRes(r); setErr(null); }).catch((e) => { setErr(e.message); setRes(null); });
  };
  return { res, err, run };
}

const Stat = ({ label, value, sub }: { label: string; value: React.ReactNode; sub?: React.ReactNode }) => (
  <div><div className="faint text-[11px]">{label}</div><div className="num text-[15px] font-semibold">{value}</div>{sub && <div className="faint text-[10.5px]">{sub}</div>}</div>
);
const Err = ({ e }: { e: string | null }) => (e ? <div className="text-sm mt-2" style={{ color: "var(--critical-text)" }}>{e}</div> : null);
const CalcBtn = ({ onClick }: { onClick: () => void }) => <button className="btn self-end" style={{ padding: "5px 14px" }} onClick={onClick}>Calculate</button>;
const yearLines = (rows: { year: number }[], series: { name: string; key: string; slot: number; dash?: string }[]) =>
  series.map((s) => ({
    type: "scatter" as const, mode: "lines+markers" as const, name: s.name, x: rows.map((r) => r.year), y: rows.map((r) => (r as any)[s.key]),
    line: { width: 2, color: cssVar(SERIES[s.slot]), dash: s.dash }, marker: { size: 8, color: cssVar(SERIES[s.slot]), line: { width: 2, color: cssVar("--surface-1") } },
    hovertemplate: `%{y:$,.0f}<extra>${s.name}</extra>`,
  }));
const yearAxis = { xaxis: { title: { text: "Years from today", font: { size: 11 } }, dtick: 1, showspikes: true } } as any;

// ---------------------------------------------------------------- Rent vs buy
const RVB = {
  price: { label: "Home price", init: "400000" },
  down_payment: { label: "Down payment", init: "80000" },
  rent_monthly: { label: "Rent for a similar home / mo", init: "2200" },
  rate: { label: "Mortgage rate %", init: "", from: ["mortgage_30y"], required: true },
  horizon_years: { label: "Years you'd stay", init: "10" },
  home_growth: { label: "Home price growth %/yr", init: "3", from: ["home_growth_10y"], hint: "Assumption" },
  rent_growth: { label: "Rent growth %/yr", init: "3", from: ["rent_growth_10y"], hint: "Assumption" },
  invest_return: { label: "Return on invested savings %/yr", init: "4", from: ["ust_10y"], hint: "Assumption" },
  property_tax_pct: { label: "Property tax % of value", init: "1.1", hint: "Varies by county" },
  insurance_annual: { label: "Home insurance / yr", init: "1800" },
  maintenance_pct: { label: "Maintenance % of value / yr", init: "1" },
  hoa_monthly: { label: "HOA / mo", init: "0" },
  closing_buy_pct: { label: "Buying costs % of price", init: "3" },
  closing_sell_pct: { label: "Selling costs % of price", init: "6" },
} satisfies Record<string, FieldSpec>;
interface RvbRes { monthly_mortgage: number; first_month_owner_cost: number; first_month_rent: number; buy_closing_costs: number; yearly: { year: number; owner_net_worth: number; renter_net_worth: number; difference: number; home_value: number; loan_balance: number }[]; breakeven_year: number | null; result_at_horizon: { owner_net_worth: number; renter_net_worth: number; difference: number; better: string }; note: string }

export function RentVsBuy({ defaults }: { defaults: Defaults | null }) {
  const f = useForm(RVB, defaults);
  const c = useCalc<RvbRes>();
  const r = c.res;
  return (
    <Panel title="Rent or buy?" note={r?.note ?? "Hypothetical calculation, not financial advice. Ignores income-tax effects."}>
      <div className="flex flex-wrap gap-x-3 gap-y-2 items-start">
        {(Object.keys(RVB) as (keyof typeof RVB)[]).map((k) => f.field(k))}
        <CalcBtn onClick={() => c.run(`/calculators/rent-vs-buy?${f.query()}`, f.missing)} />
      </div>
      <Err e={c.err} />
      {r && (<>
        <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Stat label="Owning, first month" value={`${usd(r.first_month_owner_cost)}/mo`} sub={`incl. ${usd(r.monthly_mortgage)} principal & interest`} />
          <Stat label="Renting, first month" value={`${usd(r.first_month_rent)}/mo`} />
          <Stat label={`After ${r.yearly.length} years, ahead`} value={r.result_at_horizon.better === "buy" ? "Buying" : "Renting"} sub={`by ${usd(Math.abs(r.result_at_horizon.difference))}`} />
          <Stat label="Buying pulls ahead in" value={r.breakeven_year ? `year ${r.breakeven_year}` : "not within this period"} />
        </div>
        <Chart data={yearLines(r.yearly, [{ name: "Buy: home equity after selling costs + savings", key: "owner_net_worth", slot: 0 }, { name: "Rent: invested savings", key: "renter_net_worth", slot: 1 }])} height={300} xType="linear" yTitle="Net worth (dollars)" layout={yearAxis} />
        <HowToRead>
          <p>Each line is <b>what you would own at the end of each year</b> in one choice, in dollars (y-axis), counting years from today (x-axis).</p>
          <p><b>Buy</b> (blue): the home&apos;s value if sold that year, minus selling costs and what is still owed on the loan, plus any money saved in the years renting would have cost more. <b>Rent</b> (orange): the down payment and buying costs invested on day one, plus whatever owning would have cost beyond the rent each month, invested at the return you entered.</p>
          <p>Where the blue line crosses above the orange one, buying has caught up. Early years usually favour renting because buying and selling costs are large. The outcome is very sensitive to the growth and return assumptions: try a lower home-price growth to see the risk.</p>
        </HowToRead>
      </>)}
    </Panel>
  );
}

// ---------------------------------------------------------------- Fixed vs ARM
const ARM = {
  loan: { label: "Loan amount", init: "320000" },
  fixed_rate: { label: "Fixed rate %", init: "", from: ["mortgage_30y"], required: true },
  arm_rate: { label: "ARM starting rate %", init: "", hint: "From a lender quote", required: true },
  fixed_years: { label: "ARM fixed for (years)", init: "5" },
  index_now: { label: "Index today % (SOFR)", init: "", from: ["sofr_30d"], required: true },
  margin: { label: "Margin %", init: "2.75", hint: "In your loan disclosure" },
  first_cap: { label: "First cap (points)", init: "2" },
  periodic_cap: { label: "Later caps (points)", init: "1" },
  lifetime_cap: { label: "Lifetime cap (points)", init: "5" },
  reset_months: { label: "Adjusts every (months)", init: "6" },
  horizon_years: { label: "Years you'd keep it", init: "10" },
} satisfies Record<string, FieldSpec>;
interface ArmScen { label: string; total_paid: number; balance_at_horizon: number; cost_vs_fixed: number; max_payment: number; max_rate: number; payment_after_first_reset: number | null; yearly_payment: number[] }
interface ArmRes { fixed: { monthly_payment: number; total_paid: number; balance_at_horizon: number }; arm_initial_payment: number; fully_indexed_rate_now: number; scenarios: Record<string, ArmScen>; note: string }
const SCEN_ORDER = ["index_falls", "index_flat", "index_rises", "worst_case"];

export function FixedVsArm({ defaults }: { defaults: Defaults | null }) {
  const f = useForm(ARM, defaults);
  const c = useCalc<ArmRes>();
  const r = c.res;
  const traces = r ? [
    { type: "scatter", mode: "lines", name: "Fixed", x: r.scenarios.index_flat.yearly_payment.map((_, i) => i + 1), y: r.scenarios.index_flat.yearly_payment.map(() => r.fixed.monthly_payment), line: { width: 2, dash: "dot", color: cssVar("--text-secondary") }, hovertemplate: "%{y:$,.0f}<extra>Fixed</extra>" },
    ...SCEN_ORDER.map((k, i) => ({ type: "scatter", mode: "lines", name: `ARM: ${r.scenarios[k].label}`, x: r.scenarios[k].yearly_payment.map((_, j) => j + 1), y: r.scenarios[k].yearly_payment, line: { width: 2, shape: "hv", color: cssVar(SERIES[i]) }, hovertemplate: `%{y:$,.0f}<extra>${r.scenarios[k].label}</extra>` })),
  ] : [];
  return (
    <Panel title="Fixed or adjustable rate?" note={r?.note ?? "Hypothetical calculation, not financial advice."}>
      <div className="flex flex-wrap gap-x-3 gap-y-2 items-start">
        {(Object.keys(ARM) as (keyof typeof ARM)[]).map((k) => f.field(k))}
        <CalcBtn onClick={() => c.run(`/calculators/fixed-vs-arm?${f.query()}`, f.missing)} />
      </div>
      <div className="text-[10.5px] faint mt-1">No free source publishes a current ARM rate (Freddie Mac stopped its 5/1 ARM survey in 2022), so enter the rate from a lender quote.</div>
      <Err e={c.err} />
      {r && (<>
        <div className="mt-3 grid grid-cols-2 sm:grid-cols-3 gap-3">
          <Stat label="Fixed payment" value={`${usd(r.fixed.monthly_payment)}/mo`} sub="principal & interest, never changes" />
          <Stat label="ARM payment at first" value={`${usd(r.arm_initial_payment)}/mo`} />
          <Stat label="ARM rate if reset today" value={pct(r.fully_indexed_rate_now)} sub="index + margin, before caps" />
        </div>
        <div className="overflow-auto mt-3">
          <table className="data">
            <thead><tr><th>Index scenario (not a forecast)</th><th className="text-right">Cost vs fixed over {f.vals.horizon_years} yrs</th><th className="text-right">Highest rate</th><th className="text-right">Highest payment</th></tr></thead>
            <tbody>
              {SCEN_ORDER.map((k) => { const s = r.scenarios[k]; return (
                <tr key={k}><td>{s.label}</td>
                  <td className="num text-right">{s.cost_vs_fixed > 0 ? `${usd(s.cost_vs_fixed)} more` : `${usd(-s.cost_vs_fixed)} less`}</td>
                  <td className="num text-right">{pct(s.max_rate)}</td><td className="num text-right">{usd(s.max_payment)}/mo</td></tr>); })}
            </tbody>
          </table>
        </div>
        <Chart data={traces} height={280} xType="linear" yTitle="Monthly payment (dollars)" layout={yearAxis} />
        <HowToRead>
          <p>The y-axis is the <b>monthly principal and interest payment</b> in dollars; the x-axis counts years from today. The dotted line is the fixed-rate loan, which never moves.</p>
          <p>Each coloured step line is the same ARM under a different <b>assumed</b> path for its index (SOFR). The payment is flat during the fixed period, then steps at each adjustment, limited by the caps. The The red &quot;worst case&quot; linequot;worst caseThe red &quot;worst case&quot; linequot; line hits every cap as fast as the contract allows: it is the most the loan can cost you.</p>
          <p>In the table, <b>cost vs fixed</b> adds the payments made and the balance still owed at the end, so a lower payment that pays down less is not counted as a saving. If you can&apos;t afford the worst-case payment, the ARM&apos;s early savings carry real risk.</p>
        </HowToRead>
      </>)}
    </Panel>
  );
}

// ---------------------------------------------------------------- Refinance
const REFI = {
  balance: { label: "Loan balance now", init: "300000" },
  current_rate: { label: "Current rate %", init: "7.5", hint: "From your statement" },
  remaining_years: { label: "Years left on loan", init: "28" },
  new_rate: { label: "New rate %", init: "", from: ["mortgage_30y"], required: true },
  new_years: { label: "New term (years)", init: "30" },
  closing_costs: { label: "Closing costs", init: "6000" },
  horizon_years: { label: "Years you'd keep it", init: "10" },
} satisfies Record<string, FieldSpec>;
interface RefiRes { old_payment: number; new_payment: number; monthly_change: number; simple_breakeven_months: number | null; breakeven_month: number | null; lifetime_difference: number; yearly: { year: number; keep_total_cost: number; refi_total_cost: number; savings: number }[]; note: string }
const months = (m: number | null) => (m === null ? "never in this period" : m < 24 ? `${Math.round(m)} months` : `${(m / 12).toFixed(1)} years`);

export function Refinance({ defaults }: { defaults: Defaults | null }) {
  const f = useForm(REFI, defaults);
  const c = useCalc<RefiRes>();
  const [finance, setFinance] = useState(false);
  const r = c.res;
  return (
    <Panel title="Is refinancing worth it?" note={r?.note ?? "Hypothetical calculation, not financial advice."}>
      <div className="flex flex-wrap gap-x-3 gap-y-2 items-start">
        {(Object.keys(REFI) as (keyof typeof REFI)[]).map((k) => f.field(k))}
        <label className="flex items-center gap-1 text-[12px] self-center"><input type="checkbox" checked={finance} onChange={(e) => setFinance(e.target.checked)} /> Roll costs into the loan</label>
        <CalcBtn onClick={() => c.run(`/calculators/refinance?${f.query()}&finance_costs=${finance}`, f.missing)} />
      </div>
      <div className="text-[10.5px] faint mt-1">The weekly survey average is a starting point; your quoted rate depends on credit, loan size and points.</div>
      <Err e={c.err} />
      {r && (<>
        <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Stat label="Payment now → after" value={`${usd(r.old_payment)} → ${usd(r.new_payment)}`} sub={`${r.monthly_change <= 0 ? "saves" : "adds"} ${usd(Math.abs(r.monthly_change))}/mo`} />
          <Stat label="Costs recovered by payment savings" value={months(r.simple_breakeven_months)} sub="the quick rule of thumb" />
          <Stat label="Truly ahead after" value={months(r.breakeven_month)} sub="counts what you still owe" />
          <Stat label="Over the full life of both loans" value={r.lifetime_difference >= 0 ? `${usd(r.lifetime_difference)} less` : `${usd(-r.lifetime_difference)} more`} sub="total payments + costs" />
        </div>
        <Chart data={[{ type: "bar", name: "Ahead by refinancing", x: r.yearly.map((y) => y.year), y: r.yearly.map((y) => y.savings),
          marker: { color: r.yearly.map((y) => cssVar(y.savings >= 0 ? SERIES[0] : SERIES[1])), cornerradius: 4 }, hovertemplate: "%{y:$,.0f}<extra>Ahead by refinancing</extra>" }]}
          height={260} xType="linear" yTitle="Dollars ahead (+) or behind (−)" layout={{ ...yearAxis, bargap: 0.35 }} />
        <HowToRead>
          <p>Each bar shows, at the end of that year, <b>how many dollars better off (above 0) or worse off (below 0) you would be by refinancing</b>, counting payments made, closing costs and the balance still owed.</p>
          <p>Bars start below zero because closing costs come first; the year they cross zero is the true break-even. The &quot;quick rule&quot; (costs ÷ monthly saving) often looks sooner, but stretching a loan back to 30 years lowers the payment partly by paying off debt more slowly, which this chart does not count as savings.</p>
        </HowToRead>
      </>)}
    </Panel>
  );
}

// ---------------------------------------------------------------- Emergency fund
const EF = {
  monthly_essentials: { label: "Essential spending / mo", init: "4000", hint: "Rent, food, bills, debt" },
  months_target: { label: "Months to cover", init: "6", hint: "Often 3–6; more if income is irregular" },
  current_savings: { label: "Saved so far", init: "6000" },
  monthly_contribution: { label: "Adding / mo", init: "500" },
  savings_rate: { label: "Savings interest %", init: "0", from: ["deposit_rate_savings"], hint: "Your account's rate" },
} satisfies Record<string, FieldSpec>;
interface EfRes { target: number; gap: number; months_covered_now: number | null; months_to_target: number | null; reachable: boolean; note: string }

export function EmergencyFund({ defaults }: { defaults: Defaults | null }) {
  const f = useForm(EF, defaults);
  const c = useCalc<EfRes>();
  const r = c.res;
  const dur = defaults?.unemployment_duration_median;
  const covered = r?.months_covered_now ?? 0;
  const goal = Number(f.vals.months_target) || 0;
  return (
    <Panel title="Emergency fund" note={r?.note ?? "Hypothetical calculation, not financial advice."}>
      <div className="flex flex-wrap gap-x-3 gap-y-2 items-start">
        {(Object.keys(EF) as (keyof typeof EF)[]).map((k) => f.field(k))}
        <CalcBtn onClick={() => c.run(`/calculators/emergency-fund?${f.query()}`, f.missing)} />
      </div>
      {dur && <div className="text-[11.5px] muted mt-2">For context: half of unemployed people in the U.S. have been looking for <b>{dur.value} weeks</b> or less (about {(dur.value / 4.33).toFixed(1)} months; {dur.source}, {day(dur.as_of)}). Many searches take longer.</div>}
      <Err e={c.err} />
      {r && (<>
        <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Stat label="Target" value={usd(r.target)} />
          <Stat label="Covers now" value={`${covered.toFixed(1)} months`} />
          <Stat label="Still to save" value={usd(r.gap)} />
          <Stat label="Reached in" value={r.gap === 0 ? "already there" : r.months_to_target === null ? "not at this pace" : months(r.months_to_target)} />
        </div>
        {goal > 0 && (
          <div className="mt-3" aria-label={`${covered.toFixed(1)} of ${goal} months covered`}>
            <div className="h-3 rounded-full overflow-hidden" style={{ background: "var(--surface-2)" }}>
              <div className="h-full rounded-full" style={{ width: `${Math.min(covered / goal, 1) * 100}%`, background: cssVar(SERIES[0]) }} />
            </div>
            <div className="text-[11px] faint mt-1">{covered.toFixed(1)} of {goal} months of essentials covered</div>
          </div>
        )}
      </>)}
    </Panel>
  );
}

// ---------------------------------------------------------------- Savings vs inflation
const SVI = {
  amount: { label: "Saved today", init: "10000" },
  monthly_contribution: { label: "Adding / mo", init: "0" },
  rate: { label: "Interest rate %", init: "", from: ["deposit_rate_savings"], required: true },
  inflation: { label: "Inflation %/yr", init: "", from: ["breakeven_10y", "cpi_yoy"], required: true },
  years: { label: "Years", init: "10" },
} satisfies Record<string, FieldSpec>;
interface SviRes { nominal_end: number; real_end: number; contributed: number; real_rate_pct: number; yearly: { year: number; nominal: number; real: number; contributed: number }[]; note: string }

export function SavingsVsInflation({ defaults }: { defaults: Defaults | null }) {
  const f = useForm(SVI, defaults);
  const c = useCalc<SviRes>();
  const r = c.res;
  return (
    <Panel title="Is my savings keeping up with inflation?" note={r?.note ?? "Hypothetical calculation, not financial advice."}>
      <div className="flex flex-wrap gap-x-3 gap-y-2 items-start">
        {(Object.keys(SVI) as (keyof typeof SVI)[]).map((k) => f.field(k))}
        <CalcBtn onClick={() => c.run(`/calculators/savings-vs-inflation?${f.query()}`, f.missing)} />
      </div>
      <div className="text-[10.5px] faint mt-1">The interest rate starts at the national average for savings accounts; high-yield accounts pay more. Inflation starts at the market&apos;s expectation for the next 10 years when loaded, otherwise the last 12 months.</div>
      <Err e={c.err} />
      {r && (<>
        <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Stat label="Balance at the end" value={usd(r.nominal_end)} />
          <Stat label="In today's dollars" value={usd(r.real_end)} />
          <Stat label="You put in" value={usd(r.contributed)} />
          <Stat label="Real return" value={`${r.real_rate_pct >= 0 ? "+" : ""}${pct(r.real_rate_pct)}/yr`} sub={r.real_rate_pct < 0 ? "losing buying power" : "gaining buying power"} />
        </div>
        <Chart data={yearLines(r.yearly, [{ name: "Balance (dollars of that year)", key: "nominal", slot: 0 }, { name: "Balance in today's dollars", key: "real", slot: 1 }, { name: "Money put in", key: "contributed", slot: 2, dash: "dot" }])} height={280} xType="linear" yTitle="Dollars" layout={yearAxis} />
        <HowToRead>
          <p>The y-axis is dollars; the x-axis counts years from today. The <b>blue</b> line is the balance your statement would show. The <b>orange</b> line is the same balance in <b>today&apos;s dollars</b>: what it could buy at today&apos;s prices, after the inflation you entered. The dotted green line is what you deposited.</p>
          <p>If orange ends below green, inflation took away more than the interest added: the money grew on paper but buys less. The gap between blue and orange is the cost of inflation.</p>
        </HowToRead>
      </>)}
    </Panel>
  );
}
