"use client";
import Link from "next/link";
import type { Callout } from "@/lib/types";

const ICON: Record<string, string> = { extreme: "◆", high: "▲", low: "▼", move: "➚", sign: "±", data: "!" };

function icon(c: Callout) {
  if (c.kind === "move") return c.direction === "down" ? "➘" : "➚";
  return ICON[c.kind] ?? "•";
}

/** Rule-based "what stands out" list. Icons are decorative; the text carries the meaning. */
export default function Callouts({ items, title = "Key call-outs", rules, compact = false }: { items: Callout[]; title?: string; rules?: string; compact?: boolean }) {
  if (!items?.length) return null;
  return (
    <div className={`card ${compact ? "px-3 py-2" : "p-4"}`} style={{ borderLeft: "3px solid var(--accent)" }}>
      <div className="flex items-baseline justify-between gap-3 mb-1">
        <div className={`${compact ? "text-[11px] uppercase tracking-wider faint" : "text-[14px] font-semibold"}`}>{title}</div>
        {rules && <span className="text-[10.5px] faint cursor-help" title={rules}>How these are chosen ⓘ</span>}
      </div>
      <ul className={`flex flex-col ${compact ? "gap-0.5 text-[12px]" : "gap-1.5 text-[13px]"}`}>
        {items.map((c, i) => (
          <li key={c.key + i} className="flex gap-2 leading-snug">
            <span className="faint w-3 shrink-0 text-center" aria-hidden>{icon(c)}</span>
            {c.key.startsWith("_") ? <span className="muted">{c.text}</span> : (
              <Link href={`/indicators/${c.key}`} className="hover:underline">{c.text}</Link>
            )}
          </li>
        ))}
      </ul>
      {!compact && <div className="text-[10.5px] faint mt-2">Generated from the data by fixed rules. Describes history, not a forecast.</div>}
    </div>
  );
}
