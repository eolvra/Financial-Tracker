"use client";
import Link from "next/link";
import type { Card } from "@/lib/types";
import { fmtBig, fmtChange, fmtDate, fmtDateTime, ordinal } from "@/lib/format";
import StatusBadge, { ListingBadge } from "./StatusBadge";
import Sparkline from "./Sparkline";

function changeColor(v: number | null | undefined, better: string) {
  if (v === null || v === undefined || v === 0 || better === "none") return "var(--text-secondary)";
  const good = (v > 0 && better === "up") || (v < 0 && better === "down");
  return good ? "var(--good-text)" : "var(--critical-text)";
}

export function sourceLine(card: { publisher: string | null; source: { organization: string; name: string; code: string }; series_id: string | null }) {
  if (card.source.code !== "fred") {
    // Direct from the publisher. Long query-style specs (Treasury, BEA, Census, FHFA) are shown on the detail page only.
    const id = card.series_id && !/[?=/]/.test(card.series_id) ? ` · ${card.series_id}` : "";
    return `${card.source.organization} (direct)${id}`;
  }
  const via = card.source.name.split(" (")[0];
  return `${card.publisher ?? card.source.organization} via ${via} · ${card.series_id ?? ""}`;
}

export default function IndicatorCard({ card }: { card: Card }) {
  const s = card.summary;
  if (!card.available) {
    return (
      <div className="card p-3 flex flex-col gap-1 opacity-90">
        <div className="flex justify-between gap-2">
          <div className="text-[13px] font-medium leading-snug">{card.name}</div>
          <StatusBadge status="unavailable" />
        </div>
        <div className="text-xs muted leading-relaxed">{card.unavailable_reason}</div>
      </div>
    );
  }
  if (!s.available) {
    return (
      <Link href={`/indicators/${card.key}`} className="card p-3 flex flex-col gap-1 hover:opacity-90">
        <div className="flex justify-between gap-2">
          <div className="text-[13px] font-medium leading-snug">{card.name}</div>
          <StatusBadge status={card.status} title={card.status_notes} />
        </div>
        <div className="text-xs muted">{card.last_error ? `Last attempt failed: ${card.last_error}` : "No data loaded yet. Run a refresh."}</div>
        <div className="text-[11px] faint mt-auto">{sourceLine(card)}</div>
      </Link>
    );
  }
  const yoy = s.changes?.["1y"];
  const short = card.frequency_code === "a" ? undefined : s.changes?.[card.frequency_code === "d" ? "1m" : "prev"] ?? s.changes?.["prev"];
  const basis = s.change_basis === "percentage points" ? "pp" : "pct";
  const hist = s.percentile_basis === "yoy" && s.yoy ? s.yoy.history : s.history;
  const pctl = (hist?.["20y"] ?? hist?.["10y"] ?? hist?.full)?.percentile;
  const pctlLabel = hist?.["20y"] ? "20y" : hist?.["10y"] ? "10y" : "all";
  const pctlPrefix = s.percentile_basis === "yoy" && s.yoy ? "YoY " : "";
  const shortLabel = card.frequency_code === "d" ? "1M" : card.frequency_code === "w" ? "1W" : card.frequency_code === "m" ? "1M" : card.frequency_code === "q" ? "1Q" : "1Y";
  return (
    <Link href={`/indicators/${card.key}`} className="card p-3 flex flex-col gap-1.5 hover:border-[var(--accent)] transition-colors">
      <div className="flex justify-between gap-2 items-start">
        <div className="text-[13px] font-medium leading-snug">{card.name}</div>
        <StatusBadge status={card.status} title={card.status_notes} />
      </div>
      <div className="flex items-baseline gap-2">
        <span className="text-2xl font-semibold num">{fmtBig(s.latest, card.units_short)}</span>
        <span className="text-[11px] faint">{card.units_short && !["%", "pp"].includes(card.units_short) && !card.units_short.startsWith("USD") ? card.units_short : ""}</span>
      </div>
      <div className="flex gap-3 text-[11px] num">
        {short && (
          <span style={{ color: changeColor(short.abs, card.better) }} title={`vs ${short.from_date}`}>
            {shortLabel} {basis === "pp" ? fmtChange(short.abs, "pp") : fmtChange(short.pct, "pct")}
          </span>
        )}
        {yoy && (
          <span style={{ color: changeColor(yoy.abs, card.better) }} title={`vs ${yoy.from_date}`}>
            1Y {basis === "pp" ? fmtChange(yoy.abs, "pp") : fmtChange(yoy.pct, "pct")}
          </span>
        )}
        {pctl !== null && pctl !== undefined && (
          <span className="muted" title={pctlPrefix ? `The latest 12-month change ranks at this percentile of 12-month changes over the past ${pctlLabel}. Trending series are ranked by their pace of change, not their level.` : `Percentile of the latest reading within the past ${pctlLabel} of history`}>
            {pctlPrefix}{ordinal(pctl)} pct ({pctlLabel})
          </span>
        )}
      </div>
      <Sparkline points={card.sparkline} />
      <div className="flex justify-between items-center text-[10.5px] faint gap-2">
        <span>{fmtDate(s.latest_date, card.frequency_code)} · {card.frequency}</span>
        <ListingBadge listing={card.listing} />
      </div>
      <div className="text-[10.5px] faint truncate" title={`Last successful update ${fmtDateTime(card.last_successful_update)}`}>
        {sourceLine(card)}
      </div>
    </Link>
  );
}
