export type Status = "current" | "delayed" | "stale" | "under_revision" | "unavailable" | "estimated" | "not_loaded";

export interface IndicatorMeta {
  key: string;
  name: string;
  source: { code: string; name: string; organization: string };
  publisher: string | null;
  release_name: string | null;
  series_id: string | null;
  source_url: string | null;
  geography: string;
  dashboards: string[];
  category: string | null;
  units: string | null;
  units_short: string | null;
  frequency: string | null;
  frequency_code: string;
  seasonal_adjustment: string | null;
  value_type: string;
  listing: "official" | "commercial" | "model";
  better: "up" | "down" | "none";
  fx_quote: string | null;
  percentile_basis: "level" | "yoy";
  description: string | null;
  why_it_matters: string | null;
  limitations: string | null;
  available: boolean;
  unavailable_reason: string | null;
  track_vintages: boolean;
  status: Status;
  status_notes: string | null;
  first_observation_date: string | null;
  last_observation_date: string | null;
  source_last_updated: string | null;
  last_retrieved_at: string | null;
  last_successful_update: string | null;
  last_revision_at: string | null;
  last_error: string | null;
}

export interface Change { from_date: string; from_value: number; abs: number | null; pct: number | null }
export interface WindowStats {
  start: string; n: number; mean: number | null; median: number | null; std: number | null;
  min: number | null; min_date: string; max: number | null; max_date: string;
  percentile: number | null; zscore: number | null; classification: string | null;
}
export interface Summary {
  available: boolean;
  latest?: number;
  latest_date?: string;
  first_date?: string;
  previous?: number | null;
  previous_date?: string | null;
  n_obs?: number;
  change_basis?: "percent" | "percentage points";
  changes?: Record<string, Change>;
  history?: Record<string, WindowStats>;
  trend_3m?: { direction: string; change: number; move?: number; move_basis?: "percent" | "level"; typical_3m_move: number; rule: string };
  interpretation?: string | null;
  percentile_basis?: "level" | "yoy";
  yoy?: { latest: number; date: string; history: Record<string, WindowStats> };
}
export interface Callout { key: string; name: string; kind: string; text: string; score: number; direction?: "up" | "down" }
export interface Card extends IndicatorMeta { summary: Summary; sparkline: [string, number][] }
export type Point = [string, number | null];
export interface Section { id: string; title: string; widget: string | null; cards: Card[]; callouts: Callout[] }
export interface Dashboard { slug: string; title: string; short_title: string; purpose: string; sections: Section[]; callouts: Callout[]; callout_rules: string }
export interface Period { id: string; label: string; kind: "recession" | "market"; start: string; end: string; source: string }
