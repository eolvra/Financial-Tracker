# Architecture

## Overview

A **modular monolith**: one Python backend (API + pipeline + analytics in separate
packages), one scheduler process running the same code, one Next.js frontend and one
PostgreSQL database. Four containers in Docker Compose; no message queues or microservices.

```
 Browser ──► Next.js (frontend, :3000) ──/api/*──► FastAPI (backend, :8000) ──► PostgreSQL
                                                         ▲                           ▲
                                         worker (APScheduler, same code) ─────────────┘
                                                         │
                                                         ▼
                                                  FRED / ALFRED API (more sources later)
```

**Why these choices**

| Decision | Reason |
|---|---|
| Modular monolith | One deployable, simple to run on Windows, easy to split later if ever needed. |
| PostgreSQL | Reliable, handles tens of millions of observations, JSONB for flexible metadata, available on every cloud. |
| Catalog in YAML | Adding an indicator is a data change, not a code change, and the data dictionary is generated from it. |
| Bitemporal observations | Revisions are preserved and "what was known when" queries avoid look-ahead bias. |
| Next.js proxies `/api` | One origin for the browser (no CORS), backend can stay private when deployed. |
| Plotly | Zoom, hover, range, PNG export out of the box. |
| APScheduler in a worker container | Scheduled jobs without extra infrastructure (no Celery/Redis). |

## Database design

| Table | Purpose |
|---|---|
| `data_sources` | Providers (FRED, BLS, BEA, Census, Treasury, FHFA, World Bank …) with docs links, key requirement, integration status. |
| `geographies` | US, countries (ISO alpha-3), later states/metros/counties (`level`, `parent_code`). |
| `indicators` | One row per series: catalog fields (name, category, dashboards, description, limitations, vintage tracking, availability) + source metadata (units, frequency, SA, publisher, release) + freshness/audit (last retrieved, last success, last observation, last revision, last error, quality status). |
| `observations` | `(indicator_id, date, value, realtime_start, realtime_end, value_type, retrieved_at, refresh_run_id)`. Unique on `(indicator_id, date, realtime_start)`. Current value: `realtime_end = 9999-12-31`. NULL value = source reported no value. |
| `refresh_runs` / `refresh_logs` | Every pipeline run and per-indicator outcome (rows received/inserted/revised/unchanged, error, duration). |
| `data_quality_issues` | Validation findings per run (duplicate, missing_value, gap, outlier, unexpected_value, metadata_mismatch, revision, retained_history, source_error); superseded findings are kept as resolved. |
| `watchlists` / `watchlist_items` | Personal watchlists; items link to catalog indicators or hold a ticker awaiting a price source. |

Migrations: Alembic (`backend/alembic/versions`). `python -m app.cli init` = migrate + catalog sync.

### Revision handling

* **Latest mode** (daily): new dates are inserted with `realtime_start = retrieval date`. A
  changed value closes the current row (`realtime_end = day before`) and opens a new row.
  Dates the source no longer serves (e.g. FRED shows only ~10 years of S&P 500) are *kept*,
  so history grows over time.
* **Vintage mode** (weekly, `vintages: true` series): full ALFRED history replaces the
  platform-observed rows for those dates with the authoritative publication record.
* `load_series(as_of=date)` returns values current on that date.

## Backend structure (`backend/app`)

| Package | Contents |
|---|---|
| `config.py`, `db.py`, `logging_setup.py` | Settings from env, SQLAlchemy engine/session |
| `models/` | ORM models above |
| `catalog/` | `sources.yaml`, `geographies.yaml`, `indicators.yaml`, `dashboards.yaml`, loader/validator/sync |
| `connectors/` | `base.py` interface; `fred.py` (pagination, retries, rate limiting, ALFRED vintages with chunking + window merge, publisher lookup) |
| `pipeline/` | `ingest.py` (fetch → store → validate → status, per-indicator commits), `validate.py` (checks), `status.py` (freshness rules) |
| `analytics/` | `series.py` (load, as-of), `transforms.py` (date-matched YoY/period/annualized/rebased), `stats.py` (summary, percentiles, trend, interpretation, correlation), `cycles.py` (NBER recessions + market episodes, alignment), `recession.py` (signal panel), `callouts.py` (rule-based key call-outs), `finance.py` (mortgage, amortization, purchasing power) |
| `api/` | `service.py` (serialization, cached series), `routes/` meta, indicators, dashboards (+ widget endpoints and calculators), quality, watchlists, admin |
| `cli.py`, `worker.py`, `docs_gen.py` | Command line, scheduler, data-dictionary generator |

