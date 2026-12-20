"use client";
import { useApi } from "@/lib/api";
import { Panel } from "../Common";
import TimeSeriesChart from "../TimeSeriesChart";
import { fmtDate } from "@/lib/format";

interface Signal { key: string; name: string; date?: string | null; value?: number | null; units: string; state: string; level?: "warning" | "watch" | "normal"; detail?: string; rule?: string }
interface Resp { signals: Signal[]; counts: Record<string, number>; explanations: Record<string, string>; disclaimer: string }

const LEVEL = {
  warning: { icon: "▲", label: "Warning sign", color: "var(--critical)" },
  watch: { icon: "◐", label: "Watch", color: "var(--warning)" },
  normal: { icon: "●", label: "No signal", color: "var(--good)" },
} as const;

export default function RecessionPanel() {
  const { data } = useApi<Resp>("/economy/recession-panel");
  if (!data) return null;
  return (
    <div className="grid gap-3 lg:grid-cols-[3fr_2fr]">
      <Panel title="Recession monitor" note={data.disclaimer}>
        <table className="data">
          <thead><tr><th>Indicator</th><th>Latest</th><th>Condition</th><th>As of</th></tr></thead>
          <tbody>
            {data.signals.map((s) => {
              const lv = s.level ? LEVEL[s.level] : null;
              return (
                <tr key={s.key + s.name} title={s.rule}>
                  <td><div>{s.name}</div>{s.detail && <div className="faint text-[11px]">{s.detail}</div>}</td>
                  <td className="num">{s.value === null || s.value === undefined ? "—" : s.units === "%" ? `${s.value.toFixed(1)}%` : s.units === "flag" ? (s.value ? "Yes" : "No") : `${s.value.toFixed(2)} ${s.units}`}</td>
                  <td>{lv ? <span className="inline-flex gap-1 items-center"><span style={{ color: lv.color }} aria-hidden>{lv.icon}</span>{lv.label}: <span className="muted">{s.state}</span></span> : <span className="faint">Not loaded</span>}</td>
                  <td className="faint num">{fmtDate(s.date)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div className="text-[11px] faint mt-2">Hover a row for the exact rule. Counts: {data.counts.warning} warning, {data.counts.watch} watch, {data.counts.normal} no signal, {data.counts.unavailable} not loaded.</div>
      </Panel>
      <Panel title="Indicators, probabilities, confirmed recessions and slowdowns">
        <dl className="text-[12px] flex flex-col gap-2 leading-relaxed">
          {Object.entries(data.explanations).map(([k, v]) => (
            <div key={k}><dt className="font-medium capitalize">{k === "confirmed" ? "Confirmed recession" : k === "probability" ? "Recession probability" : k === "slowdown" ? "General slowdown" : "Recession indicator"}</dt><dd className="muted">{v}</dd></div>
          ))}
        </dl>
      </Panel>
      <div className="lg:col-span-2">
        <Panel title="Unemployment and the real-time Sahm rule">
          <TimeSeriesChart keys={["sahm_rule_realtime"]} defaultRange="max" allowTransforms={false} height={220} labels={{ sahm_rule_realtime: "Sahm rule (pp); 0.50 = trigger level" }}
            howTo={<>How far the 3-month average unemployment rate has risen above its lowest point of the past 12 months, in percentage points. Readings of <b>0.50 or more</b> have marked the early months of every U.S. recession since 1970; it describes the job market now and is not a forecast.</>} />
        </Panel>
      </div>
    </div>
  );
}
