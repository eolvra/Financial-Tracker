"use client";
import Link from "next/link";
import { useApi } from "@/lib/api";
import type { Dashboard } from "@/lib/types";
import IndicatorCard from "./IndicatorCard";
import { ErrorBox, Loading, PageHeader } from "./Common";
import { WIDGETS } from "./widgets";
import Callouts from "./Callouts";
import { CardGuide } from "./HowToRead";

export default function DashboardView({ slug }: { slug: string }) {
  const { data, error, loading } = useApi<Dashboard>(`/dashboards/${slug}`);
  if (error) return <ErrorBox error={error} />;
  if (loading || !data) return <Loading what="dashboard" />;
  const loaded = data.sections.flatMap((s) => s.cards).filter((c) => c.summary.available).length;
  const total = data.sections.flatMap((s) => s.cards).length;
  return (
    <div>
      <PageHeader title={data.title} subtitle={data.purpose}
        right={<div className="text-[11px] faint text-right">{loaded} of {total} indicators have data<br />Click any card for history and analysis</div>} />
      <div className="flex flex-col gap-6">
        <Callouts items={data.callouts} rules={data.callout_rules} />
        <CardGuide />
        {slug === "housing" && (
          <Link href="/local" className="block rounded-lg border px-4 py-3 text-[13px]" style={{ borderColor: "var(--border)", background: "var(--surface-1)" }}>
            <b>Local housing:</b> home prices, rents and incomes for every state and metro area, compared with the U.S. <span className="link">Open →</span>
          </Link>
        )}
        {data.sections.map((s) => {
          const Widget = s.widget ? WIDGETS[s.widget] : null;
          return (
            <section key={s.id}>
              <h2 className="text-[13px] uppercase tracking-wider muted font-semibold mb-2">{s.title}</h2>
              {s.callouts?.length > 0 && <div className="mb-3"><Callouts items={s.callouts} title="Stands out in this section" compact /></div>}
              {Widget && <div className="mb-3"><Widget cards={s.cards} /></div>}
              {s.cards.length > 0 && (
                <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))" }}>
                  {s.cards.map((c) => <IndicatorCard key={c.key} card={c} />)}
                </div>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
