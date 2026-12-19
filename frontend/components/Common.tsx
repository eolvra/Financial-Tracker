"use client";
export function PageHeader({ title, subtitle, right }: { title: string; subtitle?: string; right?: React.ReactNode }) {
  return (
    <header className="flex items-end justify-between gap-4 mb-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="text-[13px] muted mt-1 max-w-3xl">{subtitle}</p>}
      </div>
      {right}
    </header>
  );
}

export function Loading({ what = "data" }: { what?: string }) {
  return <div className="text-sm muted py-8">Loading {what}…</div>;
}

export function ErrorBox({ error }: { error: string }) {
  return (
    <div className="card p-4 text-sm" style={{ borderColor: "var(--critical)" }}>
      <div className="font-medium" style={{ color: "var(--critical-text)" }}>Could not load data</div>
      <div className="muted mt-1">{error}</div>
      <div className="faint mt-2 text-xs">Is the backend running? See README → “Run the application”.</div>
    </div>
  );
}

export function Panel({ title, children, note, right }: { title: string; children: React.ReactNode; note?: React.ReactNode; right?: React.ReactNode }) {
  return (
    <section className="card p-4">
      <div className="flex items-center justify-between gap-3 mb-2">
        <h3 className="text-[14px] font-semibold">{title}</h3>
        {right}
      </div>
      {children}
      {note && <div className="text-[11px] faint mt-2 leading-relaxed">{note}</div>}
    </section>
  );
}

export function Segmented<T extends string>({ options, value, onChange }: { options: { id: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div className="flex gap-1 flex-wrap">
      {options.map((o) => (
        <button key={o.id} className="btn" aria-pressed={o.id === value} onClick={() => onChange(o.id)}>{o.label}</button>
      ))}
    </div>
  );
}
