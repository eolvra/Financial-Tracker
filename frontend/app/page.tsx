"use client";
import Link from "next/link";
import { useApi } from "@/lib/api";
import type { Callout, Card } from "@/lib/types";
import Callouts from "@/components/Callouts";
import IndicatorCard from "@/components/IndicatorCard";
import { ErrorBox, Loading, PageHeader } from "@/components/Common";
import { fmtDateTime } from "@/lib/format";

interface Landing { groups: { title: string; cards: Card[]; callouts: Callout[] }[]; callouts: Callout[]; callout_rules: string }
interface Quality { status_counts: Record<string, number>; last_run: { status: string; finished_at: string | null; succeeded: number; failed: number } | null }
interface Health { fred_api_key_configured: boolean; observations: number }

export default function Home() {
  const { data, error, loading } = useApi<Landing>("/dashboards/landing");
  const { data: q } = useApi<Quality>("/quality/summary");
  const { data: h } = useApi<Health>("/health");
  return (
    <div>
      <PageHeader title="Overview" subtitle="Current U.S. market, inflation, economic, housing and currency conditions. Every figure links to its full history, source and data-quality status."
        right={q && (
          <Link href="/quality" className="text-[11px] faint text-right hover:underline">
            Last refresh: {q.last_run ? `${q.last_run.status}, ${fmtDateTime(q.last_run.finished_at)}` : "never"}<br />
            {q.status_counts.current ?? 0} current · {q.status_counts.delayed ?? 0} delayed · {q.status_counts.stale ?? 0} stale · {q.status_counts.unavailable ?? 0} unavailable
          </Link>
        )} />
      {h && !h.fred_api_key_configured && (
        <div className="card p-4 mb-4 text-[13px]" style={{ borderColor: "var(--warning)" }}>
          <b>Setup needed:</b> no FRED API key is configured, so no data can be downloaded yet. Get a free key at{" "}
          <a className="link" href="https://fred.stlouisfed.org/docs/api/api_key.html" target="_blank">fred.stlouisfed.org</a>, put it in <code>.env</code> as <code>FRED_API_KEY</code>, and restart. See README.
        </div>
      )}
      {h && h.fred_api_key_configured && h.observations === 0 && (
        <div className="card p-4 mb-4 text-[13px]">The database is empty. The worker loads history on first start (a few minutes), or run <code>docker compose exec backend python -m app.cli refresh</code>.</div>
      )}
      {error ? <ErrorBox error={error} /> : loading || !data ? <Loading /> : (
        <div className="flex flex-col gap-6">
          <Callouts items={data.callouts} title="Biggest call-outs across all dashboards" rules={data.callout_rules} />
          {data.groups.map((g) => (
            <section key={g.title}>
              <h2 className="text-[13px] uppercase tracking-wider muted font-semibold mb-2">{g.title}</h2>
              {g.callouts?.length > 0 && <div className="mb-3"><Callouts items={g.callouts} title="Stands out" compact /></div>}
              <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))" }}>
                {g.cards.map((c) => <IndicatorCard key={c.key} card={c} />)}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
