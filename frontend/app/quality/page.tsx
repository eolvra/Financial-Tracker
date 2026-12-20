"use client";
import Link from "next/link";
import { useState } from "react";
import { useApi } from "@/lib/api";
import { ErrorBox, Loading, PageHeader, Panel, Segmented } from "@/components/Common";
import StatusBadge from "@/components/StatusBadge";
import type { Status } from "@/lib/types";
import { fmtDate, fmtDateTime } from "@/lib/format";

interface Summary { status_counts: Record<string, number>; indicators: { key: string; name: string; status: Status; notes: string | null; last_observation_date: string | null; last_successful_update: string | null; last_error: string | null; available: boolean }[] }
interface Run { id: number; trigger: string; mode: string; status: string; started_at: string; finished_at: string | null; attempted: number; succeeded: number; failed: number }
interface RunDetail extends Run { logs: { indicator: string; status: string; received: number; inserted: number; revised: number; unchanged: number; error: string | null; duration_ms: number | null }[] }
interface Issue { id: number; indicator: string; check: string; severity: string; detail: string; observation_date: string | null }

export default function QualityPage() {
  const [scope, setScope] = useState<"national" | "local">("national");
  const { data, error } = useApi<Summary>(`/quality/summary${scope === "local" ? "?local=true" : ""}`);
  const { data: runs } = useApi<Run[]>("/quality/runs?limit=15");
  const { data: issues } = useApi<Issue[]>("/quality/issues?limit=300");
  const [runId, setRunId] = useState<number | null>(null);
  const { data: detail } = useApi<RunDetail>(runId ? `/quality/runs/${runId}` : null);
  const [filter, setFilter] = useState<string>("all");
  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;
  const rows = data.indicators.filter((i) => filter === "all" || i.status === filter);
  const warnIssues = (issues ?? []).filter((i) => i.severity !== "info");
  return (
    <div className="flex flex-col gap-4">
      <PageHeader title="Data quality & refresh log" subtitle="Status of every indicator, every pipeline run, and every validation finding. Nothing is hidden: failures, gaps, outliers and revisions are listed here." />
      <div className="flex flex-wrap gap-2 items-center">
        <Segmented options={[{ id: "national", label: "National indicators" }, { id: "local", label: "States, metros & countries" }]} value={scope} onChange={(v) => { setScope(v as "national" | "local"); setFilter("all"); }} />
        <span className="w-2" />
        {["all", "current", "delayed", "stale", "under_revision", "estimated", "not_loaded", "unavailable"].map((s) => (
          <button key={s} className="btn" aria-pressed={filter === s} onClick={() => setFilter(s)}>
            {s.replace("_", " ")} {s === "all" ? data.indicators.length : data.status_counts[s] ?? 0}
          </button>
        ))}
      </div>
      <div className="grid gap-3 lg:grid-cols-[3fr_2fr]">
        <Panel title={`Indicators (${rows.length})`}>
          <div className="max-h-[520px] overflow-auto">
            <table className="data">
              <thead><tr><th>Indicator</th><th>Status</th><th>Latest obs.</th><th>Updated</th></tr></thead>
              <tbody>{rows.map((i) => (
                <tr key={i.key} title={i.notes ?? ""}>
                  <td><Link className="link" href={`/indicators/${i.key}`}>{i.name}</Link>{i.last_error && <div className="text-[11px]" style={{ color: "var(--critical-text)" }}>{i.last_error}</div>}</td>
                  <td><StatusBadge status={i.status} title={i.notes} /></td>
                  <td className="num faint">{fmtDate(i.last_observation_date)}</td>
                  <td className="num faint">{fmtDateTime(i.last_successful_update)}</td>
                </tr>))}</tbody>
            </table>
          </div>
        </Panel>
        <div className="flex flex-col gap-3">
          <Panel title="Refresh runs" note="Click a run for per-indicator results.">
            <table className="data">
              <thead><tr><th>#</th><th>Started</th><th>Mode</th><th>Result</th></tr></thead>
              <tbody>{(runs ?? []).map((r) => (
                <tr key={r.id} className="cursor-pointer" onClick={() => setRunId(r.id)} style={{ background: runId === r.id ? "var(--surface-2)" : undefined }}>
                  <td className="num">{r.id}</td><td className="num faint">{fmtDateTime(r.started_at)}</td><td>{r.mode} · {r.trigger}</td>
                  <td>{r.status}: {r.succeeded}/{r.attempted}{r.failed ? `, ${r.failed} failed` : ""}</td>
                </tr>))}</tbody>
            </table>
            {(runs ?? []).length === 0 && <div className="text-sm muted">No runs yet.</div>}
          </Panel>
          {detail && (
            <Panel title={`Run ${detail.id} details`}>
              <div className="max-h-[300px] overflow-auto">
                <table className="data"><thead><tr><th>Indicator</th><th>Result</th><th>New</th><th>Revised</th><th>ms</th></tr></thead>
                  <tbody>{detail.logs.map((l) => (
                    <tr key={l.indicator}><td>{l.indicator}{l.error && <div className="text-[11px]" style={{ color: "var(--critical-text)" }}>{l.error}</div>}</td><td>{l.status}</td><td className="num">{l.inserted}</td><td className="num">{l.revised}</td><td className="num faint">{l.duration_ms}</td></tr>
                  ))}</tbody></table>
              </div>
            </Panel>
          )}
          <Panel title={`Open warnings and errors (${warnIssues.length})`} note="Informational findings (e.g. market-holiday gaps) are shown on each indicator's page.">
            <ul className="text-[12px] flex flex-col gap-2 max-h-[300px] overflow-auto">
              {warnIssues.map((i) => <li key={i.id}><Link className="link" href={`/indicators/${i.indicator}`}>{i.indicator}</Link> <span className="uppercase text-[10px] faint">{i.severity} · {i.check}</span><div className="muted">{i.detail}</div></li>)}
              {warnIssues.length === 0 && <li className="muted">None.</li>}
            </ul>
          </Panel>
        </div>
      </div>
    </div>
  );
}
