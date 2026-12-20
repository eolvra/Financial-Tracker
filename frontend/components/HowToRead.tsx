/* "How to read this chart" guides. One collapsible block under every chart, so the
   explanation is always one click away without crowding the page. */
import type { ReactNode } from "react";

export default function HowToRead({ children, title = "How to read this chart", defaultOpen = false }: { children: ReactNode; title?: string; defaultOpen?: boolean }) {
  return (
    <details className="howto mt-2 rounded border text-[12px] leading-relaxed" style={{ borderColor: "var(--border)", background: "var(--surface-2)" }} open={defaultOpen}>
      <summary className="cursor-pointer select-none px-2 py-1 font-medium muted">ⓘ {title}</summary>
      <div className="px-3 pb-2 pt-1 flex flex-col gap-1.5">{children}</div>
    </details>
  );
}

const Y_AXIS: Record<string, (units: string) => ReactNode> = {
  level: (u) => <>The y-axis shows the published value itself{u ? <>, in <b>{u}</b></> : null}. Higher on the chart means a larger value.</>,
  yoy_pct: () => <>The y-axis shows the <b>percent change from the same date one year earlier</b>. Above 0 means higher than a year before; below 0 means lower. A line that is falling but still above 0 means the value is still rising, only more slowly.</>,
  yoy_diff: (u) => <>The y-axis shows the <b>change from the same date one year earlier</b>, in the series&apos; own units{u ? <> ({u})</> : null}. For rates this is in percentage points: 5% to 7% is +2 points.</>,
  period_pct: () => <>The y-axis shows the <b>percent change from the previous observation</b> (previous day, week, month or quarter). These moves are small and noisy; one point says little on its own.</>,
  index_100: () => <>Each line is <b>rebased to 100</b> at the start of the chosen range. A later value of 120 means 20% higher than at the start, 80 means 20% lower. This shows growth, not size: lines in different units become comparable.</>,
};

/** Guide for the shared time-series chart, worded for the transform being shown. */
export function TimeSeriesGuide({ transform, units, multi, range, extra }: { transform: string; units: string; multi: boolean; range: string; extra?: ReactNode }) {
  return (
    <HowToRead>
      {extra && <p><b>What this chart shows.</b> {extra}</p>}
      <p><b>The y-axis.</b> {(Y_AXIS[transform] ?? Y_AXIS.level)(units)}</p>
      <p><b>The x-axis</b> is time. The range buttons (1Y … Max) change how far back it goes{range === "max" ? "; Max shows the full history available from the source" : ""}. Hover over a line to read the exact value and date.</p>
      {multi && <p><b>Several lines</b> share one y-axis{transform === "level" ? ", so compare them only when they are in the same units" : ""}. The legend names each line; click a name to hide or show it.</p>}
      <p><b>Grey shaded bands</b> are U.S. recessions as dated by the NBER. A break in a line is a missing observation at the source; gaps are never filled in.</p>
      {transform !== "level" && <p>This view is <b>calculated by the platform</b> from the published values; switch to Level to see the values exactly as published.</p>}
    </HowToRead>
  );
}

/** Guide for the indicator cards on each dashboard. */
export function CardGuide() {
  return (
    <HowToRead title="How to read the indicator cards">
      <p><b>Big number:</b> the latest published value, with its date. <b>1W / 1M / 1Q:</b> change versus one week, month or quarter earlier (daily data: one month). <b>1Y:</b> versus one year earlier.
        Changes are in percent, or in percentage points (pp) for rates and spreads.</p>
      <p><b>Colours:</b> green means the move is generally better for households and the economy, red worse (e.g. unemployment falling is green). Grey means the direction is neither good nor bad. The badge in the corner says whether the data is current, delayed or stale.</p>
      <p><b>Percentile:</b> where the latest reading ranks within the past 20 years of its own history (or all of it, if shorter): 90th means higher than 90% of readings. For trending series (prices, dollar amounts) it ranks the 12-month change instead (&quot;YoY&quot;).</p>
      <p><b>Small line:</b> the last 5 years, drawn on its own scale, so it shows direction only, not size. Click a card for the full chart.</p>
    </HowToRead>
  );
}