### API (prefix `/api/v1`, OpenAPI at `/docs`)

`GET /health · /sources · /geographies · /navigation · /reference/periods · /reference/transforms`
`GET /indicators[?dashboard&category&available] · /indicators/{key} · /indicators/{key}/observations[?start&end&transform&as_of&format=csv] · /indicators/{key}/revisions?date · /series?keys&transform&start`
`GET /dashboards/landing · /dashboards/{slug}`
`GET /markets/yield-curve · /currency/compare · /inflation/categories · /inflation/wages-vs-prices · /economy/recession-panel`
`GET /analytics/summary/{key} · /analytics/cycles · /analytics/correlation`
`GET /calculators/purchasing-power · /calculators/mortgage · /calculators/defaults · /calculators/rent-vs-buy · /calculators/fixed-vs-arm · /calculators/refinance · /calculators/emergency-fund · /calculators/savings-vs-inflation` (decision tools live in `routes/decisions.py`; inputs are user assumptions, results are labelled hypothetical)
`GET /quality/summary · /quality/runs · /quality/runs/{id} · /quality/issues`
`GET /locations[?level&q] · /locations/rankings?metric&level · /locations/{code}`
`GET|POST|DELETE /watchlists…` · `POST /admin/refresh` (token)

## Frontend structure (`frontend/`)

Next.js App Router, TypeScript, Tailwind CSS v4, Plotly (`plotly.js-dist-min`, loaded client-side).

| Path | Purpose |
|---|---|
| `app/page.tsx` | Overview |
| `app/[slug]/page.tsx` | The six dashboards, rendered by `components/DashboardView.tsx` from `dashboards.yaml` |
| `app/indicators/[key]` | Indicator drill-down |
| `app/local` | Local housing: compare states/metros, rankings |
| `app/quality`, `app/watchlists`, `app/sources` | Tools |
| `components/` | `Chart` (Plotly wrapper, themed), `TimeSeriesChart` (ranges, transforms, recession shading, CSV), `IndicatorCard`, `StatusBadge`, `Nav`, `ThemeProvider`, `widgets/*` (yield curve, Fed, FX, CPI categories, purchasing power, recession panel, decision tools) |
| `lib/` | API hook, types, formatting |

Design: dark and light themes from one token set (`app/globals.css`); chart colours are a
colour-blind-validated categorical palette; status is always icon + label, never colour alone.

## Data pipeline

```
worker cron ─► run_refresh(mode) ─► for each available indicator:
     connector.fetch ─► dedupe ─► store_latest | store_vintages ─► source metadata
     ─► validation checks ─► quality findings ─► freshness status ─► commit
```
One indicator failing never stops the others; failures are logged on the run, the indicator
and the data-quality page.

Connectors (`backend/app/connectors/`): `fred`, `bls`, `treasury`, `bea`, `census`, `fhfa`, all
behind the same `fetch()` interface and the shared `http.py` helper (retries, pacing, API keys
redacted from errors). Sources without a single series ID use a query-string "spec" in the
catalog (`connectors/spec.py`). Two optional hooks: `prefetch()` lets a connector batch a whole
refresh (BLS, 50 series per query), and `have_until` lets it fetch only recent history; it then
sets `window_start` so older stored dates are not reported as missing from the source.

### Geographic panels (Phase 3)
Local data is defined in `catalog/panels.yaml`: one entry per measure and geographic level
(e.g. FHFA HPI by state, ACS median rent by metro). A connector's `discover()` lists the places
it has, and `pipeline/panels.py` creates one indicator per place (key `<panel>:<geo code>`, geo
codes `US`, `US-<state>`, `MSA-<CBSA>`), then ingests each through the normal pipeline, so
revisions, validation and statuses work exactly as for national series. Panels run in their own
job (`cli refresh-local`, daily in the worker) under a Postgres advisory lock, and are kept out of
the national refresh and the national data-quality counts.

## Deploying to the cloud later

The same `docker-compose.yml` runs on any VM (e.g. a small Linux server). For remote access
add a reverse proxy with HTTPS and authentication (e.g. Caddy + basic auth or an identity-aware
proxy) in front of the frontend only; keep ports 5432/8000 private. Managed PostgreSQL can
replace the `db` container by changing `DATABASE_URL`.
