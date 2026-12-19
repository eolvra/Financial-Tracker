"use client";
import { useState } from "react";
import { apiGet } from "@/lib/api";
import { Panel } from "../Common";

interface Mort { rate: number; rate_source: string; loan_amount: number; monthly_payment: number; monthly_payment_with_extra: number; monthly_escrow: number; monthly_total: number; months_to_payoff: number; total_interest: number; total_paid: number; note: string }

const usd = (v: number) => `$${v.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

export default function DecisionTools() {
  const [f, setF] = useState({ price: "400000", down_payment: "80000", rate: "", years: "30", extra_monthly: "0", property_tax_annual: "4800", insurance_annual: "1800" });
  const [res, setRes] = useState<Mort | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const run = () => {
    const q = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== "") as [string, string][]);
    apiGet<Mort>(`/calculators/mortgage?${q}`).then((r) => { setRes(r); setErr(null); }).catch((e) => { setErr(e.message); setRes(null); });
  };
  const field = (k: keyof typeof f, label: string, ph?: string) => (
    <label className="flex flex-col gap-1">{label}<input className="input w-32" value={f[k]} onChange={set(k)} placeholder={ph} inputMode="decimal" /></label>
  );
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Panel title="Mortgage payment calculator" note={res?.note ?? "Hypothetical calculation, not financial advice. Leave the rate blank to use the latest Freddie Mac survey average."}>
        <div className="flex flex-wrap gap-2 items-end text-[12px]">
          {field("price", "Purchase price")}
          {field("down_payment", "Down payment")}
          {field("rate", "Rate % (blank = current)", "current avg")}
          <label className="flex flex-col gap-1">Term<select className="input" value={f.years} onChange={set("years")}><option value="30">30 years</option><option value="20">20 years</option><option value="15">15 years</option></select></label>
          {field("property_tax_annual", "Property tax / yr")}
          {field("insurance_annual", "Insurance / yr")}
          {field("extra_monthly", "Extra principal / mo")}
          <button className="btn" style={{ padding: "5px 14px" }} onClick={run}>Calculate</button>
        </div>
        {err && <div className="text-sm mt-3" style={{ color: "var(--critical-text)" }}>{err}</div>}
        {res && (
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-3 gap-3 text-[13px]">
            <div><div className="faint text-[11px]">Principal & interest</div><div className="num text-lg font-semibold">{usd(res.monthly_payment)}/mo</div></div>
            <div><div className="faint text-[11px]">Total with tax, insurance, extra</div><div className="num text-lg font-semibold">{usd(res.monthly_total)}/mo</div></div>
            <div><div className="faint text-[11px]">Rate used</div><div className="num">{res.rate.toFixed(2)}%</div><div className="faint text-[10.5px]">{res.rate_source}</div></div>
            <div><div className="faint text-[11px]">Loan amount</div><div className="num">{usd(res.loan_amount)}</div></div>
            <div><div className="faint text-[11px]">Total interest</div><div className="num">{usd(res.total_interest)}</div></div>
            <div><div className="faint text-[11px]">Paid off in</div><div className="num">{Math.floor(res.months_to_payoff / 12)} yr {res.months_to_payoff % 12} mo</div></div>
          </div>
        )}
      </Panel>
      <Panel title="Coming in Phase 5">
        <ul className="text-[12.5px] muted list-disc pl-5 leading-relaxed">
          <li>Rent-versus-buy comparison over different ownership periods (closing costs, appreciation and opportunity cost scenarios)</li>
          <li>Fixed versus adjustable-rate comparison and refinancing break-even</li>
          <li>Emergency-fund and savings-versus-inflation tools</li>
          <li>Scenario analysis (rates +1%, home prices −10%, inflation stays elevated), clearly labelled as hypothetical</li>
        </ul>
        <div className="text-[11px] faint mt-2">Listed so the gap is visible; these are not built yet.</div>
      </Panel>
    </div>
  );
}
