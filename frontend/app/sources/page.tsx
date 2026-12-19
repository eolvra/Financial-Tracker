"use client";
import { useApi } from "@/lib/api";
import { ErrorBox, Loading, PageHeader } from "@/components/Common";

interface Source { code: string; name: string; organization: string; homepage_url: string | null; api_docs_url: string | null; requires_api_key: boolean; integration_status: string; notes: string | null; indicators: number }

export default function SourcesPage() {
  const { data, error } = useApi<Source[]>("/sources");
  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;
  return (
    <div>
      <PageHeader title="Data sources" subtitle="Providers the platform uses or plans to use. A source is marked integrated only after its connector has been verified against the live API. All current sources are free." />
      <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))" }}>
        {data.sort((a, b) => a.integration_status.localeCompare(b.integration_status)).map((s) => (
          <div key={s.code} className="card p-4 text-[12.5px] flex flex-col gap-1">
            <div className="flex justify-between gap-2"><b className="text-[13.5px]">{s.name}</b>
              <span className="text-[11px]" style={{ color: s.integration_status === "integrated" ? "var(--good-text)" : "var(--text-muted)" }}>{s.integration_status === "integrated" ? "● Integrated" : "○ Planned"}</span></div>
            <div className="muted">{s.organization}</div>
            {s.notes && <div className="faint leading-relaxed">{s.notes}</div>}
            <div className="faint">{s.requires_api_key ? "Free API key required" : "No key required"} · {s.indicators} catalog indicators</div>
            <div className="flex gap-3">{s.homepage_url && <a className="link" href={s.homepage_url} target="_blank">Website</a>}{s.api_docs_url && <a className="link" href={s.api_docs_url} target="_blank">API docs</a>}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
