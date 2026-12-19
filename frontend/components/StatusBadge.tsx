import type { Status } from "@/lib/types";

// Status always ships with an icon + label, never colour alone.
const MAP: Record<Status, { label: string; icon: string; color: string }> = {
  current: { label: "Current", icon: "●", color: "var(--good)" },
  delayed: { label: "Delayed", icon: "◐", color: "var(--warning)" },
  stale: { label: "Stale", icon: "▲", color: "var(--serious)" },
  under_revision: { label: "Revised", icon: "↻", color: "var(--warning)" },
  unavailable: { label: "Unavailable", icon: "✕", color: "var(--critical)" },
  estimated: { label: "Model estimate", icon: "≈", color: "var(--text-muted)" },
  not_loaded: { label: "Not loaded", icon: "○", color: "var(--text-muted)" },
};

export default function StatusBadge({ status, title }: { status: Status; title?: string | null }) {
  const m = MAP[status] ?? MAP.not_loaded;
  return (
    <span className="inline-flex items-center gap-1 text-[11px] whitespace-nowrap muted" title={title ?? undefined}>
      <span style={{ color: m.color }} aria-hidden>{m.icon}</span>
      {m.label}
    </span>
  );
}

export function ListingBadge({ listing }: { listing: string }) {
  if (listing === "official") return null;
  const label = listing === "commercial" ? "Commercial data" : "Model output";
  return (
    <span className="text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded border" style={{ borderColor: "var(--border)", color: "var(--text-secondary)" }}>
      {label}
    </span>
  );
}
