"use client";
/* Thin Plotly wrapper: loads plotly in the browser only, applies the theme tokens,
   and re-renders when data or the theme changes. One y-axis only (no dual axes). */
import { useEffect, useRef, useState } from "react";
import { useTheme } from "./ThemeProvider";

type PlotlyType = typeof import("plotly.js-dist-min");
let plotlyPromise: Promise<PlotlyType> | null = null;
function loadPlotly() {
  if (!plotlyPromise) plotlyPromise = import("plotly.js-dist-min").then((m) => ((m as any).default ?? m) as PlotlyType);
  return plotlyPromise;
}

export function cssVar(name: string): string {
  if (typeof window === "undefined") return "#888";
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
}

export const SERIES = ["--series-1", "--series-2", "--series-3", "--series-4", "--series-5", "--series-6", "--series-7", "--series-8"];

export interface ChartProps {
  // Traces are plain Plotly trace objects; typed loosely to keep widget code simple.
  data: any[];
  layout?: Partial<Plotly.Layout>;
  height?: number;
  yTitle?: string;
  xType?: "date" | "linear" | "category" | "log";
}

export default function Chart({ data, layout, height = 320, yTitle, xType = "date" }: ChartProps) {
  const ref = useRef<HTMLDivElement>(null);
  const { theme } = useTheme();
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    loadPlotly()
      .then((Plotly) => {
        if (!alive || !ref.current) return;
        const text = cssVar("--text-secondary");
        const grid = cssVar("--grid");
        const base: Partial<Plotly.Layout> = {
          height,
          margin: { l: 56, r: 16, t: data.length > 1 ? 40 : 24, b: 36 },
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          font: { family: "ui-sans-serif, system-ui, sans-serif", size: 11, color: text },
          hovermode: "x unified",
          hoverlabel: { bgcolor: cssVar("--surface-1"), bordercolor: cssVar("--border"), font: { color: cssVar("--text-primary") } },
          xaxis: { type: xType, gridcolor: grid, linecolor: grid, zeroline: false, showspikes: true, spikemode: "across", spikethickness: 1, spikecolor: text, spikedash: "dot" },
          yaxis: { gridcolor: grid, linecolor: grid, zerolinecolor: cssVar("--text-muted"), title: yTitle ? { text: yTitle, font: { size: 11 } } : undefined, automargin: true },
          legend: { orientation: "h", y: 1.02, yanchor: "bottom", x: 0, font: { size: 11 }, bgcolor: "rgba(0,0,0,0)" },
          showlegend: data.length > 1,
        };
        const merged = {
          ...base,
          ...layout,
          xaxis: { ...base.xaxis, ...(layout?.xaxis || {}) },
          yaxis: { ...base.yaxis, ...(layout?.yaxis || {}) },
        } as Partial<Plotly.Layout>;
        return Plotly.react(ref.current, data as Plotly.Data[], merged, {
          responsive: true,
          displaylogo: false,
          displayModeBar: "hover",
          modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
          toImageButtonOptions: { format: "png", scale: 2 },
        });
      })
      .catch((e) => setErr(String(e)));
    return () => {
      alive = false;
    };
  }, [data, layout, height, theme, yTitle, xType]);

  useEffect(() => {
    const el = ref.current;
    return () => {
      if (el) loadPlotly().then((P) => P.purge(el)).catch(() => {});
    };
  }, []);

  if (err) return <div className="text-sm" style={{ color: "var(--critical-text)" }}>Chart failed to load: {err}</div>;
  return <div ref={ref} style={{ width: "100%", minHeight: height }} />;
}
